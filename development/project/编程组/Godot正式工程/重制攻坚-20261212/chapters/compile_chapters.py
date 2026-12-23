"""Authenticate the dated OT chapter references, compose the tiny restore overlay."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[5]
TEMP = ROOT / "临时/翼重制攻坚-20261212"
LIVE = ROOT / "成品/我们没有翅膀_Godot试玩/formal_data"
R17 = ROOT / "临时/OT全篇正式集成-r17"
STAGE = HERE.parents[1] / "r17.组装中/formal_data"
PROG = LIVE / "presentation-ot-source-visual-program-v1.json"
BANK = LIVE / "chapter-entry/chapter-entry-r01.bin"
INVENTORY = TEMP / "runtime/缺件首轮.tsv"
DATA = HERE / "sidecars/formal_data/chapter-entry/pictures"
OUTPUT = HERE / "project/formal/chapter_picture_recipes.gd"
ORIGINS = {
    PROG: "7bd4981b1fd952355b88da18082896ec9ce41e63d225d1953f1bb76df5892060",
    BANK: "47ab5505141319e90068d30f3a3b466a5c14db399a4731953163e621e33ae367",
    INVENTORY: "571a2a9c27fb9d062f749a49721abc1a5cfc644c6cdf112036301bbc5959c434",
    R17 / "media-plan-r01.json": "23c259ed5fde75bb9d3921a60317cf4c659522864ce74adf9d1ba269921392b9",
    R17 / "media-readback-r01.json": "ec5f9378d5d4dc1a85ba274b90a60a2d426dbf8328d1359086011914fb80bdd8",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def assets(value, key=""):
    if isinstance(value, list):
        for child in value:
            yield from assets(child, key)
    elif isinstance(value, dict):
        if "files" in value and "operation" in value:
            yield key, value
            return
        for name, child in value.items():
            yield from assets(child, name)


def equivalent(snapshot, original):
    # Godot JSON parsing can move a non-integral texture scale by one ULP.
    if snapshot == original:
        return True
    left, right = (dict(a["geometry"]) for a in (snapshot, original))
    a, b = left.pop("texture_scale", ()), right.pop("texture_scale", ())
    return (len(a) == len(b) == 2 and all(abs(x-y) <= 2*math.ulp(y) for x,y in zip(a,b))
            and dict(snapshot, geometry=left) == dict(original, geometry=right))


def identify(asset):
    parts = asset.get("files", {})
    return tuple(sorted(parts.items()))


def write_or_check(file, raw, check):
    if check or file.exists():
        require(file.read_bytes() == raw, f"drift in {file}")
    else:
        file.parent.mkdir(exist_ok=True, parents=True)
        with file.open("xb") as stream:
            stream.write(raw)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("bank_dump", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for path, sha in ORIGINS.items():
        require(digest(path.read_bytes()) == sha, f"origin changed: {path}")
    require(digest(args.bank_dump.read_bytes()) == "3634efbb552e3cac0b77fa191cbcd750a6f9a786549a59f2b1abc03295cd7875",
            "unexpected chapter dump; run read_bank.gd with the dated baseline")
    bank = json.loads(args.bank_dump.read_bytes())
    files = defaultdict(dict)
    with INVENTORY.open(encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            if row["负责"] == "另派":
                files[row["章节"]][row["部件"]] = row["旧引用"]
    require(len(files) == 32, "unexpected OT chapter denominator")
    want = {tuple(sorted(parts.items())) for parts in files.values()}
    # The original preflight returns only its first failure. In s03_15d
    # all three saved actors occupy live slots (see trace_s03_15d.gd).
    chain = [r["asset"] for r in bank if "OT:s03_15d.sob" in r["ids"]]
    require(len(chain) == 3, "unexpected s03_15d actor set")
    want.update(identify(a) for a in chain)
    plan, verified = [
        {row["install"]: row for row in json.loads((R17 / filename).read_bytes())["objects"]}
        for filename in ("media-plan-r01.json", "media-readback-r01.json")
    ]
    program = json.loads(PROG.read_bytes())
    old = defaultdict(list)
    for key, asset in assets(program["scenes"]):
        identity = identify(asset)
        if identity in want and (key, asset) not in old[identity]:
            old[identity].append((key, asset))
    require(set(old) == want, "OT binding not found")
    coverage, pins, origins, variants = set(), {}, {}, defaultdict(list)
    for record in bank:
        asset, ids = record["asset"], record["ids"]
        identity = identify(asset)
        if identity not in want or "image_selection_request" in asset:
            continue
        coverage.update(i for i in ids if i in files and files[i] == asset["files"])
        plain = asset.copy()
        if "ot_portrait_effect_word" in plain:
            require(plain.pop("ot_portrait_effect_word") in (5, 6), "unexpected tone")
        keys = sorted({name for name, original in old[identity] if equivalent(plain, original)})
        if not keys and not any(i in files and files[i] == asset["files"] for i in ids):
            continue
        require(keys, f"unknown geometry {asset!r} vs {old[identity][0]}")
        parts = {}
        for role, uri in identity:
            rel = uri.removeprefix("res://")
            sha = Path(uri).stem
            require(rel == f"media/{sha[:2]}/{sha}.png" and len(sha) == 64, uri)
            origin = plan[rel]
            src = STAGE / rel
            data = src.read_bytes()
            require(data == (R17 / "formal_data" / rel).read_bytes(), rel)
            require(sha == digest(data) == origin["sha256"] == verified[rel]["sha256"], rel)
            require(len(data) == origin["bytes"] == verified[rel]["bytes"], rel)
            require(not (LIVE / rel).exists() and not (LIVE / "image-library/objects" / rel[6:]).exists(), rel)
            with Image.open(src) as im:
                im.load()
                require(im.format == "PNG", rel)
                size = list(im.size)
            geometry = asset["geometry"]
            if role == "patch":
                x, y, right, bottom = geometry["patch_rect"]
                require(size == [right-x, bottom-y] and min(x,y) >= 0 and right <= geometry["base_size"][0]
                        and bottom <= geometry["base_size"][1], rel)
            else:
                require(size == geometry["raster_size"], rel)
                if role == "base":
                    require(size == geometry["base_size"] and asset["operation"] == "replace_rgba", rel)
            parts[role] = {"sha":sha, "bytes":len(data), "size":size}
            pins[sha] = data
            origins[sha] = {"r17":rel, "type":origin["origin_type"], "origin":origin["origin"],
                            "bytes":len(data), "size":size}
        uri = asset["files"].get("main", asset["files"].get("base"))
        variants[uri].append({"asset":asset, "parts":parts, "ids":ids, "bindings":keys})
    require(len(variants) == 32 and len(pins) == 47, "missing active OT picture")
    require(coverage == files.keys(), f"chapters not proven: {set(files)-coverage}")
    recipes = {k:[{"asset":v["asset"],"parts":v["parts"]} for v in values] for k,values in variants.items()}
    code = "extends RefCounted\n# Generated by compile_chapters.py from authenticated OT recipes.\nconst BY_URI := {\n"
    for uri in sorted(recipes):
        code += "\t" + json.dumps(uri) + ": " + json.dumps(recipes[uri], sort_keys=True, ensure_ascii=False) + ",\n"
    code += "}\n"
    for sha, data in pins.items():
        write_or_check(DATA / f"{sha}.png", data, args.check)
    require({i.stem for i in DATA.iterdir()} == set(pins), "unexpected overlay")
    write_or_check(OUTPUT, code.encode(), args.check)
    evidence = {"inputs":{p.relative_to(ROOT).as_posix():s for p,s in ORIGINS.items()},
                "bank_dump_sha256":digest(args.bank_dump.read_bytes()),"chapters":sorted(coverage),
                "recipes":variants,"parts":origins,"bytes":sum(map(len,pins.values()))}
    write_or_check(TEMP / "chapters/source-proof-r02.json", (json.dumps(evidence, ensure_ascii=False,
                   sort_keys=True, indent=2)+"\n").encode(), args.check)
    print(f"{len(coverage)} chapter failures, {sum(map(len,recipes.values()))} recipes, {len(pins)} PNGs, {evidence['bytes']} bytes")


if __name__ == "__main__":
    main()



