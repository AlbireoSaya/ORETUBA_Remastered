"""Prepare or revalidate the approved trial's paired special-eye probe. No image or engine access."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import build
import lab4
import programs
import survey
from profile_event import combined, read, need, exact, sha

R60=("60","4a71c060c24c462aa84027998b22a4ee98d8a7c7ea0da26cec0c5081308d6f35",
     "43fcd1790a69f03bd1f32c274b5f45f3cb5a49a9a74639de65fd81c34a4bc5b6")
PICK={11:"cg:ai_38",64:"cg:cg_hiy04a",89:"cg:hiy09",90:"cg:hiy10",214:"cg:yy_02",237:"cg:e_mis51",
      192:"cg:nar66",193:"cg:nar66a",236:"cg:e_kob27b"}
TEMPLATE=HERE/"special.gdpart.in"
MASTER=survey.R56.parent/"59/wide.jsonl"
LOCK={TEMPLATE:"9368dfd99bffbed82ea043e31d9183ea0fee4e51c0aafaa8c67416e3a8f7d461",
      MASTER:"a448e026155489b60f051f5582a2efbed5c282742c07bab23d6cd807a6d4c427",
      MASTER.with_name("candidate.gd"):"4735d2a771dfa0b690f16dd8d49974ebc5993cd89809658a9547389c72dfd236",
      HERE/"build.py":"cf5cbf3f276beea3799c77d798c34019098509867c5622b54880fd9bbcc9493d",
      HERE.parent/"lab4.py":"66a85fa44412b552694d1e0f4d37863cb60dafde325e0e7e7938de5a7b6c2e95"}


def shaders(raw):
    output={}
    for name in ("custom","styles","legacy"):
        piece=survey.prune(raw,name)
        if name!="legacy":
            piece=programs.dynamic_loop(piece)
        output[name]=survey.optimized(piece)
    output["typical"]=build.variants(raw,"base_lut")["basic.gdshader"]
    for k,s in output.items():
        need(s.count("void fragment()")==1 and s.count("{")==s.count("}") and "cg_pre_taps" not in s,k)
        need(("eye_at(" in s)==(k=="legacy") and ("finish_eye(" in s)==(k!="legacy"),"eye dispatch "+k)
        need(("if (cg_holds_paper)" in s)==(k=="custom") and "bool pointed_end=root_mode>0." in s,"paper / brush "+k)
        need("texelFetch(cg_lookup" in s and "textureLod(" in s and "cg_original_lid," not in s,"texture inputs")
        names=set(re.findall(r"(?:float|int|vec[234]|void|bool)\s+(\w+)\s*\(",s))
        calls=set(re.findall(r"\b(\w+)\(",re.sub(r"//.*","",s)))-names
        builtins=set("abs clamp cos distance dot float floor for if int ivec2 ivec3 ivec4 length max min mix sign sin smoothstep sqrt step texelFetch textureLod vec2 vec3 vec4 fract pow".split())
        need(not calls-builtins,(k,calls-builtins))
    return output


def source():
    for p,pin in LOCK.items():
        need(sha(exact(p))==pin,p)
    src,paper,_,_=build.validate(R60)
    by_id=survey.stats(src)["ids"]
    raw=build.once(paper.read_text("utf8"),'#include "res://routes/eyes/skin.gdshaderinc"',programs.SKIN.read_text("utf8"))
    groups=shaders(raw)
    lut=programs.point_tables(raw)
    items=read(programs.FORMAL/"index.json")["items"]
    origin=[json.loads(line) for line in MASTER.read_bytes().splitlines()]
    need(len(items)==len(origin)==242,"trial shape")
    parties=json.JSONDecoder().raw_decode(src.read_text("utf8").split("const LASH_PAIR := ",1)[1])[0]
    plans=[]
    for n,key in PICK.items():
        ref=origin[n-1]
        card=items[key]
        need(ref["id"]==key and ref["n"]==n and card["sha256"]==ref["sha256"] and
             card["mode"]=="motion" and card["sha256"] not in parties,"unverified or auxiliary image "+key)
        plans.append(dict(n=n,id=key,sha=card["sha256"],size=card["size"],rect=card["rect"],
                          eyes=sum(len(a["eyes"]) for a in card["people"]),variant=by_id[key]))
    deps={"res://motion/cg/index.json":build.compose.INDEX,"res://motion/cg/surface.gd":R60[1],
          "res://motion/cg/paper.gdshader":R60[2],"res://routes/eyes/skin.gdshaderinc":sha(programs.SKIN)}
    settings=dict(NAMES=list(lut),LENGTHS=list(lut.values()),DEPS=deps,KEYS=plans,H={k:build.digest(s) for k,s in groups.items()})
    block="".join("const _PAIR_"+name+":="+json.dumps(val,separators=(",",":"))+"\n" for name,val in settings.items())
    code=block.encode("utf8")+lab4.embed(groups,"pair")+b"\n"+TEMPLATE.read_bytes()
    original=MASTER.with_name("candidate.gd").read_bytes()
    anchor=b'func run(host:SceneTree) -> Dictionary:'
    need(original.count(anchor)==1,"trial host")
    combined.parse_gd(original.replace(anchor,code+b"\n"+anchor))
    return code,settings


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true")
    args=cli.parse_args()
    body,meta=source()
    target=HERE/"special60.gdpart"
    if args.write:
        with target.open("xb") as out:
            out.write(body)
    need(exact(target,HERE).read_bytes()==body,"probe changed")
    print(sha(target),len(body),meta["H"],[(r["n"],r["variant"]) for r in meta["KEYS"]])
