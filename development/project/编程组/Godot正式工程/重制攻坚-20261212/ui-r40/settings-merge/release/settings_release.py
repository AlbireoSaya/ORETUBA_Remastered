"""Build, inspect and expose settings candidates from the frozen choice01 snapshot."""
import argparse
import difflib
import importlib.util
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parents[1] / "choice-visibility/release"
sys.path.insert(0, str(PREVIOUS))
# Give the previous archive helper separate storage paths even when a QA process
# has already imported choice_release to start the original package.
spec = importlib.util.spec_from_file_location("_settings_snapshot", PREVIOUS / "choice_release.py")
archive = importlib.util.module_from_spec(spec)
spec.loader.exec_module(archive)
v, pk, plain, read = archive.v, archive.pk, archive.plain, archive.read
GAME, PACK = archive.GAME, archive.PACK
BASE = archive.BASE = "7492da1cce59e504a4e4fa16b60c4f0aec98f749b0186db62a5cb421306841e5"
SAVE = archive.SAVE = v.ROOT / "备份/我们没有翅膀 重制版/pre-settings-20261220"
RUNS = v.ROOT / "临时/Wingless-Settings-20261220/release"
PROJECT = HERE.parent / "project"
ALLOWED = {"formal/player.gd", "formal/smoke_driver.gd", "formal/ui/player_ui.gd",
           "system/hub.gd", "system/settings.gd"}


def pins(label):
    assert re.fullmatch(r"settings[0-9]{2,4}", label)
    record = read(HERE / (label + ".json"))
    assert record["base"] == BASE and set(record["overlay"]) == ALLOWED
    assert record["pck"] != BASE and re.fullmatch("[a-f0-9]{64}", record["pck"])
    return record


def candidate(label):
    meta = pins(label)
    folder = plain(plain(RUNS) / label)
    path = plain(folder / PACK)
    delta = read(folder / "delta.json")
    assert delta["label"] == label and all(delta[k] == h for k, h in meta.items())
    assert path.stat().st_nlink == 1 and not path.samefile(GAME / PACK)
    assert path.stat().st_size == delta["bytes"] and v.digest(path) == meta["pck"]
    return path, meta["pck"]


def overlay(hashes):
    files = {plain(f).relative_to(PROJECT).as_posix(): f.read_bytes()
             for f in plain(PROJECT).rglob("*") if not f.is_dir()}
    assert {k: v.sha(b) for k, b in files.items()} == hashes
    for k, b in files.items():
        assert b and not re.search(r"(?i)\x00|[a-z]:[/\\](?:ZCode |CodeX_|E盘暂存)", b.decode()), k
    return files


def audit(action, label):
    meta = pins(label)
    building = action == "build"
    raw = archive.snapshot(create=building).read_bytes()
    before = pk.parse(raw)
    assert v.sha(raw) == BASE and len(before) == 655 and pk.encode(raw, before) == raw
    assert ALLOWED <= before.keys() and not ALLOWED.intersection(pk.FIXED)
    assert all(k + "c" not in before and k + ".remap" not in before for k in ALLOWED)
    expected = before | overlay(meta["overlay"])
    data = pk.encode(raw, expected)
    assert v.sha(data) == meta["pck"]
    folder = plain(RUNS) / label
    path = folder / PACK
    if building:
        archive.state(BASE)
        folder.mkdir()
        with path.open("xb") as out:
            out.write(data)
    elif action == "installed":
        path = GAME / PACK
    elif action == "rebuild":
        # Deterministic reconstruction in memory, independent of the live game.
        return meta
    else:
        assert action == "check"
    actual = plain(path).read_bytes()
    members = pk.parse(actual)
    assert actual == data and members == expected and members.keys() == before.keys()
    inventory, proof = archive.inspect_all(path, actual, members)
    changed = {k: {"before": v.sha(before[k]), "after": v.sha(b),
                   "previous": len(before[k]), "size": len(b)}
               for k, b in members.items() if before[k] != b}
    assert changed.keys() == ALLOWED
    for k, b in members.items():
        if k.endswith(".gd"):
            assert "剧情与窗口".encode() not in b and b'"Advanced"' not in b and b"_style_advanced" not in b, k
    delta = {**meta, "label": label, "bytes": len(data), "items": len(members),
             "doc_unchanged": archive.DOC_PIN, "added": {}, "removed": {}, "changed": changed,
             "unchanged": len(before) - len(changed), **proof}
    diff = "".join(line for k in sorted(changed) for line in difflib.unified_diff(
        before[k].decode().splitlines(True), members[k].decode().splitlines(True), "a/" + k, "b/" + k)).encode()
    archive.state(meta["pck"] if action == "installed" else BASE)
    assert overlay(meta["overlay"]) == {k: members[k] for k in ALLOWED}
    if building:
        with (folder / "source.diff").open("xb") as stream:
            stream.write(diff)
        v.emit(folder / "inventory.json", inventory)
        v.emit(folder / "delta.json", delta)
    assert read(folder / "inventory.json") == inventory and read(folder / "delta.json") == delta
    assert plain(folder / "source.diff").read_bytes() == diff
    assert candidate(label)[1] == meta["pck"]
    return delta


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["build", "rebuild", "check", "installed"])
    cli.add_argument("label")
    args = cli.parse_args()
    print(json.dumps(audit(args.action, args.label), indent=2))
