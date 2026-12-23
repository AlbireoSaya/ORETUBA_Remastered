"""After an idle r18 handoff, stage new fifth-episode work on X. Never migrate a take."""
import hashlib,os,sys,time
from pathlib import Path
from types import FunctionType,SimpleNamespace
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r18"))
if hashlib.sha256((HERE.parent/"r18/fifth.py").read_bytes()).hexdigest()!="4d276e6d098bd13e86bcfac25d191179ee9de7d115c959bbb67382b237393d09":
    raise RuntimeError("Fifth episode scope changed")
import fifth as f
from fifth import run,c,e,require,G,media,WINDOW,ENCODE,TAG,controlled
checks=e.b.checks
XCODE="e45b809458dfcc80dd80432fd9d441c7fbc8dd89a49e14469df168228a3c8a1e"
META=e.gpu.X_META
CAP_META=G//2


def parent(q,key,job):
    # r14 authenticates every closed take and its actual save even if the
    # separate encode failed. For the X variant the E encoder field must be
    # absent, and the bound local claim must be the pinned r04 executable.
    pk=job["predecessor"]
    r=q.rows[pk]
    if r.get("phase")!="failed" or not r.get("x_encoder"):
        return f.parent(q,key,job)
    require(key in WINDOW and pk==f.TEMPLATES[key]["parent"] and pk in ENCODE
            and r["x_encoder"]==XCODE and "e_spill" not in r and r["attempts"]["encode"]==1
            and r["failed_stage"]=="encode" and r.get("error"),"Wrong local predecessor")
    local=FunctionType(f.new_parent.__code__,dict(vars(c),media=SimpleNamespace(
        codec=media.codec,SHA=None)))
    return local(q,key,job)


def source(q,k,r):
    require(k in ENCODE and r["episode_origin"]==TAG and r.get("capture_volume") in ("X","E")
            and r.get("volume","X")=="X" and "e_spill" not in r and not r.get("external")
            and r["owner"]==c.t.BATCH and r["clock_worker"]==media.codec.WORKER,"Foreign source")
    take=q.take(r)
    rec=c.t.document(take/"receipt.json",r["receipt_sha256"])
    master=run.capture_path(take,rec)
    require(rec["capture_volume"]==r["capture_volume"] and str(master)==r["capture_path"]
            and take==q.root/"takes"/r["take"] and take.resolve(strict=True)==take
            and rec["capture_bytes"]==master.stat().st_size>0 and rec["job_id"]==k
            and not os.path.lexists(take/"STOP") and not os.path.lexists(media.codec.E/take.name),
            "Wrong volume, interrupted take or existing E clip")
    return master


def sealed(q,key,row):
    master=source(q,key,row)
    take=q.take(row)
    root=c.t.document(take/"encode.json")
    require(row["x_encoder"]==XCODE==root["script_sha256"] and root["ok"] is True
            and root["failures"]==[] and [v["id"] for v in root["segments"]]==[key]
            and c.t.document(take/"segments"/key/"encode.json")["script_sha256"]==XCODE
            and not any(k in root["segments"][0] for k in ("clip_volume","clip_path"))
            and set(checks.seals(take,root,master))=={key},"Wrong r04 encode evidence")


class Local(f.Fifth):
    def recover(self,retries):
        require(not any(r.get("running") for r in self.rows.values()),"Only after a drained handoff")
        super().recover(retries)

    def available(self):
        room={"X":run.free(self.root),"E":run.free(self.spill)}
        for k in self.active:
            r=self.rows[k]
            require(self.permitted(k) and r.get("episode_origin")==TAG and r.get("running"),"Unexpected child")
            if r["phase"]=="capture":
                require(r["capture_volume"]=="X" and r["cap"]>0,"Unexpected recorder")
                # Debit the entire cap, even the bytes already reflected in free().
                room["X"]-=r["cap"]+CAP_META
            elif r["phase"]=="encode":
                require(r["x_encoder"]==XCODE and r["x_reserved"]>META,"Wrong X reservation")
                room["X"]-=r["x_reserved"]
            else:
                require(r["phase"]=="publish" and r["size"]>0 and
                        (r["volume"]=="X" and r["x_encoder"]==XCODE
                         or r["volume"]=="E" and r["e_spill"]==media.SHA),"Wrong publisher")
                room["X"]-=META
                room[r["volume"]]-=r["size"]
        return room

    def launch(self,key,row):
        # r18's E publisher uses its original launch_target chain internally.
        # No native dispatcher may independently choose a task in this window.
        raise RuntimeError("Unbudgeted dispatch")

    def start_local(self,k,r):
        require(self.permitted(k) and self.rows[k] is r and controlled(self)
                and not self._budget and not self.low and not self.frozen
                and not r.get("running") and not r.get("seed_blocked")
                and not any(self.rows[p].get("seed_blocked") for p in r["depends"])
                and k not in self.state.get("approved_retries",{}),"Blocked or changed job")
        room=self.available()
        ram=run.psutil.virtual_memory().available
        if room["E"]<5*G or self.meter.cpu_hold or self.blocked():
            return False
        if r["phase"]=="capture":
            require(self.new_capture(k,r) and k in self.ready and not r.get("capture_path")
                    and self.pending_plan is False and r["episode_origin"]==TAG,"Existing or excluded capture")
            job=self.input_for_hold(r)
            c.template(self,k,job)
            require(r["cap"]==job["max_bytes"]==job["scratch_cap_bytes"]>0
                    and r["seconds"]==job["max_raster_seconds"]>0 and r["wall"]==job["max_wall_seconds"]>0
                    and run.dependencies(job)==r["depends"] and 0<=job.get("min_free_bytes",0)<=5*G
                    and job["release_pck_sha256"]==checks.PCK,"Different budget")
            live=sum(self.rows[i]["phase"]=="capture" for i in self.active)
            if live>=self.lanes or live and time.monotonic()-self.last_launch<self.launch_gap:
                return False
            scratch=f.z.scratch(self,k,r)
            require((k in f.SEEDS)==(scratch==0),"Changed output plan")
            if ram<4*G or room["X"]<max(12*G,6*G+r["cap"]+CAP_META+scratch):
                return False
            r["capture_volume"]="X"
        else:
            require(k in ENCODE and r["phase"] in ("encode","publish")
                    and not any(self.rows[i]["phase"]!="capture" for i in self.active),"Codec busy")
            if ram<5*G:
                return False
            source(self,k,r)
            if r["phase"]=="encode":
                cost=2*e.gpu.scratch(self,k,r)+META
                if room["X"]<max(8*G,6*G+cost):
                    return False
                require(not r.get("x_encoder") and not r.get("encoding_started")
                        and media.codec.preflight(self.take(r))==k,"Not a first encode")
                e.binding(self,k,r)
                r.update(x_encoder=XCODE,x_reserved=cost)
            else:
                if room["X"]<max(8*G,6*G+META+r["size"]):
                    return False
                require(r["size"]>0 and run.digest(self.take(r)/"encode.json")==r["encode_sha256"]
                        and not any(os.path.lexists(p/r["take"]) for p in self.folders.values()),
                        "Existing publication or changed cut")
                e.binding(self,k,r)
                r["volume"]="X"
        if self.blocked() or not controlled(self):
            if r["phase"]=="encode":
                r.pop("x_encoder")
                r.pop("x_reserved")
            return False
        # Same registered worker, clock, GPU and publisher. Skip only the
        # E-only adapters. No active placement budget means no disk transfers.
        super(e.EpisodeQueue,self).launch(k,r)
        return k in self.active

    def valid_result(self,row):
        if row.get("x_encoder"):
            key=row["take"].rpartition("-")[0]
            require(row["phase"] in ("encode","publish") and key in ENCODE,"Wrong native result")
            if row["phase"]=="encode":
                sealed(self,key,row)
        return super().valid_result(row)

    def issue(self):
        if self.blocked() or self.pending_plan or self.frozen:
            return
        self.hold={}
        if (self.foreign or self.loan or self.bridge_wait or self.deferred or self.control_error
                or not controlled(self) or self.encoder!="gpu" or self.root.anchor.upper()!="X:\\"
                or self.spill!=run.SPILL or self.state["batch"]!=c.t.BATCH
                or any(r.get("running") and k not in self.active for k,r in self.rows.items())):
            self.hold["local"]="仅限第五集，需确认 LANES 与在途状态"
            return
        rows=self.rows
        live=set(self.active)
        captures={k for k in live if rows[k]["phase"]=="capture"}
        pending=[k for k in WINDOW if k in ENCODE and k in rows and self.permitted(k)
                 and not rows[k].get("error") and not rows[k].get("failed_stage")
                 and (run.current("encode",rows[k]) and not rows[k].get("encoding_started")
                      or run.current("publish",rows[k]) and rows[k].get("episode_spill")==TAG)]
        pending.sort(key=lambda k:rows[k]["phase"]!="publish")
        ready=[k for k in WINDOW if k in self.ready and k in rows and self.permitted(k) and self.new_capture(k,rows[k])]
        ready.sort(key=lambda k:any((k in f.HISTORY)==(i in f.HISTORY) for i in captures))
        for k in (pending if live==captures else [])+ready:
            if self.blocked() or self.frozen:
                return
            r=rows[k]
            if r.get("e_spill"):
                require(r["phase"]=="publish" and r["e_spill"]==media.SHA and "x_encoder" not in r,
                        "Unfinished E encode requires separate review")
                with self.scope(lambda i:i==k or i in live):
                    e.gpu.SpillQueue.issue(self)
                if live!=set(self.active):
                    return
                continue
            try:
                if self.start_local(k,r):
                    return
                self.hold[k]="等待 X 盘空间、内存或空槽"
            except e.b.s.p.runtime.StateBusy:
                raise
            except (OSError,RuntimeError,ValueError,KeyError,TypeError) as exc:
                if k in self.active or r.get("running"):
                    raise
                self.hold[k]="待核 "+str(exc)[:160]
                self.event("local-claim-held",job=k,error=self.hold[k])


def install():
    f.install()
    require(checks.SHA==XCODE and checks.GPU==run.J/"encode/gpu/render-r04.py","Changed native GPU")
    checks.version()
    c.parent=parent
    c.s.v.repairs.RepairQueue=Local


def main():
    require(sys.argv[1:]==f.ARGS or sys.argv[1:]==["--status"],"Exact fifth episode arguments required")
    install()
    if "--status" not in sys.argv:
        require(controlled(SimpleNamespace(root=run.PROD,lanes=2))
                and not any(os.path.lexists(run.PROD/f) for f in ("STOP","DRAIN")),
                "Require LANES=2 and no stop or drain")
        c.s.clock.worker()
        c.s.v.clock.worker()
    return c.s.v.repairs.main()

