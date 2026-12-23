"""Assemble a new candidate from a verified job and the physically staged base."""
import argparse, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from common import STAGE, ROOT, W, HERE, LIVE, BASE, PIN, digest, require, save, heavy
from light import OWNERS
from prepare import COPIED, PLAN, TARGET, BASE_DIRS, plain, walk, receipt, stream_copy
from build import BASE_RECEIPT

CACHE=Path("E:/Wingless-20261212-work")
COPY_HASH="059d034a93e540f9c8cedd03974280c0faa0c82cde0f97fded560070175bbac3"

def load(job):
    require(job.resolve().parent==STAGE and job.name.startswith("joint-"),"Requires a full release job")
    require(digest(COPIED)==COPY_HASH and digest(BASE.parent/"baseline.json")==BASE_RECEIPT,"Unexpected base")
    copied=json.loads(COPIED.read_bytes())
    require(copied["plan"]==digest(PLAN),"Wrong plan")
    inputs=json.loads((job/"inputs.json").read_bytes())
    stats=json.loads((job/"verified.json").read_bytes())
    require(inputs["packages"]==list(OWNERS) and not inputs.get("excluded") and inputs["pck"]==PIN,"Incorrect owner set")
    require(stats["inputs"]==digest(job/"inputs.json") and stats["metadata"]==digest(job/"generated.json")
            and stats["sha256"]==digest(job/"Wingless.pck"),"Export drift")
    require(json.loads((job/"asset-audit.json").read_bytes())["sha256"]==stats["sha256"]
            and (job/"owner-paths.json").is_file(),"Missing audit")
    ownership=json.loads((job/"owner-paths.json").read_bytes())
    require(set(ownership)==set(OWNERS) and all(not r["drift"] for r in ownership.values()),"Source drift")
    for group in ("project","sidecars"):
        names=[n for o in ownership.values() for n in o[group]]
        require(sorted(names)==sorted(inputs[group]),"Unowned items")
        for n,h in inputs[group].items():
            path=job/"frozen"/group/n
            require(path.resolve().is_relative_to(job/"frozen"/group) and digest(path)==h, f"Frozen drift {n}")
    source=json.loads((BASE.parent/"baseline.json").read_bytes())["project"]
    source={**{n:h for n,h in source.items() if not n.startswith(".godot/")},**inputs["project"],**json.loads((job/"generated.json").read_bytes())}
    for n,h in source.items():
        require(digest(job/"project"/n)==h, f"Actual source drift {n}")
    before=copied["sha256"]
    overlay=inputs["sidecars"]
    data={**before,**overlay}
    require(all(n.split("/")[0] in BASE_DIRS and not set(n.split("/"))&{"","..","."} and "\\" not in n and ":" not in n for n in data)
            and len({n.casefold() for n in data})==len(data),"Bad paths or duplicate names")
    binaries=receipt()["windows_binaries"]
    binaries.update({"Wingless.pck":stats["sha256"],"成品说明.md":digest(HERE/"成品说明.md")})
    return before,overlay,data,binaries,source

def locked_save(path, data):
    if path.exists():
        require(json.loads(path.read_bytes())==data,f"Frozen receipt changed {path}")
    else:
        save(path,data)

def ensure_root(path,root):
    require(path.resolve()==path and path.is_relative_to(root) and root.resolve()==root, f"Unexpected alias {path}")
    path.mkdir(exist_ok=True,parents=True)
    while True:
        plain(path,True)
        if path==root:break
        path=path.parent

def put(src,target,key,h,old,cache):
    require(digest(src)==h,"Wrong input "+key)
    ensure_root(target.parent,TARGET)
    tmp=cache/"incoming"/key
    previous=cache/"before"/key
    ensure_root(tmp.parent,CACHE)
    if target.exists():
        plain(target,unique=True)
        current=digest(target)
        if current==h:return
        require(old is not None and current==old and not previous.exists(),"Destination drift "+key)
    elif old is not None:
        require(previous.exists() and digest(previous)==old,"Missing previously staged asset "+key)
    if tmp.exists():
        plain(tmp,unique=True)
    else:
        require(stream_copy(src,tmp)==h, "New copy failed "+key)
    require(digest(tmp)==h,"Incoming item changed "+key)
    if target.exists():
        ensure_root(previous.parent,CACHE)
        require(digest(target)==old,"Staged asset changed "+key)
        target.rename(previous)
    tmp.rename(target)
    plain(target,unique=True)
    require(digest(target)==h, "Moved item changed "+key)

def verify(root,expected,full=True):
    present={n:s.st_size for n,s in walk(root,True)}
    require(present.keys()==expected.keys(),f"Inventory mismatch {sorted(present.keys() ^ expected.keys())[:10]}")
    if full:
        def one(n):
            require(digest(root/n)==expected[n],"Content drift "+n)
        with ThreadPoolExecutor(max_workers=3) as pool:
            for _ in pool.map(one, sorted(expected), buffersize=18):pass
    return {"count":len(present),"bytes":sum(present.values())}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("job")
    p.add_argument("phase",choices=["plan","data","program","verify"])
    args=p.parse_args()
    job=STAGE/args.job
    require(job.name==args.job and args.job.isascii() and args.job.replace("-","").isalnum(),"Invalid job")
    old,delta,data,binaries,sources=load(job)
    changes={n:h for n,h in delta.items() if old.get(n)!=h}
    plan={"sha256":{**data,**binaries},"before":{n:old[n] for n in changes if n in old},
        "updates":changes, "job":digest(job/"verified.json"),"ownership":digest(job/"owner-paths.json"),
        "imports":digest(job/"asset-audit.json"),"target":str(TARGET)}
    plan_path=job/"install-plan.json"
    locked_save(job/"actual-sources.json",sources)
    locked_save(plan_path,plan)
    print("Files",len(plan["sha256"]),"changed sidecars",len(changes),"replacing staged copies",len(plan["before"]),"new sidecar bytes",
          sum((job/"frozen/sidecars"/n).stat().st_size for n in changes),"plan",digest(plan_path),flush=True)
    if args.phase=="plan":return
    require(TARGET.resolve()==TARGET and CACHE.resolve()==CACHE,"Wrong volume")
    plain(TARGET,True)
    cache=CACHE/args.job
    if args.phase=="data":
        available={n for n,_ in walk(TARGET,True)}
        require(available<=set(data) and set(old)-available<=set(changes),"Unexpected contents")
        for n,h in changes.items():
            put(job/"frozen/sidecars"/n,TARGET/n,n,h,old.get(n),cache)
        actual=verify(TARGET,data)
        proof=job/"data-validation.json"
        if not proof.exists():
            with heavy():
                got=subprocess.run([sys.executable,"-B","-X","utf8",str(W/"perf/qualify.py"),"--project",str(job/"project"),
                    "--data",str(TARGET/"formal_data")],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=360)
            log=got.stdout.decode("utf-8",errors="replace")
            require(got.returncode==0 and "FULL PROOF OK" in log,"Qualification error "+log[-700:]+got.stderr.decode("utf-8",errors="replace")[-300:])
            report=Path(log.splitlines()[0].strip())/"accepted.json"
            accepted=json.loads(report.read_bytes())
            require(accepted.get("qualified") and not accepted.get("overlays") and Path(accepted["project"])==job/"project"
                and Path(accepted["data"])==TARGET/"formal_data","Proof scope")
            save(proof,{"plan":digest(plan_path),"report":str(report),"hash":digest(report),"inventory":actual})
        print("Data verified",actual,digest(proof))
        return
    info=json.loads((job/"data-validation.json").read_bytes())
    require(info["plan"]==digest(plan_path) and info["hash"]==digest(Path(info["report"])),"Wrong data proof")
    if args.phase=="program":
        present={n for n,_ in walk(TARGET,True)}
        require(set(data)<=present<=set(plan["sha256"]),"Unexpected destination")
        for n in sorted(binaries,key=lambda name:(name=="Wingless.exe",name)):
            src=(job if n=="Wingless.pck" else HERE if n=="成品说明.md" else LIVE)/n
            put(src,TARGET/n,n,binaries[n],None,cache)
    result=verify(TARGET,plan["sha256"])
    locked_save(job/"installed.json",{"plan":digest(plan_path),"inventory":result,"data_validation":digest(job/"data-validation.json")})
    print("Independent Windows candidate verified",result,digest(job/"installed.json"))

if __name__=="__main__":
    main()
