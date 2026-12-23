"""Single OT adapter replacement from signed combined03. No other code changes are allowed."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
if hashlib.sha256((HERE/"combined03.py").read_bytes()).hexdigest()!="ec1be48c66162690b94cf2a4d5c1a4d166a56adc6afcc85f7b1a597c19461d47":
    raise SystemExit("diagnostic parent changed")
import combined03 as prev
from policy03 import f,m,a,require,candidate_scope,guard_member
from gates03 import guard_pack
from assemble03 import exact_members
require(Path(prev.__file__).resolve()==HERE/"combined03.py","reader path")
PARENT="f7d1f75e13945736714b65d135e2dae2b7dee74b7a34a86e34e25ac4433567bf"
PARENT_PCK="59dcd4cbdac38c1de404040b7582e76f5fc8842eabba068d9221b9ea64d5ea97"
SPEC="performance:mix02:6537c7b069efd35ce9aff104e3bbfa592c296df84057f3c88ac877f0753007e3"
SHA="953b2c5fe8423a1ee383d3a5a995a52dd5d63101ff08347d48fe44c82c04067c"
KEY=prev.ADAPTER
LABEL="combined04"
OUT=f.RUNS/LABEL


def prepare(build):
    old=json.loads(f.pinned(prev.OUT/"delta.json",PARENT))
    require(old["pck"]==PARENT_PCK and prev.MIX in old["modules"] and old["diagnostic"]
            and old["publishable"] is False,"03 mismatch")
    earlier=m.pk.parse(f.pinned(prev.OUT/f.PACK,PARENT_PCK,shared=True))
    require(f.sha(earlier[KEY])==prev.EXPERIMENT and
            f.sha(earlier[m.MARKER])==old["qa_marker_sha256"],"wrong parent actor package")
    if not build:
        replay=m.pk.parse(f.plain(OUT/f.PACK).read_bytes())
    specs=sorted([s for s in old["modules"] if s!=prev.MIX]+[SPEC])
    qa={"diagnostic":True,"publishable":False,"label":LABEL,"base":f.PIN,"modules":specs}
    marker=f.canonical(qa)
    overlay,seals,sides,parts={},{},{},{}
    for spec in specs:
        name,tag,pin=a.signature(spec)
        if spec==SPEC and build:
            with candidate_scope():
                obj,_=f.verify(name,tag,pin)
                seal=f.canonical(obj)
                new=f.member(name,KEY,f.index())
        elif spec==SPEC:
            seal=f.pinned(OUT/"seals/performance.json",pin)
            new=replay[KEY]
        else:
            seal=f.pinned(prev.OUT/"seals"/(name+".json"),pin)
        row=json.loads(seal)
        require(f.sha(seal)==pin and row["version"]==tag,name)
        seals[name]=seal
        a.record(overlay,sides,name,row,a.original())
        if spec==SPEC:
            require(list(row["files"])==[KEY] and not row["sidecars"] and len(new)==44317
                    and f.sha(new)==SHA,"not the signed adapter")
            require(b"func _filter_bodies(" in new and b"PoseMode.pair(" in new and
                    b"MotionBridge.stock_context(" in new,"missing filter or pose binding")
        for k,item in row["files"].items():
            b=new if spec==SPEC else earlier[k]
            require(f.sha(b)==item["sha256"] and len(b)==item["bytes"],k)
            guard_member(name,k,b)
            parts[k]=b
    require(len(seals)==len(specs)==10 and sides==old["sidecars"],"wrong signature domain")
    require({k for k in old["overlay"].keys()|overlay.keys() if old["overlay"].get(k)!=overlay.get(k)}=={KEY},
            "other source changes")
    require(f.sha(parts[prev.POSE])==old["pose_context"]["sha256"],"pose binding")
    for row in sides.values():
        require(f.facts(f.ROOT/row["source"])=={"bytes":row["bytes"],"sha256":row["sha256"]},"graphics drift")
    source,base=m.snapshot()
    payload=base|parts
    exact_members(base,payload,overlay)
    a.validate_links(parts,payload.keys())
    require(guard_pack(payload,base)==old["ordered_eligibility"],"eligibility drift")
    require({k for k in payload.keys()|earlier.keys() if earlier.get(k)!=payload.get(k)}=={KEY,m.MARKER},
            "changes outside signed experiment")
    checks=prev.prev.prior.evidence(parts,base)
    require(all(checks[k]==old[k] for k in ("voice_archive","graphics_archive","event_links")),"unrelated data drift")
    raw,refs=m.compose(source,base,parts|{m.MARKER:marker},testing=True)
    receipt={**old,**qa,"parent_delta":PARENT,"changes":[KEY],"generator":f.digest(Path(__file__).resolve()),
             "qa_marker_sha256":f.sha(marker),"overlay":overlay,"pck":f.sha(raw),"bytes":len(raw),
             "members":len(payload)+1,"refs":refs,"controls":{f.PACK:{"bytes":len(raw),"sha256":f.sha(raw)}},
             "scope":"OT filter 6 and both directions of same-character outfit transitions only",
             "performance":"isolated mix02 only, replaces mix01; no publishing or other optimizations",
             "pose_context":{"source":prev.POSE,"sha256":f.sha(parts[prev.POSE]),"adapter_sha256":SHA},
             "excluded":["publication","approval of effects","final CG","full performance acceptance","unrelated tests"]}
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
