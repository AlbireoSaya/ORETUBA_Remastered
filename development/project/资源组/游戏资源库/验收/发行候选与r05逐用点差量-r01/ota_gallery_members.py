"""Prove the six conditional OTA gallery-return members without exporting sound."""
from contextlib import closing
import sys

from compare_release import (INSTALLED, OUT, PROJECT, R05, ROOT, R05_SHA,
                             ogg_data_signature, require, rows, sha, sqlite3, write)


SOURCE = PROJECT / "资源组/剧本/Godot正式剧本/逐场演出/OTA"
MEDIA_TOOLS = "X:/E盘暂存/codex借用/临时/five-source-used-assets-20261122/OTA/work/media"
SOURCE_RECORD = ROOT / "工程记录/2026-11-28_对于OTA现行原场合读原语境r06和素材r05的修改.md"
USE_ID = 83683
PAIR_ORDER = ("B", "A")


def main():
    sys.path.insert(0, MEDIA_TOOLS)
    import media

    source_calls = SOURCE / "ota-context-r06/动态用点差量.jsonl"
    hook, = (x for x in rows(source_calls) if x["use_id"] == USE_ID)
    require(hook["site"] == "sob:122540" and hook["capture"]["offset"] == 114252 and hook["store"]["offset"] == 114276,
            "original gallery capture/restore offsets changed")
    require(hook["source_arguments"] == [0, {"bank": "G0", "index": 270}, 0, 1], hook)
    require(not any(x["opens_new_media"] for x in hook["cases"] if "opens_new_media" in x), hook)
    require(sha(R05 / "catalog.sqlite3") == R05_SHA, "r05 pin")
    alternatives = []
    installed = {p.stem: p.relative_to(INSTALLED).as_posix()
                 for p in (INSTALLED / "media").glob("??/*.ogg")}
    with closing(sqlite3.connect((R05 / "catalog.sqlite3").as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        stored, = db.execute("""SELECT source,scene,pc,scope_status,selection_status,canonical_id FROM asset_call
                              WHERE use_id=?""", (USE_ID,)).fetchall()
        require(stored == ("OTA", "gallery", 122540, "candidate", "dynamic_unresolved", None), stored)
        with media.decode_mutex(), media.archive("BGM.LPK") as archive:
            directory_members = media.lpk_media.names(archive)
            for number in (66, 81, 84):
                standalone = f"BGM{number:02}.OGG"
                require(not media.lpk_media.has(archive, standalone), standalone)
                pair = []
                for suffix in PAIR_ORDER:
                    spelling = f"BGM{number:02}{suffix}.OGG"
                    info = media.lpk_media.info(archive, spelling)
                    require(info is not None, spelling)
                    actual_name = info["name"]
                    alias = "ota:bgm.lpk:" + actual_name.casefold()
                    payload = media.payload_at(archive, actual_name)
                    require(media.exact_ogg_eos(payload), actual_name)
                    checksum = media.digest(payload)
                    audio, = media.decode_audio(payload, "audio")
                    matching_entities = [list(x) for x in db.execute(
                        "SELECT object_id,relative_path FROM media_object WHERE byte_sha256=?", (checksum,))]
                    alias_rows = [list(x) for x in db.execute(
                        "SELECT source,asset_key,source_entity_id FROM asset_alias WHERE source='OTA' AND asset_key=?", (alias,))]
                    direct_calls = [list(x) for x in db.execute("""SELECT call_id,scene,site_json,use_id,scope_status,
                                                                  selection_status FROM asset_call
                                                                  WHERE source='OTA' AND asset_key=? ORDER BY call_id""", (alias,))]
                    require(not any(x[-1].startswith("selected_") for x in direct_calls), (alias, direct_calls))
                    pair.append({
                        "archive_member": actual_name, "asset_key": alias, "api_argument": suffix,
                        "archive_offset": info["off"], "archive_stored_body_end_exclusive": archive["exact_end"][actual_name.casefold()],
                        "member_bytes": len(payload), "member_sha256": checksum,
                        "ogg_pages": ogg_data_signature(payload), "decoded_pcm": audio,
                        "proposed_byte_entity_id": "file-sha256-" + checksum,
                        "r05_equal_byte_entities": matching_entities, "r05_alias_rows": alias_rows,
                        "r05_direct_static_calls": direct_calls, "installed_equal_digest_path": installed.get(checksum),
                        "current_admitted_runtime_id": None,
                    })
                require(len({pair[0]["member_sha256"], pair[1]["member_sha256"]}) == 2, number)
                alternatives.append({
                    "captured_track": number, "conditional_on": {"captured_track_nonzero": True,
                        "captured_and_current_are_different": True, "return_to_gallery_from_replay": True},
                    "unsuffixed_lookup_first": standalone, "unsuffixed_present_in_original_bgm_lpk": False,
                    "original_h58_argument_order": pair, "reachability_status": "source_branch_members_proven_natural_capture_unproven",
                })
            archive_path = media.EXE.with_name("BGM.LPK")
    released = [{"asset_key": member["asset_key"], "track": tr["captured_track"],
                 "pair_slot": member["api_argument"], "r05_catalog_sha256": R05_SHA,
                 "original_use_id": USE_ID, "original_site": hook["site"],
                 "candidate_only": True, "proposed_byte_entity_id": member["proposed_byte_entity_id"]}
                for tr in alternatives for member in tr["original_h58_argument_order"]]
    archive_digest = sha(archive_path)
    write(OUT / "OTA鉴赏复曲六成员原档差量.json", {
        "schema": "wingless-ota-gallery-conditional-sound-members/1",
        "source_call": hook, "r05_call": {"source": stored[0], "scene": stored[1], "pc": stored[2],
                                         "scope_status": stored[3], "selection_status": stored[4], "runtime_id": stored[5]},
        "source_archive": {"path": archive_path.as_posix(), "sha256": archive_digest,
                           "directory_entry_count": len(directory_members)},
        "script_source_path_sha256": {source_calls.relative_to(ROOT).as_posix(): sha(source_calls),
                                      SOURCE_RECORD.relative_to(ROOT).as_posix(): sha(SOURCE_RECORD)},
        "alternatives": alternatives, "candidate_aliases": released,
        "known_reference_cases": {"split": 89, "standalone": 102, "captured_zero": "stop_now",
                                  "same_nonzero": "continue_existing_progress"},
        "denominators": {"original_restore_sites_in_delta": 1, "tested_branch_values": 3, "original_members_decoded": 6,
                         "new_unconditional_load_rows": 0, "new_admitted_canonical_runtime_members": 0,
                         "natural_capture_or_playback_verified_for_these_members": 0},
        "copied_media_bytes": 0,
    })


if __name__ == "__main__":
    main()

