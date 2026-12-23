"""Independent r12 launcher. r11 approvals and their original renderers are unchanged."""
import argparse
import re
from copy import deepcopy
from pathlib import Path
import sys
import time

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r11"))
from controller import LiveQueue, base, runtime, run, t
from run import require
import encode_checks as checks


def ticket_file(q,row):
    return q.root/"retry-encode-approved"/(run.ident(row["take"])+".json")


def approved(q,key,old,full=False):
    take = checks.eligible(q,key,old)
    path = ticket_file(q,old)
    ticket,digest = checks.read_ticket(path)
    require(ticket["batch"]==t.BATCH and ticket["take"]==take.name and ticket["job"]==key
            and ticket["stage"]=="encode" and ticket["old_job_sha256"]==old["sha"]
            and ticket["failure_sha256"]==checks.digest(take/"encode.json")
            and ticket["fix_sha256"]==checks.SHA,"Wrong batch, take, assignment, failure or fix")
    t.plain(take/"encode.lock")
    with base.closed_encoder(take):
        checks.same_request(checks.request(q,key,old,full),ticket)
        require(checks.read_ticket(path)==(ticket,digest),"Approval changed during preflight")
    return ticket,digest


class BatchQueue(LiveQueue):
    def quarantine(self,key):
        row = self.rows[key]
        if (not run.current("encode",row) or not row.get("encoding_started") or row.get("encode_approval")
                or row.get("approval") and key in checks.FIXED):
            return
        take = self.take(row)
        path = take/"encode.json"
        if not path.is_file():
            return
        try:
            report = t.document(path)
            if report.get("ok") is not False or not any(
                    f["error"]==checks.WARNING or checks.RATE.fullmatch(f["error"])
                    for f in report.get("failures",[])):
                return
            reason = "码率或画面待核对，禁止原样重试"
        except (OSError,RuntimeError,ValueError,KeyError,TypeError,AttributeError):
            reason = "编码回执无法核对"
        row.update(phase="failed",failed_stage="encode",error=row.get("error") or reason)
        self.event("encode-held",job=key,take=take.name,reason=reason)
        run.save(self.state_file,self.state)

    def recover(self,retries):
        super().recover(retries)
        for key in self.rows:
            self.quarantine(key)

    def scan(self):
        if time.monotonic()<self.scan_after or self.blocked():
            return
        super().scan()
        if self.blocked():
            return
        for key,row in list(self.rows.items()):
            if (key in checks.FIXED or not run.current("failed",row) or row.get("failed_stage")!="encode"
                    or row.get("external") or row.get("take") in self.state.get("approved_encodes",{})):
                continue
            try:
                path = ticket_file(self,row)
                if not path.is_file():
                    continue
                # Invalid or withdrawn bytes must not trigger repeated large reads.
                marker = (key,checks.digest(path)) if t.plain(path).stat().st_size<=65536 else None
                require(marker,"Oversized ticket")
                rejected = self.__dict__.setdefault("held_tickets",set())
                if marker in rejected:
                    continue
                try:
                    ticket,digest = approved(self,key,row)
                except (runtime.StateBusy,OSError):
                    raise
                except Exception:
                    rejected.add(marker)
                    raise
                if self.blocked():
                    return
                self.enqueue(key,row,ticket,digest)
                return
            except runtime.StateBusy:
                raise
            except Exception as exc:
                if row.get("take") in self.state.get("approved_encodes",{}):
                    raise runtime.StateBusy(str(exc)) from exc
                errors = self.__dict__.setdefault("encode_ticket_errors",{})
                message = str(exc)[:260]
                if errors.get(key)!=message:
                    errors[key]=message
                    self.event("encode-ticket-held",job=key,error=message)

    def enqueue(self,key,row,ticket,digest):
        require(row.get("take") not in self.state.get("approved_encodes",{}) and self.rows[key] is row
                and run.current("failed",row) and not self.blocked(),"Already claimed or draining")
        candidate = deepcopy(row)
        candidate.pop("failed_stage")
        candidate.pop("error",None)
        candidate.update(phase="encode",encode_approval=digest)
        self.rows[key] = candidate
        self.state.setdefault("approved_encodes",{})[row["take"]] = dict(
            old=row,ticket=ticket,digest=digest,queued=run.now(),spent=False)
        self.event("encode-approved",job=key,take=row["take"],digest=digest,
                   preserve=list(ticket["preserve"]),repair=list(ticket["repairs"]))
        run.save(self.state_file,self.state)

    def launch(self,key,row):
        if row["phase"]!="encode":
            return super().launch(key,row)
        if key in checks.FIXED:
            require(key in self.state.get("approved_retries",{}),"Missing original r11 approval")
            return super().launch(key,row)
        claim = self.state.get("approved_encodes",{}).get(row["take"])
        require(self.encoder=="gpu","r12 requires the verified GPU encoder")
        if self.blocked():
            return
        if claim:
            require(not claim["spent"] and claim["digest"]==row.get("encode_approval"),
                    "Consumed or missing encode approval")
            try:
                ticket,digest = approved(self,key,claim["old"],full=True)
                require((ticket,digest)==(claim["ticket"],claim["digest"])
                        and row["sha"]==ticket["old_job_sha256"] and row["take"]==ticket["take"]
                        and row.get("recorded") and row.get("encoding_started")
                        and row["receipt_sha256"]==ticket["receipt_sha256"]
                        and row["attempts"]==claim["old"]["attempts"],"Claim or approval changed")
            except runtime.StateBusy:
                raise
            except Exception as exc:
                self.rows[key] = claim["old"]
                self.__dict__.setdefault("held_tickets",set()).add((key,claim["digest"]))
                del self.state["approved_encodes"][row["take"]]
                self.event("encode-cancelled",job=key,error=str(exc)[:260])
                run.save(self.state_file,self.state)
                return
        else:
            require(not row.get("encode_approval"),"Unrecognized approval")
            self.quarantine(key)
            if not run.current("encode",row):
                return
        if self.blocked() or (claim and (self.take(row)/"STOP").exists()):
            return
        checks.version()
        gpu,sha = base.GPU,base.GPU_SHA
        try:
            base.GPU,base.GPU_SHA = checks.GPU,checks.SHA
            if claim:
                claim["spent"] = True
            super().launch(key,row)
            if claim and key not in self.active and not row.get("running"):
                claim["spent"] = False
        finally:
            base.GPU,base.GPU_SHA = gpu,sha

    def valid_result(self,row):
        if row["phase"]=="encode" and row.get("encode_approval"):
            claim = self.state["approved_encodes"][row["take"]]
            require(claim["spent"] and row["encode_approval"]==claim["digest"],"Wrong retry claim")
            try:
                checks.verified_result(self,row,claim["ticket"])
            except runtime.StateBusy:
                raise
            except Exception as exc:
                raise RuntimeError("Repaired segment verification failed: "+str(exc)) from exc
        return super().valid_result(row)

    def finish(self,key,code,interruption=None):
        if self.frozen:
            return
        row = self.rows[key]
        if row["phase"]=="encode" and row.get("encode_approval"):
            # The real count is 2 for a newly held job or 3 for an old r08 failure.
            if interruption:
                self.event("encode-approval-interrupted",job=key,reason=interruption)
            interruption = None
        super().finish(key,code,interruption)
        if key in self.rows:
            self.quarantine(key)


def options(argv):
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("--status",action="store_true")
    parser.add_argument("--lanes",type=int,choices=range(1,17),default=9)
    parser.add_argument("--vsync",choices=("disable","default"),default="disable")
    parser.add_argument("--encoder",choices=("gpu",))
    parser.add_argument("--gpu-slots",type=int,choices=(1,2))
    parser.add_argument("--accept-encoded",action="append",default=[])
    parser.add_argument("--batch")
    options = parser.parse_args(argv)
    keys = [arg.split("=",1)[0] for arg in argv if arg.startswith("--") and not arg.startswith("--accept-encoded")]
    if len(keys)!=len(set(keys)):
        parser.error("Duplicate options")
    if options.status:
        if argv!=["--status"]:
            parser.error("Use --status alone")
    elif not options.encoder or not options.gpu_slots or "--lanes" not in keys:
        parser.error("Specify --lanes, --encoder gpu and --gpu-slots explicitly")
    if bool(options.accept_encoded)!=bool(options.batch) or (options.batch and options.batch!=t.BATCH):
        parser.error("Use the exact production batch for manual imports")
    if len(set(options.accept_encoded))!=len(options.accept_encoded) or any(
            not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,100}",v) for v in options.accept_encoded):
        parser.error("Expected unique job names")
    return options


def main():
    args = options(sys.argv[1:])
    if not args.status:
        checks.version()
    runtime.install()
    runtime.resume.Revised = BatchQueue
    return runtime.main()

