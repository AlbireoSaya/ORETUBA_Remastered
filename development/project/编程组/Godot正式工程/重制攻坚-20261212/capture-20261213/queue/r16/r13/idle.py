"""One explicitly approved episode delivery per idle-time operation. Read only by default."""
import argparse
import hashlib
import json
import msvcrt
import os
from pathlib import Path
import re
import sys
from contextlib import ExitStack
from types import SimpleNamespace

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r12"))
sys.path.insert(0,str(HERE.parents[1]/"r07"))
for file,pin in ((HERE.parent/"r12/episodes.py","0ec9e122b42a10aef097c9ab7f35433267c51934f25f70dc08287e75c1a9bc55"),
                 (HERE.parents[1]/"r07/turnover.py","a428585c78961f8ab609df2187092c9df3db0818e4d97ed4ebc9b25c5497e062")):
    if hashlib.sha256(file.read_bytes()).hexdigest()!=pin:
        raise RuntimeError("Unexpected intake or lock policy")
import episodes as e
import turnover as old
import reclaim as rel
from episodes import media,run,require,t,ENCODE,RETAKES,CLOSED,TAG
e.install()
ROOT=run.PROD
DEST=media.base.FOLDER


def row_for(state,key):
    require(key in ENCODE and state["batch"]==t.BATCH and not state.get("runtime_errors")
            and not state.get("retry_sources"),"Wrong scope or unresolved route")
    row=state["r16_repairs" if key in RETAKES else "jobs"][key]
    name=row["take"]
    require(row["phase"] in ("review","accepted") and "released_bytes" not in row
            and re.fullmatch(re.escape(key)+"-[0-9a-f]{10}",name)
            and row.get("episode_spill")==TAG and row["e_spill"]==media.SHA and row.get("recorded") is True
            and row.get("owner")==t.BATCH and row.get("volume")==row["capture_volume"]=="E"
            and row.get("clock_worker")== (e.third.clock.WORKER if key in RETAKES else media.codec.WORKER)
            and not any(row.get(k) for k in ("external","invalidated_by","seed_blocked","failed_stage","running",
                         "error","release_error","review_error","encode_approval")),"Not a fresh episode delivery")
    source,receipt=media.codec.ALLOWED[key]
    require((not source or row["sha"]==source) and
            ((key in CLOSED and receipt==row["receipt_sha256"] and not row.get("episode_origin"))
             or (key not in CLOSED and row.get("episode_origin")==TAG)),"Foreign source or master")
    rows=list(state["jobs"].values())+list(state["r16_repairs"].values())+[h["row"] for h in state.get("history",[])]
    require(not any(r.get("running") for r in rows)
            and all(r is row or r.get("take")!=name and r.get("capture_path")!=row["capture_path"] for r in rows),
            "Active or duplicate take")
    return row


def report_for(row,stack,digest):
    path=ROOT/"reviews"/(row["take"]+".json")
    doc=old.verify(path,stack,digest)
    require(doc["reviewer"].strip().lower() not in ("","queue","/root/queue") and doc["evidence"].strip()
            and doc["take"]==row["take"] and doc["verdict"]=="pass" and doc.get("allow_cleanup") is True
            and doc.get("allow_duplicate_clip_cleanup",True) is True
            and doc["delivery_sha256"]==row["delivery_sha256"],"No independent approval to release scratch")
    if row["phase"]=="accepted":
        require(row["review_sha256"]==digest and row.get("allow_cleanup") is True,"Review superseded")
    return dict(row,phase="accepted",allow_cleanup=True,review_sha256=digest)


def lineage(state,key,row,stack):
    """Proof of the unmodified save path, including non-delivery ancestors."""
    visited={}
    def check(k,r,parents):
        require(k not in parents,"Dependency cycle")
        if k in visited:
            return visited[k]
        require(r.get("recorded") is True and r["phase"]!="rejected"
                and (r["phase"]!="failed" or r.get("failed_stage")=="encode")
                and not any(r.get(f) for f in ("invalidated_by","running","seed_blocked","review_error")),
                "Damaged parent "+k)
        name=r["take"]
        path=ROOT/"takes"/name
        if r.get("external"):
            require(k=="common-002" and Path(r["external"])==ROOT.parent/"first-r01"/k,"Unknown imported parent")
            path=Path(r["external"])
        else:
            require(r["owner"]==t.BATCH and re.fullmatch(re.escape(k)+"-[a-f0-9]{10}",name),"Changed recording identity")
        require(not os.path.lexists(path/"STOP"),"Stopped parent")
        source=old.verify(ROOT/"inputs"/(r["sha"]+".json"),stack,r["sha"])
        receipt=old.verify(path/"receipt.json",stack,r["receipt_sha256"])
        term=old.verify(path/"terminal.json",stack,receipt["terminal_sha256"])
        require(source==old.verify(path/"assignment.json",stack) and
                receipt["job_id"]==source["id"]==source["job_id"]==k.removeprefix("repair-")
                and receipt["package"]["Wingless.pck"]==source["release_pck_sha256"]==e.b.checks.PCK
                and receipt["terminal"]==term and term["code"]==0 and term["all_ages"] is True
                and receipt["closed"] is True and receipt["managed"] is True
                and receipt["status"]=="recorded_review_pending" and run.dependencies(source)==r["depends"],
                "Changed parent evidence "+k)
        for parent in r["depends"]:
            previous=check(parent,state["jobs"][parent],parents|{k})
            if parent==source.get("predecessor"):
                require(previous and source["entry"]["seed_files"]==previous,"Changed original checkpoint")
        files=receipt.get("checkpoint_files",[])
        require(bool(files)==bool(term.get("checkpoint_written")),"Incomplete checkpoint")
        for seed in files:
            f=Path(seed["path"])
            require(f.is_relative_to(path/"roaming") and f.as_posix().endswith("/"+Path(seed["relative"]).as_posix()),
                    "Unexpected seed path")
            old.verify(f,stack,seed["sha256"],binary=True)
        visited[k]=files
        return files
    check(key,row,set())
    return len(visited)


def plan(state,key,digest,stack=None):
    row=row_for(state,key)
    accepted=report_for(row,stack,digest)
    require(e.approval(ROOT,DEST,accepted,state["batch"])==key,"Review does not belong to this take")
    count=lineage(state,key,row,stack)
    name=row["take"]
    take=ROOT/"takes"/name
    dest=DEST/name
    require(not os.path.lexists(old.FOLDERS["X"]/name) and take.resolve(strict=True)==take
            and dest.resolve(strict=True)==dest,"Ambiguous published movie")
    rec=old.verify(take/"receipt.json",stack,row["receipt_sha256"])
    old.verify(take/"timeline.jsonl",stack,rec["timeline_sha256"],binary=True)
    spec=old.verify(take/"job.json",stack)
    proof=old.verify(take/"encode.json",stack,row["encode_sha256"])
    old.verify(take/"production.json",stack,proof["production_sha256"])
    require(proof["script_sha256"]==media.SHA and proof["master_sha256"]==rec["capture_sha256"]
            and spec["delivers"]==[rec["job_id"]] and old.verify(dest/"delivery.json",stack,row["delivery_sha256"])==row["delivery"],
            "Receipt drift")
    view=SimpleNamespace(state=state,rows=state["jobs"],root=ROOT,
                         take=lambda r:Path(r["external"]) if r.get("external") else ROOT/"takes"/r["take"])
    if key in RETAKES:
        require(row["repair_of"]==rec["job_id"] and row["original_sha256"]==state["jobs"][rec["job_id"]]["receipt_sha256"],"Wrong original")
        e.third.verify(view,row)
    else:
        e.s.v.ordinary(view,row)
        if key not in CLOSED:
            e.template(view,key,run.read(take/"assignment.json"))
    require(old.verify(media.codec.media_root(take)/"owner.json",stack)==media.codec.owner(take),"Changed media owner")
    segment=take/"segments"/rec["job_id"]
    old.verify(segment/"encode.json",stack)
    old.verify(segment/"qa.json",stack,proof["segments"][0]["qa_sha256"])
    parts=media.checked(take)
    require([part["id"] for part in parts]==[rec["job_id"]],"Foreign publication")
    part=parts[0]
    movie,=media.named.verify_existing(take,dest,parts)
    clip=media.codec.clip_path(take,part)
    require(movie.parent==dest and not movie.samefile(clip) and movie.name==media.named.filename(row["delivery"]["segments"][0])
            and clip==media.codec.E/name/"segments"/part["id"]/"clip.mp4","Not an independent copy")
    old.verify(movie,stack,part["sha256"],part["bytes"],binary=True)
    files=[(clip,part["sha256"],part["bytes"])]
    master=run.capture_path(take,rec)
    require(str(master)==row["capture_path"] and master.parent.name==name and master.name=="record.ogv"
            and master.stat().st_size==rec["capture_bytes"]>0,"Wrong master")
    if key not in CLOSED:
        files.insert(0,(master,rec["capture_sha256"],rec["capture_bytes"]))
    return files,accepted,count


def stop(take):
    require(not any(os.path.lexists(path) for path in (ROOT/"STOP",ROOT/"DRAIN",take/"STOP")),
            "Stop or drain requested")


def handle_all(stack,files):
    handles=[rel.checked_handle(stack,*args) for args in files]
    require(all(handles),"Scratch absent")
    return handles


def apply(key,digest):
    with ExitStack() as control:
        old.plain(ROOT/"controller.lock")
        lock=control.enter_context((ROOT/"controller.lock").open("rb"))
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        state=old.verified_state(ROOT)
        row=row_for(state,key)
        take=ROOT/"takes"/row["take"]
        stop(take)
        old.plain(take/"encode.lock")
        control.enter_context(old.closed_encoder(take))
        with ExitStack() as evidence:
            require(state==old.verified_state(ROOT,evidence),"Registry changed")
            files,accepted,count=plan(state,key,digest,evidence)
            with ExitStack() as scratch:
                handles=handle_all(scratch,files)
                stop(take)
                for handle in handles:
                    flag=rel.W.BOOL(1)
                    if not rel.kernel.SetFileInformationByHandle(handle,4,rel.C.byref(flag),rel.C.sizeof(flag)):
                        raise rel.C.WinError(rel.C.get_last_error())
            require(not any(os.path.lexists(f) for f,_,_ in files),"Disposition incomplete")
        require(state==old.verified_state(ROOT),"Concurrent registry change")
        accepted.update(released_bytes=sum(f[2] for f in files),episode_release_at=run.now())
        row.update(accepted)
        run.save(ROOT/"state.json",state)
        return dict(job=key,take=row["take"],verified_lineage=count,released_bytes=row["released_bytes"])


def main():
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument("job",choices=sorted(ENCODE))
    parser.add_argument("--apply",metavar="INDEPENDENT_REVIEW_SHA256")
    a=parser.parse_args()
    if a.apply is not None:
        require(re.fullmatch("[a-f0-9]{64}",a.apply),"Expected lowercase SHA-256")
        result=apply(a.job,a.apply)
    else:
        state=old.verified_state(ROOT)
        row=row_for(state,a.job)
        digest=run.digest(t.plain(ROOT/"reviews"/(row["take"]+".json")))
        files,_,count=plan(state,a.job,digest)
        for f,h,size in files:
            old.verify(f,None,h,size,binary=True)
        result=dict(mode="dry-run",job=a.job,take=row["take"],review_sha256=digest,
                    verified_lineage=count,eligible_bytes=sum(f[2] for f in files),released_bytes=0,
                    eligible_temporary_files=[str(f) for f,_,_ in files])
    print(json.dumps(result,ensure_ascii=False))


if __name__=="__main__":
    main()
