"""Publish original-format payloads and the exact conditional OTA history choices."""

import argparse
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys

from audit_unbound_sources import BASE_SHA, ORIGINAL_MEDIA, SHARED, USE_IDS
from dedup_audio import link_payload
from materialize import (
    Blob, HERE, LIBRARY, WORKSPACE, check, file_sha, input_path, inspect, json_text, read_json,
    source_catalog, verify,
)


FORMAT_EVIDENCE = HERE / "缺件与原格式证据-r01/核查.json"
FORMAT_EVIDENCE_SHA = "dadd2a51836371702cb5803f1be9211e1f309293675cf7516c00aa649ff8d69f"
R04_REVIEW = LIBRARY / "验收/独审-五源定稿候选-r04差量.md"
R04_REVIEW_SHA = "667acae8841d0c456a700165e68537701c8834494f6d040280166628c83bfeb7"
HISTORY_USE = 83807
HISTORY_SCENE = "main"
HISTORY_SITE = "native:0x43bee4"
HISTORY_STATUS = "original_conditional_history_lookup"
SQL = """
CREATE TABLE asset_selector(
    use_id INTEGER PRIMARY KEY REFERENCES asset_call(use_id),
    selector_kind TEXT NOT NULL,
    evidence_json TEXT NOT NULL
);
CREATE TABLE asset_use_target(
    use_id INTEGER NOT NULL REFERENCES asset_call(use_id),
    mode TEXT NOT NULL CHECK(mode IN ('conditional', 'source_only')),
    selector TEXT NOT NULL,
    asset_source TEXT NOT NULL,
    asset_key TEXT NOT NULL,
    canonical_id TEXT NOT NULL REFERENCES canonical_asset,
    evidence_json TEXT NOT NULL,
    PRIMARY KEY(use_id,mode,selector),
    FOREIGN KEY(asset_source,asset_key) REFERENCES asset_alias(source,asset_key)
) WITHOUT ROWID;
"""


def register_payload(db, blob, new):
    object_id, facts = inspect(blob)
    old = db.execute("SELECT kind,format,image_json FROM media_object WHERE object_id=?",
                     (object_id,)).fetchone()
    tag = json_text(facts) if facts else None
    if old:
        check(old == (blob.kind, blob.format, tag), f"Conflicting geometry or file kind {object_id}")
        check(db.execute("SELECT kind,operation FROM canonical_asset WHERE canonical_id=?",
                         (object_id,)).fetchone() == (blob.kind, "file"), f"Source payload is not a file {object_id}")
    else:
        relative = f"objects/{blob.sha256[:2]}/{blob.sha256}.{blob.format}"
        db.execute("INSERT INTO media_object VALUES(?,?,?,?,?,?,?)",
                   (object_id, blob.kind, blob.format, relative, blob.sha256, blob.bytes, tag))
        db.execute("INSERT INTO canonical_asset VALUES(?,?,?,?)", (object_id, blob.kind, "file", "{}"))
        db.execute("INSERT INTO asset_part VALUES(?,?,?)", (object_id, "main", object_id))
        new[relative] = blob.path
    origin = input_path(blob.path)
    check(db.execute("SELECT input_byte_sha256 FROM object_provenance WHERE object_id=? AND input_path=?",
                     (object_id, origin)).fetchone() in (None, (blob.sha256,)), "Source provenance conflict")
    db.execute("INSERT OR IGNORE INTO object_provenance VALUES(?,?,?)", (object_id, origin, blob.sha256))
    return object_id


def apply_exact_requests(db, source_proof, new):
    rows = source_proof["original_uses"]
    check(tuple(row["use_id"] for row in rows) == USE_IDS, "The 12-site work-package input drifted")
    changed = Counter()
    for item in rows:
        use = item["use_id"]
        record = db.execute("""
            SELECT source,scene,site_json,asset_key,selection_status,canonical_id,geometry_json
            FROM asset_call WHERE use_id=?
        """, (use,)).fetchone()
        check(record is not None and (*record[:2], json.loads(record[2]), *record[3:6]) ==
              (item["source"], item["scene"], item["site"], item["asset_key"], item["r04_selection_status"], None),
              f"Frozen exact source call drift {use}")
        canonical = None
        geometry = record[6]
        classification = item["proposed_state"]
        evidence = {"original_disposition": classification, "source_evidence": "unbound-source-evidence.json",
                    "source_evidence_sha256": FORMAT_EVIDENCE_SHA}
        if "exact_original_payload_id" in item:
            asset = item["shared_original"]
            source_path = WORKSPACE / asset["path"]
            check(source_path.is_relative_to(ORIGINAL_MEDIA), f"Invalid raw media source {source_path}")
            canonical = register_payload(db, Blob(source_path, asset["sha256"], asset["bytes"],
                                                  item["file"]["kind"], item["format"]), new)
            check(canonical == item["exact_original_payload_id"], f"Exact original payload changed {use}")
            evidence["original_asset_payload_id"] = canonical
            if item["format"] == "lag":
                state = "selected_native_animation_payload"
                frames = source_proof["animations"][item["animation_record"]]
                geometry = json_text({"native_container_canvas": frames["canvas"],
                                      "frame_count": frames["frame_count"], "duration_ms": frames["duration_ms"]})
                evidence["requires_format_consumer"] = "original_LAG_ELG_animation"
                evidence["original_animation_record"] = item["animation_record"]
            else:
                state = classification
                db.execute("INSERT INTO asset_use_target VALUES(?,?,?,?,?,?,?)",
                           (use, "source_only", "original_mpeg", item["source"], item["asset_key"],
                            canonical, json_text({"approved_final_subtitle_present": False,
                                                 "original_streams": item["offline_mpeg_decode"]["streams"]})))
                canonical = None
        elif use in (53462, 83777):
            state = "missing"
        else:
            state = classification
        db.execute("""
            UPDATE asset_call
            SET selection_status=?,reason=?,canonical_id=?,geometry_json=?,selection_evidence_json=?
            WHERE use_id=?
        """, (state, classification, canonical, geometry, json_text(evidence), use))
        changed[state] += 1
    return dict(changed)


def new_history_alias(db, blob, item, archive_record, raw, native):
    key = item["asset_key"]
    source = db.execute("""
        SELECT entity_id,raw_sha256,record_json FROM original.asset WHERE source='OTA' AND asset_key=?
    """, (key,)).fetchone()
    if source:
        entity, archived_sha, native_json = source
        check(archived_sha == raw, f"Persistent original key has a different digest: {key}")
    else:
        entity = None
        native_json = json_text({**archive_record, **native, "raw_sha256": raw})
    baseline = db.execute("SELECT raw_sha256 FROM asset_alias WHERE source='OTA' AND asset_key=?",
                          (key,)).fetchone()
    if baseline:
        check(baseline == (raw,), f"Existing source alias drift: {key}")
        return False
    stock = {"status": "available", "source": "OTA", "asset_key": key, "name": item["member"],
             "path": input_path(blob.path), "original_sha256": raw, "sha256": blob.sha256,
             "media_format": "png", "bytes": blob.bytes, "rgba8_sha256": item["decoded_rgba_sha256"],
             "evidence": "exact_original_Sys_LPK_ELG_decoded_RGBA8"}
    db.execute("INSERT INTO asset_alias VALUES(?,?,?,?,?,?,?)",
               ("OTA", key, "image", entity, raw, native_json, json_text(stock)))
    return True


def add_conditional_history(db, history, evidence_hash, new):
    pinned = db.execute("""
        SELECT source,scene,site_json,asset_key,selection_status,canonical_id,original_ref_json
        FROM asset_call WHERE use_id=?
    """, (HISTORY_USE,)).fetchone()
    check(pinned and (pinned[0], pinned[1], json.loads(pinned[2]), *pinned[3:6]) ==
          ("OTA", HISTORY_SCENE, HISTORY_SITE, None, "dynamic_unresolved", None)
          and json.loads(pinned[6])["via"] == [{"pattern": "SYS/TH_%s.ELG"}], "Original OTA history request drift")
    assets = history["asset_identities"]
    positives = history["source_positive_aliases"]
    negatives = history["negative_paths"]
    check(len(positives) == len({a["alias"] for a in positives}) == 56
          and len(assets) == 32
          and {v["lookup_or_pointer_value"] for v in negatives.values()} == {0, -3, -5}
          and all(v["request"] is None for v in negatives.values()), "Unexpected OTA history proof denominator")
    visual = SHARED / "OTA/work/visual"
    sys.path.insert(0, str(visual))
    from archive import Archives
    from recipes import visual_elg

    added_aliases = 0
    media = {}
    with Archives() as archives:
        for item in assets:
            request, key = item["request"], item["asset_key"]
            row = archives.exact("SYS.LPK", item["member"])
            check(row and row["key"] == key and request.casefold() == "sys/" + item["member"].casefold(),
                  f"Wrong physical original history portrait {request}")
            raw = archives.read(row)
            native = visual_elg(raw)
            digest = sha256(raw).hexdigest()
            check((digest, native["visual_sha256"], [native["width"], native["height"]], native["origin"]) ==
                  (item["source_member_sha256"], item["decoded_rgba_sha256"], item["canvas"], item["origin"]),
                  f"Original OTA history portrait changed {request}")
            path = WORKSPACE / item["decoded_local_asset"]
            check(path.is_relative_to(WORKSPACE), f"Invalid decoded original path {path}")
            payload = Blob(path, item["local_png_sha256"], path.stat().st_size, "image", "png",
                           tuple(item["canvas"]), item["decoded_rgba_sha256"])
            object_id = register_payload(db, payload, new)
            added_aliases += new_history_alias(db, payload, item, row, digest, native)
            check(request not in media, f"Duplicate original expression {request}")
            media[request] = (key, object_id, native["origin"], item["canvas"])
    check(set(media) == {selector["request"] for selector in positives} and len(media) == 32,
          "The original conditional family differs from the disclosed outcomes")
    for selector in positives:
        key, obj, origin, size = media[selector["request"]]
        db.execute("INSERT INTO asset_use_target VALUES(?,?,?,?,?,?,?)",
                   (HISTORY_USE, "conditional", selector["alias"], "OTA", key, obj,
                    json_text({**selector, "native_origin": origin, "native_canvas": size,
                               "lookup_requires_original_backlog_active": True})))
    evidence = {
        "source_evidence": "ota-history-evidence.json", "source_evidence_sha256": evidence_hash,
        "selection_input": "original_voiceinf_matched_alias_row",
        "original_main_scope": "when native backlog requests a named portrait for the active history entry",
        "positive_aliases": len(positives), "distinct_member_keys": len(assets), "negative_paths": negatives,
        "no_request_if_original_outside_backlog": True,
    }
    db.execute("INSERT INTO asset_selector VALUES(?,?,?)",
               (HISTORY_USE, "original_voiceinf_history_alias", json_text(evidence)))
    db.execute("UPDATE asset_call SET selection_status=?,reason=?,selection_evidence_json=? WHERE use_id=?",
               (HISTORY_STATUS, HISTORY_STATUS, json_text(evidence), HISTORY_USE))
    return {**evidence, "unique_payloads": len({details[1] for details in media.values()}),
            "additional_original_aliases": added_aliases}


def build(base, target, history_path, expected_history_sha, workers):
    prior = read_json(base / "verification.json")
    check(not target.exists() and file_sha(base / "catalog.sqlite3") == prior["catalog_sha256"] == BASE_SHA,
          "Frozen r04 source changed or target already exists")
    check(file_sha(R04_REVIEW) == R04_REVIEW_SHA and file_sha(FORMAT_EVIDENCE) == FORMAT_EVIDENCE_SHA,
          "Frozen source evidence drift")
    evidence_hash = file_sha(history_path)
    check(evidence_hash == expected_history_sha, "OTA history proof drift")
    source_proof, history = read_json(FORMAT_EVIDENCE), read_json(history_path)
    check(source_proof["base_catalog_sha256"] == BASE_SHA, "Gap proof read a different baseline")
    check(source_proof["ota_installation"]["pe"]["sha256"] == history["original_exe_evidence_sha256"],
          "History and exact original requests use different OTA executables")
    target.mkdir()
    database = target / "catalog.sqlite3"
    new = {}
    with closing(sqlite3.connect(source_catalog.readonly(base / "catalog.sqlite3"), uri=True)) as original:
        with closing(sqlite3.connect(database.as_uri() + "?mode=rwc", uri=True)) as db:
            original.backup(db)
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("ATTACH DATABASE ? AS original", (source_catalog.readonly(source_catalog.UPSTREAM),))
            db.executescript(SQL)
            exact_stats = apply_exact_requests(db, source_proof, new)
            history_stats = add_conditional_history(db, history, evidence_hash, new)
            inherited = [relative for relative, in db.execute(
                "SELECT relative_path FROM media_object ORDER BY relative_path") if relative not in new]
            check(len(inherited) == prior["object_files_verified"], "Unrelated media objects changed")
            db.commit()
    link_payload(base, target, inherited, workers)
    for place, path in sorted(new.items()):
        physical = target / place
        physical.parent.mkdir(parents=True, exist_ok=True)
        os.link(path, physical)
    output = verify(target, workers, baseline=base, new_payloads=new)
    shutil.copyfile(FORMAT_EVIDENCE, target / "unbound-source-evidence.json")
    shutil.copyfile(history_path, target / "ota-history-evidence.json")
    output["r05_exact_original_requests"] = exact_stats
    output["r05_conditional_history"] = history_stats
    output["storage"] = {
        "prior_catalog_sha256": BASE_SHA, "prior_verification_sha256": file_sha(base / "verification.json"),
        "prior_independent_review_sha256": R04_REVIEW_SHA, "prior_objects_verified_by_same_file": len(inherited),
        "new_curated_payload_paths": sorted(new), "asset_bytes_copied": 0,
    }
    pending = target / ".verification.pending.json"
    pending.write_bytes((json.dumps(output, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    pending.rename(target / "verification.json")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ota-evidence", type=Path, required=True)
    parser.add_argument("--ota-sha256", required=True)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    if not 1 <= args.workers <= 8:
        parser.error("Expected 1–8 workers")
    print(json.dumps(build(HERE / "r04", HERE / "r05", args.ota_evidence.resolve(),
                           args.ota_sha256, args.workers), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
