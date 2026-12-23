"""Cohorts identified only by already approved geometry. No image or voice input."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import re

import programs
import programs2
import programs3
from profile_event import base, exact, sha, need, read, event

HERE=Path(__file__).resolve().parent
R56=programs.R50.parent/"56"
CAL=R56/"surface.gd"
PAPER=R56/"paper.gdshader"
PEN=base.F/"resources/startup-eval"
ROLL="2335786e65919617f642feb1eb34f33642678839f985b6b3d849e4c9861c5bbd"
FIXED={
    CAL:"8d5bd3da7846defa630e36e2822304726827da2a6686d104a87e2060e60d7f78",
    PAPER:"46d7e2267019061e4dbcb1a04537c624d03803fc97e910a7bf304262f1ec80d5",
    PEN/"pressure.gdpart":"acb68a27a619c8ce482d987db66541d27b7851fd5989e2b3f6f0ae55b333c18b",
    PEN/"pressure.gdshaderpart":"63353d9670d4fa9ad364a930fee6692729916ef67fa1f9a15edffec2485ed89b",
    HERE/"programs.py":"02d58ab0eea18bbc0be75284381dc55d0bf99a1f2e2244d384b43d3b21e49a98",
    HERE/"programs2.py":"fac7c4eedb8a9751768f704e087c2bcab38a64856e16aff061af14aa30b06094",
    HERE/"programs3.py":"fe9c7b45ecda08b1f1bec2b4cce553b35e8f50adedcfe3e787b11820af495cc4",
    HERE/"taps.gdpart":"b68c13a5e81f9a66e5f08dd67e99c21f5cc6c9fa70c05cbb7ecfc007ae45b8dc",
}


def pinned():
    audit=programs.provenance()
    for path,digest in FIXED.items():
        need(sha(exact(path))==digest,path)
        audit[path.relative_to(base.ROOT).as_posix()]=digest
    return audit


def controls(path=CAL):
    return json.JSONDecoder().raw_decode(path.read_text("utf8").split("const FINISH := ",1)[1])[0]


def source():
    text=PAPER.read_text("utf8")
    need(text.count('#include "res://routes/eyes/skin.gdshaderinc"')==1, "R56 include drift")
    return text.replace('#include "res://routes/eyes/skin.gdshaderinc"',programs.SKIN.read_text("utf8"))


def stats(path=CAL):
    table=controls(path)
    rows=read(programs.FORMAL/"index.json")["items"]
    links=read(programs.FORMAL/"links.json")
    eligible={v["id"] for name in ("story","gallery") for v in links[name].values()}
    membership={}
    parameters={}
    for key,item in rows.items():
        corrections=table.get(item["sha256"],{})
        eyes=[eye for actor in item["people"] for eye in actor["eyes"]]
        fields=set()
        for n,e in enumerate(eyes):
            c=corrections.get(str(n),{})
            code=c.get("code",0)
            aperture=c.get("aperture",[0,0,0,0])
            fields.add((int(e["style"]),code,aperture[3],len(e.get("knots",[]))))
        roll=item["sha256"]==ROLL
        if not fields:
            group="plain"
            need(not roll,"unexpected paper geometry")
        elif all(entry[1]==0 for entry in fields):
            group="legacy"
        elif fields=={(0,1,0,17)} and not roll:
            group="typical"
        elif all(entry[0]==0 and entry[1]>0 for entry in fields):
            group="custom"
        else:
            need(all(entry[1]>0 for entry in fields),"mixed eye algorithms: keep full")
            group="styles"
        parameters.setdefault(group,set()).update(fields)
        membership[key]=group
    need(len(rows)==242 and len(eligible-rows.keys())==0,"catalog mismatch")
    need(membership["cg:ai_07"]=="typical" and membership["cg:yy_02"]=="custom","sample assignment")
    return dict(all=dict(Counter(membership.values())),active=dict(Counter(membership[k] for k in eligible)),
                data={k:sorted(v) for k,v in parameters.items()},ids=membership)


def prune(shader,group):
    # Legacy assets use eye_at only. All others use finish_eye only.
    block=re.compile(r"if\(cg_finish\[i\]\.x>\.5\) \{ texel\.rgb = finish_eye\([^\n]+\n\s*else \{ texel\.rgb = eye_at\([^\n]+")
    need(len(block.findall(shader))==1,"fragment dispatch")
    body=block.sub("texel.rgb = "+("eye_at" if group=="legacy" else "finish_eye")+"(TEXTURE,texel.rgb,p,i,shut);",shader)
    body=programs.standard(body)
    if group=="custom":
        # Every actor in this group has style 0. YY_02 retains the paper path.
        body=body.replace("int(cg_complexion[i].w)","0")
        body=body.replace("if (cg_holds_paper)", "if (false || cg_holds_paper)")
        body=body[:body.index("vec3 misaki_strand(")]+body[body.index("float cg_brush_home("):]
        body=body[:body.index("vec3 lock_tip(")]+body[body.index("float field_at("):]
        body=body.replace("finish_code","varied_profile")
        body=programs2.strip_if(body,True).replace("varied_profile","finish_code")
        body=body.replace("if (false || cg_holds_paper)","if (cg_holds_paper)")
    elif group=="styles":
        # Only finish 1 is present across the multiple styles, including both sides.
        need(all(t[1]==1 for t in stats()["data"][group]), "new style needs alternate code")
        body=body.replace("int(cg_finish[i].x)","1")
        body=re.sub(r"\bstyle\b","varied_style",body)
        body=programs2.strip_if(body,True)
        body=re.sub(r"\bvaried_style\b","style",body)
    elif group=="legacy":
        body=programs2.strip_if(body,False)
    else:
        raise ValueError(group)
    return programs2.unused(body)


def pressure(body):
    need(body.count("uniform vec4 cg_edge_ink[24];")==1,"missing pen")
    body=body.replace("uniform vec4 cg_edge_ink[24];","uniform vec4 cg_edge_ink[72];")
    start=body.index("float cg_ink_width(")
    end=programs2.end_block(body,body.index("{",body.index("float cg_pressure(")))
    body=body[:start]+(PEN/"pressure.gdshaderpart").read_text("utf8")+body[end:]
    body=body.replace("cg_edge_ink[3*i].rgb","cg_edge_ink[9*i+8].yzw")
    need("cg_ink_width(" not in body,"residual pen function")
    return body


def optimized(shader, taps=False, pen=False):
    result=programs2.native_levels(shader)
    if pen:
        result=pressure(result)
    result=programs.data_texture(result)
    return programs3.taps(result) if taps else result


def typical(raw):
    body=programs.basic(raw)
    body=body[:body.index("vec3 misaki_strand(")]+body[body.index("float cg_brush_home("):]
    body=body[:body.index("vec3 lock_tip(")]+body[body.index("float field_at("):]
    return programs3.common(programs.dynamic_loop(programs2.unused(programs2.strip_if(body,True))))


def blank_programs():
    raw=source()
    common=typical(raw)
    new={
        "minimal":"shader_type canvas_item;\nrender_mode unshaded;\nvoid vertex() {}\nvoid fragment(){COLOR=texture(TEXTURE,UV);}\n",
        "plain":programs2.plain(raw),
        "typical":optimized(common,True,True),
        "custom":optimized(programs.dynamic_loop(prune(raw,"custom")),True,True),
        "styles":optimized(programs.dynamic_loop(prune(raw,"styles")),True,True),
        "legacy":optimized(prune(raw,"legacy")),
        "reference":raw,
    }
    for k,s in new.items():
        need(s.count("{")==s.count("}") and s.count("void fragment()")==1,k)
        defs=set(re.findall(r"(?:float|int|vec[234]|void|bool)\s+(\w+)\s*\(",s))
        remaining=set(re.findall(r"\b(\w+)\(",re.sub(r"//.*","",s)))-defs
        allowed=set("abs clamp cos distance dot float for if int ivec2 ivec3 ivec4 length max min mix sin smoothstep sqrt step texture textureLod texelFetch vec2 vec3 vec4 fwidth fract pow".split())
        need(not remaining-allowed,(k,remaining-allowed))
    return new


if __name__=="__main__":
    pinned()
    result=stats()
    print(result["all"],result["active"],{k:len(v) for k,v in blank_programs().items()})
