"""Bind original NP motion calls to the already active asset without loading a file."""

import argparse
from collections import Counter
from contextlib import closing
import json
import sqlite3

from dedup_audio import link_payload
from materialize import HERE, SCRIPT, check, file_sha, input_path, json_text, read_json, source_catalog, verify


EVIDENCE = SCRIPT / "逐场演出/NP/np-r03-素材对位"
MOTION = EVIDENCE / "原活动素材承接-r01.jsonl"
MOTION_PROOF = EVIDENCE / "原活动素材承接-r01-回执.json"
ALIGNMENT_PROOF = EVIDENCE / "NP素材对位-r01-回执.json"
STATE = "reuse_active_no_new_load"
SQL = """
CREATE TABLE asset_inheritance(
    use_id INTEGER PRIMARY KEY REFERENCES asset_call(use_id),
    producer_use_id INTEGER NOT NULL REFERENCES asset_call(use_id),
    canonical_id_if_producer_still_active TEXT NOT NULL REFERENCES canonical_asset,
    runtime_slot_json TEXT NOT NULL,
    original_guard TEXT NOT NULL,
    file_load_at_this_call INTEGER NOT NULL CHECK (file_load_at_this_call=0),
    original_static_lookup_json TEXT NOT NULL,
    source_evidence_json TEXT NOT NULL
)
"""


def checked_input(base_receipt):
    motion_sha = file_sha(MOTION)
    source = read_json(MOTION_PROOF)
    comparison_sha = file_sha(ALIGNMENT_PROOF)
    alignment = read_json(ALIGNMENT_PROOF)
    check(motion_sha == source["motion_calls_sha256"] and comparison_sha == source["asset_receipt_sha256"],
          "NP motion proof fingerprints changed")
    check(alignment["library_catalog_sha256"] == base_receipt["storage"]["prior_catalog_sha256"],
          "NP motion list was aligned against a different image baseline")
    rows = list(source_catalog.read_rows(MOTION))
    check(len(rows) == len({r["use_id"] for r in rows}) == source["motion_calls"] == 44,
          "Incomplete NP original motion ledger")
    return rows, {input_path(path): file_sha(path) for path in (MOTION, MOTION_PROOF, ALIGNMENT_PROOF)}


def original_call(conn, use_id):
    raw = conn.execute("""
        SELECT source,scene,site_json,asset_key,role,selection_status,canonical_id,selection_evidence_json
        FROM asset_call WHERE use_id=?
    """, (use_id,)).fetchone()
    check(raw is not None, f"Unknown original use_id {use_id}")
    return (*raw[:2], json.loads(raw[2]), *raw[3:])


def transform(conn, motions):
    conn.execute(SQL)
    usage = Counter()
    previous_ids = set()
    for row in motions:
        use_id = row["use_id"]
        source, scene, site, asset_key, role, old_state, old_asset, old_evidence = original_call(conn, use_id)
        check((source, scene, site, asset_key, role, old_asset) == (
            "NP", row["scene"], row["site"], row["asset_key"], row["role"],
            row["catalog_reference_canonical_id"]), f"Motion anchor drift at {use_id}")
        producer = row["linked_original_producer"]
        producer_id = producer["use_id"]
        p_source, p_scene, p_site, p_key, p_role, p_state, p_asset, _ = original_call(conn, producer_id)
        check((p_source, p_scene, p_site, p_key, p_state, p_asset) == (
            source, scene, producer["site"], asset_key, producer["library_selection"],
            producer["canonical_id_if_this_producer_remains_active"]), f"Active producer drift at {use_id}")
        recipe = row["original_recipe"]
        if role == "reused_background_motion_source":
            slot = {"kind": "background"}
            producer_code = recipe["background_producer_CODE"]
            check(p_role in {"draw_bg", "scene_main"}, f"Unexpected original background producer {use_id}")
        else:
            check(role == "reused_bustshot_motion_source" and p_role == "bustshot",
                  f"Unexpected original motion / producer roles {use_id}")
            slot = {"kind": "character_slot", "slot": recipe["slot"]}
            producer_code = recipe["bustshot_producer_CODE"]
        check(recipe["resource_already_loaded"] is True and row["file_load_at_this_call"] is False
              and row["runtime_texture_source"] == "active_original_slot"
              and producer_code == p_site["CODE"] < site["CODE"], f"Unproven active slot {use_id}")
        old_lookup = {"canonical_id": old_asset, "selection_status": old_state,
                      "selection_evidence": json.loads(old_evidence) if old_evidence else None}
        conn.execute("INSERT INTO asset_inheritance VALUES(?,?,?,?,?,0,?,?)", (
            use_id, producer_id, p_asset, json_text(slot), row["source_guard"],
            json_text(old_lookup), json_text(row),
        ))
        conn.execute("""
            UPDATE asset_call SET selection_status=?,reason=?,canonical_id=NULL,selection_evidence_json=?
            WHERE use_id=?
        """, (STATE, "original_slot_retains_active_asset",
              json_text({"producer_use_id": producer_id, "file_load_at_this_call": False,
                         "active_slot": slot, "original_guard": row["source_guard"]}), use_id))
        previous_ids.add(old_asset)
        if old_asset != p_asset:
            usage[role] += 1

    removed = []
    for asset in sorted(previous_ids):
        if conn.execute("SELECT 1 FROM asset_call WHERE canonical_id=?", (asset,)).fetchone():
            continue
        check(not conn.execute("""
            SELECT 1 FROM approved_movie WHERE canonical_id=?
            UNION ALL SELECT 1 FROM asset_inheritance WHERE canonical_id_if_producer_still_active=?
            UNION ALL SELECT 1 FROM canonical_redirect WHERE canonical_id=?
        """, (asset, asset, asset)).fetchone(), f"Referenced asset lost its final consumer {asset}")
        parts = conn.execute("SELECT object_id FROM asset_part WHERE canonical_id=?", (asset,)).fetchall()
        conn.execute("DELETE FROM asset_part WHERE canonical_id=?", (asset,))
        conn.execute("DELETE FROM canonical_asset WHERE canonical_id=?", (asset,))
        for obj, in parts:
            if conn.execute("SELECT 1 FROM asset_part WHERE object_id=?", (obj,)).fetchone():
                continue
            row = conn.execute("""
                SELECT object_id,relative_path,bytes,byte_sha256 FROM media_object WHERE object_id=?
            """, (obj,)).fetchone()
            removed.append(dict(zip(("object_id", "relative_path", "bytes", "sha256"), row, strict=True)))
            conn.execute("DELETE FROM object_provenance WHERE object_id=?", (obj,))
            conn.execute("DELETE FROM media_object WHERE object_id=?", (obj,))
    return dict(usage), removed


def verify_motion(conn):
    rows = conn.execute("""
        SELECT u.use_id,u.selection_status,u.canonical_id,i.file_load_at_this_call,
               p.use_id,p.canonical_id,i.canonical_id_if_producer_still_active,
               p.scene,u.scene,p.source,u.source
        FROM asset_inheritance i JOIN asset_call u ON u.use_id=i.use_id
        JOIN asset_call p ON p.use_id=i.producer_use_id ORDER BY u.use_id
    """).fetchall()
    check(len(rows) == 44, "Unexpected NP active media row count")
    for r in rows:
        use_id, state, selected, load, producer, active, expected, p_scene, scene, p_source, source = r
        check((state, selected, load, p_source, p_scene) == (STATE, None, 0, source, scene)
              and active == expected and active is not None, f"Unexpected asset load or replacement {use_id}")
        fetch = """
            SELECT o.relative_path FROM asset_call c JOIN asset_part p USING(canonical_id)
            JOIN media_object o USING(object_id) WHERE c.use_id=?
        """
        check(conn.execute(fetch, (use_id,)).fetchone() is None
              and conn.execute(fetch, (producer,)).fetchone() is not None,
              f"The opened producer texture was not retained at {use_id}")
    return len(rows)


def build(base, target, workers):
    check(not target.exists(), f"Frozen candidate already exists: {target}")
    source_db = base / "catalog.sqlite3"
    prior = read_json(base / "verification.json")
    database_hash = file_sha(source_db)
    check(prior["catalog_sha256"] == database_hash, "Frozen base SHA-256 drift")
    motions, pins = checked_input(prior)
    target.mkdir()
    with closing(sqlite3.connect(source_catalog.readonly(source_db), uri=True)) as first:
        with closing(sqlite3.connect(target / "catalog.sqlite3")) as db:
            first.backup(db)
            db.execute("PRAGMA foreign_keys=ON")
            changed, removed = transform(db, motions)
            confirmed = verify_motion(db)
            rows = db.execute("SELECT relative_path,bytes FROM media_object ORDER BY relative_path").fetchall()
            db.commit()
    check(sum(changed.values()) == 30 and len(removed) == 2, "NP adopted deltas drifted")
    expected_bytes = sum(size for _, size in rows)
    removed_bytes = sum(row["bytes"] for row in removed)
    check((prior["object_files_verified"] - len(rows), prior["object_bytes_verified"] - expected_bytes)
          == (len(removed), removed_bytes), "Unreferenced media counts do not agree")
    print(f"{confirmed} original motions inherit active slots; linking {len(rows)} kept objects", flush=True)
    link_payload(base, target, [path for path, _ in rows], workers)
    result = verify(target, workers, baseline=base)
    result["np_motion"] = {
        "inputs": pins, "verified_no_new_load_calls": confirmed,
        "would_have_opened_a_different_texture_by_static_lookup": changed,
        "omitted_objects_with_no_remaining_consumer": removed,
        "omitted_object_bytes_in_consumer_tree": removed_bytes,
    }
    result["storage"] = {
        "reused_from": input_path(base), "prior_catalog_sha256": database_hash,
        "prior_verification_sha256": file_sha(base / "verification.json"),
        "prior_payload_evidence": "same_files_as_verified_base",
        "hardlinks_created": len(rows), "asset_bytes_copied": 0,
    }
    pending = target / ".verification.pending.json"
    pending.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    pending.rename(target / "verification.json")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if not 1 <= args.workers <= 8:
        parser.error("Expected 1–8 workers")
    print(json.dumps(build(HERE / "r02", HERE / "r03", args.workers), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
