"""Generate only an isolated event delta. The story and gallery entries and all gates are unchanged."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import sys

import profile_event as clock
import programs
import programs2
from profile_event import exact, read, sha, need, base, combined

HERE = Path(__file__).resolve().parent
SEALED = base.I/"events/candidate04/project/motion/events"
R02 = "a05ae439e5e369de4919f078a1416e4f0f3d633da5ef10e188ffc348cc9993de"
DIR = base.F/"events"
TARGET = HERE/"project/motion/events"
INDEX = "93bf0f395611d28b027cae70c137246749937793d2429cb87b2b20d604042d3d"
CONTRACT = "9179e0a900fed7354408bef325820ab82494430a8cd2978b68718f0fe74e0159"
PAPER = "7623c4619b104e76bb4f1bf02d5a184537dd13f1e5642ec52a8be226bb104b83"
SURFACE = "8b9b8f9855a8ab8ee216afda25ed74a514dde4bb71a7932693763329dfd0bc7c"

def digest(text):
    return hashlib.sha256(text.encode("utf8")).hexdigest()


def check_base():
    need(sha(exact(DIR/"seals/r02.json"))==R02,"r02 seal changed")
    for name,pin in [("contract.gd",CONTRACT),("index.json",INDEX),("paper.gdshader",PAPER),("surface.gd",SURFACE)]:
        need(sha(exact(SEALED/name))==pin,"r02 archive changed: "+name)
    programs.provenance()
    need(sha(HERE/"programs2.py")=="fac7c4eedb8a9751768f704e087c2bcab38a64856e16aff061af14aa30b06094","specializer drift")
    lab=clock.WORK/"lab02"
    seal=read(exact(lab/"complete.json"))
    summary=read(exact(lab/"event/verified.json"))["summary"]["lab"]
    need(sha(lab/"run.json")==seal["run"] and sha(lab/"event/verified.json")==seal["verified"],"experimental receipt")
    tested=read(lab/"run.json")["checks"]["variants"]
    need(all(digest(src)==tested[name] and all(summary[name]["equal"]) for name,src in programs2.variants().items()),
         "unmeasured or unequal trial")


def access_safe(surface):
    source=(SEALED/"surface.gd").read_text("utf8")
    no_alt=source[source.index("func _lash_reference("):source.index("func bind_art(")]
    return surface[:surface.index("const ApprovedMedia")] + no_alt + surface[surface.index("func bind_art("):]


def bind_lut(surface,shader):
    table=programs.point_tables(shader)
    helper="""
func _bind_lookup(values: Array) -> bool:
	var pixels := Image.create(136,values.size(),false,Image.FORMAT_RGBAF)
	if pixels == null or pixels.is_empty():
		return false
	for y in values.size():
		var row: PackedVector4Array = values[y]
		if row.size()>136:
			return false
		for x in row.size():
			var p := row[x]
			pixels.set_pixel(x,y,Color(p.x,p.y,p.z,p.w))
	var table := ImageTexture.create_from_image(pixels)
	if table==null:
		return false
	_mat.set_shader_parameter(&"cg_lookup",table)
	return true

"""
    arg=[]
    for name in table:
        pat = re.compile(r'\t_mat\.set_shader_parameter\(&"'+name+r'",(\w+)\)\n')
        hits = pat.findall(surface)
        need(len(hits)==1, name)
        arg.append(hits[0])
    anchor='\t_mat.set_shader_parameter(&"cg_eye_count",eye_count)\n'
    need(surface.count(anchor)==1,"eye_count anchor")
    surface=surface.replace(anchor,anchor+'\tif _mat.shader==_programs.get("res://motion/events/basic.gdshader"):\n\t\tif not _bind_lookup(['+",".join(arg)+']):\n\t\t\t_detail.mode="static"\n\t\t\treturn\n')
    return surface+helper


def optional(surface, options):
    common="basic.gdshader" in options
    plain="plain.gdshader" in options
    if not (common or plain):
        return surface.replace("res://motion/cg/paper.gdshader","res://motion/events/paper.gdshader")
    start=surface.index("const Motion :=")
    end=surface.index("\n",start)
    constants="\n".join('const '+k.split('.')[0].upper()+' := "'+digest(options[k])+'"' for k in
                        ("plain.gdshader","basic.gdshader") if k in options)
    surface=surface[:start]+constants+surface[end:]
    code="""
# Keep only programs, never source pictures, profiles, textures or materials.
static var _programs: Dictionary = {}

static func _shader_for(card: Dictionary) -> Shader:
	var path := "res://motion/events/paper.gdshader"
	var expected := ""
	var adjustments: Dictionary = FINISH.get(card.get("sha256",""),{})
	var count := 0
	var simple := true
	var paper_roll: bool = card.get("sha256","")=="2335786e65919617f642feb1eb34f33642678839f985b6b3d849e4c9861c5bbd"
	for actor: Dictionary in card.get("people",[]):
		for eye: Dictionary in actor.get("eyes",[]):
			var settings: Dictionary = adjustments.get(str(count),{})
			if eye.get("style",-1)!=0 or settings.get("code",0)!=1:
				simple=false
			count+=1
"""
    if plain:
        code+="""
	if count==0 and not paper_roll:
		path="res://motion/events/plain.gdshader"
		expected=PLAIN
"""
    if common:
        code+="""
	if count>0 and simple and not paper_roll:
		path="res://motion/events/basic.gdshader"
		expected=BASIC
"""
    code+="""
	if _programs.has(path):
		return _programs[path]
	if not expected.is_empty() and FileAccess.get_sha256(path)!=expected:
		return null
	var program:=load(path) as Shader
	if program!=null:
		_programs[path]=program
	return program

"""
    surface=surface.replace('\t_mat.shader = Motion\n','')
    anchor='\t_lash_reference(card)\n'
    need(surface.count(anchor)==1,"missing gallery hook")
    surface=surface.replace(anchor,'\t_mat.shader = _shader_for(card)\n\tif _mat.shader == null:\n\t\treturn\n'+anchor)
    return surface+code


def make():
    check_base()
    shader=programs.SHADER.read_text("utf8")
    surface=access_safe(programs.SURFACE.read_text("utf8"))
    contract=(SEALED/"contract.gd").read_bytes().decode("utf8")
    parts={}
    measured=programs2.variants()
    parts["paper.gdshader"]=shader
    parts["basic.gdshader"]=measured["tiny_lod_lut"]
    parts["plain.gdshader"]=measured["plain"]
    surface=bind_lut(optional(surface, parts),shader)
    need(not any(x in surface for x in ("ApprovedMedia","LASH_PAIR","cg/paper.gdshader","asset_io.gd")),"no auxiliary reads")
    parts["surface.gd"]=surface
    parts["contract.gd"]=contract.replace(PAPER,digest(parts["paper.gdshader"])).replace(SURFACE,digest(surface))
    need(sha(SEALED/"index.json")==INDEX and digest(parts["contract.gd"])!=CONTRACT,"contract")
    return parts


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write",metavar="DELTA_SHA256")
    args=cli.parse_args()
    clock.authorize()
    parts=make()
    for name,content in parts.items():
        if name.endswith(".gd"):
            combined.parse_gd(content.encode("utf8"))
    hashes={k:digest(v) for k,v in sorted(parts.items())}
    fingerprint=digest(json.dumps(hashes,sort_keys=True))
    print(fingerprint,hashes)
    if not args.write:
        return
    need(args.write==fingerprint,"unverified delta")
    TARGET.mkdir(parents=True,exist_ok=True)
    exact(TARGET,HERE)
    for name,content in parts.items():
        with (TARGET/name).open("xb") as out:
            out.write(content.encode("utf8"))
        need(sha(exact(TARGET/name))==hashes[name],"writeback")
    with (HERE/"production.txt").open("x",encoding="utf8",newline="\n") as out:
        for name in hashes:
            out.write("motion/events/"+name+"\n")


if __name__=="__main__":
    main()
