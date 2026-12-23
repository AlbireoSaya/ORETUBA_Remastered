"""One tools03-motion08 seat. The 06 gameplay observer and its 17-phase verifier stay unchanged."""
import argparse
import json
from pathlib import Path
import sys
import zipfile

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/"final06"
sys.path.insert(0,str(OLD))
import witness as w
from witness import base,exact,need,sha,read,isolate,WORK

LABEL,LOAD,CASE="tools03-motion08","load-motion08","events08"
PROBE="5d5f0ccfc389e6ca3abfc5a2d5c7fcf9a9faa5df7f9e631df1729314795607c8"
D06="83f880a42c9001d277e033e2f2740a4139a17ad4a2619b8d930f44b3dc76b765"
SITES={"formal/player.gd","formal/presentation.gd","motion/bridge.gd","motion/faces/face.gd"}

def release(m6,pins):
    archive,plan,delta,verdict=pins
    tools=base.F/"release/tools08"
    runs=base.I/"release"
    locked=exact(runs/"tools08.zip",runs)
    need(sha(locked)==archive=="98dd205fed299a90b3fe25274b4d2784b4c8065e39d5b26c90ace4eee5a655ac","tools08 archive")
    with zipfile.ZipFile(locked) as package:
        files=json.loads(package.read("manifest.json"))["files"]
        need({"motion08.py","pair08.py","context08.py"}<=files.keys(),"incomplete tools08")
        for path,h in files.items():
            if "/" not in path:
                need(sha(exact(tools/path,tools))==h,path)
    sys.path.insert(0,str(tools))
    import motion08 as m
    need(all(Path(sys.modules[k].__file__).resolve().parent==tools for k in ("motion08","context08","pair08")),"wrong imports")
    parent=json.loads(m6.f.pinned(runs/"tools03-motion06/delta.json",D06))
    actual=json.loads(m.f.pinned(runs/LABEL/"delta.json",delta))
    expected=[s for s in parent["modules"] if s.split(":")[0] not in ("actors","bridge")]
    for name,tag in (("actors","r08"),("bridge","r13")):
        expected.append(name+":"+tag+":"+sha(exact(base.F/name/"seals"/(tag+".json"))))
    before,after=parent["overlay"],actual["overlay"]
    need(actual["modules"]==sorted(expected) and parent["sidecars"]==actual["sidecars"]
         and before.keys()==after.keys() and {k for k in before if before[k]!=after[k]}==SITES,"unexpected changes since motion06")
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
    p.add_argument("--package",nargs=4,metavar=("TOOLS08_ZIP","PLAN","DELTA","PRELOAD_VERDICT"))
    p.add_argument("--scheduled",metavar="OBSERVER_SHA")
    p.add_argument("--replay",action="store_true")
    a=p.parse_args()
    need((not a.scheduled or a.package) and (not a.replay or not (a.package or a.scheduled)),"invalid action")
    need(Path(w.__file__).resolve()==OLD/"witness.py" and
         sha(exact(OLD/"witness.py"))=="50dbfbb2c5fc3b25c169e24a2e60382c95e555325facdadf2edadcd9dbd8876f","06 observer")
    body,checks,m6=w.prepare()
    need(checks["observer"]==PROBE,"changed observation")
    checks.update(runner06=checks.pop("runner"),tools06=checks.pop("tools"),runner=sha(exact(Path(__file__).resolve())))
    print("AUDIT",checks["runner"],PROBE,flush=True)
    if a.replay:
        receipt,meta,_,r=w.prior.read_trace.open_case(CASE)
        pins=meta["checks"]["package"]
        need(meta["probe"]==PROBE and meta["checks"]==dict(checks,package=pins) and meta["version"]==LABEL
             and meta["pck"]==release(m6,pins),"wrong receipt")
        job=WORK/CASE/"event"
        summary=measure(job,r)
        need(read(job/"verified.json")["summary"]==summary,"changed result")
        print("REPLAY",receipt)
    elif a.package:
        a.label,a.version,a.mode,a.sha=CASE,LABEL,"live",release(m6,a.package)
        if not a.scheduled:return
        need(a.scheduled==PROBE,"observer mismatch")
        def seed(job,env):
            w.event.seed(job,env,"event01")
            env["EVENT_LATENCY"]="cold"
        job,r=isolate.launch(a,"event",body,dict(checks,package=a.package),seed,timeout=150)
        summary=measure(job,r)
        isolate.close(job,summary)
    else:return
    print("RESULT",summary["accepted"],summary["attempts"],summary["matched"],summary["quiet_snapshots"])
    need(summary["accepted"],"timing/visual mismatch")

if __name__=="__main__":
    main()
