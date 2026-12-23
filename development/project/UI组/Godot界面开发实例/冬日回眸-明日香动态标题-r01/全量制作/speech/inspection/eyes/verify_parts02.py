"""校验初次实机读数、关联回执和诊断结果。默认仅核对签名，--recompute 只读复算。"""
from audit import OUT,H,U,P,ROOT,PROBE,MOTION,need,digest,read,write,encode
from pathlib import Path
import argparse, subprocess, sys
HERE=PROBE.parent
PIN=HERE/"parts02.freeze.json"
SCRIPTS=("audit.py","inspect_pixels.py","origins.py","donors.py","boundaries.py",
         "source_examples.py","crosscheck.py","verify_parts02.py")
LOCAL=(*SCRIPTS,"inspector.gd","seen-parts02.jsonl","tears.json","实测与复现.md")
OUTPUT=("summary.json","eyes.jsonl","alarms.jsonl","origins.json","origins.jsonl","donors.jsonl",
        "boundaries.jsonl","source_examples.json","391复核.tsv","crosscheck.json")

def receipt():
    base=OUT/"parts02"
    capture=H/"release/parts02"
    summary=read(base/"summary.json")
    cross=read(base/"crosscheck.json")
    files=[HERE/name for name in LOCAL]+[base/name for name in OUTPUT]
    raw=[capture/name for name in summary["captured"]]
    raw.extend([H/"release/small01/probe.json",H/"release/small01/har01g-half.png"])
    raw.extend(H/"eye_sight"/who/"parts02.json" for who in cross["groups"])
    raw.extend([MOTION/"portraits/index.json",MOTION/"faces/lids.json",MOTION/"faces/companion.gd",
          MOTION/"faces/eyes.gdshaderinc",MOTION/"catalog/index.json",P.parent/"project/motion/asset_map.json",
          P.parent/"project/actor/face/face.gd",P.parent/"project/motion.gd",U/"renderer/r03e/portrait.gdshader",
          U/"renderer/r03e/face.gd"])
    def pin(paths):
        for p in paths:need(p.is_file() and p.resolve().is_relative_to(ROOT),str(p))
        return {p.relative_to(ROOT).as_posix():digest(p) for p in paths}
    source=pin(raw)
    def check(p,want):need(source[p.relative_to(ROOT).as_posix()]==want,p.name+" 版本变化")
    for key,sha in summary["captured"].items():check(capture/key,sha)
    for who,r in cross["groups"].items():check(H/"eye_sight"/who/"parts02.json",r["sha256"])
    for name in ("portrait.gdshader","face.gd"):check(U/"renderer/r03e"/name,summary["runtime"]["motion/faces/"+name])
    check(P.parent/"project/motion/asset_map.json",read(base/"origins.json")["map_sha256"])
    need(digest(PROBE)==summary["helpers"]["inspection/eyes/inspector.gd"],"采样代码不符")
    # 档案只核准入组件，避免整包读取未用的素材。原图组件按自身 SHA 由 origins.py 复算。
    return {"batch":"parts02","source":source,"work":pin(files),
            "component_hashes":"origins.jsonl/input_sha256, source_examples.json/sha256",
            "scope":"WINGS-SPEECH-03 眼睛初次排查。仅适用于 parts02，试验和后续批次分开签名。"}

def run():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--recompute",action="store_true")
    args=p.parse_args()
    need(PIN.is_file(),"缺少冻结摘要")
    frozen=read(PIN)
    need(receipt()==frozen,"输入或交付已变动，请按原批次证据复核")
    if args.recompute:
        for name in SCRIPTS[1:-1]:
            params=[] if name in ("source_examples.py","crosscheck.py") else ["parts02"]
            if name in ("inspect_pixels.py","origins.py"):params.append("--full")
            result=subprocess.run([sys.executable,"-B","-X","utf8",str(HERE/name),*params,"--check"],
                                  check=True,stdout=subprocess.PIPE,encoding="utf8")
            print(name,"复算成功",flush=True)
        need(receipt()==frozen,"复核过程中证据漂移")
    print("parts02",digest(PIN),len(frozen["source"]),"份输入，",len(frozen["work"]),"份产物")

if __name__=="__main__":run()
