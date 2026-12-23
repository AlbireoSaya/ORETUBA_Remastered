from pathlib import Path
from PIL import Image
import json,sys
base=Path(sys.argv[1])
for r in json.load(sys.stdin):
 p=base/"lanes"/("background-wave"+r["w"])
 w=json.loads((p/"work.json").read_bytes())
 t=next(x for x in w if x["name"]==r["n"])
 raw=Path(r["path"])
 out=p/"stage"/(r["n"]+".png")
 with Image.open(raw) as im: origin=list(im.size)
 result=None
 if out.is_file():
  with Image.open(out) as im: result=list(im.size)
 print(r["n"],t["source"],t["job_id"],origin,result,str(out))
