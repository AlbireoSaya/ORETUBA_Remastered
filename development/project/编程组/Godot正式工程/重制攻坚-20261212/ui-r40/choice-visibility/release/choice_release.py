"""Single-member Wingless update based on parasol02. No production writes."""
import argparse
import difflib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
TITLE = HERE.parents[1] / "parasol-title/release"
sys.path.insert(0, str(TITLE))
from parasol_release import GAME, DOC, PACK, ROOT, SIDECARS, pk, plain, product, pub, read, v
from build import inspect_all

RUNS = ROOT / "临时/Wingless-Choice-20261220/release"
SAVE = ROOT / "备份/我们没有翅膀 重制版/pre-choice-20261220"
BASE = "d00e84b15aaef9853e543d1be7e42574fdeec38aace1434e2ab8d50091175bd8"
DOC_PIN = "6d441f1ba8b642f7bb12d27b269e7592df64b19e6f7ac1d5eee6a0e33dc6564b"
MEMBER = "dialogue/dialogue_controls.gd"
OLD = "93a6ef3aeff67c4e64c6777f9a20565d1c5f57941db112f04ab1896115c71eb4"
NEW = "d733c598f67594ad61e08c2f8d6dfa6eb4f27ade0a0d7cc3d3be95cdab1df25f"


def state(pin):
    return product({PACK: pin, DOC: DOC_PIN})


def snapshot(create=False):
    path = SAVE / PACK
    if create and not SAVE.exists():
        before = state(BASE)
        assert SAVE.resolve() == SAVE
        SAVE.mkdir(parents=True)
        pub.copy_fresh(GAME / PACK, path)
        assert state(BASE) == before and v.digest(path) == BASE
        v.emit(SAVE / "release.json", {"time": datetime.now().astimezone().isoformat(),
            "original": before, "backup": pub.facts(path), "sidecars": SIDECARS})
    receipt = read(plain(SAVE) / "release.json")
    assert receipt["sidecars"] == SIDECARS and receipt["original"][DOC]["sha256"] == DOC_PIN
    assert receipt["original"][PACK]["sha256"] == v.digest(plain(path)) == BASE
    assert receipt["backup"] == pub.facts(path) and path.stat().st_nlink == 1
    assert not path.samefile(GAME / PACK)
    return path


def revision(label):
    assert re.fullmatch(r"choice[0-9]{2,4}", label)
    return plain(RUNS) / label


def candidate(label):
    folder = plain(revision(label))
    path = plain(folder / PACK)
    delta = read(folder / "delta.json")
    assert delta["base"] == BASE and delta["label"] == label and delta["overlay"] == {MEMBER: NEW}
    assert path.stat().st_nlink == 1 and not path.samefile(GAME / PACK)
    assert v.digest(path) == delta["pck"] and path.stat().st_size == delta["bytes"]
    return path, delta["pck"]


def source():
    project = plain(HERE.parent / "project")
    path = plain(project / MEMBER)
    assert [plain(f) for f in project.rglob("*") if not f.is_dir()] == [path]
    data = path.read_bytes()
    assert v.sha(data) == NEW
    return data


def audit(action, label):
    building = action in ("build", "rebuild")
    folder = revision(label)
    raw = snapshot(action == "build").read_bytes()
    before = pk.parse(raw)
    assert v.sha(raw) == BASE and len(before) == 655 and pk.encode(raw, before) == raw
    assert v.sha(before[MEMBER]) == OLD and MEMBER + "c" not in before and MEMBER + ".remap" not in before
    update = source()
    merged = before | {MEMBER: update}
    expected = pk.encode(raw, merged)
    pin = v.sha(expected)
    if action != "rebuild":
        state(pin if action == "installed" else BASE)
    path = folder / PACK
    if building:
        folder.mkdir()
        with path.open("xb") as stream:
            stream.write(expected)
    else:
        assert candidate(label) == (path, pin)
        if action == "installed":
            path = GAME / PACK
    actual = plain(path).read_bytes()
    members = pk.parse(actual)
    assert actual == expected and members == merged
    assert members.keys() == before.keys() and [k for k in members if members[k] != before[k]] == [MEMBER]
    inventory, proof = inspect_all(path, actual, members)
    delta = {"label": label, "base": BASE, "pck": pin, "bytes": len(actual),
             "items": len(members), "doc_unchanged": DOC_PIN, "overlay": {MEMBER: NEW},
             "changed": {MEMBER: {"before": OLD, "after": NEW, "previous": len(before[MEMBER]),
                                  "size": len(update)}}, "added": {}, "removed": {},
             "unchanged": len(before) - 1, **proof}
    diff = "".join(difflib.unified_diff(before[MEMBER].decode().splitlines(True),
                   update.decode().splitlines(True), "a/" + MEMBER, "b/" + MEMBER)).encode()
    assert source() == update
    if building:
        with (folder / "source.diff").open("xb") as stream:
            stream.write(diff)
        v.emit(folder / "inventory.json", inventory)
        v.emit(folder / "delta.json", delta)
    assert read(folder / "inventory.json") == inventory and read(folder / "delta.json") == delta
    assert plain(folder / "source.diff").read_bytes() == diff
    assert candidate(label)[1] == pin
    return delta


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["build", "rebuild", "check", "installed"])
    cli.add_argument("label")
    args = cli.parse_args()
    print(json.dumps(audit(args.action, args.label), indent=2))
