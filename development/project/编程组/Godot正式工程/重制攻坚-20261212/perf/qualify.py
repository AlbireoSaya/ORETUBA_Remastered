"""Run the full original Godot validators against an assembled Windows tree.
All writes go under T/perf; script signatures are checked, never blindly rewritten.
"""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, tempfile, _winapi
from pathlib import Path
HERE=Path(__file__).resolve().parent
G=HERE.parent.parent
ROOT=G.parents[3] if len(G.parents)>3 else HERE
LIVE=ROOT/"成品/我们没有翅膀_Godot试玩"
T=ROOT/"临时/翼重制攻坚-20261212"
EDITOR=G/"六源统合/Godot/Godot_v4.7.2-stable_win64.exe"

def digest(path):
    with path.open("rb") as src:
        return hashlib.file_digest(src,"sha256").hexdigest()

def require(ok, message):
    if not ok:
        raise RuntimeError(message)

def save(path,data):
    with path.open("x",encoding="utf-8",newline="\n") as f:
        json.dump(data,f,ensure_ascii=False,sort_keys=True,indent=2)
        f.write("\n")

def isolated(root):
    env=os.environ.copy()
    for key,dirname in {"APPDATA":"roaming","LOCALAPPDATA":"local","TEMP":"temp","TMP":"temp","USERPROFILE":"home"}.items():
        folder=root/dirname
        folder.mkdir(exist_ok=True,parents=True)
        env[key]=str(folder)
    env["WINGLESS_FORMAL_TEST_PROFILE"]=env["APPDATA"]
    return env

def reuse(src,dst):
    try:
        os.link(src,dst)
    except OSError as err:
        if err.winerror not in {17,1142}:
            raise
        shutil.copyfile(src,dst)


def leaves(s,name):
    text=re.search(r"const "+name+r" := \[(.*?)\]",s,re.S)[1]
    return re.findall(r'"([^"]+)"',text)

def pins(project):
    report={}
    for script,key,lists in [
        ("main_opening_stage_witness.gd","SOURCE_VALIDATORS_SHA256",["VALIDATORS","VALIDATOR_RESOURCES"]),
        ("presentation_optional_inputs.gd","SOURCE_CODE_SHA256",["CODE_SCRIPTS","CODE_RESOURCES"]),
        ("ot_approx_scene_catalog.gd","A1_RAW_SHA256",["VALIDATORS","A1_EXTRA"]),
        ("session_cue_catalog.gd","A1_RAW_SHA256",["VALIDATORS","A1_EXTRA"])
    ]:
        path=project/"formal"/script
        s=path.read_text(encoding="utf-8")
        code={}
        for name in lists:
            for leaf in leaves(s,name):
                n=leaf.removeprefix("res://") if leaf.startswith("res://") else "formal/"+leaf
                p=project/n
                require(not Path(str(p)+".remap").exists() and not Path(str(p)+"c").exists(),n+" remapped")
                require(n not in code,"duplicate validator "+n)
                code[n]=digest(p)
        actual=hashlib.sha256("\n".join(code.values()).encode("ascii")).hexdigest()
        expected=re.search(r'const '+key+r' := "([0-9a-f]{64})"',s)[1]
        report[script]={"consumer":digest(path),"files":code,"actual":actual,"expected":expected}
    # Locate every validator-based source fast path in the assembled project,
    # including directories newly introduced by future overlays.
    markers=re.compile(r'const EXPORTED_\w*SHA256|const SOURCE_(?:CODE|VALIDATORS)_SHA|_validators_match\(|validator_hashes\(|\.source_code\.sha|\.validators\b|\.validator_hash\b')
    seen={p.relative_to(project).as_posix() for p in project.rglob("*.gd")
        if ".godot" not in p.parts and markers.search(p.read_text(encoding="utf-8"))}
    expected={"formal/"+n for n in report}
    require(seen==expected, "Review new or missing source witnesses: "+str(seen^expected))
    return report

def mount(data,deltas,out):
    changes={}
    for overlay in deltas:
        base=overlay/"formal_data"
        if not base.exists() and overlay.name=="formal_data": base=overlay
        require(base.is_dir(),f"Expected formal_data in {overlay}")
        for p in base.rglob("*"):
            require(not p.is_junction() and not p.is_symlink(),"Unexpected overlay link")
            if p.is_file():
                name=p.relative_to(base).as_posix()
                require(name not in changes,"Duplicate overlay "+name)
                changes[name]=p
    if not changes:return data
    dest=out/"formal_data"
    def merge(folder,relative):
        folder.mkdir()
        src=data/relative
        entries={p.name for p in src.iterdir()} if src.is_dir() else set()
        entries.update(n[len(relative):].split("/")[0] for n in changes if n.startswith(relative))
        for name in entries:
            key=relative+name
            if key in changes:
                reuse(changes[key],folder/name)
            elif any(n.startswith(key+"/") for n in changes):
                merge(folder/name,key+"/")
            elif (src/name).is_dir():
                _winapi.CreateJunction(str((src/name).resolve()),str(folder/name))
            else:reuse(src/name,folder/name)
    merge(dest,"")
    return dest

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("--project",type=Path,required=True)
    a.add_argument("--data",type=Path,default=LIVE/"formal_data")
    a.add_argument("--overlay",action="append",type=Path,default=[])
    a.add_argument("--check-only",action="store_true",help="Quick source comparison only")
    a.add_argument("--engine",type=Path,default=EDITOR,help="Godot editor executable, version 4.7.2")
    a.add_argument("--evidence",type=Path,default=T/"perf",help="Destination parent for new proof-* evidence")
    args=a.parse_args()
    project=args.project.resolve()
    dest=args.evidence.resolve()
    dest.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix="proof-",dir=dest))
    print(out,flush=True)
    before=pins(project)
    save(out/"pins.json",before)
    for script,proof in before.items():
        print(script,len(proof["files"]),proof["actual"])
    if not args.check_only:
        try:
            data=mount(args.data.resolve(),[p.resolve() for p in args.overlay],out)
            cmd=[str(args.engine.resolve()),"--headless","--audio-driver","Dummy","--path",str(project),
                "--log-file",str(out/"test.log"),"--script",str(HERE/"qualify.gd"),"--",str(data),str(out)]
            result=subprocess.run(cmd,cwd=out,env=isolated(out),timeout=240,stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
            (out/"console.log").write_bytes(result.stdout)
            text=result.stdout.decode("utf-8",errors="replace")
            print(text[-1200:])
            require(not result.returncode and "ERROR:" not in text and "FAILED:" not in text,"Godot validation failed")
            proof=json.loads((out/"qualified.json").read_bytes())
            require(not proof["errors"] and proof["index"]["scenes"]==383 and proof["index"]["inputs"]==385
                and sum(proof["optional_scenes"].values())==34 and proof["stage_inputs"]==199
                and proof["optional_inputs"]==19 and len(proof["fields"])==19
                and proof["cues"]["matches"]==proof["cues"]["scenes"]==419 and proof["cues"]["inputs"]==29
                and proof["cues"]["plans"]==[[21,21],[12,12],[1,1]], "Incomplete proof")
            require(pins(project)==before,"Validator changed during execution")
            source={k.removeprefix("formal/"):v for k,v in before["ot_approx_scene_catalog.gd"]["files"].items()}
            require(source==proof["index"]["validators"],"Mismatch between runtime and files")
        finally:
            merged=out/"formal_data"
            if merged.exists():
                require(merged.resolve().parent==out.resolve() and not merged.is_junction(),"Invalid temporary data root")
                shutil.rmtree(merged)
    require(all(v["actual"]==v["expected"] for v in before.values()),"Source pin drift. Inspect pins.json before requalification")
    save(out/"accepted.json",{"project":str(project),"data":str(args.data.resolve()),"overlays":[str(p.resolve()) for p in args.overlay],
        "pins":digest(out/"pins.json"),"qualified":None if args.check_only else digest(out/"qualified.json"),
        "scripts":{p:digest(HERE/p) for p in ("qualify.py","qualify.gd")}})
    print("SOURCE PIN CHECK ONLY" if args.check_only else "FULL PROOF OK")
if __name__=="__main__":main()
