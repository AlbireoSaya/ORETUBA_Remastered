"""AI_07 cold-end C. One signed events manager differs from B. Not for publication."""
import argparse
from pathlib import Path
import json
import sys
sys.dont_write_bytecode=True
import early
from context04 import f,m,a,legacy,gates,require
HERE=Path(__file__).resolve().parent
require(f.digest(HERE/"early.py")=="5c57b4e9878faa3dc8f62885260264cdd34cd53194a5eae5dafb21c149b8c109","seal code")
require(f.digest(HERE/"eventbench01.py")=="981e2a174ee5c25c8e3e90d458787237ad263d127e37457bc66440a5c88eac3b","B code")
import eventbench01 as prior
LABEL="combined-eventbench02"
OUT=f.RUNS/LABEL
PIN="041b0a341e293b724c836a83a01a78f5bddd18875a147f0e7945fbccedd68bce"
SPEC="events-early:r01:"+PIN
KEY=early.KEY


def prepare(build):
    old=json.loads(f.pinned(early.START/"delta.json",early.PARENT))
    require(old["pck"]==early.PCK and old["diagnostic"] and old["publishable"] is False and
            old["label"]==prior.LABEL and old["base"]==f.PIN,"B experiment")
    parent=m.pk.parse(f.pinned(early.START/f.PACK,early.PCK,shared=True))
    require(f.sha(parent[m.MARKER])==old["qa_marker_sha256"],"B marker")
    seals={}
    for spec in old["modules"]+[old["qa_patch"]]:
        name,tag,pin=spec.split(":")
        seals[name]=f.pinned(early.START/"seals"/(name+".json"),pin)
    if build:
        blob,src=early.signature("r01",pin=PIN)
    else:
        src=m.pk.parse(f.plain(OUT/f.PACK).read_bytes())[KEY]
        blob=early.body("r01",src,parent)
    require(f.sha(blob)==PIN,"manager source changed")
    seals["events-early"]=blob
    overlay=dict(old["overlay"])
    require(overlay[KEY]["owner"]=="events" and overlay[KEY]["before"] is None,"event binding")
    overlay[KEY]={**overlay[KEY],"bytes":len(src),"sha256":f.sha(src)}
    qa={"diagnostic":True,"publishable":False,"label":LABEL,"base":f.PIN,"modules":old["modules"],
        "qa_patch":old["qa_patch"],"qa_early":SPEC}
    marker=f.canonical(qa)
    source,base=m.snapshot()
    parts={k:parent[k] for k in overlay}
    parts[KEY]=src
    payload=base|parts
    require({k for k in parent.keys()|payload.keys() if parent.get(k)!=payload.get(k)}=={KEY,m.MARKER},
            "C must be an exact single-source change over B")
    legacy.exact_members(base,payload,overlay)
    a.validate_links(parts,payload.keys())
    require(gates.guard_pack(payload,base)==old["ordered_eligibility"],"eligibility drift")
    for row in old["sidecars"].values():
        require(f.facts(f.ROOT/row["source"])=={"bytes":row["bytes"],"sha256":row["sha256"]},"graphics drift")
    checks=prior.earlier.prev.prev.prior.evidence(parts,base)
    require(all(checks[k]==old[k] for k in ("voice_archive","graphics_archive","event_links")),"unrelated data drift")
    raw,refs=m.compose(source,base,parts|{m.MARKER:marker},testing=True)
    receipt={**old,**qa,"parent_delta":early.PARENT,"changes":[KEY],"generator":f.digest(Path(__file__).resolve()),
             "early_gate":f.digest(HERE/"early.py"),"qa_marker_sha256":f.sha(marker),"overlay":overlay,
             "pck":f.sha(raw),"bytes":len(raw),"members":len(payload)+1,"refs":refs,
             "controls":{f.PACK:{"bytes":len(raw),"sha256":f.sha(raw)}},
             "scope":"AI_07 cold C. B plus same-frame events.gd only. Known 04 Prelude fault retained."}
    return f.canonical(receipt),raw,seals


def build():
    require(not OUT.exists(),"frozen")
    manifest,raw,seals=prepare(True)
    OUT.mkdir()
    folder=f.subdirectory(OUT,"seals")
    for k,b in seals.items():
        f.emit(folder/(k+".json"),b)
    f.emit(OUT/f.PACK,raw)
    f.emit(OUT/"delta.json",manifest)
    return f.sha(manifest)


def check(pin):
    manifest=f.pinned(OUT/"delta.json",pin)
    obj=json.loads(manifest)
    raw=f.pinned(OUT/f.PACK,obj["pck"],shared=True)
    expected,package,seals=prepare(False)
    require(expected==manifest and raw==package,"replay mismatch")
    require({p.name for p in OUT.iterdir()}=={"seals",f.PACK,"delta.json"},"output names")
    require({p.name for p in (OUT/"seals").iterdir()}=={k+".json" for k in seals},"seal names")
    for name,blob in seals.items():
        f.pinned(OUT/"seals"/(name+".json"),f.sha(blob))
    print(LABEL,pin,obj["pck"],obj["bytes"],obj["members"],obj["refs"],obj["qa_marker_sha256"])


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    group=cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--build",action="store_true")
    group.add_argument("--check")
    args=cli.parse_args()
    check(build() if args.build else args.check)
