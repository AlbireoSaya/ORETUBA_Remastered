"""Apply reviewed Ogg aliases and NP original-process classifications to r03."""

import argparse
from collections import Counter
from contextlib import closing
import json
import sqlite3

from audio_equivalence import compare, ogg_inventory, ogg_pcm_population
from dedup_audio import check_redirects, link_payload, merge_audio
from materialize import HERE, KNOWN_STOP, LIBRARY, SCRIPT, check, file_sha, input_path, json_text, read_json, source_catalog, verify


NP = SCRIPT / "逐场演出/NP"
NP_ALIGNMENT = NP / "np-r03-素材对位"
NP_ORIGINAL = NP / "np-r02"
NP_FACE = NP / "np-r04-动态同步脸"
OTA = SCRIPT / "逐场演出/OTA"
OTA_STOP_CORRECTION = OTA / "ota-waits-r02/素材用点勘误.jsonl"
OTA_STOP_REVIEW = OTA / "独审-原位画音与输入等待-ota-waits-r02.md"
ASSET_REVIEW = LIBRARY / "验收/独审-五源定稿候选-r03.md"
ASSET_REVIEW_SHA = "a46b79776b379a3fdab11f4bac3dbdb8dc8c87eaa84364e03bb3b88f3c449137"
OTA_REVIEW_SHA = "38fac8e20370a3f12b3e213452b110114ac0c3b22bb0ff266d143ac934fb8f3c"
OTA_STOP_CONFIRMED = "no_media_action_confirmed"
PROCEDURE = "np_original_procedure_no_new_asset"
CURRENT_STATE = "np_asset_choice_requires_original_active_state"
ABSENT_VOICE = "np_verified_absent_original_voice"
RULES = {
    "original_procedure_with_no_independent_file": ("dynamic_unresolved", PROCEDURE, PROCEDURE),
    "select_original_asset_or_original_mode7_at_current_state": (
        "dynamic_unresolved", CURRENT_STATE, CURRENT_STATE),
    "source_name_absent_at_verified_lookup": ("missing", "missing", ABSENT_VOICE),
}
EXPECTED = Counter({PROCEDURE: 275, CURRENT_STATE: 336, ABSENT_VOICE: 574})


def document_pin(path):
    return {"path": input_path(path), "sha256": file_sha(path)}


def pinned_rows(path, expected_sha):
    check(file_sha(path) == expected_sha, f"Input fingerprint drift: {path}")
    rows = list(source_catalog.read_rows(path))
    indexed = {r["use_id"]: r for r in rows}
    check(len(indexed) == len(rows), f"Non-unique original use IDs: {path}")
    return indexed


def np_evidence(base_receipt):
    align_path = NP_ALIGNMENT / "NP素材对位-r02-回执.json"
    aligned = NP_ALIGNMENT / "NP素材对位-r02.jsonl"
    native = NP_ORIGINAL / "原位素材用点.jsonl"
    voices = NP_ORIGINAL / "原语音用点.jsonl"
    face_proof_path = NP_FACE / "动态同步脸复核.json"
    face_sites = NP_FACE / "动态同步脸原位条件.jsonl"
    face_registry = NP_FACE / "动态同步脸原始登记.jsonl"
    alignment = read_json(align_path)
    check(alignment["library_catalog_sha256"] == base_receipt["storage"]["prior_catalog_sha256"],
          "NP alignment and r03 differ on their r02 input")
    rows = pinned_rows(aligned, alignment["assets_manifest_sha256"])
    originals = pinned_rows(native, alignment["np_original_use_manifest_sha256"])
    check(rows.keys() == originals.keys(), "NP source and alignment projections differ")
    voice = pinned_rows(voices, alignment["np_voice_manifest_sha256"])
    face_proof = read_json(face_proof_path)
    dynamic = pinned_rows(face_sites, face_proof["output_sha256"][face_sites.name])
    check(file_sha(face_registry) == face_proof["output_sha256"][face_registry.name]
          and face_proof["actual_original_selection_observed"] == 0
          and face_proof["no_final_admission_from_registration_alone"] is True,
          "NP registration and original-state proof have changed")
    counts = Counter()
    prepared = []
    for use_id, row in rows.items():
        relation = row["original_relation"]
        if relation not in RULES:
            continue
        prior, updated, reason = RULES[relation]
        source = originals[use_id]
        check(row["library_selection"] == prior and row["asset_key"] is None
              and source["relation"] == relation and row["canonical_id"] is None,
              f"NP source relation no longer matches the asset alignment: {use_id}")
        check((row["source"], row["scene"], row["site"], row["role"]) ==
              (source["source"], source["scene"], source["site"], source["role"]),
              f"NP source anchor drift: {use_id}")
        proof = {
            "relation": relation, "source_name": source["name"], "original_status": source["status"],
            "original_recipe": source.get("original_recipe"), "original_condition": source.get("condition"),
        }
        if reason == PROCEDURE:
            check(source["kind"] == "other" and source["final_binding"] == "procedure", use_id)
            proof["file_load_at_this_call"] = False
        elif reason == CURRENT_STATE:
            hit = dynamic[use_id]
            check((hit["source"], hit["scene"], hit["site"]) == (source["source"], source["scene"], source["site"])
                  and source["selector_rule"] == "face_consume"
                  and hit["choose_mode7_if_actual_all_lookups_miss"] is True, use_id)
            proof["original_state_selection"] = hit
            proof["source_gate_order"] = face_proof["source_gates"]
        elif reason == ABSENT_VOICE:
            hit = voice[use_id]
            check((hit["source"], hit["scene"], hit["site"]) == (source["source"], source["scene"], source["site"])
                  and hit["original_asset_key"] is None and hit["offline_playability"] is None
                  and hit["availability"] == "absent_from_verified_retail_and_local_originals", use_id)
            proof["original_archive_lookup"] = hit
        counts[reason] += 1
        prepared.append((row, prior, updated, reason, proof))
    check(counts == EXPECTED and len(dynamic) == counts[CURRENT_STATE], "NP classification denominators drifted")
    return prepared, [document_pin(p) for p in (align_path, aligned, native, voices, face_proof_path,
                                                 face_sites, face_registry)]


def change_np(db, changes, *, apply):
    types = Counter()
    roles = Counter()
    for row, before, after, reason, proof in changes:
        use_id = row["use_id"]
        actual = db.execute("""
            SELECT source,scene,site_json,asset_key,role,selection_status,canonical_id
            FROM asset_call WHERE use_id=?
        """, (use_id,)).fetchone()
        check(actual and (actual[0], actual[1], json.loads(actual[2]), *actual[3:]) ==
              ("NP", row["scene"], row["site"], None, row["role"], before, None),
              f"NP original request drift: {use_id}")
        if apply:
            db.execute("""
                UPDATE asset_call SET selection_status=?,reason=?,selection_evidence_json=?
                WHERE use_id=?
            """, (after, reason, json_text(proof), use_id))
        types[reason] += 1
        roles[row["role"]] += 1
    return {"by_original_relation": dict(types), "by_original_role": dict(roles)}


def check_and_apply_ota_stop(db, *, apply):
    note, = source_catalog.read_rows(OTA_STOP_CORRECTION)
    use_id = KNOWN_STOP["use_id"]
    row = db.execute("""
        SELECT source,scene,site_json,pc,asset_key,selection_status,canonical_id,selection_evidence_json
        FROM asset_call WHERE use_id=?
    """, (use_id,)).fetchone()
    check(row is not None and note["use_id"] == use_id, "OTA stop evidence lost its indexed use")
    check((*row[:2], json.loads(row[2]), row[3], row[4], row[5], row[6]) ==
          (note["source"], note["scene"], note["site"], note["offset"], None,
           "no_media_action_pending_review", None)
          and note["old_status"] == "dynamic" and note["request"] == "none"
          and note["record_sha256"] == "cb8e94585395648c6f3bc6cab036175ac90a79648f8e36919ffb2dd1c25a0c04"
          and file_sha(OTA_STOP_REVIEW) == OTA_REVIEW_SHA, "OTA stop review does not match the exact original call")
    evidence = json.loads(row[7])
    check(evidence == KNOWN_STOP, "OTA stop original evidence no longer matches the candidate")
    evidence.update(review="independently_verified", source_correction=note,
                    source_pins=[document_pin(path) for path in (OTA_STOP_CORRECTION, OTA_STOP_REVIEW)])
    if apply:
        db.execute("UPDATE asset_call SET selection_status=?,selection_evidence_json=? WHERE use_id=?",
                   (OTA_STOP_CONFIRMED, json_text(evidence), use_id))
    return evidence


def build(base, target, workers, dry_run):
    if not dry_run:
        check(not target.exists(), f"Frozen candidate already exists: {target}")
    source_db = base / "catalog.sqlite3"
    prior = read_json(base / "verification.json")
    sha = file_sha(source_db)
    check(prior["catalog_sha256"] == sha, "Frozen base SHA-256 drift")
    review = document_pin(ASSET_REVIEW)
    check(review["sha256"] == ASSET_REVIEW_SHA and sha in ASSET_REVIEW.read_text(encoding="utf-8"),
          "The complete r03 independent review does not match the frozen base")
    changes, inputs = np_evidence(prior)
    with closing(sqlite3.connect(source_catalog.readonly(source_db), uri=True)) as original:
        discovered, population = ogg_inventory(base, original, workers)
        sets = {frozenset(row["object_id"] for row in refs) for refs in discovered.values()}
        pcm_sets, pcm_population = ogg_pcm_population(base, original, workers)
        check(pcm_sets == sets, "The full PCM and serial-normalized Ogg inventories find different audio groups")
        groups = compare(base, discovered, check_serial_only=True)
        affected_names = [{row["asset_key"].casefold().rsplit(":", 1)[-1].rsplit("/", 1)[-1]
                           for row in group["aliases"]} for group in groups]
        check(len(groups) == 3 and {frozenset(members) for members in affected_names} ==
              {frozenset(("se015.ogg", "se026.ogg")), frozenset(("se157.ogg", "se158.ogg")),
               frozenset(("se034.ogg", "se045.ogg"))}
              and all(g["status"] == "ogg_stream_serial_only_and_empty_playback_metadata" for g in groups),
              "The reviewed Ogg identities or their round-trip proof no longer match")
        check_redirects(original, groups)
        estimates = {
            "audio_equal_groups": len(groups), "base_catalog_sha256": sha,
            "ogg_inventory": {**population, **pcm_population},
            "bytes_removed_from_consumer_tree": sum(g["bytes_potentially_avoided"] for g in groups),
            "np": change_np(original, changes, apply=False),
            "ota_stop": check_and_apply_ota_stop(original, apply=False),
        }
        if dry_run:
            return estimates
        target.mkdir()
        with closing(sqlite3.connect(target / "catalog.sqlite3")) as db:
            original.backup(db)
            db.execute("PRAGMA foreign_keys=ON")
            audio_objects, audio_calls = merge_audio(db, groups, existing_redirects=True)
            stats = change_np(db, changes, apply=True)
            stop = check_and_apply_ota_stop(db, apply=True)
            db.execute("INSERT INTO metadata VALUES(?,?)", ("r04_np_original_state_inputs", json_text(inputs)))
            rows = db.execute("SELECT relative_path,bytes FROM media_object ORDER BY relative_path").fetchall()
            db.commit()
    asset_bytes = sum(length for _, length in rows)
    check((prior["object_files_verified"] - len(rows), prior["object_bytes_verified"] - asset_bytes) ==
          (audio_objects, estimates["bytes_removed_from_consumer_tree"]), "Consumer-tree delta drift")
    print(f"Reusing {len(rows)} curated files, with {audio_objects} further Ogg aliases consolidated", flush=True)
    link_payload(base, target, [path for path, _ in rows], workers)
    output = verify(target, workers, baseline=base)
    output["r04_np_original_state"] = {**stats, "inputs": inputs}
    output["r04_ogg_inventory"] = estimates["ogg_inventory"]
    output["r04_ota_stop"] = stop
    output["r04_review"] = review
    output["storage"] = {
        "reused_from": input_path(base), "prior_catalog_sha256": sha,
        "prior_verification_sha256": file_sha(base / "verification.json"),
        "hardlinks_created": len(rows), "asset_bytes_copied": 0,
        "equivalent_audio_objects_removed": audio_objects, "audio_key_uses_redirected": audio_calls,
        "equivalent_audio_bytes_removed_from_consumer_tree": estimates["bytes_removed_from_consumer_tree"],
    }
    proof = target / "audio-serial-equivalence.json"
    proof.write_bytes((json.dumps({"base_catalog_sha256": sha, "groups": groups}, ensure_ascii=False,
                                  indent=2) + "\n").encode("utf-8"))
    output["ogg_serial_equivalence_sha256"] = file_sha(proof)
    pending = target / ".verification.pending.json"
    pending.write_bytes((json.dumps(output, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    pending.rename(target / "verification.json")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.workers <= 8:
        parser.error("Expected 1–8 workers")
    result = build(HERE / "r03", HERE / "r04", args.workers, args.dry_run)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
