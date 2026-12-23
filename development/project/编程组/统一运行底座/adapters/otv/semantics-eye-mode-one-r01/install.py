"""Install the small Mode 1 dispatch hooks onto the ordinary prepared frontend."""
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[6]
ARCHIVE = ROOT / "工程/我们没有翅膀PSV/解密/PCSG00299/media/SystemData.cpk"
ATLAS = {
    0:(67,"ec1_bg.png","f7814b1f2655e68ee0f6252f3d1aa7d22fbf33f6b33b8f350f43d794fd4dea41"),
    1:(68,"ec2_bg.png","e92ac315038c88a4ee9a34f7bb98a2633939bde7a170fa12c48eb818308dd3fe"),
    6:(73,"ec6_bg.png","126ca39de97699acd8f85ce9bc92950156a2ba1561e555fee870fced30521a91"),
}

def prepare_assets(runtime_dir):
    """Bind verified SystemData atlases inside the ordinary per-run image cache."""
    sys.path.insert(0,str(ROOT/"工具/pylibs"))
    try:
        import cricodecs
    finally:
        sys.path.pop(0)
    cpk = cricodecs.load(ARCHIVE.read_bytes())
    by_key = {entry.id:entry for entry in cpk.file_infos()}
    dest = Path(runtime_dir) / "resource-task/cache/resources/assets/otv/images/eyecatch"
    dest.mkdir(parents=True,exist_ok=True)
    assets = []
    for selector,(key,name,expected) in ATLAS.items():
        entry = by_key[key]
        if entry.filename != name:
            raise ValueError(f"Changed OTV SystemData id {key}")
        path = dest/name
        copied = 0
        if path.exists():
            blob = path.read_bytes()
        else:
            blob = cpk.file_bytes(entry.toc_index)
            copied = len(blob)
        if hashlib.sha256(blob).hexdigest() != expected:
            raise ValueError(f"Unexpected OTV atlas bytes for {name}")
        if copied:
            with path.open("xb") as stream:
                stream.write(blob)
        assets.append(dict(selector=selector,resource_id=key,path=str(path),sha256=expected,new_bytes=copied))
    return assets

def install(frontend):
    if "function OtvEyeFile(t)" not in frontend or "function OtvVisual2915F32(" not in frontend:
        raise ValueError("Mode 1 requires the ordinary r02 eye binding and reviewed float helper")
    def put(anchor,addition):
        nonlocal frontend
        if frontend.count(anchor)!=1:
            raise ValueError("Missing or ambiguous Mode 1 insertion point: " + anchor)
        frontend = frontend.replace(anchor,anchor+"\n\t"+addition)
    put("function otvEyeCatch(t)\n{","if(OtvModeOneStart(t)) return;")
    put("function otvEyeCatchEnd(t)\n{","if(OtvModeOneClose(t)) return;")
    put("function otvDrawEyeTo(layer)\n{","if(OTV_MODE_ONE !== null) { OtvModeOneDraw(layer); return; }")
    put("function otvEyeTick()\n{","if(OTV_MODE_ONE !== null) { OtvModeOneTick(); return; }")
    put('if(ty == "TimeWait")\n\t{',"if(OtvModeOneTimeWait(t)) return;")
    put('function otvWaitTick()\n{\n\tvar w = OTV_WAIT;\n\tif(w === null) { OTV_STATE = "running"; return; }',"if(OtvModeOneWaitTick(w)) return;")
    put("function otvCancelAll(reason)\n{","OtvModeOneReset();")
    put("function otvPrepareSceneSwitch()\n{","OtvModeOneReset();")
    atlas = ",".join(f'"{selector}"=>"{entry[1]}"' for selector,entry in ATLAS.items())
    return f"var OTV_MODE_ONE_ATLAS_FILES = %[{atlas}];\n" + (HERE/"eye_mode_one.tjs").read_text("utf8") + "\n" + frontend
