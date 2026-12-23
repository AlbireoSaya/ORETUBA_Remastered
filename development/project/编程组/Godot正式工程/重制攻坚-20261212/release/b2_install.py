"""Materialize an approved export without any write access to RC01 or linked data."""
import argparse, json, shutil, sys, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from b2_build import RC01, PIN1, NEW, PROFILE2, OWNERS, W, HERE, job_for, read, previous, require, save, digest, qualify
from prepare import stream_copy, plain, walk, BASE_DIRS
from candidate import verify, locked_save
from light import EDITOR
from common import heavy

CMD = "从RC01导入个人进度.cmd"
DOC = "成品说明.md"

def plan(job):
    base=previous("install-plan.json")["sha256"]
    inputs=read(job/"inputs.json")
    stats=read(job/"verified.json")
    require(stats["sha256"]==digest(job/"Wingless.pck") and stats["inputs"]==digest(job/"inputs.json")
        and stats["metadata"]==digest(job/"generated.json") and inputs["packages"]==OWNERS
        and stats["configuration"]["application/config/custom_user_dir_name"]==PROFILE2,"Not an approved B2 export")
    require(read(job/"asset-audit.json")["sha256"]==stats["sha256"],"Missing asset report")
    own=read(job/"owner-paths.json")
    require(set(own)==set(OWNERS) and all(not o["drift"] for o in own.values()),"Unpinned source")
    for group in ("project","sidecars"):
        require(sorted(k for o in own.values() for k in o[group])==sorted(inputs[group]),"Wrong ownership")
        for n,h in inputs[group].items():
            require(digest(job/"frozen"/group/n)==h,"Changed producer material "+n)
    require(set(base)=={n for n,_ in walk(RC01)} and digest(RC01/"Wingless.pck")==PIN1,"Unexpected RC01")
    diff={n:job/"frozen/sidecars"/n for n,h in inputs["sidecars"].items() if base.get(n)!=h}
    require(all(n.split("/")[0] in BASE_DIRS and not set(n.split("/"))&{"","..","."} and "\\" not in n and ":" not in n for n in diff),"Unexpected sidecar namespace")
    diff.update({"Wingless.pck":job/"Wingless.pck",DOC:HERE/"成品说明-RC02.md",CMD:HERE/CMD})
    hashes={**base,**{n:digest(path) for n,path in diff.items()}}
    require(len({n.casefold() for n in hashes})==len(hashes),"Case-colliding assets")
    locked_save(job/"install-plan.json",{"target":str(NEW),"sha256":hashes,"delta":sorted(diff),
        "verification":digest(job/"verified.json"),"parent":PIN1,"actual_sources":digest(job/"actual-sources.json")})
    return hashes,diff

def install(job):
    from b2_seal import compare
    require(compare(job)==read(job/"source-verification.json"),"Release inputs changed after source audit")
    bindings=read(job/"owner-receipts.json")
    from common import ROOT
    require(set(bindings)=={"reader","system","flow","finale","audio","type","script"}
            and all(digest(ROOT/entry["path"])==entry["sha256"] for entry in bindings.values()),"Owner receipts changed")
    hashes,diff=plan(job)
    require(NEW.resolve()==NEW and not NEW.exists(),"Use a new destination")
    require(shutil.disk_usage(NEW.parent).free>14_000_000_000,"Need 14GB free for a separate copy")
    NEW.mkdir()
    plain(NEW,True)
    def copy(n):
        src=diff.get(n,RC01/n)
        dst=NEW/n
        require(stream_copy(src,dst)==hashes[n],"Wrong source "+n)
        plain(dst,unique=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        for _ in pool.map(copy, sorted(hashes.keys()-{"Wingless.exe"}),buffersize=24):pass
    qualify(job,NEW)
    proof=list((job/"qualification").glob("*/accepted.json"))
    proof=[p for p in proof if read(p)["data"]==str(NEW/"formal_data")]
    require(len(proof)==1 and not read(proof[0])["overlays"] and read(proof[0])["qualified"],"Missing full qualification")
    verify(NEW,{n:h for n,h in hashes.items() if n!="Wingless.exe"})
    copy("Wingless.exe")
    require(digest(NEW/"Wingless.exe")==hashes["Wingless.exe"],"Launcher drift")
    result=verify(NEW,hashes,False)
    save(job/"installed.json",{"inventory":result,"plan":digest(job/"install-plan.json"),"data_validation":digest(proof[0]),
        "proof":str(proof[0]),"delta_bytes":sum(f.stat().st_size for f in diff.values()),"unique_files":True})
    print("Installed",result,digest(job/"installed.json"),flush=True)

def archive(job):
    # Use the original packer in an isolated folder with RC02 documentation.
    area=job/"source-tools"
    area.mkdir()
    for filename in ("source_pack.py","restore_source.py"):
        shutil.copyfile(HERE/filename,area/filename)
    with (area/"源码留存.md").open("x",encoding="utf-8",newline="\n") as f:
        f.write((HERE/"源码留存.md").read_text("utf-8").replace("Wingless-source.pyz","Wingless-source-RC02.pyz")
                .replace("Wingless-20261212","Wingless-20261212-RC02"))
    dest=HERE/"Wingless-source-RC02.pyz"
    def run(*cmd):
        subprocess.run([sys.executable,"-B","-X","utf8",*map(str,cmd)],timeout=540,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
    with heavy():
        run(area/"source_pack.py","--project",job/"project","--game",NEW,"--godot",EDITOR,
            "--output",dest,"--frozen-sources",job/"actual-sources.json",
            "--extra-tool",W/"perf/qualify.py","--extra-tool",W/"perf/qualify.gd")
        run(dest,"restore",job/"restored")
        run(dest,"verify",job/"restored","--game",NEW)
        run(dest,"check",job/"restored","--godot",EDITOR)
        run(dest,"smoke",job/"restored","--godot",EDITOR,"--game",NEW)
    save(job/"source-proof.json",{"sha256":digest(dest),"source":digest(job/"actual-sources.json"),"install":digest(job/"installed.json"),
        "checks":["restore","verify","check","smoke"],"godot":digest(EDITOR)})

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision")
    parser.add_argument("phase",choices=["plan","install","verify","archive"])
    a=parser.parse_args()
    job=job_for(a.revision)
    if a.phase=="plan":
        hashes,diff=plan(job)
        print(len(hashes),"files, changed",sorted(diff))
    elif a.phase=="install":
        install(job)
    else:
        require(read(job/"installed.json")["plan"]==digest(job/"install-plan.json"),"Unexpected delivery plan")
        if a.phase=="archive":
            archive(job)
        else:
            proof=verify(NEW,plan(job)[0])
            require(proof==read(job/"installed.json")["inventory"],"Installed inventory changed")
            print("Verified",proof)

if __name__=="__main__":
    main()

