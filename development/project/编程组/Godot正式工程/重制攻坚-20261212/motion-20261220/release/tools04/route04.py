"""The only allowed OTR caller edit is a fixed preload substitution in live presentation."""
from contextlib import contextmanager
import re
import json
import prelude04
from context04 import f,m,a,legacy,gates,require,policy

LOCKED_DISPATCH="formal/otr_visual_dispatcher.gd"
LOCKED_RENDER="formal/otr_stage_renderer.gd"
DISPATCH="motion/actors/otr_dispatcher.gd"
RENDER="motion/actors/otr_renderer.gd"
DISPATCH_PIN="748effe6e5ff27a8e532e9d8d3b5630ac755c78c6bf85cba24c455a537ca6c9f"
CALLERS={"formal/otr_visual_live_presentation.gd":("Dispatcher",9)}
R24="formal/r24_stage.gd"
ROUTE=set(CALLERS)|{DISPATCH,RENDER}
CONSTRUCTION={LOCKED_DISPATCH,LOCKED_RENDER,"formal/otr_stage_pages.gd","formal/otr_effect_preview.gd",
              "formal/otr_effect_clock.gd","formal/otr_aya_snow_retail.gd","formal/otr_aya_camera_jobs.gd"}
ADDED={k:"actors" for k in CALLERS}
require(not ADDED.keys() & policy.AUTHORITY.keys(),"overlapping owner")

def baseline(key):
    return f.pinned(f.BASE/"project"/key,f.index()[key]["sha256"])


def callers():
    old=("res://"+LOCKED_DISPATCH).encode()
    target=("res://"+DISPATCH).encode()
    result={}
    for key,(local,n) in CALLERS.items():
        raw=baseline(key)
        require(raw.count(old)==1 and raw.count((local+".new(").encode())==n and
                raw.splitlines()[3].endswith(b'preload("'+old+b'")'),key)
        result[key]=raw.replace(old,target)
    return result


def route_set(parts,*,required):
    seen=ROUTE.intersection(parts)
    if not seen and not required:
        return
    require(seen==ROUTE,"one live OTR caller and both subclasses required")
    require(R24 not in parts,"R24 must retain original dispatcher")
    require(not CONSTRUCTION.intersection(parts),"protected OTR original in overlay")
    for key,want in callers().items():
        require(parts[key]==want,"non-preload caller edit: "+key)
    dispatcher=parts[DISPATCH]
    require(f.sha(dispatcher)==DISPATCH_PIN,"dispatcher construct changed")
    render=parts[RENDER]
    require(render and render.splitlines()[0]==('extends "res://'+LOCKED_RENDER+'"').encode(),"renderer must extend original")
    require(len(re.findall(rb"(?m)^[ \t]*extends\b",render))==1 and
            not re.search(rb"(?m)^[ \t]*(?:static[ \t]+)?func[ \t]+_init[ \t]*\(",render),
            "renderer must inherit original constructor")
    initial=[s.rstrip() for s in render.splitlines() if s and not s.startswith((b"#",b" ",b"\t",b"func "))]
    require(initial==[
            b'extends "res://formal/otr_stage_renderer.gd"',
            b'const PortraitMotion = preload("res://motion/bridge.gd")',
            b'const PoseModes = preload("res://motion/actors/poses.gd")',
            b'var _pose_pairs := {}',b'var _poses_changed := false',b'var _awaiting_scope := false'],
            "unexpected renderer initializer or class state")
    require(not re.search(rb"(?m)^.*(?:\._qa_|__diagnostic__|diagnostic_only)",render),"diagnostic renderer")


def construction(base):
    index=f.index()
    require(base[R24]==baseline(R24),"R24 no longer original")
    for k in CONSTRUCTION:
        require(f.sha(base[k])==index[k]["sha256"],"OTR constructor drift: "+k)
    fixed=gates.fixed_tables(base,gates.previous())
    require(not set(fixed["protected"]) & set(CALLERS),"locked caller")
    require(CONSTRUCTION<=set(fixed["protected"]),"incomplete constructor boundary")
    require(b"render=Render.new(stage,model)" in base[LOCKED_DISPATCH] and
            b"preview=Preview.new(stage);snow=Snow.new(stage)" in base[LOCKED_RENDER] and
            b"overlay=null;active={};model.retire()" in base[LOCKED_RENDER],"unexpected ownership")
    return {k:index[k]["sha256"] for k in sorted(CONSTRUCTION)}


def seal(args):
    require(args.module=="actors","only the actors entry is extended")
    if args.action=="seal":
        names=list(args.file)
        for leaf in args.list:
            lines=f.plain(f.F/"actors"/f.relative(leaf)).read_text(encoding="utf-8-sig").splitlines()
            names.extend(k for k in lines if k.strip())
        sealed=f.create("actors",args.label,names,[])
        policy.validate_seal(sealed)
        validate_source(sealed)
        f.emit(f.subdirectory(f.F/"actors","seals")/(f.version(args.label)+".json"),f.canonical(sealed))
    obj,pin=f.verify("actors",args.label,getattr(args,"sha256",None))
    policy.validate_seal(obj)
    validate_source(obj)
    print("actors:"+args.label+":"+pin)


def validate_source(seal):
    idx=f.index()
    parts={k:f.member("actors",k,idx) for k in seal["files"]}
    require(all(f.sha(b)==seal["files"][k]["sha256"] for k,b in parts.items()),"actor drift")
    route_set(parts,required=True)
    _,base=m.snapshot()
    construction(base)
    prelude04.check(parts,base)
    gates.guard_pack(base|parts,base)


@contextmanager
def extension():
    # Enter 03 unchanged first. Add only the live preload owner in this process.
    with policy.candidate_scope():
        saved=legacy.AUTHORITY
        require(saved==policy.AUTHORITY and not (saved.keys() & ADDED.keys()),"wrong starting policy")
        f.OWNERS["actors"]+=list(CALLERS)
        legacy.AUTHORITY={**saved,**ADDED}
        try:
            yield
        finally:
            legacy.AUTHORITY=saved


def bridge_api(package):
    bridge=package["motion/bridge.gd"].splitlines()
    require(all(bridge.count(key)==1 for key in (
        b"static func watch_stock(origin: Node, receiver: Node, context: Dictionary) -> bool:",
        b"static func stock_state(receiver: Node) -> int:")),"requires bridge:r04 or equivalent stock API")
    require("motion/actors/poses.gd" in package,"missing pose matcher")


def validate_package(manifest,raw):
    package=m.pk.parse(raw)
    parts={k:package[k] for k in manifest["overlay"]}
    route_set(parts,required=True)
    construction(package)
    bridge_api(package)
    _,base=m.snapshot()
    prelude04.check(parts,base)
    for key in ROUTE:
        require(manifest["overlay"][key]["owner"]=="actors",key)


def candidate(args):
    # The 03 pipeline remains the complete admission engine. Require a preview of
    # the same frozen bytes, then compare the emitted result at readback.
    plan=legacy.load_plan(args.label,args.plan_sha256)
    source=None
    if args.action=="check" and args.archived:
        delta=f.pinned(f.RUNS/args.label/"delta.json",args.sha256)
        source=f.pinned(f.RUNS/args.label/f.PACK,json.loads(delta)["pck"],shared=True)
    manifest,files,_=a.recipe(args.label,plan["modules"],plan["guide"],archived=source)
    validate_package(manifest,files[f.PACK])
    claim=f.sha(f.canonical(manifest))
    if args.action=="check":
        require(claim==args.sha256,"altered candidate")
    legacy.candidate(args)
    f.pinned(f.RUNS/args.label/"delta.json",claim)
    f.pinned(f.RUNS/args.label/f.PACK,manifest["pck"],shared=True)
