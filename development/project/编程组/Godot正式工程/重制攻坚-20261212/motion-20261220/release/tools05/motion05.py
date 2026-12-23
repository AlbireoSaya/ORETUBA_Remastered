"""Reviewed-input candidate and readback only. No installation, game launch or diagnostic composition."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import argparse
import json
import re
from context05 import f,require,m,a,route04,legacy,policy,images,RULE,ADAPTER,STAGE,CUSTOM
import actors05
import events05


def modules(specs):
    require(type(specs) is list and specs==sorted(specs) and len(specs)==10,"ten sorted module seals")
    group={a.signature(s)[0]:s for s in specs}
    require(group.keys()==set(f.MODULES),"missing or repeated module")
    require(all(group[name]==spec for name,spec in RULE["modules"].items()),"unreviewed module")
    _,tag,_=a.signature(group["events"])
    require(re.fullmatch(r"r[0-9]{2,3}",tag) and int(tag[1:])>=4,"full events seal required")


def authorize(plan,pin):
    # The out-of-band digest supplied for the original reviewed plan is the single authorization.
    require(f.sha(f.canonical(plan))==pin and set(plan)=={"label","format","guide","base","modules","measured"}
            and plan["base"]==f.PIN and plan["format"]=="wingless-reviewed-inputs/1","wrong approval or plan")
    require(re.fullmatch(r"tools03-[a-z0-9][a-z0-9_-]*",plan["label"]) and
            not policy.BAD_PATH.search(plan["label"]),"invalid production label")
    require(plan["guide"]==RULE["guide"],"unreviewed guide")
    modules(plan["modules"])
    require(set(plan["measured"])=={ADAPTER},"unreviewed experiment")
    # Match the existing measured row to its actor-independent performance seal.
    legacy.acceptance(plan["measured"],{ADAPTER:{"owner":"performance","sha256":RULE["fixed"][ADAPTER]}},plan["modules"])


def roster(overlay):
    expected=RULE["owners"].copy()
    if CUSTOM in overlay:
        expected[CUSTOM]="events"
    require({k:r["owner"] for k,r in overlay.items()}==expected,"foreign owner or name")
    require(all(overlay[k]["sha256"]==sha for k,sha in RULE["fixed"].items()),"unapproved static input")


def check_seals(manifest,blobs):
    require(blobs.keys()==set(f.MODULES),"seal list")
    roster(manifest["overlay"])
    require(manifest["sidecars"]==RULE["sidecars"],"unapproved sidecar")
    for spec in manifest["modules"]:
        name,version,digest=a.signature(spec)
        raw=blobs[name]
        required={k:{j:w for j,w in row.items() if j!="owner"} for k,row in manifest["overlay"].items() if row["owner"]==name}
        side={}
        if name=="resources":
            key=images.SIDE
            side[key]={**RULE["sidecars"][key],"source":"I/r02/"+key}
        expected={"format":"wingless-motion-seal/1","base":f.PIN,"index":f.INDEX,"module":name,
                  "version":version,"files":required,"sidecars":side}
        require(raw==f.canonical(expected) and f.sha(raw)==digest,"full ordinary seal required "+name)


def link_checks(parts,base):
    allowed={"art/","art/routes/","art/actor/","art/actor/face/","art/routes/%s.png",
             "motion/assets/","motion/assets/%s.blob","motion/","motion/identity/","motion/title/","motion/events/"}
    def paths(data):
        return {x.decode() for x in re.findall(rb'["\x27]res://([^"\x27 ]+)["\x27]',data)}
    members=base.keys()|parts.keys()
    legacy_values=actors05.descriptor_scope(parts)
    literals=set()
    for key,body in parts.items():
        if key.endswith((".gd",".gdshader",".gdshaderinc")):
            for ref in paths(body)-paths(base.get(key,b""))-members:
                if key==STAGE and ref in legacy_values:
                    continue
                if "res://"+ref in RULE["art"]:
                    literals.add("res://"+ref)
                else:
                    require(ref in allowed,"unresolved reference "+ref)
    aliases=json.loads(parts["motion/resources/index.json"])
    require(literals==set(RULE["art"]) and literals<=aliases["art"].keys() and
            set(aliases["art"].values())<=aliases["images"].keys(),"wrong literal art set")


def examine(plan,pin,manifest,files,seals):
    require(manifest["format"]==a.FORMAT and manifest["modules"]==plan["modules"] and
            manifest["guide"]==plan["guide"] and manifest["label"]==plan["label"] and
            set(files)=={f.PACK,f.DOC} and "diagnostic" not in manifest and "qa_patch" not in manifest,"candidate identity")
    check_seals(manifest,seals)
    require(files[f.DOC]==a.guide_doc(RULE["guide"],manifest["sidecars"]),"guide mismatch")
    raw=files[f.PACK]
    # Preserve the complete 03 and 04 checks, including PCK member equality and ordered fast-path inputs.
    proof=legacy.proof(plan,manifest,raw,pin)
    require(proof["ordered"]==RULE["fast"],"fast path drift")
    route04.validate_package(manifest,raw)
    _,base=m.snapshot()
    pack=m.pk.parse(raw)
    parts={k:pack[k] for k in manifest["overlay"]}
    actors05.sites(parts,base)
    actors05.direct_calls(parts,RULE["functions"])
    link_checks(parts,base)
    events05.event_checks(parts)
    deps=f.pinned(f.I/"identity/dependencies-r02.json",images.FULL)
    tested=images.verify(parts,manifest["sidecars"],deps,images.FULL)
    require(tested["graphics_archive"]["regions"]==242 and tested["donors"]==239 and
            tested["roots"]==1310 and tested["portrait_ids"]==1340,"wrong face closure")
    return f.sha(f.canonical(manifest))


def candidate(args):
    with route04.extension():
        plan=legacy.load_plan(args.label,args.plan_sha256)
        authorize(plan,args.plan_sha256)
        source=None
        if args.action=="check" and args.archived:
            raw=f.pinned(f.RUNS/args.label/"delta.json",args.sha256)
            source=f.pinned(f.RUNS/args.label/f.PACK,json.loads(raw)["pck"],shared=True)
        obj,files,signed=a.recipe(args.label,plan["modules"],plan["guide"],archived=source)
        claim=examine(plan,args.plan_sha256,obj,files,signed)
        if args.action=="check":
            require(claim==args.sha256,"candidate drift")
        legacy.candidate(args)
        f.pinned(f.RUNS/args.label/"delta.json",claim)
        f.pinned(f.RUNS/args.label/f.PACK,obj["pck"],shared=True)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    sub=cli.add_subparsers(dest="action",required=True)
    for op in ("build","check"):
        p=sub.add_parser(op,allow_abbrev=False)
        p.add_argument("label")
        p.add_argument("--plan-sha256",required=True)
        if op=="check":
            p.add_argument("--sha256",required=True)
            p.add_argument("--archived",action="store_true")
    candidate(cli.parse_args())
