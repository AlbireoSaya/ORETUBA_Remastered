"""Mutation probes. Inputs remain read-only; only tiny new files under this run are allowed."""
from __future__ import annotations

import copy
import hashlib
import io
import os
from pathlib import Path
import runpy
from unittest.mock import patch

from desktop import TOOLS
from wingcheck import BACKEND, RELEASE, Check, child, parse
from story import MAIN, BOOK, Catalog, Script, choices, identity, manifest, source_row
from package import compare, identities, inspect
from links import ATLAS, GUIDE, DIRECTORY, RATING, age, graph, program


def exercise(c: Check, folder: Path):
    detected = []
    case = Check()

    def expect(code: str, mutate):
        case.problems.clear()
        mutate()
        observed = {p["rule"] for p in case.problems}
        if code in observed:
            detected.append(code)
        else:
            c.require(False, "test.missed", code)

    def refused(label: str, action, kind):
        try:
            action()
        except kind:
            detected.append(label)
        else:
            c.require(False, "test.accepted", label)

    # No attempted writes to actual source or game files, even if the guard regresses.
    testfile = folder / "protected"
    with testfile.open("xb") as file:
        file.write(b"original")
    refused("guard.overwrite", lambda: testfile.write_bytes(b"changed"), PermissionError)
    refused("guard.outside", lambda: os.open(os.devnull, os.O_WRONLY), PermissionError)
    refused("guard.parent", lambda: child(folder, "../report.json"), ValueError)
    refused("guard.absolute", lambda: child(folder, str(testfile)), ValueError)
    refused("guard.stream", lambda: child(folder, "protected:debug"), ValueError)
    refused("json.duplicate", lambda: parse(b'{"x":0,"x":1}'), ValueError)
    c.require(testfile.read_bytes() == b"original", "test.guard", testfile.name)

    backup = child(RELEASE["BACKUP"], "Wingless.pck")
    actual = child(c.game, "Wingless.pck")
    with patch.dict(RELEASE["FIXED"], {"wingless_display_1440.gd": "0" * 64}):
        expect("release.sidecar", lambda: identities(case, backup, actual))
    expect("release.backup", lambda: identities(case, backup, backup))
    index = runpy.run_path(str(BACKEND / "build.py"))["slot"]
    before = inspect(c, backup, index(backup), True)
    after = inspect(c, actual, index(actual), False)
    compare(c, before, after)
    after["project.binary"] = "0" * 64
    expect("pack.delta", lambda: compare(case, before, after))
    after.pop("project.binary")
    expect("pack.keys", lambda: compare(case, before, after))

    # A real script payload with a synthetic missing target and a wrong record digest.
    with actual.open("rb") as file:
        offset, _, length, md5 = index(actual)["formal/player.gd"]
        file.seek(offset)
        script = file.read(length)
    script += b'\nconst Broken = preload("res://missing.gd")\n'
    fake = folder / "pack-test.bin"
    with fake.open("xb") as file:
        header = bytearray(112)
        header[32:40] = (len(script) + 112).to_bytes(8, "little")
        file.write(header + script)
    sample = {"formal/player.gd": (112, 0, len(script), md5)}
    expect("pack.md5", lambda: inspect(case, fake, sample, False))
    c.require(any(p["rule"] == "pack.preload" and p["location"].endswith("missing.gd")
                  for p in case.problems), "test.missed", "pack.preload")
    if not c.problems:
        detected.append("pack.preload")

    header = c.index(MAIN + "/manifest.json")
    rows = header["scenes"]
    tree = header["scene_tree_sha256"]
    expect("script.duplicate", lambda: manifest(case, rows + rows[:1], tree, MAIN))
    expect("script.tree", lambda: manifest(case, rows[1:], tree, MAIN))
    entry = next(r for r in rows if r["source"] == "OT" and r["scene"] == "s01_02a.sob")
    expect("file.sha256", lambda: case.document(MAIN, entry["file"], "0" * 64))
    case.pins["indexes"][ATLAS] = "0" * 64
    expect("index.sha256", lambda: case.index(ATLAS))
    with (TOOLS.parent / "资源组/剧本/scene_ot.jsonl").open("rb") as f:
        raw = next(scene for scene in map(parse, f) if scene["lines"])
    source_row(c, "ot", raw, set())
    expect("source.scene_id", lambda: source_row(case, "ot", raw, {raw["scene_id"]}))
    expect("source.lines", lambda: source_row(case, "ot", dict(raw, line_count=-1), set()))
    expect("source.next", lambda: source_row(case, "ot", dict(raw, next_kind=""), set()))
    raw["lines"][0]["seq"] = 0
    expect("source.seq", lambda: source_row(case, "ot", raw, set()))

    book = c.index(BOOK + "/index.json")
    rec = book["scenes"]["OT"]["s01_02a.sob"]
    utterance = c.document(BOOK, rec["file"], rec["sha256"])["steps"]["line-889"]
    identity(c, "ot/s01_02a", utterance, "889")
    expect("dialogue.id", lambda: identity(case, "ot/s01_02a", dict(utterance, id="ot/s01_02a#1"), "889"))
    expect("dialogue.text_type", lambda: identity(case, "ot/s01_02a", dict(utterance, text=None), "889"))
    groups = c.document(BOOK, "choices.json", book["documents"]["choices.json"])["groups"]
    choices(c, groups, book["scenes"])
    bad = copy.deepcopy(groups)
    options = bad["OT:s01_02c.sob@native-choice-15612"]
    options["option_ids"]["row-0"] = options["option_ids"]["row-1"]
    expect("choice.ids", lambda: choices(case, bad, book["scenes"]))
    options["option_ids"]["row-0"] = "ot/s01_02a#4"
    expect("choice.source", lambda: choices(case, bad, book["scenes"]))
    options["options"].pop("row-0")
    expect("choice.rows", lambda: choices(case, bad, book["scenes"]))

    guide = c.index(GUIDE)
    graph_data = c.index(ATLAS)["main_reachability"]
    chapters = c.index(DIRECTORY)["chapters"]
    graph(c, graph_data, guide, groups, chapters)
    link = next(edge for _, _, exits in graph_data["states"] for edge in exits if edge[1] >= 0)
    for i, code in enumerate(["route.destination", "route.menu", "route.option"]):
        original = link[i]
        link[i] = -3
        expect(code, lambda: graph(case, graph_data, guide, groups, chapters))
        link[i] = original
    graph_data["states"].append(copy.deepcopy(graph_data["states"][0]))
    expect("route.unreachable", lambda: graph(case, graph_data, guide, groups, chapters))
    rating = c.index(RATING)
    gallery = c.document("gallery-catalog", "index.json", rating["gallery_catalog_sha256"])
    age(c, rating, gallery)
    rating["all_ages_recall_entries"].append(rating["recall_entries"][0])
    expect("age.partition", lambda: age(case, rating, gallery))

    script = c.document(MAIN, entry["file"], entry["sha256"])
    cat = Catalog(trees={MAIN: tree}, scripts={"OT:s01_02a.sob":
                  Script(script["entry"], {s["id"] for s in script["steps"]}, entry["sha256"])})
    plan = c.index("presentation-ot-source-visual-program-v1.json")
    row = next(r for r in plan["scenes"] if r["scene"] == "s01_02a.sob")
    plan["scenes"] = [row]
    program(c, cat, plan, "sample")
    row["actions"][0]["anchor"] = "missing-anchor"
    expect("stage.anchor", lambda: program(case, cat, plan, "sample"))
    row["actions"].append(row["actions"][0])
    expect("stage.duplicate", lambda: program(case, cat, plan, "sample"))
    c.counts.update(negative_checks=len(detected), detected=detected)
