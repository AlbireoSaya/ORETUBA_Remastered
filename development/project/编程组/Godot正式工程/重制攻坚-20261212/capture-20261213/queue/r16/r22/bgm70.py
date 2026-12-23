"""Queue-side recording contract. New ordinary takes always use the BGM70 host."""
from pathlib import Path
from types import FunctionType, SimpleNamespace
from contextlib import contextmanager
import hashlib, json, os, re, sys, runpy
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r21"))
if hashlib.sha256((HERE.parent/"r21/tail.py").read_bytes()).hexdigest()!="b650ce89a8ecfc909a302514197ad0bc64273c48fd2bf8f7f75fe1ee59d92ad8":
    raise RuntimeError("Unexpected r21 controller")
import tail as base
from tail import run,x,c,e,f,require
from music_pins import PINS,MANIFEST,ID,HOST
LEGACY=c.t.document(HERE/"legacy.json","5fe0b11d025b9a77c8e76ea6f5ff2a56665060e561e144ff0570d8dc3f4c8697")
require(len(LEGACY)==101 and set(f.WINDOW)<=LEGACY.keys(),"Incomplete cutoff")
require(run.digest(HERE.parent/"policy.py")=="d80d65715e8e7e98e9a537dfb11f188a85799dc3b730b364f69e6e2a5359d73a","Unexpected clock verifier")
legacy=SimpleNamespace(**runpy.run_path(str(HERE.parent/"policy.py")))
WORKER=PINS["worker.py"]
new_env=dict(vars(legacy),HOST=HOST,PINS=PINS,WORKER=WORKER,MANIFEST=MANIFEST,CLOCK_ID=ID,
             OVERLAY=PINS["clock.zip"],AUTOLOAD=PINS["capture_clock.gd"])
worker=FunctionType(legacy.worker.__code__,new_env)
clock_proof=FunctionType(legacy.verify_clock.__code__,new_env)
host=SimpleNamespace(**runpy.run_path(str(worker())))
require(host.CLOCK["id"]==ID and host.BGM_ID=="j1-story-bgm70-r02"
        and {"np:bgm:0","np:bgm:1"}<=host.RAW_MUSIC and host.BGM_BUSES=={"J1Music70":"FormalMusic","J1MusicRaw70":"Master"}
        and hashlib.sha256((json.dumps(host.CLOCK,ensure_ascii=False,sort_keys=True,indent=2)+"\n").encode()).hexdigest()==MANIFEST,
        "Incompatible recording package")


def ordinary(q,row):
    """Legacy credentials are read-only. Never promote an old take by its job id."""
    take=q.take(row)
    key,_,suffix=take.name.rpartition("-")
    require(q.state["batch"]==row["owner"]==c.t.BATCH and not row.get("external")
            and take==q.root/"takes"/row["take"] and re.fullmatch("[a-f0-9]{10}",suffix),
            "Unbound ordinary take")
    if key in LEGACY:
        require(row["recorded"] is True and row["clock_worker"]==legacy.WORKER
                and [row["take"],row["sha"],row["receipt_sha256"]]==LEGACY[key],"Legacy cutoff mismatch")
        rec=legacy.verify_clock(q,row)
        require("capture_bgm" not in rec,"Historical take has a new audio assertion")
        return rec
    require(row["clock_worker"]==WORKER and not key.startswith("repair-"),"BGM70 launcher required")
    rec=clock_proof(q,row)
    require(key==rec["job_id"] and rec["terminal"]==c.t.document(take/"terminal.json",rec["terminal_sha256"])
            and run.digest(c.t.plain(take/"host/override.cfg"))==rec["override_sha256"],
            "BGM evidence refers to another take or track list")
    proof=host.verify_bgm(take,rec)
    require(proof==rec["capture_bgm"] and proof["id"]==host.BGM_ID and proof["linear"]==0.7
            and proof["buses"]==host.BGM_BUSES and proof["events_sha256"]==rec["capture_clock"]["events_sha256"]
            and type(proof["routes"]) is int and proof["routes"]>=0,"Missing music routing proof")
    return rec


def checked_preflight(codec):
    """Same X preflight as r20. Keep the r05 evidence/storage checks, r06 route
    template and r07 episode claim, replacing only the legacy recorder gate.
    This never calls the E renderer or authorizes a retry.
    """
    module=codec.preflight.__globals__
    def music_admission(take):
        take=codec.checked_take(take)
        key=take.name.rpartition("-")[0]
        require(take.parent==codec.JOBS/"production/takes" and key not in LEGACY
                and key in codec.TEMPLATES and codec.ALLOWED[key]==(None,None),"Not a new episode job")
        root=take.parent.parent
        state=codec.read(root/"state.json")
        r=state["jobs"][key]
        require(re.fullmatch("[a-f0-9]{64}",r["sha"]) and not any(r.get(f) for f in
                ("seed_blocked","invalidated_by","error","failed_stage","review_error","release_error")),"Blocked job")
        validate=FunctionType(codec._native.__code__,dict(module,ALLOWED={key:(r["sha"],r["receipt_sha256"])}))
        require(validate(take)==key,"Wrong recorded take")
        job=codec.read(take/"assignment.json")
        require(job["delivers"]==[key],"Wrong output segment")
        codec.template(key,job)
        ordinary(SimpleNamespace(root=root,state=state,take=lambda _:take),r)
        return key
    admit=FunctionType(codec.admission.__code__,dict(module,_episode_admission=music_admission))
    original=FunctionType(codec.preflight.__code__,dict(module,admission=admit))
    return lambda take:original(take,False)


class MusicOnly:
    """Put this first in the MRO of subsequent X episode controllers."""
    def permitted(self,key):
        row=self.rows.get(key,{})
        return (key in self.music_window and key not in LEGACY and not key.startswith("repair-") and "e_spill" not in row
                and not row.get("repair_of") and not row.get("external") and super().permitted(key))

    def register(self,path,job):
        if job["id"] in self.music_window and job["id"] not in LEGACY:
            return super().register(path,job)

    def start_local(self,k,r):
        require(self.permitted(k) and "e_spill" not in r and not r.get("external"),"Historical or foreign dispatch")
        if r["phase"]=="capture":
            require(self.new_capture(k,r) and not r.get("clock_worker")
                    and e.p.WORKER==WORKER and e.p.worker is worker,"No recorder fallback")
        else:
            ordinary(self,r)
        return super().start_local(k,r)


class Default(MusicOnly,base.Tail):
    pass


def install_policy(controller,window):
    """After the pinned X route install, bind the actual clock chosen per take.
    The parent and source checks are synchronous. Never modify codec files,
    historical receipts or the render-r07 module's own globals.
    """
    require(issubclass(controller,MusicOnly) and e.p.WORKER==legacy.WORKER
            and c.media is x.media and c.media.codec.WORKER==legacy.WORKER,"Unexpected queue policy")
    require(window and set(window)<=set(x.WINDOW) and set(window)<=set(e.TEMPLATES)
            and all(not k.startswith("repair-") for k in window),"Route whitelist mismatch")
    controller.music_window=frozenset(window)
    codec=c.media.codec
    prev_parent,prev_source=c.parent,x.source

    @contextmanager
    def launcher(r):
        expected=legacy.WORKER if r["take"].rpartition("-")[0] in LEGACY else WORKER
        require(r["clock_worker"]==expected,"Wrong recorder generation")
        original=codec.WORKER
        try:
            codec.WORKER=expected
            yield
        finally:
            codec.WORKER=original

    def parent(q,key,job):
        # The underlying check also calls ordinary() on the predecessor.
        with launcher(q.rows[job["predecessor"]]):
            return prev_parent(q,key,job)

    def source(q,key,r):
        ordinary(q,r)
        with launcher(r):
            return prev_source(q,key,r)

    e.p.worker,e.p.WORKER=worker,WORKER
    e.s.v.ordinary=ordinary
    c.parent,x.source=parent,source
    codec.preflight=checked_preflight(codec)
    c.s.v.repairs.RepairQueue=controller


CUTOFF=frozenset(f.WINDOW)
WINDOW=frozenset((base.ALT,base.LAST))


def check(window=WINDOW):
    state=c.t.document(run.PROD/"state.json")
    q=SimpleNamespace(root=run.PROD,state=state,take=lambda r:run.PROD/"takes"/r["take"])
    rows=state["jobs"]|state["r16_repairs"]
    for key in LEGACY:
        ordinary(q,rows[key])
    pending=[]
    for key in sorted(set(window)-LEGACY.keys()):
        row=rows.get(key,{})
        if row.get("recorded"):
            require(row["take"].rpartition("-")[0]==key,"Different registered job")
            ordinary(q,row)
        if not row or row.get("phase") in ("capture","encode","publish"):
            pending.append(key)
    return dict(default_host=str(worker()),worker_sha256=WORKER,clock=ID,linear=0.7,
                historical_ordinary=len(LEGACY),fifth_closed=len(CUTOFF),
                pending=pending)


def episode_main(install_route,controller,window):
    """An approved route module supplies fixed parameters, never a CLI job list."""
    args=sys.argv[1:]
    require(args in (["--check"],["--status"],f.ARGS),"Expected --check or exact r21 arguments")
    install_route()
    install_policy(controller,window)
    result=check(window)
    if args!=f.ARGS or not result["pending"]:
        print(json.dumps(result,ensure_ascii=False))
        return 0
    require(x.controlled(SimpleNamespace(root=run.PROD,lanes=2)) and
            not any(os.path.lexists(run.PROD/v) for v in ("STOP","DRAIN")),"Check lanes and stop markers")
    c.s.clock.worker()
    c.s.v.clock.worker()
    return c.s.v.repairs.main()


def main():
    return episode_main(base.install,Default,WINDOW)
