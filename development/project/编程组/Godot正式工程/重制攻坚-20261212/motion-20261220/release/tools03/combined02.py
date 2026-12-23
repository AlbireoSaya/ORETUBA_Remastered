"""UI-only diagnostic. Reuse seven immutable combined01 modules. No production command."""
import argparse
import json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
from policy03 import f,m,a,require,LEGACY,guard_member
from gates03 import previous,verify_ordered
OLD_TOOL="f30dfa340d86e89a9ddd7b007a5a3fe6fad4eebca24b37f95a084582230d4fe3"
f.pinned(LEGACY/"diagnostic/combined01.py",OLD_TOOL)
sys.path.insert(0,str(LEGACY/"diagnostic"))
import combined01 as prior
require(Path(prior.__file__).resolve()==LEGACY/"diagnostic/combined01.py","old receipt reader")
PARENT="4309dbb16c5d175ef6638fc61bb2ae8d188981a5b121ed0c6b770b5b678557c6"
UPDATES={
    "bridge":"bridge:r03:6f001278889d775e571915641551ebf47c5055de650ed49a758f065e2c469baa",
    "events":"events:r02:a05ae439e5e369de4919f078a1416e4f0f3d633da5ef10e188ffc348cc9993de",
}
LABEL="combined02"
OUT=f.RUNS/LABEL
SPECS=sorted(UPDATES.get(a.signature(x)[0],x) for x in prior.SPECS)
QA={"diagnostic":True,"publishable":False,"label":LABEL,"base":f.PIN,"modules":SPECS}
MARK=f.canonical(QA)
CHANGES={"formal/player.gd","motion/bridge.gd","gallery/viewer.gd","motion/events.gd",
         "motion/events/contract.gd","motion/events/paper.gdshader","motion/events/surface.gd"}


def prepare(build):
    source,base=m.snapshot()
    old=json.loads(f.pinned(prior.FOLDER/"delta.json",PARENT))
    previous_pack=m.pk.parse(f.pinned(prior.FOLDER/f.PACK,old["pck"],shared=True))
    require(previous_pack[m.MARKER]==prior.MARK,"old marker")
    if not build:
        actual=m.pk.parse(f.plain(OUT/f.PACK).read_bytes())
    seals,overlay,parts,sides={},{},{},{}
    for spec in SPECS:
        name,tag,pin=a.signature(spec)
        if name not in UPDATES:
            blob=f.pinned(prior.FOLDER/"seals"/(name+".json"),pin)
        elif build:
            obj,_=f.verify(name,tag,pin)
            blob=f.canonical(obj)
        else:
            blob=f.pinned(OUT/"seals"/(name+".json"),pin)
        seals[name]=blob
        row=json.loads(blob)
        require(row["version"]==tag and f.sha(blob)==pin,spec)
        a.record(overlay,sides,name,row,a.original())
        for k,item in row["files"].items():
            if name not in UPDATES:
                data=previous_pack[k]
            else:
                data=f.member(name,k,f.index()) if build else actual[k]
                guard_member(name,k,data)
            require(f.sha(data)==item["sha256"] and len(data)==item["bytes"],k)
            parts[k]=data
    require(parts.keys()==old["overlay"].keys() and len(parts)==139,"scope")
    require({k for k,b in parts.items() if previous_pack[k]!=b}==CHANGES,"unreviewed change")
    require(sides==old["sidecars"] and len(sides)==1,"sidecar source")
    for item in sides.values():
        require(f.facts(f.ROOT/item["source"])=={"bytes":item["bytes"],"sha256":item["sha256"]},"sidecar")
    a.validate_links(parts,parts.keys()|base.keys())
    fast=verify_ordered(base|parts,previous())
    raw,refs=m.compose(source,base,parts|{m.MARKER:MARK},testing=True)
    metadata={**prior.evidence(parts,base),**QA,"format":prior.FORMAT,"index":f.INDEX,
        "checkpoint":a.CHECKSUM,"guide":None,"pck":f.sha(raw),"bytes":len(raw),
        "refs":refs,"members":len(base.keys()|parts.keys())+1,"controls":{f.PACK:{"bytes":len(raw),"sha256":f.sha(raw)}},
        "sidecars":sides,"overlay":overlay,"diagnostic_marker":m.MARKER,"qa_marker_sha256":f.sha(MARK),
        "generator":f.digest(Path(__file__).resolve()),"prior_generator":OLD_TOOL,"parent_delta":PARENT,
        "changes":sorted(CHANGES),"ordered_eligibility":fast,"scope":"title, help, flow, gallery controls",
        "excluded":["publication","actors acceptance","Prelude poses","OTV restore","final CG","performance acceptance"]}
    return f.canonical(metadata),raw,seals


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
    data=f.pinned(OUT/"delta.json",pin)
    item=json.loads(data)
    raw=f.pinned(OUT/f.PACK,item["pck"],shared=True)
    other,expected,seals=prepare(False)
    require(other==data and expected==raw,"package recheck")
    require({p.name for p in OUT.iterdir()}=={f.PACK,"seals","delta.json"},"folder")
    require({p.name for p in (OUT/"seals").iterdir()}=={n+".json" for n in seals},"seal names")
    for name,b in seals.items():
        f.pinned(OUT/"seals"/(name+".json"),f.sha(b))
    print(LABEL,pin,f.sha(raw),len(raw),item["members"],item["refs"],item["qa_marker_sha256"])


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    opt=cli.add_mutually_exclusive_group(required=True)
    opt.add_argument("--build",action="store_true")
    opt.add_argument("--check")
    args=cli.parse_args()
    check(build() if args.build else args.check)
