"""Only the nine-module integration without the performance candidate. Nothing here can be published."""
import argparse
import struct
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
    "bridge:r02:33622d007e93d24df924938eec98929fc241f6c9cdcabd0bae7e400353aaf61b",
    "identity:r01:ae645ebf5a7bdc4fb1fd4b422748cd61abe5c203b6e7217a54d7e0a100920cd3",
    "actors:r01:b614e6da1f2e25e2e8da40ac7a3c765874ed6fac5fca946c6d8ddae893aab21c",
    "events:r01:09aa5568b444c45a5b629483245c7d1440ef47138ed681ab3a372e0eac46a227",
    "voice:r01:263caeeaa923fb30a4dae25da4bbcd2952b87475544edd666f258e80bf7a4e0f"
])
LABEL = "combined01"
FORMAT = "wingless-motion-combined-diagnostic/1"
FOLDER = f.RUNS/LABEL
SIDE = "WinglessMotion.assets"
ASSET_PIN = "3a9cf73482dd035925eefa1fb6504c29e032d9e210d6709dc141e5a263b1f493"
QA = {"diagnostic":True,"publishable":False,"label":LABEL,"base":f.PIN,"modules":SPECS}
MARK = f.canonical(QA)


def voices(parts):
    tables = parts["motion/voice/curves.bin"]
    script = parts["motion/voice.gd"]
    constants = {k:json.loads(v) for k,v in re.findall(r"(?m)^const (\w+) := (.+)$",
                    parts["motion/voice/roster.gd"].decode())}
    magic, count, hz = struct.unpack_from("<8sII",tables)
    f.require(b'res://motion/voice/curves.bin' in script and magic==b"WNGVCE01" and
              count==constants["COUNT"] and hz==constants["HZ"] and len(tables)==constants["SIZE"]
              and f.sha(tables)==constants["SHA256"],"voice header")
    spans=[]
    last=b""
    for i in range(count):
        key, off, n, actor, flags = struct.unpack_from("<32sIHBB", tables, 32+40*i)
        f.require(key > last and n and actor < len(constants["ACTORS"]) and
                  0 < flags < 1 << len(constants["SOURCES"]), "voice row")
        spans.append((off,n))
        last=key
    cursor = 32+40*count
    for off,n in sorted(spans):
        f.require(off == cursor, "voice span")
        cursor += n
    f.require(cursor == len(tables), "voice extent")
    return {"records":count,"hz":hz,"bytes":cursor,"sha256":f.sha(tables),"path":"motion/voice/curves.bin"}


def graphics(parts, resources):
    idx = f.sha(parts["motion/resources/index.json"])
    contract = parts["motion/resources/contract.gd"]
    f.require(idx.encode() in contract and b"79992215" in contract, "resource contract")
    blocks=set()
    borrowed=0
    for key,(source,n,w,h,off) in resources["images"].items():
        if source==0:
            blocks.add((off,n,key))
        else:
            f.require(source==1 and not off and re.fullmatch("[a-f0-9]{64}",key), "external resource")
            path=f.GAME/"formal_data/image-library/objects"/key[:2]/(key+".png")
            f.require(f.facts(path)=={"sha256":key,"bytes":n}, "unchanged original image")
            borrowed+=1
    for row in resources["regions"].values():
        blocks.add(tuple(row[6:9]))
    with f.plain(f.I/"resources"/SIDE).open("rb") as stream:
        f.require(stream.read(40)==b"WMOTION1"+bytes.fromhex(idx), "graphics header")
        for off,n,pin in sorted(blocks):
            f.require(0<n<=8*1024*1024 and off==stream.tell() and f.sha(stream.read(n))==pin, "graphics span")
        f.require(not stream.read(1), "graphics tail")
    return {"images":len(resources["images"]), "regions":len(resources["regions"]),
            "blocks":len(blocks), "originals":borrowed, "index":idx}


def evidence(parts, base):
    bridge = parts["motion/bridge.gd"]
    f.require(b"static func title_ready(node: Node) -> bool:" in bridge and
              b"static func title_choices(" in bridge and b"ResourceLoader.exists(" in bridge, "bridge contract")
    f.require(not any(k.startswith(("motion/performance/","motion/performance.")) or
                      k in f.OWNERS["performance"] for k in parts), "unexpected performance overlay")
    for service in ("actors","events","title","resources","voice"):
        f.require("motion/"+service+".gd" in parts and ('"'+service+'"').encode() in bridge, service)
    api=parts["motion/asset_io.gd"]
    f.require(b"cached_motion_texture" not in base["formal/presentation_catalog.gd"] and
              b'has_method("cached_motion_texture")' in api and b"_upload(desc,decode(desc))" in api and
              b"_wingless_verified_raster_id" in base["formal/unified_picture_store.gd"] and
              b"_wingless_verified_raster_id" in parts["motion/events/hooks.gd"], "optional cache and event ID")
    resources = json.loads(parts["motion/resources/index.json"])
    ids=json.loads(parts["motion/identity/index.json"])
    profiles={key:json.loads(parts["motion/identity/profile-"+key+".json"]) for key in set(ids["actors"].values())}
    for pid,actor in ids["actors"].items():
        f.require(pid in profiles[actor], "identity: "+pid)
    for chapter in set(ids["chapters"].values()):
        f.require("motion/identity/"+chapter+".json" in parts,chapter)
    f.require(resources["regions"].keys() <= resources["sizes"].keys() <= ids["actors"].keys(), "resources")
    events=json.loads(parts["motion/events/index.json"])["items"]
    links=json.loads(parts["motion/events/links.json"])
    for group in ("story","gallery"):
        f.require(all(r["id"] in events for r in links[group].values()), "event "+group)
    literal = set()
    members = parts.keys() | base.keys()
    for k,raw in parts.items():
        if not k.endswith((".gd",".gdshader",".gdshaderinc")):
            continue
        paths=lambda data:set(s.decode() for s in re.findall(rb'["\x27]res://([^"\x27 ]+)["\x27]',data))
        for path in paths(raw) - paths(base.get(k,b"")) - members:
            if path.startswith("art/") and "%" not in path and path.endswith(".png"):
                literal.add("res://"+path)
            else:
                f.require(path in ("art/","art/routes/","art/actor/","art/actor/face/","art/routes/%s.png",
                                   "motion/assets/","motion/assets/%s.blob","motion/","motion/identity/",
                                   "motion/title/","motion/events/"), "unresolved literal: "+path)
    f.require(literal and literal <= resources["art"].keys(), "art alias")
    f.require(all(key in resources["images"] for key in resources["art"].values()), "art descriptors")
    return {"art_table":len(resources["art"]), "literal_art":sorted(literal),
            "voice_archive":voices(parts), "graphics_archive":graphics(parts,resources),
            "profiles":len(profiles), "portrait_ids":len(ids["actors"]), "event_items":len(events),
            "event_links":{k:len(links[k]) for k in ("gallery","story")},
            "performance":"settings02 unmodified, optional cache absent",
            "qa_marker_sha256":f.sha(MARK), "generator":f.digest(Path(__file__).resolve())}


def metadata(src, old, parts, seals):
    overlay, sides = {}, {}
    for spec in SPECS:
        name, tag, pin = a.signature(spec)
        blob = seals[name]
        obj = json.loads(blob)
        f.require(f.sha(blob)==pin and obj["version"]==tag, name)
        a.record(overlay,sides,name,obj,a.original())
    f.require(set(overlay)==set(parts) and len(parts)==139, "target set")
    f.require(set(sides)=={SIDE} and sides[SIDE]["sha256"]==ASSET_PIN and
              f.facts(f.ROOT/sides[SIDE]["source"])=={"bytes":79992215,"sha256":ASSET_PIN}, "sidecar")
    a.validate_links(parts, parts.keys() | old.keys())
    for k,b in parts.items():
        f.require(overlay[k]["sha256"]==f.sha(b) and overlay[k]["bytes"]==len(b), k)
    raw,refs = m.compose(src, old, parts|{m.MARKER:MARK}, testing=True)
    manifest = {**QA,"format":FORMAT,"index":f.INDEX,"checkpoint":a.CHECKSUM,"guide":None,
            "pck":f.sha(raw),"bytes":len(raw),"refs":refs,"members":len(old.keys()|parts.keys())+1,
            "controls":{f.PACK:{"bytes":len(raw),"sha256":f.sha(raw)}},
            "sidecars":sides,"overlay":overlay,"diagnostic_marker":m.MARKER,**evidence(parts,old)}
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
