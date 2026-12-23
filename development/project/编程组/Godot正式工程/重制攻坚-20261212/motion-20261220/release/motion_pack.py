"""Godot 4.7 native package checks. diagnostic() writes a non-release bundle only."""
import json
import re
import sys
from pathlib import Path
from foundation import (BASE, INDEX, PIN, I, G, PACK, ROOT, RUNS, canonical, digest, emit,
                        index, pinned, plain, relative, require, sha, subdirectory, version)

NATIVE = G / "ui-r40/release"
for name, expected in {
    "pck40.py":"398bdb9f9579b18543d70cc0665560bf6f5d0fd3fbc840b9bbc58c3bb5ac74b7",
    "r40paths.py":"4792793c6452bc6d4a82842da2ce043fea93df4cea8bb83bcde8c51643a5768f",
}.items():
    require(digest(NATIVE/name) == expected, name)
sys.path.insert(0, str(NATIVE))
try:
    import pck40 as pk
    import r40paths
    require(Path(pk.__file__).resolve() == NATIVE/"pck40.py" and
            Path(r40paths.__file__).resolve() == NATIVE/"r40paths.py", "wrong r40 tools")
finally:
    sys.path.pop(0)
MARKER = "__diagnostic__/not_for_release.json"
DIAGNOSTICS = {"performance", "metrics", "interface-tests", "regression", "resources", "startup", "streaming"}


def snapshot():
    src = pinned(BASE/"backup"/PACK, PIN, shared=True)
    original = pk.parse(src)
    require(len(original) == 655 and pk.encode(src, original) == src, "base PCK mismatch")
    return src, original


def paths(members):
    names = {s.casefold() for s in members}
    require(len(names) == len(members), "case conflict")
    for k in names:
        require(not any(k == prefix or k.startswith(prefix+"/")
                    for prefix in ("../", "user:", "res:")), k)
        for n in re.finditer("/", k):
            require(k[:n.start()] not in names, f"directory shadows a member: {k}")


def compose(src, old, overlay, *, testing=False):
    require(bool(overlay), "empty package")
    merged = old | overlay
    paths(merged)
    require((MARKER in merged) == testing, "diagnostic boundary")
    for k, data in overlay.items():
        relative(k)
        require(k not in pk.FIXED and k != pk.UID and len(k.encode()) < 4093 and
                type(data) is bytes and data, k)
        for variant in (k+".remap", k+".import", k+"c"):
            require(variant not in merged, f"remapped or compiled variant of {k}")
    refs = pk.verify_refs(merged)
    raw = pk.encode(src, merged)
    decoded = pk.parse(raw)
    require(decoded == merged and pk.encode(src, decoded) == raw, "round trip")
    require(old.keys() <= decoded.keys(), "member lost")
    return raw, refs


def diagnostic(module, label, overlay, *, parent=None, parent_sha256=None):
    """Call with an explicit {res_relative_key: bytes} mapping. The returned path is never publishable."""
    require(module in DIAGNOSTICS and isinstance(overlay, dict) and overlay, "diagnostic owner/input")
    version(label)
    if parent is None:
        require(parent_sha256 is None, "unexpected parent SHA")
        parent = BASE/"backup"/PACK
        parent_sha256 = PIN
    else:
        parent = Path(parent).absolute()
        require(parent.is_relative_to(I) and parent.name == PACK and parent_sha256, "diagnostic source")
    src = pinned(parent, parent_sha256, shared=True)
    old = pk.parse(src)
    require(pk.encode(src, old) == src, "invalid parent")
    changed = {}
    for key, b in overlay.items():
        relative(key)
        require(key.endswith((".gd", ".gdshader", ".gdshaderinc", ".json", ".tscn", ".tres"))
                and type(b) is bytes and b and "\0" not in b.decode("utf-8-sig"), key)
        require(not key.startswith("__diagnostic__/"), key)
        changed[key] = sha(b)
    metadata = {"label":label, "module":module, "diagnostic":True, "publishable":False,
                "base":parent_sha256, "overlay":changed}
    raw, refs = compose(src, old, overlay | {MARKER:canonical(metadata)}, testing=True)
    require(digest(parent) == parent_sha256, "diagnostic parent changed")
    root = subdirectory(subdirectory(I, module), label)
    folder = root / "diagnostic"
    folder.mkdir()
    plain(folder, directory=True)
    emit(folder/PACK, raw)
    emit(folder/"delta.json", canonical({**metadata, "pck":sha(raw), "bytes":len(raw), "refs":refs}))
    return folder/PACK
