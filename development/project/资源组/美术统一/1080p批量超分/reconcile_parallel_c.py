"""Reconcile parallel-C tool returns and exact saved donors through the standard component compositor."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import re
import sys
import os
from time import sleep
from uuid import uuid4
from PIL import Image,ImageDraw

import produce_portrait_modules as queue
import process_face_modules as work

LANE=queue.LANE
M=LANE/"parallel-C-model"
WAVE="parallel-C"
queue.configure(WAVE)
work.MODEL_PATH=re.compile(r" as ([A-Z]:\\[^\r\n]+?\.png) by default",re.I)
MANIFEST={r["job_id"]:r for r in queue.optional_rows(queue.manifest(WAVE))}
REQUESTS=json.loads((M/"dispatch.json").read_bytes())
OWNED=set(MANIFEST)
assert len(OWNED)==145

def atomic_with_windows_read_retry(path, rows):
    temp=path.with_name(f".{path.name}.{uuid4().hex}.c-tmp")
    with temp.open("w",encoding="utf8",newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row,ensure_ascii=False)+"\n")
    for count in range(30):
        try:
            os.replace(temp,path)
            return
        except PermissionError:
            if count==29:
                raise
            sleep(.15)

work.atomic_text=atomic_with_windows_read_retry

def sha(p):
    return sha256(Path(p).read_bytes()).hexdigest()

def file_row(folder,jid):
    q=M/folder/f"{jid}.json"
    return json.loads(q.read_bytes()) if q.is_file() else None

def exact_inputs(a,b):
    return (a["job"]["source_patch"]["sha256"]==b["job"]["source_patch"]["sha256"]
        and sha(a["context"])==sha(b["context"]) and a["stage_rect"]==b["stage_rect"])

def accept_entry(item,out,donor=None):
    jid=item["job_id"]
    path=Path(out["raw"])
    assert sha(path)==out["raw_sha256"]
    delivery={**out,"job_id":jid,"hint":f"Saved as {path} by default"}
    made=work.process_one(item,delivery)
    assert made["output_spec"]["size"]==[item["stage_rect"][2]-item["stage_rect"][0],item["stage_rect"][3]-item["stage_rect"][1]]
    if donor is None:
        made["tool_receipt"]=out.get("hint")
        made["tool_return_metadata"]=str(M/"returns"/f"{jid}.json")
    else:
        made.update(tool="保存的同输入同框工具回图，经本工单单独贴回与验证",
                    prompt=out["prompt"], new_imagegen_request=False,
                    tool_receipt=out.get("hint"),raw_reuse_from_job=donor["job_id"],
                    raw_reuse_source_sha256=out["raw_sha256"],raw_reuse_verified_inputs=True)
        made.pop("generation_attempted",None)
    if not made.get("ai_adopted"):
        made.setdefault("reason","组件保留原脸像素与透明度。实际回图的细节未达到相容阈值。")
    return made

def run():
    refs={}
    for q in (LANE/"requests").glob("*.jsonl"):
        for r in queue.optional_rows(q):
            refs[r["job_id"]]=r
    num=Counter()
    reuse={r["job_id"]:r for r in REQUESTS["reuse"]}
    for jid,item in MANIFEST.items():
        with work.lane_write_lock(LANE):
            existing=queue.optional_rows(queue.RECEIPTS)
            ids={r["job_id"]:r for r in existing}
            failures={r["job_id"] for r in queue.optional_rows(queue.BLOCKED)}
            if jid in ids or jid in failures:
                continue
            attempt=file_row("returns",jid)
            match=reuse.get(jid)
            old=None
            if match:
                donor_id=match["donor_job"]
                old=ids.get(donor_id)
                if donor_id in failures:
                    info={"job_id":jid,"cue":"no_new_request_dependency","donor_job":donor_id}
                    (M/"reuse-donor-unavailable").mkdir(exist_ok=True)
                    (M/"reuse-donor-unavailable"/f"{jid}.json").write_text(json.dumps(info)+"\n",encoding="utf8")
                    continue
                if not old or not old.get("native_candidate"):
                    continue
                assert exact_inputs(item,refs[donor_id])
                raw_sha=old["native_candidate_spec"]["sha256"]
                if match["existing"]:
                    assert sha(match["raw_return"])==match["raw_sha256"]==raw_sha
                w,h=[item["stage_rect"][j+2]-item["stage_rect"][j] for j in range(2)]
                attempt={"job_id":jid,"ok":True,"attempt":1,
                         "prompt":f"Return one final PNG exactly {w} pixels wide and {h} pixels high. Reuse the actual already-returned PNG for the pinned identical input and rectangle.",
                         "raw":old["native_candidate"],"raw_sha256":raw_sha,"hint":old["tool_receipt"]}
            if attempt is None:
                continue
            if not attempt.get("ok"):
                queue.apply([attempt])
                num["tool_failure"]+=1
                continue
            result=accept_entry(item,attempt,old)
            work.atomic_text(queue.RECEIPTS,[*existing,result])
            num["reused" if old else "received"]+=1
    print(dict(num))

if __name__=="__main__":
    run()

