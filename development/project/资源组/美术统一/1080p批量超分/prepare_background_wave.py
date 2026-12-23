from argparse import ArgumentParser
from contextlib import ExitStack, closing
from pathlib import Path
from hashlib import sha256
import sys,json,re
from urllib.parse import urlsplit
from urllib.request import url2pathname
from PIL import Image
ROOT=Path(__file__).resolve().parent
PLAN=ROOT.parent/"1080p超分试制_20261125"
PROJECT=ROOT.parents[2]
TOOLS=PROJECT/"编程组/统一素材索引"
sys.path.insert(0,str(TOOLS))
from build_portrait_expressions import DEFAULT_DB,OriginalReader,read_db,original_db_asset
from build_picture_gallery import verified_local_png,extraction_candidates
from production_index import aggregate,jsonl,read_json,write_json

def prepare(name,count,canvas,ordinary_only,selected=None):
 lane=ROOT/"lanes"/name
 if (lane/"work.json").is_file():
  print(read_json(lane/"work.json")[0]["name"])
  return
 _,idx,_=aggregate(ROOT,PLAN,[])
 claimed=set()
 for x in (ROOT/"lanes").glob("background-wave*/work.json"):
  if x.parent.name=="background-wave06": continue
  claimed.update(r["job_id"] for r in read_json(x))
 prior=ROOT/"lanes/background-prior-deliveries"
 verified_wide=prior/"verified-prior-widescreen.jsonl"
 if verified_wide.is_file():
  claimed.update(row["job_id"] for row in jsonl(verified_wide))
 verified_2x=prior/"verified-sources-2x.jsonl"
 references={row["job_id"]:row for row in jsonl(verified_2x)} if verified_2x.is_file() else {}
 jobs=[r for r in jsonl(PLAN/"原画排单.jsonl")
       if (selected is None or r["job_id"] in selected) and r["queue_kind"]=="background" and (canvas is None or r["source"]["native_canvas"]==canvas)
        and r["job_id"] not in claimed and idx[r["job_id"]]["status"]=="missing"
        and (not ordinary_only or re.fullmatch(r"(?:bg|bld|bgi)(?:\d+[\w_]*|_(?:white|black))",Path(r["source"]["name"]).stem,re.I))]
 jobs=jobs[:count]
 lane.mkdir(parents=True,exist_ok=True)
 prompts=("Return one final PNG exactly 1920 pixels wide and 1080 pixels high. "
          "Edit the supplied original game image directly in a single pass. "
          "Keep its entire composition in the intended stage rectangle at uniform scale; "
          "paint continuous scenery into the missing regions only. Preserve linework, "
          "lighting, lettering, expressions, and any positions needed by other layers. "
          "No bars, cropping, stretching, or added characters. Output only the finished image.")
 (lane/"prompt.txt").write_text(prompts,encoding="utf8",newline="\n")
 rows=[]
 with ExitStack() as stack:
  db=stack.enter_context(closing(read_db(DEFAULT_DB)))
  options=extraction_candidates()
  assets={i:original_db_asset(db,(r["source"]["source"],r["source"]["key"])) for i,r in enumerate(jobs)}
  reader=OriginalReader(stack,assets,None)
  for i,r in enumerate(jobs):
   a=r["source"]; tag=Path(a["name"]).stem.lower()
   image,current=verified_local_png(assets[i],options)
   if image is None or not current:
    image,_=reader.get(i)
    output=lane/"sources"/f"{i:03d}-{tag}.png"
    output.parent.mkdir(exist_ok=True)
    image.save(output)
    current=output
   current=Path(url2pathname(urlsplit(current).path)) if isinstance(current,str) and current.startswith('file:') else Path(current)
   assert current.is_file()
   assert image.mode=="RGBA" and list(image.size)==a["native_canvas"] and sha256(image.tobytes()).hexdigest()==a["rgba_sha256"]
   # Original archive names can collide across distinct active variants.
   tag=tag if tag not in {x["name"] for x in rows} else tag+"-"+a["source"].lower()+r["job_id"][-4:]
   ref=references.get(r["job_id"])
   rows.append({"job_id":r["job_id"],"name":tag,"input":str(current),"source":a["key"],
                "native_canvas":a["native_canvas"],"missing_stage_regions":r["geometry"]["outpainting"]["missing_stage_regions"],
                "art_roles":r.get("art_roles",[]),
                "generation_input":str(current),
                "generation_input_sha256":sha256(current.read_bytes()).hexdigest(),
                "generation_input_type":"exact_original", "legacy_reference":ref["legacy_2x_source"] if ref else None,
                "source_addr":{"source":a["source"],"key":a["key"],"rgba_sha256":a["rgba_sha256"]},
                "source_rgba_sha256":a["rgba_sha256"],"geometry":r["geometry"]["provisional_content_rect"]})
 write_json(lane/"work.json",rows)
 print(json.dumps({"lane":str(lane),"names":[x["name"] for x in rows]},ensure_ascii=False))

if __name__=="__main__":
 a=ArgumentParser()
 a.add_argument("lane")
 a.add_argument("--count",type=int,default=16)
 a.add_argument("--canvas",nargs=2,type=int,default=[800,600])
 a.add_argument("--any-canvas",action="store_true")
 a.add_argument("--all-formal-backgrounds",action="store_true")
 a.add_argument("--job-list",type=Path)
 p=a.parse_args()
 if not re.fullmatch(r"background-wave\d+",p.lane): raise ValueError("background-waveNN required")
 selected=set(p.job_list.read_text(encoding='utf-8-sig').splitlines()) if p.job_list else None
 prepare(p.lane,p.count,None if p.any_canvas else p.canvas,not p.all_formal_backgrounds,selected)
