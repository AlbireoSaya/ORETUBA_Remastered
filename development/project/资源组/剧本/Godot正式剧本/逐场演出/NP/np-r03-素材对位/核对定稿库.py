"""Check NP source use provenance against a frozen five-source media candidate."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sqlite3
import sys

HERE = Path(__file__).resolve().parent
R02 = HERE.parent / "np-r02"
sys.path.insert(0, str(R02))
from 核验原语音 import compact, digest, find_tool, pcm_content, read, rows, sha
from bw_decode import ogg_vorbis_id, ogg_walk

REPO_LIBRARY = HERE.parents[4] / "游戏资源库/五源定稿候选"
BOUND = "original_physical_source_available"
MISSING = "source_name_absent_at_verified_lookup"
SYNCHRONIZED_FACE = "synchronized_face_crop"
DYNAMIC = "select_original_asset_or_original_mode7_at_current_state"
PROCEDURE = "original_procedure_with_no_independent_file"
CALL_QUERY = """
SELECT c.source, c.scene, c.site_json, c.asset_key, c.role, c.kind,
       c.selection_status, c.canonical_id, c.reason, c.geometry_json,
       c.selection_evidence_json, a.raw_sha256,
       x.operation, x.composition_json
FROM asset_call c
LEFT JOIN asset_alias a USING (source, asset_key)
LEFT JOIN canonical_asset x USING (canonical_id)
WHERE c.use_id = ?
"""
OBJECT_QUERY = """
SELECT p.part, o.object_id, o.relative_path, o.byte_sha256, o.bytes, o.format, o.image_json
FROM asset_part p
JOIN media_object o USING (object_id)
WHERE p.canonical_id = ?
ORDER BY p.part
"""


def json_value(raw):
    return json.loads(raw) if raw else None


def parts(db, canonical, version_dir, verified_objects):
    result = []
    for part, obj, rel, fingerprint, size, media_format, meta in db.execute(OBJECT_QUERY, (canonical,)):
        path = (version_dir / rel).resolve()
        assert path.is_relative_to(version_dir), rel
        if obj not in verified_objects:
            assert path.stat().st_size == size and digest(path) == fingerprint, rel
            verified_objects.add(obj)
        result.append({"part": part, "object_id": obj, "path": rel, "sha256": fingerprint,
                       "bytes": size, "format": media_format, "image": json_value(meta)})
    assert result, canonical
    return result


def prove_voice(path, origin, object_part, ffmpeg):
    assert origin["verified_retail_member"] and origin["offline_playability"]
    encoded = origin["offline_playability"]
    assert object_part["format"] == "ogg"
    if object_part["sha256"] == encoded["ogg_sha256"]:
        return "exact_ogg_payload"
    replacement = (path / object_part["path"]).read_bytes()
    signature = ogg_vorbis_id(replacement)
    assert signature["sample_rate"] == encoded["sample_rate_hz"]
    assert signature["channels"] == encoded["channels"]
    original_granule = encoded["bw_samples_per_channel"]
    new = ogg_walk(replacement, verify_crc=True)
    assert new["last_granule"] == original_granule and not new["crc_bad"]
    assert sha(pcm_content(replacement, ffmpeg)) == encoded["pcm_s16le_sha256"]
    return "exact_pcm_granule_and_channels"


def check_crop(use, geom, selected):
    src = use["original_media"]
    crop = use["original_recipe"]["crop_xywh"]
    source_width, source_height = src["width"], src["height"]
    x, y, width, height = crop
    assert x >= 0 and y >= 0 and width > 0 and height > 0
    assert x + width <= source_width and y + height <= source_height
    assert geom["native_size"] == [source_width, source_height]
    raster = geom["raster_size"]
    # r01 has exact original sheets for these requests. Do not silently
    # propagate native rectangles to an unproved resized crop.
    assert raster == list(geom["native_size"]), (use["use_id"], raster, geom["native_size"])
    assert len(selected) == 1
    return crop


def bind(db, version_dir, use, voices, objects, ffmpeg):
    row = db.execute(CALL_QUERY, (use["use_id"],)).fetchone()
    assert row is not None, use["use_id"]
    source, scene, site, key, role, kind, status, canonical, reason, geometry, selection, raw_sha, operation, comp = row
    assert (source, scene, json.loads(site), key, role, kind) == (
        use["source"], use["scene"], use["site"], use["original_asset_key"], use["role"], use["kind"])
    relation = use["relation"]
    out = {"source": source, "scene": scene, "site": json.loads(site), "use_id": use["use_id"],
           "asset_key": key, "role": role, "original_relation": relation,
           "library_selection": status, "canonical_id": canonical, "library_reason": reason}
    if relation == BOUND:
        assert canonical and status in ("selected_original", "selected_hd")
        assert raw_sha == use["original_media"]["original_sha256"], (use["use_id"], key, raw_sha)
        found = parts(db, canonical, version_dir, objects)
        geom = json_value(geometry)
        out.update({"native_or_scaled_geometry": geom, "parts": found, "operation": operation,
                    "composition": json_value(comp), "source_raw_sha256": raw_sha,
                    "selection_evidence": json_value(selection)})
        if status == "selected_hd":
            assert out["selection_evidence"]["runtime_binding"] == "geometry_and_bytes_verified"
        if use["use_id"] in voices:
            assert operation == "file" and len(found) == 1
            out["voice_evidence"] = prove_voice(version_dir, voices[use["use_id"]], found[0], ffmpeg)
        if role == SYNCHRONIZED_FACE:
            out["crop_in_original_pixel_coordinates"] = check_crop(use, geom, found)
    else:
        assert not canonical
        if relation == MISSING:
            assert status == "missing" and use["use_id"] in voices
            assert voices[use["use_id"]]["lookup_rule"] == "np.voice.1a8.first_miss"
        else:
            assert relation in (DYNAMIC, PROCEDURE) and status in ("dynamic_unresolved", "source_program_reference")
        if recipe := use.get("original_recipe"):
            out["original_recipe"] = recipe
    return out


def write(name, content, replace=False):
    target = HERE / name
    if replace:
        with target.open("xb") as stream:
            stream.write(content)
    else:
        assert target.read_bytes() == content, target
    return sha(content)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", choices=("r01", "r02"))
    parser.add_argument("--ffmpeg")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    folder = (REPO_LIBRARY / args.version).resolve()
    database = folder / "catalog.sqlite3"
    assert not (folder / "catalog.sqlite3-journal").exists()
    media_library_pin = read(folder / "verification.json")
    assert media_library_pin["catalog_sha256"] == digest(database)
    use_manifest = R02 / "原位素材用点.jsonl"
    review = read(R02 / "逐场复核.json")
    assert review["files_sha256"][use_manifest.name] == digest(use_manifest)
    voice_manifest = R02 / "原语音用点.jsonl"
    assert read(R02 / "原语音回执.json")["use_manifest_sha256"] == digest(voice_manifest)
    voices = {r["use_id"]: r for r in rows(voice_manifest)}
    objects = set()
    with sqlite3.connect(f"{database.as_uri()}?mode=ro&immutable=1", uri=True) as db:
        ffmpeg = args.ffmpeg or find_tool("ffmpeg.exe")
        output = [bind(db, folder, row, voices, objects, ffmpeg) for row in rows(use_manifest)]
    voice_checks = Counter(r["voice_evidence"] for r in output if "voice_evidence" in r)
    assert sum(voice_checks.values()) == 68
    source_counts = Counter(r["original_relation"] for r in output)
    assert source_counts == {BOUND: 1164, DYNAMIC: 336, PROCEDURE: 275, MISSING: 574}
    selection = Counter(r["library_selection"] for r in output)
    assert sum(selection.values()) == 2349
    results = {
        "source": "NP", "version": args.version, "original_use_count": len(output),
        "library": str(folder), "library_catalog_sha256": media_library_pin["catalog_sha256"],
        "materialized_objects_verified": len(objects), "np_original_use_manifest_sha256": digest(use_manifest),
        "np_voice_manifest_sha256": digest(voice_manifest),
        "selection_counts": dict(sorted(selection.items())), "orig_relations": dict(sorted(source_counts.items())),
        "voice_compatibility": dict(sorted(voice_checks.items())),
    }
    name = f"NP素材对位-{args.version}.jsonl"
    results["assets_manifest_sha256"] = write(name, "".join(compact(r) + "\n" for r in output).encode(), args.write)
    receipt = write(f"NP素材对位-{args.version}-回执.json",
                    (json.dumps(results, ensure_ascii=False, indent=2) + "\n").encode(), args.write)
    print(compact({"uses": len(output), "objects": len(objects), "selection": dict(selection),
                   "voice_compatibility": dict(voice_checks), "receipt_sha256": receipt}))


if __name__ == "__main__":
    main()
