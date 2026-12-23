"""Build complete-aspect sources with a uniform scale and no fabricated canvas margins."""
from pathlib import Path
from hashlib import sha256
import json
from PIL import Image, ImageDraw

HERE=Path(__file__).resolve().parent
TARGET=(1920,1080)
def sha(data):
    return sha256(data).hexdigest()

def run():
    rows=json.loads((HERE/"work.json").read_bytes())
    dest=HERE/"stage"
    dest.mkdir(exist_ok=True)
    previews=Image.new("RGB",(900,214*((len(rows)+2)//3)),"#1A1C21")
    texts=ImageDraw.Draw(previews)
    checks=[]
    for i,task in enumerate(rows):
        x,y=300*(i%3),214*(i//3)
        out=dest/(task["name"]+".png")
        with Image.open(task["input"]) as native:
            original=native.convert("RGBA")
        assert sha(original.tobytes())==task["source_rgba_sha256"]
        assert task["geometry"]==[0,0,*TARGET]
        assert task["missing_stage_regions"]==[]
        assert original.width*TARGET[1]==original.height*TARGET[0]
        rgba=(list(original.getchannel("A").getextrema())!=[255,255])
        display=original if rgba else original.convert("RGB")
        rendition=display.resize(TARGET,Image.Resampling.LANCZOS)
        rendition.save(out,compress_level=6)
        with Image.open(out) as f:
            read_back=f.convert("RGBA")
        assert read_back.tobytes()==rendition.convert("RGBA").tobytes()
        uniform=all(a==b for a,b in display.getextrema())
        status_text="source fade plate" if uniform else "whole source frame"
        previews.paste(rendition.convert("RGB").resize((296,167)),(x+2,y+21))
        texts.text((x+4,y+4),f'{task["name"]} | {status_text}',fill="white")
        checks.append({"job_id":task["job_id"],"source":task["source_addr"],"status":"review",
            "output":str(out),"output_sha256":sha(out.read_bytes()),"output_rgba_sha256":sha(read_back.tobytes()),
            "prompt":"同比放大到 1920×1080，保持整个原画与透明度。",
            "tool":{"reported_tool":"Pillow Lanczos original-only uniform 3/2 resampling","new_ai_request":False},
            "reason":"原画已是 16:9，无缺失画面；按原像同比放大。",
            "asset_generation_scope":"current_source_resampling","native_uniform_fade_plate":uniform,
            "source_content_box":[0,0,*TARGET]})
    previews.save(HERE/"whole-stage-preview.jpg",quality=91)
    (HERE/"candidate-receipts.jsonl").write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in checks),encoding="utf8")
    print(len(checks))

if __name__=="__main__":
    run()

