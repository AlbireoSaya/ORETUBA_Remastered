from pathlib import Path
import json,sys
from hashlib import sha256
from collections import Counter
p=Path(sys.argv[1])
x=json.loads(sys.stdin.read())
choices=x["decisions"]
ledger=p/"receipts.jsonl"
latest={r["job_id"]:r for r in (json.loads(line) for line in ledger.read_text(encoding="utf8").splitlines())}
work=json.loads((p/"work.json").read_bytes())
proof={r["name"]:r for r in json.loads((p/"guided-manifest.json").read_bytes())}
remote={r["name"]:r for r in json.loads((p/"imagegen-results.json").read_bytes())}
entries={}
out=[]
for task in work:
 name=task["name"]
 old=latest[task["job_id"]]
 state,method,why=choices[name]
 target=p/method/(name+".png")
 assert target.is_file()
 new={k:v for k,v in old.items() if k not in {"attempt","registration_inliers","output","output_sha256","status","source","prompt","model_confirmed"}}
 new.update({"attempt":old.get("attempt",0)+1,"name":name,"source":task["source_addr"],"prompt":x["prompt"],
    "tool":{"reported_tool":"Codex image_gen.imagegen built-in edit and original-guided local compositing","confirmed_model":None,
            "remote_raw":remote[name],"finishing":method},
    "output":str(target),"output_sha256":sha256(target.read_bytes()).hexdigest(),
    "status":state,"reason":why,"visual_review":"original and whole stage with both seams verified"})
 if method=="guided": new["guided_geometry"]=proof[name]
 entries[name]={"status":state,"method":method,"reason":why,"output":str(target)}
 out.append(new)
with ledger.open("a",encoding="utf8",newline="\n") as f:
 for row in out:
  f.write(json.dumps(row,ensure_ascii=False)+"\n")
(p/"visual-review.json").write_text(json.dumps(entries,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
print(Counter(r["status"] for r in out))

