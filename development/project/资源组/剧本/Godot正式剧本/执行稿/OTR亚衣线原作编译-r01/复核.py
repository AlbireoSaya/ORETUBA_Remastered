"""只读对账 build16 的 OTR 执行消费与固定来源资料。"""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import sqlite3


HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "AGENTS.md").is_file())
PROJECT = HERE.parents[3]
ORIGINAL = HERE.parents[1] / "逐场演出/OTR"
INSTALL = ROOT / "成品/我们没有翅膀_Godot试玩"
DATA = INSTALL / "formal_data"
EXECUTION = DATA / "执行稿/r07"
FROZEN = ROOT / "临时/Godot-r07-program-release-hotfix-r06"
RUNTIME = FROZEN / "source-input/formal"
LIBRARY = PROJECT / "游戏资源库/五源定稿候选/r05"
PCK = "a2f672477a0937ead298b40185714135eb43a4a17c6c39566b41f2690aea0845"
TREE = "33e1cf6fdb00ec4828614aa635315916ecc76a43721e04d3a7936a723786f355"
LIB_SHA = "42ff4111be163ff405ac681f357e6800e953048e90f96c2c33812961622aaf93"
SOURCE_SHA = "b9d79d352eb3e803cc0219135439f8e3c096d55ee70bc1b4507c1af24f3b2411"


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def jsonline(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n"


def stripped(step):
    return {k: step[k] for k in ("id", "kind", "command", "resolver", "priority") if k in step}


def position(step, scene):
    origin = step.get("origin", {})
    site = origin.get("site")
    direct = origin.get("system") == "OTR" and origin.get("locator") == scene
    recorded = origin.get("system") == "original_evidence" and origin.get("coordinate") in ("TOB", "TOB_FILE")
    if (direct or recorded) and type(site) is int:
        return site
    if direct and isinstance(site, dict) and type(site.get("start", site.get("offset"))) is int:
        return site.get("start", site.get("offset"))
    return None


def manuscript(step, legacy):
    line = step.get("line_ref")
    if line and step.get("kind") == "line" and isinstance(legacy, dict):
        return legacy.get("legacy_scene_id"), line.get("seq"), line.get("lineno"), line.get("index")
    return None


def exact_media(catalog):
    output = defaultdict(list)
    media_index = read(catalog)
    pins = {}
    for reference in media_index["scenes"]:
        if reference["source"] != "OTR":
            continue
        path = DATA / reference["file"]
        pins[reference["scene"]] = digest(path)
        current = read(path)
        for row in current if isinstance(current, list) else current["assets"]:
            ref = row["reference"]
            if ref.get("use_id") is None or ref["source"] != "OTR" or ref["scene"] != reference["scene"]:
                continue
            output[ref["use_id"]].append(row)
    return output, pins


def library_calls():
    path = LIBRARY / "catalog.sqlite3"
    assert digest(path) == read(LIBRARY / "verification.json")["catalog_sha256"] == LIB_SHA
    result = {}
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        parts = defaultdict(dict)
        for canonical, piece, path, sha in db.execute("""
            SELECT p.canonical_id,p.part,o.relative_path,o.byte_sha256
            FROM asset_part p JOIN media_object o USING(object_id)
            WHERE EXISTS (SELECT 1 FROM asset_call
                          WHERE source='OTR' AND scope_status='selected' AND canonical_id=p.canonical_id)
        """):
            assert (LIBRARY / path).is_file()
            parts[canonical][piece] = sha
        for uid, scene, key, site, state, canonical in db.execute("""
            SELECT use_id,scene,asset_key,site_json,selection_status,canonical_id
            FROM asset_call WHERE source='OTR' AND scope_status='selected'
        """):
            assert canonical and canonical in parts
            result[uid] = (scene, key, json.loads(site), state, canonical, parts[canonical])
    return result


def audit_media(uses, calls, indexed, steps_by_scene):
    results = []
    assert set(uses) == set(calls)
    for use_id, src in uses.items():
        scene, key, site, state, canonical, parts = calls[use_id]
        assert (scene, key, site) == (src["scene"], src["asset_key"], src["site"])
        hits = []
        for row in indexed.get(use_id, []):
            ref = row["reference"]
            assert (ref["scene"], ref["asset_key"]) == (scene, key)
            actual = {}
            for slot, path in row.get("files", {}).items():
                if path.startswith("res://media/"):
                    file = DATA / path.removeprefix("res://")
                    stem = file.stem
                    actual[slot] = {"embedded_path": path, "loose_file_present": file.is_file(),
                                    "name_digest": stem if re.fullmatch("[0-9a-f]{64}", stem) else None}
            bound = bool(actual) and {name: item["name_digest"] for name, item in actual.items()} == parts
            hits.append({"step_id": ref.get("step_id"), "status": row.get("status"),
                         "default_step": ref.get("step_id") in steps_by_scene[scene],
                         "requires_native_dispatch": "native_dependency" in row,
                         "paths": actual, "r05_payload_names_match": bound})
        results.append({"source": "OTR", "scene": scene, "use_id": use_id, "r05_selection": state,
                        "r05_canonical_id": canonical, "installed_catalog_rows": hits})
    return results


def audit(verify):
    assert digest(INSTALL / "Wingless.pck") == PCK == read(FROZEN / "deployment-receipt.json")["pck_sha256"]
    assert digest(ORIGINAL / "r04/固定回执.json") == SOURCE_SHA
    runtime_sources = ("data_paths.gd", "session.gd", "session_cues.gd", "controls.gd", "presentation.gd",
                       "presentation_catalog.gd", "player.gd", "vendor/execution_store.gd", "chapter_av_restore.gd")
    source_text = {name: (RUNTIME / name).read_text(encoding="utf-8") for name in runtime_sources}
    assert 'EXECUTION_MANIFEST := "执行稿/r07/manifest.json"' in source_text["data_paths.gd"]
    assert 'const INDEX_FILE := "presentation-media-index-visual-v2.json"' in source_text["presentation_catalog.gd"]
    assert 'for row: Dictionary in scene.get("native_controls", [])' in source_text["controls.gd"]
    assert 'for step in scene.get("native_lines", [])' in source_text["vendor/execution_store.gd"]
    manifest = read(EXECUTION / "manifest.json")
    assert manifest["scene_tree_sha256"] == TREE
    installed = {e["scene"]: e for e in manifest["scenes"] if e["source"] == "OTR"}
    donor = read(DATA / "otr-cursor-receipts.json")
    for module in donor["modules"]:
        assert digest(DATA / module["file"]) == module["sha256"]
    exact_find = re.findall(r'_native\(loaded, "([^"]+)"\)', source_text["controls.gd"])
    assert set(exact_find) == {"native-15209", "r-aya-paired-05i-21940", "handoff-otr-01d-at-12480"}
    assert "亚衣闭幕的两处公共场正文及原回父位置仍需合成回执" in source_text["controls.gd"]
    overlay_files = re.findall(r'"([^"]+\.json)"', re.search(r"const FILES := (.+)", source_text["session_cues.gd"])[1])
    patched = Counter((s["source"], s["scene"]) for f in overlay_files for s in read(DATA / f)["scenes"])
    scope = {e["scene"]: e for e in rows(ORIGINAL / "r02/逐场索引.jsonl")}
    assert set(scope) == set(installed) and len(scope) == 62
    positions = defaultdict(list)
    for native in rows(ORIGINAL / "r02/逐位语义.jsonl"):
        positions[native["scene"]].append(native)
    control_audit = []
    per_scene = []
    steps_by_scene = {}
    for scene, row in scope.items():
        entry = installed[scene]
        path = EXECUTION / entry["file"]
        assert digest(path) == entry["sha256"]
        data = read(path)
        exact = defaultdict(list)
        related = {}
        appendices = defaultdict(list)
        grouped = {}
        for step in data["steps"]:
            step_id = step["id"]
            assert step_id not in grouped
            grouped[step_id] = step
            i = position(step, scene)
            if i is not None:
                exact[i].append(stripped(step))
            key = manuscript(step, data.get("text_source"))
            if key and key[0]:
                assert key not in related
                related[key] = step_id
        for field in ("native_controls", "native_lines", "native_menus", "native_prompts"):
            for item in data[field]:
                step = item.get("step", item)
                i = position(step, scene)
                if i is not None:
                    appendices[i].append({"field": field, **stripped(step),
                                          "named_lookup_in_controls": step["id"] in exact_find,
                                          "also_default_step": step["id"] in grouped})
        counts = Counter()
        for native in positions[scene]:
            pc = native["coordinate"]["start"]
            materials = native["asset_use_ids"]
            line = native["body_ref"] or (native["page_ref"] or {}).get("line_ref")
            key = (line["scene"], line["seq"], line["lineno"], line["index"]) if line else None
            player_line = related.get(key)
            if exact[pc]:
                status = "default_step_at_original_position"
            elif native["native"] == "literal" and player_line:
                status = "manuscript_line_projects_original_body"
            elif any(a["named_lookup_in_controls"] for a in appendices[pc]):
                status = "explicit_named_lookup"
            elif native["native"] == "terminator":
                status = "file_terminator"
            elif appendices[pc]:
                status = "appendix_only_at_this_position"
            else:
                status = "no_same_position_default_or_appendix"
            counts[status] += 1
            control_audit.append({"source": "OTR", "scene": scene, "coordinate": native["coordinate"],
                                  "operation": native["native"], "status": status,
                                  "current_step": exact[pc], "manuscript_step": player_line,
                                  "appendix": appendices[pc],
                                  "source_media_use_count": len(materials)})
        assert len(positions[scene]) == row["records"]
        steps_by_scene[scene] = set(grouped)
        per_scene.append({
            "source": "OTR", "scene": scene, "scope": row["scope"], "current_entry": data["entry"],
            "current_track_sha256": entry["sha256"], "source_records": row["records"],
            "statuses": counts, "loaded_cue_rows_from_patch_files": patched[("OTR", scene)],
            "current_production_fallbacks": sum(s.get("priority") == "production_fallback" for s in grouped.values()),
            "current_line_steps": sum(s.get("kind") == "line" for s in grouped.values()),
            "current_default_step_count": len(grouped),
            "registered_source_donor_file": any(x["scene"] == scene for x in donor["modules"]),
            "current_direct_dispatch_ids": [s["id"] for s in grouped.values() if s.get("kind") in ("branch", "dispatch", "return")],
        })
    assert len(control_audit) == 19652
    assets = {r["use_id"]: r for r in rows(ORIGINAL / "r02/素材用点.jsonl")}
    media_path = DATA / "presentation-media-index-visual-v2.json"
    indexed, media_pins = exact_media(media_path)
    results = audit_media(assets, library_calls(), indexed, steps_by_scene)
    report = {
        "method": "read_only_existing_install_consumption_audit",
        "installed_pck_sha256": PCK, "installed_scene_tree": TREE,
        "installed_manifest_sha256": digest(EXECUTION / "manifest.json"),
        "runtime_source_baseline": "build16 released source-input",
        "runtime_source_sha256": {name: digest(RUNTIME / name) for name in runtime_sources},
        "original_groundwork_r04_receipt_sha256": SOURCE_SHA, "library_r05_sha256": LIB_SHA,
        "current_media_index_sha256": digest(media_path), "installed_indexed_otr_scene_media_files": media_pins,
        "build16_named_native_lookup_ids": exact_find,
        "registered_donor_modules": len(donor["modules"]), "registered_donor_transitions": len(donor["transitions"]),
        "counts": {
            "scene_count": len(per_scene), "source_positions": len(control_audit),
            "source_statics_by_status": Counter(x["status"] for x in control_audit),
            "installed_production_fallbacks": sum(p["current_production_fallbacks"] for p in per_scene),
            "installed_otr_cue_patch_rows": sum(p["loaded_cue_rows_from_patch_files"] for p in per_scene),
            "library_approved_uses": len(assets), "with_installed_exact_row": sum(bool(r["installed_catalog_rows"]) for r in results),
            "with_direct_default_media_index_step": sum(any(r["default_step"] for r in a["installed_catalog_rows"]) for a in results),
            "with_names_matching_r05_payload": sum(any(r["r05_payload_names_match"] for r in a["installed_catalog_rows"]) for a in results),
        },
        "scope": "offline_dispatch_reachability_and_catalog_comparison_no_new_window_execution",
    }
    files = {
        "逐场消费差额.jsonl": "".join(map(jsonline, per_scene)),
        "逐位消费差额.jsonl": "".join(map(jsonline, control_audit)),
        "素材消费差额.jsonl": "".join(map(jsonline, results)),
    }
    report["outputs_sha256"] = {k: hashlib.sha256(v.encode()).hexdigest() for k, v in files.items()}
    files["固定回执.json"] = jsonline(report)
    for name, payload in files.items():
        raw = payload.encode("utf-8")
        if verify:
            assert (HERE / name).read_bytes() == raw, name
        else:
            with (HERE / name).open("xb") as stream:
                stream.write(raw)
    print(jsonline(report["counts"]).strip())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    audit(parser.parse_args().verify)
