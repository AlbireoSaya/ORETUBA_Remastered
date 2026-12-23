"""Publish the portable audio-deduplicated candidate without copying payloads."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import json
import os
import sqlite3

from audio_equivalence import audio_groups, compare
from materialize import HERE, check, file_sha, input_path, json_text, read_json, source_catalog, verify


SQL_REDIR = """
CREATE TABLE canonical_redirect(
    old_canonical_id TEXT PRIMARY KEY,
    canonical_id TEXT NOT NULL REFERENCES canonical_asset,
    reason TEXT NOT NULL,
    evidence_json TEXT NOT NULL
) WITHOUT ROWID
"""


def aliases_used_by(conn, obj):
    keys = conn.execute("SELECT canonical_id FROM asset_part WHERE object_id=?", (obj,)).fetchall()
    return {alias for key, in keys for alias in conn.execute("""
        SELECT DISTINCT c.source,c.asset_key,a.source_entity_id
        FROM asset_call c INDEXED BY call_canonical JOIN asset_alias a USING(source,asset_key)
        WHERE c.canonical_id=?
    """, (key,))}


def check_redirects(conn, groups):
    seen = set()
    for group in groups:
        chosen = group["proposed_shared_object"]
        if chosen is None:
            continue
        known = {(a["source"], a["asset_key"], a.get("source_entity_id", group["source_entity_id"]))
                 for a in group["aliases"]}
        objects = {row["object_id"] for row in group["aliases"]}
        check(not (seen & objects), "Two audio groups claim the same canonical object")
        seen.update(objects)
        for obj in objects - {chosen}:
            check(aliases_used_by(conn, obj) <= known, f"Unreviewed alias affected by the merge {obj}")
            check(conn.execute("SELECT operation FROM canonical_asset WHERE canonical_id=?", (obj,)).fetchone()
                  == ("file",), f"Candidate is not a one-file audio resource {obj}")


def merge_audio(conn, groups, *, existing_redirects=False):
    if not existing_redirects:
        conn.execute(SQL_REDIR)
    merged = 0
    calls_updated = 0
    for group in groups:
        chosen = group["proposed_shared_object"]
        if chosen is None:
            continue
        objects = {row["object_id"] for row in group["aliases"]}
        for obj in sorted(objects - {chosen}):
            if existing_redirects:
                conn.execute("UPDATE canonical_redirect SET canonical_id=? WHERE canonical_id=?", (chosen, obj))
            variants = conn.execute("""
                SELECT input_path,input_byte_sha256 FROM object_provenance WHERE object_id=? ORDER BY input_path
            """, (obj,)).fetchall()
            for path, sha in variants:
                exists = conn.execute("""
                    SELECT input_byte_sha256 FROM object_provenance WHERE object_id=? AND input_path=?
                """, (chosen, path)).fetchone()
                check(exists is None or exists == (sha,), f"Alias provenance conflicts at {path}")
                if exists is None:
                    conn.execute("INSERT INTO object_provenance VALUES(?,?,?)", (chosen, path, sha))
            redirected = conn.execute("UPDATE asset_call SET canonical_id=? WHERE canonical_id=?", (chosen, obj))
            check(redirected.rowcount > 0, f"No consumer referenced old audio object {obj}")
            calls_updated += redirected.rowcount
            conn.execute("DELETE FROM asset_part WHERE canonical_id=?", (obj,))
            conn.execute("DELETE FROM canonical_asset WHERE canonical_id=?", (obj,))
            conn.execute("DELETE FROM object_provenance WHERE object_id=?", (obj,))
            conn.execute("DELETE FROM media_object WHERE object_id=?", (obj,))
            conn.execute("INSERT INTO canonical_redirect VALUES(?,?,?,?)",
                         (obj, chosen, group["status"], json_text(group)))
            merged += 1
    return merged, calls_updated


def link_payload(base, target, relatives, workers):
    check(len(set(relatives)) == len(relatives), "The revised catalogue enumerates duplicate paths")
    paths = sorted((base / path, target / path) for path in relatives)
    for parent in sorted({new.parent for _, new in paths}):
        parent.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(lambda pair: os.link(*pair), paths))


def build(base, target, workers):
    check(not target.exists(), f"Frozen candidate already exists: {target}")
    source_db = base / "catalog.sqlite3"
    verified = read_json(base / "verification.json")
    sha = file_sha(source_db)
    check(sha == verified["catalog_sha256"], "Frozen base SHA-256 drift")
    with closing(sqlite3.connect(source_catalog.readonly(source_db), uri=True)) as first:
        audio = audio_groups(first)
        print(f"Checking playback for {len(audio)} decoded-identity groups", flush=True)
        groups = compare(base, audio)
        check_redirects(first, groups)
        print("Writing a source-call catalogue with the verified audio redirects", flush=True)
        target.mkdir()
        with closing(sqlite3.connect(target / "catalog.sqlite3")) as conn:
            first.backup(conn)
            conn.execute("PRAGMA foreign_keys=ON")
            merged, calls = merge_audio(conn, groups)
            rows = conn.execute("SELECT relative_path,bytes FROM media_object ORDER BY relative_path").fetchall()
            conn.commit()
    retained_files = len(rows)
    retained_bytes = sum(size for _, size in rows)
    bytes_skipped = verified["object_bytes_verified"] - retained_bytes
    check((verified["object_files_verified"] - retained_files, bytes_skipped) == (
        merged, sum(group["bytes_potentially_avoided"] for group in groups)),
        "Physical candidate file counts do not agree with the redirects")
    print(f"Reusing {retained_files} objects with {merged} redundant encodings removed", flush=True)
    link_payload(base, target, [path for path, _ in rows], workers)
    result = verify(target, workers, baseline=base)
    result["storage"] = {
        "reused_from": input_path(base), "prior_catalog_sha256": sha,
        "prior_verification_sha256": file_sha(base / "verification.json"),
        "prior_payload_evidence": "full_bytes_rgba8_alpha_readback_rechecked_by_same_file",
        "hardlinks_created": retained_files, "asset_bytes_copied": 0,
        "encoded_audio_objects_removed_from_consumer_tree": merged,
        "encoded_audio_bytes_removed_from_consumer_tree": bytes_skipped,
        "calls_redirected": calls,
        "preserved_audio_groups_with_playback_differences": sum(
            group["proposed_shared_object"] is None for group in groups),
    }
    evidence = target / "audio-equivalence.json"
    evidence.write_text(json.dumps({"base_catalog_sha256": sha, "groups": groups}, ensure_ascii=False, indent=2)
                        + "\n", encoding="utf-8")
    result["audio_equivalence_sha256"] = file_sha(evidence)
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
    print(json.dumps(build(HERE / "r01", HERE / "r02", args.workers), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
