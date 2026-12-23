"""Compose a disposable project from A1 source overlays. Headless only."""
import argparse, os, re, shutil, subprocess, sys, tempfile, _winapi
from contextlib import nullcontext
from common import BASE, W, G, T, LIVE, PROFILE, require, save, digest, heavy, pack

EDITOR=G/"六源统合/Godot/Godot_v4.7.2-stable_win64.exe"
OWNERS=("core","perf","flow","finale","system","runtime","script","chapters","release")
OLD="Wingless/Formal-Windows-Player"

def changes(names):
    proj,side={},{}
    for name in names:
        require(name in OWNERS, "Invalid package")
        for root,items in [(W/name/"project",proj),(W/name/"sidecars",side),(T/name/"sidecars",side)]:
            if not root.exists():
                continue
            for path in root.rglob("*"):
                require(not path.is_symlink() and not path.is_junction(),f"Link forbidden in overlay {path}")
                if path.is_dir():
                    continue
                key=path.relative_to(root).as_posix()
                require(key not in items, f"Duplicate owner {key}")
                require(not key.startswith(".godot/"), f"Unexpected cache {key}")
                items[key]=path
    return proj,side

def reuse(src,dst):
    try:
        os.link(src,dst)
    except OSError as e:
        if e.winerror not in {17,1142}:
            raise
        shutil.copyfile(src,dst)

def project(dest,delta,reimport):
    files={p.relative_to(BASE).as_posix():p for p in BASE.rglob("*") if p.is_file()}
    files.update(delta)
    for n,src in files.items():
        out=dest/n
        out.parent.mkdir(exist_ok=True,parents=True)
        if n=="project.godot":
            text=src.read_text("utf-8").replace(OLD,PROFILE)
            require(f'config/custom_user_dir_name="{PROFILE}"' in text, "Unexpected profile")
            out.write_text(text,encoding="utf-8",newline="\n")
        elif not reimport and n not in delta and (n.startswith(".godot/imported/") or src.suffix in {".dll",".ttf",".png",".wav",".ogg",".json"}):
            reuse(src,out)
        else:
            shutil.copyfile(src,out)

def external(dest,delta):
    # Directory junctions are restricted to untouched, read-only distribution data.
    folders={"formal_data","prelude-source","np-media","licenses"}
    require(all(n.split("/")[0] in folders for n in delta),"Bad sidecar root")
    def attach(n):
        src=LIVE/n
        dst=dest/n
        if n in delta:
            reuse(delta[n],dst)
        elif any(k.startswith(n+"/") for k in delta):
            dst.mkdir()
            entries={k[len(n)+1:].split("/")[0] for k in delta if k.startswith(n+"/")}
            if src.is_dir():
                entries.update(p.name for p in src.iterdir())
            for child in entries:
                attach(n+"/"+child)
        elif src.is_dir():
            _winapi.CreateJunction(str(src),str(dst))
        else:
            reuse(src,dst)
    for root in folders:
        attach(root)

def isolated(root):
    env=os.environ.copy()
    for key,dirname in {"APPDATA":"roaming","LOCALAPPDATA":"local","TEMP":"temp","TMP":"temp","USERPROFILE":"home"}.items():
        folder=root/dirname
        folder.mkdir(exist_ok=True,parents=True)
        env[key]=str(folder)
    env["WINGLESS_FORMAL_TEST_PROFILE"]=env["APPDATA"]
    return env

def execute(engine,folder,env,label,args,timeout):
    cmd=[str(engine),"--headless","--audio-driver","Dummy","--path",str(folder/"project"),
        "--log-file",str(folder/(label+".log")),*args]
    result=subprocess.run(cmd,env=env,cwd=folder,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
        timeout=timeout,creationflags=subprocess.CREATE_NO_WINDOW)
    stream=folder/(label+"-console.log")
    stream.write_bytes(result.stdout)
    log=result.stdout.decode("utf-8",errors="replace")
    print(log[-2200:])
    if result.returncode!=0 or re.search(r"(SCRIPT ERROR|ERROR):",log):
        raise RuntimeError(f"{label} failed ({result.returncode}) {stream}")

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("owner",choices=OWNERS)
    ap.add_argument("--with",dest="packages",nargs="+",choices=OWNERS,default=[])
    ap.add_argument("--base-only",action="store_true")
    ap.add_argument("--import",dest="reimport",action="store_true")
    ap.add_argument("--timeout",type=int,default=120)
    mode=ap.add_mutually_exclusive_group()
    mode.add_argument("--check",default=None)
    mode.add_argument("--script")
    mode.add_argument("--frames",type=int)
    args=sys.argv[1:]
    i=args.index("--") if "--" in args else len(args)
    a=ap.parse_args(args[:i])
    names=list(dict.fromkeys(([] if a.base_only else [a.owner])+a.packages))
    if "perf" in names and "chapters" not in names:
        names.append("chapters")
    proj,side=changes(names)
    parent=T/a.owner/"light"
    parent.mkdir(exist_ok=True,parents=True)
    folder=parent/tempfile.mkdtemp(prefix="test-",dir=parent)
    print(folder,flush=True)
    env=isolated(folder)
    save(folder/"inputs.json",{"packages":names,"args":args,"project":{n:digest(p) for n,p in proj.items()},
        "sidecars":{n:digest(p) for n,p in side.items()}})
    try:
        project(folder/"project",proj,a.reimport)
        if a.script or a.frames:
            external(folder,side)
        with heavy() if a.reimport else nullcontext():
            if a.reimport:
                execute(EDITOR,folder,env,"import",["--editor","--import"],300)
            if a.script:
                run=["--script",a.script if a.script.startswith("res://") else os.path.abspath(a.script)]
            elif a.frames is not None:
                require(a.frames>0,"frames must be positive")
                run=["--quit-after",str(a.frames)]
            else:
                run=["--check-only","--script","res://"+(a.check or "formal/player.gd").removeprefix("res://")]
            execute(EDITOR,folder,env,"test",run+args[i:],a.timeout)
    finally:
        require(folder.resolve().parent==parent.resolve() and not folder.is_junction(),"Invalid cleanup path")
        for n in ("project","formal_data","prelude-source","np-media","licenses"):
            p=folder/n
            if p.is_junction():
                p.rmdir()
            elif p.exists():
                shutil.rmtree(p)
if __name__=="__main__":
    main()

