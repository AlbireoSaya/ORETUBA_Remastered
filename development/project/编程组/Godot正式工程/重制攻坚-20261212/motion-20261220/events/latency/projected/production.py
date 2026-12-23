"""Rebuild the whole events module from the signed r03 sources and the reviewed R63 drawing rules."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import inventory as inv
import assessment
import programs
from profile_event import base,WORK,combined,exact,need,sha,read,isolate

HERE=inv.HERE
ROOT=inv.LAT.parent
OLD=WORK/"source-r03"
ORIGIN=base.I.parent/"speech/inspection/eventcritical/combined65/R63"
LIST="production.txt"
R03="2a65f146f7816bb40d7a80badf90b9f0d2bcce471759fc05fbeee142c7d1e334"
MEMBERS="e57661c9382206c0a4c29bdcaab6d6f7997540d87556f36e2ea5252d934fcf19"
CUSTOM="4621f86b9a5e572a745a03cc7cb613a5e41ed76e282113667ed73efd9c7bfc24"
LOCK={
    HERE/"inventory.py":"9a5e9ebb053fda35f99dd75b60f722e76e2b1327606526e81048e40a5906d843",
    HERE/"assessment.py":"f3f7785489aa8d11ecc6fa45d8ff52a5c2a7e6a3fb1c32da489d788e3625961c",
    HERE/"custom.gdpart":"d5766f21f0c43efe321bbb595ce7eb6bb34e47e8a874e31c489407eec63c9ea4",
    ROOT/"seals/r03.json":R03,
    ORIGIN/"surface.gd":inv.special63.R63[1],
    ORIGIN/"paper.gdshader":inv.special63.R63[2],
    ORIGIN.parent/"installed.json":"a5532aff10217882b757dfe5a2ce24418518879c4bf2ac2eb800a41a56c4ad40",
}
OLD_NAMES={"motion/events.gd","motion/events/paper.gdshader","motion/events/surface.gd","motion/events/contract.gd"}
NEW_NAMES=["motion/events/basic.gdshader","motion/events/plain.gdshader","motion/events/custom.gdshader"]
STAGE="formal/otv_full_stage_host.gd"
once=inv.build.once
digest=lambda x:hashlib.sha256(x).hexdigest()


def checked(directory,refs):
    answer={}
    for name,pin in refs.items():
        p=exact(directory/name,directory)
        need(sha(p)==pin,p)
        answer[name]=p.read_bytes()
    return answer


def parents():
    need(base.ROOT==Path.cwd() and base.ROOT.drive.upper()=="X:" and __debug__ and sys.dont_write_bytecode,"X and -B")
    for p,h in LOCK.items():
        need(sha(exact(p))==h,p)
    before=read(ROOT/"seals/r03.json")
    refs={"project/"+name:row["sha256"] for name,row in before["files"].items()}
    refs[LIST]=MEMBERS
    need(len(refs)==10 and before["base"]==base.BASE_SHA and
         before["files"][STAGE]["sha256"]=="5b2d44d248a84f23bd332320ba9bb21d341707accfa47297724bd3717d963268","r03")
    return refs


def archive():
    refs=parents()|{"seals/r03.json":R03}
    if not os.path.lexists(OLD):
        originals=checked(ROOT,refs)
        OLD.mkdir()
        exact(OLD,WORK)
        for name,data in originals.items():
            target=OLD/name
            target.parent.mkdir(parents=True,exist_ok=True)
            exact(target.parent,OLD)
            with target.open("xb") as out:
                out.write(data)
    return checked(OLD,refs)


def manager(original):
    # The tested early attachment and fixed-expression changes are re-applied to the r03 source.
    result=once(original,'\t\t\tobserve(node)\n\nfunc observe(node: CanvasItem) -> void:',
        '\t\t\tobserve(node,false)\n\nfunc observe(node: CanvasItem, fresh: bool = true) -> void:')
    anchor='\t_watch(node,tex,entry,ref,marker)\n'
    result=once(result,anchor,anchor+'''	# Only the live OT canvas notices this fresh, approved background assignment.
	# Rebind, gallery and deferred promotion of back pages retain the original guard.
	if fresh and req.source=="OT" and req.role=="named_cg_or_overlay" and node is TextureRect:
		var key:=node.get_instance_id()
		if _live.has(key) and node.get_parent().get("_background")==node and _visible(node,marker):
			_stage_mesh.call_deferred(key,_live[key])

func _stage_mesh(key: int, record: Dictionary) -> void:
	# The message queue settles same-frame replacements before the canvas draw.
	# Records hold weak references, so clearing and reusing a node cannot revive it.
	if not _open() or not is_same(_live.get(key),record) or is_instance_valid(record.layer.get_ref()):
		return
	var node: TextureRect = record.node.get_ref()
	if not _current(node,record):
		_drop(key)
		return
	if node.get_parent().get("_background")!=node or not _visible(node,record.marker):
		return
	var layer:=_mount(node,record)
	if layer==null:
		_drop(key)
		return
	layer.scale=node.size/node.texture.get_size()
	# _guard remains connected and checks identity and final compositing every frame.
''')
    anchor='\tcard.rect = entry.rect\n'
    result=once(result,anchor,anchor+'\tcard.fixed_expression = entry.mode=="breath" and record.state.get("closure",-1.0)==0.0\n')
    need(digest(result.encode())=="8557ce359a4caba5d988e2e269b776be1b20aa7f8c17a35ad9fbe0e4d2953b21","timing or fixed flag")
    return once(result,anchor,anchor+'\tvar plate: Dictionary = entry.get("image",entry)\n'
        '\tcard.display_sha = plate.get("sha",plate.get("sha256",""))\n')


def controls(raw,approved):
    tables={k:[v["original"],*v["size"],*v["rect"]] for k,v in sorted(approved.items()) if v["program"]=="custom"}
    variants=inv.build.variants(raw,"base_lut")
    chosen=inv.special.shaders(raw)["custom"]
    need(digest(chosen.encode())==CUSTOM and "if (cg_holds_paper)" in chosen
         and "root_mode==4. && shut>.211 && shut<.332" in chosen,"R63 details")
    return tables,variants,chosen


def adapt(source,raw,variants,tables):
    base_surface=inv.build.bind(source,variants,raw,"base_lut")
    body=base_surface
    anchor="const PLAIN :="
    table=",\n".join("\t"+json.dumps(k)+":"+json.dumps(row,separators=(",",":")) for k,row in tables.items())
    body=once(body,anchor,'const CUSTOM := "'+CUSTOM+'"\nconst CUSTOM_PICTURES := {\n'+table+'\n}\n'+anchor)
    body=once(body,'\t_mat.shader = _shader_for(card)\n','\t_mat.shader = _shader_for(card,art)\n')
    body=once(body,'static func _shader_for(card: Dictionary) -> Shader:',
             'static func _shader_for(card: Dictionary, art: Texture2D) -> Shader:')
    anchor='\tif _programs.has(path):\n'
    body=once(body,anchor,'''	if path=="res://motion/events/paper.gdshader" and not fixed and not _full_presented() and _custom_picture(card,art):
		path="res://motion/events/custom.gdshader"
		expected=CUSTOM

'''+anchor)
    body=once(body,'\tif _mat.shader==_programs.get("res://motion/events/basic.gdshader"):\n',
        '\tif _mat.shader==_programs.get("res://motion/events/basic.gdshader") or _mat.shader==_programs.get("res://motion/events/custom.gdshader"):\n')
    anchor='\t\t"mode":"dynamic", "rect":card.rect},true)\n'
    body=once(body,anchor,anchor+'''\tif _mat.shader==_programs.get("res://motion/events/paper.gdshader") and not _full_presented():
		_mesh.draw.connect(_full_drawn,CONNECT_ONE_SHOT)
''')
    body+="\n"+(HERE/"custom.gdpart").read_text("utf8")
    need('if not expected.is_empty() and FileAccess.get_sha256(path)!=expected:\n\t\treturn null\n\tvar program:=load(path) as Shader'
         in body and not any(x in body for x in ("LASH_PAIR","ApprovedMedia","res://motion/cg","asset_io.gd","get_image(")), "loader")
    return body


def check_all(tables):
    cards=read(inv.RAW/"index.json")["items"]
    links=read(inv.RAW/"links.json")
    family=inv.survey.stats(ORIGIN/"surface.gd")["ids"]
    def use(d,p,s,rect,fixed=False,warm=False):
        return not warm and not fixed and bool(d) and tables.get(d)==[p,*s,*rect]
    counts=Counter()
    negative=0
    fingerprints=set()
    for group in ("story","gallery"):
        for rec in links[group].values():
            key=rec["id"]
            t=cards[key]["sha256"]
            p=rec.get("image",rec)
            s=p["size"]
            d=p.get("sha",p.get("sha256"))
            rect=rec["rect"]
            fixed=rec["mode"]=="breath"
            cold=use(d,t,s,rect,fixed)
            category="plain" if fixed else "basic" if family[key]=="typical" else "custom" if cold else "full"
            counts[category]+=1
            if cold:
                need(not fixed and family[key]=="custom" and category=="custom","unsafe override")
                fingerprints.add(d)
                tests=[use(None,t,s,rect),use("0"*64,t,s,rect),use(d,"0"*64,s,rect),use(d,t,s,rect,True),use(d,t,s,rect,False,True)]
                for i in range(6):
                    values=s+rect
                    values[i]+=1
                    tests.append(use(d,t,values[:2],values[2:]))
                need(not any(tests),"bad mapping accepted")
                negative+=len(tests)
    need(fingerprints==set(tables) and counts["basic"]==249 and counts["plain"]==187
         and counts["full"]+counts["custom"]==78 and sum(counts.values())==514,"entry count")
    return dict(entries=dict(counts),distinct_custom=len(tables),negative=negative)


def rebuild(label=None):
    base.WORK=isolate.WORK=exact(WORK,base.I)
    refs=parents()
    before=checked(OLD if OLD.exists() else ROOT,refs)
    prior={k[8:]:raw for k,raw in before.items() if k.startswith("project/")}
    metrics,verified=assessment.evaluate(label)
    need(len(inv.build.classification(ORIGIN/"surface.gd")["mixed"])==14,"entry mode retention")
    paper=(ORIGIN/"paper.gdshader").read_bytes().decode("utf8")
    raw=once(paper,'#include "res://routes/eyes/skin.gdshaderinc"',programs.SKIN.read_text("utf8"))
    table,variants,chosen=controls(raw,verified)
    cases=check_all(table)
    service=manager(prior["motion/events.gd"].decode("utf8"))
    surface=adapt((ORIGIN/"surface.gd").read_text("utf8"),raw,variants,table)
    contract=prior["motion/events/contract.gd"].decode("utf8")
    contract=once(once(contract,inv.build.compose.PAPER,digest(paper.encode())),inv.build.compose.SURFACE,digest(surface.encode()))
    changes={"motion/events.gd":service,"motion/events/contract.gd":contract,"motion/events/paper.gdshader":paper,
        "motion/events/surface.gd":surface,"motion/events/custom.gdshader":chosen}
    changes|={"motion/events/"+k:text for k,text in variants.items()}
    need(set(changes)==OLD_NAMES|set(NEW_NAMES),"unplanned changes")
    for key,s in changes.items():
        if key.endswith(".gd"):
            combined.parse_gd(s.encode("utf8"))
        else:
            need(s.count("{")==s.count("}") and s.count("void fragment()")==1,key)
    files=prior|{name:source.encode("utf8") for name,source in changes.items()}
    listed=before[LIST]+b"".join((k+"\n").encode("utf8") for k in NEW_NAMES)
    need(len(files)==12 and set(listed.decode("utf8").splitlines())==set(files),"full module")
    need(all(name in files and digest(files[name])==row["sha256"]
             for name,row in read(ROOT/"seals/r03.json")["files"].items() if name not in OLD_NAMES),"OTV or viewer drift")
    summary={"base":R03,"origin":list(inv.special63.R63),"projection":metrics["timing"].get("projection",{}).get("receipt"),
        "special_receipt":metrics["approval_sha256"],"checks":cases,"helper":sha(exact(Path(__file__).resolve())),
        "production":digest(listed),"files":{k:digest(v) for k,v in sorted(files.items())}}
    return {"project/"+k:v for k,v in files.items()}|{LIST:listed},summary


def install(files,info):
    need(info["projection"] and info["checks"]["entries"]["custom"]>0,"requires the paired production geometry evidence")
    originals=archive()
    checked(ROOT,parents())
    changed=sorted("project/"+key for key in OLD_NAMES|set(NEW_NAMES))+[LIST]
    for path in changed:
        target=ROOT/path
        exact(target.parent,ROOT)
        if path not in originals:need(not os.path.lexists(target),str(target)+" already exists")
        else:need(target.stat().st_nlink==1 and target.read_bytes()==originals[path],"concurrent edit or linked: "+path)
    for path in changed:
        target=ROOT/path
        if path not in originals:
            with target.open("xb") as stream:stream.write(files[path])
        else:
            need(target.read_bytes()==originals[path],"concurrent edit "+path)
            staging=WORK/("events-r04-"+target.name+".tmp")
            with staging.open("xb") as out:out.write(files[path])
            need(sha(exact(staging,WORK))==digest(files[path]),"staging")
            os.replace(staging,target)
    checked(ROOT,{k:digest(v) for k,v in files.items()})


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--projection",type=base.leaf)
    switch=cli.add_mutually_exclusive_group()
    switch.add_argument("--archive",action="store_true")
    switch.add_argument("--install",metavar="PLAN")
    switch.add_argument("--verify",metavar="PLAN")
    args=cli.parse_args()
    if args.archive:
        preserved=archive()
        print("r03",R03,"members",len(preserved),"bytes",sum(map(len,preserved.values())))
        return
    files,info=rebuild(args.projection)
    pin=inv.token(info)
    print("PLAN",pin,info["checks"],info["projection"])
    print("FILES",info["files"])
    if args.install or args.verify:
        need(args.projection and pin==(args.install or args.verify),"changed plan")
        if args.install:install(files,info)
        checked(ROOT,{k:digest(v) for k,v in files.items()})
        print("Production source verified",pin)


if __name__=="__main__":
    main()
