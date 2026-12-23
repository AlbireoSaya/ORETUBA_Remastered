"""Release-candidate pack and read-only verification. No executable launch or installation."""
import json
import re
from pathlib import Path
from policy03 import (f,a,m,require,AUTHORITY,CANDIDATES,EXPERIMENTS,
                      SNAPSHOT_PIN,guard_member)
from gates03 import OUT,guard_pack

RETIRED={
    "events:r01:09aa5568b444c45a5b629483245c7d1440ef47138ed681ab3a372e0eac46a227",
    "events:r02:a05ae439e5e369de4919f078a1416e4f0f3d633da5ef10e188ffc348cc9993de",
    "actors:r01:b614e6da1f2e25e2e8da40ac7a3c765874ed6fac5fca946c6d8ddae893aab21c",
    "title:r01:e81d59ba768b0c5547bc12cebcedc6106f988b445eb356a8f26f2fd9fb25e896",
    "bridge:r01:6c7b182f872e1cf7498744704eea3f65c47d3aa7bedee5e7914334285443cbc4",
    "bridge:r02:33622d007e93d24df924938eec98929fc241f6c9cdcabd0bae7e400353aaf61b",
    "options:r01:0ebab9e7f2a84d2dbb18f93bd61c0f9f5cc2ec140080aeeda43767b3e7101fed",
}


def plan_file(label):
    f.version(label)
    require(re.fullmatch(r"tools03-[a-z0-9][a-z0-9_-]*",label),"tools03- label required")
    return OUT/(label+".plan.json")


def load_plan(label,pin):
    raw=f.pinned(plan_file(label),pin)
    plan=json.loads(raw)
    require(set(plan)=={"format","label","base","modules","guide","measured"} and
            plan["format"]=="wingless-reviewed-inputs/1" and plan["base"]==f.PIN and
            plan["label"]==label and f.canonical(plan)==raw,"noncanonical or foreign input plan")
    require(type(plan["measured"]) is dict and plan["guide"],"missing measurements or guide")
    specs=plan["modules"]
    require(type(specs) is list and specs==sorted(specs) and not RETIRED.intersection(specs),
            "unordered or review-only module")
    names=[a.signature(s)[0] for s in specs]
    require(len(names)==len(set(names)) and a.GUIDE_MODULES<=set(names), "incomplete or duplicate seals")
    return plan


def acceptance(approved,overlay,specs):
    expected=set(EXPERIMENTS).intersection(overlay)
    require(set(approved)==expected, "missing or surplus measured approval")
    for k in sorted(expected):
        row=approved[k]
        require(set(row)=={"decision","module","sha256","evidence","evidence_sha256"} and
                row["decision"]=="tested-approved" and row["module"] in specs and
                a.signature(row["module"])[0]==overlay[k]["owner"]=="performance" and
                row["sha256"]==overlay[k]["sha256"],"measurement identity: "+k)
        scope,leaf=row["evidence"].split("/",1)
        require(scope in {"I","F"} and Path(leaf).suffix in {".json",".md",".jsonl",".txt"},"measurement evidence")
        path=(f.I if scope=="I" else f.F)/f.relative(leaf)
        require(f.plain(path).stat().st_size>0 and f.digest(path)==row["evidence_sha256"],
                "missing or changed measurement: "+k)
    return sorted(expected)


def exact_members(base,pack,overlay):
    require(base.keys()|overlay.keys()==pack.keys(),"extra or missing members")
    require({k for k,v in pack.items() if base.get(k)!=v}==set(overlay),"overlay differs from effective changes")
    for key,row in overlay.items():
        owner=row["owner"]
        require(owner in f.MODULES and Path(key).suffix in f.ALLOWED,"unknown signed member: "+key)
        if key in base:
            require(AUTHORITY.get(key)==owner,"unauthorized owner: "+key)
        else:
            require(key=="motion/"+owner+".gd" or key.startswith("motion/"+owner+"/") or
                    (owner=="actors" and key.startswith("motion/faces/")) or key in f.EXTRA.get(owner,()),
                    "foreign additions: "+key)
        guard_member(owner,key,pack[key])
        require(row["sha256"]==f.sha(pack[key]) and row["bytes"]==len(pack[key]),key)
    require(set(CANDIDATES)<=overlay.keys(),"incomplete Prelude subclasses")
    require(not any(k.startswith("__diagnostic__/") for k in pack),"diagnostic tag")
    for key in ("motion/identity/index.json","motion/asset_io.gd","motion/resources/index.json",
                "motion/voice/curves.bin","motion/events/index.json","motion/events/links.json",
                "routes/eyes/skin.gdshaderinc"):
        require(key in overlay,"missing agreed dependency: "+key)


def proof(plan,manifest,raw,pin):
    require(manifest["format"]==a.FORMAT and manifest["guide"]==plan["guide"] and
            manifest["label"]==plan["label"] and manifest["modules"]==plan["modules"]
            and manifest["base"]==f.PIN and manifest["pck"]==f.sha(raw),"unbound manifest")
    _,base=m.snapshot()
    pack=m.pk.parse(raw)
    actual=manifest["overlay"]
    exact_members(base,pack,actual)
    fast=guard_pack(pack,base)
    measurements=acceptance(plan["measured"],actual,plan["modules"])
    return {"format":"wingless-qualification/3","label":plan["label"],"base":f.PIN,
            "tools02":SNAPSHOT_PIN,"plan_sha256":pin,"delta_sha256":f.sha(f.canonical(manifest)),
            "pck":f.sha(raw),"prelude":sorted(CANDIDATES),"ordered":fast,
            "measured":measurements,"unmeasured_candidates":sorted(set(EXPERIMENTS)-set(measurements)),
            "diagnostic":False,"installation_authorized":False}


def candidate(args):
    label=args.label
    plan=load_plan(label,args.plan_sha256)
    approval=OUT/(label+".qualification.json")
    destination=f.RUNS/label
    if args.action=="build":
        require(not destination.exists() and not approval.exists(),"frozen candidate")
        manifest,files,seals=a.recipe(label,plan["modules"],plan["guide"])
        tested=proof(plan,manifest,files[f.PACK],args.plan_sha256)
        destination.mkdir()
        signed=f.subdirectory(destination,"seals")
        for name,blob in seals.items():
            f.emit(signed/(name+".json"),blob)
        for key,blob in files.items():
            f.emit(destination/key,blob)
        f.emit(destination/"delta.json",f.canonical(manifest))
        pin=tested["delta_sha256"]
        archived=True
    else:
        pin=args.sha256
        archived=args.archived
    verified,_=a.audit(label,pin,sources=not archived)
    check=f.canonical(proof(plan,verified,f.pinned(destination/f.PACK,verified["pck"],shared=True),
                            args.plan_sha256))
    if args.action=="build":
        require(f.canonical(tested)==check,"staging drift")
        f.emit(approval,check)
    require(f.pinned(approval,f.sha(check))==check,"candidate evidence")
    print(label,"delta",pin,"pck",verified["pck"],"checks",f.sha(check))
