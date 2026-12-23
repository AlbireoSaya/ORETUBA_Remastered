"""Make neutral-mask editing guides without changing native scene geometry."""
from pathlib import Path
from PIL import Image
from hashlib import sha256
import sys
from production_index import read_json, write_json

PROD=Path(__file__).resolve().parent

def build(lane):
    work=lane/"work.json"
    tasks=read_json(work)
    guides=lane/"guides"
    guides.mkdir(exist_ok=True)
    for task in tasks:
        l,t,r,b=task["geometry"]
        with Image.open(task["input"]) as original:
            source=original.convert("RGBA")
            assert sha256(source.tobytes()).hexdigest()==task["source_rgba_sha256"]
        placed=source.resize((r-l,b-t),Image.Resampling.LANCZOS)
        guide=Image.new("RGB",(1920,1080),(106,105,110))
        guide.paste(placed,(l,t),placed.getchannel("A"))
        target=guides/(task["name"]+".png")
        guide.save(target)
        task.update(guide=str(target),guide_sha256=sha256(target.read_bytes()).hexdigest())
    write_json(work,tasks)
    print(len(tasks))

if __name__=="__main__":
    build(PROD/"lanes"/sys.argv[1])

