"""Evidence for one explicitly approved retry of an entire closed take."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
from types import SimpleNamespace

from controller import t, base, run
from run import require

GPU = run.J/"encode/gpu/render-r04.py"
SHA = "e45b809458dfcc80dd80432fd9d441c7fbc8dd89a49e14469df168228a3c8a1e"
R02 = "1ce8cc79d804ffcfd1693f6ac53fc91bc3c6fb859dc0f45c058bb77af9c66df7"
CHAPTER = "1037a8d686bf985b94e43cf2e61c69010b73c0528a1b21243002d320c17bc004"
PCK = "d672a5c286a76c03b1ed06f9b0f2664348140b9da8bd6283218303b84a0c8814"
BITRATE = {"story":4_000_000,"op":6_000_000,"ed":6_000_000}
WARNING = "An actual image-stage warning affects this retained cut. Exact visual review required."
RATE = re.compile(r"Actual video rate (\d+) is outside the (\d+) bps delivery tolerance")
FIXED = set(t.KNOWN)-{t.ROUTE}


def digest(path):
    return run.digest(t.plain(path))


def version():
    require(digest(GPU)==SHA and digest(t.RATE_SCRIPT)==t.RATE_SHA
            and digest(GPU.with_name("render-r02.py"))==R02
            and digest(run.J/"encode/r04/chapter.py")==CHAPTER,"GPU release changed")


@lru_cache(maxsize=1)
def inspector():
    version()
    # Import the encoder's read-only function only. setup() would install a renderer.
    module = runpy.run_path(str(GPU))
    require(module["SELF"]==SHA,"GPU release changed during import")
    return module["verified_segments"]


def path_check(path):
    require(path.resolve(strict=True)==path,"Redirected segment path")
    return path if path.is_dir() else t.plain(path)


def seals(take,report,master):
    core = SimpleNamespace(PCK=PCK,local=path_check,read=t.document,sha=digest,
                           chapter_master=lambda path:master)
    verified = inspector()(core,take,report)
    results = {}
    for key,(clip,enc,qa) in verified.items():
        folder = take/"segments"/key
        data = t.document(folder/"encode.json",enc)
        audit = t.document(folder/"qa.json",qa)
        target = BITRATE[data["segment"]["kind"]]
        require(data["video_target_bps"]==target and abs(data["video_avg_bps"]-target)<=target*.05
                and data["audio_target_bps"]==192000 and data["fps"]==60
                and data["geometry"]==[1920,1080,320,60,1280,960]
                and audit["picture"]["qualified"] is True and audit["mix"]["qualified"] is True
                and data["encoder"]=="h264_amf" and data["passes"]==1
                and data["script_sha256"]==audit["amf_script_sha256"]
                and data["script_sha256"] in (R02,SHA),"Existing segment QA differs")
        results[key] = dict(clip_sha256=clip,encode_sha256=enc,qa_sha256=qa)
    return results


def rate_fix(work,error,target,source):
    require(source==R02,"No new bitrate correction after a failed r04 attempt")
    evidence = work/"bitrate-review.json"
    data = t.document(evidence)
    samples = data["samples"]
    require(data["target"]==target and data["tolerance"]==.05 and len(samples)==3
            and all(len(pair)==2 and all(type(x) is int and x>0 for x in pair)
                    and 100000<=pair[0]<=36_000_000 and abs(pair[1]-target)>target*.05 for pair in samples)
            and samples[0][0]==target and samples[0][1]>target*1.05
            and error==f"Actual video rate {samples[-1][1]} is outside the {target} bps delivery tolerance",
            "Not an r02 overshoot repaired by r04")
    return dict(fix="rate",evidence_sha256=digest(evidence),target=target,samples=samples)


def failure(take,proof,segment,item,report):
    key = segment["id"]
    require(re.fullmatch(r"encode-[a-f0-9]{12}/"+re.escape(key),item["work"]),
            "Invalid failed segment work path")
    work = take/item["work"]
    spec = t.document(work/"input.json")
    actual = dict(spec["segment"])
    if segment["kind"]!="story":
        align = actual.pop("audio_alignment")
        require(align["qualified"] is True and align["master_sha256"]==proof["capture_sha256"]
                and all(align[k]==segment[k] for k in ("start_frame","end_frame_exclusive")),
                "Film inputs lack matching alignment evidence")
    require(actual==segment and spec["master"]==report["capture_path"]
            and spec["capture_sha256"]==proof["capture_sha256"],"Failure bound to different cut")
    error = item["error"]
    if RATE.fullmatch(error):
        repair = rate_fix(work,error,BITRATE[segment["kind"]],report["script_sha256"])
    else:
        require(error==WARNING,"Unrecognized failure. No automatic recovery.")
        clearance = take/(key+".visual-clearance.json")
        repair = dict(fix="visual",fix_sha256=digest(clearance),
                      evidence_sha256=t.document(clearance)["evidence_sha256"],
                      hold_sha256=digest(work/"source-visual-hold.json"))
        t.visual(take,proof,segment,work,repair)
    return dict(repair,input_sha256=digest(work/"input.json"),work=item["work"])


def eligible(q,key,row):
    run.ident(key)
    take = q.take(row)
    errors = q.state.get("runtime_errors",{})
    require(key not in FIXED
            and q.state["batch"]==row["owner"]==t.BATCH and q.encoder=="gpu"
            and run.current("failed",row) and row["failed_stage"]=="encode"
            and row["attempts"]["encode"] in (1,run.LIMIT) and row.get("error")
            and row.get("recorded") and row.get("encoding_started")
            and not any(row.get(k) for k in ("external","delivery","seed_blocked","seed_repair",
                                              "release_error","review_error","delivery_sha256"))
            and key not in q.active and key not in q.releasing and key not in errors and str(take) not in errors
            and not any(q.rows.get(x,{}).get("seed_blocked") or q.rows.get(x,{}).get("invalidated_by")
                        for x in row["depends"])
            and re.fullmatch(re.escape(key)+r"-[a-f0-9]{10}",row["take"])
            and take.resolve(strict=True)==take and not (take/"STOP").exists()
            and not any((folder/take.name).exists() for folder in q.folders.values()),
            "Not an eligible batch-owned failed encode")
    require(re.fullmatch("[0-9a-f]{64}",row["sha"]),"Invalid frozen assignment digest")
    return take


def request(q,key,row,full):
    """Caller holds encode.lock for admission and dispatch. The unsigned CLI is read only."""
    version()
    take = eligible(q,key,row)
    failure_sha = digest(take/"encode.json")
    report = t.document(take/"encode.json",failure_sha)
    proof = t.document(take/"production.json",report["production_sha256"])
    receipt = t.document(take/"receipt.json",row["receipt_sha256"])
    source = t.document(q.root/"inputs"/(row["sha"]+".json"),row["sha"])
    job = t.document(take/"job.json",proof["job_sha256"])
    mutable = {"max_wall_seconds","max_bytes"}
    require(source==t.document(take/"assignment.json")
            and all(source.get(k)==job.get(k) for k in (source.keys()|job.keys())-mutable)
            and job["id"]==job["job_id"]==receipt["job_id"]==key and job["scope"]=="common",
            "Capture assignment changed")
    master = run.capture_path(take,receipt)
    require(report["ok"] is False and report["failures"] and proof["closed"] is True
            and report["script_sha256"] in (R02,SHA) and report["chapter_sha256"]==CHAPTER
            and proof["runtime_receipt_sha256"]==row["receipt_sha256"]
            and str(master)==row["capture_path"]==report["capture_path"]
            and master==take/proof["master"] and receipt["managed"] is True
            and proof["capture_sha256"]==receipt["capture_sha256"]==report["master_sha256"]
            and proof["release_pck_sha256"]==report["pck"]==job["release_pck_sha256"]==PCK
            and proof["timeline_sha256"]==receipt["timeline_sha256"]
            and not any(receipt.get(k) for k in ("stop_notice","storage_notice","forced_stop")),
            "Inconsistent source or GPU failure")
    original = q.pending_plan
    try:
        candidate = dict(row,phase="capture")
        q.valid_result(candidate)
    finally:
        q.pending_plan = original
    require(candidate["phase"]=="encode" and candidate["receipt_sha256"]==row["receipt_sha256"],
            "Capture no longer valid")
    cuts = {run.ident(x["id"]):x for x in proof["segments"]}
    require(len(cuts)==len(proof["segments"]) and sorted(cuts)==sorted(job["delivers"])
            and list(cuts)==[s["id"] for s in job["output_segments"]]
            and all(cuts[s["id"]]["kind"]==s["kind"] and s["capture_mbps"]*1_000_000==BITRATE[s["kind"]]
                    for s in job["output_segments"]),"Mismatch in delivery or rate plan")
    repairs = {f["id"]:failure(take,proof,cuts[f["id"]],f,report) for f in report["failures"]}
    completed = seals(take,report,master)
    if full:
        require(digest(take/"terminal.json")==receipt["terminal_sha256"]
                and digest(take/"desktop.json")==receipt["desktop_sha256"]
                and digest(take/"engine.log")==proof["engine_log_sha256"]
                and digest(take/"timeline.jsonl")==proof["timeline_sha256"]
                and digest(master)==proof["capture_sha256"],"Closed master evidence drift")
    require(digest(take/"encode.json")==failure_sha,"Failure changed")
    return dict(action="request",approved_by="",batch=t.BATCH,stage="encode",job=key,take=row["take"],
                old_job_sha256=row["sha"],receipt_sha256=row["receipt_sha256"],
                master_sha256=proof["capture_sha256"],production_sha256=report["production_sha256"],
                failure_sha256=failure_sha,fix_sha256=SHA,repairs=repairs,preserve=completed)


def verified_result(q,row,ticket):
    take = q.take(row)
    report = t.document(take/"encode.json")
    require(report["ok"] is True and not report["failures"] and report["script_sha256"]==SHA
            and report["chapter_sha256"]==CHAPTER and report["production_sha256"]==ticket["production_sha256"]
            and report["master_sha256"]==ticket["master_sha256"] and take.name==ticket["take"]
            and digest(take/"receipt.json")==ticket["receipt_sha256"],"Different repaired take")
    master = run.capture_path(take,t.document(take/"receipt.json"))
    now = seals(take,report,master)
    require(set(now)==ticket["preserve"].keys()|ticket["repairs"].keys()
            and all(now[k]==v for k,v in ticket["preserve"].items()),"Previously sealed segment changed")
    for key,repair in ticket["repairs"].items():
        part = t.document(take/"segments"/key/"encode.json",now[key]["encode_sha256"])
        require(part["script_sha256"]==SHA,"Repaired segment uses wrong GPU release")
        if repair["fix"]=="visual":
            check = part["source_visual_preflight"]
            require(check["status"]=="qualified_visual_review"
                    and check["visual_clearance_sha256"]==repair["fix_sha256"]
                    and digest(take/(key+".visual-clearance.json"))==repair["fix_sha256"],
                    "Missing visual clearance after repair")
        else:
            check = part["previous_qmax_overshoot"]
            require(check["previous_sha256"]==ticket["failure_sha256"] and check["prior_script_sha256"]==R02
                    and check["prior_work"]==repair["work"] and check["input_sha256"]==repair["input_sha256"]
                    and check["review_sha256"]==repair["evidence_sha256"],"Prior overshoot not bound")


def read_ticket(path):
    require(t.plain(path).stat().st_size<=65536,"Oversized retry ticket")
    data = path.read_bytes()
    value = json.loads(data,object_pairs_hook=t.unique)
    require(value.get("action")=="approved_retry" and value.get("approved_by")=="/root",
            "Missing explicit approval")
    return value,sha256(data).hexdigest()


def same_request(expected,ticket):
    expected = dict(expected,action="approved_retry",approved_by="/root")
    require(json.dumps(expected,sort_keys=True)==json.dumps(ticket,sort_keys=True),
            "Approval does not match the actual failure, seals or repair")

