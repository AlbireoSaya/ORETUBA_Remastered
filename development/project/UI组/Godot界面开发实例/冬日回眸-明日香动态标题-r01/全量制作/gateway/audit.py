"""Check the independent overlay without launching an engine or opening images."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
LAYER = HERE.parent / "project"
STUDY = HERE.parent.parent
ORIGINAL = STUDY / "project"
ROOT = next(p for p in STUDY.parents if (p / "Galgame.md").is_file())
TEMP = ROOT / "临时/Wingless-FullMotion-20261219/gateway"
GATE = LAYER / "motion/gateway"
ORIGINALS = {
    "project/main.tscn": "44e87146ac26d558dcc555c3957d74e809c4f75b2d0c020c9aad05a82b50e6a1",
    "project/main.gd": "c72ccda0365dca087c73aa2156e181c1f04620d4eb1fc9e8d2fdeacfd8230003",
    "证据/明日香直切/冻结清单.sha256": "95a9854f4d304d99f9c355103a80a01824c18f62f4e05b626c6c8895b393e834",
}
EXTERNAL = (
    "motion/catalog/index.json",
    "motion/actors/stage.gd",
    "motion/portraits/index.json",
    "motion/faces/voice.gd",
    "motion/voices/index.json",
    "motion/cg/stage.gd",
    "motion/cg/index.json",
)


def require(ok, detail):
    if not ok:
        raise RuntimeError(str(detail))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def text(path):
    return path.read_text(encoding="utf-8-sig")


def strings(path, name):
    group = re.search(r"(?s)const " + name + r" := (\[.*?\])", text(path))
    return json.loads(group[1])


def dimensions(rows, tab):
    # Count identities within their actual parents. Labels are deliberately
    # separate because two faces can share every descriptive string.
    keys = ("actor_id", "outfit", "camera", "pose_id", "id") if tab == "portraits" else ("actor", "group", "id")
    captions = ("actor", "outfit", "camera", "pose", "face") if tab == "portraits" else ("actor", "group", "variant")
    levels = []
    repeated = {}
    for depth, key in enumerate(keys):
        branches = {}
        for row in rows:
            path = tuple(row.get(field) for field in keys[:depth])
            branches.setdefault(path, {})[row[key]] = row.get(captions[depth])
        levels.append(sum(len(group) for group in branches.values()))
        conflicts = [n for group in branches.values() for n in Counter(group.values()).values() if n > 1]
        if conflicts:
            repeated[captions[depth]] = {"groups": len(conflicts), "entries": sum(conflicts)}
    return {"keys": list(keys), "levels": levels, "repeated_source_labels": repeated}


def inspect(partial=False, parse=False):
    for name, expected in ORIGINALS.items():
        require(digest(STUDY / name) == expected, name)
    overlay = [LAYER / "main.tscn", *sorted(GATE.glob("*.gd")), *sorted(GATE.glob("*.gdshader"))]
    expected = {"main.tscn", "catalogue.gd", "director.gd", "gallery.gd", "sheet.gd", "title_unlock.gd", "paper.gdshader"}
    require({p.name for p in overlay} == expected and len(overlay) == len(expected), "overlay inventory")
    require(text(overlay[0]) == text(ORIGINAL / "main.tscn").replace(
        "res://main.gd", "res://motion/gateway/director.gd"), "scene diff")
    require(not (LAYER / "main.gd").exists(), "unexpected replacement director")
    require(strings(ORIGINAL / "main.gd", "SCENE_IDS") == strings(GATE / "title_unlock.gd", "SCENES"),
            "title order")
    require(strings(GATE / "title_unlock.gd", "HEROES") ==
            ["asuka", "kyo", "hiyoko", "naru", "ai", "kobato", "misaki"], "heroine order")
    refs = set()
    for path in overlay:
        require(path.resolve() == path, path)
        script = text(path)
        require(not any(bad in script for bad in (
            "user://", "res://formal", "Wingless.pck", "save_game", "FileAccess.WRITE",
            "load_resource_pack", "OS.execute", ":\\", "X:/", "C:/", "E:/")), path)
        refs.update(re.findall(r'res://([a-zA-Z0-9_./-]+)', script))
    code = [p for p in overlay if p.suffix == ".gd"] + [HERE / "self_test.gd", HERE / "controls.gd"]
    if parse:
        sys.path.insert(0, str(TEMP / "parser"))
        from gdtoolkit.parser import parser
        for path in code:
            parser.parse(text(path))
    inputs = {}
    missing = []
    for name in sorted(refs | set(EXTERNAL)):
        source = LAYER / name
        if not source.is_file():
            source = ORIGINAL / name
        if not source.is_file():
            missing.append(name)
        else:
            inputs[name] = digest(source)
    require(partial or not missing, missing)
    catalogue = json.loads((LAYER / EXTERNAL[0]).read_bytes())
    voices = json.loads((LAYER / "motion/voices/index.json").read_bytes())
    seen = set()
    groups = {}
    for tab in ("portraits", "cg"):
        rows = catalogue[tab]
        require(partial or len(rows) > 0, tab)
        for row in rows:
            key = row["id"]
            require(row["eligible"] is True and isinstance(key, str) and key and key not in seen, key)
            seen.add(key)
        groups[tab] = {
            "ids": len(rows),
            "aliases": sum(len(r.get("alias_ids", ())) for r in rows),
            "people": len({r.get("actor") for r in rows}),
            "navigation": dimensions(rows, tab),
            "facets": {k: len({r.get(k) for r in rows}) for k in
                       (("outfit", "camera", "pose", "face") if tab == "portraits" else ("group", "variant"))},
        }
    unvoiced = Counter(row.get("actor_id", "") for row in catalogue["portraits"]
                       if row.get("actor_id") not in voices)
    return {
        "scope": "independent gallery. File and catalogue checks only, not engine or visual acceptance.",
        "partial": partial, "originals": ORIGINALS,
        "overlay": {p.relative_to(LAYER).as_posix(): digest(p) for p in overlay},
        "overlay_bytes": sum(p.stat().st_size for p in overlay),
        "tools": {p.name:digest(p) for p in (HERE / "audit.py", HERE / "self_test.gd", HERE / "controls.gd")},
        "gdtoolkit_syntax": len(code) if parse else None,
        "inputs_at_check": inputs, "missing_at_check": missing, "catalogue": groups,
        "portraits_without_representative_voice": dict(unvoiced)
    }


def evidence(label, current):
    require(re.fullmatch(r"[a-z0-9-]+", label), "invalid run name")
    folder = TEMP.parent / "release" / label
    result = json.loads((folder / "result.json").read_bytes())
    probe = json.loads((folder / "probe.json").read_bytes())
    terminal = result["terminal"]
    require(not result["errors"] and not probe["errors"] and result["source_unchanged"], label)
    require(terminal["returncode"] == 0 and not terminal["timed_out"] and
            terminal["desktop_mode"] == "private" and terminal["desktop_owned"] and
            terminal["cleanup_ok"] and terminal["desktop_closed"], "private desktop")
    tested = result["after"]
    require(all(tested.get(k) == v for k, v in current["overlay"].items()), "different overlay")
    details = probe["details"]
    controls, unlocks = details["controls"], details["unlocks"]
    require(unlocks["ok"] and unlocks["masks"] == 128 and not unlocks["failures"], "unlock cases")
    require(controls["ok"] and controls["checks"] >= 58 and not controls["failures"], "controls")
    for tab in ("portraits", "cg"):
        nav = unlocks["navigation"][tab]
        require(nav["ids"] == nav["clickable"] == nav["levels"][-1] > 0 and
                nav["sequence_steps"] == 2 * nav["ids"] and nav["facet_steps"] == 2 * sum(nav["levels"]), tab)
        key = EXTERNAL[0]
        if current["inputs_at_check"][key] == tested[key]:
            require(nav["levels"] == current["catalogue"][tab]["navigation"]["levels"], tab)
            require(nav["aliases"] == current["catalogue"][tab]["aliases"], tab)
    require(len(controls["cut"]) == 9, "missing cut steps")
    for i, step in enumerate(controls["cut"], 1):
        n, name, wait, elapsed = step
        require(n == i and name == ("portrait:asu02" if i < 9 else "portrait:asu02j"), step)
        require(abs(wait - (9-i)/60) < 1e-6 and abs(elapsed - i/60) < 1e-6, step)
    actual = json.loads((folder / "actual.json").read_bytes())
    names = ["actual.json", "probe.json", "result.json", "godot.log"]
    for key in ("gallery", "gallery-guide", "gallery-search", "gallery-original", "gallery-numbered", "gallery-pending",
                "gallery-cg", "events", "unlocks", "kobato", "all", "zero"):
        filename = key + ".png"
        require(digest(folder / filename) == probe["records"][key]["png"], filename)
        names.append(filename)
    return {
        "case": label, "private_desktop_closed": True, "controls": controls, "unlocks": unlocks,
        "composition": actual["composition"], "probe_script": actual["probe"],
        "all_tested_inputs": len(tested),
        "sample_inputs": {k: tested[k] for k in current["inputs_at_check"]},
        "current_dependencies_changed_since_sample": sorted(
            k for k,v in current["inputs_at_check"].items() if tested[k] != v),
        "evidence": {name: digest(folder / name) for name in names}
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--partial", action="store_true", help="allow absent inputs during integration")
    ap.add_argument("--parse", action="store_true", help="use local gdtoolkit to check syntax")
    ap.add_argument("--sample", help="verify a completed private run with the matching overlay")
    ap.add_argument("--save", help="new filename in the temporary gateway directory")
    args = ap.parse_args()
    report = inspect(args.partial, args.parse)
    if args.sample:
        report["private_sample"] = evidence(args.sample, report)
    out = json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True)
    if args.save:
        require(re.fullmatch(r"[a-z0-9-]+\.json", args.save), "output name")
        TEMP.mkdir(parents=True, exist_ok=True)
        with (TEMP / args.save).open("x", encoding="utf8", newline="\n") as f:
            f.write(out + "\n")
    print(out)
