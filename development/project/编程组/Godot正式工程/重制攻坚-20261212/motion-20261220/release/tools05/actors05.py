"""Strict OT source ownership and the existing save-descriptor exception for actors:r06 only."""
import re
from context05 import f,require,prelude04,RULE,STAGE,BRIDGE,HOST,ADAPTER,AYA
OLD_TOKEN=re.compile(rb'"res://(media/[a-f0-9]{2}/[a-f0-9]{64}\.png)"')
OLD_OFFSET=(36530,36713,36807,36965,37122)
DECL="d8ceefc96fc05b4ec729f713364bf6832ce5653c45a08f7c30731d7779943a0e"
DIRECT={
    STAGE:("_background_texture","_chapter_visual","_remaining_motion","_scaled_rect","_texture_node",
           "_update_sprite_clip","transition_draw_signal","transition_raster_size"),
    BRIDGE:("cut_context","stock_context")
}
PREFIX={STAGE:"stage",BRIDGE:"MotionBridge"}
BUILTINS={STAGE:{"add_child","get_meta","has_meta","move_child","remove_meta","set_meta"},BRIDGE:set()}


def legacy_block(stage):
    # Validate placement and meaning even before enforcing the entire script digest.
    hits=list(OLD_TOKEN.finditer(stage))
    require(tuple(m.start() for m in hits)==OLD_OFFSET,"wrong descriptor count or offset")
    require(sorted(m[1].decode() for m in hits)==RULE["legacy"],"wrong descriptor identity")
    start=stage.index(b"const _OLD_STAGE_URI")
    require(f.sha(stage[start:stage.index(b"\n}",start)+2])==DECL,"descriptor table drift")
    require(all(stage.count(m[1])==1 for m in hits) and stage.count(b"_OLD_STAGE_URI")==2 and
            stage.count(b"_OLD_STAGE_OWNERS")==3 and stage.count(b'asset.get("files") != known[7]')==1 and
            stage.count(b'desc.get("files") != {"main":_OLD_STAGE_URI}')==1,"descriptor use drift")
    require(f.sha(stage)==RULE["fixed"][STAGE],"different restore implementation")
    return [m[1].decode() for m in hits]


def descriptor_scope(parts):
    reserved=legacy_block(parts[STAGE])
    for key,data in parts.items():
        if key!=STAGE and key.endswith((".gd",".gdshader",".gdshaderinc",".tres",".tscn",".inc")):
            require(not any(s.encode() in data for s in reserved),"legacy URI in executable "+key)
    return reserved


def functions(data):
    """Recompute the agreed executable-line digest, split only at a real top-level statement."""
    source=data.decode("utf-8-sig").splitlines()
    code=prelude04.code(data)
    require(len(code)==len(source),"unrecognized function boundaries")
    blocks={}
    active=None
    for masked,original in zip(code,source):
        if not masked.strip():
            continue
        if masked[:1] not in (" ","\t"):
            active=None
            match=re.match(r"^(?:static )?func (\w+)\(",masked)
            if match:
                active=match[1]
                require(active not in blocks,"duplicate declaration "+active)
                blocks[active]=[]
        if active:
            blocks[active].append(original.rstrip())
    return {name:f.sha("\n".join(block).encode()) for name,block in blocks.items()}


def direct_calls(parts,declared):
    require(set(declared)==set(DIRECT),"incomplete direct-call tables")
    adapter="\n".join(prelude04.code(parts[ADAPTER]))
    result={}
    for key,names in DIRECT.items():
        expected=set(names)
        require(set(declared[key])==expected,"incomplete function names "+key)
        calls=set(re.findall(r"\b"+PREFIX[key]+r"\.(\w+)\s*\(",adapter))
        require(calls==expected|BUILTINS[key],"changed call targets "+key)
        actual=functions(parts[key])
        require(expected<=actual.keys(),"missing direct function "+key)
        result[key]={name:actual[name] for name in names}
        require(result[key]==declared[key],"direct function digest "+key)
    return result


def sites(parts,base):
    evidence=RULE["bindings"]
    require(f.sha(base[HOST])==evidence["base_sha"],"presentation baseline")
    lines=base[HOST].splitlines(keepends=True)
    for n,asset in [(1207,"asset"),(1222,"{}")]:
        before=('await _stage.apply(command, args, '+asset+', _catalog, action.get("wait") == "complete")').encode()
        after=before[:-1]+b', ("OT" if location.get("source") is String and location.source == "OT" else ""))'
        require(lines[n-1].count(before)==1,"OT call position")
        lines[n-1]=lines[n-1].replace(before,after)
    require(parts[HOST]==b"".join(lines) and f.sha(parts[HOST])==evidence["sha"],"OT call drift")
    require(all(f.sha(parts[key])==pin for key,pin in evidence["unchanged_from_r08"].items()),"bridge API drift")
    require(b'func apply(command: String, args: Dictionary, asset: Dictionary, catalog, wait_for_end: bool, source: String = "") -> Dictionary:' in parts[STAGE],"missing real source argument")
    require(b"static func aya06_context(stage: Node, runtime: RefCounted, site: int, render: Dictionary) -> Dictionary:" in parts[BRIDGE],"Aya06 API")
    require(parts[AYA].count(b"PortraitHooks.Motion.aya06_context(host._stage,self,site,render)")==1 and
            all(k==AYA or b".aya06_context(" not in b for k,b in parts.items() if k.endswith(".gd")),"Aya06 consumer")
