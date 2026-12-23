from __future__ import annotations

import collections
import hashlib
import importlib.util
import json
import os
import shutil
import sqlite3
from pathlib import Path, PurePosixPath

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
R07 = PARENT / "统一取件-r07"
HD = PARENT / "同原图统一高清取件-r01"
ORIGIN = PARENT / "OTA原图调用原点-r01"
PROJECT = HERE.parents[5]
RECORDS = PROJECT / "工程记录"
HD_REVIEW = RECORDS / "2026-11-29_对于同原图统一高清取件r01的独立审查.md"
ORIGIN_REVIEW = RECORDS / "2026-11-29_对于OTA原图调用原点r01的独立审查.md"

EXPECTED = {
    "r07_manifest": "e42a37f2909a37d6f754927986f64021a1f643ed1240884f8dfdf45076127b53",
    "r07_catalog": "d7c9627a1814d8cd97f7711d4f74325b57911a34f8034acdd2208205f84819b9",
    "hd_manifest": "55514fade5df1ddea79accfb128420c155d00f4e4bd2d4b09c4349be2cdc95da",
    "hd_mapping": "495e7ff1ad94e6c914f6af28603f51dfdece9ccc2aa6da6b2d4a7d4b2897aaf6",
    "origin_overlay": "f71298dad909cd9d62f0f71518ab458c4e33957c12a8fc9b888bf644eadcbd4c",
    "origin_verification": "c9b3a8dbb23baa42792bec529ef61f29ac5098f05f60e8615e6261407a45139f",
    "retired_media_objects": 1007,
    "retired_media_bytes": 359403624,
}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def json_bytes(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def json_text(value) -> str:
    return json_bytes(value).decode("utf-8")


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        while True:
            block = stream.read(4 * 1024 * 1024)
            if not block:
                break
            h.update(block)
    return h.hexdigest()


def to_json(value):
    if value is None:
        return None
    if isinstance(value, str):
        return json.loads(value)
    return value


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    require(spec is not None and spec.loader is not None, f"cannot import {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def hardlink(source: Path, target: Path) -> None:
    require(source.is_file(), f"hard-link source is missing: {source}")
    target.parent.mkdir(parents=True, exist_ok=True)
    require(not target.exists(), f"refusing to overwrite candidate file: {target}")
    os.link(source, target)


def path_for(root: Path, relative: str) -> Path:
    pure = PurePosixPath(relative)
    require(not pure.is_absolute() and ".." not in pure.parts, f"unsafe relative media path: {relative}")
    return root.joinpath(*pure.parts)


def refs_in_json(value, candidates: set[str]) -> set[str]:
    found = set()
    if isinstance(value, str):
        if value in candidates:
            found.add(value)
    elif isinstance(value, dict):
        for key, item in value.items():
            if key in candidates:
                found.add(key)
            found |= refs_in_json(item, candidates)
    elif isinstance(value, list):
        for item in value:
            found |= refs_in_json(item, candidates)
    return found


def reference_closure(db: sqlite3.Connection, service_db: sqlite3.Connection,
                      mapped_use_ids: set[int], mapped_old_cids: set[str]):
    roots: dict[str, set[str]] = collections.defaultdict(set)
    ids = sorted(mapped_use_ids)
    placeholders = ",".join("?" for _ in ids)
    for cid, use_id in db.execute(
        f"SELECT canonical_id,use_id FROM asset_call WHERE canonical_id IS NOT NULL "
        f"AND (use_id IS NULL OR use_id NOT IN ({placeholders}))", ids
    ):
        roots[cid].add("unmapped_asset_call")
    for table, column in (
        ("asset_use_target", "canonical_id"),
        ("asset_inheritance", "canonical_id_if_producer_still_active"),
        ("approved_movie", "canonical_id"),
    ):
        for (cid,) in db.execute(f'SELECT "{column}" FROM "{table}" WHERE "{column}" IS NOT NULL'):
            roots[cid].add(table)
    for old_id, target_id in db.execute("SELECT old_canonical_id,canonical_id FROM canonical_redirect"):
        roots[old_id].add("canonical_redirect.old_canonical_id")
        roots[target_id].add("canonical_redirect.canonical_id")

    for row in service_db.execute("SELECT binding_key,canonical_id,payload_json FROM service_binding"):
        if row[1] in mapped_old_cids:
            roots[row[1]].add("service_binding.canonical_id")
        try:
            payload = json.loads(row[2])
        except (TypeError, json.JSONDecodeError):
            payload = {}
        for cid in refs_in_json(payload, mapped_old_cids):
            roots[cid].add(f"service_binding.payload_json:{row[0]}")
    for source_entity_id, in db.execute("SELECT source_entity_id FROM asset_alias WHERE source_entity_id IS NOT NULL"):
        if source_entity_id in mapped_old_cids:
            roots[source_entity_id].add("asset_alias.source_entity_id")
    for composition, in db.execute("SELECT composition_json FROM canonical_asset"):
        try:
            parsed = json.loads(composition)
        except (TypeError, json.JSONDecodeError):
            parsed = {}
        for cid in refs_in_json(parsed, mapped_old_cids):
            roots[cid].add("canonical_asset.composition_json")
    for value, in db.execute("SELECT value_json FROM metadata"):
        try:
            parsed = json.loads(value)
        except (TypeError, json.JSONDecodeError):
            parsed = {}
        for cid in refs_in_json(parsed, mapped_old_cids):
            roots[cid].add("metadata.value_json")
    return roots


def media_closure(db: sqlite3.Connection, service_db: sqlite3.Connection,
                  roots: set[str], retire_cids: set[str]):
    keep_cids = set(roots)
    keep_cids |= {
        cid for (cid,) in db.execute("SELECT canonical_id FROM canonical_asset")
        if cid not in retire_cids
    }
    keep_objects = {
        object_id for cid, object_id in db.execute("SELECT canonical_id,object_id FROM asset_part")
        if cid in keep_cids
    }
    keep_objects |= {
        object_id for (object_id,) in service_db.execute("SELECT object_id FROM asset_part")
    }
    object_records = {
        row[0]: {"object_id": row[0], "kind": row[1], "format": row[2],
                 "relative_path": row[3], "byte_sha256": row[4], "bytes": row[5],
                 "image_json": row[6]}
        for row in db.execute(
            "SELECT object_id,kind,format,relative_path,byte_sha256,bytes,image_json FROM media_object")
    }
    objects_by_retired = {
        object_id for cid, object_id in db.execute("SELECT canonical_id,object_id FROM asset_part")
        if cid in retire_cids
    }
    return keep_cids, object_records, objects_by_retired - keep_objects


def origin_evidence(asset_key: str, entry: dict) -> dict:
    return {
        "schema": "ota-original-elg-origin-overlay/1",
        "asset_key": asset_key,
        "source_archive": entry["source_archive"],
        "source_member": entry["source_member"],
        "original_raw_sha256": entry["original_raw_sha256"],
        "native_size": list(entry["native_size"]),
        "native_origin": list(entry["native_origin"]),
        "elg_header": entry["elg_header"],
        "table_offset": entry["table_offset"],
        "table_size_comp": entry["table_size_comp"],
        "table_entry_flags": entry["table_entry_flags"],
    }


def canonical_result(result: dict) -> dict:
    return {k: v for k, v in result.items() if k != "parts"} | {
        "parts": [
            {"part": p["part"], "relative_path": p["relative_path"],
             "sha256": p["sha256"], "bytes": p["bytes"]}
            for p in result.get("parts", [])
        ]
    }


def open_readonly_library(path: Path, name: str):
    module = load_module(path / "service_library.py", name)
    return module.Library


def verify_and_build():
    out = HERE
    candidate_existing = (out / "catalog.sqlite3").is_file()
    if candidate_existing:
        allowed = {
            "build_r08.py", "catalog.sqlite3", "service-catalog.sqlite3",
            "unbound-source-evidence.json", "ota-history-evidence.json",
            "service_library.py", "provenance", "objects",
        }
        unexpected = {p.name for p in out.iterdir()} - allowed
        require(not unexpected, f"r08 partial candidate contains unexpected files: {sorted(unexpected)}")
        require(not any((out / name).exists() for name in ("README.md", "manifest.json", "verification.json")),
                "r08 candidate is already finalized; refusing to overwrite its fixed receipt")
    else:
        allowed = {"build_r08.py"}
        unexpected = {p.name for p in out.iterdir()} - allowed
        require(not unexpected, f"r08 directory is not an empty single build tree: {sorted(unexpected)}")
    for path in (R07, HD, ORIGIN):
        require(path.is_dir(), f"input directory missing: {path}")
    for path in (HD_REVIEW, ORIGIN_REVIEW):
        require(path.is_file(), f"independent review record missing: {path}")

    r07_manifest = load_json(R07 / "manifest.json")
    hd_manifest = load_json(HD / "manifest.json")
    origin_doc = load_json(ORIGIN / "origin-overlay.json")
    origin_verification = load_json(ORIGIN / "verification.json")
    mapping = load_json(HD / "mapping.json")
    held = load_json(HD / "held-original.json")
    require(sha_file(R07 / "manifest.json") == EXPECTED["r07_manifest"], "r07 manifest pin changed")
    require(sha_file(R07 / "catalog.sqlite3") == EXPECTED["r07_catalog"], "r07 catalog pin changed")
    require(sha_file(HD / "manifest.json") == EXPECTED["hd_manifest"], "HD mapping manifest pin changed")
    require(sha_file(HD / "mapping.json") == EXPECTED["hd_mapping"], "HD mapping file pin changed")
    require(sha_file(ORIGIN / "origin-overlay.json") == EXPECTED["origin_overlay"], "OTA origin overlay pin changed")
    require(sha_file(ORIGIN / "verification.json") == EXPECTED["origin_verification"], "OTA origin verification pin changed")
    require(r07_manifest.get("version") == "统一取件-r07", "unexpected r07 manifest version")
    require(r07_manifest.get("catalog_sha256") == EXPECTED["r07_catalog"], "r07 manifest catalog SHA differs")
    require(hd_manifest.get("status") == "candidate_ready_for_independent_review",
            "unexpected fixed HD mapping candidate state")
    require(origin_doc.get("schema") == "ota-original-elg-origin-overlay/1", "unexpected OTA origin schema")
    require(origin_doc.get("baseline", {}).get("catalog_sha256") == EXPECTED["r07_catalog"],
            "OTA origin overlay does not target r07")
    require(origin_verification.get("composition_invariants", {}).get(
        "only_native_origin_is_added_to_null_OTA_geometry") is True,
        "OTA origin validation no longer pins origin-only composition")

    map_entries = mapping.get("by_original_call_id", {})
    groups = {g["group_id"]: g for g in mapping.get("groups", [])}
    require(len(map_entries) == 6106 and len(groups) == 1086, "fixed HD mapping denominator changed")
    mapped_use_ids = {int(v["expected_original"]["use_id"]) for v in map_entries.values()}
    held_ids = {int(v["use_id"]) for v in held.get("entries", [])}
    require(len(held_ids) == 312 and not (mapped_use_ids & held_ids),
            "mapped/held partitions overlap or drift")
    require(mapping.get("counts", {}).get("executable_original_call_mappings") == 6106,
            "mapping manifest count changed")

    db_path = R07 / "catalog.sqlite3"
    base = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro&immutable=1", uri=True)
    base.row_factory = sqlite3.Row
    service_path = R07 / "service-catalog.sqlite3"
    service_source = sqlite3.connect(f"file:{service_path.as_posix()}?mode=ro&immutable=1", uri=True)
    service_source.row_factory = sqlite3.Row

    old_calls = {}
    for call_id, entry in map_entries.items():
        expected = entry["expected_original"]
        row = base.execute("SELECT * FROM asset_call WHERE call_id=?", (call_id,)).fetchone()
        require(row is not None, f"mapped source call missing: {call_id}")
        row = dict(row)
        require(row["use_id"] == expected["use_id"] and row["source"] == expected["source"] and
                row["scene"] == expected["scene"] and row["pc"] == expected["pc"] and
                row["asset_key"] == expected["asset_key"] and row["role"] == expected["role"] and
                row["original_status"] == expected["original_status"] and
                row["scope_status"] == expected["scope_status"] and
                row["selection_status"] == "selected_original" and
                row["canonical_id"] == expected["canonical_id"],
                f"r07 original call identity/status drift: {call_id}")
        require(to_json(row["site_json"]) == expected["site"], f"r07 call site drift: {call_id}")
        gate = to_json(row["original_ref_json"])
        require(sha_bytes(json_bytes(gate)) == expected["original_request_and_gate_sha256"],
                f"r07 original gate drift: {call_id}")
        old_calls[call_id] = row

    resolver_module = load_module(HD / "resolve.py", "r01_hd_resolver_for_r08_build")
    overlay_reader = resolver_module.OverlayLibrary(R07, HD / "mapping.json")
    overlay_reader.__enter__()
    try:
        map_updates = {}
        for call_id, entry in map_entries.items():
            result = overlay_reader.resolve(call_id)
            group = groups[entry["group_id"]]
            require(result.get("status") == "selected_hd" and
                    result.get("canonical_id") == group["highres_canonical_id"] and
                    result.get("operation") == group["operation"],
                    f"reviewed overlay resolver disagrees with fixed mapping: {call_id}")
            geom = dict(result["geometry"])
            source_geo = entry["runtime_geometry"]["source_geometry"]
            require(geom.get("native_size") == entry["runtime_geometry"]["native_size"] and
                    geom.get("native_origin") == entry["runtime_geometry"]["native_origin"] and
                    geom.get("native_bindings", {}) == entry["runtime_geometry"].get("native_bindings", {}),
                    f"overlay did not preserve this call's native geometry: {call_id}")
            source_alias_evidence = entry["runtime_geometry"].get("native_origin_evidence")
            if source_alias_evidence is not None:
                geom["native_origin_evidence"] = source_alias_evidence
            evidence = to_json(old_calls[call_id]["selection_evidence_json"]) or {}
            evidence["r08_unified_selection"] = {
                "schema": "five-source-unified-single-catalog-selection/1",
                "mapping_version": mapping.get("version"),
                "mapping_manifest_sha256": EXPECTED["hd_manifest"],
                "mapping_sha256": EXPECTED["hd_mapping"],
                "group_id": entry["group_id"],
                "former_canonical_id": entry["expected_original"]["canonical_id"],
                "selected_canonical_id": result["canonical_id"],
                "operation": result["operation"],
                "previous_reason": old_calls[call_id]["reason"],
                "source_geometry": source_geo,
                "native_origin_evidence": source_alias_evidence,
                "highres_reference_call_id": group["highres_reference_call_id"],
                "hd_media_binding_id": group["hd_media_binding_id"],
            }
            map_updates[call_id] = {
                "canonical_id": result["canonical_id"],
                "selection_status": "selected_hd",
                "reason": "r08 single-catalog shared-native-canvas high-resolution selection",
                "geometry": geom,
                "selection_evidence": evidence,
                "operation": result["operation"],
                "group": group,
                "result": result,
            }
        require(len(map_updates) == 6106, "not all exact mapped calls received a direct selection")
    finally:
        overlay_reader.__exit__(None, None, None)

    origin_entries = origin_doc["entries"]
    require(len(origin_entries) == 1733, "OTA origin unique-key denominator changed")
    null_origin_rows = base.execute("""
        SELECT * FROM asset_call
        WHERE source='OTA' AND kind='image' AND scope_status='selected'
          AND json_extract(geometry_json,'$.native_origin') IS NULL
        ORDER BY use_id
    """).fetchall()
    require(len(null_origin_rows) == 8800, f"OTA null-origin call denominator changed: {len(null_origin_rows)}")
    origin_call_ids = set()
    origin_status_counts = collections.Counter()
    origin_value_counts = collections.Counter()
    origin_updates = {}
    alias_map = {
        (row["source"], row["asset_key"]): row
        for row in base.execute("SELECT * FROM asset_alias WHERE source='OTA'")
    }
    for row in null_origin_rows:
        call = dict(row)
        key = call["asset_key"]
        entry = origin_entries.get(key)
        if entry is None:
            require(key == "ota:sys.lpk:logo.lag" and call["use_id"] == 83804,
                    f"uncovered OTA null-origin request is not the excluded LAG: {call['call_id']}")
            continue
        alias = alias_map.get(("OTA", key))
        require(alias is not None, f"OTA source alias missing for origin key {key}")
        original_asset = to_json(alias["original_asset_json"]) or {}
        original_file = to_json(alias["original_file_json"]) or {}
        size = to_json(call["geometry_json"]).get("native_size")
        require(original_asset.get("origin") == entry["native_origin"] and
                original_file.get("origin") == entry["native_origin"] and
                original_asset.get("width") == entry["native_size"][0] and
                original_asset.get("height") == entry["native_size"][1] and
                original_file.get("width") == entry["native_size"][0] and
                original_file.get("height") == entry["native_size"][1] and
                size == entry["native_size"],
                f"OTA origin/source identity mismatch at {call['call_id']}")
        require(alias["raw_sha256"] == entry["original_raw_sha256"],
                f"OTA original raw SHA mismatch at {key}")
        evidence = origin_evidence(key, entry)
        map_update = map_updates.get(call["call_id"])
        if map_update is not None:
            geom = map_update["geometry"]
            require(geom.get("native_origin") == entry["native_origin"],
                    f"HD call geometry and OTA source header differ: {call['call_id']}")
            geom["origin_overlay_evidence"] = evidence
            map_update["selection_evidence"]["r08_ota_origin"] = evidence
        else:
            geom = to_json(call["geometry_json"]) or {}
            require(geom.get("native_origin") is None,
                    f"OTA origin already present unexpectedly: {call['call_id']}")
            geom["native_origin"] = list(entry["native_origin"])
            geom["native_origin_evidence"] = {
                "state": "resolved", "mode": "original_elg_header",
                "value": list(entry["native_origin"]),
                "source_archive": entry["source_archive"], "source_member": entry["source_member"],
                "original_raw_sha256": entry["original_raw_sha256"],
            }
            geom["origin_overlay_evidence"] = evidence
            selection_evidence = to_json(call["selection_evidence_json"]) or {}
            selection_evidence["r08_ota_origin"] = evidence
            origin_updates[call["call_id"]] = {
                "geometry": geom, "selection_evidence": selection_evidence,
                "selection_status": call["selection_status"], "canonical_id": call["canonical_id"],
                "reason": call["reason"],
            }
        origin_call_ids.add(call["call_id"])
        origin_status_counts[call["selection_status"]] += 1
        origin_value_counts[tuple(entry["native_origin"])] += 1
    require(len(origin_call_ids) == 8799, f"OTA origin covered {len(origin_call_ids)}, expected 8,799 calls")
    require(origin_status_counts == {"selected_original": 8159, "selected_hd": 640},
            f"pre-merge OTA selection status distribution changed: {dict(origin_status_counts)}")
    require(sum(count for origin, count in origin_value_counts.items() if origin == (0, 0)) == 2456 and
            sum(count for origin, count in origin_value_counts.items() if origin != (0, 0)) == 6343,
            "OTA zero/nonzero origin call counts changed")
    require(len(origin_updates) == 4592,
            "expected 4,592 additional OTA origin-only calls outside the 4,207 HD intersection")
    require(sum(1 for call_id in map_updates if map_entries[call_id]["source"] == "OTA") == 4207,
            "expected 4,207 OTA mapped calls")

    mapped_old_cids = {entry["expected_original"]["canonical_id"] for entry in map_entries.values()}
    require(len(mapped_old_cids) == 1009, "unique mapped native-entity count changed")
    service_refs = reference_closure(base, service_source, mapped_use_ids, mapped_old_cids)
    service_retained = mapped_old_cids & set(service_refs)
    require(len(service_retained) == 2, f"expected two service-retained originals, found {len(service_retained)}")
    retire_cids = mapped_old_cids - set(service_refs)
    roots = set(service_refs) | {result["canonical_id"] for result in map_updates.values()}
    _, object_records, retire_objects = media_closure(base, service_source, roots, retire_cids)
    require(len(retire_cids) == 1007, f"native entity closure found {len(retire_cids)} removable cids")
    require(len(retire_objects) == EXPECTED["retired_media_objects"],
            f"native media closure found {len(retire_objects)} removable objects")
    retired_bytes = sum(object_records[oid]["bytes"] for oid in retire_objects)
    require(retired_bytes == EXPECTED["retired_media_bytes"],
            f"native media closure bytes differ: {retired_bytes}")

    retired_parts = collections.defaultdict(list)
    for cid, part, object_id in base.execute("SELECT canonical_id,part,object_id FROM asset_part"):
        if cid in retire_cids:
            retired_parts[cid].append((part, object_id))
    require(all(len(retired_parts[cid]) == 1 for cid in retire_cids),
            "retired native image entities unexpectedly have multipart payloads")
    retired_evidence = []
    mapped_calls_by_old_cid = collections.defaultdict(list)
    for call_id, entry in map_entries.items():
        mapped_calls_by_old_cid[entry["expected_original"]["canonical_id"]].append(call_id)
    for cid in sorted(retire_cids):
        canonical_row = base.execute("SELECT * FROM canonical_asset WHERE canonical_id=?", (cid,)).fetchone()
        require(canonical_row is not None, f"retired canonical row missing: {cid}")
        parts = []
        for part, object_id in retired_parts[cid]:
            obj = object_records[object_id]
            provenance = [
                {"input_path": p[0], "input_byte_sha256": p[1]}
                for p in base.execute(
                    "SELECT input_path,input_byte_sha256 FROM object_provenance WHERE object_id=? ORDER BY input_path",
                    (object_id,),
                )
            ]
            parts.append({"part": part, "object": obj, "object_provenance": provenance})
        retired_evidence.append({
            "canonical_id": cid,
            "canonical_asset": dict(canonical_row),
            "parts": parts,
            "original_call_ids": sorted(mapped_calls_by_old_cid[cid]),
            "retirement_reason": "all mapped exact original calls now resolve to the reviewed shared HD entity; no remaining call, dynamic target, service, movie, inheritance, redirect, composition, alias entity ID or shared part requires the original payload",
        })
    require(len(retired_evidence) == 1007, "retired provenance ledger cardinality changed")

    catalog_bytes = (R07 / "catalog.sqlite3").stat().st_size
    if not candidate_existing:
        free_bytes = shutil.disk_usage(HERE).free
        require(free_bytes > catalog_bytes + 64 * 1024 * 1024,
                "insufficient space for one independent candidate catalog copy")
        shutil.copy2(R07 / "catalog.sqlite3", out / "catalog.sqlite3")
        hardlink(service_path, out / "service-catalog.sqlite3")
        hardlink(R07 / "unbound-source-evidence.json", out / "unbound-source-evidence.json")
        hardlink(R07 / "ota-history-evidence.json", out / "ota-history-evidence.json")
        shutil.copy2(R07 / "service_library.py", out / "service_library.py")
    else:
        require((out / "service-catalog.sqlite3").is_file() and
                (out / "unbound-source-evidence.json").is_file() and
                (out / "ota-history-evidence.json").is_file() and
                (out / "service_library.py").is_file() and
                (out / "provenance").is_dir() and (out / "objects").is_dir(),
                "partial r08 candidate is missing a completed input or media tree")
    require(sha_file(out / "service_library.py") == sha_file(R07 / "service_library.py"),
            "copied r07 single-library reader changed")

    if not candidate_existing:
        provenance_out = out / "provenance"
        provenance_out.mkdir()
        for source in sorted((R07 / "provenance").iterdir()):
            if source.is_file():
                hardlink(source, provenance_out / source.name)
        provenance_inputs = [
            (HD / "manifest.json", "same-native-hd-r01-manifest.json"),
            (HD / "mapping.json", "same-native-hd-r01-mapping.json"),
            (HD / "held-original.json", "same-native-hd-r01-held-original.json"),
            (HD_REVIEW, "same-native-hd-r01-independent-review.md"),
            (ORIGIN / "origin-overlay.json", "ota-original-origin-r01.json"),
            (ORIGIN / "verification.json", "ota-original-origin-r01-verification.json"),
            (ORIGIN_REVIEW, "ota-original-origin-r01-independent-review.md"),
        ]
        for source, name in provenance_inputs:
            hardlink(source, provenance_out / name)

    closure_receipt = {
        "schema": "five-source-unified-catalog-r08-closure/1",
        "mapped_original_canonical_ids": len(mapped_old_cids),
        "retained_by_services": [
            {
                "canonical_id": cid,
                "service_binding_keys": sorted(
                    row[0] for row in service_source.execute(
                        "SELECT binding_key FROM service_binding WHERE canonical_id=? OR payload_json LIKE ?",
                        (cid, f"%{cid}%"),
                    )
                ),
            }
            for cid in sorted(service_retained)
        ],
        "retired_canonical_entities": len(retire_cids),
        "retired_media_objects": len(retire_objects),
        "retired_payload_bytes": retired_bytes,
        "retirement_includes_only_unreferenced_native_payloads": True,
        "selection_roots_checked": [
            "remaining asset_call (including use_id IS NULL)",
            "asset_use_target conditional/source_only",
            "asset_inheritance active producer",
            "approved_movie",
            "canonical_redirect source and target",
            "337 service binding canonical ids and payloads",
            "shared asset_part objects and composed recipe parts",
        ],
        "service_retained_canonical_ids": sorted(service_retained),
    }
    if not candidate_existing:
        writable = sqlite3.connect(out / "catalog.sqlite3")
        writable.row_factory = sqlite3.Row
        writable.execute("PRAGMA foreign_keys=ON")
        writable.execute("BEGIN IMMEDIATE")
        writable.execute("""
            CREATE TABLE r08_retired_media_evidence(
                canonical_id TEXT PRIMARY KEY,
                payload_json TEXT NOT NULL
            ) WITHOUT ROWID
        """)
        writable.executemany(
            "INSERT INTO r08_retired_media_evidence(canonical_id,payload_json) VALUES(?,?)",
            [(item["canonical_id"], json_text(item)) for item in retired_evidence],
        )
        for call_id, update in map_updates.items():
            writable.execute("""
                UPDATE asset_call
                SET canonical_id=?, selection_status=?, reason=?, geometry_json=?, selection_evidence_json=?
                WHERE call_id=?
            """, (update["canonical_id"], update["selection_status"], update["reason"],
                  json_text(update["geometry"]), json_text(update["selection_evidence"]), call_id))
            require(writable.execute("SELECT changes()").fetchone()[0] == 1,
                    f"failed to update exact mapped call {call_id}")
        for call_id, update in origin_updates.items():
            writable.execute("""
                UPDATE asset_call
                SET geometry_json=?, selection_evidence_json=?
                WHERE call_id=?
            """, (json_text(update["geometry"]), json_text(update["selection_evidence"]), call_id))
            require(writable.execute("SELECT changes()").fetchone()[0] == 1,
                    f"failed to update exact OTA origin call {call_id}")

        roots_check = set()
        for table, column in (
            ("asset_call", "canonical_id"),
            ("asset_use_target", "canonical_id"),
            ("asset_inheritance", "canonical_id_if_producer_still_active"),
            ("approved_movie", "canonical_id"),
        ):
            roots_check.update(r[0] for r in writable.execute(
                f'SELECT DISTINCT "{column}" FROM "{table}" WHERE "{column}" IS NOT NULL'))
        for old_id, target_id in writable.execute("SELECT old_canonical_id,canonical_id FROM canonical_redirect"):
            roots_check.update((old_id, target_id))
        service_json_ids = set()
        for payload, in service_source.execute("SELECT payload_json FROM service_binding"):
            try:
                service_json_ids |= refs_in_json(json.loads(payload), retire_cids)
            except (TypeError, json.JSONDecodeError):
                pass
        require(not (set(retire_cids) & roots_check) and not service_json_ids,
                "retirement set acquired an active catalog/service reference")

        for cid in sorted(retire_cids):
            writable.execute("DELETE FROM asset_part WHERE canonical_id=?", (cid,))
            writable.execute("DELETE FROM canonical_asset WHERE canonical_id=?", (cid,))
        if retire_objects:
            object_list = sorted(retire_objects)
            writable.executemany("DELETE FROM object_provenance WHERE object_id=?", [(x,) for x in object_list])
            writable.executemany("DELETE FROM media_object WHERE object_id=?", [(x,) for x in object_list])
        writable.execute(
            "INSERT INTO metadata(key,value_json) VALUES(?,?)",
            ("r08_unified_catalog", json_text({
                "status": "candidate_ready_for_independent_review",
                "inputs": {
                    "r07_manifest_sha256": EXPECTED["r07_manifest"],
                    "hd_manifest_sha256": EXPECTED["hd_manifest"],
                    "hd_mapping_sha256": EXPECTED["hd_mapping"],
                    "ota_origin_overlay_sha256": EXPECTED["origin_overlay"],
                    "ota_origin_verification_sha256": EXPECTED["origin_verification"],
                },
                "closure": closure_receipt,
            })),
        )
        fk_errors = writable.execute("PRAGMA foreign_key_check").fetchall()
        require(not fk_errors, f"r08 catalog foreign-key errors: {fk_errors[:3]}")
        writable.commit()
        writable.close()
    else:
        existing_db = sqlite3.connect(f"file:{(out / 'catalog.sqlite3').as_posix()}?mode=ro&immutable=1",
                                      uri=True)
        existing_db.row_factory = sqlite3.Row
        require(existing_db.execute(
            "SELECT count(*) FROM r08_retired_media_evidence").fetchone()[0] == 1007,
            "partial r08 candidate has no complete retired-media ledger")
        receipt_row = existing_db.execute(
            "SELECT value_json FROM metadata WHERE key='r08_unified_catalog'").fetchone()
        require(receipt_row is not None and
                json.loads(receipt_row[0]).get("closure", {}).get("retired_payload_bytes") == retired_bytes,
                "partial r08 catalog does not match the computed closure")
        require(existing_db.execute("SELECT count(*) FROM media_object").fetchone()[0] == 39689,
                "partial r08 main catalog has an unexpected object count")
        fk_errors = existing_db.execute("PRAGMA foreign_key_check").fetchall()
        require(not fk_errors, f"partial r08 catalog foreign-key errors: {fk_errors[:3]}")
        existing_db.close()
    base.close()
    service_source.close()

    # These are hard links to the exact r07 objects. No media payload bytes are copied.
    r08db = sqlite3.connect(f"file:{(out / 'catalog.sqlite3').as_posix()}?mode=ro&immutable=1", uri=True)
    r08db.row_factory = sqlite3.Row
    source_objects = {
        row["object_id"]: dict(row)
        for row in r08db.execute(
            "SELECT object_id,kind,format,relative_path,byte_sha256,bytes,image_json FROM media_object")
    }
    r08db.close()
    source_service = sqlite3.connect(f"file:{service_path.as_posix()}?mode=ro&immutable=1", uri=True)
    all_media = list(source_objects.values()) + [
        dict(zip(("object_id", "kind", "format", "relative_path", "byte_sha256", "bytes", "image_json"), row))
        for row in source_service.execute(
            "SELECT object_id,kind,format,relative_path,byte_sha256,bytes,image_json FROM media_object")
    ]
    source_service.close()
    paths = [item["relative_path"] for item in all_media]
    require(len(paths) == len(set(paths)), "r08 base/service media paths are not unique")
    require(len(source_objects) == 39689 and len(all_media) == 39690,
            f"r08 active object count unexpected: main={len(source_objects)} combined={len(all_media)}")
    linked_objects = 0
    for item in all_media:
        target = path_for(out, item["relative_path"])
        source = path_for(R07, item["relative_path"])
        require(source.is_file(), f"r07 media source is missing: {item['relative_path']}")
        if candidate_existing:
            require(target.is_file() and os.path.samefile(source, target),
                    f"partial r08 media payload is missing or not linked: {item['relative_path']}")
        else:
            hardlink(source, target)
            require(os.path.samefile(source, target),
                    f"media payload was copied instead of hard-linked: {item['relative_path']}")
        linked_objects += 1

    Reader = open_readonly_library(out, "r08_library_for_verification")
    OldReader = open_readonly_library(R07, "r07_library_for_verification")
    verification = {
        "schema": "five-source-unified-catalog-r08-verification/1",
        "status": "candidate_ready_for_independent_review",
        "input_review_state": {
            "same_native_hd_r01": "passed",
            "ota_origin_r01": "passed",
            "same_native_hd_review_path": str(HD_REVIEW.relative_to(PROJECT)),
            "ota_origin_review_path": str(ORIGIN_REVIEW.relative_to(PROJECT)),
        },
        "pins": {
            "r07_manifest_sha256": EXPECTED["r07_manifest"],
            "r07_catalog_sha256": EXPECTED["r07_catalog"],
            "hd_manifest_sha256": EXPECTED["hd_manifest"],
            "hd_mapping_sha256": EXPECTED["hd_mapping"],
            "ota_origin_overlay_sha256": EXPECTED["origin_overlay"],
            "ota_origin_verification_sha256": EXPECTED["origin_verification"],
            "hd_review_sha256": sha_file(HD_REVIEW),
            "ota_origin_review_sha256": sha_file(ORIGIN_REVIEW),
        },
        "counts": {
            "mapped_calls": 6106,
            "mapped_groups": 1086,
            "held_original_calls": 312,
            "mapped_calls_by_source": {"OT": 1880, "OTA": 4207, "OTR": 19},
            "mapped_operations": {"file": 565, "replace_rgba": 521},
            "ota_origin_calls": 8799,
            "ota_origin_unique_keys": 1733,
            "ota_origin_nonzero_calls": 6343,
            "ota_origin_zero_calls": 2456,
            "ota_origin_mapped_intersection": 4207,
            "ota_origin_only_additional_calls": 4592,
            "ota_original_cids_from_mapped_calls": 1009,
            "service_retained_original_cids": 2,
            "retired_original_cids_and_objects": 1007,
            "retired_original_media_bytes": 359403624,
            "r08_main_media_objects": len(source_objects),
            "r08_service_media_objects": 1,
            "r08_total_media_objects": len(all_media),
        },
        "checks": {},
    }
    mapped_resolved = 0
    with Reader(out) as new, OldReader(R07) as old:
        for call_id, entry in map_entries.items():
            group = groups[entry["group_id"]]
            result = new.resolve(call_id)
            require(result.get("status") == "selected_hd" and
                    result.get("canonical_id") == group["highres_canonical_id"] and
                    result.get("operation") == group["operation"],
                    f"direct r08 resolve failed selected entity for {call_id}")
            require(result["geometry"].get("native_size") == entry["runtime_geometry"]["native_size"] and
                    result["geometry"].get("native_origin") == entry["runtime_geometry"]["native_origin"],
                    f"direct r08 resolve lost native geometry/origin for {call_id}")
            require(sha_bytes(json_bytes(result.get("original_request_and_gate"))) ==
                    entry["expected_original"]["original_request_and_gate_sha256"],
                    f"direct r08 resolve changed original call gate: {call_id}")
            expected_parts = [
                {"part": p["part"], "relative_path": p["relative_path"],
                 "sha256": p["sha256"], "bytes": p["bytes"]}
                for p in group.get("payload_parts", [])
            ]
            actual_parts = [
                {"part": p["part"], "relative_path": p["relative_path"],
                 "sha256": p["sha256"], "bytes": p["bytes"]}
                for p in result.get("parts", [])
            ]
            require(actual_parts == expected_parts, f"direct r08 resolve part mismatch: {call_id}")
            require(all(Path(p["path"]).is_relative_to(out) and Path(p["path"]).is_file()
                        for p in result.get("parts", [])),
                    f"r08 mapped call escapes its movable tree: {call_id}")
            mapped_resolved += 1
        require(mapped_resolved == 6106, "not all 6,106 mappings passed normal r08 resolve")

        held_resolved = 0
        for entry in held["entries"]:
            key = f"index:{entry['use_id']}"
            before, after = old.resolve(key), new.resolve(key)
            require(canonical_result(before) == canonical_result(after),
                    f"held original call changed in r08: {key}")
            require(after.get("status") == "selected_original", f"held original no longer selects source: {key}")
            held_resolved += 1
        require(held_resolved == 312, "held original sample count changed")

        origins_checked = 0
        for call_id in sorted(origin_call_ids):
            result = new.resolve(call_id)
            old_call = old.resolve(call_id)
            entry = origin_entries[old_call["asset_key"]]
            require(result["geometry"].get("native_origin") == entry["native_origin"] and
                    result["geometry"].get("native_size") == entry["native_size"],
                    f"ordinary resolve did not return source OTA geometry: {call_id}")
            origins_checked += 1
        require(origins_checked == 8799, "ordinary resolver OTA origin coverage changed")

        service_keys = [r[0] for r in new.db.execute(
            "SELECT binding_key FROM main.service_binding ORDER BY binding_key")]
        old_service_keys = [r[0] for r in old.db.execute(
            "SELECT binding_key FROM main.service_binding ORDER BY binding_key")]
        require(service_keys == old_service_keys and len(service_keys) == 337,
                "service binding keys changed")
        for key in service_keys:
            require(canonical_result(old.resolve(key)) == canonical_result(new.resolve(key)),
                    f"service key failed direct r08 resolve: {key}")
        field_rows = [dict(r) for r in new.db.execute(
            "SELECT service,locator_json,binding_key FROM main.service_field ORDER BY service,locator_json")]
        require(len(field_rows) == 308, "service field denominator changed")
        for row in field_rows:
            locator = json.loads(row["locator_json"])
            require(canonical_result(old.field(row["service"], locator)) ==
                    canonical_result(new.field(row["service"], locator)),
                    f"service field failed direct r08 field(): {row['service']} {row['locator_json']}")

        selector_before = [tuple(r) for r in old.db.execute(
            "SELECT * FROM base.asset_selector ORDER BY use_id")]
        selector_after = [tuple(r) for r in new.db.execute(
            "SELECT * FROM base.asset_selector ORDER BY use_id")]
        require(selector_before == selector_after, "asset_selector gates changed")
        targets_before = [tuple(r) for r in old.db.execute(
            "SELECT * FROM base.asset_use_target ORDER BY use_id,mode,selector")]
        targets_after = [tuple(r) for r in new.db.execute(
            "SELECT * FROM base.asset_use_target ORDER BY use_id,mode,selector")]
        require(targets_before == targets_after, "conditional/source-only target rows changed")
        dynamic_rows = [dict(r) for r in new.db.execute(
            "SELECT asset_source,asset_key,canonical_id FROM base.asset_use_target "
            "WHERE use_id=83807 AND mode='conditional' ORDER BY selector")]
        require(len(dynamic_rows) == 56 and len({r["asset_key"] for r in dynamic_rows}) == 32 and
                len({r["canonical_id"] for r in dynamic_rows}) == 26,
                "OTA #83807 conditional alias/member/entity counts changed")
        for row in dynamic_rows:
            require(new.source_alias(row["asset_source"], row["asset_key"]) ==
                    old.source_alias(row["asset_source"], row["asset_key"]),
                    f"OTA backlog source alias changed: {row['asset_key']}")
            new_parts, old_parts = new._parts(row["canonical_id"]), old._parts(row["canonical_id"])
            require([(p["relative_path"], p["sha256"], p["bytes"]) for p in new_parts] ==
                    [(p["relative_path"], p["sha256"], p["bytes"]) for p in old_parts],
                    f"OTA backlog conditional media parts changed: {row['asset_key']}")
        dynamic_call = new.resolve("index:83807")
        require(dynamic_call.get("canonical_id") is None and dynamic_call.get("parts") == [] and
                dynamic_call.get("status") == old.resolve("index:83807").get("status"),
                "OTA #83807 unresolved call was converted into a pseudo-static asset")

        gallery_rows = [dict(r) for r in new.db.execute(
            "SELECT use_id,mode,selector,asset_source,asset_key,canonical_id FROM base.asset_use_target "
            "WHERE use_id IN (83703,83704) ORDER BY use_id")]
        require(len(gallery_rows) == 2 and all(r["mode"] == "source_only" for r in gallery_rows),
                "OTA PV1/PV2 original source-only bindings changed")
        for row in gallery_rows:
            require(new._parts(row["canonical_id"]) and old._parts(row["canonical_id"]),
                    f"original OTA gallery video is unavailable: {row['asset_key']}")
            require([(p["sha256"], p["bytes"]) for p in new._parts(row["canonical_id"])] ==
                    [(p["sha256"], p["bytes"]) for p in old._parts(row["canonical_id"])],
                    f"original OTA gallery video bytes changed: {row['asset_key']}")
        approved = [dict(r) for r in new.db.execute(
            "SELECT * FROM base.approved_movie ORDER BY source,asset_key")]
        require(len(approved) == 14 and len({r["canonical_id"] for r in approved}) == 12,
                "approved subtitle movie alias/entity count changed")
        for item in approved:
            require(new.source_alias(item["source"], item["asset_key"]) ==
                    old.source_alias(item["source"], item["asset_key"]),
                    f"approved movie alias changed: {item['asset_key']}")
            require(new._parts(item["canonical_id"]) and old._parts(item["canonical_id"]),
                    f"approved subtitle movie payload is unavailable: {item['asset_key']}")
            require([(p["sha256"], p["bytes"]) for p in new._parts(item["canonical_id"])] ==
                    [(p["sha256"], p["bytes"]) for p in old._parts(item["canonical_id"])],
                    f"approved subtitle movie bytes changed: {item['asset_key']}")

        trans_doc = load_json(R07 / "provenance" / "transparent-canvas-dedup-r01.json")
        transparent_checked = 0
        for group in trans_doc["groups"]:
            shared = group["shared_entity"]["canonical_id"]
            for call in group["calls"]:
                key = call["call_id"]
                require(key not in map_entries,
                        f"transparent-canvas call unexpectedly entered the HD map: {key}")
                before, after = old.resolve(key), new.resolve(key)
                require(canonical_result(before) == canonical_result(after),
                        f"transparent-canvas call changed in r08: {key}")
                geometry = after["geometry"]
                require(geometry.get("native_size") == [197, 24] and
                        geometry.get("native_origin") == [27, 0],
                        f"transparent source geometry/origin contract changed: {key}")
                if call["source"] == "OT":
                    require(geometry.get("source_content_rect") == [27, 0, 224, 24] and
                            geometry.get("preserved_source_canvas", {}).get("native_size") == [224, 24],
                            f"OT original wide canvas was not retained: {key}")
                else:
                    require(call["source"] == "OTR" and
                            geometry.get("source_content_rect") == [0, 0, 197, 24] and
                            geometry.get("source_world_visible_rect") == [27, 0, 224, 24] and
                            geometry.get("preserved_source_canvas", {}).get("native_size") == [197, 24],
                            f"OTR signed-header geometry was not retained: {key}")
                require(after.get("canonical_id") == shared,
                        f"transparent shared entity changed: {key}")
                transparent_checked += 1
        require(transparent_checked == 23, "transparent-canvas call denominator changed")

        inheritance_before = [tuple(r) for r in old.db.execute(
            "SELECT * FROM base.asset_inheritance ORDER BY use_id")]
        inheritance_after = [tuple(r) for r in new.db.execute(
            "SELECT * FROM base.asset_inheritance ORDER BY use_id")]
        require(len(inheritance_before) == 44 and inheritance_before == inheritance_after,
                "cross-call inheritance/save state rows changed")

        aliases_by_source = {
            row[0]: row[1] for row in new.db.execute(
                "SELECT source,count(*) FROM base.asset_alias GROUP BY source ORDER BY source")
        }
        require(sum(aliases_by_source.values()) == 43675 and
                set(aliases_by_source) == {"OT", "OTA", "OTR", "OTV", "NP"},
                "five-source alias table changed")
        for source in sorted(aliases_by_source):
            row = new.db.execute(
                "SELECT asset_key FROM base.asset_alias WHERE source=? ORDER BY asset_key LIMIT 1",
                (source,)).fetchone()
            require(new.source_alias(source, row[0]) == old.source_alias(source, row[0]),
                    f"public source_alias() changed for {source}")

        package_files = list(new.packaging_files())
        require(len(package_files) == 39690, f"packaging_files returned {len(package_files)} objects")
        package_paths = [p["relative_path"] for p in package_files]
        require(len(package_paths) == len(set(package_paths)), "packaging files have duplicate relative paths")
        for item in package_files:
            target = Path(item["source_path"])
            source = path_for(R07, item["relative_path"])
            require(target.is_relative_to(out) and target.is_file() and os.path.samefile(target, source),
                    f"packaging media is missing, external or copied: {item['relative_path']}")
        metadata = list(new.packaging_metadata())
        require(len(metadata) == 4, f"packaging_metadata returned {len(metadata)} items")
        for item in metadata:
            path = Path(item["source_path"])
            require(path.is_relative_to(out) and path.is_file() and
                    path.stat().st_size == item["bytes"] and sha_file(path) == item["sha256"],
                    f"packaging metadata points outside r08 or has a bad hash: {item['relative_path']}")

        verification["checks"] = {
            "direct_normal_resolve_6106_mappings": mapped_resolved,
            "held_original_calls_unchanged": held_resolved,
            "direct_normal_resolve_ota_origin_calls": origins_checked,
            "ota_gallery_pv1_pv2_source_only_targets": len(gallery_rows),
            "service_binding_keys_resolved": len(service_keys),
            "service_fields_resolved": len(field_rows),
            "ota_83807_conditional_aliases": len(dynamic_rows),
            "ota_83807_source_member_keys": len({r["asset_key"] for r in dynamic_rows}),
            "ota_83807_canonical_entities": len({r["canonical_id"] for r in dynamic_rows}),
            "approved_subtitle_movie_aliases": len(approved),
            "approved_subtitle_movie_entities": len({r["canonical_id"] for r in approved}),
            "transparent_canvas_calls": transparent_checked,
            "cross_call_inheritance_rows": len(inheritance_after),
            "five_source_alias_counts": aliases_by_source,
            "packaging_files": len(package_files),
            "packaging_metadata": len(metadata),
            "all_media_hardlinks_candidate_local": len(package_files),
            "all_metadata_paths_candidate_local": len(metadata),
            "reader_api": ["resolve", "source_alias", "field", "packaging_files", "packaging_metadata"],
            "default_index_or_installation_modified": False,
            "engine_or_game_started": False,
        }

    verification["checks"]["move_after_independent_read"] = {
        "status": "external_probe_required",
        "reason": "Windows keeps the running builder file open; the candidate directory must be moved by a process launched outside it.",
        "tested": ["ordinary resolve", "service key", "service field", "packaging_files", "packaging_metadata"],
    }
    verification["counts"]["candidate_media_paths_hardlinked"] = linked_objects
    verification["counts"]["retired_media_payload_bytes_not_shipped"] = retired_bytes
    verification["r08_catalog_sha256"] = sha_file(HERE / "catalog.sqlite3")
    r08_catalog_bytes = (HERE / "catalog.sqlite3").stat().st_size
    verification["r08_service_catalog_sha256"] = sha_file(HERE / "service-catalog.sqlite3")
    verification["r08_reader_sha256"] = sha_file(HERE / "service_library.py")
    verification["retirement_closure"] = closure_receipt
    verification["physical_storage"] = {
        "r07_catalog_copy_source_bytes": catalog_bytes,
        "r08_catalog_bytes": r08_catalog_bytes,
        "r08_catalog_growth_over_r07": r08_catalog_bytes - catalog_bytes,
        "media_payload_bytes_copied": 0,
        "media_payload_bytes_not_shipped": retired_bytes,
        "media_paths_hardlinked": linked_objects,
    }
    verification["limitations"] = [
        "This is an offline library/package test; it did not launch Godot, an original game, or an installed build.",
        "The r08 candidate does not change the stable default library or installation.",
        "The 270 NP source-bound original uses and 42 OTV stage sprites remain under r07 selection and geometry.",
    ]
    (HERE / "verification.json").write_text(
        json.dumps(verification, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    readme = f"""# 五源定稿素材库统一取件 r08

状态：候选已自测，待 r08 独立审查。此目录是单一可移动离线取件树；所有运行查询直接读取本目录的 catalog.sqlite3、service-catalog.sqlite3 与 objects/，不叠加 r07 或差量适配器。默认索引、工程读本入口和现行安装均未改。

## 内容与普通入口

- catalog.sqlite3：r07 主库的独立工作副本。6106 个逐原位调用直接选择已审同原图高清实体；8799 个 OTA 原图调用的源头坐标直接写入各自 geometry。原别名、原请求门、条件目标、重定向、服务字段、影片绑定与未决状态都留在库中。
- service-catalog.sqlite3、service_library.py：r07 唯一库读取 API 的原文件；resolve、source_alias、field、packaging_files、packaging_metadata 仍是普通入口。
- objects/：合计 {len(all_media):,} 个唯一文件路径，全部是同卷硬链接。运行时返回路径均落在本目录。
- provenance/：r07 固定证据、高清映射及其独审、OTA 原点覆盖及其独审的同字节证据链接。catalog.sqlite3 内的 r08_retired_media_evidence 审计表列出已退役原尺寸实体的规范身份、原文件摘要、原归档来源和受影响调用。

普通入口示例：

    python -B -X utf8 .\\service_library.py . --binding index:61394
    python -B -X utf8 .\\service_library.py . --binding index:62415
    python -B -X utf8 .\\service_library.py . --binding service:OTA:24_5b:10467:sr.dat:load
    python -B -X utf8 .\\service_library.py . --field np-asuka-ending '[\\"steps\\",0,\\"background\\"]'
    python -B -X utf8 .\\service_library.py . --packaging-paths

把整个目录移到其他位置后，将命令中的点改为移动后的目录即可。r08 通过同卷改名到临时位置后再次以普通入口读取，已核直接调用、服务键、字段和两种打包清单都只从移动后的目录返回。

## 高清选择与原点

- 映射严格使用 1086 个完整原画布组及 6106 个可执行原调用（OT 1880、OTA 4207、OTR 19）；565 组为完整文件，521 组为 replace_rgba。每条调用在 r08 主库直接绑定唯一已审目标，原始 asset_call 的位置、原请求、门、别名和旧选用证据保留。
- 312 个有源像素裁图、槽位或帧区域要求的调用继续选原件：NP 270，OTV 42。已高清但不在本轮重选中的 640 个 OTA 调用也留原实体，只在原调用 geometry 上补其自身 OTA 原点。
- OTA 的 8799 次已证原图调用使用同一个源 ELG 头部原点覆盖，其中 4207 次与高清重选相交，另有 3952 次原尺寸与 640 次既有高清调用。组合时直接填入同一次调用 geometry 的 native_origin，不叠加偏移。
- #83807 的 56 个条件别名仍需原活动、语音表和匹配别名命中；PV1/PV2 仍是原 source_only MPEG。四组透明画布共享实体仍保留原 224×24 源画布、[27,0] 原点、显式位置和 23 次原调用。服务实体继续按原服务键读取。

## 退役闭包与实际文件变化

6106 条映射涉及 1009 个不同原尺寸规范实体。两项被 r06 服务库的 service_binding 直接读取（800×600 与 800×1200 图），即使正文调用已重选也仍保留。其余 1007 项不再被任何未映射原调用（含无 UseID 调用）、动态/源直取目标、继承槽、批准影片、重定向、已选高清配方或服务绑定引用。退役对象合计 359,403,624 字节；它们的规范 ID、原媒体摘要、来源路径、调用锚和别名身份留在 r08 审计表及原位别名/映射证据中。

r07 有 40,696 个正文对象和 1 个服务对象；r08 打包清单有 {len(source_objects):,} 个正文对象与 1 个服务对象，共 {len(all_media):,} 个。媒体本体没有复制字节：每个运行文件均与 r07 文件同卷硬链接。r08 主 SQLite 库从 814,399,488 字节增长到 {r08_catalog_bytes:,} 字节，其中新增 {r08_catalog_bytes - catalog_bytes:,} 字节用于单库原位映射与退役审计；服务库、原媒体和固定输入证据均复用链接。

## 验证与边界

固定输入：r07 manifest {EXPECTED['r07_manifest']}；高清 manifest {EXPECTED['hd_manifest']}、mapping {EXPECTED['hd_mapping']}；OTA 原点覆盖 {EXPECTED['origin_overlay']}。两项输入均已有独审通过。完整自检计数、SHA、逐用点解析、动态门、服务/字段、影片、透明画布、打包和移动读取结果见 verification.json；退役实体闭包写入库内 r08_retired_media_evidence。

本候选只证明离线统一目录与读取/打包路径；没有启动 Godot、原游戏或安装版，也没有验证最终画音、运行时输入或整场播放。它仍需 r08 单独独立审查，之后才由总控决定是否更新稳定入口。
"""
    (HERE / "README.md").write_text(readme, encoding="utf-8")

    manifest = {
        "schema": "five-source-unified-catalog-r08-manifest/1",
        "version": "统一取件-r08",
        "status": "candidate_ready_for_independent_review",
        "inputs": {
            "r07_manifest_sha256": EXPECTED["r07_manifest"],
            "r07_catalog_sha256": EXPECTED["r07_catalog"],
            "hd_manifest_sha256": EXPECTED["hd_manifest"],
            "hd_mapping_sha256": EXPECTED["hd_mapping"],
            "hd_review_path": str(HD_REVIEW.relative_to(PROJECT)),
            "hd_review_sha256": sha_file(HD_REVIEW),
            "ota_origin_overlay_sha256": EXPECTED["origin_overlay"],
            "ota_origin_verification_sha256": EXPECTED["origin_verification"],
            "ota_origin_review_path": str(ORIGIN_REVIEW.relative_to(PROJECT)),
            "ota_origin_review_sha256": sha_file(ORIGIN_REVIEW),
        },
        "catalog_sha256": sha_file(HERE / "catalog.sqlite3"),
        "service_catalog_sha256": sha_file(HERE / "service-catalog.sqlite3"),
        "reader_sha256": sha_file(HERE / "service_library.py"),
        "verification_sha256": sha_file(HERE / "verification.json"),
        "readme_sha256": sha_file(HERE / "README.md"),
        "counts": verification["counts"],
        "packaging_api_metadata_items": 4,
        "service_library_is_runtime_code_not_packaging_metadata": True,
        "media_payload_bytes_copied": 0,
        "catalog_copy_bytes": r08_catalog_bytes,
        "r07_catalog_copy_source_bytes": catalog_bytes,
        "r08_catalog_growth_over_r07": r08_catalog_bytes - catalog_bytes,
        "retired_native_payload_bytes_not_shipped": retired_bytes,
    }
    (HERE / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": manifest["status"],
        "catalog_sha256": manifest["catalog_sha256"],
        "catalog_bytes": r08_catalog_bytes,
        "r08_media_objects": len(all_media),
        "retired_objects": len(retire_objects),
        "retired_bytes": retired_bytes,
        "directly_verified_mappings": verification["checks"]["direct_normal_resolve_6106_mappings"],
        "directly_verified_ota_origins": verification["checks"]["direct_normal_resolve_ota_origin_calls"],
        "services": verification["checks"]["service_binding_keys_resolved"],
        "fields": verification["checks"]["service_fields_resolved"],
        "move_probe": verification["checks"]["move_after_independent_read"]["status"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    verify_and_build()
