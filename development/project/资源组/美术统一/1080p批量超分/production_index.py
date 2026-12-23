"""Read the frozen 1080p plan and turn per-lane receipts into a resumable index."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from hashlib import file_digest
from pathlib import Path
from tempfile import NamedTemporaryFile
import json
import os
import re
import sys

from PIL import Image

HERE=Path(__file__).resolve().parent
TRIAL=HERE.parent/"1080p超分试制_20261125"
STATUSES={"ready","review","retry"}
WAVE_PATTERN=re.compile(r"^bg0[67][ab]?_0\.(?:elg|png)$",re.I)
SUMMARY_FILE="覆盖与试制摘要.json"

def digest(path):
    with path.open("rb") as source:
        return file_digest(source,"sha256").hexdigest()

def read_json(path):
    return json.loads(path.read_bytes())

def tidy(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"))

def atomic(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=None
    try:
        with NamedTemporaryFile(dir=path.parent,prefix=path.name+".",suffix=".tmp",delete=False) as stream:
            temp=Path(stream.name)
            stream.write(data.encode("utf8"))
        os.replace(temp,path)
    finally:
        if temp and temp.is_file():
            temp.unlink()

def write_json(path,value):
    atomic(path,json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+"\n")

def write_rows(path,rows):
    atomic(path,"".join(tidy(r)+"\n" for r in rows))

def jsonl(path):
    with path.open(encoding="utf-8-sig") as stream:
        yield from (json.loads(row) for row in stream if row.strip())

def address(row):
    return row["source"],row["key"]

def load_worklist(plan):
    p=plan/SUMMARY_FILE
    summary=read_json(p)
    revisions={"summary":{"path":str(p),"sha256":digest(p)}}
    for name,expected in summary["output_sha256"].items():
        actual=digest(plan/name)
        if actual!=expected:
            raise ValueError(f"静态排单文件与已冻结摘要不符 {name}")
        revisions[name]={"path":str(plan/name),"sha256":actual}
    jobs={}
    for file,kind in (("原画排单.jsonl","master"),("组件排单.jsonl","component")):
        for row in jsonl(plan/file):
            cid=row["job_id"]
            if cid in jobs:
                raise ValueError(f"静态排单出现双重工单 {cid}")
            row["kind"]=kind
            if kind=="component":
                row["source"]=row["target"]
            jobs[cid]=row
    batches={r["batch_id"]:r for r in jsonl(plan/"批次计划.jsonl")}
    ordered=[job for batch in batches.values() for job in batch["items"]]
    if len(ordered)!=len(jobs) or set(ordered)!=set(jobs):
        raise ValueError("批次工单与主图、组件排单的并集或唯一性不一致")
    for cid in ordered:
        row=jobs[cid]
        if cid not in batches[row["batch_id"]]["items"]:
            raise ValueError(f"工单的批次引用不一致 {cid}")
        parent=row.get("depends_on_master_job")
        if parent and (parent not in jobs or jobs[parent]["kind"]!="master"):
            raise ValueError(f"组件缺有效依赖主图 {cid}")
    return summary,revisions,jobs,ordered

def receipt_files(root,extra):
    found={f.resolve() for f in root.glob("*/receipts.jsonl") if f.is_file()}
    found.update(f.resolve() for f in (root/"lanes").glob("*/receipts.jsonl") if f.is_file())
    for path in extra:
        if not path.is_file():
            raise FileNotFoundError(path)
        found.add(path.resolve())
    return sorted(found,key=lambda p:str(p).casefold())

def candidate_schema(r,jobs):
    if not isinstance(r,dict):
        return "receipt_not_object"
    if not isinstance(r.get("job_id"),str) or r["job_id"] not in jobs:
        return "unknown_job_id"
    if not isinstance(r.get("status"),str) or r["status"] not in STATUSES:
        return "invalid_status"
    not_attempted=(r["status"] in {"retry","review"} and r.get("generation_attempted") is False
                   and isinstance(r.get("reason"),str) and bool(r["reason"].strip()))
    if not (not_attempted and "output" in r and r["output"] is None):
        if not isinstance(r.get("output"),str) or not Path(r["output"]).is_absolute():
            return "output_requires_absolute_path"
    for field in ("source","prompt","tool"):
        if field!="source" and not_attempted and field in r and r[field] is None:
            continue
        if not isinstance(r.get(field),(str,dict)) or not r[field]:
            return "source_prompt_and_tool_required"
    for field in ("output_sha256","base_output_sha256"):
        if r.get(field) is not None and (not isinstance(r[field],str) or not re.fullmatch(r"[0-9a-fA-F]{64}",r[field])):
            return f"invalid_{field}"
    source=r["source"]
    if isinstance(source,dict) and "source" in source and "key" in source:
        if address(source)!=address(jobs[r["job_id"]]["source"]):
            return "receipt_original_source_key_differs_from_worklist"
        expected=jobs[r["job_id"]]["source"]["rgba_sha256"]
        if source.get("rgba_sha256") and source["rgba_sha256"]!=expected:
            return "receipt_original_rgba_differs_from_worklist"
    return None

def read_all_receipts(files,jobs):
    effective=defaultdict(list)
    errors=[]
    inputs=[]
    for path in files:
        blob=path.read_bytes()
        content=blob.decode("utf-8-sig",errors="replace")
        current={}
        valid=0
        lines=content.splitlines()
        for seq,line in enumerate(lines,1):
            if not line.strip():
                continue
            loc={"receipt_file":str(path),"line":seq}
            try:
                row=json.loads(line)
            except json.JSONDecodeError:
                partial=seq==len(lines) and not content.endswith(("\r","\n"))
                errors.append({"reason":"unfinished_receipt_tail" if partial else "invalid_json",**loc})
                continue
            problem=candidate_schema(row,jobs)
            if problem:
                cid=row.get("job_id") if isinstance(row,dict) else None
                errors.append({"reason":problem,"job_id":cid,**loc})
                if isinstance(cid,str) and cid in jobs:
                    current[cid]={"validation_error":problem,**loc}
                continue
            normalized=dict(row)
            for field in ("output_sha256","base_output_sha256"):
                if normalized.get(field):
                    normalized[field]=normalized[field].lower()
            normalized.update(loc)
            current[row["job_id"]]=normalized
            valid+=1
        for cid,row in current.items():
            effective[cid].append(row)
        inputs.append({"path":str(path),"valid_rows":valid,"distinct_latest_jobs":len(current)})
    return effective,errors,inputs

def check_image(path,cache):
    key=os.path.normcase(str(path))
    if key in cache:
        return cache[key]
    try:
        h=digest(path)
        with Image.open(path) as f:
            size=list(f.size)
            mode=f.mode
            fmt=f.format
            f.verify()
        check={"success":True,"sha256":h,"canvas":size,"format":fmt,"mode":mode}
    except (OSError,ValueError) as exc:
        check={"success":False,"reason":"output_file_missing_or_unreadable","detail":type(exc).__name__}
    cache[key]=check
    return check

def frame_rect(rect):
    return isinstance(rect,list) and len(rect)==4 and all(isinstance(x,int) and not isinstance(x,bool) for x in rect) and (
        0<=rect[0]<rect[2] and 0<=rect[1]<rect[3]
    )

def validate_ready(job,receipt,images):
    result=check_image(Path(receipt["output"]),images)
    if not result["success"]:
        return "retry",result["reason"],result
    allowed=job["geometry"].get("target_canvas") if job["kind"]=="master" else None
    if allowed and result["canvas"]!=allowed:
        return "retry","output_canvas_does_not_match_worklist",result
    if result["format"]!="PNG":
        return "retry","output_is_not_png",result
    claimed=receipt.get("output_sha256")
    if claimed and result["sha256"]!=claimed:
        return "retry","output_sha256_does_not_match_receipt",result
    loc=receipt.get("stage_rect")
    if job["kind"]=="component" and loc is not None:
        if not frame_rect(loc) or result["canvas"]!=[loc[2]-loc[0],loc[3]-loc[1]]:
            return "retry","component_stage_rect_does_not_match_output_canvas",result
    return "ready",None,result

def resolve_receipts(job,observations,images):
    if not observations:
        return {"status":"missing","receipt_refs":[]}
    if any("validation_error" in x for x in observations):
        return {"status":"review","reason":"invalid_latest_receipt",
                "receipt_refs":[{k:r[k] for k in ("receipt_file","line")} for r in observations],
                "observations":observations}
    decisions=[]
    for item in observations:
        bucket=item["status"]
        if bucket=="ready":
            actual,reason,check=validate_ready(job,item,images)
        else:
            actual,reason,check=bucket,item.get("reason"),None
        decisions.append({"status":actual,"reason":reason,"receipt":item,"output_check":check})
    def equivalent(r):
        receipt=r["receipt"]
        if r["status"]=="ready":
            return r["status"],r["output_check"]["sha256"]
        return r["status"],tidy(r["reason"]),os.path.normcase(receipt["output"] or "")
    geometry_claims={tidy(r["stage_rect"]) for r in observations if r.get("stage_rect")}
    base_claims={r["base_output_sha256"] for r in observations if r.get("base_output_sha256")}
    if len({equivalent(state) for state in decisions})>1 or len(geometry_claims)>1 or len(base_claims)>1:
        return {"status":"review","reason":"conflicting_lane_receipts","receipt_refs":[
                {k:r[k] for k in ("receipt_file","line")} for r in observations],
                "observations":observations}
    latest=dict(max(decisions,key=lambda row:sum(
        row["receipt"].get(k) is not None for k in ("stage_rect","base_output_sha256","output_sha256"))))
    latest["receipt_refs"]=[{k:r[k] for k in ("receipt_file","line")} for r in observations]
    if len(observations)>1:
        latest["equivalent_receipts"]=observations
    return latest

def release_dependency(row,all_rows,images):
    ready=row["status"]=="ready"
    receipt=row.get("receipt",{})
    if row["status"]=="retry" and "moderation_blocked" in str(receipt.get("tool_receipt","")):
        return "tool_refused_generation",None
    if receipt.get("generation_attempted") is False:
        return "lane_reported_no_attempt",None
    dependency=row.get("depends_on_master_job")
    base_pin=receipt.get("base_output_sha256")
    if dependency:
        neighbor=all_rows[dependency]
        if neighbor["status"]!="ready":
            return "waiting_for_master",None
        valid_sha=neighbor["output_check"]["sha256"]
        if ready and base_pin and base_pin!=valid_sha:
            return "base_output_changed",valid_sha
        return None,valid_sha
    if row.get("technical_base_id"):
        location=receipt.get("technical_base_output")
        if not isinstance(location,str) or not Path(location).is_absolute():
            return "waiting_for_original_technical_base",None
        verification=check_image(Path(location),images)
        if not verification["success"] or verification["format"]!="PNG":
            return "waiting_for_original_technical_base",None
        if ready and base_pin and verification["sha256"]!=base_pin:
            return "technical_base_output_changed",verification["sha256"]
        return None,verification["sha256"]
    return None,None

def aggregate(root,plan,extras):
    summary,pins,jobs,ordered=load_worklist(plan)
    effective,errors,receipt_inputs=read_all_receipts(receipt_files(root,extras),jobs)
    index={}
    images={}
    for cid in ordered:
        row=jobs[cid]
        src=row["source"]
        basic={"job_id":cid,"kind":row["kind"],"batch_id":row["batch_id"],"art_roles":row["art_roles"],
               "source":{k:src[k] for k in ("source","key","name","rgba_sha256","native_canvas")},
               "prompt_id":row["prompt_id"],"formal_card_id":row.get("card",row.get("target_card")),
               "depends_on_master_job":row.get("depends_on_master_job"),"technical_base_id":row.get("technical_base_id")}
        if row.get("background_original_recipe") and WAVE_PATTERN.fullmatch(src["name"]):
            basic["wave"]="bg06-bg07"
        index[cid]={**basic,**resolve_receipts(row,effective.get(cid),images)}
    for row in index.values():
        blocked,base=release_dependency(row,index,images)
        row["blocked_by"]=blocked
        row["dispatchable"]=row["status"] in {"missing","retry"} and blocked is None
        if base:
            row["current_base_output_sha256"]=base
        if blocked and row["status"]=="ready":
            changed=blocked.endswith("_changed")
            row["status"]="retry" if changed else "review"
            row["reason"]=blocked
            if changed:
                row["blocked_by"]=None
                row["dispatchable"]=True
        if row["status"]=="ready" and base and not row.get("receipt",{}).get("base_output_sha256"):
            row["base_binding_proof"]="receipt_did_not_pin_base_output_bytes"
    subclasses={}
    for label in ("master","component"):
        rows=[row for row in index.values() if row["kind"]==label]
        states=Counter(row["status"] for row in rows)
        subclasses[label]={"total":len(rows),**{s:states[s] for s in ("ready","review","retry","missing")},
                           "blocked":sum(bool(row["blocked_by"]) and row["status"] not in {"ready"} for row in rows),
                           "dispatchable":sum(row["dispatchable"] for row in rows)}
    stats={"schema":"five-source-1080p-production-ledger/1","worklist_revision":pins,"classes":subclasses,
           "receipt_files":receipt_inputs,"receipt_errors":len(errors),
           "accepted_media_is_not_game_runtime_integration":True,
           "preserved_originals":summary["counts"]["archive_reference_counts"],
           "wave_bg06_bg07":{"total":sum(r.get("wave")=="bg06-bg07" for r in index.values()),
                            "done":sum(r["status"]=="ready" and r.get("wave")=="bg06-bg07" for r in index.values())}}
    return stats,index,errors

def output_index(root,stats,index,errors):
    folder=root/"ledger"
    write_json(folder/"index.json",{"summary":stats,"jobs":index})
    write_json(folder/"summary.json",stats)
    for status in ("missing","review","retry"):
        write_rows(folder/f"{status}.jsonl",(row for row in index.values() if row["status"]==status))
    write_rows(folder/"blocked.jsonl",(row for row in index.values() if row["blocked_by"] and row["status"]!="ready"))
    write_rows(folder/"receipt-errors.jsonl",errors)

def seed_accepted_trial(root,plan):
    summary,pins,jobs,order=load_worklist(plan)
    trial_dir=plan/"TEST-01"
    trial_file=trial_dir/"试制回执.json"
    old=read_json(trial_file)
    prompts={row["id"]:row for row in read_json(trial_dir/"requests.json")}
    files={row["file"]:row for row in old["finished_trial"]}
    base,patch=(jobs[j] for j in summary["current_trial"]["items"])
    assert base["kind"]=="master" and patch["kind"]=="component" and patch["depends_on_master_job"]==base["job_id"]
    if old["source_ids"]!=[base["source"]["key"],patch["source"]["key"]]:
        raise ValueError("试制原址与已冻结两项不符")
    proof={}
    for role,name in (("base","BG06_0-1920x1080.png"),("ad","BG06_1-ad.png"),("composite","BG06_1-1920x1080.png")):
        current=trial_dir/name
        expected=files[name]
        assert current.stat().st_size==expected["bytes"] and digest(current)==expected["sha256"]
        with Image.open(current) as image:
            assert image.format=="PNG" and list(image.size)==expected["pixels"]
            proof[role]=image.convert("RGBA")
    box=old["patch_box"]
    assert box==summary["current_trial"]["provisional_output_patch_envelope"]
    actual=proof["base"].copy()
    actual.paste(proof["ad"],tuple(box[:2]),proof["ad"].getchannel("A"))
    assert actual.tobytes()==proof["composite"].tobytes(), "试制底图与实际补块拼不回留档整帧"
    seeded=[]
    for role,job,name in (("base",base,"BG06_0-1920x1080.png"),("ad",patch,"BG06_1-ad.png")):
        src=job["source"]
        rec={"job_id":job["job_id"],"output":str((trial_dir/name).resolve()),"status":"ready",
             "source":{"source":src["source"],"key":src["key"],"rgba_sha256":src["rgba_sha256"],"input":prompts[role]["p"]},
             "prompt":prompts[role]["prompt"],
             "tool":{"reported_tool":old["tool"],"requested_model":old["requested_model"],"confirmed_model":old["confirmed_model"]},
             "output_sha256":files[name]["sha256"],"attempt":1,
             "evidence":{"type":"accepted_pilot_retained_original_output",
                "pilot_original_receipt":str(trial_file),"pilot_original_receipt_sha256":digest(trial_file),
                "original_visibility_status":old["status"],"stage_approval_scope":"production_index_media_ready"}}
        if role=="ad":
            rec.update(stage_rect=box,base_output_sha256=files["BG06_0-1920x1080.png"]["sha256"],
                       composite={"path":str((trial_dir/"BG06_1-1920x1080.png").resolve()),
                                                                    "sha256":files["BG06_1-1920x1080.png"]["sha256"],
                                  "operation":"alpha_masked_paste","full_composite_rgba_pixel_exact":True})
        seeded.append(rec)
    dest=root/"lanes/accepted-test01/receipts.jsonl"
    encoded="".join(tidy(r)+"\n" for r in seeded)
    if dest.is_file() and dest.read_text(encoding="utf8")!=encoded:
        raise ValueError("试制已登记，既有回执不同，保留现有文件并复核")
    atomic(dest,encoded)
    print(str(dest))

def select(index,args):
    limit=args.limit
    statuses={args.status} if args.status else {"missing","retry"}
    if limit<1:
        raise ValueError("--limit 需要正整数")
    selected=[]
    for row in index.values():
        if row["status"] not in statuses:
            continue
        if args.kind and row["kind"]!=args.kind:
            continue
        if args.role and args.role not in row["art_roles"]:
            continue
        if args.batch and row["batch_id"]!=args.batch:
            continue
        if args.wave and row.get("wave")!=args.wave:
            continue
        if row["blocked_by"] and not args.include_blocked and not row["dispatchable"]:
            continue
        selected.append(row)
        if len(selected)>=limit:
            break
    for row in selected:
        print(tidy(row))

def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=HERE)
    parser.add_argument("--plan",type=Path,default=TRIAL)
    commands=parser.add_subparsers(dest="command",required=True)
    commands.add_parser("seed-trial",help="按已认可的原两项试制回执登记，不改原附件")
    refresh=commands.add_parser("refresh",help="重建生产索引、分状态和汇总")
    refresh.add_argument("--receipts",type=Path,action="append",default=[])
    queue=commands.add_parser("next",help="读各lane并筛选待办/重试等工单")
    queue.add_argument("--receipts",type=Path,action="append",default=[])
    queue.add_argument("--kind",choices=("master","component"))
    queue.add_argument("--role",choices=("portrait","cutin","cg","background"))
    queue.add_argument("--batch")
    queue.add_argument("--wave",choices=("bg06-bg07",))
    queue.add_argument("--status",choices=("missing","retry","review","ready"))
    queue.add_argument("--include-blocked",action="store_true")
    queue.add_argument("--limit",type=int,default=15)
    args=parser.parse_args()
    if args.command=="seed-trial":
        seed_accepted_trial(args.root,args.plan)
        return
    s,index,errors=aggregate(args.root,args.plan,args.receipts)
    if args.command=="refresh":
        output_index(args.root,s,index,errors)
        print(tidy({"counts":s["classes"],"wave_bg06_bg07":s["wave_bg06_bg07"],"receipt_files":len(s["receipt_files"]),
                    "receipt_errors":s["receipt_errors"],"index":str(args.root/"ledger/index.json")}))
    else:
        select(index,args)

if __name__=="__main__":
    main()
