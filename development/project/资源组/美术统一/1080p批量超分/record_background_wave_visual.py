"""Pin an operator's file-backed visual decisions to received background jobs."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys
from PIL import Image
from production_index import jsonl,write_rows,write_json

ROOT=Path(__file__).resolve().parent
def main(lane,notes):
    c=lane/"candidate-receipts.jsonl"
    if not c.is_file():
        raise ValueError(f"No staged proofs in {lane}")
    output=[]
    for row in jsonl(c):
        item=notes.get(row["name"])
        if item is None:
            continue
        status,reason=item
        if row.get("output"):
            p=Path(row["output"])
            assert row["output_sha256"]==sha256(p.read_bytes()).hexdigest(),p
            with Image.open(p) as image:
                assert image.format=="PNG" and image.size==(1920,1080),p
        elif status=="ready":
            raise ValueError(f'No verified output for {row["name"]}')
        output.append({**row,"status":status,"reason":reason,"operator_check":"whole stage and original comparison, two seam regions as applicable"})
    assert len(output)==len(notes), f"{len(output)} outputs vs {len(notes)} notes"
    write_rows(lane/"receipts.jsonl",output)
    body={r["name"]:{"status":r["status"],"reason":r["reason"],"output":r["output"],"sha256":r.get("output_sha256")} for r in output}
    write_json(lane/"visual-review.json",body)
    print(dict(Counter(r["status"] for r in output)))

if __name__=="__main__":
    main(ROOT/"lanes"/sys.argv[1],json.load(sys.stdin))

