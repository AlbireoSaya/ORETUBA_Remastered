"""Isolated ten-module trial. Nine approved changes over combined06; no production use."""
import argparse
from pathlib import Path
import json
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
T=HERE.parent/"tools04"
sys.path.insert(0,str(T))
from context04 import f,m,a,legacy,gates,policy,require,PREVIOUS
import route04 as route
require(f.digest(HERE/"combined04.py")=="c24519b01b076ac085370a04ede86bcd16210986e3065b23dee470bf0dfcafeb","wrong 04 reader")
import combined04 as previous

LABEL="combined07"
START=f.RUNS/"combined06"
OUT=f.RUNS/LABEL
PARENT="c26d1a7dba33de5f83573919d22bd944ffff4ab0ec7c72c03bb390686fc8e742"
PARENT_PCK="4b84f64cb8d2d924f2602aa5750fdac2a164332723049b625e2328a1ad2d3fb1"
BRIDGE="bridge:r07:ff00346e56561c854fb51b4f2bdc6175fe4baf8b5d07f501471d65940acc1978"
EVENTS="events:r03:2a65f146f7816bb40d7a80badf90b9f0d2bcce471759fc05fbeee142c7d1e334"
HOST="formal/otv_full_stage_host.gd"
STAGE_SHA="5b2d44d248a84f23bd332320ba9bb21d341707accfa47297724bd3717d963268"
MIX="performance:mix05:8402d880a28790a1e21e26e1322b6f139d6874e35b23d9093bfe549bdf866277"
ADAPTER="8642cb17cafc1cacba9dacbb7f30a70c8d0a2960f8224ff21abc83397a69e686"
REPLACE={"actors","events","bridge","performance"}
ACTOR_KEYS={"formal/np_r10_presentation.gd","formal/ota_original_stage.gd","formal/otv_character_stage.gd",
            "motion/actors.gd","motion/actors/hooks.gd","motion/actors/pages.gd"}


def prepare(actor,build):
    require(actor=="actors:r04:4c4ec7eddfdaf1be793efbb9273037925bb0d85e383a5972239ec8f6fa70b667","r04 actors only")
    old=json.loads(f.pinned(START/"delta.json",PARENT))
    require(old["pck"]==PARENT_PCK and "performance:mix04:1aa04c6a31c807b0fec4745448e8fb1676789c2540565331531d2f0c0eee1de3" in old["modules"] and old["diagnostic"]
            and old["publishable"] is False and "events:r02:a05ae439e5e369de4919f078a1416e4f0f3d633da5ef10e188ffc348cc9993de" in old["modules"],"06 mismatch")
    earlier=m.pk.parse(f.pinned(START/f.PACK,PARENT_PCK,shared=True))
    require(f.sha(earlier[previous.KEY])=="620e13a1188b245f27e68684bb2b6ff6590fedd90a93079a88fe680c43ee972d" and
            f.sha(earlier[m.MARKER])==old["qa_marker_sha256"],"wrong parent adapter")
    if not build:
        replay=m.pk.parse(f.plain(OUT/f.PACK).read_bytes())
    specs=sorted([s for s in old["modules"] if a.signature(s)[0] not in REPLACE]+[BRIDGE,MIX,actor,EVENTS])
    qa={"diagnostic":True,"publishable":False,"label":LABEL,"base":f.PIN,"modules":specs}
    marker=f.canonical(qa)
    overlay,seals,sides,parts={},{},{},{}
    source,base=m.snapshot()
    with route.extension():
        for spec in specs:
            name,tag,pin=a.signature(spec)
            if name in REPLACE and build:
                obj,_=f.verify(name,tag,pin)
                seal=f.canonical(obj)
            else:
                origin=OUT if name in REPLACE else START
                seal=f.pinned(origin/"seals"/(name+".json"),pin)
            row=json.loads(seal)
            require(f.sha(seal)==pin and row["version"]==tag and row["module"]==name,name)
            seals[name]=seal
            a.record(overlay,sides,name,row,a.original())
            for k,item in row["files"].items():
                b=(f.member(name,k,f.index()) if build else replay[k]) if name in REPLACE else earlier[k]
                require(f.sha(b)==item["sha256"] and len(b)==item["bytes"],k)
                policy.guard_member(name,k,b)
                parts[k]=b
        require(len(seals)==len(specs)==10 and sides==old["sidecars"],"signature domain")
        require(set(overlay)==set(old["overlay"]),"changed member domain")
        payload=base|parts
        changed=sorted(k for k in earlier.keys()|payload.keys() if k!=m.MARKER and earlier.get(k)!=payload.get(k))
        require(all(overlay[k]["owner"] in REPLACE for k in changed) and
                {previous.KEY,"motion/bridge.gd",HOST}|ACTOR_KEYS==set(changed),"unexpected changed files")
        require(f.sha(parts[HOST])==STAGE_SHA and len(json.loads(seals["events"])["files"])==9 and
                {k for k in changed if overlay[k]["owner"]=="events"}=={HOST},"OTV real host only")
        require(b"func _stock_context(cut := false, stage: Node = null) -> Dictionary:" in parts["motion/bridge.gd"],"stage origin")
        require(f.sha(parts[previous.KEY])==ADAPTER and b"MotionBridge.cut_context(stage)" in parts[previous.KEY] and
                b"static func cut_context(node: Node) -> Dictionary:" in parts["motion/bridge.gd"] and b"PoseMode.pair(" in parts[previous.KEY] and
                b"static func pair(" in parts[previous.prev.POSE],"adapter or pose link")
        for row in sides.values():
            require(f.facts(f.ROOT/row["source"])=={"bytes":row["bytes"],"sha256":row["sha256"]},"graphics drift")
        legacy.exact_members(base,payload,overlay)
        a.validate_links(parts,payload.keys())
        require(gates.guard_pack(payload,base)==old["ordered_eligibility"],"eligibility drift")
    checks=previous.prev.prev.prior.evidence(parts,base)
    require(all(checks[k]==old[k] for k in ("voice_archive","graphics_archive","event_links")),"unrelated data drift")
    raw,refs=m.compose(source,base,parts|{m.MARKER:marker},testing=True)
    receipt={**old,**qa,"parent_delta":PARENT,"changes":changed,"generator":f.digest(Path(__file__).resolve()),
             "tools04":{k:f.digest(T/k) for k in ("context04.py","prelude04.py","route04.py")},
             "qa_marker_sha256":f.sha(marker),"overlay":overlay,"pck":f.sha(raw),"bytes":len(raw),
             "members":len(payload)+1,"refs":refs,"controls":{f.PACK:{"bytes":len(raw),"sha256":f.sha(raw)}},
             "scope":"Isolated only. Require a separate script-load receipt before story and Prelude trials.",
             "pose_context":{"source":previous.prev.POSE,"sha256":f.sha(parts[previous.prev.POSE]),"adapter_sha256":ADAPTER},
             "actor_trial":[actor,BRIDGE],"performance":"mix05 only. No other optimizations.","otv_trial":EVENTS,
             "experiment_spec":MIX,"r24_original":f.sha(base[route.R24])}
    route.validate_package(receipt,raw)
    return f.canonical(receipt),raw,seals


def build(actor):
    require(not OUT.exists(),"frozen")
    manifest,package,seals=prepare(actor,True)
    OUT.mkdir()
    where=f.subdirectory(OUT,"seals")
    for k,b in seals.items():
        f.emit(where/(k+".json"),b)
    f.emit(OUT/f.PACK,package)
    f.emit(OUT/"delta.json",manifest)
    return f.sha(manifest)


def check(pin):
    data=f.pinned(OUT/"delta.json",pin)
    meta=json.loads(data)
    actor=next(s for s in meta["modules"] if s.startswith("actors:"))
    expected,package,seals=prepare(actor,False)
    require(data==expected and f.pinned(OUT/f.PACK,meta["pck"],shared=True)==package,"replay mismatch")
    require({p.name for p in OUT.iterdir()}=={f.PACK,"seals","delta.json"},"unexpected files")
    require({p.name for p in (OUT/"seals").iterdir()}=={k+".json" for k in seals},"archived seals")
    for k,b in seals.items():
        f.pinned(OUT/"seals"/(k+".json"),f.sha(b))
    print(LABEL,pin,meta["pck"],len(package),meta["members"],meta["refs"],
          meta["qa_marker_sha256"],len(meta["overlay"]),len(meta["changes"]))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    op=cli.add_mutually_exclusive_group(required=True)
    op.add_argument("--build",action="store_true")
    op.add_argument("--check",metavar="DELTA_SHA256")
    args=cli.parse_args()
    check(build("actors:r04:4c4ec7eddfdaf1be793efbb9273037925bb0d85e383a5972239ec8f6fa70b667") if args.build else args.check)
