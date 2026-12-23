"""Read-only trust checks for the four failures of this batch. Never signs an approval."""
from hashlib import sha256
import json
from pathlib import Path
import stat

import run
from run import require
import run_primary as base

BATCH = "ab24b7941c64"
ROUTE = "common-017"
RATE = "common-surge-210-214"
PLAN = "6c8b2bf78a1482eab0d950bc268e32ae85a20279c210fe01333ee6ba7d2c2552"
RATE_SCRIPT = run.J/"encode/gpu/render-r03.py"
RATE_SHA = "8e2ab7781f8956cb216d5678b3c74acf057f45bf826a8470e58180ab3918d96a"
REVIEW = run.ROOT/"临时/全年龄正式分章录制-20261211/独审"
# id -> (take suffix, failure receipt digest). Each receipt also binds the old job.
KNOWN = {
    ROUTE: ("276a97b204","c37be87cd012657dd1b764dcc7fe3ffb3cb605c61dd10f20ad71ab1521e705dc"),
    RATE: ("11c3c72cc6","1bfe34541b19bd86d3245998a10aca18f2072988ec836afaddca856a3b519349"),
    "common-197": ("f95f742dc3","fe050cc1089d316dab5266403c2b4323d6c70c2401c8f9e7b514f789a3fa2ee1"),
    "common-232-alt-585": ("96e71431f2","f7f8fbecf642412a9ee7009be6deac5347e5b4d73d12a16f14a7de8f1ce62a58"),
}
OLD = {
    ROUTE: "4e3c2b472f5411811d112228166adc6307125ead48f069e7727242911f008a3c",
    RATE: "29dcb2849e12c5bebe1a40bd0d93a9528939f5624d483470d1c2cec464b2aafe",
    "common-197": "9ff75c38ad07765af2b6d600753af98a41d4288a3e2bc5cddf75767f1d79f2da",
    "common-232-alt-585": "b921569dbf0722eba5f11a3567ca5c33b23c59e36165ca5ea416048068640b60",
}


FIXES = {
    ROUTE: (PLAN,"2f117a04e2d134b5fb462d5aa5a625845364d157323386b5180f7503cbdc4dcd"),
    RATE: (RATE_SHA,"839967af9eb9145d062628d10bd1fab8061667298ffe218e5d298553082f0ce3"),
    "common-197": ("b9fd9895c8e7512d56c75be0cff0654b8dfef157d4aa92df5c1bf7a4daf6fb0d",
                   "6102ef49d2111c09756338ea8b3b6f0cb08e4146a67a69d49f70abb005384122"),
    "common-232-alt-585": ("e3512e13134e53d8340bbf20c92cd5baba30e2ee0e960aadedf0ce8989de22f7",
                           "087888d08bb9aeca68ac98bfcab3dd705b2d74502367e344a2fdd24d37c5fde5"),
}


def plain(path):
    info = path.lstat()
    require(path.resolve(strict=True)==path and stat.S_ISREG(info.st_mode) and info.st_nlink==1
            and not getattr(info,"st_file_attributes",0)&stat.FILE_ATTRIBUTE_REPARSE_POINT,
            "Unsafe file: "+path.name)
    return path


def document(path, expected=None):
    data = plain(path).read_bytes()
    if expected:
        require(sha256(data).hexdigest()==expected,"Changed "+path.name)
    return json.loads(data)


def inbox(q,key):
    return q.root/"retry-approved"/(key+".json")


def unique(items):
    require(len(dict(items))==len(items),"Duplicate ticket field")
    return dict(items)


def draft(key):
    return dict(action="request", approved_by="", fix_sha256=FIXES[key][0],
                evidence_sha256=FIXES[key][1], batch=BATCH, job=key,
                    stage="capture" if key==ROUTE else "encode", take=key+"-"+KNOWN[key][0],
                    old_job_sha256=OLD[key], failure_sha256=KNOWN[key][1],
                    fix="route" if key==ROUTE else "rate" if key==RATE else "visual")


def read_ticket(q,key):
    path = plain(inbox(q,key))
    require(path.stat().st_size<=4096,"Oversized ticket")
    data = path.read_bytes()
    ticket = json.loads(data,object_pairs_hook=unique)
    require(ticket==dict(draft(key),action="approved_retry",approved_by="/root"),
            "Wrong approval, batch, job, take, failure, fix or evidence")
    return ticket,sha256(data).hexdigest()


def route(q,old,take,ticket,receipt):
    require(ticket["fix_sha256"]==PLAN and receipt["status"]=="retry_or_review"
            and receipt["terminal"]["code"]==28 and receipt["closed"] is True
            and receipt["terminal"]==document(take/"terminal.json",ticket["evidence_sha256"]),
            "Wrong failed capture or proposed repair")
    index = q.index or q.root/"plans/index.json"
    path = index.parent/(PLAN+".json")
    require(ROUTE in q.ready and path.name in document(index)["jobs"],"Revised job not offered")
    job = document(path,PLAN)
    changed = {k for k in old.keys()|job.keys() if old.get(k)!=job.get(k)}
    require(changed <= {"entry","predecessor","preroll_witness","expected_preroll_first_steps",
                       "max_bytes","scratch_cap_bytes","max_wall_seconds","max_raster_seconds"}
            and job["prerequisite"]==job["preroll_witness"]=="common-016-alt-175"
            and job["predecessor"]=="common-015-seed-174"
            and job["entry"]["replay_confirmed_log_page"] is False,"Wrong replacement route")
    for key in run.dependencies(job):
        row = q.rows[key]
        require(row.get("recorded") and not row.get("invalidated_by") and not row.get("seed_blocked")
                and row["phase"]!="rejected" and key not in q.state.get("runtime_errors",{}),
                "Prerequisite invalidated")
        source = q.take(row)
        source_receipt = document(source/"receipt.json",row["receipt_sha256"])
        require(source_receipt["job_id"]==key and source_receipt["status"]=="recorded_review_pending",
                "Prerequisite receipt mismatch")
        if key==job["predecessor"]:
            seeds = job["entry"]["seed_files"]
            require(seeds and seeds==source_receipt["checkpoint_files"],"Wrong save reference")
            for seed in seeds:
                file = Path(seed["path"])
                require(file.is_relative_to(source) and run.digest(plain(file))==seed["sha256"],
                        "Save changed")
    return path,job


def visual(take,proof,segment,work,ticket):
    hold = document(work/"source-visual-hold.json")
    scope = hold.pop("review_scope_sha256")
    require(hold.pop("status")=="needs_visual_review" and
            sha256(json.dumps(hold,sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest()==scope
            and all(hold[f]==proof[f] for f in ("capture_sha256","engine_log_sha256","timeline_sha256"))
            and all(hold[f]==segment[f] for f in ("start_frame","end_frame_exclusive")),"Wrong visual scope")
    clearance = document(take/(segment["id"]+".visual-clearance.json"),ticket["fix_sha256"])
    relative = Path(clearance["evidence_path"])
    require(relative.parent==Path("独审") and relative.suffix==".json"
            and clearance["evidence_sha256"]==ticket["evidence_sha256"],"Invalid evidence reference")
    evidence = document(REVIEW/relative.name,ticket["evidence_sha256"])
    require(all(x["qualified"] is True and x["reviewer"]=="/root/review"
                and x["review_scope_sha256"]==scope for x in (clearance,evidence))
            and Path(evidence["take"])==take and evidence["segment"]==segment
            and evidence["release_pck_sha256"]==proof["release_pck_sha256"],"Independent review mismatch")


def validate(q,key,row,ticket,launch=False):
    stage = ticket["stage"]
    take = q.take(row)
    errors = q.state.get("runtime_errors",{})
    require(q.state["batch"]==row["owner"]==BATCH and row["take"]==ticket["take"]
            and row["sha"]==ticket["old_job_sha256"] and run.current("failed",row)
            and row["failed_stage"]==stage and row["attempts"][stage]==run.LIMIT
            and not any(row.get(k) for k in ("external","delivery","seed_blocked","seed_repair"))
            and key not in errors and str(take) not in errors and key not in q.active
            and not (take/"STOP").exists() and take.resolve(strict=True)==take,"Failure no longer eligible")
    old = document(q.root/"inputs"/(row["sha"]+".json"),row["sha"])
    require(old==document(take/"assignment.json") and old["job_id"]==old["id"]==key,"Old assignment drift")
    receipt = document(take/"receipt.json",ticket["failure_sha256"] if stage=="capture" else row["receipt_sha256"])
    require(receipt["job_id"]==key and receipt["managed"] is True,"Wrong take")
    if stage=="capture":
        require(not row.get("recorded"),"Capture already completed")
        return route(q,old,take,ticket,receipt)
    require(q.encoder=="gpu" and row.get("recorded") and row.get("encoding_started")
            and not any((folder/take.name).exists() for folder in q.folders.values()),"Not a closed GPU failure")
    base.verify_gpu()
    plain(take/"encode.lock")
    with base.closed_encoder(take):
        report = document(take/"encode.json",ticket["failure_sha256"])
        proof = document(take/"production.json",report["production_sha256"])
        segment, = proof["segments"]
        failure, = report["failures"]
        master = run.capture_path(take,receipt)
        require(report["ok"] is False and not report["segments"] and proof["closed"] is True
                and report["script_sha256"]==base.GPU_SHA and failure["id"]==segment["id"]
                and proof["runtime_receipt_sha256"]==row["receipt_sha256"]
                and master==Path(row["capture_path"])==Path(report["capture_path"])
                and proof["capture_sha256"]==receipt["capture_sha256"]==report["master_sha256"]
                and proof["release_pck_sha256"]==report["pck"]==old["release_pck_sha256"],
                "Inconsistent sealed capture")
        work = take/failure["work"]
        require(work.parent.parent==take and work.name==segment["id"],"Invalid work path")
        if key==RATE:
            require(RATE_SHA and ticket["fix_sha256"]==RATE_SHA==run.digest(plain(RATE_SCRIPT))
                    and run.digest(plain(work/"bitrate-review.json"))==ticket["evidence_sha256"]
                    and run.digest(plain(work/"input.json"))==
                    "7edeb2a794b2ab5da0c933c1e4d52e59a4a488a46ffd4c06717af9bf0a74b6b7",
                    "No matching reviewed rate repair")
        else:
            visual(take,proof,segment,work,ticket)
        if launch:
            candidate = dict(row,phase="capture")
            previous = q.pending_plan
            try:
                q.valid_result(candidate)
            finally:
                q.pending_plan = previous
            require(candidate["phase"]=="encode" and candidate["receipt_sha256"]==row["receipt_sha256"]
                    and run.digest(plain(take/"job.json"))==proof["job_sha256"]
                    and run.digest(plain(take/"engine.log"))==proof["engine_log_sha256"]
                    and run.digest(plain(take/"timeline.jsonl"))==proof["timeline_sha256"]
                    and run.digest(plain(master))==proof["capture_sha256"],"Master or source evidence changed")

