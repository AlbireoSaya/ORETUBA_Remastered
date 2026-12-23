"""Verify the installed build16 and OTV bindings in the current frozen catalog r05."""
import argparse
from collections import Counter
from contextlib import closing
from pathlib import Path, PurePosixPath
import json
import re
import sqlite3

from PIL import Image
from hashlib import sha256

from 复算 import (
    HERE, LIBRARY_HASH, MEDIA, OTV, WORKSPACE, compact, digest, emit,
    frozen_calls, join_media, relative_workspace, unpack,
)


ROOT = WORKSPACE / "临时/Godot-r07-program-release-hotfix-r06"
CURRENT_MEDIA = MEDIA.parent / "r05"
CURRENT_LIBRARY_HASH = "42ff4111be163ff405ac681f357e6800e953048e90f96c2c33812961622aaf93"
BUILD = ROOT / "build-16"
PROJECT = BUILD / "project"
INSTALL = WORKSPACE / "成品/我们没有翅膀_Godot试玩"
DATA = INSTALL / "formal_data"
RUNTIME = DATA / "执行稿/r07"
OLD_PLAN = OTV.parents[1] / "素材引用/正式运行素材计划-r05.json"
R03_HASH = "8f02ab50126103686cb53d8dc081e48b745cc42cec8e1733b4b716afe617abb7"
SOURCE_CONTRACT_HASH = "e9b711002e72b2330fc61af8c5d8ef1d9189bf5670d050f3547b43928dbddd6f"
PLAN_HASH = "3b2866b2fddf4e2a6c51b9199e61c0b7714c21e0edd90e5ff1b3484fa8ea86b2"
MANIFEST_HASH = "7471d9d09bde0336a5f4d36472a1c8caad5728f05de3de4a237e951b1fd98f69"
MEDIA_INDEX_HASH = "55f69d35167a72ea10e2cc041055161771d9841774bba1b4a941b8b1c7a0eed2"
INSTALLED_FILM_CONTRACT_HASH = "59fed3658ab95adde761e19d091cf2e412b97919430380c14d94af3749c3c857"
RUNTIME_HASHES = {
    "Wingless.exe": "d34d36f3be1a6c49c56525ae86469b92e4f417ddf0b43cf00dd80c385c4b0562",
    "Wingless.pck": "a2f672477a0937ead298b40185714135eb43a4a17c6c39566b41f2690aea0845",
}
RESOLVERS = {
    "otv.j2_handoff_or_ot_return": ("OT", "s01_14j2.sob", "OT:s01_14j2.sob@SOB_CODE:6644:handoff"),
    "otv.j2_donor_tail": ("OTV", "S01_14J2", "host-otv.j2_donor_tail"),
    "otv.misaki_next": ("OTV", "M09_01", "host-otv.misaki_next"),
    "otv.misaki_empty_stack_end": ("OTV", "M09_02", "host-otv.misaki_empty_stack_end"),
}
GEOMETRY = (
    "native_size", "native_origin", "native_bindings", "raster_size",
    "texture_scale", "video_fit", "preserve_video_aspect",
)
SAMPLES = {84540, 84563, 85370, 85371, 550767, 550769, 556880, 580523}


def evidence(path, expected=None):
    fingerprint = digest(path)
    assert expected is None or fingerprint == expected, path
    return {"path": relative_workspace(path), "sha256": fingerprint}


def read_packaged_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def freeze_host():
    source_list_file = BUILD / "formal-source-sha256.json"
    source_list = read_packaged_json(source_list_file)
    assert len(source_list) == 116
    for member in source_list:
        evidence(PROJECT / member["File"], member["SHA256"])
    runtime_list_file = BUILD / "runtime-sha256.json"
    indexed = {row["File"]: row["SHA256"] for row in read_packaged_json(runtime_list_file)}
    assert {name: indexed[name] for name in RUNTIME_HASHES} == RUNTIME_HASHES
    files = [evidence(INSTALL / name, sha) for name, sha in RUNTIME_HASHES.items()]
    receipt_file = ROOT / "deployment-receipt.json"
    receipt = read_packaged_json(receipt_file)
    assert Path(receipt["install"]).resolve() == INSTALL.resolve()
    assert receipt["pck_sha256"] == RUNTIME_HASHES["Wingless.pck"]
    runner = ROOT / "build-16-runner.log"
    runner_text = runner.read_text(encoding="utf-8-sig")
    assert all(sha in runner_text for sha in RUNTIME_HASHES.values())
    assert "FORMAL_SMOKE_OK r07-visual-three" in runner_text
    return {
        "published_members": files, "build_snapshot_list": evidence(source_list_file),
        "build_snapshot_verified_files": len(source_list), "runtime_checksum_list": evidence(runtime_list_file),
        "deployment_receipt": evidence(receipt_file), "observed_runner": evidence(runner),
        "observed_runner_scope": "OT r07-visual-three; no OTV route execution claimed",
    }


def freeze_loaded_scenes(source_contract):
    manifest_path = RUNTIME / "manifest.json"
    manifest_entry = evidence(manifest_path, MANIFEST_HASH)
    manifest = unpack(manifest_path)
    assert manifest["scene_tree_sha256"] == source_contract["r07_scene_tree_sha256"]
    formal = PROJECT / "formal"
    cues_text = (formal / "session_cues.gd").read_text(encoding="utf-8")
    cue_files = json.loads(re.search(r"const FILES := (\[.*\])", cues_text)[1])
    assert len(cue_files) == 2
    overlays = []
    for leaf in cue_files:
        path = DATA / leaf
        doc = read_packaged_json(path)
        assert doc["schema"] == "wingless-cue-overlay/1"
        assert doc["scene_tree_sha256"] == manifest["scene_tree_sha256"]
        manifest_sites = {(ref["source"], ref["scene"]): ref["sha256"] for ref in manifest["scenes"]}
        scenes = [[row["source"], row["scene"]] for row in doc["scenes"]]
        assert all(source == "OT" for source, _ in scenes)
        assert all(manifest_sites[(row["source"], row["scene"])] == row["scene_sha256"] for row in doc["scenes"])
        overlays.append({**evidence(path), "scenes": scenes})

    source_scenes = set()
    resolvers = {}
    default_counts = Counter()
    default_positions = []
    for row in manifest["scenes"]:
        source, scene = row["source"], row["scene"]
        if source != "OTV" and (source, scene) != ("OT", "s01_14j2.sob"):
            continue
        path = RUNTIME / row["file"]
        identity = evidence(path, row["sha256"])
        doc = unpack(path)
        steps = doc["steps"]
        for step in steps:
            resolver = step.get("resolver", "")
            if resolver.startswith("otv."):
                assert RESOLVERS[resolver] == (source, scene, step["id"])
                assert resolver not in resolvers
                resolvers[resolver] = {
                    "source": source, "scene": scene, "step": step["id"], "kind": step["kind"],
                    "candidate_sites": step.get("args", {}).get("required_sites", []),
                    "data": identity,
                }
        if source != "OTV" or scene == "S01_14J2":
            continue
        source_scenes.add(scene)
        assert doc["entry"].startswith("g08:")
        default_counts.update(step["kind"] for step in steps)
        assert all(step.get("wait", "none") == "none" for step in steps if step["kind"] == "action")
        assert all("voice_gate" not in step for step in steps if step["kind"] == "line")
        assert not any(step["id"].startswith("native-") for step in steps)
        default_positions.append({"scene": scene, "entry": doc["entry"], "data": identity})

    assert len(source_scenes) == 27 and resolvers.keys() == RESOLVERS.keys()
    assert default_counts == {"action": 1813, "dispatch": 1, "jump": 25, "line": 4323, "return": 1}
    donor = resolvers["otv.j2_donor_tail"]
    doc = unpack(WORKSPACE / donor["data"]["path"])
    required = set(donor["candidate_sites"])
    side_actions = [row["step"] for row in doc["native_controls"] if row["order"] in required]
    assert len(side_actions) == len(required) == 11
    donor["selected_controls"] = [
        {"step": row["id"], "command": row["command"]} for row in side_actions
    ]
    passed = [row["id"] for row in side_actions if row["command"] not in {"flow.scene_next", "flow.label"}]
    presentation = (formal / "presentation.gd").read_text("utf-8")
    assert len(passed) == 9 and all(f'"{step}"' in presentation for step in passed)
    donor["passed_to_donor_tail"] = passed
    return {
        "manifest": manifest_entry, "session_cues": overlays, "resolver_sites": resolvers,
        "body_default_entries": default_positions, "body_default_steps": dict(default_counts),
        "normal_body_default_native_steps": 0,
    }


def load_reference_calls(receipt):
    calls, parts = frozen_calls()
    checked_paths = set()
    known, voicing, dynamic, source_scenes = {}, {}, [], []
    for path in sorted((HERE / "场景").glob("*.json")):
        scene = path.stem
        scene_leaf = f"场景/{path.name}"
        review_input = evidence(path, receipt["outputs_sha256"][scene_leaf])
        coordinate_file = OTV / "场景" / f"{scene}.json"
        source_scenes.append({"scene": scene, "r03": review_input, "source_geometry": evidence(coordinate_file)})
        original_positions = {row["coordinate"]["start"]: row for row in unpack(coordinate_file)["calls"]}
        for record in unpack(path)["records"]:
            start = record["site"]["byte"][0]
            original = original_positions[start]
            assert original["coordinate"]["sha256"] == record["site"]["sha256"], (scene, start)
            attached_use_ids = []
            for use in record["uses"]:
                use_id = use["use_id"]
                assert use == join_media(scene, use, calls, parts, checked_paths), (scene, use_id)
                if use["asset_key"] is None:
                    dynamic.append(use_id)
                    continue
                assert use_id not in known
                known[use_id] = (scene, start, use, original["geometry"])
                attached_use_ids.append(use_id)
            body = record["body_reference"]
            observation = record["observation"]
            if body and observation["cue"] is not None:
                voicing[(scene, body["seq"])] = (observation["cue"], attached_use_ids)
    assert len(source_scenes) == 28 and len(known) == 12395 and len(dynamic) == len(set(dynamic)) == 23012
    assert len(checked_paths) == 1828 and len(voicing) == 1386
    return known, voicing, source_scenes


def media_groups(path):
    known, voice, fallback = {}, {}, []
    for row in read_packaged_json(path)["assets"]:
        ref = row["reference"]
        if ref["source"] != "OTV":
            continue
        if "use_id" in ref:
            assert ref["use_id"] not in known
            known[ref["use_id"]] = row
        elif "legacy_seq" in ref:
            key = ref["scene"], ref["legacy_seq"]
            assert key not in voice
            voice[key] = row
        else:
            assert "product_asset" in ref, ref
            fallback.append(ref)
    assert (len(known), len(voice), len(fallback)) == (12395, 1386, 1549)
    return known, voice, fallback


def parsed_files(paths):
    parts = {}
    for part, path in paths.items():
        assert path.startswith("res://media/"), path
        relative = PurePosixPath(path.removeprefix("res://"))
        assert relative.stem.startswith(relative.parent.name), path
        assert re.fullmatch(r"[0-9a-f]{64}", relative.stem), path
        local = DATA / relative
        assert local.is_file(), local
        parts[part] = local
    return parts


def compare_catalog_releases():
    queries = {
        "original_uses": "SELECT * FROM asset_call WHERE source='OTV' AND use_id IS NOT NULL ORDER BY use_id",
        "aliases": "SELECT * FROM asset_alias WHERE source='OTV' ORDER BY asset_key",
        "approved_movies": "SELECT * FROM approved_movie WHERE source='OTV' ORDER BY asset_key",
        "assets": (
            "SELECT DISTINCT a.* FROM asset_call c JOIN canonical_asset a USING(canonical_id) "
            "WHERE c.source='OTV' ORDER BY a.canonical_id"
        ),
        "objects_and_parts": (
            "SELECT DISTINCT p.canonical_id,p.part,o.* FROM asset_call c "
            "JOIN asset_part p USING(canonical_id) JOIN media_object o USING(object_id) "
            "WHERE c.source='OTV' ORDER BY p.canonical_id,p.part"
        ),
    }
    databases = [folder / "catalog.sqlite3" for folder in (MEDIA, CURRENT_MEDIA)]
    compared = {}
    with (
        closing(sqlite3.connect(databases[0].as_uri() + "?mode=ro&immutable=1", uri=True)) as old,
        closing(sqlite3.connect(databases[1].as_uri() + "?mode=ro&immutable=1", uri=True)) as current,
    ):
        for label, sql in queries.items():
            prior_rows = old.execute(sql).fetchall()
            reviewed_rows = current.execute(sql).fetchall()
            assert prior_rows == reviewed_rows, label
            compared[label] = len(reviewed_rows)
        assert compared["original_uses"] == 35744
        object_rows = current.execute(
            "SELECT DISTINCT o.relative_path,o.bytes FROM asset_call c "
            "JOIN asset_part p USING(canonical_id) JOIN media_object o USING(object_id) "
            "WHERE c.source='OTV'"
        ).fetchall()
    assert len(object_rows) == 1828
    for relative, size in object_rows:
        path = (CURRENT_MEDIA / relative).resolve()
        assert path.is_relative_to(CURRENT_MEDIA.resolve()) and path.stat().st_size == size, relative
    for leaf in ("verification.json", "evidence-verification.json"):
        assert unpack(CURRENT_MEDIA / leaf)["catalog_sha256"] == CURRENT_LIBRARY_HASH
    return {"prior_r03_catalog_sha256": LIBRARY_HASH, "checked_rows_per_side": compared,
            "checked_current_catalog_entity_sizes": len(object_rows), "changed_rows": 0}


def file_sha_ids(parts):
    return {part: path.stem for part, path in parts.items()}


def geometry_snapshot(row):
    raw = row.get("geometry") or {}
    return {key: val for key in GEOMETRY if (val := raw.get(key)) not in (None, [], {}, [None, None])}


def rgba_hash(path):
    with Image.open(path) as image:
        rgba = image.convert("RGBA")
        return {"size": list(rgba.size), "rgba_sha256": sha256(rgba.tobytes()).hexdigest()}


def compare_assets(known, planned, installed):
    assert known.keys() == planned.keys() == installed.keys()
    classes, geometry_totals = Counter(), Counter()
    differences, samples, matching_rgba = [], [], {}
    for use_id, (scene, start, use, original_geom) in sorted(known.items()):
        plan_row, installed_row = planned[use_id], installed[use_id]
        final = use["final_catalog_selection"]
        site = {"source": "OTV", "scene": scene, "asset_key": use["asset_key"],
                "use_id": use_id, "step_id": f"native-{start}"}
        assert all(plan_row["reference"][k] == v and installed_row["reference"][k] == v for k, v in site.items())
        old_sha = {part: row["sha256"] for part, row in plan_row["resolved"]["files"].items()}
        install_paths = parsed_files(installed_row.get("files") or {})
        install_sha = file_sha_ids(install_paths)
        final_sha = {row["part"]: row["byte_sha256"] for row in final["objects"]}
        plan_shape, install_shape, final_shape = map(geometry_snapshot, (plan_row, installed_row, final))
        for key in GEOMETRY:
            first, middle, last = (item.get(key) for item in (plan_shape, install_shape, final_shape))
            geometry_totals[(key, "legacy_plan_r05", relation(first, last))] += 1
            geometry_totals[(key, "build16", relation(middle, last))] += 1
        assert plan_shape.get("native_size") == install_shape.get("native_size") == final_shape.get("native_size")
        status = final["status"]
        if status == "selected_source_data":
            category = "source_data_requires_adapter"
            assert old_sha == final_sha and not install_sha and installed_row["status"] == "adapter_required"
        elif status == "selected_user_movie":
            category = "same_approved_movie_in_install_changed_from_plan"
            assert old_sha != final_sha and install_sha == final_sha
            old_raster, final_raster = plan_shape["raster_size"], final_shape["raster_size"]
            assert old_raster == [960, 544] and final_raster == [1920, 1080]
        elif old_sha == final_sha == install_sha:
            category = "exact_installed_bytes"
        elif status == "selected_hd":
            category = "final_hd_not_in_this_use_slot"
            assert old_sha == install_sha
            base, raster, scale = (final_shape[key] for key in ("native_size", "raster_size", "texture_scale"))
            assert raster == [round(a * b) for a, b in zip(base, scale, strict=True)]
        else:
            category = "equivalent_original_rgba_other_container"
            assert status == "selected_original" and site["asset_key"] == "CG.cpk::BG_BLACK.png"
            assert final_shape == install_shape == plan_shape
            assert old_sha == install_sha and final_sha.keys() == install_sha.keys() == {"main"}
            pair = install_sha["main"], final_sha["main"]
            if pair not in matching_rgba:
                final_path = CURRENT_MEDIA / final["objects"][0]["relative_path"]
                evidence(install_paths["main"], pair[0])
                evidence(final_path, pair[1])
                decoded = rgba_hash(final_path)
                assert decoded == rgba_hash(install_paths["main"])
                matching_rgba[pair] = decoded
        classes[(status, category)] += 1
        if category != "exact_installed_bytes" or use_id in SAMPLES:
            record = {
                **site, "original_site": use["site"], "original_geometry": original_geom,
                "classification": category, "frozen_catalog_r05": final,
                "comparison_only": {"legacy_plan_r05_parts_sha256": old_sha, "build16_parts_sha256": install_sha,
                                    "legacy_plan_r05_geometry": plan_shape, "build16_geometry": install_shape},
            }
            if category != "exact_installed_bytes":
                differences.append(record)
            if use_id in SAMPLES:
                checks = {part: evidence(path, install_sha[part]) for part, path in install_paths.items()}
                for obj in final["objects"]:
                    assert digest(CURRENT_MEDIA / obj["relative_path"]) == obj["byte_sha256"]
                samples.append({**record, "installed_bytes_readback": checks})
    assert len(differences) == 1302 and len(samples) == len(SAMPLES) and len(matching_rgba) == 1
    return {
        "status_counts": [{"catalog_status": status, "comparison": cat, "calls": count}
                          for (status, cat), count in sorted(classes.items())],
        "geometry_counts": [{"field": key, "compare_to_frozen_catalog_r05": source, "relation": state, "calls": count}
                            for (key, source, state), count in sorted(geometry_totals.items())],
        "same_rgba_one_pair": [
            {"build16_byte_sha256": old, "frozen_catalog_r05_byte_sha256": final, **rgba}
            for (old, final), rgba in matching_rgba.items()
        ],
        "differences": differences, "samples": samples,
    }


def relation(a, b):
    if a is None:
        return "both_empty" if b is None else "r02_only"
    if b is None:
        return "old_only"
    return "equal" if a == b else "changed"


def compare_voice(known, native_voices, planned, installed):
    assert native_voices.keys() == planned.keys() == installed.keys()
    staged_counter = Counter()
    for (scene, seq), (cue, at_sentence) in native_voices.items():
        p, b = planned[(scene, seq)], installed[(scene, seq)]
        ref = p["reference"]
        assert all(ref[key] == value for key, value in b["reference"].items())
        assert int(ref["voice_request"]) == cue
        voice_uses = {known[use_id][2]["condition"]: use_id for use_id in at_sentence
                      if known[use_id][2]["asset_key"] == ref["asset_key"]}
        assert voice_uses.keys() == {"group 0 enabled and Message voice gate passes",
                                     "voiced record was entered in backlog and player selects replay"}
        assert set(ref["voice_use_ids"]) == set(voice_uses.values())
        play = voice_uses["group 0 enabled and Message voice gate passes"]
        final = known[play][2]["final_catalog_selection"]
        frozen_sha = {obj["part"]: obj["byte_sha256"] for obj in final["objects"]}
        active = file_sha_ids(parsed_files(b.get("files") or {}))
        staged_counter["same_final_audio" if active == frozen_sha else "other"] += 1
        assert ref["asset_key"] == known[play][2]["asset_key"]
    assert staged_counter == {"same_final_audio": 1386}, staged_counter
    return dict(staged_counter)


def verify_movie(known, build_media):
    assert not (DATA / "presentation-movies.json").exists()
    contract_file = DATA / "影片合同-r01.json"
    contract_evidence = evidence(contract_file, INSTALLED_FILM_CONTRACT_HASH)
    side_host = (PROJECT / "formal/side_host.gd").read_text(encoding="utf-8")
    required_hash = re.search(r'const FILM_CONTRACT_SHA := "([0-9a-f]{64})"', side_host)[1]
    assert required_hash != contract_evidence["sha256"]
    contract = read_packaged_json(contract_file)["entries"]["otv.misaki.ed"]
    scene, start, use, _ = known[556880]
    assert contract["trigger"]["scene"] == scene and contract["trigger"]["site"] == start
    assert contract["media"]["asset_key"] == use["asset_key"] and contract["media"]["use_id"] == use["use_id"]
    assert contract["media"]["raw_sha256"] == "18d19ea967404ecc8d6896ff1438c55037c1bdc82ea6935945c808be5152cf59"
    final, = use["final_catalog_selection"]["objects"]
    movie_file = DATA / "oped-resources.json"
    found = read_packaged_json(movie_file)
    row, = (row for row in found["movies"] if row["source"] == "OTV" and row["asset_key"] == use["asset_key"])
    assert final["byte_sha256"] == row["sha256"] == row["source_movie_sha256"]
    assert row["resource_path"] == build_media[556880]["files"]["main"]
    assert row["raster_size"] == [1920, 1080] and row["video_fit"] == "contain"
    assert not row["runtime_verified"] and not (DATA / row["fallback_resource_path"].removeprefix("res://")).exists()
    return {
        "active_movie_manifest": evidence(movie_file), "rejected_installed_film_contract": contract_evidence,
        "host_required_film_contract_sha256": required_hash,
        "resolver_supplies_original_site_metadata": False,
        "resolver_exact_identity_without_contract": {"source": "OTV", "asset_key": use["asset_key"], "use_id": 556880},
        "file_sha256": final["byte_sha256"], "observed_install_file_sha256": digest(DATA / row["file_relative_path"]),
        "source_usm_sha256": contract["media"]["raw_sha256"], "use_id": 556880,
        "video_fit_in_host": "presentation_movie._fit: uniform min(scale_x, scale_y)",
        "ogv_fallback_present": False, "runtime_verified": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Write a new frozen audit file once.")
    args = parser.parse_args()
    r03_receipt = HERE / "回执.json"
    source_contract = HERE / "统一编译源合同-r01.json"
    installed_media = DATA / "media-resources.json"
    data_inputs = {
        "r03_receipt": evidence(r03_receipt, R03_HASH),
        "r07_source_contract": evidence(source_contract, SOURCE_CONTRACT_HASH),
        "r05_reference_plan": evidence(OLD_PLAN, PLAN_HASH),
        "build16_installed_media_manifest": evidence(installed_media, MEDIA_INDEX_HASH),
        "sole_approved_catalog": evidence(CURRENT_MEDIA / "catalog.sqlite3", CURRENT_LIBRARY_HASH),
    }
    host = freeze_host()
    effective = freeze_loaded_scenes(unpack(source_contract))
    catalog_equivalence = compare_catalog_releases()
    known, native_voices, scenes = load_reference_calls(unpack(r03_receipt))
    planned, planned_voices, plan_fallback = media_groups(OLD_PLAN)
    installed, installed_voices, install_fallback = media_groups(installed_media)
    assert plan_fallback == install_fallback
    result = {
        "release": "otv-build16-host-and-media-audit-r01",
        "inputs": data_inputs, "installed_build": host, "session_and_special_dispatch": effective,
        "media": {
            "source_scene_files": scenes, "known_source_uses": len(known), "dynamic_without_fixed_key": 23012,
            "catalog_r02_to_r05": catalog_equivalence,
            **compare_assets(known, planned, installed), "legacy_voice_aliases": compare_voice(
                known, native_voices, planned_voices, installed_voices,
            ),
            "legacy_product_only_excluded_from_final_selection": len(install_fallback),
            "movie": verify_movie(known, installed),
        },
    }
    assert result["media"]["movie"]["observed_install_file_sha256"] == result["media"]["movie"]["file_sha256"]
    fingerprint = emit("build16宿主与素材对照-r01.json", compact(result) + "\n", args.write)
    print(fingerprint)


if __name__ == "__main__":
    main()
