"""One tools03-motion09 seat. The 06 gameplay observer and its 17-phase verifier stay unchanged."""
import argparse
import json
import re
from pathlib import Path
import sys
import zipfile

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/"final06"
sys.path.insert(0,str(OLD))
import witness as w
from witness import base,exact,need,sha,read,isolate,WORK

LABEL,LOAD,CASE="tools03-motion09","load-motion09","events09"
PROBE="5d5f0ccfc389e6ca3abfc5a2d5c7fcf9a9faa5df7f9e631df1729314795607c8"
D06="83f880a42c9001d277e033e2f2740a4139a17ad4a2619b8d930f44b3dc76b765"
SITES={"formal/player.gd","formal/presentation.gd","motion/bridge.gd","motion/faces/face.gd","motion/faces/portrait.gdshader"}

def release(m6,pins):
    archive,plan,delta,verdict=pins
    tools=base.F/"release/tools09b"
    runs=base.I/"release"
    locked=exact(runs/"tools09b.zip",runs)
    need(sha(locked)==archive,"tools09 archive")
    with zipfile.ZipFile(locked) as package:
        files=json.loads(package.read("manifest.json"))["files"]
        need({"motion09.py","pair09.py","context09.py"}<=files.keys(),"incomplete tools09")
        for path,h in files.items():
            if "/" not in path:
                need(sha(exact(tools/path,tools))==h,path)
    sys.path.insert(0,str(tools))
    import motion09 as m
    need(all(Path(sys.modules[k].__file__).resolve().parent==tools for k in ("motion09","context09","pair09")),"wrong imports")
    parent=json.loads(m6.f.pinned(runs/"tools03-motion06/delta.json",D06))
    actual=json.loads(m.f.pinned(runs/LABEL/"delta.json",delta))
    expected=[s for s in parent["modules"] if s.split(":")[0] not in ("actors","bridge")]
    for name,tag in (("actors","r09"),("bridge","r13")):
        expected.append(name+":"+tag+":"+sha(exact(base.F/name/"seals"/(tag+".json"))))
    need("bridge:r13:b6a51a0b403b602d0e8d188a38ff9c7d67f21f75ac5ea69a948b8b50c5c349e4" in expected,"bridge source drift")
    before,after=parent["overlay"],actual["overlay"]
    need(actual["modules"]==sorted(expected) and parent["sidecars"]==actual["sidecars"]
         and len(before)==152 and before.keys()==after.keys() and {k for k in before if before[k]!=after[k]}==SITES,"unexpected changes since motion06")
    return w.package(m,[LABEL,plan,delta,LOAD,verdict])

def measure(job,r):
    result=w.verify(job,r)
    # Read existing original-slot and exit snapshots. No extra scene or fabricated voice state.
    cards=[c for c in r["cards"] if c["tag"] in ("before81","repeat81","home")]
    need([c["tag"] for c in cards]==["before81","repeat81","home"] and
         all(not c["voice"].get("playing") and not c["motion_audio"] and
             c["policy"]["active"]["events"]==0 for c in cards),"restore/title voice or layer retained")
    result["quiet_snapshots"]=[c["tag"] for c in cards]
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    p.add_argument("--package",required=True,nargs=4,metavar=("TOOLS09_ZIP","PLAN","DELTA","PRELOAD_VERDICT"))
    p.add_argument("--scheduled",metavar="OBSERVER_SHA")
    p.add_argument("--replay",action="store_true")
    a=p.parse_args()
    need(not (a.replay and a.scheduled) and (a.scheduled is None or a.scheduled==PROBE),"invalid action")
    need(all(re.fullmatch(r"[a-f0-9]{64}",pin) and pin!="0"*64 for pin in a.package),"four independent release pins required")
    need(Path(w.__file__).resolve()==OLD/"witness.py" and
         sha(exact(OLD/"witness.py"))=="50dbfbb2c5fc3b25c169e24a2e60382c95e555325facdadf2edadcd9dbd8876f","06 observer")
    body,checks,m6=w.prepare()
    need(checks["observer"]==PROBE,"changed observation")
    checks.update(runner06=checks.pop("runner"),tools06=checks.pop("tools"),runner=sha(exact(Path(__file__).resolve())))
    print("AUDIT",checks["runner"],PROBE,flush=True)
    if a.replay:
        receipt,meta,_,r=w.prior.read_trace.open_case(CASE)
        pins=a.package
        need(meta["probe"]==PROBE and meta["checks"]==dict(checks,package=pins) and meta["version"]==LABEL
             and meta["pck"]==release(m6,pins),"wrong receipt")
        job=WORK/CASE/"event"
        summary=measure(job,r)
        need(read(job/"verified.json")["summary"]==summary,"changed result")
        print("REPLAY",receipt)
    else:
        a.label,a.version,a.mode,a.sha=CASE,LABEL,"live",release(m6,a.package)
        if not a.scheduled:return
        def seed(job,env):
            w.event.seed(job,env,"event01")
            env["EVENT_LATENCY"]="cold"
        job,r=isolate.launch(a,"event",body,dict(checks,package=a.package),seed,timeout=150)
        summary=measure(job,r)
        isolate.close(job,summary)
    print("RESULT",summary["accepted"],summary["attempts"],summary["matched"],summary["quiet_snapshots"])
    need(summary["accepted"],"timing/visual mismatch")

if __name__=="__main__":
    main()
