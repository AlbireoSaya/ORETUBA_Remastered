"""Build one new, reviewable revision from the independent note04 snapshot."""
import argparse
import difflib
import json
import re

from parasol_release import (BASE, DOC, DOC_BASE, GAME, HERE, ORIGINAL, PACK, PROJECT,
                             RUNS, SAVE, candidate, notes, pk, plain, product,
                             read, revision, source, v)
from recheck import records
from package import inspect
from wingcheck import Check

PREFIX = "r40/parasol/"
ART = {PREFIX + name + ".png" for name in ("background", "mist", "brand", "quest", "version", "garden")}
ART.update(PREFIX + f"{kind}_{i}.png" for i in range(7) for kind in ("normal", "selected"))
AUDIO = {PREFIX + f"sfx/{name}.pcm" for name in ("touch", "open", "return")}
CHANGED = {"formal/ui/" + name + ".gd" for name in ("title_menu", "title_panel", "interface_audio")}
EXTRA = {"formal/ui/parasol_audio.gd"}


def allowed(keys):
    required = CHANGED | ART | AUDIO | EXTRA
    assert required == keys, (required - keys, keys - required)


def asset_checks(files):
    manifest = read(HERE.parent / "art/manifest.json")
    images = {PREFIX + k + ".png": row for k, row in manifest["files"].items()}
    assert manifest["canvas"] == [1440, 1080] and images.keys() == ART
    sounds = read(RUNS.parent / "audio/accepted/render.json")
    cues = {PREFIX + "sfx/" + k + ".pcm": row for k, row in sounds["cues"].items()}
    assert sounds["mono_s16le_hz"] == 32000 and cues.keys() == AUDIO
    for name, row in (images | cues).items():
        assert len(files[name]) == row["bytes"] and v.sha(files[name]) == row["sha256"], name


def overlay():
    updates = {}
    for path in sorted(plain(PROJECT).rglob("*")):
        if plain(path).is_dir():
            continue
        name = path.relative_to(PROJECT).as_posix()
        data = path.read_bytes()
        assert data, name
        if name.endswith(".gd"):
            assert not re.search(r"(?i)\x00|[a-z]:[/\\](?:ZCode |CodeX_|E盘暂存)", data.decode("utf8")), name
        elif name in ART:
            assert data.startswith(b"\x89PNG\r\n\x1a\n"), name
        elif name in AUDIO:
            assert len(data) % 2 == 0 and any(data), name
        updates[name] = data
    allowed(set(updates))
    asset_checks(updates)
    return updates


def validator_pins(members):
    # Same four ordered source identities as note-contrast/deploy.py.
    pins = {}
    for name, key, groups in (
        ("main_opening_stage_witness", "SOURCE_VALIDATORS_SHA256", ("VALIDATORS", "VALIDATOR_RESOURCES")),
        ("presentation_optional_inputs", "SOURCE_CODE_SHA256", ("CODE_SCRIPTS", "CODE_RESOURCES")),
        ("ot_approx_scene_catalog", "A1_RAW_SHA256", ("VALIDATORS", "A1_EXTRA")),
        ("session_cue_catalog", "A1_RAW_SHA256", ("VALIDATORS", "A1_EXTRA")),
    ):
        body = members["formal/" + name + ".gd"].decode()
        hashes = {}
        for group in groups:
            raw = re.search("const " + group + r" := \[(.*?)\]", body, re.S)[1]
            for value in re.findall(r'"([^"]+)"', raw):
                path = value[6:] if value.startswith("res://") else "formal/" + value
                assert path not in hashes and path + "c" not in members and path + ".remap" not in members
                hashes[path] = v.sha(members[path])
        actual = v.sha("\n".join(hashes.values()).encode("ascii"))
        assert re.search("const " + key + r' := "([0-9a-f]{64})"', body)[1] == actual
        pins[name] = {"sha256": actual, "count": len(hashes)}
    return pins


def inspect_all(path, data, members):
    c = Check()
    hashes = inspect(c, path, records(data), False)
    assert not c.problems and hashes == {k: v.sha(b) for k, b in members.items()}, c.problems
    assert v.digest(path) == v.sha(data)
    inventory = {k: [len(members[k]), h] for k, h in hashes.items()}
    proof = {"inspection": c.counts, "references": pk.verify_refs(members), "pins": validator_pins(members)}
    return inventory, proof


def baseline():
    state = product(ORIGINAL)
    data, old = source()
    inventory, proof = inspect_all(SAVE / PACK, data, old)
    folder = RUNS.parent / "base"
    if not folder.exists():
        assert folder.resolve() == folder
        folder.mkdir()
        for name, chunk in old.items():
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as f:
                f.write(chunk)
    actual = {f.relative_to(folder).as_posix(): plain(f).read_bytes()
              for f in plain(folder).rglob("*") if f.is_file()}
    assert actual == old
    report = {"pck": BASE, "state": state, "inventory": inventory, **proof}
    dest = RUNS / "note04.json"
    if dest.exists():
        assert read(dest) == report
    else:
        v.emit(dest, report)
    return proof


def audit(label, pack, doc, old_data, before, updates):
    allowed(set(updates))
    assert set(updates) & before.keys() == CHANGED
    data = plain(pack).read_bytes()
    actual = pk.parse(data)
    assert actual == {**before, **updates}
    assert pk.encode(old_data, actual) == data
    assert plain(doc).read_bytes() == notes()
    inventory, proof = inspect_all(pack, data, actual)
    changed = {}
    added = {}
    for k, chunk in actual.items():
        if k not in before:
            added[k] = {"after": v.sha(chunk), "size": len(chunk)}
        elif chunk != before[k]:
            changed[k] = {"before": v.sha(before[k]), "after": v.sha(chunk),
                          "previous": len(before[k]), "size": len(chunk)}
    assert changed.keys() == CHANGED and added.keys() == updates.keys() - CHANGED
    assert len(actual) == 631 + len(added)
    assert not set(updates) & (pk.FIXED | {pk.UID})
    delta = {
        "label": label, "base": BASE, "pck": v.sha(data), "bytes": len(data), "items": len(actual),
        "doc_base": DOC_BASE, "doc": v.sha(notes()), "overlay": {k: v.sha(b) for k, b in updates.items()},
        "changed": changed, "added": added, "removed": {}, "unchanged": len(before) - len(changed),
        "tools": {p.name: v.digest(p) for p in (HERE / "build.py", HERE / "parasol_release.py",
                 v.HERE / "pck40.py", v.HERE / "recheck.py", v.ENGINE / "agent-checks/package.py")},
        **proof,
    }
    return inventory, delta


def check(label, installed=False):
    folder = plain(revision(label))
    pack, pin = candidate(label)
    before_data, before = source()
    updates = overlay()
    location = GAME if installed else folder
    inventory, delta = audit(label, location / PACK, location / DOC, before_data, before, updates)
    assert pin == delta["pck"] and read(folder / "inventory.json") == inventory
    assert read(folder / "delta.json") == delta and (folder / DOC).read_bytes() == notes()
    assert not pack.samefile(GAME / PACK)
    product({PACK: pin, DOC: delta["doc"]} if installed else ORIGINAL)
    return delta


def build(label, replica=False):
    # After deployment, a replica can still be rebuilt from SAVE without
    # putting the old release back into the product directory.
    if not replica:
        product(ORIGINAL)
    raw, members = source()
    files = overlay()
    merged = {**members, **files}
    assert all(merged[k] != members[k] for k in CHANGED)
    pk.verify_refs(merged)
    validator_pins(merged)
    data = pk.encode(raw, merged)
    folder = revision(label)
    folder.mkdir()
    for filename, payload in ((PACK, data), (DOC, notes())):
        with (folder / filename).open("xb") as out:
            out.write(payload)
    inventory, delta = audit(label, folder / PACK, folder / DOC, raw, members, files)
    assert overlay() == files
    if not replica:
        product(ORIGINAL)
    with (folder / "source.diff").open("x", encoding="utf8", newline="") as out:
        for name in sorted(CHANGED | EXTRA | {DOC}):
            a, b = ((SAVE / DOC).read_bytes(), notes()) if name == DOC else (members.get(name, b""), files[name])
            out.writelines(difflib.unified_diff(a.decode().splitlines(True), b.decode().splitlines(True),
                                              fromfile="a/" + name, tofile="b/" + name))
    v.emit(folder / "inventory.json", inventory)
    v.emit(folder / "delta.json", delta)
    assert candidate(label) == (folder / PACK, delta["pck"])
    return delta


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["baseline", "build", "rebuild", "check", "installed"])
    cli.add_argument("label", nargs="?")
    args = cli.parse_args()
    if args.action == "baseline":
        assert not args.label
        result = baseline()
    else:
        revision(args.label)
        if args.action in ("build", "rebuild"):
            result = build(args.label, replica=args.action == "rebuild")
        else:
            result = check(args.label, args.action == "installed")
    print(json.dumps({k: value for k, value in result.items() if k not in ("added", "overlay")},
                     ensure_ascii=False, indent=2))

