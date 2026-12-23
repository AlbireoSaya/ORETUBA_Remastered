"""Exercise a B2 export on the private Windows desktop, or create an isolated RC01 test save."""
import argparse, json, os, re, shutil, _winapi
from pathlib import Path
from b2_build import NEW, RC01, OUTPUT, PIN1, PROFILE, PROFILE2, job_for, read, previous
from common import W, require, save, digest
from prepare import BASE_DIRS, plain
from light import isolated
import windows

def inventory(folder):
    return {p.relative_to(folder).as_posix():digest(p) for p in folder.rglob("*") if p.is_file()}

def seed_host():
    path=OUTPUT/"seed-host"
    path.mkdir(exist_ok=True,parents=True)
    plan=previous("install-plan.json")["sha256"]
    for n,h in plan.items():
        if "/" in n or n.endswith(".md"):
            continue
        dst=path/n
        if not dst.exists():
            shutil.copyfile(RC01/n,dst)
        require(digest(dst)==h,"Wrong RC01 host image")
    for n in BASE_DIRS:
        if not (path/n).exists():
            _winapi.CreateJunction(str(RC01/n),str(path/n))
        require((path/n).resolve()==RC01/n, "Wrong seed data")
    return path

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("revision")
    ap.add_argument("run")
    ap.add_argument("owner",choices=["plain","release","core","flow","system","finale","runtime","audio"])
    ap.add_argument("--probe",default="window_probe.gd")
    ap.add_argument("--size",choices=["1280x960","1600x900"],default="1280x960")
    ap.add_argument("--seed",help="Case name of a successfully created temporary RC01 profile")
    ap.add_argument("--timeout",type=int,default=130)
    a=ap.parse_args()
    require(re.fullmatch("[a-z0-9-]+",a.run),"Unsafe run name")
    tests=OUTPUT/"tests"
    out=tests/a.run/(a.owner+"-"+a.size)
    if a.revision=="seed":
        require(a.run.startswith("seed-") and a.owner=="release" and a.probe=="b2_story.gd" and not a.seed,"Invalid seeding")
        game=seed_host()
        pin=PIN1
    else:
        job=job_for(a.revision)
        game=NEW if (job/"installed.json").is_file() else job/"test-host"
        pin=read(job/"verified.json")["sha256"]
        windows.PROFILE=PROFILE2
    plain(game,True)
    require(digest(game/"Wingless.pck")==pin and not out.exists(),"Wrong PCK or reused evidence")
    if a.seed:
        require(re.fullmatch("seed-[a-z0-9-]+",a.seed) and a.run.startswith("restore-"),"Invalid seed")
        source=tests/a.seed/"release-1280x960"
        proof=read(source/"receipt.json")
        require(proof["ok"] and proof["pck"]==PIN1,"Seed run failed")
        original=source/"roaming"/PROFILE
        before=inventory(original)
        def profile(root):
            env=isolated(root)
            shutil.copytree(original,root/"roaming"/PROFILE)
            require(inventory(root/"roaming"/PROFILE)==before,"Incomplete fixture")
            return env
        windows.isolated=profile
        underlying=windows.runpy.run_path
        def launcher(path,*args,**kwargs):
            ns=underlying(path,*args,**kwargs)
            if path==str(windows.PRIVATE):
                launch=ns["LAUNCH"]["run_private_observed"]
                def run(cmd,*pos,**kw):
                    return launch([*cmd,"--","--import-rc01-progress"],*pos,**kw)
                bind=ns["Probe"].bind_launcher
                def bind_and_select(self,*pos,**kw):
                    bind(self,*pos,**kw)
                    ns["LAUNCH"]["run_private_observed"]=run
                ns["Probe"].bind_launcher=bind_and_select
            return ns
        windows.runpy.run_path=launcher
    ok=windows.run(game,out,a.owner,a.size,a.timeout,probe_name=a.probe)
    if a.seed:
        unchanged=(inventory(original)==before==inventory(out/"roaming"/PROFILE))
        save(out/"migration.json",{"seed":a.seed,"rc01":PIN1,"rc02":pin,"source":before,"source_unchanged":unchanged,
                                  "argument":"--import-rc01-progress"})
        require(unchanged,"Source changed during import")
    require(not (game/"override.cfg").exists(),"Test harness still mounted")
    raise SystemExit(0 if ok else 1)

if __name__=="__main__":
    main()

