"""Before any assembly, check the directly bound semantic deltas against the signed seventh trial."""
from pathlib import Path
import json
import re
import struct
import sys
sys.dont_write_bytecode=True

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"tools04"))
from context04 import f,m,policy,require,legacy,gates
import sync_signed as sync
import linked_inputs as links
import route04
import prelude04
import combined01 as origin
FIXED={"combined01.py":"f30dfa340d86e89a9ddd7b007a5a3fe6fad4eebca24b37f95a084582230d4fe3",
       "linked_inputs.py":"2a9bac019763ac91bf0d2afba23d8cd00cf81575e8cb1793c347b32b11ca65e9",
       "sync_signed.py":"965e826ffa2a8d5d31f76b2308cffec6bd19938910ae9d973416036a9f24b416"}
for name,h in FIXED.items():
    require(f.digest(HERE/name)==h,"helper drift: "+name)

OTV="motion/identity/source-OTV.json"
SLOT="motion/actors/slot.gd"
ADAPTER="formal/ot_approx_transition_adapter.gd"
BRIDGE="motion/bridge.gd"
STAGE="formal/presentation_stage.gd"
AYA="formal/otr_aya06_runtime.gd"
QUALIFIED={"native":"5f474ec90294b7ee50bdd27a74d5981f981d88700ca844d049cb890d5ffce569",
           "otv":"ca0f8256071ab5391b3e07c8a0cbe0122dda9b9f8afacc9866e4451b3aff1d3b",
           "transition":"8fed8d340dc9b70b6f4d7240440a399062a7367def22f3c420adf164ebe947c8",
           "faces":links.FULL}
DATA={"native":"regression/post07/post/actors-qa.json","otv":"identity/diagnostic-r03.json","transition":"streaming/settled-r01.json",
      "faces":"identity/dependencies-r02.json"}
FULL02={"motion/faces/"+k for k in ["companion.gd","face.gd","eyes.gdshaderinc","portrait.gdshader","joins.json","lids.json"]}
ASSIGN={"motion/identity/"+k for k in ["index.json","profile-asu.json","profile-kur.json","profile-mis.json"]}
TITLES={"motion/title/routes/eyes/lid.gdshader"}
GRAPHICS={"motion/resources/index.json","motion/resources/contract.gd"}
CORE=FULL02|ASSIGN|TITLES|GRAPHICS|{OTV,ADAPTER}
TARGET={"actors:r05":"34fe6af636f8a11105129005575fb7192d2608043e55d6c4806b766a319e72df",
        "identity:r03":"57f0908fd8831b31a82073a40720a6dcc5491cc388dae76c2f28d386ef13e6bb",
        "performance:mix07":"c23c1defb90d38eae15775660d418a9003c2dbbe03a9f46bf1fec47f27f35613",
        "title:r02":"e0a876f2988ca88ed81360cdff2761bee8b09c75cf6dfa83b020521ece429c4d"}


def receipts(where=None):
    return {k:f.pinned((f.I/path if where is None else where/(k+".json")),QUALIFIED[k])
            for k,path in DATA.items()}


def otv(before,after,blob,native):
    observed={n:[w,h] for n,w,h in json.loads(native)["test"]["turns"]["sizes"]["observed"]}
    r=json.loads(blob)
    require(r["before"]==f.sha(before) and r["after"]==f.sha(after),"OTV source binding")
    old=json.loads(before)
    new=json.loads(after)
    count=changed=0
    for n,row in enumerate(old["views"]):
        if row[6]!="vita_atlas":
            continue
        count+=1
        if str(n) not in r["views"]:
            require(row[2]==observed[n],"undocumented atlas change")
            continue
        sample=r["views"][str(n)]
        size=[int(struct.unpack("<f",struct.pack("<f",sample["region"][j]))[0])+
              int(struct.unpack("<f",struct.pack("<f",sample["margin"][j]))[0]) for j in (2,3)]
        require(row[0]==sample["id"] and row[1]==sample["asset_key"] and row[2]==sample["before"] and
                size==sample["reported"]==observed[n],"OTV dimensions: "+str(n))
        changed+=int(row[2]!=size)
        if row[2]!=size:
            row[2]=size
            row[8][2:]=size
    require(old==new and count==182==len(observed) and changed==105==len(r["views"]),"OTV changed outside 105 atlas sizes")
    return {"atlas":count,"changed":changed,"other_views":len(old["views"])-count}


def legacy_identifiers(stage):
    # These strings are equality operands in a legacy slot recovery rule.
    # Validate exact code, declaration block, all five occurrences, and all consumers.
    require(f.sha(stage)=="c2df6f9790df546f0cf6625b2f90e694aec80a0cbead9cf0960e9eeb325de482",
            "wrong r06 stage")
    start=stage.index(b"const _OLD_STAGE_URI")
    block=stage[start:stage.index(b"\n}",start)+2]
    require(f.sha(block)=="d8ceefc96fc05b4ec729f713364bf6832ce5653c45a08f7c30731d7779943a0e",
            "legacy descriptor changed")
    values=re.findall(rb'"res://(media/[a-f0-9]{2}/[a-f0-9]{64}\.png)"',block)
    require(len(values)==len(set(values))==5 and all(stage.count(x)==1 for x in values),
            "wrong old descriptor set")
    require(stage.count(b"_OLD_STAGE_URI")==2 and stage.count(b"_OLD_STAGE_OWNERS")==3
            and stage.count(b'asset.get("files") != known[7]')==1
            and stage.count(b'desc.get("files") != {"main":_OLD_STAGE_URI}')==1,
            "legacy strings must be equality checks")
    return {x.decode() for x in values}


def same_links(parts,base,old):
    api=parts["motion/asset_io.gd"]
    bridge=parts[BRIDGE]
    require(all(s in bridge for s in (b"static func title_ready(node: Node) -> bool:",
            b"static func title_choices(",b"ResourceLoader.exists(",b"static func stock_context(",
            b"static func cut_context(")),"bridge drift")
    for service in ("actors","events","title","resources","voice"):
        require("motion/"+service+".gd" in parts and ('"'+service+'"').encode() in bridge,service)
    require(b"cached_motion_texture" not in base["formal/presentation_catalog.gd"] and
            b'has_method("cached_motion_texture")' in api and b"_upload(desc,decode(desc))" in api and
            b"_wingless_verified_raster_id" in base["formal/unified_picture_store.gd"] and
            b"_wingless_verified_raster_id" in parts["motion/events/hooks.gd"],"optional APIs")
    resources=json.loads(parts["motion/resources/index.json"])
    events=json.loads(parts["motion/events/index.json"])["items"]
    table=json.loads(parts["motion/events/links.json"])
    for group in ("story","gallery"):
        require(len(table[group])==old["event_links"][group] and
                all(r["id"] in events for r in table[group].values()),"unknown event "+group)
    require(len(events)==old["event_items"] and origin.voices(parts)==old["voice_archive"],"voice or event drift")
    literal=set()
    members=parts.keys()|base.keys()
    def paths(data):
        return {x.decode() for x in re.findall(rb'["\x27]res://([^"\x27 ]+)["\x27]',data)}
    identifiers=legacy_identifiers(parts[STAGE])
    for key,raw in parts.items():
        if key.endswith((".gd",".gdshader",".gdshaderinc")):
            for ref in paths(raw)-paths(base.get(key,b""))-members:
                if key==STAGE and ref in identifiers:
                    continue
                if ref.startswith("art/") and "%" not in ref and ref.endswith(".png"):
                    literal.add("res://"+ref)
                else:
                    require(ref in ("art/","art/routes/","art/actor/","art/actor/face/","art/routes/%s.png",
                            "motion/assets/","motion/assets/%s.blob","motion/","motion/identity/",
                            "motion/title/","motion/events/"),"unresolved reference: "+ref)
    require(literal==set(old["literal_art"]) and literal<=resources["art"].keys()
            and all(k in resources["images"] for k in resources["art"].values()),"image aliases")


def evidence(parent,parts,sidecars,sources):
    require({k:f.sha(b) for k,b in sources.items()}==QUALIFIED,"input evidence drift")
    report=links.verify(parts,sidecars,sources["faces"],links.FULL)
    require(report["roots"]==1310 and report["donors"]==239 and report["physical"]==243 and
            report["portrait_ids"]==1340 and report["graphics_archive"]["regions"]==242,"unexpected face closure")
    report["atlas_geometry"]=otv(parent[OTV],parts[OTV],sources["otv"],sources["native"])
    trial=json.loads(sources["transition"])
    require(f.sha(parts[ADAPTER])==trial["adapter"] and b"func _settled_surface(" in parts[ADAPTER]
            and b"MotionBridge.cut_context(stage)" in parts[ADAPTER] and b"PoseMode.pair(" in parts[ADAPTER],
            "expected revised transition")
    require(all(f.sha(parent[k])==pin for k,pin in trial["dependencies"].items()),"wrong original transition dependencies")
    drift={k:f.sha(parts[k]) for k,h in trial["dependencies"].items() if f.sha(parts[k])!=h}
    require(drift.keys()<={STAGE,BRIDGE} and SLOT not in drift,"unexpected slot or transition dependency change")
    require(f.sha(parts["motion/title/routes/eyes/lid.gdshader"])==
            "6af127d289dba32d0f8de6bc917a4b338984fe8b088b6fcb900bc10c07d7d12c","title:r02 shader drift")
    report["changed_transition_dependencies"]=drift
    return report
