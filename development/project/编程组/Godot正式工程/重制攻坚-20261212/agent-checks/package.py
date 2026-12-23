"""Use the shipping title patch parser and backend delta contract, without rebuilding."""
from __future__ import annotations

import hashlib
import re
import runpy
import struct
from pathlib import Path

from wingcheck import BACKEND, Check, HOST_API, RELEASE, child, digest, parse, sha


def identities(c: Check, backup: Path, pack: Path):
    fixed = RELEASE["FIXED"]
    old = RELEASE["OLD"]
    for name, expected in {**fixed, **HOST_API["published"]}.items():
        if name != "Wingless.pck":
            c.require(digest(child(c.game, name)) == expected, "release.sidecar", name)
    for name in ("成品说明.md", "np-media/index.json", "prelude-source", "licenses"):
        child(c.game, name)
    c.require(parse(child(backup.parent, "release.json").read_bytes())["release"]
              == {**fixed, "Wingless.pck": old}, "release.rollback", "release.json")
    c.require(not backup.samefile(pack) and digest(backup) == old == c.pins["delta"]["base"],
              "release.backup", backup.name)
    for name in ["probe.gd", "trace.gd", "private_boot.tscn"]:
        c.require(not (c.game / name).exists(), "release.test_file", name)


def inspect(c: Check, path: Path, records: dict, source: bool) -> dict[str, str]:
    hashes = {}
    targets = set()
    end = 112
    with path.open("rb") as file:
        header = file.read(112)
        index = struct.unpack_from("<Q", header, 32)[0]
        for name, (offset, record, length, md5) in sorted(records.items(), key=lambda it: it[1][0]):
            if offset < end or offset + length > index:
                raise ValueError("PCK extent outside payload")
            end = offset + length
            file.seek(offset)
            data = file.read(length)
            c.require(hashlib.md5(data).digest() == md5, "pack.md5", name)
            hashes[name] = sha(data)
            if not source and name.endswith(".gd"):
                for target in re.findall(rb"""\bpreload\s*\(\s*["']res://([^"']+)["']""", data):
                    key = target.decode("utf8")
                    targets.add(key)
                    c.require(any(key + ext in records for ext in ("", ".import", ".remap")),
                              "pack.preload", name + " -> " + key)
    if not source:
        c.counts.update(members=len(hashes), scripts=sum(n.endswith(".gd") for n in hashes),
                        preload_targets=len(targets))
    return hashes


def compare(c: Check, before: dict, after: dict):
    plan = c.pins["delta"]
    c.require(before.keys() == after.keys() and len(after) == plan["items"], "pack.keys", "directory")
    change = {k: {"before": before[k], "after": after[k]} for k in before.keys() & after.keys()
              if before[k] != after[k]}
    c.require(plan["unchanged"] == len(after) - len(change), "pack.count", "unchanged")
    for key in change.keys() | plan["changed"].keys():
        c.require(change.get(key) == plan["changed"].get(key), "pack.delta", key)
    for name in plan["changed"]:
        c.require(name.endswith(".gd") and not name.startswith("formal/ui/") and
                  digest(child(c.overlay, name)) == after.get(name), "pack.overlay", name)
    c.counts["changed"] = sorted(change)


def release(c: Check):
    builder = BACKEND / "build.py"
    api = runpy.run_path(str(builder))
    pack = c.pack or child(c.game, "Wingless.pck")
    backup = child(RELEASE["BACKUP"], "Wingless.pck")
    identities(c, backup, pack)
    delta = c.pins["delta"]
    c.require(digest(builder) == delta["builder"], "release.builder", builder.name)
    c.counts["pck"] = digest(pack)
    c.require(c.counts["pck"] == delta["pck"] and pack.stat().st_size == delta["bytes"],
              "release.pck", pack.name)
    old, new = api["slot"](backup), api["slot"](pack)
    with backup.open("rb") as a, pack.open("rb") as b:
        for key in old.keys() & new.keys():
            a.seek(old[key][1] + 24)
            b.seek(new[key][1] + 24)
            c.require(a.read(4) == b.read(4), "pack.flags", key)
    compare(c, inspect(c, backup, old, True), inspect(c, pack, new, False))
    c.require(digest(pack) == c.counts["pck"], "release.changed_during_read", pack.name)
