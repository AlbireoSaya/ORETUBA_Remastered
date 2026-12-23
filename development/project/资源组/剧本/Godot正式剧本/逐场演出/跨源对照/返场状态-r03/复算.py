"""Recompute G850-aware restore evidence against build16 and r05."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import re
import sqlite3

HERE = Path(__file__).resolve().parent
R02 = HERE.with_name("返场状态-r02")
PRIOR_SHA = "710be0bee75dc1b79f30f291c91ae84ef5051c83919e50c3d201f7fc32ae044e"
PCM_SHA = "446506090173cfa4ff8ab99f63b43157007a0cf58ff75e24efdbd5bb7e6dedf3"
LEGACY_SE = re.compile(r"legacy_game:story_assets/se__ot_(se\d+[a-z]*\.ogg)", re.I)
CATALOG = "游戏资源库/五源定稿候选/r05"


def load_prior():
    spec = importlib.util.spec_from_file_location("restore_r02", R02 / "复算.py")
    r02 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(r02)
    payload = (R02 / "回执.json").read_bytes()
    assert sha256(payload).hexdigest() == PRIOR_SHA
    return r02, r02.prior_module(), json.loads(payload)


def source_key(asset):
    match = LEGACY_SE.fullmatch(asset or "")
    return "OT:SE.LPK/" + match[1].lower() if match else None


def g850_calls(base):
    path = base.SOURCE.parents[2] / CATALOG / "catalog.sqlite3"
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True) as db:
        db.row_factory = sqlite3.Row
        fields = ("call_id", "source", "scene", "use_id", "pc", "asset_key",
                  "kind", "role", "scope_status", "selection_status", "reason", "canonical_id")
        rows = []
        for row in db.execute(f"SELECT {', '.join(fields)}, original_ref_json FROM asset_call "
                              "WHERE use_id IS NULL ORDER BY source, scene, pc, call_id"):
            ref = json.loads(row["original_ref_json"])
            request = ref["request"]
            assert row["source"] == "OT" and row["kind"] == "audio" and row["role"] == "G850_line_sound"
            assert row["scope_status"] == "selected" and row["selection_status"] == "selected_original"
            assert request["pc"] == row["pc"] and request["asset_key"] == row["asset_key"]
            assert request["audio_slot"] == 7 and request["formal_use_id"] is None
            assert row["canonical_id"] and request["next_line_by_address"]
            rows.append({k: row[k] for k in fields} | {
                "line": request["next_line_by_address"], "original_slot": request["audio_slot"],
                "module_sha256": ref["source_sha256"],
            })
    assert len(rows) == 2321 and len({row["call_id"] for row in rows}) == len(rows)
    return path.relative_to(base.ROOT).as_posix(), rows


def installed_old_steps(base, prior, manifest):
    suppress = defaultdict(set)
    loader_path = base.PROGRAM / "session_cues.gd"
    loader = base.read(loader_path).decode("utf-8-sig")
    assert base.INPUTS[loader_path.relative_to(base.ROOT).as_posix()] == prior["input_sha256"][loader_path.relative_to(base.ROOT).as_posix()]
    assert 'const FILES := ["presentation-visual-chapter01-v2.json", "presentation-audio-chapter01.json"]' in loader
    entry_hashes = {(row["source"], row["scene"]): row["sha256"] for row in manifest["scenes"]}
    for leaf in ("presentation-visual-chapter01-v2.json", "presentation-audio-chapter01.json"):
        overlay = base.obj(base.DATA / leaf)
        assert overlay["scene_tree_sha256"] == manifest["scene_tree_sha256"]
        for patch in overlay["scenes"]:
            key = (patch["source"], patch["scene"])
            assert patch["scene_sha256"] == entry_hashes[key]
            suppress[key].update(patch["suppress"])

    result = defaultdict(list)
    scenes = set()
    for entry in manifest["scenes"]:
        if entry["source"] != "OT":
            continue
        scene = entry["scene"]
        scenes.add(scene)
        payload = base.read(base.R07 / entry["file"])
        assert sha256(payload).hexdigest() == entry["sha256"]
        next_line = None
        for step in reversed(json.loads(payload)["steps"]):
            if step["kind"] == "line":
                next_line = step["id"]
            if step.get("command") != "audio.se_play":
                continue
            key = source_key(step["media"].get("product_asset"))
            assert key and step["priority"] == "production_fallback"
            result[scene, key].append({
                "step": step["id"], "next_line": next_line,
                "suppressed_in_build16": step["id"] in suppress["OT", scene],
            })
    assert len(scenes) == 413 and sum(map(len, result.values())) == 3652
    return scenes, result


def compare_calls(source_rows, old_steps):
    records = []
    for source in source_rows:
        candidates = old_steps.get((source["scene"], source["asset_key"]), [])
        same_line = [row for row in candidates if row["next_line"] == source["line"]]
        if any(not row["suppressed_in_build16"] for row in same_line):
            result = "same_line_unsuppressed"
        elif same_line:
            result = "same_line_suppressed_only"
        elif candidates:
            result = "same_scene_other_line_only"
        else:
            result = "no_same_scene_named_fallback"
        records.append(source | {
            "static_join": result,
            "same_line_build16_actions": same_line,
            "other_line_build16_actions": [row for row in candidates if row["next_line"] != source["line"]],
        })
    return records


def check_g850_chain(r02, base, prior, records):
    original = base.original_ot("s01_02a.sob")
    lib = base.obj(base.SOURCE / "OT/各场/func_lib.json")
    rescue = next(row for row in records if row["pc"] == 36468 and row["scene"] == "s01_02a.sob")
    assert rescue["asset_key"] == "OT:SE.LPK/se815.ogg" and rescue["line"] == "line-833"
    original_row = next(row for row in original["g850_line_sound"] if row["pc"] == rescue["pc"])
    catalog = original_row["final_catalog"]
    assert catalog["call_id"] == rescue["call_id"] and catalog["canonical_id"] == rescue["canonical_id"]
    assert original["source_sha256"] == rescue["module_sha256"]
    assert catalog["original_ref"]["helper"]["sha256"] == lib["source_sha256"]

    native_ops = {row[0]: row for row in original["original_instructions"]}
    assert native_ops[36452][3] == 30 and [4, "module_buffer", 36468] in native_ops[36452][4][1][1]
    assert native_ops[36464][3] == 1
    assert native_ops[36468][3] == 31 and [0, "user_variable_record", 850] in native_ops[36468][4][1][1]
    sites = [36428, 36500, 36532]
    assert [base.call_at(original, pc)["function"] for pc in sites] == ["FUNC_LIB+11324", "H462", "FUNC_LIB+11324"]
    assert base.call_at(original, 36532)["stack_top_first"] == [0]
    lib_calls = {row["pc"]: row for row in lib["calls"]}
    targets = {24048: "H9", 24124: "H665", 24176: "H668", 26096: "H667"}
    assert all(lib_calls[pc]["function"] == name for pc, name in targets.items())
    assert lib_calls[24048]["stack_top_first"] == [2, 3]
    assert lib_calls[24176]["stack_top_first"] == [0, 7]
    assert lib_calls[26096]["stack_top_first"] == [7]
    assert [24008, 30, 24220] in lib["local_branch_sites_pc_op_target"]
    assert [24072, 30, 24208] in lib["local_branch_sites_pc_op_target"]
    assert [24208, 850, 0] in lib["global_writes_pc_var_value"]
    assert [26120, 850, 0] in lib["global_writes_pc_var_value"]

    line_935_writes = [row["pc"] for row in original["g850_line_sound"] if 40716 < row["pc"] <= 41128]
    assert line_935_writes == [] and base.line_pc(original, "line-935") == 41096
    assert base.call_at(original, 41128)["function"] == "FUNC_LIB+11324"
    assert [row["pc"] for row in original["g850_line_sound"] if row["asset_key"] == rescue["asset_key"]] == [36468]

    former = prior["OT_SE815_delta"]
    former["normal_dispatch"].pop("expected_SE815_start_requests_in_interval")
    former["normal_dispatch"].pop("original_SOB_CODE_calls")
    former["normal_dispatch"]["expected_legacy_stage87_requests_after_replacement"] = 0
    former["normal_dispatch"]["expected_original_slot7_starts"] = {
        "when_line830_wait_returns_zero_line833_wait_consumes_the_reservation_and_H9_allows": 1,
        "when_H9_returns_zero": 0,
        "when_previous_wait_returns_nonzero_and_script_takes_RET": 0,
    }
    path = base.SOURCE.parents[2] / CATALOG / catalog["parts"][0]["relative_path"]
    orig = base.read(path)
    legacy = base.read(base.DATA / former["old_bookmark_resume"]["match"]["file_path"].removeprefix("res://"))
    assert sha256(orig).hexdigest() == catalog["parts"][0]["byte_sha256"]
    assert legacy.startswith(orig) and len(legacy) == len(orig) + 14
    assert r02.vorbis_duration(orig)["final_granule"] == r02.vorbis_duration(legacy)["final_granule"] == 88192
    former["original_reservation"] = rescue | {
        "previous_line_wait": base.call_at(original, 36428),
        "SOB_CODE_previous_wait_zero_branch": native_ops[36452],
        "SOB_CODE_previous_wait_nonzero_return": native_ops[36464],
        "SOB_CODE_G850_write": native_ops[36468],
        "following_H462": base.call_at(original, 36500),
        "following_wait_consumes": base.call_at(original, 36532),
        "func_lib_read": catalog["original_ref"]["helper"]["read"],
        "func_lib_calls": [lib_calls[pc] for pc in targets],
        "branch_zero_unarmed": 24220,
        "branch_zero_H9_denied_clears_G850": 24208,
        "normal_completion_clears_G850": 26120,
        "gate_source": "OT_func_lib_SOB_CODE_fixed_static",
    }
    former["old_bookmark_resume"]["line935_original_registration_range"] = {
        "after_H462": 40716, "through_wait": 41128, "registered_G850_writes": line_935_writes,
    }
    resume = former["old_bookmark_resume"]
    resume.pop("expected_SE815_resume_requests_for_stated_snapshot")
    resume["expected_legacy_slot0_resume_requests_for_stated_snapshot_after_migration"] = 0
    resume["migration_scope"] = "exact_pre_repair_line935_slot0_snapshot_only"
    window_path = base.HOTFIX / "build-16-fast/result.json"
    window = base.obj(window_path)
    key = window_path.relative_to(base.ROOT).as_posix()
    assert base.INPUTS[key] == prior["input_sha256"][key]
    for sample, tracks in resume["existing_window_tracks"].items():
        assert window["visual_samples"][sample]["reference"] == resume["reference"]
        assert window["visual_samples"][sample]["sounds"] == tracks
    former["sound_content_identity"] = {
        "original_bytes": len(orig), "legacy_bytes": len(legacy),
        "original_is_full_legacy_prefix": True,
        "ffmpeg_PCM_sha256_reused_and_rerun": PCM_SHA,
        "canonical_byte_sha256": sha256(orig).hexdigest(),
    }
    return former


def snapshots(base, prior, g850_by_scene_key):
    def bookmarks(payload):
        history = payload["history"]
        if "bookmark" in payload:
            yield "slot", payload["bookmark"]
        for visit in history["visits"].values():
            yield "flow", base.unpack_bookmark(visit["bookmark"], history.get("parts", []))
        for row in history["rows"]:
            yield "log", base.unpack_bookmark(row["bookmark"], history.get("parts", []))

    media_index = base.obj(base.DATA / "presentation-media-index.json")
    locations = {(row["source"], row["scene"]): row["file"] for row in media_index["scenes"]}
    media_cache = {}

    def get_media(source, scene):
        pair = source, scene
        if pair not in media_cache:
            assets = defaultdict(set)
            if pair in locations:
                for sample in base.obj(base.DATA / locations[pair]):
                    ref = sample["reference"]
                    key = source_key(ref.get("product_asset"))
                    path = sample.get("files", {}).get("main")
                    if key and path:
                        assets[path].add(key)
            media_cache[pair] = assets
        return media_cache[pair]

    all_saves = [p for p in prior["input_sha256"] if p.endswith(".save")]
    assert len(all_saves) == 10
    total_inputs = []
    found_paths = {}
    for file in sorted(all_saves):
        saved, _ = base.save(base.ROOT / file)
        assert base.INPUTS[file] == prior["input_sha256"][file]
        counts = Counter()
        foreground = None
        for role, b in bookmarks(saved):
            counts[role] += 1
            ref = b["runtime"]["reference"]
            source, scene, step = (ref.get(key) for key in ("source", "scene", "step"))
            sounds = b["presentation"]["sounds"]
            if role == "slot":
                foreground = {"reference": ref, "sound_channels": sorted(sounds), "short_sound": []}
            for channel, sound in sounds.items():
                if not channel.startswith("se:"):
                    continue
                counts["short_sound"] += 1
                path = sound["path"]
                keys = sorted(get_media(source, scene).get(path, set()))
                possible = [r for key in keys for r in g850_by_scene_key.get((scene, key), [])]
                same_line = sorted(r["call_id"] for r in possible if r["line"] == step)
                grade = ("scene_line_asset" if same_line else "scene_asset_other_line" if possible else
                         "no_same_scene_G850_match" if keys else "legacy_file_not_resolved_locally")
                counts[grade] += 1
                signature = source, scene, step, channel, path
                if signature not in found_paths:
                    found_paths[signature] = {
                        "reference": ref, "channel": channel, "path": path, "classification": grade,
                        "legacy_asset_keys_in_this_scene": keys,
                        "g850_same_line": same_line,
                        "g850_other_lines": sorted(r["call_id"] for r in possible if r["line"] != step),
                        "observations": 0, "roles": set(),
                    }
                found_paths[signature]["observations"] += 1
                found_paths[signature]["roles"].add(role)
                if foreground is not None and role == "slot":
                    foreground["short_sound"].append({
                        "channel": channel, "classification": grade, "saved_position": sound["position"],
                        "g850_same_line": same_line, "g850_other_lines": found_paths[signature]["g850_other_lines"],
                    })
        total_inputs.append({"isolated_file": file, "counts": dict(counts), "slot_summary": foreground})
    rows = [r | {"roles": sorted(r["roles"])} for r in found_paths.values()]
    totals = Counter()
    for row in total_inputs:
        totals.update(row["counts"])
    return {"isolated_files": total_inputs, "checks_including_duplicate_historical_bookmarks": dict(totals)}, rows


def compact(payload):
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def pretty(payload):
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2) + "\n"


def main():
    r02, base, prior = load_prior()
    assert sha256(base.read(base.INSTALL / "Wingless.pck")).hexdigest() == base.PCK
    manifest = base.obj(base.R07 / "manifest.json")
    assert manifest["scene_tree_sha256"] == base.TREE
    catalog_path, source_rows = g850_calls(base)
    scenes, old_steps = installed_old_steps(base, prior, manifest)
    assert all(r["scene"] in scenes for r in source_rows)
    comparison = compare_calls(source_rows, old_steps)
    distribution = Counter(row["static_join"] for row in comparison)
    assert distribution == {"same_line_unsuppressed": 2223, "no_same_scene_named_fallback": 98}
    uniquely_joined = {step["step"] for row in comparison for step in row["same_line_build16_actions"]
                       if not step["suppressed_in_build16"]}
    assert len(uniquely_joined) == 2239
    family = defaultdict(list)
    for row in comparison:
        family[row["scene"], row["asset_key"]].append(row)

    se815 = check_g850_chain(r02, base, prior, comparison)
    reviewed_snapshots, snapshot_index = snapshots(base, prior, family)
    legacy04 = next(x["slot_summary"] for x in reviewed_snapshots["isolated_files"]
                    if x["isolated_file"].endswith("/legacy-seed/slot-04.a.save"))
    legacy06 = next(x["slot_summary"] for x in reviewed_snapshots["isolated_files"]
                    if x["isolated_file"].endswith("/legacy-seed/slot-06.a.save"))
    assert any(r["g850_same_line"] == ["g850:s01_02a.sob:14012:OT:SE.LPK/se623.ogg"] for r in legacy04["short_sound"])
    assert any(r["g850_other_lines"] == ["g850:s01_02a.sob:36468:OT:SE.LPK/se815.ogg"] for r in legacy06["short_sound"])

    family_text = "".join(compact(row) + "\n" for row in comparison)
    snapshots_text = "".join(compact(row) + "\n" for row in snapshot_index)
    new = {
        "schema": "wingless-restore-delta-r03",
        "r02_evidence_sha256": PRIOR_SHA,
        "supersedes": ["r02_OT_SE815_zero_original_request_in_830_to_833",
                       "r02_use_id_presence_as_source_audio_existence_test"],
        "pck_sha256": base.PCK, "scene_tree_sha256": base.TREE,
        "OT_SE815_delta": se815,
        "whole_G850_family": {
            "r05_catalog": catalog_path, "source_projection_sha256": sha256(compact(source_rows).encode()).hexdigest(),
            "calls": len(source_rows), "scenes": len({r["scene"] for r in source_rows}),
            "asset_keys": len({r["asset_key"] for r in source_rows}),
            "canonical_assets": len({r["canonical_id"] for r in source_rows}),
            "by_selection_reason": dict(Counter(r["reason"] for r in source_rows)),
            "installed_OT_docs": len(scenes), "installed_old_SE_steps": sum(map(len, old_steps.values())),
            "static_candidate_distribution": dict(distribution),
            "distinct_unsuppressed_same_line_old_actions": len(uniquely_joined),
            "runtime_submission_or_audibility_assessed_by_bulk_join": False,
        },
        "isolation_recheck": reviewed_snapshots,
        "reused_r02_sections": ["OT_first_line_log", "OT_menu_slot", "OT_branch_flow", "OTV_J2", "OTR_01D", "NP", "OTA_50_1"],
        "new_inputs_sha256": base.INPUTS,
        "table_sha256": {
            "G850回退对照.jsonl": sha256(family_text.encode()).hexdigest(),
            "隔离快照原位重查.jsonl": sha256(snapshots_text.encode()).hexdigest(),
        },
    }
    return {"回执.json": pretty(new), "G850回退对照.jsonl": family_text, "隔离快照原位重查.jsonl": snapshots_text}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    for name, data in main().items():
        path = HERE / name
        if args.write:
            with path.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(data)
        else:
            assert path.read_text(encoding="utf-8") == data, name
    print("G850 family, isolated restore states, and build16 evidence match.")
