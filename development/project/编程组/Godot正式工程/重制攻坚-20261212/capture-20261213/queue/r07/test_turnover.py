"""Private artificial files. Stop at the locked plan, never set delete disposition."""
from contextlib import ExitStack
import msvcrt
import os
from pathlib import Path
from uuid import uuid4

from turnover import BATCH, ERRORS, locked_plan, summary
from run import BASE, digest, read, save

KEY = "synthetic"
NAME = KEY+"-0123456789"
PART = "fake"
FILENAME = "fake synthetic.mp4"


def build(base):
    root = base/"production"
    folder = base/"X"/("批次-"+BATCH)
    dest = folder/NAME
    take = root/"takes"/NAME
    seg = take/"segments"/PART
    for path in (root/"reviews",root/"inputs",dest,seg):
        path.mkdir(parents=True)
    (root/"controller.lock").touch()
    (take/"encode.lock").touch()
    (folder/"batch.id").write_text(BATCH)
    job = dict(id=KEY,job_id=KEY,release_pck_sha256="a"*64,delivers=[PART])
    save(take/"assignment.json",job)
    save(take/"job.json",job)
    frozen = digest(take/"assignment.json")
    save(root/"inputs"/(frozen+".json"),job)
    master = take/"record.ogv"
    master.write_bytes(b"simulated original")
    (take/"timeline.jsonl").write_bytes(b"{}\n")
    (take/"engine.log").write_bytes(b"mock")
    save(take/"desktop.json",{})
    term = dict(code=0,all_ages=True)
    save(take/"terminal.json",term)
    receipt = dict(job_id=KEY,status="recorded_review_pending",closed=True,managed=True,terminal=term,
        package={"Wingless.pck":job["release_pck_sha256"]},capture_sha256=digest(master),
        capture_bytes=master.stat().st_size,terminal_sha256=digest(take/"terminal.json"),
        timeline_sha256=digest(take/"timeline.jsonl"),desktop_sha256=digest(take/"desktop.json"))
    save(take/"receipt.json",receipt)
    part = dict(id=PART,kind="story",start_frame=0,end_frame_exclusive=60)
    proof = dict(closed=True,runtime_receipt_sha256=digest(take/"receipt.json"),
                 capture_sha256=digest(master),job_sha256=digest(take/"job.json"),
                 engine_log_sha256=digest(take/"engine.log"),segments=[part])
    save(take/"production.json",proof)
    clip = seg/"clip.mp4"
    clip.write_bytes(b"not an actual movie")
    (dest/FILENAME).write_bytes(clip.read_bytes())
    qa = dict(qualified=True,clip_sha256=digest(clip))
    save(seg/"qa.json",qa)
    piece = dict(part,sha256=digest(clip),bytes=clip.stat().st_size,frames=60,audio_samples=48000,
                 qa_sha256=digest(seg/"qa.json"),path=clip.relative_to(take).as_posix())
    save(seg/"encode.json",dict(piece,ok=True,segment=part,production_sha256=digest(take/"production.json")))
    report = dict(ok=True,segments=[piece],pck=job["release_pck_sha256"],master_sha256=digest(master),
                  production_sha256=digest(take/"production.json"))
    save(take/"encode.json",report)
    delivery = dict(take=NAME,encode_sha256=digest(take/"encode.json"),
                    segments=[dict(piece,path=FILENAME,title="synthetic")])
    save(dest/"delivery.json",delivery)
    save(root/"delivery-index.json",[dict(delivery["segments"][0], path=str(dest/FILENAME),
         job=KEY,take=NAME,state="通过")])
    sha = digest(dest/"delivery.json")
    review = dict(reviewer="SYNTHETIC FIXTURE ONLY",evidence="no production reference",verdict="pass",
                  take=NAME,delivery_sha256=sha,allow_cleanup=False,allow_duplicate_clip_cleanup=True)
    save(root/"reviews"/(NAME+".json"),review)
    row = dict(phase="accepted",depends=[],owner=BATCH,take=NAME,volume="X",sha=frozen,recorded=True,
               size=piece["bytes"],delivery=delivery,delivery_sha256=sha,encode_sha256=delivery["encode_sha256"],
               receipt_sha256=proof["runtime_receipt_sha256"],review_sha256=digest(root/"reviews"/(NAME+".json")),
               capture_volume="X",capture_path=str(master),allow_cleanup=False)
    save(root/"state.json",dict(version=1,batch=BATCH,jobs={KEY:row}))
    return root,dict(X=folder),sha


def main():
    base = BASE/"queue-dev"/("turnover-"+uuid4().hex[:10])
    base.mkdir()
    print(base,flush=True)
    root,folders,sha = build(base)
    take=root/"takes"/NAME
    clip=take/"segments"/PART/"clip.mp4"
    size=clip.stat().st_size
    state=read(root/"state.json")
    assertions=[]
    def plan():
        with ExitStack() as stack:
            items = locked_plan(stack,root,folders,KEY,sha)
            assert len(items)==1 and items[0][0]==clip and items[0][2]==size
    def held(label):
        try:
            plan()
        except ERRORS:
            assertions.append(label)
            return
        raise AssertionError("Should refuse "+label)
    result=summary(root,folders)
    assert result["duplicate_bytes"]==result["approved_bytes"]==size and result["released_bytes"]==0
    plan()
    for key,value in (("phase","review"),("phase","failed"),("phase","seed"),("external","other"),
                     ("owner","old"),("running",dict(pid=100)),("invalidated_by","bad origin"),
                     ("release_error","conflict"),("take","../unsafe"),("review_sha256","0"*64),("receipt_sha256",None),("review_sha256",None)):
        bad=read(root/"state.json")
        bad["jobs"][KEY][key]=value
        save(root/"state.json",bad)
        held(key+"="+str(value))
        save(root/"state.json",state)
    review=root/"reviews"/(NAME+".json")
    old=read(review)
    save(review,dict(old,allow_duplicate_clip_cleanup=False))
    bad=read(root/"state.json")
    bad["jobs"][KEY]["review_sha256"]=digest(review)
    save(root/"state.json",bad)
    held("no clip permission")
    save(review,old)
    save(root/"state.json",state)
    for item in (root/"controller.lock", take/"encode.lock"):
        with item.open("r+b") as stream:
            msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
            held(item.name)
    with clip.open("rb"):
        held("other reader")
    for item in (root/"delivery-index.json",folders["X"]/NAME/FILENAME,clip,take/"record.ogv",take/"segments"/PART/"qa.json"):
        original=item.read_bytes()
        item.write_bytes(b"!"*len(original))
        held(item.name+" changed")
        item.write_bytes(original)
    plan()
    # Keep both test links on disk. Never remove data even in this negative test.
    os.link(clip,base/"alias.mp4")
    held("shared link")
    assert clip.exists() and (take/"record.ogv").exists()
    save(base/"result.json",dict(positive="lock and verify only",rejected=assertions,
                                disposition_calls=0,bytes_released=0,real_job=False))
    print("PASS",len(assertions))

if __name__=="__main__":
    main()
