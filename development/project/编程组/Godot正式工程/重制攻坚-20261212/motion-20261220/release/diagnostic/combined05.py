"""Isolated ten-module trial. Only r03 actors and r04 bridge may differ from combined04."""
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

LABEL="combined05"
OUT=f.RUNS/LABEL
PARENT="9bcace4450e82fe06cbec8450cc0336b85d3c7ac0f6c85ff137d9b8bdbdf9529"
PARENT_PCK="4c4e573d5f5da0a7bb807315208943ed677175373d726f727a6f4e387b5b304a"
BRIDGE="bridge:r04:b3e501cca043d8998eb043df10d137d379ab3c7e481ab7bd2a75ee0781ddb71f"
REPLACE={"bridge","actors"}


def prepare(actor,build):
    require(a.signature(actor)[:2]==("actors","r03"),"r03 actors only")
    old=json.loads(f.pinned(previous.OUT/"delta.json",PARENT))
    require(old["pck"]==PARENT_PCK and previous.SPEC in old["modules"] and old["diagnostic"]
            and old["publishable"] is False,"04 mismatch")
    earlier=m.pk.parse(f.pinned(previous.OUT/f.PACK,PARENT_PCK,shared=True))
    require(f.sha(earlier[previous.KEY])==previous.SHA and
            f.sha(earlier[m.MARKER])==old["qa_marker_sha256"],"wrong parent adapter")
    if not build:
        replay=m.pk.parse(f.plain(OUT/f.PACK).read_bytes())
    specs=sorted([s for s in old["modules"] if a.signature(s)[0] not in REPLACE]+[BRIDGE,actor])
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
                origin=OUT if name in REPLACE else previous.OUT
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
        require(set(overlay)==set(old["overlay"])|route.ROUTE,"expected one live caller and two classes")
        payload=base|parts
        changed=sorted(k for k in earlier.keys()|payload.keys() if k!=m.MARKER and earlier.get(k)!=payload.get(k))
        require(all(overlay[k]["owner"] in REPLACE for k in changed) and
                route.ROUTE|set(policy.CANDIDATES)|{"motion/bridge.gd"}<=set(changed),"unexpected changed files")
        require(f.sha(parts[previous.KEY])==previous.SHA and b"PoseMode.pair(" in parts[previous.KEY] and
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
             "pose_context":{"source":previous.prev.POSE,"sha256":f.sha(parts[previous.prev.POSE]),"adapter_sha256":previous.SHA},
             "actor_trial":[actor,BRIDGE],"r24_original":f.sha(base[route.R24])}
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
    op.add_argument("--build",metavar="ACTORS_SEAL")
    op.add_argument("--check",metavar="DELTA_SHA256")
    args=cli.parse_args()
    check(build(args.build) if args.build else args.check)
