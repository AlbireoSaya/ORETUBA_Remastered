"""Fifth-episode idle release: existing verified r13 operation, narrower eligibility."""
from pathlib import Path
from types import SimpleNamespace
import hashlib,sys,os
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
for file,sha in (("r13/idle.py","2243165d4b0acff1d157235c4fa41d39e8bcc55a073da31f5c3049d504b45ed0"),
                 ("r18/fifth.py","4d276e6d098bd13e86bcfac25d191179ee9de7d115c959bbb67382b237393d09")):
    path=HERE.parent/file
    if path.resolve(strict=True)!=path or hashlib.sha256(path.read_bytes()).hexdigest()!=sha:
        raise RuntimeError("Changed release or episode implementation")
sys.path[:0]=[str(HERE.parent/name) for name in ("r18","r13")]
import fifth as f
from fifth import e,media,run,require
f.install()
# Load r13 with the already installed, narrower episode intake. Its lock,
# approval, QA, publication, lineage and handle checks stay unchanged.
install=e.install
try:
    e.install=lambda:None
    import idle as m
finally:
    e.install=install

# Omit every choice-bearing source and every endpoint connected to a later
# episode. No pure checkpoint or repair is ever eligible for this operation.
CHILD={
    "common-061":"common-062","common-062":"common-063","common-063":"common-064",
    "common-064":"common-065","common-068":"common-069","common-069":"common-070",
    "common-073":"common-075","common-073-alt-211":"common-074",
}
require(m.media is media and m.TAG==f.TAG and not m.CLOSED and not m.RETAKES
        and CHILD.keys()<=f.ENCODE and all([k for k,v in f.TEMPLATES.items() if v["parent"]==i]==[j]
        for i,j in CHILD.items()),"Unexpected dependency graph")
m.ENCODE=set(CHILD)
original=m.plan


def finished(state,key,row,stack):
    """Require actual downstream use of the exact parent save before approving any plan."""
    name=CHILD[key]
    child=state["jobs"].get(name,{})
    require(child.get("episode_origin")==f.TAG and child.get("owner")==e.t.BATCH
            and child.get("recorded") is True and child.get("phase") in ("review","accepted")
            and child.get("volume")==child.get("capture_volume")=="E" and child.get("e_spill")==media.SHA
            and child.get("episode_spill")==f.TAG and child.get("clock_worker")==media.codec.WORKER
            and child.get("depends")==[key] and child.get("take")!=row["take"]
            and not any(child.get(k) for k in ("running","error","failed_stage","invalidated_by",
                                               "seed_blocked","review_error","external","release_error")),
            "Downstream use unfinished or unresolved")
    take=m.ROOT/"takes"/child["take"]
    require(m.re.fullmatch(m.re.escape(name)+r"-[0-9a-f]{10}",child["take"])
            and m.re.fullmatch("[0-9a-f]{64}",child["sha"]) and take.resolve(strict=True)==take
            and not os.path.lexists(take/"STOP"),"Unexpected child")
    view=SimpleNamespace(state=state,rows=state["jobs"],root=m.ROOT,take=lambda r:m.ROOT/"takes"/r["take"])
    job=m.old.verify(take/"assignment.json",stack)
    require(job==m.old.verify(m.ROOT/"inputs"/(child["sha"]+".json"),stack,child["sha"]),"Changed downstream source")
    receipt=m.old.verify(take/"receipt.json",stack,child["receipt_sha256"])
    term=m.old.verify(take/"terminal.json",stack,receipt["terminal_sha256"])
    require(receipt["job_id"]==name and receipt==e.s.v.ordinary(view,child)
            and receipt["status"]=="recorded_review_pending" and receipt["closed"] is True
            and receipt["managed"] is True and receipt["terminal"]==term and term["code"]==0
            and term["all_ages"] is True,"Unverified downstream completion")
    e.template(view,name,job)


def approved(state,key,digest,stack=None):
    row=m.row_for(state,key)
    finished(state,key,row,stack)
    files,accepted,count=original(state,key,digest,stack)
    require([p.name for p,_,_ in files]==["record.ogv","clip.mp4"],"Unexpected temporary file list")
    return files,accepted,count


m.plan=approved
if __name__=="__main__":
    m.main()

