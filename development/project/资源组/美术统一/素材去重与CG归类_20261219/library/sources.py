"""Validate the three source inventories without decoding a single image."""
from __future__ import annotations

from collections import Counter
import csv
import re
from pathlib import PurePosixPath

from gallery import (Q, R, DATA, CATALOG, RATING, PACK, PIN, RATING_PIN, PACK_PIN,
                     NAMES, ORDER, SUPPORTED, check, parse, digest, rel, sha)
from local_calls import PINS

KEYS = Q / "images/keys.jsonl"
HI_LIST = R / "美术统一/清单_CG背景.tsv"
HI_ROOT = R / "美术统一_超分/CG背景"
ART_LIST = R / "游戏资源库/美术/索引.jsonl"
CG_LOCK = Q / "cast/cg-lock.json"
HELD_PERSONAL = Q / "personal_evidence/delta.jsonl"
SOURCES = {
    **PINS,
    CG_LOCK: "ab8bc4ed7c9ef61f2ae9a53ba3039aefa5e5a86b80f7e7e4d1b96dc38260b244",
    HELD_PERSONAL: "36eca2b640323801b9cbb0ab8649a96b44c5de6eed728edbc172baa8e24172df",
    CATALOG: PIN, RATING: RATING_PIN, PACK: PACK_PIN,
    KEYS: "c35620445e95b357a3453b1f0f5770961924d83465188923ae0986748a755c2a",
    HI_LIST: "0b6f71f30d9d5f856a061c92d10ed39060584daa6640d414cabbc7828b5ccf74",
    ART_LIST: "476673baf2cd5c0bb449ddf5509b1ea9bdb94e3a81635c5d9f1a8ced095c6aba",
}
PANELS = {name: Q / name / f"{name}.jsonl" for name in ("links", "kinds", "cast", "visual")}
SELECTED = Q / "links/selected.jsonl"
KINDS = SUPPORTED | {"other", "uncertain"}
ROUTES = set(ORDER) | {"other"}
LEVELS = {"high", "medium", "low"}
AGE = {"restricted", "all_ages", "unknown"}
COVERAGE = {"g": 1159, "h": 1361, "a": 1022}


def strings(value):
    return isinstance(value, list) and all(isinstance(s, str) and s.strip() for s in value)


def records(path):
    with path.open("r", encoding="utf-8-sig") as f:
        for i, line in enumerate(f, 1):
            check(line.strip(), (path.name, "empty row", i))
            row = parse(line)
            check(isinstance(row, dict), (path.name, "row", i))
            yield i, row


def unique(path):
    result = {}
    for i, row in records(path):
        key = row.get("key")
        check(isinstance(key, str) and key and key not in result, (path.name, "duplicate/missing key", i, key))
        result[key] = row
    return result


def scan(gallery):
    for path, expected in SOURCES.items():
        if path not in (CATALOG, PACK, RATING):
            check(digest(path) == expected, ("source fingerprint", rel(path)))
    images = unique(KEYS)
    check(Counter(key.split(":")[0] for key in images) == COVERAGE, "image coverage")
    check(len({r["path"] for r in images.values()}) == len(images), "duplicate image paths")
    check(len({r["sha256"] for r in images.values()}) == 3509, "image object coverage")
    for k, r in images.items():
        path = r["path"]
        check(PurePosixPath(path).as_posix() == path and not path.startswith("/")
              and not set(PurePosixPath(path).parts) & {"..", "."}
              and not any(symbol in path for symbol in (":", "\\", "\0")), ("bad path", k))
        check(re.fullmatch("[0-9a-f]{64}", r["sha256"]) and
              all(type(r[f]) is int and r[f] > 0 for f in ("width", "height", "bytes")), ("geometry", k))
    base = {}
    for row in gallery.rows:
        key = "g:" + row["id"]
        im = images[key]
        raw = row["image"]
        check(im["path"] == rel(DATA / raw["file"]) and im["sha256"] == raw["sha256"]
              and [im["width"], im["height"]] == raw["size"], ("formal physical identity", key))
        base[key] = {"old_kind": row["kind"], "old_routes": row["routes"]}
    with HI_LIST.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            file = HI_ROOT / row["统一名"]
            key = "h:" + file.stem.lower()
            check(key not in base and images[key]["path"] == rel(file), ("HD physical identity", key))
            base[key] = {"old_kind": {"CG": "cg", "背景": "background", "其他": "other"}[row["判读类别"]],
                         "old_routes": []}
    for _, row in records(ART_LIST):
        if not row["path"].startswith(("现行/事件CG/", "现行/背景/")):
            continue
        path = rel(ART_LIST.parent / row["path"])
        key = "a:" + path
        im = images[key]
        check(key not in base and im["path"] == path and
              all(row[f] == im[f] for f in ("sha256", "bytes", "width", "height")), ("current physical identity", key))
        base[key] = {"old_kind": row["category"], "old_routes": [], "selected_source": row["source"],
                     "selected_source_key": row["asset_key"]}
    check(images.keys() == base.keys(), "source inventory disagreement")
    return {key: images[key] | baseline for key, baseline in base.items()}


def validate_people(row):
    key = row["key"]
    for field in ("people", "primary", "routes"):
        check(strings(row[field]) and len(set(row[field])) == len(row[field]), (key, field))
    check(set(row["primary"]) <= set(row["people"]), (key, "primary outside cast"))
    if "companions" in row:
        check(strings(row["companions"]) and set(row["companions"]) == set(row["people"]) - set(row["primary"]),
              (key, "companions"))
    check(set(row["routes"]) <= ROUTES and not ("other" in row["routes"] and len(row["routes"]) > 1),
          (key, "route vocab"))
    n = row.get("person_count")
    check(n is None or (type(n) is int and n >= len(row["people"])), (key, "person count"))
    lower_bound = row.get("person_count_is_lower_bound", False)
    check(type(lower_bound) is bool and (not lower_bound or n is not None), (key, "count lower bound"))
    if "unidentified_count" in row:
        u = row["unidentified_count"]
        check((u is None and n is None) or (type(u) is int and u >= 0 and u + len(row["people"]) == n),
              (key, "unidentified count"))


def validate_panel(name, row, base, gallery):
    key = row["key"]
    for f in ("sha256", "path"):
        if f in row or name in ("links", "visual"):
            check(row[f] == base[f], (key, name, f))
    if name == "links":
        for f in ("old_kind", "old_routes", "width", "height", "bytes"):
            check(row[f] == base[f], (key, name, f, row[f], base[f]))
        for f in ("source_keys", "sources", "visits", "related_keys"):
            check(strings(row[f]), (key, f))
        check(row["age_gate"] in AGE, (key, "age_gate"))
        if key.startswith("g:"):
            old = gallery.by_id[key[2:]]
            for f in ("sources", "label", "gates", "visits"):
                check(row[f] == old[f], (key, name, f))
            check(row["gallery_gate"] == ("all_ages" if old["id"] in gallery.safe else "restricted"), (key, "gate"))
        if key.startswith("a:"):
            check(all(row[f] == base[f] for f in ("selected_source", "selected_source_key")), (key, "selected art"))
        return
    check(type(row["review"]) is bool and isinstance(row["reason"], str) and row["reason"].strip(), (key, name, "decision"))
    check(strings(row["evidence"]), (key, name, "evidence"))
    if name in ("kinds", "cast"):
        check(row["confidence"] in LEVELS, (key, name, "confidence"))
    if name in ("kinds", "visual"):
        check(row["kind"] in KINDS, (key, name, "kind"))
    if name in ("cast", "visual"):
        validate_people(row)
    if name == "visual":
        check(type(row.get("preview_ok", False)) is bool, (key, "preview_ok"))
        check(type(row.get("trial_excluded", False)) is bool, (key, "trial_excluded"))
    if name == "cast":
        check(strings(row.get("story_routes", [])), (key, "story_routes"))
        for f in ("personal_gallery", "personal_gallery_selected", "gallery_candidates", "archival_gallery"):
            items = row.get(f, [])
            check(strings(items) and len(set(items)) == len(items) and set(items) <= set(ORDER), (key, f))
        reviewed = row.get("reviewed_gallery", [])
        check(strings(reviewed) and set(reviewed) <= ROUTES, (key, "reviewed gallery"))
        check(not row.get("personal_gallery") or row.get("gallery_evidence"), (key, "personal gallery proof"))
        check(set(row.get("personal_gallery_selected", [])) <= set(row.get("personal_gallery", [])),
              (key, "original-page subset"))
        if "archival_gallery" in row:
            check(set(row.get("personal_gallery", [])) <= set(row["archival_gallery"]), (key, "archival-page subset"))
            check(not row["archival_gallery"] or row.get("gallery_evidence") or row.get("native_gallery"),
                  (key, "archival-page proof"))
        check(not row.get("personal_gallery") or row.get("kind") == "cg", (key, "non-CG personal gallery"))
        basis, personal = row["personal_basis"], row["personal_routes"]
        check(strings(personal) and personal == [r for r in ORDER if r in personal], (key, "personal route order"))
        check(basis in {"not_cg", "primary", "primary_non_hero", "original_selected", "original_same_native",
                        "reviewed_np", "reviewed_np_other", "unconfirmed", "conflicting"}, (key, basis))
        check(bool(personal) == (basis in {"primary", "original_selected", "original_same_native", "reviewed_np"}),
              (key, "personal basis"))
        check((basis == "not_cg") == (row["kind"] != "cg"), (key, "personal scope"))
        if basis in {"primary", "primary_non_hero"}:
            check(row["primary"] and personal == [r for r in ORDER if NAMES[r] in row["primary"]],
                  (key, "supporting actor entered personal CG"))
        page_field = {"original_selected": "personal_gallery_selected", "original_same_native": "personal_gallery",
                      "reviewed_np": "reviewed_gallery"}.get(basis)
        if page_field:
            check(not row["primary"] and set(personal) <= set(row[page_field]), (key, "unproved personal page"))


def panels(base, gallery):
    all_tables, hashes, lines = {}, {}, {}
    for name, path in PANELS.items():
        hashes[path] = digest(path)
        rows = unique(path)
        check(not rows.keys() - base.keys(), (name, "unexpected key"))
        if name != "visual":
            check(rows.keys() == base.keys(), (name, "incomplete", len(rows)))
        for k, row in rows.items():
            validate_panel(name, row, base[k], gallery)
        lines[name] = {k: i for i, k in enumerate(rows, 1)}
        all_tables[name] = rows
    for k, link in all_tables["links"].items():
        check(k not in link["related_keys"] and set(link["related_keys"]) <= base.keys(), (k, "invalid link"))
        check(all(k in all_tables["links"][other]["related_keys"] for other in link["related_keys"]),
              (k, "asymmetric link"))
    hashes[SELECTED] = digest(SELECTED)
    selected = unique(SELECTED)
    check(selected.keys() == {k for k in base if not k.startswith("g:")}, "selected-source coverage")
    for k, item in selected.items():
        link = all_tables["links"][k]
        check(all(item[f] == link[f] for f in ("sha256", "path", "selected_source", "selected_source_key"))
              and item["link_gate"] == link["age_gate"] and item["selected_gate"] in AGE, (k, "selected version"))
        check(all(g.startswith("g:") and g in base for g in item["selected_gallery_keys"]), (k, "selected gallery"))
        link["selected_gate"] = item["selected_gate"]
        link["selected_gallery_keys"] = item["selected_gallery_keys"]
    lines["selected"] = {k: i for i, k in enumerate(selected, 1)}
    # A newer visual or purpose table must not silently pair with an older cast run.
    cast_inputs = PANELS["cast"].with_name("inputs.json")
    hashes[cast_inputs] = digest(cast_inputs)
    stamps = parse(cast_inputs.read_bytes())
    for role in ("links", "kinds", "visual"):
        source = PANELS[role]
        check(stamps.get(rel(source)) == hashes[source], ("cast inputs are stale", role))
    # Subsequent work on ordinary scenery must leave the complete, approved CG stream intact.
    pin = parse(CG_LOCK.read_bytes())
    raw = PANELS["cast"].read_bytes().splitlines(keepends=True)
    approved = [raw[n - 1] for n, fingerprint in pin["lines"]]
    cg_positions = [lines["cast"][k] for k, item in all_tables["cast"].items() if item["kind"] == "cg"]
    check(len(approved) == pin["count"] and pin["lines"] == [[n, sha(raw[n - 1])] for n in cg_positions]
          and sha(b"".join(approved)) == pin["records_sha256"], "frozen CG evidence changed")
    return all_tables, lines, hashes
