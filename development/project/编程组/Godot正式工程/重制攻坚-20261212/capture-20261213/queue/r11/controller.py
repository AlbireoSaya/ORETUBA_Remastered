"""One-shot issue-time approvals inside the existing r08 controller lock."""
from copy import deepcopy
from pathlib import Path
import sys
import time

import psutil

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"r08"))
import resume_safe as runtime
import run
import run_primary as base
from run import G, require
import tickets as t


class LiveQueue(runtime.SafeQueue):
    scan_after = 0

    def recover(self,retries):
        require(not retries and self.state["batch"]==t.BATCH,"Use batch-specific retry approvals only")
        super().recover([])

    def register(self,path,job):
        key = job["id"]
        claim = self.state.get("approved_retries",{}).get(key)
        if key==t.ROUTE and claim:
            # A stale plan cannot overwrite a waiting approval. Invalidated takes
            # require a separately reviewed revision, never another automatic start.
            require(key in self.rows and self.rows[key].get("approval")==claim["digest"]
                    and not claim.get("spent") and run.digest(path)==t.PLAN,"017 revision changed")
        super().register(path,job)

    def blocked(self):
        return (self.reason or self.drain_requested() or (self.root/"STOP").exists()
                or self.loan is not None or self.bridge_wait or self.deferred or self.plan_error)

    def approve(self,key,ticket,digest):
        ledger = self.state.get("approved_retries",{})
        require(key not in ledger and not self.blocked(),"Already claimed or draining")
        old = self.rows[key]
        route = t.validate(self,key,old,ticket)
        stage = ticket["stage"]
        if route:
            path,job = route
            try:
                self.register(path,job)
                row = self.rows[key]
                require(row["sha"]==t.PLAN,"Plan changed while registering")
            except Exception:
                self.rows[key] = old
                raise
        else:
            row = deepcopy(old)
            row.pop("failed_stage")
            row.pop("error",None)
            row["phase"] = stage
        row["attempts"][stage] = run.LIMIT-1
        row["approval"] = digest
        self.rows[key] = row
        self.state.setdefault("approved_retries",{})[key] = dict(
            digest=digest, ticket=ticket, old=old, spent=False, queued=run.now())
        self.event("approved-queued",job=key,take=old["take"],stage=stage,digest=digest,sha=row["sha"])
        run.save(self.state_file,self.state)

    def scan(self):
        if time.monotonic()<self.scan_after or self.blocked():
            return
        self.scan_after = time.monotonic()+5
        for key in t.KNOWN:
            row = self.rows.get(key)
            if key in self.state.get("approved_retries",{}) or not row or not run.current("failed",row):
                continue
            try:
                if not t.inbox(self,key).is_file():
                    continue
                ticket,digest = t.read_ticket(self,key)
                if self.__dict__.get("cancelled",{}).get(key)==digest:
                    continue
                # The ordinary plan refresh handles route changes. Request one more
                # refresh when a new ticket arrives during a long running chapter.
                if key==t.ROUTE and self.__dict__.get("last_route_ticket")!=digest:
                    self.last_route_ticket = digest
                    index = self.index or self.root/"plans/index.json"
                    if t.PLAN+".json" not in t.document(index)["jobs"]:
                        self.pending_plan = True
                        continue
                self.approve(key,ticket,digest)
            except runtime.StateBusy:
                raise
            except Exception as exc:
                if key in self.state.get("approved_retries",{}):
                    raise runtime.StateBusy(str(exc)) from exc
                errors = self.__dict__.setdefault("ticket_errors",{})
                text = str(exc)[:240]
                if errors.get(key)!=text:
                    errors[key] = text
                    self.event("retry-held",job=key,error=text)

    def launch(self,key,row):
        claim = self.state.get("approved_retries",{}).get(key)
        if key==t.ROUTE and row["phase"]=="capture":
            require(claim and row["sha"]==t.PLAN,"Unapproved common-017 capture")
        if not claim or claim["ticket"]["stage"]!=row["phase"]:
            return super().launch(key,row)
        require(not claim["spent"] and claim["digest"]==row.get("approval"),"Approval already used")
        if self.blocked():
            return
        try:
            ticket,digest = t.read_ticket(self,key)
            require(ticket==claim["ticket"] and digest==claim["digest"],"Approval withdrawn or replaced")
            t.validate(self,key,claim["old"],ticket,launch=True)
            require(row["sha"]==(t.PLAN if key==t.ROUTE else t.OLD[key])
                    and (key==t.ROUTE or row["take"]==ticket["take"])
                    and row["attempts"][row["phase"]]==run.LIMIT-1,"Claim changed")
            require(t.read_ticket(self,key)==(ticket,digest),"Approval changed during preflight")
        except runtime.StateBusy:
            raise
        except Exception as exc:
            # Nobody was launched. Restore the original failed row, leaving all
            # native receipts untouched. A valid replacement can be staged later.
            self.rows[key] = claim["old"]
            self.__dict__.setdefault("cancelled",{})[key] = claim["digest"]
            del self.state["approved_retries"][key]
            self.event("approval-cancelled",job=key,error=str(exc)[:240])
            run.save(self.state_file,self.state)
            return
        if self.blocked() or (self.take(claim["old"])/"STOP").exists():
            return
        # Queue.launch persists this claim with running BEFORE process creation.
        # Only this synchronous dispatch uses the rate repair. No child inherits
        # mutable Python globals and the other lane retains its own script.
        gpu,sha = base.GPU,base.GPU_SHA
        try:
            if key==t.RATE:
                base.GPU,base.GPU_SHA = t.RATE_SCRIPT,t.RATE_SHA
            claim["spent"] = True
            super().launch(key,row)
            if key not in self.active and not row.get("running"):
                claim["spent"] = False
        finally:
            base.GPU,base.GPU_SHA = gpu,sha

    def finish(self,key,code,interruption=None):
        if self.frozen:
            return
        claim = self.state.get("approved_retries",{}).get(key)
        if claim and self.rows[key]["phase"]==claim["ticket"]["stage"]:
            # A crash can recover a sealed receipt, but never refund a consumed retry.
            if interruption:
                self.event("approved-interrupted",job=key,reason=interruption)
            interruption = None
        super().finish(key,code,interruption)

    def issue(self):
        self.scan()
        super().issue()
        self.publish_free_lane()

    def publish_free_lane(self):
        if (self.gpu_slots!=2 or self.encoder!="gpu" or self.blocked()
                or psutil.virtual_memory().available<5*G):
            return
        remaining = [k for k in self.active if self.rows[k]["phase"]!="capture"]
        if len(remaining)!=1 or self.rows[remaining[0]]["phase"]!="encode":
            return
        waiting = sorted((r["priority"],k) for k,r in self.rows.items() if run.current("publish",r))
        if not waiting:
            return
        room = {"X":run.free(self.root),"E":run.free(self.spill)}
        self.other_reservations(room)
        occupied = set()
        for key in self.active:
            row = self.rows[key]
            occupied.add(self.take(row))
            if row["phase"]=="encode":
                room["X"] -= run.encode_reserve(row)
            else:
                path = Path(row["capture_path"])
                room[row["capture_volume"]] -= max(0,row["cap"]-(path.stat().st_size if path.exists() else 0))
        if min(room.values())<5*G:
            return
        for _,key in waiting:
            row = self.rows[key]
            take = self.take(row)
            if (take in occupied or (take/"STOP").exists() or row.get("seed_blocked")
                    or any(self.rows.get(p,{}).get("seed_blocked") for p in row["depends"])
                    or ((take/"encode.lock").exists() and base.locked(take/"encode.lock"))):
                continue
            size = row["size"]
            target = row.get("volume")
            if not target:
                target = "X" if room["X"]>=size+16*G or room["E"]<size+5*G else "E"
            if room[target]<size+5*G:
                self.hold[key] = "等待交付空间"
                continue
            if self.blocked():
                return
            row["volume"] = target
            try:
                self.launch(key,row)
            except (OSError,RuntimeError,ValueError) as exc:
                if key in self.active:
                    raise
                row.pop("running",None)
                row.update(phase="failed",failed_stage="publish",error=str(exc))
                self.event("launch-failure",job=key,stage="publish",error=str(exc))
            return


def main():
    if any("--retry".startswith(arg.split("=")[0]) and arg.startswith("--r") for arg in sys.argv[1:]):
        raise SystemExit("Use batch-specific retry approvals only")
    runtime.install()
    runtime.resume.Revised = LiveQueue
    return runtime.main()

