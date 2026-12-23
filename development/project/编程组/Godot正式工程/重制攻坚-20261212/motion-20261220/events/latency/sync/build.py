"""Derive an isolated renderer from one original source. No package or game is touched."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import hashlib
import json
import re
import sys

HERE=Path(__file__).resolve().parent
LAT=HERE.parent
sys.path.insert(0,str(LAT))
import brackets
import compose
import lab6
import programs
import programs2
import survey
from fixed import check as fixed
from profile_event import combined, event, sha, read, need, exact

R03="2a65f146f7816bb40d7a80badf90b9f0d2bcce471759fc05fbeee142c7d1e334"
R58=("57","7a4e269f81334a50d789ea76247a04fea91fb85919ae007fb3b293dabfc1b5e4",
     "46d7e2267019061e4dbcb1a04537c624d03803fc97e910a7bf304262f1ec80d5")
LOCK={
    LAT/"compose.py":"43afd66bd4821a08a676e5cfecd62737a0c73a867f1b15a67fd153d880683111",
    LAT/"survey.py":"3222f9ee06c10369c452206d506adc955a25d26b097ba105fb33eb3659dc1e78",
    LAT/"lab6.py":"bc27eeb891f8ebf0a1f7a1867a94d46444b6f9ed5bde38267a7d1ca615e496cd",
    LAT/"brackets.py":"8939ffc383e85664fc7f9d334326fd9d507758337f5ad6ec20ce84ca3916ca58",
    LAT/"span.gdpart":"4dd029a11daa735ec4d10131d55ca888d8778804629c77ee6b6852a7e1aac538",
    LAT/"fixed/check.py":"bebe97c553ec3d24fe39d2c67927665db964928a4d6134c5787f26bf7015f709",
    LAT/"fixed/manifest.json":"1a0c83cb76a39e401fd4a76f5748f18311e48b4c1780bb2dbd2dab78af925744",
    LAT/"fixed/project/motion/events.gd":"8557ce359a4caba5d988e2e269b776be1b20aa7f8c17a35ad9fbe0e4d2953b21",
    LAT.parent/"seals/r03.json":R03,
}
once=fixed.once
digest=compose.digest


def validate(origin):
    survey.pinned()
    for path,stamp in LOCK.items():
        need(sha(exact(path))==stamp,path)
    need(re.fullmatch("[0-9]{2,3}",origin[0]),"revision number")
    root=survey.R56.parent/origin[0]
    new=exact(root/"surface.gd",survey.R56.parent)
    shader=exact(root/"paper.gdshader",survey.R56.parent)
    need(sha(new)==origin[1] and sha(shader)==origin[2],"renderer inputs")
    template=read(LAT.parent/"seals/r03.json")["files"]
    need(len(template)==9,"unexpected parent")
    for name,row in template.items():
        ref=(LAT/"otv/project"/name if name=="formal/otv_full_stage_host.gd" else
             compose.SEALED.parents[1]/name)
        need(sha(exact(ref))==row["sha256"],"inconsistent r03 member "+name)
    manager=(LAT/"fixed/project/motion/events.gd").read_text("utf8")
    need(fixed.specialize()["motion/events.gd"]==manager,"manager drift")
    need(json.loads(json.dumps(fixed.cohort()["mixed"]))==read(LAT/"fixed/manifest.json")["mixed"],
         "mixed entry tests")
    # R56 lab input and the later trial use the same geometry, slot order and AA intervals.
    old=survey.controls()
    controls=survey.controls(new)
    need(old.keys()==controls.keys() and old[event.IMAGE]==controls[event.IMAGE],"different sample or missing keys")
    changed=[]
    for key,table in controls.items():
        need(old[key].keys()==table.keys(),"eye count")
        for n,entry in table.items():
            prior=old[key][n]
            need(prior.get("aperture")==entry.get("aperture"),"recheck abscissas before reuse")
            if prior!=entry:
                changed.append((key,n))
    need(sum(map(len,controls.values()))==419,"eye coverage")
    return new,shader,manager,changed


def classification(src):
    controls=survey.controls(src)
    table=read(compose.SEALED/"index.json")["items"]
    links=read(compose.SEALED/"links.json")
    result=Counter()
    multi=Counter()
    ids=defaultdict(set)
    assignments=defaultdict(dict)
    def choose(item,mode,closure):
        cfg=controls.get(item["sha256"],{})
        eyes=[e for a in item["people"] for e in a["eyes"]]
        if item["sha256"]==survey.ROLL:
            return "paper"
        if not eyes or (mode=="breath" and closure==0.):
            return "plain"
        for k,eye in enumerate(eyes):
            c=cfg.get(str(k),{})
            aperture=c.get("aperture",[])
            if (eye.get("style")!=0 or c.get("code")!=1 or len(aperture)!=4 or aperture[3]!=0
                    or len(eye.get("knots",[]))!=17):
                return "paper"
        return "basic"
    expected=survey.stats(src)["ids"]
    for group in ("story","gallery"):
        for label,entry in links[group].items():
            mode=entry["mode"]
            key=entry["id"]
            item=table[key]
            choice=choose(item,mode,0. if mode=="breath" else None)
            need(choice==("plain" if mode=="breath" else "basic" if expected[key]=="typical" else "paper"),
                 "unexpected specialization "+key)
            if mode=="motion" and choice=="basic":
                need(choose(item,"motion",0.)=="basic","start of a blink must not disable later frames")
            result[group+"/"+choice]+=1
            multi[group+"/"+choice]+=int(len(item["people"])>1)
            ids[choice].add(key)
            assignments[key][mode]=(group,label,choice)
    mixed={k:d for k,d in assignments.items() if len(d)==2}
    need(len(mixed)==14 and sum(result.values())==514 and len(assignments)==236,"entry count")
    for key,d in mixed.items():
        for seq in [("breath","motion","breath"),("motion","breath","motion")]:
            for request in seq:
                group,label,wanted=d[request]
                need(links[group][label]["id"]==key and choose(table[key],request,0.)==wanted,"stale mode")
            need(d["breath"][2]=="plain" and d["motion"][2]!="plain","mixed path dropped motion")
    return dict(entries=dict(result),multiple=dict(multi),ids={k:len(v) for k,v in ids.items()},mixed=mixed)


def variants(raw,kind):
    # Only this cohort may omit specialty eye code. The full source remains available.
    common=survey.typical(raw)
    need("cg_lower_brush[2*i]" in common and "cg_lower_brush[2*i+1]" in common,"lower brush missing")
    if re.search(r"span_ink\.w\s*>\s*\.55",raw):
        need(re.search(r"span_ink\.w\s*>\s*\.55",common),"new brush guard missing")
    need(kind in ("base_lut","span_lut"),"unsupported candidate")
    if kind=="span_lut":
        checks=brackets.check_support()
        need(checks["tests"]==11910 and checks["minimum_support_margin"]>.9 and checks["differences"]==0,"invalid spans")
        basic=lab6.generate(common,False,False)
    else:
        basic=survey.optimized(common)
    need("cg_pre_taps" not in basic and "texelFetch(cg_lookup" in basic and "textureLod(" in basic,"sampling drift")
    need(len(programs.point_tables(raw))==21 and list(programs.point_tables(raw))[-1]=="cg_lower_brush","lookup shape")
    return {"basic.gdshader":basic,"plain.gdshader":programs2.plain(raw)}


def bind(surface,parts,raw,kind):
    # Keep the original eye corrections, geometry, clocks and complete fallback.
    surface=compose.bind_lut(compose.optional(compose.access_safe(surface),parts),raw)
    surface=once(surface,'if eye.get("style",-1)!=0 or settings.get("code",0)!=1:',
        'var aperture: Array = settings.get("aperture",[])\n'
        '\t\t\tif eye.get("style",-1)!=0 or settings.get("code",0)!=1 or aperture.size()!=4 \\\n'
        '\t\t\t\t\tor aperture[3]!=0 or eye.get("knots",[]).size()!=17:')
    surface=once(surface,'\tif count==0 and not paper_roll:\n',
        '\tvar fixed: bool = card.get("fixed_expression",false)==true\n\tif (count==0 or fixed) and not paper_roll:\n')
    surface=once(surface,'\tif count>0 and simple and not paper_roll:\n','\tif count>0 and simple and not fixed and not paper_roll:\n')
    if kind=="span_lut":
        helper=(LAT/"span.gdpart").read_text("utf8")
        sig="func _sample_windows(count:int,points:PackedVector4Array,bounds:PackedVector4Array,units:PackedVector4Array,gaps:PackedVector4Array)"
        helper=once(helper,'func _lab_window_table(paper:LatencyPaper)',sig)
        helper=once(helper,'\tvar count:int=paper.details().eyes\n\tvar points:PackedVector4Array=paper.upload.cg_knots\n','')
        for a,b in [("paper.upload.cg_bounds","bounds"),("paper.upload.cg_metrics","units"),("paper.upload.cg_aperture","gaps")]:
            helper=once(helper,a,b)
        surface=once(surface,'\t\tif not _bind_lookup([','\t\tvar windows:=_sample_windows(eye_count,knots,spans,metrics,gaps)\n'
            '\t\tif windows.size()!=48 or not _bind_lookup([')
        surface=once(surface,',brush]):\n',',brush,windows]):\n')+"\n"+helper
    need(not any(w in surface for w in ("ApprovedMedia","LASH_PAIR","cg/paper.gdshader","asset_io.gd","paper.upload")),"auxiliary access")
    return surface


def derive(origin,kind):
    data,shader,manager,changes=validate(origin)
    paper=shader.read_bytes().decode("utf8")
    raw=once(paper,'#include "res://routes/eyes/skin.gdshaderinc"',programs.SKIN.read_text("utf8"))
    may=variants(raw,kind)
    surface=bind(data.read_text("utf8"),may,raw,kind)
    contract=(compose.SEALED/"contract.gd").read_bytes().decode("utf8")
    contract=once(once(contract,compose.PAPER,digest(paper)),compose.SURFACE,digest(surface))
    parts={"motion/events/"+name:body for name,body in may.items()}
    parts.update({"motion/events.gd":manager,"motion/events/surface.gd":surface,
                  "motion/events/contract.gd":contract,"motion/events/paper.gdshader":paper})
    for name,body in parts.items():
        if name.endswith(".gd"):
            combined.parse_gd(body.encode("utf8"))
        else:
            need(body.count("{")==body.count("}") and body.count("void fragment()")==1,"malformed shader")
    need(digest(paper)==origin[2] and json.JSONDecoder().raw_decode(surface.split("const FINISH := ",1)[1])[0]==survey.controls(data),
         "final renderer drift")
    manifest={"schema":"events-sync-diagnostic/1","diagnostic":True,"publishable":False,"base":R03,"source":list(origin),
        "helper":sha(exact(Path(__file__).resolve())),"variant":kind,"from_lab56_different_eyes":changes,
        "routes":classification(data),"files":{k:digest(v) for k,v in sorted(parts.items())}}
    return parts,(json.dumps(manifest,sort_keys=True,ensure_ascii=False,indent=2)+"\n").encode("utf8")


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source",nargs=3,default=R58,metavar=("REV","SURFACE_SHA","SHADER_SHA"))
    cli.add_argument("--variant",choices=["base_lut","span_lut"],default="base_lut")
    cli.add_argument("--write",metavar="PLAN_SHA")
    cli.add_argument("--check",metavar="PLAN_SHA")
    args=cli.parse_args()
    need(not(args.write and args.check),"write or verify")
    parts,manifest=derive(args.source,args.variant)
    record=json.loads(manifest)
    pin=hashlib.sha256(manifest).hexdigest()
    print(pin,record["variant"],record["routes"]["entries"],record["routes"]["ids"],len(record["routes"]["mixed"]))
    if not args.write and not args.check:
        return
    need(pin==(args.write or args.check),"plan mismatch")
    files={"project/"+k:body.encode("utf8") for k,body in parts.items()}
    files["production.txt"]="".join(k+"\n" for k in sorted(parts)).encode("utf8")
    files["manifest.json"]=manifest
    if args.write:
        need(all(not (HERE/k).exists() for k in files),"candidate exists")
    for path,content in files.items():
        target=HERE/path
        if args.write:
            target.parent.mkdir(parents=True,exist_ok=True)
            exact(target.parent,HERE)
            with target.open("xb") as out:
                out.write(content)
        need(exact(target,HERE).read_bytes()==content,path)
    print("verified",record["files"])


if __name__=="__main__":
    main()
