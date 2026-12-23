"""Attach successful image editor results to a stable worklist without duplicating raw files."""
from pathlib import Path
from hashlib import sha256
import json
import sys

from PIL import Image
from production_index import jsonl, read_json, write_json

HERE=Path(__file__).resolve().parent
PLAN=HERE.parent/"1080p超分试制_20261125"

def main():
    lane=HERE/"lanes"/sys.argv[1]
    batch=json.load(sys.stdin)
    work=read_json(lane/"work.json")
    jobs={r["job_id"]:r for r in jsonl(PLAN/"原画排单.jsonl")}
    for row in work:
        job=jobs[row["job_id"]]
        assert row["source_rgba_sha256"]==job["source"]["rgba_sha256"]
        row.setdefault("native_canvas",job["source"]["native_canvas"])
        row.setdefault("missing_stage_regions",job["geometry"]["outpainting"]["missing_stage_regions"])
    write_json(lane/"work.json",work)
    names={r["name"] for r in work}
    mapped=lane/"imagegen-results.json"
    receipts={r["name"]:r for r in read_json(mapped)} if mapped.is_file() else {}
    for row in batch["images"]:
        if not row:
            continue
        name=row["name"]
        assert name in names
        if not row.get("path"):
            receipts[name]=row
            continue
        path=Path(row["path"])
        with Image.open(path) as png:
            assert png.format=="PNG"
            w,h=png.size
            png.verify()
        r={**row,"raw_sha256":sha256(path.read_bytes()).hexdigest(),"raw_size":[w,h]}
        if name in receipts and receipts[name].get("path") and receipts[name]!=r:
            raise ValueError(f"Keep already recorded editor response for {name}")
        receipts[name]=r
    write_json(mapped,list(receipts.values()))
    (lane/"prompt.txt").write_text(batch["prompt"]+"\n",encoding="utf8",newline="\n")
    print(len(receipts),sum(r.get("path") is not None for r in receipts.values()))

if __name__=="__main__":
    main()

