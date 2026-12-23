"""Resume only 041 through 059. Successful captures and encode verdicts are separate."""
import hashlib,json,os,re,sys
from pathlib import Path
from copy import deepcopy
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r12"))
if hashlib.sha256((HERE.parent/"r12/episodes.py").read_bytes()).hexdigest()!="0ec9e122b42a10aef097c9ab7f35433267c51934f25f70dc08287e75c1a9bc55":
    raise RuntimeError("Episode controller changed")
import episodes as e
from episodes import require,t,run,media,s

KEY="common-041"
PARENT="common-040"
FIRST="9b1660da567f8ce330023d94cd0277eecbf3230bdf8db88686ac8bf24b185d2a"
UNSTARTED="2aceb3f9f9a1035f0ebd7b8ca8708661ea7bbc26c44cdfdc077c5dd936aa7c82"
RECEIPT="a469c604985ed074d9f6ff3f9241e1a0e04a30a52ac80b704aa56d6be3da123c"
OPEN=tuple(f"common-{n:03}" for n in range(41,60))
MARK="r14_preserved_unstarted_041"
ARGS=["--lanes","9","--vsync","disable","--encoder","gpu","--gpu-slots","2","--continue-main"]
prior=e.template


def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def parent(q,key,job):
    name=job["predecessor"]
    r=q.rows[name]
    require(key in OPEN and (name==PARENT if key==KEY else name in OPEN)
            and r.get("recorded") is True and r.get("owner")==t.BATCH and r.get("episode_origin")==e.TAG
            and r.get("clock_worker")==media.codec.WORKER and re.fullmatch(re.escape(name)+"-[0-9a-f]{10}",r["take"])
            and not any(r.get(flag) for flag in ("seed_blocked","invalidated_by","external","review_error"))
            and (r["phase"] in ("seed","review","accepted","encode","publish") and not r.get("failed_stage")
                 or r["phase"]=="failed" and r.get("failed_stage")=="encode" and not r.get("running")
                 and r.get("e_spill")==media.SHA and r.get("episode_spill")==e.TAG and r.get("encoding_started") is True),
            "No trustworthy closed capture")
    if key==KEY:
        require(r["take"]=="common-040-a1241d2cff" and r["receipt_sha256"]==RECEIPT,"Different predecessor for 041")
    take=q.take(r)
    require(take==q.root/"takes"/r["take"] and take.resolve(strict=True)==take
            and not os.path.lexists(take/"STOP"),"Changed/stopped recording")
    source=t.document(q.root/"inputs"/(r["sha"]+".json"),r["sha"])
    receipt=s.v.ordinary(q,r)
    term=t.document(take/"terminal.json",receipt["terminal_sha256"])
    require(source==t.document(take/"assignment.json") and source["job_id"]==source["id"]==receipt["job_id"]==name
            and receipt["closed"] is True and receipt["managed"] is True
            and receipt["status"]=="recorded_review_pending" and not any(receipt.get(k) for k in
                ("storage_notice","forced_stop","stop_notice"))
            and term==receipt["terminal"] and term["code"]==0 and term["all_ages"] is True
            and term["checkpoint_written"] is True and receipt["checkpoint_files"],
            "Checkpoint did not close cleanly")
    return take,receipt


def template(q,key,job):
    require(key in OPEN and key==job["job_id"]==job["id"],"Out-of-window job")
    take,receipt=parent(q,key,job)
    if q.rows[job["predecessor"]]["phase"]!="failed":
        return prior(q,key,job)
    # An encode-only failure is NOT a visual approval. Verify the frozen source
    # and the same actual parent save and first-step rules as the original route.
    obj=dict(job,entry=dict(job["entry"]))
    seeds=obj["entry"].pop("seed_files")
    observed=obj.pop("expected_first_steps",None)
    end=receipt["terminal"]["end_reference"]
    expected={":".join(job["capture_start"]):end["step"]} if [end["source"],end["scene"]]==job["capture_start"] and end.get("step") else None
    require(digest(obj)==e.TEMPLATES[key]["sha"] and observed==expected and seeds==receipt["checkpoint_files"]
            and job["delivers"]==[i["id"] for i in job["output_segments"]]==([] if key in e.SEEDS else [key]),
            "Different assignment, first step or seed list")
    for item in seeds:
        path=Path(item["path"])
        require(path.is_relative_to(take/"roaming") and path.resolve(strict=True)==path
                and run.digest(t.plain(path))==item["sha256"],"Changed source checkpoint")


def reopen(q):
    require(q.state["batch"]==t.BATCH and KEY in q.rows,"Missing 041 assignment")
    row=q.rows[KEY]
    if MARK in q.state:
        require(digest(q.state[MARK])==UNSTARTED and row["sha"]==FIRST and row["episode_origin"]==e.TAG,
                "Unrecognized 041 history")
        return False
    require(digest(row)==UNSTARTED and row["sha"]==FIRST and row["attempts"]=={}
            and not row.get("take") and not row.get("running") and not row.get("recorded")
            and not any(k in q.rows for k in OPEN[1:])
            and not any((q.root/"takes").glob(KEY+"-*"))
            and not any(k in q.state.get("approved_retries",{}) for k in OPEN),
            "Not the original unstarted claim")
    template(q,KEY,q.input_for_hold(row))
    q.state[MARK]=deepcopy(row)
    row.pop("error")
    row.pop("failed_stage")
    row["phase"]="capture"
    return True


class Continuation(e.EpisodeQueue):
    def add_repairs(self):
        require(not self.selected and not self.selected_keys,"No retakes allowed")

    def recover(self,retries):
        require(not retries and not self.selected and not self.selected_keys,"No retries or retakes")
        super().recover([])
        if reopen(self):
            run.save(self.state_file,self.state)
            self.event("unstarted-041-restored",job=KEY,sha=FIRST,previous=UNSTARTED)

    def managed(self,key):
        return key in OPEN and super().managed(key)

    def register(self,path,job):
        if job["id"] in OPEN:
            super().register(path,job)


def install():
    e.FIX=()
    e.CAPTURE=e.SCOPE=set(OPEN)
    e.ORDER=OPEN
    e.template=template
    e.install()
    s.v.repairs.RepairQueue=Continuation


def main():
    require(sys.argv[1:]==ARGS or sys.argv[1:]==["--status"],"Exact resume arguments required")
    install()
    if "--status" not in sys.argv:
        require(not any(os.path.lexists(run.PROD/k) for k in ("STOP","DRAIN")),"STOP/DRAIN active")
        s.clock.worker()
        s.v.clock.worker()
    return s.v.repairs.main()
