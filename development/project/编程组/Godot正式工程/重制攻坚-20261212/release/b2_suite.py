"""Run B2 private desktop checks serially. Each case has a new profile."""
import argparse, subprocess, sys
from b2_build import HERE, NEW, W, OUTPUT, job_for, read, require, save, digest, PROFILE2
import records
from common import heavy

WIDE="1600x900"
NORMAL="1280x960"
CASES={
 "plain": ("plain", "window_probe.gd", NORMAL),
 "story": ("release", "b2_story.gd", NORMAL),
 "restore": ("release", "b2_story.gd", NORMAL, "seed-a"),
 "restore-page": ("release", "b2_story.gd", NORMAL, "seed-page1"),
 "audio": ("audio", "window_probe.gd", NORMAL),
 "prelude": ("release", "b2_prelude.gd", NORMAL),
 "storage": ("system", "real_story_b2.gd", NORMAL),
 "system": ("system", "window_probe_b2.gd", WIDE),
 "motion": ("system", "motion_b2.gd", NORMAL),
 "core": ("core", "window_probe.gd", NORMAL),
 "flow": ("flow", "window_b2.gd", WIDE),
 "finale": ("finale", "window_probe.gd", NORMAL),
 "cross": ("flow", "integration.gd", NORMAL),
}
def run(revision,case):
    owner,probe,size,*seed=CASES[case]
    label=case+"-"+revision
    folder=OUTPUT/"tests"/label/(owner+"-"+size)
    if not folder.exists():
        args=[sys.executable,"-B","-X","utf8",str(HERE/"b2_windows.py"),revision,label,owner,
              "--probe",probe,"--size",size,"--timeout","175"]
        if seed:
            args+=["--seed",seed[0]]
        subprocess.run(args,creationflags=subprocess.CREATE_NO_WINDOW,check=True,timeout=1100)
    result=read(folder/"receipt.json")
    require(result["ok"] and result["pck"]==digest(NEW/"Wingless.pck") and result["package"]==str(NEW),"Unsuccessful or different package")
    require(result["profile"]==PROFILE2 and result["desktop_closed"] and result["desktop_mode"]=="private" and result["cleanup_ok"],"Desktop isolation")
    if owner=="plain":
        require(not result["temporary_files"] and result["close_requested"] and result["window_events"],"Not plain")
        return {"checks":0,"frames":{},"files":{"receipt.json":digest(folder/"receipt.json"),"game.log":digest(folder/"game.log")}}
    require(digest(W/owner/probe)==digest(folder/"executed.gd"),"Probe changed")
    report=records.record(revision,folder.relative_to(OUTPUT).as_posix())
    if seed:
        migration=read(folder/"migration.json")
        require(migration["source_unchanged"] and migration["seed"]==seed[0],"Changed source")
        report["migration"]=digest(folder/"migration.json")
    return report

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("revision")
    ap.add_argument("cases",nargs="*")
    a=ap.parse_args()
    job=job_for(a.revision)
    require((job/"installed.json").is_file(),"Need installed package")
    records.STAGE=OUTPUT
    records.PROFILE=PROFILE2
    results={}
    failures=[]
    for key in a.cases or CASES:
        print("Checking",key,flush=True)
        try:
            report=run(a.revision,key)
            results[key]=report
            print(key,"passed",report["checks"],"frames",len(report["frames"]),flush=True)
        except Exception as exc:
            failures.append(key)
            print(key,str(exc),flush=True)
    require(not failures,f"Failed checks {failures}")
    if set(results)==set(CASES):
        save(job/"private-runs.json",results)
        print("Checks",sum(r["checks"] for r in results.values()),"frames",sum(len(r["frames"]) for r in results.values()),flush=True)
if __name__=="__main__":
    main()

