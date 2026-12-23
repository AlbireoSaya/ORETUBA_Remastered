"""Reproducible native PCK composition from explicitly pinned module seals."""
import json
import re
from pathlib import Path
from foundation import (BASE, DOC, HERE, INDEX, I, MODULES, PACK, PIN, ROOT, RUNS, SIDES,
                        canonical, digest, emit, facts, index, member, pinned, plain, relative,
                        relative_source, require, sha, verify, version)
from baseline import CHECKPOINT, original

CHECKSUM = "e62f5cff321124b5972e636a9da03c94d6bfefd1797b99b4424aa449152e1bdb"
FORMAT = "wingless-motion-candidate/1"
GUIDE_MODULES = set(MODULES) - {"performance"}
GUIDE_KEYS = {f"motion/{m}.gd" for m in GUIDE_MODULES - {"options"}} | {"formal/player.gd", "system/settings.gd"}


def guide_doc(spec, sides):
    tag, pin = spec.split(":")
    b = pinned(HERE/("标题与动效-"+version(tag)+".md"), pin)
    require("WinglessMotion.assets" in sides, "full guide requires the motion asset pack")
    old = pinned(BASE/"reserve"/DOC, original()[DOC]["sha256"]).decode()
    nl = "\r\n" if "\r\n" in old else "\n"
    anchor = "## 标题画面"+nl+nl+"启动后直接显示「风中的阳伞」标题画面。"
    keep = "请保留 Wingless.pck、"
    require(old.count(anchor) == old.count(keep) == 1, "guide anchor")
    fragment = b.decode().replace("\r\n", "\n").strip()
    require(fragment.startswith("## 标题画面与动态效果\n") and "\x00" not in fragment, "invalid guide")
    text = old.replace(anchor, fragment.replace("\n", nl) + nl*2)
    return text.replace(keep, keep+"、".join(sorted(sides))+"、").encode()


def signature(spec):
    name, tag, pin = spec.split(":")
    require(name in MODULES and re.fullmatch("[0-9a-f]{64}", pin), spec)
    return name, version(tag), pin


def validate_links(overlay, all_keys):
    for name, raw in overlay.items():
        if name.endswith((".gdshader", ".gdshaderinc")):
            for inc in re.findall(rb'(?m)^[ \t]*#[ \t]*include[ \t]+"([^"]+)"', raw):
                text = inc.decode()
                k = text.removeprefix("res://") if text.startswith("res://") else (Path(name).parent / text).as_posix()
                require(relative(k) in all_keys, f"{name}: missing {k}")


def record(overlay, sidecars, module, obj, root):
    require(obj["base"] == PIN and obj["module"] == module and obj["index"] == INDEX, module)
    for k, row in obj["files"].items():
        require(k not in overlay, f"multiple owners: {k}")
        overlay[k] = {**row, "owner":module}
    for leaf, row in obj["sidecars"].items():
        require(leaf in SIDES.get(module, ()) and leaf not in sidecars and leaf not in root, leaf)
        src = relative_source(module, row["source"])
        sidecars[leaf] = {**row, "source":src.relative_to(ROOT).as_posix()}


def recipe(label, specs, guide, *, archived=None):
    from motion_pack import MARKER, compose, pk, snapshot
    pinned(CHECKPOINT, CHECKSUM)
    src, old = snapshot()
    base = index()
    root = original()
    seals, overlay, sidecars, replacements = {}, {}, {}, {}
    folder = RUNS/version(label)
    if archived is not None:
        actual = pk.parse(archived)
        require(MARKER not in actual, "QA build cannot be released")
    for spec in sorted(specs):
        name, tag, pin = signature(spec)
        require(name not in seals, f"duplicate module: {name}")
        if archived is None:
            obj, _ = verify(name, tag, pin)
        else:
            obj = json.loads(pinned(folder/"seals"/(name+".json"), pin))
            require(obj["version"] == tag and sha(canonical(obj)) == pin, spec)
        seals[name] = canonical(obj)
        record(overlay, sidecars, name, obj, root)
        for k in obj["files"]:
            b = actual[k] if archived is not None else member(name, k, base)
            row = {"bytes":len(b), "sha256":sha(b), "before":base.get(k,{}).get("sha256")}
            require(row == obj["files"][k], f"part drift: {k}")
            replacements[k] = b
    validate_links(replacements, base.keys() | overlay.keys())
    raw, refs = compose(src, old, replacements)
    if archived is not None:
        require(raw == archived, "package differs from the signed overlays")
    files = {PACK:raw}
    if guide:
        require(GUIDE_MODULES <= seals.keys(), "incomplete release set")
        require(GUIDE_KEYS <= overlay.keys(), f"missing release entries: {sorted(GUIDE_KEYS-overlay.keys())}")
        files[DOC] = guide_doc(guide, sidecars) if archived is None else plain(folder/DOC).read_bytes()
    manifest = {
        "format": FORMAT, "label":label, "base":PIN, "checkpoint":CHECKSUM, "index":INDEX,
        "pck":sha(raw), "bytes":len(raw), "modules":sorted(specs), "overlay":overlay,
        "sidecars":sidecars, "refs":refs, "members":len(old.keys() | replacements.keys()),
        "guide":guide, "controls":{k:{"bytes":len(v),"sha256":sha(v)} for k,v in files.items()},
    }
    return manifest, files, seals


def build(label, specs, guide=None):
    folder = RUNS/version(label)
    plain(RUNS, directory=True)
    require(not folder.exists(), f"frozen or unfinished candidate: {folder}")
    manifest, files, seals = recipe(label, specs, guide)
    folder.mkdir()
    out = folder/"seals"
    out.mkdir()
    for k, b in sorted(seals.items()):
        emit(out/(k+".json"), b)
    for k, b in files.items():
        emit(folder/k, b)
    raw = canonical(manifest)
    emit(folder/"delta.json", raw)
    return audit(label, sha(raw), sources=False)


def audit(label, seal_sha, *, sources):
    folder = RUNS/version(label)
    raw = pinned(folder/"delta.json", seal_sha)
    obj = json.loads(raw)
    require(obj["format"] == FORMAT and obj["label"] == label, "identity")
    files = {p.name for p in folder.iterdir()}
    require(files == {"delta.json","seals",*obj["controls"]}, "unexpected bundle contents")
    pck = plain(folder/PACK).read_bytes()
    require(sha(pck) == obj["pck"], "candidate drift")
    current, controls, seals = recipe(label, obj["modules"], obj["guide"], archived=None if sources else pck)
    require(canonical(current) == raw, "manifest or input drift")
    require({p.name for p in plain(folder/"seals",directory=True).iterdir()} ==
            {k+".json" for k in seals}, "seal list")
    for k, b in controls.items():
        require(plain(folder/k).read_bytes() == b, k)
    for k, b in seals.items():
        require(pinned(folder/"seals"/(k+".json"), sha(b)) == b, k)
    return obj, seal_sha


def assembly_cli(args):
    if args.action == "build":
        obj, pin = build(args.label, args.seals, args.guide)
    else:
        obj, pin = audit(args.label, args.sha256, sources=not args.archived)
    print(args.label, "delta", pin, "PCK", obj["pck"], "files", len(obj["overlay"]),
          "sidecars", len(obj["sidecars"]), "guide", bool(obj["guide"]))
