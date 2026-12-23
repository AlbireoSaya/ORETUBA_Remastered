#!/usr/bin/env python3
"""Read-only lookup for the fixed OT wait/history source-address index."""
import argparse,hashlib,json,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
V=json.loads((HERE/"版本.json").read_text(encoding="utf-8")); INDEX=HERE/"机器索引.jsonl"
def workspace():
 for p in HERE.parents:
  if (p/"Galgame.md").is_file() and (p/"AGENTS.md").is_file(): return p
 raise RuntimeError("cannot locate Galgame workspace root")
ROOT=workspace(); INPUTS={x["id"]:x for x in V["inputs"]}; CACHE={}
def path_for(i):
 x=INPUTS[i]
 return ROOT/Path(x["path"]) if x["path_kind"]=="project_relative" else Path(x["path"])
def load(i):
 if i not in CACHE:
  x=INPUTS[i]; p=path_for(i); raw=p.read_bytes()
  if hashlib.sha256(raw).hexdigest()!=x["sha256"]: raise RuntimeError("input SHA-256 mismatch: "+i)
  CACHE[i]=json.loads(raw.decode("utf-8"))
 return CACHE[i]
def ptr(doc,p):
 v=doc
 if p=="": return v
 if not p.startswith("/"): raise ValueError("invalid JSON Pointer")
 for k in p[1:].split("/"):
  k=k.replace("~1","/").replace("~0","~"); v=v[int(k)] if isinstance(v,list) else v[k]
 return v
def get(row,key):
 v=row
 for k in key.split("."):
  if not isinstance(v,dict) or k not in v:return None
  v=v[k]
 return v
def main():
 a=argparse.ArgumentParser(description=__doc__)
 a.add_argument("--address"); a.add_argument("--evidence",choices=sorted(V["evidence_packages"]))
 a.add_argument("--case"); a.add_argument("--field",action="append",default=[])
 a.add_argument("--resolve",action="store_true"); a.add_argument("--verify-inputs",action="store_true")
 a.add_argument("--limit",type=int,default=100); x=a.parse_args()
 if x.verify_inputs:
  bad=[]
  for i in V["inputs"]:
   p=path_for(i["id"]); got=hashlib.sha256(p.read_bytes()).hexdigest()
   if got!=i["sha256"]:bad.append({"id":i["id"],"path":str(p),"actual":got,"expected":i["sha256"]})
  print(json.dumps({"verified_inputs":len(V["inputs"])-len(bad),"total_inputs":len(V["inputs"]),"mismatches":bad},ensure_ascii=False))
  if bad:return 2
  if not (x.address or x.evidence or x.case or x.field or x.resolve):return 0
 fields=[]
 for f in x.field:
  if "=" not in f: raise SystemExit("--field must be KEY=VALUE")
  fields.append(f.split("=",1))
 addr=x.address.replace("+",":") if x.address else None; out=[]
 for line in INDEX.read_text(encoding="utf-8").splitlines():
  if not line.strip():continue
  r=json.loads(line); s=r["source"]
  if addr and f'{s["module"]}:{s["pc"]}'!=addr:continue
  if x.evidence and r["evidence_package"]!=x.evidence:continue
  if x.case and x.case not in r["case_tags"]:continue
  if any(str(get(r,k))!=v for k,v in fields):continue
  if x.resolve:
   refs=r["runtime_trace_refs"]
   if x.case:refs=[z for z in refs if z["case"]==x.case]
   anchor=r["source_anchor"]
   r["resolved"]={"source_anchor":ptr(load(anchor["artifact"]),anchor["pointer"]),
    "runtime_trace":[{"case":z["case"],"pointer":z["pointer"],"event":ptr(load(z["artifact"]),z["pointer"])} for z in refs]}
  out.append(r)
  if len(out)>=max(0,x.limit):break
 for r in out:print(json.dumps(r,ensure_ascii=False,separators=(",",":")))
 if not out and not x.verify_inputs:return 1
 return 0
if __name__=="__main__":sys.exit(main())
