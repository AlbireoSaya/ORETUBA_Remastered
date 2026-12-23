"""Restricted rehearsal of candidate subclasses and a single OT pose-transition experiment."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
T=HERE.parent/"tools03"
ROOT=next(q for q in T.parents if (q/"Galgame.md").is_file())
SNAP=ROOT/"临时/Wingless-FullMotion-20261219/formal/release/tools03.zip"
T_PIN="1f09f8a5549eb2041da08a71c4d1618b4bd404a71f792ef6ef72e64c24e57723"
if hashlib.sha256(SNAP.read_bytes()).hexdigest()!=T_PIN:
    raise SystemExit("wrong tools03")
with zipfile.ZipFile(SNAP) as z:
    for k,h in json.loads(z.read("manifest.json"))["files"].items():
        if k.endswith(".py") and hashlib.sha256((T/k).read_bytes()).hexdigest()!=h:
            raise SystemExit("tools03 source changed: "+k)
sys.path.insert(0,str(T))
from policy03 import f,m,a,require,guard_member,CANDIDATES,candidate_scope
from gates03 import guard_pack
from assemble03 import exact_members
import combined02 as prev
require(Path(prev.__file__).resolve()==T/"combined02.py","previous reader")
PARENT="79805a56d17ee8c85d2d1101f27dae49fa4a41091346fcb7df79b0d08863075f"
LABEL="combined03"
OUT=f.RUNS/LABEL
MIX="performance:mix01:e954b2f54e347f1d2bac1e865f77fac85f4521977bcf68bf5d806de65332afc2"
ADAPTER="formal/ot_approx_transition_adapter.gd"
EXPERIMENT="21f5580f623bae1369e9d76cad1230dddbafb403faed24a9bd7474976984aed8"
LINKED="60b9854a2f32b0d01a35c0a830c5c2eebc5deb21145889c7d1dae65bd284bf00"
POSE="motion/actors/poses.gd"


def prepare(actor, build):
    name,version,pin=a.signature(actor)
    require(name=="actors" and version=="r02","actors:r02 required")
    specs=sorted([spec for spec in prev.SPECS if a.signature(spec)[0]!="actors"]+[actor,MIX])
    qa={"diagnostic":True,"publishable":False,"label":LABEL,"base":f.PIN,"modules":specs}
    marker=f.canonical(qa)
    source,base=m.snapshot()
    parent=json.loads(f.pinned(prev.OUT/"delta.json",PARENT))
    prior=m.pk.parse(f.pinned(prev.OUT/f.PACK,parent["pck"],shared=True))
    require(prior[m.MARKER]==prev.MARK,"prior diagnostic marker")
    relation=json.loads(f.pinned(f.I/"streaming/linked-r01.json",LINKED))
    require(relation["base"]==f.PIN and relation["files"]["project/"+ADAPTER]==EXPERIMENT,"mixed pose receipt")
    signed,parts,overlay,sides={},{},{},{}
    if not build:
        received=m.pk.parse(f.plain(OUT/f.PACK).read_bytes())
    with candidate_scope():
        for spec in specs:
            name,tag,h=a.signature(spec)
            changed=name in ("actors","performance")
            if not changed:
                raw=f.pinned(prev.OUT/"seals"/(name+".json"),h)
            elif build:
                obj,_=f.verify(name,tag,h)
                raw=f.canonical(obj)
            else:
                raw=f.pinned(OUT/"seals"/(name+".json"),h)
            signed[name]=raw
            row=json.loads(raw)
            require(row["version"]==tag and f.sha(raw)==h,name)
            a.record(overlay,sides,name,row,a.original())
            for k,r in row["files"].items():
                b=(f.member(name,k,f.index()) if build else received[k]) if changed else prior[k]
                require(r["sha256"]==f.sha(b) and r["bytes"]==len(b),k)
                guard_member(name,k,b)
                parts[k]=b
    require(len(signed)==10 and len(specs)==10 and sides==parent["sidecars"],"expected ten distinct signatures")
    require({k for k,r in overlay.items() if r["owner"]=="performance"}=={ADAPTER},"not a single mixed experiment")
    require(f.sha(parts[ADAPTER])==EXPERIMENT and len(parts[ADAPTER])==41975,"transition identity")
    for name in ("bridge","identity"):
        own=next(s for s in specs if s.startswith(name+":"))
        require(relation["anchors"][name+"/seals/"+a.signature(own)[1]+".json"]==a.signature(own)[2],name)
    require(f.sha(parts[POSE])==relation["pose"] and
            b"static func pair(" in parts[POSE] and b"static func stock_context(" in parts["motion/bridge.gd"],
            "pose source or API differs")
    require(b'preload("res://motion/actors/poses.gd")' in parts[ADAPTER] and
            b"PoseMode.pair(" in parts[ADAPTER],"missing mixed transition")
    former={k for k,r in parent["overlay"].items() if r["owner"]=="actors"}
    newer={k for k,r in overlay.items() if r["owner"]=="actors"}
    require(former-newer==set(CANDIDATES.values()),"only ten old Prelude adapters may leave the overlay")
    require(set(CANDIDATES)|{POSE} <= newer-former,"ten subclasses and poses are required")
    require(newer-former <= set(CANDIDATES)|{POSE,"motion/actors/pages.gd","formal/chapter01_visual.gd"},
            "unconfirmed actor files")
    for item in sides.values():
        require(f.facts(f.ROOT/item["source"])=={"bytes":item["bytes"],"sha256":item["sha256"]},"sidecar")
    a.validate_links(parts,parts.keys()|base.keys())
    payload=base|parts
    exact_members(base,payload,overlay)
    qualifications=guard_pack(payload,base)
    changed=[k for k in sorted(payload.keys()|prior.keys()) if k!=m.MARKER and prior.get(k)!=payload.get(k)]
    require(set(changed)<=former|newer|{ADAPTER},"unexpected content changes")
    evidence=prev.prior.evidence(parts,base)
    raw,refs=m.compose(source,base,parts|{m.MARKER:marker},testing=True)
    receipt={**evidence,**qa,"format":prev.prior.FORMAT,"index":f.INDEX,"checkpoint":a.CHECKSUM,
        "guide":None,"pck":f.sha(raw),"bytes":len(raw),"refs":refs,"members":len(payload)+1,
        "controls":{f.PACK:{"bytes":len(raw),"sha256":f.sha(raw)}},"sidecars":sides,"overlay":overlay,
        "diagnostic_marker":m.MARKER,"qa_marker_sha256":f.sha(marker),"generator":f.digest(Path(__file__).resolve()),
        "tools03":T_PIN,"parent_delta":PARENT,"changes":changed,"ordered_eligibility":qualifications,
        "prelude_parents":{k:f.sha(payload[k]) for k in CANDIDATES.values()},
        "pose_context":{"source":POSE,"sha256":relation["pose"],"receipt":LINKED},
        "performance":"only the OT transition experiment; no other optimization",
        "experimental_member":ADAPTER,"scope":"isolated Prelude, story, restore, pure/mixed pose integration",
        "excluded":["publication","approval of effects","final CG","full performance acceptance"]}
    return f.canonical(receipt),raw,signed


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
