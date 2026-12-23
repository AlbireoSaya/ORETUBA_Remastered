"""Manifest and dialogue contracts. Raw scene IDs and runtime aliases have different scopes."""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
import re

from wingcheck import Check, ScriptFile, child, parse, sha
from desktop import TOOLS

SOURCES = {"OT": "ot", "OTA": "ota", "OTR": "otr", "OTV": "otv", "NP": "np", "Prelude": "otp"}
MAIN, OTA, BOOK = "执行稿/r07", "ota-compiled-r01", "manuscript-r01"


@dataclass
class Script:
    entry: str
    steps: set[str]
    digest: str


@dataclass
class Catalog:
    scripts: dict[str, Script] = field(default_factory=dict)
    original: dict[str, str] = field(default_factory=dict)
    trees: dict[str, str] = field(default_factory=dict)
    choices: dict[str, dict] = field(default_factory=dict)
    matched: set[str] = field(default_factory=set)


def source_row(c: Check, src: str, scene: dict, seen: set[str]):
    key = scene["scene_id"]
    c.require(scene["source"] == src and key == src + "_" + scene["script"] and key not in seen,
              "source.scene_id", key)
    seen.add(key)
    c.require(src != "ot" or not scene["script"].startswith("s03c"), "source.route", key)
    lines = scene["lines"]
    c.require(type(scene["line_count"]) is int and len(lines) == scene["line_count"], "source.lines", key)
    c.require(len({r["voice"] for r in lines if r["voice"]}) == scene["voice_count"], "source.voice", key)
    c.require(scene["next_kind"] == ("end", "linear", "branch")[min(2, len(scene["next"]))],
              "source.next", key)
    for i, row in enumerate(lines, 1):
        c.require(type(row["seq"]) is int and row["seq"] == i, "source.seq", f"{key}#{i}")
        c.require(all(isinstance(row[k], str) for k in ("jp", "cn", "voice", "speaker")),
                  "source.types", f"{key}#{i}")


def corpus(c: Check):
    folder = TOOLS.parent / "资源组/剧本"
    seen = set()
    totals = {}
    for src in SOURCES.values():
        n = len(seen)
        lines = 0
        with child(folder, f"scene_{src}.jsonl").open("rb") as source:
            for raw in source:
                scene = parse(raw)
                source_row(c, src, scene, seen)
                lines += len(scene["lines"])
        c.require(len(seen) > n, "source.empty", src)
        totals[src] = {"scenes": len(seen) - n, "lines": lines}
    c.counts["corpus"] = totals


def identity(c: Check, prefix: str, row: dict, loc: str):
    seq = row["seq"]
    # Additional PC-bound utterances carry a zero sequence and a unique source site.
    suffix = str(seq) if seq else "+" + str(row["site"])
    c.require(type(seq) is int and seq >= 0 and row["id"] == prefix + "#" + suffix,
              "dialogue.id", loc)
    c.require(isinstance(row["text"], str), "dialogue.text_type", loc)


def choices(c: Check, groups: dict, scenes: dict):
    for key, row in groups.items():
        scene, step = key.split("@", 1)
        src, script = scene.split(":", 1)
        names = row["option_ids"]
        sep = ":" if src == "Prelude" else "-"
        expected = {f"row{sep}{i}" for i in range(len(names))}
        c.require(bool(step) and len(expected) >= 2 and set(row["options"]) == set(names) == expected,
                  "choice.rows", key)
        c.require(len(set(names.values())) == len(names) and
                  all(isinstance(t, str) for t in row["options"].values()), "choice.ids", key)
        prefix = scenes[src][script]["file"].removeprefix("scenes/").removesuffix(".json")
        for ref in names.values():
            c.require(bool(re.fullmatch(re.escape(prefix) + r"#(?:[1-9]\d*|\+(?:FILE|PC):\d+(?::\d+)?)", ref)),
                      "choice.source", key)


def manuscript(c: Check, cat: Catalog):
    book = c.index(BOOK + "/index.json")
    scenes = book["scenes"]
    c.require(set(scenes) == SOURCES.keys() and all(scenes.values()), "book.sources", BOOK)
    for file, expected in book["documents"].items():
        data = c.document(BOOK, file, expected)
        if file == "choices.json":
            cat.choices = data["groups"]
    c.require(bool(cat.choices), "choice.missing", BOOK)
    choices(c, cat.choices, scenes)
    totals = Counter()
    files = 0
    for src, rows in scenes.items():
        for scene, info in rows.items():
            key = f"{src}:{scene}"
            if c.selected and key not in c.selected:
                continue
            cat.matched.add(key)
            doc = c.document(BOOK, info["file"], info["sha256"])
            c.require(doc["source"] == src and doc["scene"] == scene, "book.scene", key)
            prefix = info["file"].removeprefix("scenes/").removesuffix(".json")
            source = "ot_extra" if key.startswith("OT:s03c_") else SOURCES[src]
            c.require(prefix.startswith(source + "/"), "book.prefix", key)
            # R's s03_24 is the admitted common OT dialogue, not a new R dialogue.
            if key == "OTR:s03_24.tob":
                prefix = "ot/s03_24"
            for step, row in doc["steps"].items():
                native = key == "OT:s03_23a.sob" and step.startswith("native-line:OTR:s03_23a.tob@TOB_FILE:")
                identity(c, "otr/s03_23a" if native else prefix, row, key + "@" + step)
            totals[src] += len(doc["steps"])
            files += 1
    c.counts.update(manuscript_files=files, dialogue_rows=dict(totals),
                    bindings=sum(totals.values()), menus=len(cat.choices))


def manifest(c: Check, records: list[ScriptFile], tree: str, loc: str):
    seq = sorted((r["file"], r["sha256"]) for r in records)
    c.require(sha("".join(f"{name}\t{h}\n" for name, h in seq).encode()) == tree, "script.tree", loc)
    c.require(len({r["file"] for r in records}) == len(records) ==
              len({(r["source"], r["scene"]) for r in records}), "script.duplicate", loc)


def scripts(c: Check, cat: Catalog):
    matches = set()
    files = total = 0
    for folder in (MAIN, OTA):
        header = c.index(folder + "/manifest.json")
        cat.trees[folder] = header["scene_tree_sha256"]
        manifest(c, header["scenes"], cat.trees[folder], folder)
        start = header["entry"]
        initial = start["source"] + ":" + start["scene"]
        for rec in header["scenes"]:
            key = rec["source"] + ":" + rec["scene"]
            if c.selected and key not in c.selected:
                continue
            cat.matched.add(key)
            obj = c.document(folder, rec["file"], rec["sha256"])
            c.require(obj["source"] == rec["source"] and obj["scene"] == rec["scene"], "script.scene", key)
            steps = {entry["id"] for entry in obj["steps"]}
            c.require(len(steps) == len(obj["steps"]) and obj["entry"] in steps, "script.steps", key)
            total += len(steps)
            files += 1
            if folder == MAIN:
                cat.original[key] = obj["entry"]
            else:
                c.require(key.startswith("OTA:") and key in cat.original, "script.override", key)
            cat.scripts[key] = Script(obj["entry"], steps, rec["sha256"])
            if folder == MAIN and key.startswith("OTA:"):
                continue
            for step in obj["steps"]:
                menu = key + "@" + step["id"]
                if menu not in cat.choices:
                    continue
                matches.add(menu)
                args = step["args"]
                if key.startswith("OTR:"):
                    labels = ["row-" + str(i["row"]) for i in args["r_accepted_rows"]]
                else:
                    labels = [i["id"] for i in args.get("choice", args)["options"]]
                c.require(len(set(labels)) == len(labels) and set(labels) == set(cat.choices[menu]["options"]),
                          "choice.dispatch", menu)
        if not c.selected or initial in c.selected:
            c.require(initial in cat.scripts and cat.scripts[initial].entry == start["step"],
                      "script.start", folder)
    for key in cat.choices:
        if key.startswith(("NP:", "Prelude:")) or (c.selected and key.split("@")[0] not in c.selected):
            continue
        c.require(key in matches, "choice.step", key)
    for key in c.selected - cat.matched:
        c.require(False, "script.unknown", key)
    c.counts.update(execution_files=files, steps=total, resolved=len(cat.scripts), dispatch_menus=len(matches))
