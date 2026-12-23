"""Private post-story experiment using the authorized combined05 and the unchanged real QA seat.
'prepare' and 'check' are offline. 'run' requires a separate fresh private-seat handoff.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import zipfile

HERE = Path(__file__).resolve().parent
F = HERE.parents[1]
R = F / "regression"
ROOT = next(p for p in HERE.parents if (p / "Galgame.md").is_file())
I = ROOT / "临时/Wingless-FullMotion-20261219/formal"
WORK = I / "bridge/scheduling"
SCRIPTS = WORK / "source01"
PACK = "20e6edbbb970b74e60f5fdf34c23008c4d426b724d9bd3a1a0bdf3ce9014a954"
DELTA = "276343df4c4663f11f873ec3cf06e9e4413f7db39a0b5094eabc3b689c16020b"
LIB = ROOT / "成品/我们没有翅膀 重制版/formal_data/image-library"
INDEX = "0f17c30a466145d3c605b738487e63d7b6fdb126287b94b7cda88bf4103d861d"
PINS = {
    R / "regress.py": "555c6c9151b8fc5ceceaa2471b12710032444e0d4a0b554b5fb43aaaafda7422",
    R / "combined.py": "712e476bc0df1a2bda8c8215b09faf52bff8a9488a7eecfab889e827d2d4b1fe",
    R / "isolate.py": "a341a65b869fec2ca3d7fc3e2f7517521b841ac1b8f164250369f8493661ea44",
    F / "metrics/seat.py": "38af6836a85d95f4fe63be8756d1265444a0aed0d1c646bbce2a08360a2829ae",
    I / "regression/r04-probe/regression.gd": "5fc77ea3d2de9d4a31a16e1cf5931b6368a70a0b27f46b4416a7c6c2ebbf6c1d",
    I / "regression/cutlive01/duet/result.json": "27161c402fb99f629e46b8c25e2b74628a6f0dec1f31e52b0d4c17f938a0fe22",
    I / "release/combined05/seals/actors.json": "508963997d5bcda8e6c9d264c44ad9a29b9b5d5ec5e0e0bc89a2e2f12b8db660",
    I / "release/combined05/seals/identity.json": "ae645ebf5a7bdc4fb1fd4b422748cd61abe5c203b6e7217a54d7e0a100920cd3",
    I / "actors/versions/r03.zip": "150906fc65cdd58e4db48acc322697270ce2c5d4de531b0bfa698a774744583f",
    F / "identity/project/motion/identity/source-OT.json": "1fbef07316b44f306ed72e556aca62cc3088436e1e3f9bdf7b6795bad5dab6bb",
    LIB / "index.json": INDEX,
}
PINS[HERE / "face.gdpart"] = "0087df7608d5df28e243e433c6934f48e6744ab4ed61f91b521c7582b6f16b26"
PINS[Path(__file__).resolve()] = sha256(Path(__file__).read_bytes()).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(str(reason))


def read(path):
    return json.loads(path.read_bytes())


def digest(raw):
    return sha256(raw).hexdigest()


def encode(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode() + b"\n"


def bootstrap():
    require(__debug__ and sys.dont_write_bytecode and ROOT.drive.upper() == "X:" and os.name == "nt", "use python -B on X:")
    require(WORK.resolve(strict=True) == WORK and WORK.is_relative_to(ROOT), WORK)
    cache = WORK / "temp"
    cache.mkdir(exist_ok=True)
    require(cache.resolve(strict=True) == cache, cache)
    for k in ("TMP", "TEMP", "TMPDIR", "APPDATA", "LOCALAPPDATA", "HOME", "XDG_CACHE_HOME", "USERPROFILE"):
        os.environ[k] = str(cache)
    for path, pin in PINS.items():
        require(path.is_relative_to(ROOT) and path.resolve(strict=True)==path and digest(path.read_bytes())==pin, path)
    sys.path.insert(0, str(R))
    import regress as base
    import combined
    require(base.SEAT == F / "metrics/seat.py" and base.ROOT == ROOT, "host mismatch")
    base.WORK = WORK
    base.PROBE = SCRIPTS / "regression.gd"
    base.ACTORS_QA = SCRIPTS / "actors_qa.gd"
    return base, combined


def sources():
    trace = read(I / "regression/cutlive01/duet/result.json")
    require(trace["ok"] and trace["all_ages"] and trace["case"] == "duet", "old proof")
    play = []
    for row in trace["timeline"]:
        actor = next(a for a in row["actors"] if a["character_id"] == "kaz")
        require(actor["id"] in ("portrait:kaz01a", "portrait:kaz01b") and actor["ready"], actor["id"])
        play.append([row["frame"], actor["id"].split(":")[1], actor["t"], actor["mouth"], actor["face"]["speech"]])
    require(len(play) == 27, "trace")
    pins = read(I / "release/combined05/seals/actors.json")["files"]
    old = read(I / "release/combined03/seals/actors.json")["files"]
    params = []
    with zipfile.ZipFile(I / "actors/versions/r03.zip") as f:
        for item in ("actors/slot.gd", "actors/drawing.gd", "faces/face.gd", "faces/eyes.gdshaderinc",
                     "faces/portrait.gdshader", "faces/speech.gdshaderinc"):
            key = "motion/" + item
            data = f.read("project/" + key)
            require(digest(data) == pins[key]["sha256"] == old[key]["sha256"], item)
            if "shader" in item:
                text = data.decode()
                require(not re.search(r"\b(TIME|SCREEN_UV|FRAGCOORD)\b", text), "varying external input")
                params.extend(re.findall(r"\buniform\s+\w+\s+(\w+)", text))
    require(len(set(params)) == len(params) == 41, "shader inputs")
    issued = {}
    index = read(LIB / "index.json")
    identity = read(F / "identity/project/motion/identity/source-OT.json")
    points = [("asu08d", "s01_02a.sob", 40580, 5265, "line-938"), ("kaz01b", "s01_02a.sob", 40940, 5267, "line-938"),
              ("kaz01a", "s01_02a.sob", 41348, 5269, "line-942"), ("asu02", "s01_04d.sob", 2092, 6758, "line-42")]
    for label, scene, site, use, step in points:
        rec = next(r for r in index["scenes"] if r["source"]=="OT" and r["scene"]==scene)
        catalog = LIB / rec["file"]
        require(catalog.resolve(strict=True) == catalog and catalog.is_relative_to(LIB) and
                digest(catalog.read_bytes()) == rec["sha256"], catalog)
        pairs = [(v, identity["views"][v[3]]) for v in identity["scenes"][scene] if v[:2] == [site,use]]
        require(len(pairs)==1, label)
        call, view = pairs[0]
        require(view[0]=="portrait:"+label and view[6]=="direct" and not view[11], "identity")
        request = dict(source="OT",scene=scene,site=site,use_id=use,role=call[2],asset_key=view[1])
        rows = [s for s in read(catalog)["selections"] if s["request"]==request]
        require(len(rows)==1 and rows[0]["status"]=="admitted_rendition"
                and rows[0]["gate_policy"]["kind"]=="exact_original_dispatch", request)
        rendition = rows[0]["rendition"]
        require(rendition["operation"]==("replace_rgba" if label=="kaz01a" else "file"), label)
        for part in rendition["parts"]:
            pin = part["sha256"]
            require(re.fullmatch(r"[a-f0-9]{64}",pin) and part["path"] == f"objects/{pin[:2]}/{pin}.png", "raster name")
            raster = LIB/part["path"]
            require(raster.resolve(strict=True)==raster and digest(raster.read_bytes())==pin, "raster drift")
        issued[label] = dict(request=request,size=view[2],step=step)
    script = b"extends RefCounted\n"
    for name, data in [("ISSUED",issued),("LIB_SHA",INDEX),("UNIFORMS",params),("REPLAY",play),("WAVE",[v[3:] for v in play])]:
        script += b"const " + name.encode() + b" := " + encode(data)
    script += (HERE/"face.gdpart").read_bytes()
    original = (I/"regression/r04-probe/regression.gd").read_bytes()
    old_path = b"/Wingless-FullMotion-20261219/formal/regression/"
    require(original.count(old_path)==1, "isolated trial folder")
    probe = original.replace(old_path,b"/Wingless-FullMotion-20261219/formal/bridge/scheduling/")
    # Tighten the launch guard to one task. Keep all original checks and the after-story handshake.
    tag = b"func _enter_tree()->void:\n"
    require(probe.count(tag)==1, "guard site")
    guard = (f'\tif scenario!="poses" or run_mode!="live" or OS.get_environment("STORY_PIN")!="{PACK}" '
             f'or OS.get_environment("STORY_ACTORS_QA")!="{digest(script)}":\n\t\tget_tree().quit(25)\n\t\treturn\n')
    return {"actors_qa.gd":script, "regression.gd":probe.replace(tag,tag+guard.encode())}


def fixed(base, combined, create):
    contents = sources()
    sys.path.insert(0, str(base.exact(I.parent/"gateway/parser")))
    from gdtoolkit.parser import parser
    parser._cache_dirpath = str(WORK/"temp")
    for name, data in contents.items():
        require(parser.parse(data.decode("utf8")).data=="start", name)
        require(not any(k in data for k in [b"save_png(",b"save_jpg(",b"request_age_mode(",b"load_resource_pack("]),name)
    pack, side = combined.candidate("combined05", PACK, "live", DELTA)
    receipt = {"version":"schedule/post-story-1","pck":PACK,"delta":DELTA,
               "inputs":{k.relative_to(ROOT).as_posix():v for k,v in PINS.items()},
               "scripts":{k:digest(v) for k,v in contents.items()}}
    contents["fixed.json"] = encode(receipt)
    if create:
        SCRIPTS.mkdir()
    base.exact(SCRIPTS, WORK)
    for name, data in contents.items():
        path = SCRIPTS / name
        if create:
            with path.open("xb") as f:
                f.write(data)
        require(base.exact(path, SCRIPTS).read_bytes()==data, "frozen script changed")
    original = base.audit()
    require(original["isolated"] and original["allowed_recalls"]==0, "trial scope")
    return pack,side,base.sha(SCRIPTS/"fixed.json"),original


def launch(base, signed, label, assets):
    pack, side, frozen, checks = assets
    require(signed==frozen and re.fullmatch("face[0-9]{2}",label), "trial pin/label")
    require(base.sha(base.ACTORS_QA)==read(SCRIPTS/"fixed.json")["scripts"]["actors_qa.gd"],"unsigned actors probe")
    out = WORK / base.leaf(label)
    out.mkdir()
    base.exact(out,WORK)
    pin = base.sha(base.ACTORS_QA)
    host = base.provision(out,pack,side,pin)
    files = {p.name:base.sha(base.exact(p,host)) for p in host.iterdir() if p.is_file()}
    require(files[base.PACK]==PACK and files["actors_qa.gd"]==pin and files["story_regression.gd"]==base.sha(base.PROBE),
            "host signature")
    info = dict(label=label,batch="routes",mode="live",version="combined05",pck=PACK,cases=["poses"],
                source_seal=frozen, actors_qa=pin, checks=checks,host_files=files)
    base.emit(out/"run.json",info)
    job = out/"poses"
    job.mkdir()
    env=base.seed(job,"poses","live",PACK)
    env["STORY_ACTORS_QA"]=pin
    base.emit(job/"launch.json",dict(case="poses",profile=str(job/"roaming"/base.USER),pck=PACK,mode="live",
              run=base.sha(out/"run.json"),probe=base.sha(host/"story_regression.gd")))
    loader=importlib.util.spec_from_file_location("story_seat",base.SEAT)
    seat=importlib.util.module_from_spec(loader)
    loader.loader.exec_module(seat)
    require(base.sha(base.SEAT)==checks["scripts"]["seat.py"] and base.sha(host/base.PACK)==PACK,"preflight")
    seat.run([host/"Wingless.exe","--audio-driver","Dummy","--log-file",job/"game.log"],host,env,job,timeout=190)
    require(base.sha(pack)==PACK and all(base.sha(host/k)==v for k,v in files.items()),"immutable host")
    base.emit(job/"verified.json",base.verify(job,"poses","live",PACK,pin))
    base.emit(out/"complete.json",dict(run=base.sha(out/"run.json"),cases={"poses":base.sha(job/"verified.json")}))
    base.load_verified(label)
    print("PASS",label,base.sha(out/"complete.json"))


def main():
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument("mode",choices=["prepare","check","run"])
    command.add_argument("--signed")
    command.add_argument("--label")
    command.add_argument("--scheduled",action="store_true")
    args = command.parse_args()
    base,combined = bootstrap()
    assets = fixed(base,combined,args.mode=="prepare")
    print("verified sources",assets[2],flush=True)
    if args.mode=="run":
        require(args.scheduled and args.label and args.signed, "requires explicit private seat")
        launch(base,args.signed,args.label,assets)


if __name__=="__main__":
    main()
