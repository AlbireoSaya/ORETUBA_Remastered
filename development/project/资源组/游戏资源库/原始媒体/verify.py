"""Verify original media files and report unresolved references within the product working scope."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from hashlib import sha256
import importlib.util
import json
from pathlib import Path, PurePosixPath
import sqlite3
import wave

from PIL import Image

from materialize import (HERE, INDEX, NP_POLICY, OTR_SCOPE, OTV_SEAM, SOURCES,
                         atomic_jsonlines, database, file_sha, jsonlines, scope)


def eligible_scenes(con):
    otr = json.loads(OTR_SCOPE.read_bytes())["scene_manifest"]
    result = {"OTR": {name + ".tob" for name, row in otr.items()
                      if row["bucket"] in {"r_new", "r_mixed_unpartitioned"}},
              "NP": {scene for scene, raw in con.execute("select scene,record_json from scene where source='NP'")
                     if json.loads(raw).get("category") in
                     {"asuka_story_or_control", "system", "shared_framework", "other_shared_or_independent"}}}
    result["OTR"].update({"s03c_01d.tob", "s04_05i.tob", "s04_06j1.tob", "s03c_01d2.tob"})
    seam = json.loads(OTV_SEAM.read_bytes())
    donor = seam["j2_body_fence"]["takeover"]["retained_nojump_roles"]
    result["OTV-tasks"] = {"S01_14J2": {entry["task"] for entry in donor},
                           seam["start"]["original_otv"]: set(seam["start"]["psv_control_and_opening_task_refs"])}
    result["OTV"] = {"@system/choices", "@system/message-window", "@system/system-dialog"}
    return result


def uses(con, media):
    scoped = eligible_scenes(con)
    usage = defaultdict(Counter)
    gaps = []
    for source in SOURCES:
        records = con.execute(
            """select scene,site_json,kind,name,asset_key,status,resolved from asset_use
            where source=? order by use_id""", (source,))
        for scene, site_json, kind, name, asset_key, status, resolved in records:
            if source in {"OTR", "NP"} and scene not in scoped[source]:
                continue
            site = json.loads(site_json)
            if source == "OTR" and scene == "s03c_01d2.tob" and site != "s03c_01d2.tob@2077":
                continue
            if source == "OTV" and not scene.startswith("M0") and scene not in scoped["OTV"]:
                if not isinstance(site, str) or site.split(":")[0] not in scoped["OTV-tasks"].get(scene, ()):
                    continue
            m = media.get((source, asset_key))
            if resolved and m and m["status"] == "available":
                reason = "has_file_needs_format_adapter" if m.get("requires_format_adapter") else "has_file"
            elif resolved and m:
                reason = m["reason"]
            elif resolved:
                reason = "resolved_index_key_missing_in_manifest"
            else:
                reason = f"index_{status}_without_resolved_address"
            usage[source][reason] += 1
            if reason != "has_file":
                gaps.append({"source": source, "scene": scene, "site": site, "requested": name, "kind": kind,
                             "asset_key": asset_key, "source_status": status, "reason": reason})
    return usage, gaps


def verify_blob(path, row):
    assert path.is_file(), path
    assert path.stat().st_size == row["bytes"], path
    assert file_sha(path) == row["sha256"], path
    if row.get("rgba8_sha256"):
        with Image.open(path) as encoded, encoded.convert("RGBA") as pixels:
            assert pixels.size == (row["width"], row["height"]), path
            assert sha256(pixels.tobytes()).hexdigest() == row["rgba8_sha256"], path
    if row["representation"] == "native_pcm":
        with wave.open(str(path), "rb") as wav:
            assert wav.getnchannels() == row["channels"], path
            assert wav.getframerate() == row["sample_rate"], path
            assert wav.getnframes() == row["effective_samples"], path
            frames = wav.readframes(wav.getnframes())
            if wav.getsampwidth() == 2:
                signed32 = bytearray(len(frames) * 2)
                signed32[2::4], signed32[3::4] = frames[0::2], frames[1::2]
                frames = signed32
            else:
                assert wav.getsampwidth() == 4, path
        assert sha256(frames).hexdigest() == row["effective_pcm_sha256"], path


def verify_files():
    manifest = HERE / "manifest.jsonl"
    media = {}
    unique = {}
    counts = defaultdict(Counter)
    link_counts = Counter()
    missing = []
    for row in jsonlines(manifest):
        key = row["source"], row["asset_key"]
        assert key not in media, key
        media[key] = row
        if row["status"] == "unavailable":
            assert row["path"] is None and row["reason"], key
            counts[row["source"]][row["reason"]] += 1
            if row["reason"] not in {"outside_product_scope", "source_program_outside_media"}:
                missing.append(row)
            continue
        assert row["status"] == "available", key
        p = PurePosixPath(row["path"])
        digest = row["sha256"]
        expected_path = f"blobs/{digest[:2]}/{digest}.{row['media_format']}"
        assert len(digest) == 64 and p.as_posix() == expected_path, key
        identity = row["bytes"], digest, row.get("rgba8_sha256"), row.get("effective_pcm_sha256")
        if p not in unique:
            verify_blob(HERE / p, row)
            link_type = "hardlinked" if (HERE / p).stat().st_nlink > 1 else "standalone"
            link_counts[link_type + "_files"] += 1
            link_counts[link_type + "_bytes"] += row["bytes"]
        else:
            assert unique[p][:2] == identity[:2], key
            assert not (unique[p][2] and identity[2] and unique[p][2] != identity[2]), key
            assert not (unique[p][3] and identity[3] and unique[p][3] != identity[3]), key
            if bool(identity[2] or identity[3]) and not (unique[p][2] or unique[p][3]):
                verify_blob(HERE / p, row)
        unique[p] = identity
        counts[row["source"]]["available"] += 1
        counts[row["source"]][f'{row["kind"]}:{row["media_format"]}'] += 1
    with closing(database()) as con:
        indexed = {(s, k): (n, kind, raw_hash) for s, k, n, kind, raw_hash in con.execute(
            "select source,asset_key,name,kind,raw_sha256 from asset")}
        assert set(indexed) == set(media)
        excluded_np, otr_keys, otv_keys = scope(con)
        for key, row in media.items():
            assert indexed[key] == (row["name"], row["kind"], row["original_sha256"]), key
            inside = {"NP": key[1] not in excluded_np, "OTR": key[1] in otr_keys,
                      "OTV": key[1] in otv_keys}.get(key[0], True)
            assert inside == (row.get("reason") != "outside_product_scope"), key
            if row.get("representation") == "original_payload":
                assert row["original_sha256"] == row["sha256"], key
        usage, use_gaps = uses(con, media)
    pilot = list(jsonlines(HERE / "pilot-manifest.jsonl"))
    assert len(pilot) == 37
    for entry in pilot:
        current = media[entry["source"], entry["asset_key"]]
        assert current["status"] == "available" and current["sha256"] == entry["sha256"], current
    atomic_jsonlines(HERE / "asset-gaps-r02.jsonl", missing)
    atomic_jsonlines(HERE / "candidate-use-gaps-r02.jsonl", use_gaps)
    physical = {p.relative_to(HERE).as_posix() for p in (HERE / "blobs").glob("*/*") if p.is_file()}
    unreferenced = sorted(physical - {p.as_posix() for p in unique})
    report = {
        "version": "2026112702/originals-verification-r02",
        "manifest_sha256": file_sha(manifest),
        "source_index_sha256": file_sha(INDEX),
        "scope_input_sha256": {"NP": file_sha(NP_POLICY), "OTR": file_sha(OTR_SCOPE), "OTV": file_sha(OTV_SEAM)},
        "exact_index_keys": len(media),
        "unique_files": len(unique),
        "unique_logical_bytes": sum(identity[0] for identity in unique.values()),
        "storage": link_counts,
        "unreferenced_files": unreferenced,
        "available_pilot_keys": len(pilot),
        "asset_counts": counts,
        "candidate_use_diagnostics": usage,
        "in_scope_asset_gaps": len(missing),
        "candidate_use_rows_for_investigation": len(use_gaps),
    }
    output = HERE / "file-verification-r02.json"
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return output


def has_explicit_admission(row):
    notes = json.loads(row["use_scope_json"])
    return any(note.get("admit_assets") and note["status"] == "selected" for note in notes)


def use_reference(row, use, reason):
    return {"source": row["source"], "scene": row["scene"], "use_id": use["use_id"],
            "site": use["site"], "kind": use["kind"], "request": use["name"],
            "asset_key": use["asset_key"], "reason": reason}


def verify_formal_scope(catalog, integrity_path):
    # Use the released catalog's exact site/asset binding and exclusion precedence.
    module_path = HERE.parent / "asset_library.py"
    spec = importlib.util.spec_from_file_location("verify_originals_catalog", module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    integrity = json.loads(integrity_path.read_bytes())
    manifest = HERE / "manifest.jsonl"
    manifest_sha256 = file_sha(manifest)
    assert integrity["manifest_sha256"] == manifest_sha256
    media = {(row["source"], row["asset_key"]): row for row in jsonlines(manifest)}
    assert len(media) == integrity["exact_index_keys"]

    counts = defaultdict(Counter)
    selected_keys = defaultdict(set)
    issues = []
    probes = {}
    with closing(sqlite3.connect(module.readonly(catalog), uri=True)) as con:
        con.execute("ATTACH DATABASE ? AS origin", (INDEX.as_uri() + "?mode=ro",))
        con.row_factory = sqlite3.Row
        meta = {key: json.loads(value) for key, value in con.execute("select name,value from metadata")}
        pins = meta["manifests"]
        assert pins["original"]["sha256"] == manifest_sha256
        assert meta["upstream"]["sha256"] == integrity["source_index_sha256"]
        assert file_sha(INDEX) == meta["upstream"]["sha256"]
        for key in ("scene_scope", "use_scope", "np_scope"):
            pin = pins[key]
            assert file_sha(catalog.parent / pin["path"]) == pin["sha256"], key
        query = module.USE_QUERY + """
            WHERE sc.status='selected'
               OR EXISTS (SELECT 1 FROM scope_use su WHERE su.use_id=u.use_id
                          AND json_extract(su.record_json,'$.admit_assets')=1
                          AND json_extract(su.record_json,'$.status')='selected')
            ORDER BY u.use_id
        """
        for row in con.execute(query):
            source = row["source"]
            scene_scope = module.scoped(row)
            use = module.use_data(row, scene_scope)
            if use["product_status"] == "selected":
                counts[source]["selected_resolved_uses"] += 1
                selected_keys[source].add(use["asset_key"])
                asset = media.get((source, use["asset_key"]))
                if not asset:
                    reason = "selected_key_absent_from_manifest"
                elif asset["status"] == "unavailable":
                    reason = asset["reason"]
                elif asset.get("requires_format_adapter"):
                    reason = "available_original_requires_format_adapter"
                else:
                    counts[source]["selected_uses_with_file"] += 1
                    continue
                counts[source][reason] += 1
                issues.append(use_reference(row, use, reason))
            elif use["product_status"] == "missing" and (
                    scene_scope.get("use_policy") == "scene_uses" or has_explicit_admission(row)):
                reason = "original_request_missing_in_index"
                counts[source][reason] += 1
                counts[source][f"{reason}:{use['kind']}"] += 1
                issues.append(use_reference(row, use, reason))
        np_rows = con.execute(module.USE_QUERY + """
            WHERE u.source='NP' AND u.scene LIKE '%:setupforomake'
                  AND json_extract(u.site_json,'$.CODE')=820 ORDER BY u.use_id
        """)
        excluded_probe = []
        for row in np_rows:
            use = module.use_data(row, module.scoped(row))
            assert use["product_status"] == "excluded"
            excluded_probe.append(use_reference(row, use, use["product_reason"]))
        assert excluded_probe
        probes["np_setupforomake_820_policy_exclusion"] = excluded_probe
        otr = con.execute(module.USE_QUERY + " WHERE u.use_id=697459").fetchone()
        otr_use = module.use_data(otr, module.scoped(otr))
        otr_asset = media["OTR", "OTR:voice.lpk:ai_5001.ogg"]
        assert otr_use["product_status"] == "selected" and otr_asset["status"] == "available"
        probes["otr_rejection_voice"] = {**use_reference(otr, otr_use, otr_use["product_reason"]),
                                         "path": otr_asset["path"]}

    formal_issues = HERE / "formal-use-gaps-r02.jsonl"
    atomic_jsonlines(formal_issues, issues)
    report = {
        "version": "2026112702/originals-verification-r02",
        "manifest_sha256": manifest_sha256,
        "file_integrity_receipt": {"path": integrity_path.name, "sha256": file_sha(integrity_path),
                                   "unique_files": integrity["unique_files"]},
        "catalog": {"path": str(catalog.relative_to(HERE.parent)), "sha256": file_sha(catalog),
                    "query_code_sha256": file_sha(module_path)},
        "scope": {key: pins[key]["sha256"] for key in ("scene_scope", "use_scope", "np_scope")},
        "formal_use_counts": counts,
        "formal_selected_address_counts": {key: len(value) for key, value in selected_keys.items()},
        "formal_use_gap_list": {"path": formal_issues.name, "sha256": file_sha(formal_issues),
                                "rows": len(issues)},
        "candidate_use_diagnostics": integrity.get("candidate_use_diagnostics") or integrity["selected_use_counts"],
        "probes": probes,
    }
    result = json.dumps(report, ensure_ascii=False, indent=2)
    (HERE / "verification-r02.json").write_text(result + "\n", encoding="utf-8")
    print(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=HERE.parent / "catalog-r01.sqlite3")
    parser.add_argument("--rehash", action="store_true",
                        help="Verify every physical media file before testing the formal product scope")
    args = parser.parse_args()
    integrity = verify_files() if args.rehash else HERE / "verification.json"
    verify_formal_scope(args.catalog.resolve(), integrity)


if __name__ == "__main__":
    main()
