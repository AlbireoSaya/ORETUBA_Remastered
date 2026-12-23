"""Register only actual moderation errors with their original archive identity."""
from pathlib import Path
from hashlib import sha256
import json
import re
import sys
from PIL import Image
from production_index import jsonl, read_json, write_json, write_rows

ROOT=Path(__file__).resolve().parent
PLAN=ROOT.parent/"1080p超分试制_20261125"

def digest(b):
    return sha256(b).hexdigest()

def unpack(s):
    m=re.search(r'Some\((".*")\)$',s)
    if not m:
        raise ValueError("raw input has no supported structured error")
    detail=json.loads(json.loads(m.group(1)))["error"]
    assert detail["code"]=="moderation_blocked"
    return detail

def run(lane, records):
    tasks={row["name"]:row for row in read_json(lane/"work.json")}
    plan={row["job_id"]:row for row in jsonl(PLAN/"原画排单.jsonl")}
    ids={row["job_id"]:row["number"] for row in jsonl(ROOT/"ledger/background-review-index.jsonl")}
    reg=lane/"explicit-tool-refusals.jsonl"
    existing={r["job_id"]:r for r in jsonl(reg)} if reg.is_file() else {}
    for reply in records:
        row=tasks[reply["name"]]
        job=plan[row["job_id"]]
        msg=unpack(reply["error_verbatim"])
        orig=Path(row["input"])
        with Image.open(orig) as f:
            native=f.convert("RGBA")
            assert f.format=="PNG" and list(f.size)==row["native_canvas"]
        assert digest(native.tobytes())==job["source"]["rgba_sha256"]
        j=job["job_id"]
        evidence=lane/"tool-moderation"/(j+".json")
        write_json(evidence,{"job_id":j,"name":row["name"],"attempted":True,"received_generated_file":False,
             "error_verbatim":reply["error_verbatim"],"parsed_error":msg,"editor_input":row["generation_input"],
             "editor_input_sha256":row["generation_input_sha256"],"prompt":reply["prompt"]})
        fields=msg["moderation_details"]
        existing[j]={"job_id":j,"screen_id":ids[j],"batch_id":job["batch_id"],"source":job["source"],
            "formal_art_roles":job["art_roles"],"native_png":str(orig),"native_canvas":row["native_canvas"],
            "native_png_sha256":digest(orig.read_bytes()),"formal_source_rgba_sha256":job["source"]["rgba_sha256"],
            "prompt":reply["prompt"],"tool":"Codex image_gen.imagegen","attempted":True,
            "tool_moderation_stage":fields["moderation_stage"],"tool_moderation_categories":fields.get("categories",[]),
            "tool_message":msg["message"],"tool_error_verbatim":reply["error_verbatim"],
            "tool_receipt":str(evidence),"tool_receipt_sha256":digest(evidence.read_bytes()),
            "original_h_status":"unconfirmed_from_tool_receipt","received_generated_file":False,
            "kind":"explicit_tool_refusal"}
    write_rows(reg,list(existing.values()))
    print("explicit tool refusals:",len(existing))

if __name__=="__main__":
    run(ROOT/"lanes"/sys.argv[1],json.load(sys.stdin))

