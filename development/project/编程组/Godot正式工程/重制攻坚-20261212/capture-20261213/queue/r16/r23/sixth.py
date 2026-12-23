"""Sixth episode. Keep the two original checkpoint histories separate."""
from pathlib import Path
from types import FunctionType,SimpleNamespace
import hashlib,os,sys,time
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r22"))
for name,pin in {
    "bgm70.py":"a6f6449dfbc18b70a73c6222085d46d2040c383839796ae0301f05429f2cf423",
    "music_pins.py":"aa08b54d257475ece41221974a5efac6359aaf4b1f5ea05b9b62d28af62c5fa6",
}.items():
    if hashlib.sha256((HERE.parent/"r22"/name).read_bytes()).hexdigest()!=pin:
        raise RuntimeError("Changed audio policy "+name)
import bgm70 as b
from bgm70 import x,c,e,f,run,require
from local_fifth import controlled,G,META,CAP_META,XCODE,checks
import run_primary
TAG="ab24b7941c64-episode-06-r23"
TEMPLATES=c.t.document(HERE/"templates.json","34b8d16838d23551e1a7801202c0ea30db69364bd7acdcb67357dda7368de905")
WINDOW=tuple(TEMPLATES)
ENCODE={k for k,v in TEMPLATES.items() if v["delivers"]}
SEEDS=set(WINDOW)-ENCODE
PARENTS={k:tuple(b.LEGACY[k][::2]) for k in ("common-074","common-075")}
ADAPTER=run.J/"encode/gpu/render-r08.py"
PIN="0376552c6f7a6d4784a958eb1c662320786b99c1266c127406447f1c4da220ba"
codec=f.media.base.pinned(ADAPTER,PIN)
require(codec.TAG==TAG and codec.SELF==PIN and len(WINDOW)==18 and len(SEEDS)==7
        and ENCODE==set(codec.ALLOWED)=={f"common-{i:03}" for i in range(76,86)}|{"common-084-alt-220"}
        and codec.TEMPLATES=={k:TEMPLATES[k]["sha"] for k in ENCODE}
        and TEMPLATES["common-076"]["parent"]=="common-075"
        and TEMPLATES["common-076-seed-213"]["parent"]=="common-074","Changed episode scope")
media=SimpleNamespace(codec=codec,SHA=PIN,named=f.media.named,checked=f.media.checked)


def install():
    x.install()
    # The fourth/fifth episode publisher remains read-only for historical items.
    f.old_parent=FunctionType(f.new_parent.__code__,dict(vars(c),OPEN=(*WINDOW,*PARENTS),
                              e=SimpleNamespace(TAG=f.TAG)))
    f.PARENTS=PARENTS
    f.TEMPLATES=e.TEMPLATES=TEMPLATES
    f.WINDOW=x.WINDOW=c.OPEN=f.z.WINDOW=e.ORDER=e.gpu.FIRST=WINDOW
    e.SCOPE=e.CAPTURE=set(WINDOW)
    e.SEEDS=f.SEEDS=SEEDS
    f.ENCODE=x.ENCODE=e.ENCODE=ENCODE
    f.HISTORY=SEEDS|{"common-084-alt-220","common-085"}
    x.TAG=f.TAG=e.TAG=TAG
    x.media=e.media=c.media=media
    e.gpu.ALLOWED=codec.ALLOWED


class Local(x.Local):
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
            require((k in SEEDS)==(f.z.scratch(self,k,r)==0),"Changed output plan")
            # The encoder is a separate claim. Every running take is already
            # charged in full by r20.available(), including its metadata.
            if ram<4*G or room["X"]<max(12*G,6*G+r["cap"]+CAP_META):
                return False
            r["capture_volume"]="X"
        else:
            require(k in ENCODE and r["phase"] in ("encode","publish")
                    and r["capture_volume"]=="X" and r.get("episode_origin")==TAG,"Wrong media job")
            busy=[i for i in self.active if self.rows[i]["phase"]!="capture"]
            if ram<5*G or len(busy)>=self.gpu_slots or any(self.rows[i]["phase"]!="encode" for i in busy):
                return False
            take=self.take(r)
            if (any(self.take(self.rows[i])==take for i in self.active) or (take/"STOP").exists()
                    or (take/"encode.lock").exists() and run_primary.locked(take/"encode.lock")):
                return False
            x.source(self,k,r)
            if r["phase"]=="encode":
                if busy and (time.monotonic()-self.active[busy[0]].start<self.spacing or
                             any(run.current("publish",self.rows[i]) for i in WINDOW if i in self.rows)):
                    return False
                cost=2*e.gpu.scratch(self,k,r)+META
                if room["X"]<max(8*G,(7 if busy else 6)*G+cost):
                    return False
                require(not r.get("x_encoder") and not r.get("encoding_started")
                        and codec.preflight(take)==k,"Not a first encode")
                e.binding(self,k,r)
                r.update(x_encoder=XCODE,x_reserved=cost)
            else:
                if room["X"]<max(8*G,6*G+META+r["size"]):
                    return False
                require(r["size"]>0 and run.digest(take/"encode.json")==r["encode_sha256"]
                        and not any(os.path.lexists(p/r["take"]) for p in self.folders.values()),
                        "Existing publication or changed cut")
                e.binding(self,k,r)
                r["volume"]="X"
        if self.blocked() or not controlled(self):
            if r["phase"]=="encode":
                r.pop("x_encoder")
                r.pop("x_reserved")
            return False
        super(e.EpisodeQueue,self).launch(k,r)
        return k in self.active

    def issue(self):
        if self.blocked() or self.pending_plan or self.frozen:
            return
        self.hold={}
        if (self.foreign or self.loan or self.bridge_wait or self.deferred or self.control_error
                or not controlled(self) or self.encoder!="gpu" or self.gpu_slots!=2 or self.root.anchor.upper()!="X:\\"
                or self.spill!=run.SPILL or self.state["batch"]!=c.t.BATCH
                or any(r.get("running") and k not in self.active for k,r in self.rows.items())):
            self.hold["sixth"]="仅限第六期，需确认 LANES 与在途状态"
            return
        rows=self.rows
        captures={k for k in self.active if rows[k]["phase"]=="capture"}
        pending=[k for k in WINDOW if k in ENCODE and k in rows and self.permitted(k)
                 and not rows[k].get("error") and not rows[k].get("failed_stage")
                 and (run.current("encode",rows[k]) and not rows[k].get("encoding_started")
                      or run.current("publish",rows[k]) and rows[k].get("episode_spill")==TAG)]
        pending.sort(key=lambda k:rows[k]["phase"]!="publish")
        ready=[k for k in WINDOW if k in self.ready and k in rows and self.permitted(k) and self.new_capture(k,rows[k])]
        ready.sort(key=lambda k:any((k in f.HISTORY)==(i in f.HISTORY) for i in captures))
        for k in pending+ready:
            if self.blocked() or self.frozen:
                return
            r=rows[k]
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


class Sixth(b.MusicOnly,Local):
    pass


def main():
    return b.episode_main(install,Sixth,WINDOW)
