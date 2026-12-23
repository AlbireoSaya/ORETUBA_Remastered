"""Run only inside a disposable tools03 directory. No process launch or release operation."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
from types import SimpleNamespace as Args
import sys
import tempfile
from unittest.mock import patch
sys.dont_write_bytecode=True
import policy03 as policy
from policy03 import f,m,a,AUTHORITY,CANDIDATES,EXPERIMENTS,require,candidate_scope,guard_member
import gates03 as gates
import assemble03 as pack
import publication
import baseline

PINS={"combined01":"4309dbb16c5d175ef6638fc61bb2ae8d188981a5b121ed0c6b770b5b678557c6",
      "combined02":"79805a56d17ee8c85d2d1101f27dae49fa4a41091346fcb7df79b0d08863075f"}
GUIDE="r02:54ad8e0c054ac232bbdf74dfef249e6a631ada4c45410c823cf086b52a37e943"
CHECKS=[]


def passed(name,condition=True):
    require(condition,name)
    CHECKS.append(name)


def reject(name,call):
    try:
        call()
    except (ValueError,AssertionError,FileExistsError):
        CHECKS.append(name)
        return
    raise ValueError("accepted: "+name)


def validate_live_baseline():
    # Read-only even while isolated QA uses a hardlink to the working PCK.
    baseline.compare(baseline.original(),baseline.inventory(f.GAME))
    passed("settings02 root, 4 directories, 3 indexes")
    result=gates.matrix()
    source=f.pinned(gates.OUT/"matrix01.json","93bdf9b19026bf991015354209037d9f786b70a7a0ae8e6615754c2dc2163fb7")
    passed("16 evidence groups and 286 paths repeat",source==f.canonical(result))
    passed("32 authorized paths disjoint from 127 protected inputs",len(AUTHORITY)==32 and
          len(result["fixed"]["protected"])==127 and not AUTHORITY.keys() & set(result["fixed"]["protected"]))
    passed("known performance miss exactly two",len(result["summary"]["performance/experiment02"]["ordered_misses"])==2)
    passed("non-template mismatch applies to ten old parents",
           len(result["summary"]["combined01"]["non_template_parent_misses"])==10)
    return result


def actual_packages():
    _,base=m.snapshot()
    prior=None
    for label,pin in PINS.items():
        folder=f.RUNS/label
        meta=json.loads(f.pinned(folder/"delta.json",pin))
        raw=f.pinned(folder/f.PACK,meta["pck"],shared=True)
        pkg=m.pk.parse(raw)
        passed(label+" marker",meta["diagnostic"] and not meta["publishable"] and
               f.sha(pkg[m.MARKER])==meta["qa_marker_sha256"])
        reject(label+" cannot enter publication",lambda:publication.release_spec(label,pin,meta["pck"]))
        reject(label+" cannot enter native candidate",lambda:a.audit(label,pin,sources=False))
        reject(label+" cannot enter 03 eligibility",lambda:gates.guard_pack(pkg,base))
        reject(label+" actually changed ten protected adapters",lambda:gates.assert_prelude(pkg,base))
        passed(label+" ordered chains still match",len(gates.verify_ordered(pkg,gates.previous()))==4)
        for k,row in meta["overlay"].items():
            if k in CANDIDATES.values():
                reject(label+" frozen adapter "+k,lambda:guard_member("actors",k,pkg[k]))
            else:
                guard_member(row["owner"],k,pkg[k])
        if prior:
            passed("seven changed source members",set(prior)==set(pkg) and
                  {k for k,v in pkg.items() if k!=m.MARKER and prior[k]!=v}==set(meta["changes"])
                  and len(meta["changes"])==7)
        prior=pkg
    for path in ("startup/r03","performance/profile-base01","streaming/r04"):
        donor=f.I/path/"diagnostic"
        delta=json.loads((donor/"delta.json").read_bytes())
        raw=m.pk.parse(f.pinned(donor/f.PACK,delta["pck"],shared=True))
        tested=0
        for k in delta["overlay"]:
            if k in AUTHORITY:
                reject(path+" instrumented "+k,lambda:guard_member(AUTHORITY[k],k,raw[k]))
                tested+=1
        passed(path+" true diagnostic samples", tested>0)
    return base


def safety(base):
    catalog=gates.previous()
    for k,row in catalog.items():
        reject("validator "+k,lambda:gates.verify_ordered(base|{k:base[k]+b"\n"},catalog))
    for path in sorted({k for r in catalog.values() for k in r["code"]}):
        reject("ordered input "+path,lambda:gates.verify_ordered(base|{path:base[path]+b"\n"},catalog))
    for k in ("formal/ot_approx_program.gdc","formal/ot_approx_program.gd.remap","formal/ot_approx_program.gd.import"):
        reject("shadow "+k,lambda:gates.verify_ordered(base|{k:b"x"},catalog))
    for key,parent in CANDIDATES.items():
        reject("modified parent "+parent,lambda:gates.assert_prelude(base|{parent:base[parent]+b"#"},base))
        reject("altered original "+key,lambda:guard_member("actors",key,base[key].replace(
               b"candidate_plan_required",b"changed").replace(b"extends",b" extends",1)))
        reject("second extends "+key,lambda:guard_member("actors",key,base[key]+b'\nextends "res://other.gd"\n'))
    for k in ("motion/actors/trace.gd","motion/events/diagnostic_only.gd","motion/bridge/probe1.gd"):
        reject("diagnostic path "+k,lambda:guard_member("actors",k,b"extends Node"))
    for data in (b'var _qa_meters = {}',b'var x = "__diagnostic__/"',b'print("STARTUP01")',b'const StreamDiag = null'):
        reject("diagnostic content "+data.decode(),lambda:guard_member("actors","motion/actors.gd",data))


def install_source(file,raw):
    file.parent.mkdir(exist_ok=True,parents=True)
    f.emit(file,raw)


def fixture(stack,work,base):
    # Rebind only the input and staging roots. Native F0 and prelude registration remain read only.
    modules=f.subdirectory(work,"modules")
    temp=f.subdirectory(work,"temporary")
    release=f.subdirectory(temp,"release")
    approvals=f.subdirectory(release,"tools03")
    stack.enter_context(patch.object(f,"F",modules))
    stack.enter_context(patch.object(f,"I",temp))
    stack.enter_context(patch.object(f,"RUNS",release))
    stack.enter_context(patch.object(a,"RUNS",release))
    stack.enter_context(patch.object(pack,"OUT",approvals))
    require(f.RUNS.is_relative_to(work) and a.RUNS==f.RUNS and f.F==modules,"staging root")
    signed=[]
    test_file=temp/"test-record.txt"
    install_source(test_file,b"Offline fixture only. These are not real performance measurements.")
    specs={}
    for name in f.MODULES:
        paths={"motion/"+name+".gd"} if name not in ("performance","options") else set()
        paths.update(k for k,v in AUTHORITY.items() if v==name)
        if name=="title":
            paths.add("routes/eyes/skin.gdshaderinc")
        if name=="identity":
            paths.add("motion/identity/index.json")
        if name=="voice":
            paths.add("motion/voice/curves.bin")
        if name=="resources":
            paths.update(("motion/asset_io.gd","motion/resources/index.json"))
        if name=="events":
            paths.update(("motion/events/links.json","motion/events/index.json"))
        for path in sorted(paths):
            raw=(base.get(path,b"extends Node\n")+b"\n# offline test only\n")
            if path.endswith(".json"):
                raw=b"{}\n"
            if path.endswith(".bin"):
                raw=b"fixture-binary"
            install_source(modules/name/"project"/path,raw)
        side=[]
        if name=="resources":
            install_source(temp/name/"WinglessMotion.assets",b"fixture-only")
            side=["WinglessMotion.assets=I/WinglessMotion.assets"]
        obj=f.create(name,"fixture",sorted(paths),side)
        policy.validate_seal(obj)
        raw=f.canonical(obj)
        install_source(modules/name/"seals/fixture.json",raw)
        spec=name+":fixture:"+f.sha(raw)
        specs[name]=spec
        signed.append(spec)
    passed("native strict signatures with 32 authorized changes",len(signed)==10)
    old=f.index()
    for wrong in ("formal/ot_approx_program.gd","formal/player.gd","prelude_stage_03.gd"):
        reject("wrong owner "+wrong,lambda:f.member("performance",wrong,old))
    measurements={}
    for key in EXPERIMENTS:
        measurements[key]={"decision":"tested-approved","module":specs["performance"],
                            "sha256":f.digest(modules/"performance/project"/key),
                            "evidence":"I/test-record.txt","evidence_sha256":f.digest(test_file)}
    label="tools03-fixture"
    plan={"format":"wingless-reviewed-inputs/1","label":label,"base":f.PIN,"modules":sorted(signed),
          "guide":GUIDE,"measured":measurements}
    data=f.canonical(plan)
    pin=f.sha(data)
    f.emit(pack.plan_file(label),data)
    reject("plan pin",lambda:pack.load_plan(label,"0"*64))
    reject("label traversal",lambda:pack.plan_file("../other"))
    reject("unrelated label",lambda:pack.plan_file("prod"))
    bad=dict(plan,label="tools03-retired",modules=sorted(
        [s for s in signed if not s.startswith("actors:")]+[next(s for s in pack.RETIRED if s.startswith("actors:"))]))
    f.emit(pack.plan_file(bad["label"]),f.canonical(bad))
    reject("retired actors",lambda:pack.load_plan(bad["label"],f.sha(f.canonical(bad))))
    actual={k:{"owner":"performance","sha256":v["sha256"]} for k,v in measurements.items()}
    for key in EXPERIMENTS:
        reject("missing approval "+key,lambda:pack.acceptance({k:v for k,v in measurements.items() if k!=key},actual,signed))
        for field,wrong in (("sha256","0"*64),("module",specs["title"]),("decision","pending"),
                            ("evidence_sha256","a"*64),("evidence","I/../wrong")):
            altered={**measurements,key:{**measurements[key],field:wrong}}
            reject(key+" "+field,lambda:pack.acceptance(altered,actual,signed))
    passed("historical inputs need no experimental permits",pack.acceptance({}, {},signed)==[])
    args=Args(label=label,plan_sha256=pin,action="build")
    pack.candidate(args)
    reject("immutable candidate",lambda:pack.candidate(args))
    delta=release/label/"delta.json"
    args.action="check"
    args.sha256=f.digest(delta)
    args.archived=False
    pack.candidate(args)
    passed("in-memory fixture candidate and current sources replay")
    raw=(release/label/f.PACK).read_bytes()
    decoded=m.pk.parse(raw)
    manifest=json.loads(delta.read_bytes())
    reject("unlisted diagnostic script",lambda:pack.exact_members(base,decoded|{"hidden.gd":b"xxx"},manifest["overlay"]))
    reject("unlisted source replacement",lambda:pack.exact_members(base,decoded|{"formal/ot_approx_program.gd":b"s"},manifest["overlay"]))
    changed=modules/"performance"/"project"/EXPERIMENTS[0]
    changed.write_bytes(b"changed")
    reject("post-seal drift",lambda:pack.candidate(args))
    args.archived=True
    pack.candidate(args)
    passed("independent signed archive and exact F0 passthrough",m.MARKER not in decoded and
           all(decoded[k]==v for k,v in base.items() if k not in manifest["overlay"]))
    test_file.write_bytes(b"changed")
    reject("even archive refuses changed measurement",lambda:pack.candidate(args))
    return f.sha(raw)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--record")
    args=parser.parse_args()
    validate_live_baseline()
    import origins03
    witnesses=origins03.verify()
    passed("thirteen original archives and two seals", witnesses["all_rows_including_seals"]==318)
    q=json.loads(f.pinned(gates.OUT/"extras01.json","68fb72af0e583ae40a253d53530a0456ef8ff5aca47c8eabd2829803a0eab6f5"))
    passed("three proposed edits retain source eligibility only",not q["qualifies_for_publication"]
           and set(q["inputs"])==set(EXPERIMENTS) and len(q["ordered"])==4)
    base=actual_packages()
    safety(base)
    with tempfile.TemporaryDirectory(prefix="tmp-",dir=gates.OUT) as scratch, ExitStack() as stack:
        stack.enter_context(candidate_scope())
        fingerprint=fixture(stack,Path(scratch),base)
    passed("scope restored and fixtures gone",f.OWNERS==policy.ORIGINAL and not Path(scratch).exists())
    passed("live baseline unchanged",f.digest(f.GAME/f.PACK)==f.PIN)
    report={"format":"wingless-03-isolated-proof/1","checks":CHECKS,"base":f.PIN,
            "tools02":policy.SNAPSHOT_PIN,"diagnostics":PINS,"fixture_pck":fingerprint,
            "real_engine":False,"installed":False,"real_measurements":False,
            "sources":{q.name:f.digest(q) for q in sorted(policy.HERE.glob("*.py"))}}
    raw=f.canonical(report)
    if args.record:
        f.emit(gates.OUT/(f.version(args.record)+".json"),raw)
    print("PASS",len(CHECKS),f.sha(raw))


if __name__=="__main__":
    main()
