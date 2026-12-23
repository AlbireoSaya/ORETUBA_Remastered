"""Only the five-module title/preferences integration. Nothing here can be published."""
import argparse
import json
import re
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import assembly as a
import foundation as f
import motion_pack as m

SPECS = sorted([
    "endings:r01:32be88eb10fe57988c53b246b66449b9391fd216dc851d4d4324370ace5c8902",
    "options:r02:198d61b1515615665fd01b1af92a1eff64c2cb65ec3c6d5ff76e240492d28ba5",
    "resources:r01:f86057175848b98ffcaa3ad97c33c1d199b8fccfd5cecd833636ebd25b29d107",
    "title:r01:e81d59ba768b0c5547bc12cebcedc6106f988b445eb356a8f26f2fd9fb25e896",
    "bridge:r01:6c7b182f872e1cf7498744704eea3f65c47d3aa7bedee5e7914334285443cbc4"
])
LABEL = "interface01"
FORMAT = "wingless-motion-interface-diagnostic/1"
FOLDER = f.RUNS/LABEL
SIDE = "WinglessMotion.assets"
ASSET_PIN = "3a9cf73482dd035925eefa1fb6504c29e032d9e210d6709dc141e5a263b1f493"
QA = {"diagnostic":True,"publishable":False,"label":LABEL,"base":f.PIN,"modules":SPECS}
MARK = f.canonical(QA)


def evidence(parts):
    bridge = parts["motion/bridge.gd"]
    f.require(b"static func title_ready(node: Node) -> bool:" in bridge and
              b"static func title_choices(" in bridge and b"ResourceLoader.exists(" in bridge, "bridge contract")
    for mod in ("actors","events","voice","identity","performance"):
        f.require(not any(k.startswith(("motion/"+mod+"/","motion/"+mod+".")) for k in parts), mod)
    resources = json.loads(parts["motion/resources/index.json"])
    literal = set()
    for k,b in parts.items():
        if k.startswith("motion/title") and k.endswith((".gd",".json")):
            literal.update(s.decode() for s in re.findall(rb'res://art/[A-Za-z0-9_/]+\.png',b))
    f.require(literal and literal <= resources["art"].keys(), "title art")
    f.require(all(key in resources["images"] for key in resources["art"].values()), "art descriptors")
    return {"art_table":len(resources["art"]), "literal_art":sorted(literal),
            "qa_marker_sha256":f.sha(MARK), "generator":f.digest(Path(__file__).resolve())}


def metadata(src, old, parts, seals):
    overlay, sides = {}, {}
    for spec in SPECS:
        name, tag, pin = a.signature(spec)
        blob = seals[name]
        obj = json.loads(blob)
        f.require(f.sha(blob)==pin and obj["version"]==tag, name)
        a.record(overlay,sides,name,obj,a.original())
    f.require(set(overlay)==set(parts) and len(parts)==48, "target set")
    f.require(set(sides)=={SIDE} and sides[SIDE]["sha256"]==ASSET_PIN and
              f.facts(f.ROOT/sides[SIDE]["source"])=={"bytes":79992215,"sha256":ASSET_PIN}, "sidecar")
    a.validate_links(parts, parts.keys() | old.keys())
    for k,b in parts.items():
        f.require(overlay[k]["sha256"]==f.sha(b) and overlay[k]["bytes"]==len(b), k)
    raw,refs = m.compose(src, old, parts|{m.MARKER:MARK}, testing=True)
    manifest = {**QA,"format":FORMAT,"index":f.INDEX,"checkpoint":a.CHECKSUM,"guide":None,
            "pck":f.sha(raw),"bytes":len(raw),"refs":refs,"members":len(old.keys()|parts.keys())+1,
            "controls":{f.PACK:{"bytes":len(raw),"sha256":f.sha(raw)}},
            "sidecars":sides,"overlay":overlay,"diagnostic_marker":m.MARKER,**evidence(parts)}
    return raw, f.canonical(manifest)


def build():
    f.require(not FOLDER.exists(),"frozen label")
    src,old=m.snapshot()
    obj,files,seals=a.recipe(LABEL,SPECS,None)
    combined=m.pk.parse(files[f.PACK])
    raw,meta=metadata(src,old,{k:combined[k] for k in obj["overlay"]},seals)
    FOLDER.mkdir()
    saved=f.subdirectory(FOLDER,"seals")
    for name,b in seals.items():
        f.emit(saved/(name+".json"),b)
    f.emit(FOLDER/f.PACK,raw)
    f.emit(FOLDER/"delta.json",meta)
    return f.sha(meta)


def check(pin):
    delta=f.pinned(FOLDER/"delta.json",pin)
    content=json.loads(delta)
    raw=f.pinned(FOLDER/f.PACK,content["pck"],shared=True)
    combined=m.pk.parse(raw)
    src,old=m.snapshot()
    seals={k.stem:k.read_bytes() for k in (FOLDER/"seals").iterdir()}
    f.require(set(seals)=={a.signature(s)[0] for s in SPECS}, "seal names")
    f.require(m.MARKER in combined and combined[m.MARKER]==MARK,"not-for-release marker")
    expected,meta=metadata(src,old,{k:combined[k] for k in content["overlay"]},seals)
    f.require(delta==meta and raw==expected, "not reproducible")
    print(LABEL,pin,f.sha(raw),len(raw),content["members"],content["refs"],content["art_table"])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    option=parser.add_mutually_exclusive_group(required=True)
    option.add_argument("--build",action="store_true")
    option.add_argument("--check",metavar="DELTA_SHA")
    args=parser.parse_args()
    check(build() if args.build else args.check)
