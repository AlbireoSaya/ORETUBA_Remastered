"""Exactly the remaining distinct trial profiles. Same private comparison as R62, no alternate pictures."""
from pathlib import Path
import argparse
from collections import Counter
import json
import sys
import build
import special
import lab4
import programs
import survey
from profile_event import combined, read, need, exact, sha

HERE=Path(__file__).resolve().parent
R63=("63",special.R60[1],"ccbcf8f26edaa86fa6b39a73e2db5d1afac9a849eb50d13638332b5fede5cd4b")
NUMBERS=(6,8,9,17,18,42,44,49,65,70,75,80,81,82,84,91,95,96,101,103,107,113,114,126,154,157,160,161,165,166,167,177,211,221,233)


def source():
    need(sha(exact(HERE/"special.py"))=="0dd1a30ed061531695596f51df2adc32cd08819c2996a67d938fa7af0048d5f9","generator")
    for p,pin in special.LOCK.items():
        need(sha(exact(p))==pin,p)
    src,paper,_,_=build.validate(R63)
    atlas=survey.stats(src)["ids"]
    links=read(build.compose.SEALED/"links.json")
    cards=read(build.compose.SEALED/"index.json")["items"]
    selected=[row for g in ("story","gallery") for row in links[g].values()
              if row["mode"]=="motion" and atlas[row["id"]] in ("custom","styles","legacy")]
    need(len(selected)==78 and len({row["id"] for row in selected})==41,"special subset")
    remaining={row["id"] for row in selected}-set(special.PICK.values())
    source_rows=[json.loads(row) for row in special.MASTER.read_bytes().splitlines()]
    pick=[row for row in source_rows if row["id"] in remaining]
    need(tuple(row["n"] for row in pick)==NUMBERS and len({row["sha256"] for row in pick})==35,"expected 35 distinct trial rasters")
    pair=json.JSONDecoder().raw_decode(src.read_text("utf8").split("const LASH_PAIR := ",1)[1])[0]
    plans=[]
    for row in pick:
        key=row["id"]
        c=cards[key]
        need(c["mode"]=="motion" and row["sha256"]==c["sha256"] and c["sha256"] not in pair,"auxiliary or unapproved "+key)
        plans.append(dict(n=row["n"],id=key,sha=c["sha256"],size=c["size"],rect=c["rect"],
                          eyes=sum(len(a["eyes"]) for a in c["people"]),variant=atlas[key]))
    need(Counter(a["variant"] for a in plans)=={"custom":30,"styles":5},"wrong variants")
    raw=build.once(paper.read_text("utf8"),'#include "res://routes/eyes/skin.gdshaderinc"',programs.SKIN.read_text("utf8"))
    variants={k:v for k,v in special.shaders(raw).items() if k in ("custom","styles")}
    need(all("root_mode==4. && shut>.211 && shut<.332" in v for v in variants.values()),"R63 brush interval lost")
    lut=programs.point_tables(raw)
    deps={"res://motion/cg/index.json":build.compose.INDEX,"res://motion/cg/surface.gd":R63[1],
          "res://motion/cg/paper.gdshader":R63[2],"res://routes/eyes/skin.gdshaderinc":sha(programs.SKIN)}
    params=dict(NAMES=list(lut),LENGTHS=list(lut.values()),DEPS=deps,KEYS=plans,H={k:build.digest(v) for k,v in variants.items()})
    head="".join("const _PAIR_"+n+":="+json.dumps(v,separators=(",",":"))+"\n" for n,v in params.items())
    code=head.encode("utf8")+lab4.embed(variants,"pair")+b"\n"+special.TEMPLATE.read_bytes()
    prior=special.MASTER.with_name("candidate.gd").read_bytes()
    anchor=b'func run(host:SceneTree) -> Dictionary:'
    combined.parse_gd(prior.replace(anchor,code+b"\n"+anchor))
    return code,params


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write",action="store_true")
    args=cli.parse_args()
    body,metadata=source()
    target=HERE/"special63.gdpart"
    if args.write:
        with target.open("xb") as stream:
            stream.write(body)
    need(exact(target,HERE).read_bytes()==body,"probe changed")
    print(sha(target),len(body),metadata["H"],[(p["n"],p["id"]) for p in metadata["KEYS"]])
