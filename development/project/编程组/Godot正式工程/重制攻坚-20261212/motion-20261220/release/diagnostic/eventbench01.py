"""Cold AI_07 measurement. Only a signed events delta and QA marker may change."""
import argparse
from pathlib import Path
import json
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
T=HERE.parent/"tools04"
sys.path.insert(0,str(T))
from context04 import f,m,a,legacy,gates,policy,require
import latency04 as patch
require(f.digest(HERE/"combined04.py")=="c24519b01b076ac085370a04ede86bcd16210986e3065b23dee470bf0dfcafeb","wrong 04 reader")
import combined04 as earlier

LABEL="combined-eventbench01"
OUT=f.RUNS/LABEL
PARENT="9bcace4450e82fe06cbec8450cc0336b85d3c7ac0f6c85ff137d9b8bdbdf9529"
PARENT_PCK="4c4e573d5f5da0a7bb807315208943ed677175373d726f727a6f4e387b5b304a"


def prepare(spec,build):
    require(spec=="events-latency:r01:e65c3c34c7342c10f548b5b7f2bbbdec4effd97168d5ddfc3cbe8a8d8a739527","exact approved experiment only")
    name,tag,pin=spec.split(":")
    require(name=="events-latency" and f.version(tag)==tag,"signed QA delta only")
    old=json.loads(f.pinned(earlier.OUT/"delta.json",PARENT))
    require(old["pck"]==PARENT_PCK and earlier.SPEC in old["modules"] and old["diagnostic"]
            and old["publishable"] is False,"04 mismatch")
    parent=m.pk.parse(f.pinned(earlier.OUT/f.PACK,PARENT_PCK,shared=True))
    require(f.sha(parent[m.MARKER])==old["qa_marker_sha256"],"QA marker")
    seals={}
    for signed in old["modules"]:
        module,ver,digest=a.signature(signed)
        body=f.pinned(earlier.OUT/"seals"/(module+".json"),digest)
        seals[module]=body
        for k,r in json.loads(body)["files"].items():
            require(f.sha(parent[k])==r["sha256"] and old["overlay"][k]["owner"]==module,k)
    require(len(seals)==10 and f.sha(seals["events"])==patch.PIN,"expected event source")
    if build:
        verified=patch.verify(tag,pin)
        delta={k:f.plain(patch.ROOT/"project"/f.relative(k),single=True).read_bytes() for k in verified["files"]}
    else:
        verified=json.loads(f.pinned(OUT/"seals/events-latency.json",pin))
        frozen=m.pk.parse(f.plain(OUT/f.PACK).read_bytes())
        delta={k:frozen[k] for k in verified["files"]}
    require(verified["baseline"]=="events:r02:"+patch.PIN and verified["diagnostic"] and
            verified["publishable"] is False and verified["owner"]=="events" and
            verified["label"]==tag and verified["base"]==f.PIN and
            verified["format"]=="wingless-events-latency/1","not a signed trial")
    seals["events-latency"]=f.canonical(verified)
    require(f.sha(seals["events-latency"])==pin,"source changed")
    patch.validate(delta,parent)
    overlay=dict(old["overlay"])
    for k,b in delta.items():
        expected={"bytes":len(b),"sha256":f.sha(b),"before":f.sha(parent[k]) if k in parent else None}
        require(verified["files"][k]==expected and (k not in overlay or overlay[k]["owner"]=="events"),k)
        overlay[k]={**expected,"before":None,"owner":"events"}
    qa={"diagnostic":True,"publishable":False,"label":LABEL,"base":f.PIN,"modules":old["modules"],"qa_patch":spec}
    marker=f.canonical(qa)
    source,base=m.snapshot()
    parts={k:parent[k] for k in old["overlay"]}|delta
    payload=base|parts
    require({k for k in parent.keys()|payload.keys() if parent.get(k)!=payload.get(k)}==set(delta)|{m.MARKER},
            "unrelated event patch")
    legacy.exact_members(base,payload,overlay)
    a.validate_links(parts,payload.keys())
    require(gates.guard_pack(payload,base)==old["ordered_eligibility"],"eligibility drift")
    for row in old["sidecars"].values():
        require(f.facts(f.ROOT/row["source"])=={"bytes":row["bytes"],"sha256":row["sha256"]},"graphics drift")
    checks=earlier.prev.prev.prior.evidence(parts,base)
    require(all(checks[k]==old[k] for k in ("voice_archive","graphics_archive","event_links")),"unrelated data drift")
    raw,refs=m.compose(source,base,parts|{m.MARKER:marker},testing=True)
    receipt={**old,**qa,"parent_delta":PARENT,"changes":sorted(delta),"generator":f.digest(Path(__file__).resolve()),
             "patch_gate":f.digest(T/"latency04.py"),"qa_marker_sha256":f.sha(marker),"overlay":overlay,
             "pck":f.sha(raw),"bytes":len(raw),"members":len(payload)+1,"refs":refs,
             "controls":{f.PACK:{"bytes":len(raw),"sha256":f.sha(raw)}},
             "scope":"AI_07 cold timing only. Retains 04 actors:r02 with a known Prelude parse fault. No story sign-off."}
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
    actor=meta["qa_patch"]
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
    op.add_argument("--build",metavar="EVENTS_LATENCY_SEAL")
    op.add_argument("--check",metavar="DELTA_SHA256")
    args=cli.parse_args()
    check(build(args.build) if args.build else args.check)
