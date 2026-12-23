"""Check original-source admission, NP voice evidence and first-chapter joins."""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import json
import sqlite3

from materialize import HERE, LIBRARY, SCRIPT, check, file_sha, input_path, source_catalog


NP = SCRIPT / "逐场演出/NP/np-r02"
OTR_NOT_ADMITTED = set(range(697334, 697343)) | set(range(697358, 697367))
HD_REVIEW = LIBRARY / "验收/独审-五源高清图片绑定-build14-r03.md"


def check_site_only(db, candidate):
    rows = db.execute("""
        SELECT u.source,u.scene,u.use_id,u.site_json,u.asset_key,
               EXISTS (SELECT 1 FROM scope_use su WHERE su.use_id=u.use_id
                   AND json_extract(su.record_json,'$.status')='selected'
                   AND json_extract(su.record_json,'$.admit_assets')=1)
        FROM origin.asset_use u JOIN scope_scene sc USING(source,scene)
        WHERE sc.status='selected' AND json_extract(sc.record_json,'$.use_policy')='site_only'
    """)
    by_source = defaultdict(Counter)
    observed_otr = set()
    for source, scene, use, site, asset_key, admitted in rows:
        hits = candidate.execute("""
            SELECT source,scene,site_json,asset_key,canonical_id,selection_status
            FROM asset_call WHERE use_id=?
        """, (use,)).fetchall()
        check(len(hits) == 1 and tuple(hits[0][:4]) == (source, scene, site, asset_key),
              f"Site-only original row drift: {use}")
        hit = hits[0]
        by_source[source]["original_use_rows"] += 1
        by_source[source]["explicitly_admitted"] += bool(admitted)
        by_source[source]["selected_with_entity"] += hit[4] is not None
        check(admitted or hit[4] is None, f"Unadmitted site assigned an asset: {use}")
        if use in OTR_NOT_ADMITTED:
            check(source == "OTR" and scene == "s03c_01d.tob" and not admitted
                  and hit[5] == "candidate", f"OTR original option asset was incorrectly promoted: {use}")
            observed_otr.add(use)
    check(observed_otr == OTR_NOT_ADMITTED, "Missing or promoted one or more OTR option asset records")
    return {source: dict(by_source[source]) for source in source_catalog.SOURCES}


def check_np_voice(db):
    receipt = NP / "原语音回执.json"
    manifest = NP / "原语音用点.jsonl"
    proof = json.loads(receipt.read_bytes())
    check(file_sha(manifest) == proof["use_manifest_sha256"], "NP voice evidence drift")
    pins = json.loads(db.execute("SELECT value_json FROM metadata WHERE key='inputs'").fetchone()[0])
    check(proof["source_index_sha256"] == pins["original_index"]["sha256"],
          "NP voice evidence attaches to different original index")
    counts = Counter()
    missing_names = set()
    for row in source_catalog.read_rows(manifest):
        use = row["use_id"]
        hit = db.execute("""
            SELECT c.source,c.scene,c.site_json,c.asset_key,c.original_ref_json,c.selection_status,
                   c.canonical_id,m.byte_sha256
            FROM asset_call c LEFT JOIN asset_part p ON c.canonical_id=p.canonical_id AND p.part='main'
            LEFT JOIN media_object m ON p.object_id=m.object_id WHERE c.use_id=?
        """, (use,)).fetchone()
        check(hit and (hit[0], hit[1], json.loads(hit[2]), hit[3]) ==
              ("NP", row["scene"], row["site"], row["original_asset_key"]),
              f"NP voice original use mismatch: {use}")
        check(json.loads(hit[4])["name"].casefold() == row["requested_name"].casefold(),
              f"NP voice original member name mismatch: {use}")
        if row["availability"] == "original_disc_payload_matches_installed_bytes":
            media = row["offline_playability"]
            check(hit[5] == "selected_original" and hit[6] and hit[7] == media["ogg_sha256"]
                  and media["status"] == "offline_decode_nonzero_pcm", f"NP original voice mismatch: {use}")
            counts["original_decoded_and_same_ogg_payload"] += 1
        else:
            check(row["availability"] == "absent_from_verified_retail_and_local_originals" and
                  hit[5] == "missing" and hit[6] is None and hit[7] is None,
                  f"NP absent voice was replaced or misclassified: {use}")
            counts["observed_missing_original_voice"] += 1
            missing_names.add(row["requested_name"].casefold())
    counts["observed_missing_original_voice_names"] = len(missing_names)
    check(counts["original_decoded_and_same_ogg_payload"] == proof["present_sites"]
          and counts["observed_missing_original_voice"] == proof["missing_sites"]
          and counts["observed_missing_original_voice_names"] == proof["missing_distinct_names"],
          "NP voice counters do not agree with evidence")
    return {"files": {input_path(p): file_sha(p) for p in (receipt, manifest)}, **counts,
            "review_status": "pending_source_evidence_review"}


def check_showcase_calls(db, *, stop_confirmed=False):
    cin = db.execute("""
        SELECT use_id,pc,canonical_id,geometry_json
        FROM asset_call WHERE source='OT' AND scene='s01_02a.sob' AND use_id IN (5091,5098)
        ORDER BY use_id
    """).fetchall()
    check(len(cin) == 2 and [x[1] for x in cin] == [13792, 15744]
          and cin[0][2] == cin[1][2] and cin[0][2]
          and {tuple(json.loads(x[3])["native_origin"]) for x in cin} == {(248, 98)},
          "OT CIN027 lost a use site or its shared texture / original anchor")
    visual = {
        5088: (12868, "OT:PIC.LPK/ec28.elg", "file", [800, 600], [1920, 1440]),
        5090: (13028, "OT:PIC.LPK/bg43.elg", "file", [800, 600], [1920, 1440]),
        5162: (27720, "OT:CHR.LPK/kaz01a.elg", "replace_rgba", [398, 585], [716, 1053]),
        5267: (40940, "OT:CHR.LPK/kaz01b.elg", "file", [321, 585], [1926, 3510]),
    }
    for use_id, expected in visual.items():
        row = db.execute("""
            SELECT pc,asset_key,operation,geometry_json FROM asset_call
            JOIN canonical_asset USING(canonical_id)
            WHERE source='OT' AND scene='s01_02a.sob' AND use_id=?
        """, (use_id,)).fetchone()
        check(row is not None, f"No selection for first-chapter visual use {use_id}")
        geometry = json.loads(row[3])
        check((*row[:3], geometry["native_size"], geometry["raster_size"]) == expected,
              f"First-chapter texture or original geometry changed: {use_id}")
    se809 = db.execute("""
        SELECT pc,asset_key,selection_status FROM asset_call
        WHERE source='OT' AND scene='s01_02a.sob' AND use_id=5089 AND canonical_id IS NOT NULL
    """).fetchone()
    check(se809 == (12956, "OT:SE.LPK/se809.ogg", "selected_original"), "SE809 original call drift")
    g850 = db.execute("""
        SELECT count(*),count(DISTINCT asset_key) FROM asset_call
        WHERE source='OT' AND use_id IS NULL AND role='G850_line_sound'
            AND selection_status='selected_original'
            AND json_extract(original_ref_json,'$.request.audio_slot')=7
    """).fetchone()
    check(g850 == (2321, 339), "G850 archive member / slot accounting is incomplete")
    patch_calls = db.execute("""
        SELECT count(*),count(DISTINCT json_extract(selection_evidence_json,
           '$.preserved_exact_original_state_instead_of_screen_overlay.binding'))
        FROM asset_call WHERE json_extract(selection_evidence_json,
            '$.preserved_exact_original_state_instead_of_screen_overlay') IS NOT NULL
          AND selection_status='selected_original'
    """).fetchone()
    check(patch_calls == (364, 42) and not db.execute(
        "SELECT 1 FROM canonical_asset WHERE operation='source_over'").fetchone(),
        "Screen-only overlay was chosen over an exact original state")
    hd = dict(db.execute("""
        SELECT json_extract(selection_evidence_json,'$.intent'),count(*)
        FROM asset_call WHERE selection_status='selected_hd' GROUP BY 1
    """))
    check(sum(hd.values()) == 16233 - 364, "HD adoption does not reconcile to the review denominator")
    hd_unplaced = db.execute("""
        SELECT count(*),count(DISTINCT json_extract(selection_evidence_json,'$.binding'))
        FROM asset_call WHERE selection_status='selected_hd'
            AND json_extract(geometry_json,'$.native_origin') IS NULL
    """).fetchone()
    check(hd_unplaced == (1064, 469), "HD origins no longer match the independent review")
    review_pin = file_sha(HD_REVIEW)
    check(review_pin == "9a415ae1458ad2cd91f5442b00ad97a0c0f7ac6f3af71bebfab373d92ced8ea7",
          "Independent HD review drift")
    stop = db.execute("""
        SELECT original_status,selection_status,canonical_id FROM asset_call WHERE use_id=74158
    """).fetchone()
    stop_state = "no_media_action_confirmed" if stop_confirmed else "no_media_action_pending_review"
    check(stop == ("dynamic", stop_state, None),
          "OTA stop evidence overrides or contradicts the original indexed row")
    return {"ot_cin027_two_original_calls": [r[0] for r in cin],
            "ot_chapter01_visual_uses": list(visual), "ot_chapter01_se809_use": 5089,
            "ot_g850_calls": g850[0], "ot_g850_distinct_members": g850[1],
            "original_states_kept_instead_of_hd_screen_overlay_calls": patch_calls[0],
            "original_states_kept_instead_of_hd_screen_overlay_bindings": patch_calls[1],
            "hd_review": {"path": input_path(HD_REVIEW), "sha256": review_pin,
                          "admitted_hd_use_counts": hd, "uses_without_origin": hd_unplaced[0],
                          "bindings_without_origin": hd_unplaced[1]},
            f"ota_{stop_state}": 74158}


def check_review_r04(db):
    from apply_review_r04 import ABSENT_VOICE, CURRENT_STATE, EXPECTED, PROCEDURE
    rows = db.execute("""
        SELECT reason,selection_status,role,count(*),
            sum(asset_key IS NOT NULL OR canonical_id IS NOT NULL),
            sum(CASE WHEN reason=? AND json_extract(selection_evidence_json,'$.file_load_at_this_call') IS NOT 0
                     THEN 1 WHEN reason=? AND json_extract(selection_evidence_json,
                     '$.original_state_selection.choose_mode7_if_actual_all_lookups_miss') IS NOT 1
                     THEN 1 ELSE 0 END)
        FROM asset_call WHERE source='NP' AND reason IN (?,?,?)
        GROUP BY reason,selection_status,role
    """, (PROCEDURE, CURRENT_STATE, PROCEDURE, CURRENT_STATE, ABSENT_VOICE)).fetchall()
    counted = Counter()
    for reason, state, role, n, assigned, bad_proof in rows:
        check(state == ("missing" if reason == ABSENT_VOICE else reason) and assigned == 0
              and bad_proof == 0, f"NP original condition disagrees with takeout for {role}")
        counted[reason] += n
    check(counted == EXPECTED, "NP original-state categories are incomplete")
    samples = db.execute("""
        SELECT c.source,c.scene,c.pc,c.canonical_id,c.original_ref_json
        FROM asset_call c
        WHERE (c.source='OT' AND c.asset_key='OT:SE.LPK/se034.ogg' AND use_id IS NULL)
           OR (c.source='OTA' AND c.asset_key='ota:se.lpk:se045.ogg' AND canonical_id IS NOT NULL)
    """).fetchall()
    ot = [r for r in samples if r[0] == "OT"]
    check(len(samples) == 4 and len(ot) == 1 and ot[0][1:3] == ("s02_06f.sob", 25248)
          and json.loads(ot[0][4])["request"]["audio_slot"] == 7
          and len({r[3] for r in samples}) == 1 and ot[0][3],
          "OT G850 and OTA original SE calls do not share the single checked Ogg")
    audio = db.execute("""
        SELECT old_canonical_id,canonical_id FROM canonical_redirect
        WHERE reason='ogg_stream_serial_only_and_empty_playback_metadata'
    """).fetchall()
    check(len(audio) == 3 and len({row[1] for row in audio}) == 3, "Reviewed audio redirects are incomplete")
    return {"np_original_roles": dict(counted), "ogg_serial_duplicate_redirects": len(audio),
            "original_se034_se045_calls_preserved": len(samples)}


def check_source_r05(db, version):
    from apply_source_r05 import FORMAT_EVIDENCE_SHA, HISTORY_SITE, HISTORY_STATUS, HISTORY_USE
    original = version / "unbound-source-evidence.json"
    check(file_sha(original) == FORMAT_EVIDENCE_SHA, "Curated original media proof drift")
    source = json.loads(original.read_bytes())
    content_types = Counter()
    for item in source["original_uses"]:
        use = item["use_id"]
        hit = db.execute("""
            SELECT source,scene,site_json,asset_key,reason,canonical_id,selection_status
            FROM asset_call WHERE use_id=?
        """, (use,)).fetchone()
        check(hit and (*hit[:2], json.loads(hit[2]), hit[3], hit[4]) ==
              (item["source"], item["scene"], item["site"], item["asset_key"], item["proposed_state"]),
              f"Curated original source anchor drift {use}")
        if item.get("format") == "lag":
            check(hit[5:] == (item["exact_original_payload_id"], "selected_native_animation_payload"),
                  f"Original animation object lost {use}")
            content_types["lag_original_calls"] += 1
        elif item.get("format") == "mpg":
            chosen = db.execute("""
                SELECT canonical_id FROM asset_use_target WHERE use_id=? AND mode='source_only'
            """, (use,)).fetchone()
            check(hit[5] is None and chosen == (item["exact_original_payload_id"],),
                  f"Original MPEG evidence lost or picked as final release film {use}")
            content_types["original_mpeg_source_only_calls"] += 1
        else:
            check(hit[5] is None, f"Created a fabricated replacement for missing native object {use}")
            content_types["native_source_control_or_missing_calls"] += 1
    native = db.execute("""
        SELECT source,scene,site_json,selection_status,canonical_id FROM asset_call WHERE use_id=?
    """, (HISTORY_USE,)).fetchone()
    check(native and (*native[:2], json.loads(native[2]), *native[3:]) ==
          ("OTA", "main", HISTORY_SITE, HISTORY_STATUS, None), "History now opens a portrait unconditionally")
    selector = db.execute("SELECT selector_kind,evidence_json FROM asset_selector WHERE use_id=?",
                          (HISTORY_USE,)).fetchone()
    kind, evidence = selector[0], json.loads(selector[1])
    check(kind == "original_voiceinf_history_alias" and evidence["no_request_if_original_outside_backlog"]
          and evidence["selection_input"] == "original_voiceinf_matched_alias_row",
          "Missing the original history result gate")
    history = version / "ota-history-evidence.json"
    check(file_sha(history) == evidence["source_evidence_sha256"], "History source proof drift")
    observed = json.loads(history.read_bytes())
    originals = {record["request"]: record for record in observed["asset_identities"]}
    targets = """
        SELECT a.asset_key,a.raw_sha256,o.image_json,t.evidence_json
        FROM asset_use_target t JOIN asset_alias a ON t.asset_source=a.source AND t.asset_key=a.asset_key
        JOIN asset_part p USING(canonical_id) JOIN media_object o USING(object_id)
        WHERE t.use_id=? AND t.mode='conditional' AND t.selector=?
    """
    for positive in observed["source_positive_aliases"]:
        role = originals[positive["request"]]
        hits = db.execute(targets, (HISTORY_USE, positive["alias"])).fetchall()
        check(len(hits) == 1, f"History alias does not produce exactly one target {positive['alias']}")
        member, raw, picture, route = hits[0]
        picture, route = json.loads(picture), json.loads(route)
        check((member, raw, picture["rgba8_sha256"], picture["size"], route["native_origin"]) ==
              (role["asset_key"], role["source_member_sha256"], role["decoded_rgba_sha256"], role["canvas"],
               role["origin"]) and route["lookup_requires_original_backlog_active"],
              f"Wrong original picture or origin for history alias {positive['alias']}")
    check(all(value["request"] is None for value in evidence["negative_paths"].values())
          and db.execute(targets, (HISTORY_USE, "ZZZ")).fetchone() is None
          and db.execute(targets, (HISTORY_USE, None)).fetchone() is None,
          "History negative branch produces a fallback action")
    return {"twelve_original_uses": dict(content_types), "conditional_history_aliases": 56,
            "history_exact_archive_members": len(originals), "negative_native_history_cases": 3,
            "unconditional_history_file_loads": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", choices=["r01", "r02", "r03", "r04", "r05"])
    args = parser.parse_args()
    version = HERE / args.version
    database = version / "catalog.sqlite3"
    expected = json.loads((version / "verification.json").read_bytes())
    catalogue_hash = file_sha(database)
    check(expected["catalog_sha256"] == catalogue_hash, "Frozen candidate SHA-256 drift")
    with closing(sqlite3.connect(source_catalog.readonly(database), uri=True)) as candidate:
        with closing(source_catalog.open_catalog(argparse.Namespace(
                catalog=source_catalog.CATALOG, upstream=source_catalog.UPSTREAM))) as original:
            scope = check_site_only(original, candidate)
        report = {
            "catalog_sha256": catalogue_hash, "site_only": scope,
            "np_voice": check_np_voice(candidate),
            "specific_calls": check_showcase_calls(candidate, stop_confirmed=args.version in {"r04", "r05"}),
        }
        if args.version in {"r03", "r04", "r05"}:
            from apply_np_motion import verify_motion
            report["np_motion_calls_with_no_independent_file_load"] = verify_motion(candidate)
        if args.version in {"r04", "r05"}:
            report["r04_review_deltas"] = check_review_r04(candidate)
        if args.version == "r05":
            report["r05_original_and_conditional_calls"] = check_source_r05(candidate, version)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
