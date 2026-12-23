"""Freeze, compile and verify a Windows overlay. No modification of any producer tree."""
import argparse,json,os,re,shutil,tempfile
from hashlib import sha256
from pathlib import Path
from common import W,T,BASE,LIVE,PIN,STAGE,PROFILE,pack,digest,heavy,require,save
from light import changes,execute,isolated,reuse,OWNERS
from prepare import receipt,BASE_DIRS

EDITOR=STAGE/"portable"
EXE=EDITOR/"Godot_v4.7.2-stable_win64_console.exe"
BASE_RECEIPT="dd6c41a7916d2d5313bad2e877ee4a09e283137f6b0e521c6bcdd0c42fc512a5"
CREDIT="来自个人汉化者AlbireoSaya 模型&工具:Deepseek v4.1 flash+ZCode"

def tools(builder):
    EDITOR.mkdir(exist_ok=True)
    for name,h in builder.BUILD_TOOLS.items():
        src=pack.RUN/"editor"/name
        dst=EDITOR/name
        if not dst.is_file():
            dst.parent.mkdir(exist_ok=True,parents=True)
            reuse(src,dst)
        require(digest(dst)==h,f"Unpinned tool {dst}")
    (EDITOR/"_sc_").touch()

def source_hashes(chosen):
    proj,side=changes(chosen)
    for n in proj:
        require(n=="project.godot" or Path(n).suffix.lower() in pack.TEXT_FILES|{".tscn",".tres",".uid",".png",".jpg",".jpeg",".webp",".svg",".import",".wav",".ogg",".mp3"}, f"Unplanned extension {n}")
    for n in side:
        require(n.split("/")[0] in BASE_DIRS, f"Bad sidecar path {n}")
    require(len({n.casefold() for n in proj})==len(proj) and len({n.casefold() for n in side})==len(side),"Case collision")
    return {"packages":chosen,"pck":PIN, "project":{n:digest(p) for n,p in proj.items()},
        "sidecars":{n:digest(p) for n,p in side.items()},
        "sources":{n:str(p) for n,p in side.items()}}

def inspect(project,pck,manifest):
    cfg,builder,_,_,reader=pack.recipe()
    old=reader.bundle(LIVE/"Wingless.pck",PIN)
    sha=digest(pck)
    new=reader.bundle(pck,sha)
    base=pack.pinned_json(BASE.parent/"baseline.json",BASE_RECEIPT)
    expected={**base["project"],**manifest["project"]}
    for key,h in expected.items():
        if key.startswith(".godot/"):
            continue
        require(digest(project/key)==h,f"Source changed during import {key}")
        if Path(key).suffix in pack.TEXT_FILES:
            require(key in new and sha256(new[key]).hexdigest()==h,f"Script/text missing or changed {key}")
    changeset={name for name in old.keys()|new.keys() if old.get(name)!=new.get(name)}
    cfg.PROFILE=PROFILE if "release" in manifest["packages"] else "Wingless/Formal-Windows-Player"
    settings=cfg.verify_config(builder,new["project.binary"])
    if cfg.PROFILE==PROFILE:
        require(CREDIT.encode("utf-8") in new["project.binary"],"Title credits missing")
    uid=".godot/uid_cache.bin"
    old_uids,new_uids=map(cfg.read_uids,(old[uid],new[uid]))
    require(all(new_uids.get(n)==h for n,h in old_uids.items()),"Baseline UID drift")
    allowed={"project.binary",uid}
    actual_added=set(new_uids)-set(old_uids)
    require(all(name.removeprefix("res://") in manifest["project"] for name in actual_added),"Unowned new UIDs")
    for key in manifest["project"]:
        suffix=Path(key).suffix.lower()
        if suffix in pack.TEXT_FILES:
            allowed.add(key)
        elif suffix in {".tscn",".tres"}:
            for bundle in (new,old):
                if bundle is new or key in bundle or key+".remap" in bundle:
                    converted=cfg.verify_resource(builder,bundle,key)["path"]
                    allowed.update([key,key+".remap",converted])
        elif suffix not in {".uid",".godot",".import"}:
            remap=key+".import"
            require(remap in new,f"Asset not imported {key}")
            allowed.add(remap)
            for bundle in (new,old):
                if remap in bundle:
                    products=re.findall(r'^path(?:\.\w+)?="res://([^"]+)"',bundle[remap].decode("utf-8"),re.M)
                    require(products and all(bundle.get(p) for p in products),f"Broken asset {key}")
                    allowed.update(products)
    if not manifest["packages"]:
        require(sha==PIN,"Non-identical baseline export")
        require(not changeset,f"Baseline differs in {sorted(changeset)[:12]}")
    else:
        require(not changeset-allowed,f"Unexplained PCK changes {sorted(changeset-allowed)[:15]}")
    return {"sha256":sha,"entries":len(new),"changed":sorted(changeset),
        "configuration":settings,"added_uids":sorted(actual_added),"parent_pck":PIN,
        "packed":{n:sha256(b).hexdigest() for n,b in new.items()}}

def seed(project,manifest,replay):
    """Restore generated metadata missing from text-only historical overlays."""
    cfg,builder,_,_,reader=pack.recipe()
    old=reader.bundle(LIVE/"Wingless.pck",PIN)
    uid=".godot/uid_cache.bin"
    (project/uid).write_bytes(old[uid])
    alphabet="abcdefghijklmnopqrstuvwxy012345678"
    for n,value in cfg.read_uids(old[uid]).items():
        key=n.removeprefix("res://")
        dst=project/(key+".uid")
        if not key.endswith(".gd") or dst.exists():
            continue
        token=""
        while value:
            value,digit=divmod(value,len(alphabet))
            token=alphabet[digit]+token
        dst.write_text("uid://"+token+"\n",encoding="utf-8",newline="\n")

def canonicalize(job,manifest,replay=None):
    # Text scenes have no unique_id properties. Fresh import assigns random node IDs.
    # Keep the known binary only for unchanged scenes or a replay of identical source hashes.
    from pck import write_pack
    cfg,builder,_,_,reader=pack.recipe()
    old=reader.bundle(LIVE/"Wingless.pck",PIN)
    fresh=job/"editor-output.pck"
    new=reader.bundle(fresh,digest(fresh))
    if replay:
        previous=json.loads((replay/"verified.json").read_bytes())
        require(digest(replay/"inputs.json")==previous["inputs"] and
                json.loads((replay/"inputs.json").read_bytes())==manifest,"Different frozen replay")
        prior=reader.bundle(replay/"Wingless.pck",previous["sha256"])
    replaced={}
    for key in (n.removesuffix(".remap") for n in new if n.endswith(".tscn.remap")):
        if key in manifest["project"]:
            if not replay:
                continue
            donor=prior
        else:
            require(digest(job/"project"/key)==digest(BASE/key),f"Not unchanged: {key}")
            donor=old
        source=cfg.verify_resource(builder,donor,key)["path"]
        target=cfg.verify_resource(builder,new,key)["path"]
        require(target==source,f"Remap changed {key}")
        if new[target]!=donor[source]:
            replaced[key]={"fresh":sha256(new[target]).hexdigest(),"pinned":sha256(donor[source]).hexdigest()}
            new[target]=donor[source]
    dest=job/"Wingless.pck"
    write_pack(fresh,new,dest)
    save(job/"scene-pins.json",{"editor_pack":digest(fresh),"scene_pins":replaced,"pck":digest(dest)})

def compile_project(job,manifest,replay=None):
    cfg,builder,_,_,reader=pack.recipe()
    base=pack.pinned_json(BASE.parent/"baseline.json",BASE_RECEIPT)
    project=job/"project"
    pck=job/"Wingless.pck"
    proj,_=changes(manifest["packages"])
    for n in sorted(set(base["project"])|set(proj)):
        dst=project/n
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(proj.get(n,BASE/n),dst)
    if replay:
        for n,h in json.loads((replay/"generated.json").read_bytes()).items():
            src=replay/"metadata"/n
            require(n.endswith((".import",".uid")) and ".." not in Path(n).parts and not Path(n).anchor and digest(src)==h,"Invalid metadata")
            require(not (project/n).exists() and (project/n).with_suffix("").is_file(),f"Stale import {n}")
            shutil.copyfile(src,project/n)
    seed(project,manifest,replay)
    env=isolated(job)
    tools(builder)
    for label,args in [
        ("import",["--editor","--import"]),
        ("check",["--check-only","--script","res://formal/player.gd"]),
        ("export",["--export-pack","Windows Desktop",str(job/"editor-output.pck")])]:
        execute(EXE,job,env,label,args,360)
    canonicalize(job,manifest,replay)
    res=inspect(project,pck,manifest)
    generated={}
    for path in project.rglob("*"):
        if path.suffix not in {".import",".uid"}:
            continue
        key=path.relative_to(project).as_posix()
        if key not in base["project"] and key not in proj and not key.startswith(".godot/"):
            dst=job/"metadata"/key
            dst.parent.mkdir(exist_ok=True,parents=True)
            shutil.copyfile(path,dst)
            generated[key]=digest(dst)
    save(job/"generated.json",generated)
    require(manifest==source_hashes(manifest["packages"]),"Overlay drift")
    res["inputs"]=digest(job/"inputs.json")
    res["metadata"]=digest(job/"generated.json")
    if replay:
        require(res["packed"]==json.loads((replay/"verified.json").read_bytes())["packed"],"Rebuild content drift")
    save(job/"verified.json",res)
    print("Verified",res["sha256"],res["entries"],len(res["changed"]),digest(job/"verified.json"))

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("revision")
    ap.add_argument("--packages",nargs="+",choices=OWNERS,default=[])
    ap.add_argument("--replay",type=Path)
    a=ap.parse_args()
    require(re.fullmatch("[a-z0-9-]+",a.revision),"Invalid revision")
    job=STAGE/a.revision
    receipt()
    manifest=source_hashes(a.packages)
    if a.replay:
        require(manifest==json.loads((a.replay/"inputs.json").read_bytes()),"Input differs from replay")
    job.mkdir()
    save(job/"inputs.json",manifest)
    with heavy():
        compile_project(job,manifest,a.replay)
