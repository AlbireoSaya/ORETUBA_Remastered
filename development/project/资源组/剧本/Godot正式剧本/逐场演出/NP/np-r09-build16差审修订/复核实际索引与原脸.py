"""Recheck the live build16 catalog and the three A01_B0 face frames."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
NP = HERE.parent
R08 = NP / "np-r08-build16路线对账"
sys.path.insert(0, str(R08))
from 复算短篇对账 import BUILD, DATA, NATIVE, PACK, ROOT, digest, group_by_scene, json_lines, project_ref, read, scene_compare

FROZEN_R08_SHA = "8d6cb5a1270d0a896894602e67e987ecda7c3f5f1c0a27dc87732d33a9360607"
LIVE_INDEX_SHA = "caf39cc107097df2e3f5cf7bc6bed92bba69094a330be4350a682fdd29be875f"
OFFICIAL_FACE_RECEIPT_SHA = "c9cf9ca9c83a2b5c25ae043d79207aa0c17fd1804c7410e202cfbc81baaaf04b"
REVIEW_R08_SHA = "b4a8f642c846235fd623ef4c64fb00ab368345549ceffc679ac230237c4cd59c"


def check_frozen_r08():
    manifest = R08 / "交付文件.sha256.txt"
    assert digest(manifest) == FROZEN_R08_SHA
    for line in manifest.read_text("utf-8").splitlines():
        expected, file = line.split("  ", 1)
        assert digest(R08 / file) == expected, file
    return project_ref(manifest, FROZEN_R08_SHA)


def index_for_build():
    host = BUILD / "project/formal/presentation_catalog.gd"
    host_hash = next(x["SHA256"].lower() for x in read(BUILD / "formal-source-sha256.json")
                     if x["File"].replace(chr(92), "/") == "formal/presentation_catalog.gd")
    source = host.read_text("utf-8")
    match = re.search(r'^const INDEX_FILE := "([^"]+)"$', source, re.MULTILINE)
    assert match is not None
    spec = DATA / match[1]
    assert spec.name == "presentation-media-index-visual-v2.json"
    assert "root.path_join(INDEX_FILE)" in source
    other = DATA / "presentation-media-index.json"
    return {
        "host_catalog": project_ref(host, host_hash),
        "host_catalog_index_constant_line": source[:match.start()].count("\n") + 1,
        "installed_active_index": project_ref(spec, LIVE_INDEX_SHA),
        "installed_historical_index": project_ref(other),
    }, spec, other


def compare_install_indexes():
    index, runtime_path, historical_path = index_for_build()
    actual, earlier = read(runtime_path), read(historical_path)
    for collection in (actual, earlier):
        assert collection["schema"] == "presentation-media-scenes/1"
    assert actual["source_manifest_sha256"] == earlier["source_manifest_sha256"]
    current = {r["scene"]: r for r in actual["scenes"] if r["source"] == "NP"}
    legacy = {r["scene"]: r for r in earlier["scenes"] if r["source"] == "NP"}
    assert set(current) == set(legacy) and len(current) == 27
    assert sum(r["assets"] for r in current.values()) == 2646

    sha_comp = {}
    for scene, row in sorted(current.items()):
        old_row = legacy[scene]
        new_file, old_file = DATA / row["file"], DATA / old_row["file"]
        assert len(read(new_file)) == row["assets"]
        assert len(read(old_file)) == old_row["assets"]
        old_ref, new_ref = project_ref(old_file), project_ref(new_file)
        assert row == old_row and old_ref == new_ref, (scene, row, old_row)
        sha_comp[scene] = {"index_row": row, "resolved_shard": new_ref,
                           "same_row": row == old_row, "same_file_content": new_ref == old_ref}

    known = read(R08 / "范围与固定入口.json")
    for pin in known["baseline"].values():
        assert project_ref(ROOT / pin["path"], pin["sha256"]) == pin
    manifest_path = PACK / "manifest.json"
    assert project_ref(manifest_path) == known["execution_manifest"]
    frozen_scenes = {r["scene"]: r for r in json_lines(R08 / "逐场对照.jsonl")}
    frozen_sites = group_by_scene(json_lines(R08 / "原位差量.jsonl"))
    frozen_assets = group_by_scene(json_lines(R08 / "素材用点对照.jsonl"))
    source_voices = group_by_scene(json_lines(NATIVE / "原语音用点.jsonl"))
    counts = defaultdict(int)
    vacant = []
    for item in read(manifest_path)["scenes"]:
        if item["source"] != "NP":
            continue
        scene = item["scene"]
        tag = scene.split(":")[-1]
        original = read(NATIVE / "各场" / (tag + ".json"))
        assets = {}
        for row in frozen_assets[scene]:
            assets[row["use_id"]] = {k: v for k, v in row.items() if k not in ("use_id", "installed_exact_rows")}
        scene_card, placements, materials = scene_compare(item, current.get(scene), original, source_voices[scene], assets)
        assert (frozen_scenes[scene], frozen_sites[scene], frozen_assets[scene]) == (scene_card, placements, materials), scene
        counts["installed_scene_cards"] += 1
        counts["source_sites"] += len(placements)
        counts["r05_asset_uses"] += len(materials)
        if scene not in current:
            vacant.append(scene)
    assert dict(counts) == {"installed_scene_cards": 32, "source_sites": 3901, "r05_asset_uses": 2388}
    return {
        **index, "all_source_index_counts": {"active": actual["assets"], "historical": earlier["assets"]},
        "np_source_shards": sha_comp, "np_shard_count": len(sha_comp), "np_registered_media_rows": 2646,
        "np_execution_scenes_without_media_index_row": vacant, "recalculated_against_active_index": dict(counts),
        "np_content_delta_between_indices": {"shard_rows": 0, "scene_cards": 0, "source_sites": 0, "r05_asset_uses": 0},
    }


def compare_face_frames():
    pair = NP / "np-r05-原作实录"
    script = pair / "核对A01B0首组画音.py"
    expected = pair / "A01_B0首组画音复核.json"
    assert digest(expected) == OFFICIAL_FACE_RECEIPT_SHA
    result = subprocess.run([sys.executable, "-B", "-X", "utf8", str(script)],
                            capture_output=True, text=True, encoding="utf-8", check=True, timeout=120)
    verification = json.loads(result.stdout)
    assert verification["report_sha256"] == OFFICIAL_FACE_RECEIPT_SHA
    assert verification["matching_face_assets"] == 3
    tracks = {(row["scene"], row["source"].get("CODE")): row for row in json_lines(R08 / "原位差量.jsonl")}
    uses = {row["use_id"]: row for row in json_lines(NATIVE / "原位素材用点.jsonl")}
    scene = "np-v101-bgi1539:data01100.arc:a01_b0"
    missing_voices = {r["following_print"]["site"]["CODE"]: r for r in json_lines(NATIVE / "原语音用点.jsonl")
                      if r["scene"] == scene and r["following_print"]}
    fixes = []
    for observed, code, use_id, texture in zip(read(expected)["visual_observations"],
                                               (1292, 1576, 1860), (716843, 716844, 716845),
                                               ("asu_d05s", "asu_d12s", "asu_d05s"), strict=True):
        raw = uses[use_id]
        proof = observed["original_sync_face"]
        assert proof["use_id"] == use_id and proof["name"] == texture
        assert raw["site"]["CODE"] == code and raw["name"] == texture
        assert tracks[scene, code]["use_ids"] == [use_id]
        missing = missing_voices[code]
        assert missing["lookup_rule"] == "np.voice.1a8.first_miss"
        fixes.append({
            "original_print": observed["original_print"], "image": proof, "recording_s": observed["recording_t_s"],
            "png_sha256": observed["captured_window_png_sha256"],
            "face_match": observed["face_pixel_comparison"]["scores"][texture],
            "original_missing_voice": {"site": missing["site"], "use_id": missing["use_id"],
                                       "name": missing["requested_name"], "rule": missing["lookup_rule"]},
        })
    return {"scene": scene, "original_receipt": project_ref(expected), "r08_machine_use_ids_valid": True, "frames": fixes}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    frozen = check_frozen_r08()
    catalog = compare_install_indexes()
    review = project_ref(NP / "独审-build16路线对账-np-r08.md", REVIEW_R08_SHA)
    proof = {"r08_frozen_manifest": frozen, "r08_independent_review": review,
             "build16_catalog_recheck": catalog,
             "a01_b0_observed_facial_cutout_order": compare_face_frames()}
    scope = read(R08 / "范围与固定入口.json")
    assert scope["media_index"] == catalog["installed_historical_index"]
    scope["media_index"] = catalog["installed_active_index"]
    scope["corrects_frozen_r08"] = frozen
    scope["independent_review"] = review
    scope["active_index_comparison"] = "实际索引与原脸复核.json#/build16_catalog_recheck"
    for name, record in (("实际索引与原脸复核.json", proof), ("范围与固定入口.json", scope)):
        path = HERE / name
        if args.write:
            with path.open("w", encoding="utf-8", newline="\n") as file:
                json.dump(record, file, ensure_ascii=False, indent=2)
                file.write("\n")
        else:
            assert record == read(path)
        print(path.name, digest(path))


if __name__ == "__main__":
    main()
