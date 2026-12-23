"""One drained batch. Original receipts remain the only save graph."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"r15"))
import named_queue as previous
from binding import run, t, named, require, checks, runtime, options

CATALOG=run.BASE/"routes-dev/annotation-468-r01/isolate.json"
CAT_SHA="e13cc52daa4b0eeebffb773fbd7229cd89d168330820f2f3e1b06a6243ca7ce6"
HOST=run.BASE/"host-dev/clock-r01"
WORKER="603653c48175f31ce21be0c22716d6d50cb0db4bd1360d949137a3ae4d48e105"
MANIFEST="31d4e51a2a60681a993e73581e8d667ad36f399ae872f4e2a5c6dd25b8b8b4d1"
OVERLAY="5f70c36717d88f5c8deb95f2f8c3586fb704860135fc72d7a190c93b96ed9b43"
AUTOLOAD="ee350a8695872ad9f7b74467eba76548e417c3ceee3696ed9cbde81bd2ca5a6b"
CLOCK_ID="j1-frame60-r01"
PINS={"worker.py":WORKER, "capture_clock.gd":AUTOLOAD,"clock.zip":OVERLAY}
PREFIX="repair-"
EXTRA_HOLD={"common-surge-044-050"}


def catalogue():
    plan=t.document(CATALOG,CAT_SHA)
    require(plan["batch"]==t.BATCH and plan["release_pck_sha256"]==checks.PCK
            and len(plan["jobs"])==8 and plan["keep_all_old_dependencies"] is True,"Wrong isolation list")
    key="common-surge-153-163"
    digest="74702ec0e5e83e015730862d1400c0936f163e96c3aa3829d0c8a3bfc8f98100"
    path=run.PROD/"inputs"/(digest+".json")
    plan["jobs"][key]=dict(sha=digest,input=str(path),entry=t.document(path,digest)["entry"],
            old_phase="failed",group="white_screen",delivers=["common-163"],
            take=str(run.PROD/"takes"/(key+"-3dc3a9c047")),
            timeline_sha256="1ef1de22dc189541290887b8526078d761c9dcdf5f48c405465180e3a5d0b297",
            receipt_sha256="bfd1c51d2d7956cf4b60b0df5214b1e7089cd8e8c2d8da4138cb070b3f509106")
    return plan


def worker():
    for name,digest in PINS.items():
        require(run.digest(t.plain(HOST/name))==digest,"Unverified capture package: "+name)
    return HOST/"worker.py"


def original(q,key,item):
    r=q.rows[key]
    take=q.take(r)
    require(q.state["batch"]==t.BATCH and r["sha"]==item["sha"]
            and r["receipt_sha256"]==item["receipt_sha256"] and take==Path(item["take"])
            and r["phase"]==item["old_phase"] and r["recorded"] is True
            and not any(r.get(k) for k in ("running","invalidated_by","seed_blocked"))
            and not (take/"STOP").exists(),"Old take no longer matches: "+key)
    path=q.root/"inputs"/(item["sha"]+".json")
    job=t.document(path,item["sha"])
    require(path==Path(item["input"]) and key==job["id"]==job["job_id"] and job["scope"]=="common"
            and job["release_pck_sha256"]==checks.PCK and job["entry"]==item["entry"]
            and job["delivers"]==item["delivers"]==[p["id"] for p in job["output_segments"]]
            and run.dependencies(job)==r["depends"],"Frozen assignment changed: "+key)
    receipt=t.document(take/"receipt.json",item["receipt_sha256"])
    require(receipt["job_id"]==key and receipt["status"]=="recorded_review_pending" and receipt["closed"]
            and receipt["timeline_sha256"]==item["timeline_sha256"] and receipt["terminal"]["code"]==0
            and receipt["terminal"]["all_ages"] is True,"Original recording not closed")
    return job


def check_source(q,key,item):
    job=original(q,key,item)
    for parent in run.dependencies(job):
        r=q.rows[parent]
        require(r.get("recorded") and r["phase"]!="rejected"
                and not any(r.get(n) for n in ("seed_blocked","invalidated_by")),"Unavailable predecessor")
    for seed in job["entry"].get("seed_files",[]):
        parent=q.rows[job["predecessor"]]
        path=Path(seed["path"])
        require(path.is_relative_to(q.take(parent)) and run.digest(t.plain(path))==seed["sha256"],
                "Source checkpoint changed")
    return job


def verify_clock(q,row):
    """Verify the exact launcher, mounted host, process proof and observed events."""
    take=q.take(row)
    receipt=t.document(take/"receipt.json",row.get("receipt_sha256"))
    job=t.document(q.root/"inputs"/(row["sha"]+".json"),row["sha"])
    require(receipt["job_id"]==job["job_id"]==job["id"] and receipt["launcher_sha256"]==WORKER
            and receipt["package"]["Wingless.pck"]==checks.PCK and receipt["frames_per_second"]==60
            and run.digest(t.plain(take/"executed.py"))==WORKER,"Wrong launcher, job or recording clock")
    observed=receipt["capture_clock"]
    host=take/"host"
    manifest=t.document(host/"clock-manifest.json",MANIFEST)
    require(manifest["id"]==CLOCK_ID and manifest["fps"]==60
            and manifest["overlay_sha256"]==run.digest(t.plain(host/"clock.zip"))==OVERLAY
            and manifest["autoload_sha256"]==run.digest(t.plain(host/"capture_clock.gd"))==AUTOLOAD
            and observed==dict(manifest,manifest_sha256=MANIFEST,
                proof_sha256=observed["proof_sha256"],events_sha256=observed["events_sha256"]),
            "Clock manifest mismatch")
    pid=t.document(take/"desktop.json",receipt["desktop_sha256"])["launch"]["pid"]
    proof=t.document(take/"clock.json",observed["proof_sha256"])
    require(proof==dict(id=CLOCK_ID,fps=60,pid=pid,overlay_sha256=OVERLAY,
                    loaded={n:s["patched_sha256"] for n,s in manifest["scripts"].items()})
            and pid==receipt["desktop"]["pid"],"Clock instance proof mismatch")
    data=t.plain(take/"clock-events.jsonl").read_bytes()
    require(sha256(data).hexdigest()==observed["events_sha256"],"Clock event digest mismatch")
    events=[json.loads(line) for line in data.splitlines()]
    require([v["event"] for v in events[:2]]==["mounted","instances"],"Incomplete clock proof")
    return receipt


def correction(item):
    require(item["group"] in ("annotation","age_intermission"),"Portrait correction not yet authorized")


def pending(q):
    return {k:dict(take=q.rows[k]["take"],segments=v["delivers"],reason=v["group"],
                   historical_phase=q.rows[k]["phase"],receipt_sha256=v["receipt_sha256"],
                   delivery_sha256=q.rows[k].get("delivery_sha256"),
                   replacement=q.rows.get(PREFIX+k,{}).get("take"),
                   phase=q.rows.get(PREFIX+k,{}).get("phase","held"))
            for k,v in q.plan["jobs"].items()}


def archive_indices(q):
    """Exclusive, byte-identical copies of the live indices before the first r16 snapshot."""
    if "r16_indices" in q.state:
        return
    folder=q.root/"pre-r16-indices"
    require(folder.resolve()==folder,"Redirected index archive")
    folder.mkdir(exist_ok=True)
    records={}
    paths={"delivery-index.json":q.root/"delivery-index.json"}
    for volume,root in q.folders.items():
        if root.exists():
            q.verify_folder(root)
            for name in ("成片索引.json","分章播放.m3u8"):
                paths[volume+"-"+name]=root/name
    for name,path in paths.items():
        data=t.plain(path).read_bytes()
        dest=folder/name
        if not dest.exists():
            with dest.open("xb") as f:
                f.write(data)
        require(t.plain(dest).read_bytes()==data,"Existing historical index differs")
        records[name]=sha256(data).hexdigest()
    q.state["r16_indices"]=records

