"""Use the closed first 073 as a sizing observation for one future encode only."""
from pathlib import Path
from types import FunctionType,SimpleNamespace
import hashlib,sys,os
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r20"))
if hashlib.sha256((HERE.parent/"r20/local_fifth.py").read_bytes()).hexdigest()!="cb718bb9e1f1a446a142d7774843e817171d1ee9b1bdb6ffa7b8989ecf99aa09":
    raise RuntimeError("Unexpected base controller")
import local_fifth as x
from local_fifth import run,c,e,f,G,require
SAMPLE="common-073"
ALT="common-073-alt-211"
LAST="common-074"
SCENE="OT:s02_06h.sob"
SOURCE="20d55f35a0a2dbedb16c19bace66154f43faf9026b060a016866c122d9bd7fe6"
TAKE="common-073-760d307e52"


def measured(q,target):
    r=q.rows[SAMPLE]
    require(r["take"]==TAKE and r["sha"]==SOURCE and r["recorded"] is True
            and r["phase"] in ("review","accepted") and r["capture_volume"]==r["volume"]=="X"
            and r["episode_origin"]==r["episode_spill"]==f.TAG and r["x_encoder"]==x.XCODE
            and not any(r.get(n) for n in ("failed_stage","error","review_error","invalidated_by","seed_blocked",
                                          "running","external","released_bytes","release_error")),"Not the original 073")
    take=q.take(r)
    x.source(q,SAMPLE,r)
    src=q.input_for_hold(r)
    c.template(q,SAMPLE,src)
    require(src==c.t.document(take/"assignment.json"),"Changed 073 assignment")
    rec=e.s.v.ordinary(q,r)
    term=c.t.document(take/"terminal.json",rec["terminal_sha256"])
    video,audio=rec["media"]["video"],rec["media"]["audio"]
    n=video["duration_ts"]
    require(rec["terminal"]==term and rec["closed"] is True and rec["managed"] is True
            and rec["status"]=="recorded_review_pending" and term["code"]==0 and term["all_ages"] is True
            and not any(rec.get(k) for k in ("forced_stop","stop_notice","storage_notice"))
            and term["checkpoint_written"] is True and term["scenes"]==[SCENE.split(":")]
            and term["completed_lines"]=={SCENE:251} and term["last_completed_by_scene"]=={SCENE:"line-781"}
            and term["captured_lines"]==251 and term["fps"]==rec["frames_per_second"]==60
            and video["time_base"]=="1/60" and audio["time_base"]=="1/48000"
            and type(n) is int and n==term["closed_frame"]+1==term["frame"]+1
            and 0<=term["start_frame"]<term["end_frame_exclusive"]<=n<=5691*60
            and audio["duration_ts"]==800*n and src["capture_start"]==target["capture_start"]==SCENE.split(":")
            and src["min_dialogue"]==target["min_dialogue"]==251
            and src["required_last_lines"]==target["required_last_lines"]=={SCENE:"line-781"}
            and src["max_bytes"]==target["max_bytes"]==5367000000
            and src["max_raster_seconds"]==target["max_raster_seconds"]==5691,
            "Different timeline or chapter")
    for item in rec["checkpoint_files"]:
        file=Path(item["path"])
        require(file.is_relative_to(take/"roaming") and run.digest(c.t.plain(file))==item["sha256"],"Changed 073 save")
    # Reproduce the actual r20 live encode reservation from full master frames.
    double=2*(G+((n*5+239)//240)*1_200_000)+x.META
    require(rec["checkpoint_files"] and double==r["x_reserved"],"No matching 073 reservation")
    return double+2*60*1_200_000


def capture_scratch(q,k,row):
    full=f.z.scratch(q,k,row)
    if (k!=ALT or row["phase"]!="capture" or q.active or q.ready!={ALT}
            or any(r.get("running") for r in q.rows.values())
            or any(not q.rows.get(i,{}).get("recorded") or q.rows[i]["phase"] not in ("seed","review","accepted","failed")
                   for i in f.WINDOW if i not in (ALT,LAST))
            or LAST in q.rows or row.get("take") or row.get("attempts") or row.get("recorded")
            or not q.new_capture(k,row) or q.rows[k] is not row or q.state["batch"]!=c.t.BATCH):
        return full
    try:
        target=q.input_for_hold(row)
        c.template(q,k,target)
        return min(full,measured(q,target))
    except e.b.s.p.runtime.StateBusy:
        raise
    except (OSError,RuntimeError,ValueError,TypeError,KeyError,AttributeError,OverflowError):
        return full


# Bind only the capture forecast name used by r20.start_local. Real encoding
# still uses the actual new take via e.gpu.scratch and charges both copies.
native=x.Local.start_local
local=FunctionType(native.__code__,dict(vars(x),f=SimpleNamespace(SEEDS=f.SEEDS,z=SimpleNamespace(
    scratch=capture_scratch))),closure=native.__closure__)


class Tail(x.Local):
    def permitted(self,k):
        return k in (ALT,LAST) and super().permitted(k)

    def register(self,path,job):
        if job["id"] in (ALT,LAST):
            super().register(path,job)

    def start_local(self,k,r):
        if k==ALT and r["phase"]=="capture":
            return local(self,k,r)
        return super().start_local(k,r)


def install():
    x.install()
    c.s.v.repairs.RepairQueue=Tail


def main():
    require(sys.argv[1:]==f.ARGS or sys.argv[1:]==["--status"],"Exact fifth episode arguments required")
    install()
    if "--status" not in sys.argv:
        require(x.controlled(SimpleNamespace(root=run.PROD,lanes=2))
                and not any(os.path.lexists(run.PROD/v) for v in ("STOP","DRAIN")),"Check lanes or stop markers")
        c.s.clock.worker()
        c.s.v.clock.worker()
    return c.s.v.repairs.main()
