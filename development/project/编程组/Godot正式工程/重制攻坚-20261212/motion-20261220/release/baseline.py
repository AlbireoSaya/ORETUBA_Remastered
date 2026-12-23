"""Audit the independent six-file settings02 checkpoint, read only by default."""
import json
import stat
import struct
from foundation import (BASE, CONTROL, ORIGINAL, DATA, INDEX, PIN, GAME, G, PACK, DOC, DIRS,
                        canonical, emit, index, plain, pinned, require, facts, sha)

SETTINGS = "aae5102864481d2dca6844be51c55ecf3da3334e446ef7bc38e52a9a474ae36b"
CHECKPOINT = BASE / "manifest.json"


def original():
    rows = json.loads(pinned(BASE/"root.json", ORIGINAL))
    require(len(rows) == 14 and {k for k,v in rows.items() if v["backup"]} == CONTROL, "root layout")
    return {k: {"sha256":v["sha256"], "bytes":v["bytes"]} for k,v in rows.items()}


def registered(game):
    rows = json.loads(pinned(BASE/"data.json", DATA))
    for path, item in rows.items():
        require(facts(game/path) == item, f"index drift: {path}")
    return rows


def inventory(game, executable=None):
    root = {}
    dirs = set()
    for p in plain(game, directory=True).iterdir():
        if p.is_dir():
            dirs.add(plain(p, directory=True).name)
        else:
            root[p.name] = executable if p.name == "Wingless.exe" and executable else facts(p)
    require(dirs == DIRS, "unexpected game root folders")
    registered(game)
    return root


def compare(expected, actual):
    delta = [k for k in sorted(expected.keys() | actual.keys()) if expected.get(k) != actual.get(k)]
    require(not delta, "root file drift: " + ", ".join(delta))


RESERVE = "80180f65e00d586d98e96ab15207766bab822bd7cc59e69c93ef6bd606bc2d85"


def backups(*, reserve_only=False):
    root = original()
    require(root[PACK]["sha256"] == PIN, "original package")
    stored = json.loads(pinned(BASE/"reserve.json", RESERVE))
    require(stored == {k:{**root[k],"backup":True} for k in CONTROL}, "reserve ledger")
    for name in (["reserve"] if reserve_only else ["reserve","backup"]):
        folder = plain(BASE/name, directory=True)
        require({p.name for p in folder.iterdir()} == CONTROL, "backup layout")
        for k in CONTROL:
            file = plain(folder/k, single=name=="reserve")
            require(facts(file) == root[k], f"{name} drift: {k}")
            if name == "reserve":
                require(file.stat().st_file_attributes & stat.FILE_ATTRIBUTE_READONLY, k)
    return root


def verify_checkpoint():
    from motion_pack import pk, snapshot
    root = backups()
    settings = json.loads(pinned(G/"ui-r40/settings-merge/release/settings02.json", SETTINGS))
    src, old = snapshot()
    require(settings["pck"] == PIN and len(settings["overlay"]) == 5, "settings02 manifest")
    for k, pin in settings["overlay"].items():
        require(sha(old[k]) == pin, k)
    rows = index()
    require(list(rows) == list(old), "directory order")
    pos = struct.unpack_from("<Q", src, 32)[0] + 4
    selected = {}
    for k, b in old.items():
        size = struct.unpack_from("<I", src, pos)[0]
        path = src[pos+4:pos+4+size].rstrip(b"\0").decode()
        pos += 4 + size
        off, n, sig, flags = struct.unpack_from("<QQ16sI", src, pos)
        pos += 36
        want = k.endswith((".gd",".gdshader",".inc",".gdshaderinc",".gdextension",".cfg",
                           ".txt",".import",".remap",".tres",".tscn")) or k in (
                           "formal/presentation_stage_snapshot.json", "formal/optional_owner_template_data.json")
        require(path == k and not flags and n == len(b) and src[112+off:112+off+n] == b, k)
        require(rows[k] == dict(path=k, bytes=n, offset=112+off, md5=sig.hex(),
                                sha256=sha(b), extracted=want), k)
        if want:
            selected[k] = b
    require(pos == len(src) and len(selected) == 532, "member index")
    tree = plain(BASE/"project", directory=True)
    current = set()
    for p in tree.rglob("*"):
        if p.is_dir():
            plain(p, directory=True)
            continue
        k = p.relative_to(tree).as_posix()
        require(k in selected and plain(p, single=True).read_bytes() == selected[k] and
                p.stat().st_file_attributes & stat.FILE_ATTRIBUTE_READONLY, k)
        current.add(k)
    require(current == set(selected), "incomplete read-only project")
    meta = {
        "format":"wingless-settings02-checkpoint/1", "base":PIN, "settings02":SETTINGS,
        "index":INDEX, "root":ORIGINAL, "registered":DATA, "members":len(old),
        "extracted":len(current), "project_bytes":sum(map(len, selected.values())),
        "control_bytes":sum(root[k]["bytes"] for k in CONTROL),
        "controls":sorted(CONTROL), "references":pk.verify_refs(old),
    }
    return canonical(meta)


def baseline_cli(args):
    raw = verify_checkpoint()
    if args.live or args.record:
        compare(original(), inventory(GAME))
        for k in CONTROL:
            require(not (GAME/k).samefile(BASE/"backup"/k), k)
    if args.record:
        emit(CHECKPOINT, raw)
    require(pinned(CHECKPOINT, sha(raw)) == raw, CHECKPOINT)
    print("settings02", sha(raw), "655 members, 532 files, 6 controls",
          "live verified" if args.live or args.record else "offline")
