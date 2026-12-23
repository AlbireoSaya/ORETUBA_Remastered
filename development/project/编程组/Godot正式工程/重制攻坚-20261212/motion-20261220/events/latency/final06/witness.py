"""Read-only by default. One scheduled private-seat run of an approved tools06 PCK."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
LAT=HERE.parent
sys.path.insert(0,str(LAT/"sync"))
import run as prior
import profile_event as clock
from profile_event import base, event, isolate, combined, need, exact, read, sha, WORK

R04="33e5a01594552c8d57dc750adb9f549b99ee045dc002372e7482433d60217041"
PROJ="320b07dd47fe2c644491994eb2cbf69f48f3dff48168ba4e030020b61385feec"
CODES=("cg:mis79","cg:ai_38")
RELEASE=base.F/"release"
TOOLS=RELEASE/"tools06"
LOAD=RELEASE/"diagnostic/preload_host.py"
LOCK={
    LAT/"sync/run.py":"8ccafd2c2f09d48becc77fcacaca46c1103207bcf874255e76dfcf824fd89a9e",
    HERE/"reuse.gdpart":"9e135220ea2ef500038472e67685059a0aa27c3a9bdafa1d089c408d83af8988",
    TOOLS/"context06.py":"8951fdeb722323b2a13f6ab095d95d0c253ad5eae9f0990c950b80ab970040da",
    TOOLS/"motion06.py":"5ca050205b027b400b480afcad334dca7dfcc5e7ae731e08a8767b35bbe42f80",
    LOAD:"f0b807ac1ece6dfc00ec25a8d65fc122e444f8cc9f2cb95fb3703f8462fa5a89",
    **clock.PINS,
}

def signed_files(pin):
    p=exact(LAT.parent/"seals/r04.json")
    need(sha(p)==pin==R04,"r04 signature")
    seal=read(p)
    need(seal["module"]=="events" and seal["version"]=="r04" and len(seal["files"])==12,"events scope")
    return {k:v["sha256"] for k,v in seal["files"].items()}

def cards():
    # Extract the same two permissions that passed the isolated gallery projection test.
    folder=WORK/"projected01"
    need(sha(exact(folder/"complete.json"))==PROJ,"projection receipt")
    record=read(folder/"complete.json")
    verify=exact(folder/"projected/verified.json")
    need(sha(verify)==record["verified"] and sha(exact(folder/"run.json"))==record["run"],"projection inputs")
    gd=exact(folder/"probe.gd")
    output=exact(folder/"projected/result.json")
    need(sha(gd)==read(folder/"run.json")["probe"] and sha(output)==read(verify)["evidence"]["result.json"],"projection proof")
    old=gd.read_bytes()
    line,=[k for k in old.splitlines() if k.startswith(b"const _PAIR_KEYS:=")]
    records=json.loads(line.split(b":=")[1])
    seen=read(output)["projected"]["cases"]
    selected=[]
    for code in CODES:
        item,=[x for x in records if x["id"]==code and x["access"]["domain"]=="gallery"]
        witness,=[x for x in seen if x["id"]==code and x["domain"]=="gallery"]
        need(item["sha"]==witness["sha"] and item["access"]["formal"]==witness["formal"]
             and item["access"]["gallery"]["sha256"]==item["sha"] and len(witness["samples"])==6,"wrong approved card")
        selected.append(item)
    gate=old[old.index(b"func _projection_gate("):old.index(b"func _projection_texture(")]
    axes=old[old.index(b"func _pair_axes("):]
    return selected,gate+axes

def prepare():
    base.WORK=isolate.WORK=exact(WORK,base.I)
    need(all(sha(exact(k))==h for k,h in LOCK.items()),"observer dependency drift")
    audit=event.check_source()
    need(sha(exact(event.WORK/"event01/complete.json"))==clock.DONOR and
         set(event.donor("event01")[1])==event.PASS,"unverified isolated saves")
    need(sha(exact(LAT.parent/"project/motion/events/links.json"))==signed_files(R04)["motion/events/links.json"],"binding table")
    selected,gate=cards()
    links=read(LAT.parent/"project/motion/events/links.json")["gallery"]
    for item in selected:
        row=links[item["access"]["formal"]]
        need(row["id"]==item["id"] and row["image"]==item["access"]["gallery"] and row["mode"]=="motion"
             and row["kind"]=="cg" and row["rect"]==item["rect"],"r04 gallery mismatch")
    source=prior.source()
    need(hashlib.sha256(source).hexdigest()=="55116609d3763585543f266c337522bbc62b2c102cfd8f2a3200d91521f0b1ee","prior observer")
    prev=b'"motion/events/paper.gdshader","motion/events/plain.gdshader"'
    source=clock.replace(source,prev,b'"motion/events/custom.gdshader",'+prev)
    prev=b'\tif not check(await _sync_revoke(),"withdrawal"):return\n'
    source=clock.replace(source,prev,prev+b'\tif not check(await _final_reuse(),"program-reuse"):return\n')
    args=json.dumps(selected,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()
    source=b"\n".join([source,b"const _FINAL_CARDS:="+args,gate,(HERE/"reuse.gdpart").read_bytes()])
    combined.parse_gd(source)
    sys.path.insert(0,str(TOOLS))
    import motion06 as m
    need(Path(m.__file__)==TOOLS/"motion06.py" and m.RULE["modules"]["events"]=="events:r04:"+R04,"foreign policy")
    audit.update(observer=hashlib.sha256(source).hexdigest(),runner=sha(Path(__file__).resolve()),
                 donor=clock.DONOR,projected=PROJ,events=R04,tools=LOCK[TOOLS/"motion06.py"])
    return source,audit,m

def package(m,arguments):
    label,planpin,deltapin,load,verdictpin=arguments
    need(base.leaf(label).startswith("tools03-") and base.leaf(load).startswith("load-"),"invalid candidate labels")
    plan=m.legacy.load_plan(label,planpin)
    m.authorize(plan,planpin)
    delta=json.loads(m.f.pinned(m.f.RUNS/label/"delta.json",deltapin))
    need(delta["format"]=="wingless-motion-candidate/1" and all(delta[k]==plan[k] for k in ("label","base","guide","modules"))
         and not set(delta).intersection({"diagnostic","qa_patch","diagnostic_marker","qa_marker_sha256"}),"foreign release")
    seals={}
    for spec in plan["modules"]:
        name,rev,pin=m.a.signature(spec)
        seals[name]=m.f.pinned(base.F/name/"seals"/(rev+".json"),pin)
    m.check_seals(delta,seals)
    verdict=json.loads(m.f.pinned(m.f.RUNS/load/"verdict.json",verdictpin))
    need(verdict["ok"] and verdict["label"]==label and verdict["delta"]==deltapin and verdict["pck"]==delta["pck"]
         and verdict["scripts"]==81 and verdict["prelude"]==10 and verdict["pid"]>0
         and read(m.f.RUNS/load/"expected.json")["markers"] is False,"missing production preload")
    # Read-only verifier enforces engine, PID, files, logs and private desktop closure.
    subprocess.run([sys.executable,"-B","-I","-X","utf8",str(LOAD),label,deltapin,delta["pck"],load,
                    "--replay",verdictpin],check=True)
    base.candidate(label,delta["pck"],"live")
    return delta["pck"]

def verify(job,r):
    # Only the expected source map changes. Use the frozen 17-phase and dual-timing verifier intact.
    with patch.object(prior,"program",signed_files):
        summary=prior.verify(job,r,R04)
    first,second=summary["attempts"]
    need(not first["program_cached"] and second["program_cached"],"not a cold and repeat visit")
    run=r["program_reuse"]
    steps=run["steps"]
    need(run["cleared"] and len(steps)==3 and r["checks"]["program-reuse"],"missing album cleanup")
    approved=cards()[0]
    for row,n,name in zip(steps,[0,1,0],["custom","paper","paper"]):
        item=approved[n]
        need(row["id"]==item["id"] and row["formal"]==item["access"]["formal"] and row["sha"]==item["sha"]
             and row["path"]=="res://motion/events/"+name+".gdshader","source/renderer mismatch")
    a,b,c=steps
    need(a["instance"]!=b["instance"]==c["instance"] and a["frame"]<b["frame"]<c["frame"] and
         len({k["layer"] for k in steps})==3,"same loaded full program or layer retirement missing")
    summary.update(program_reuse=run,scope=summary["scope"]+" Post-test all-ages gallery selection via original handlers. No input or audio output certification.")
    return summary

def main():
    p=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    p.add_argument("label",type=base.leaf)
    p.add_argument("--package",nargs=5,metavar=("LABEL","PLAN","DELTA","LOAD","VERDICT"))
    p.add_argument("--scheduled",metavar="OBSERVER_SHA")
    p.add_argument("--replay",action="store_true")
    a=p.parse_args()
    need(a.label.startswith("events06") and (not a.scheduled or a.package),"wrong case")
    body,checks,m=prepare()
    print("AUDIT",checks["runner"],checks["observer"],flush=True)
    if a.replay:
        need(not a.scheduled and not a.package,"offline only")
        pin,meta,seat,r=prior.read_trace.open_case(a.label)
        inputs=meta["checks"]["package"]
        need(meta["probe"]==checks["observer"] and meta["checks"]==dict(checks,package=inputs)
             and meta["pck"]==package(m,inputs) and meta["version"]==inputs[0],"release mismatch")
        job=WORK/a.label/"event"
        summary=verify(job,r)
        need(read(job/"verified.json")["summary"]==summary,"summary mismatch")
        print("REPLAY",pin)
    elif a.package:
        a.version,a.mode=a.package[0],"live"
        a.sha=package(m,a.package)
        if not a.scheduled:return
        need(a.scheduled==checks["observer"],"wrong observer")
        checks.update(package=a.package)
        def seed(job,env):
            event.seed(job,env,"event01")
            env["EVENT_LATENCY"]="cold"
        job,r=isolate.launch(a,"event",body,checks,seed,timeout=150)
        summary=verify(job,r)
        isolate.close(job,summary)
    else:return
    print("RESULT",summary["accepted"],summary["attempts"],summary["matched"],summary["program_reuse"])
    need(summary["accepted"],"timing/visual mismatch")

if __name__=="__main__":
    main()
