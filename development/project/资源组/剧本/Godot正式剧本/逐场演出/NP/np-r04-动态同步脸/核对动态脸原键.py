"""Recover exact original face sheets and original conditional call identities."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sqlite3
import struct
import sys

HERE = Path(__file__).resolve().parent
R02 = HERE.parent / "np-r02"
R03 = HERE.parent / "np-r03-素材对位"
sys.path.insert(0, str(R02))
from 核验原语音 import ArcFile, ORIGINAL, SEM, SOURCE_DB, compact, digest, read, rows, sha
from bgi_arc import dsc_decompress

FACE_SOURCE = SEM / "np-20261121-original-face/r01/source-face-table-r02.json"
FACE_REVIEW = SEM / "np-20261121-review/original-face-r01/review.md"
FALLBACK_REVIEW = SEM / "np-20261121-review/original-face-fallback-r02/review.md"


def c_string(raw, operand, base):
    opcode, pointer = struct.unpack_from("<II", raw, operand)
    assert opcode == 3
    start = pointer + base
    return raw[start:raw.index(0, start)]


def source_registry(speaker_hashes):
    with ArcFile(ORIGINAL / "data01100.arc") as arc:
        member, = (e for e in arc.entries if e.name == "setupface")
        raw = dsc_decompress(arc.read(member))
    source = read(FACE_SOURCE)
    assert sha(raw) == next(sha for path, sha in source["source_pins"].items() if Path(path).name == "setupface")
    base = 0x40
    result = defaultdict(list)
    for code, file, key_sha, speaker_sha, rectangle in source["setupface"]["registration_records"]:
        assert file == code + base and struct.unpack_from("<I", raw, file)[0] == 0x1C
        assert c_string(raw, file-8, base) == b"_RegisterSynchronizedFaceDrawing"
        speaker = c_string(raw, file-56, base)
        key = c_string(raw, file-48, base).lower()[:7]
        raw_rectangle = tuple(struct.unpack_from("<II", raw, off) for off in range(file-40, file-8, 8))
        assert tuple(op for op, _ in raw_rectangle) == (0, 0, 0, 0)
        assert [value for _, value in raw_rectangle] == rectangle
        assert (sha(key), sha(speaker)) == (key_sha, speaker_sha)
        if speaker_sha in speaker_hashes:
            result[key.decode("ascii") + "s"].append({
                "registered_speaker_sha256": speaker_sha, "original_speaker": speaker.decode("cp932"),
                "registry_CODE": code, "registry_FILE": file, "crop_xywh": rectangle,
            })
    return result, sha(raw)


def source_sheets(keys):
    found = {}
    for path in sorted(ORIGINAL.glob("data02*.arc")):
        with ArcFile(path) as archive:
            for entry in archive.entries:
                key = entry.name.casefold()
                if key not in keys:
                    continue
                assert key not in found and archive.head(entry).startswith(b"CompressedBG")
                found[key] = {"archive": path.name, "original_member": entry.name, "member_index": entry.index,
                              "original_bytes": entry.size, "raw_sha256": sha(archive.read(entry))}
    assert set(found) == set(keys)
    return found


def asset_index_aliases(keys):
    with sqlite3.connect(f"{SOURCE_DB.as_uri()}?mode=ro&immutable=1", uri=True) as database:
        result = defaultdict(list)
        for name, asset, fingerprint in database.execute(
            "SELECT name,asset_key,raw_sha256 FROM asset WHERE source='NP' AND kind='image' ORDER BY asset_key"
        ):
            if name.casefold() in keys:
                result[name.casefold()].append({"asset_key": asset, "raw_sha256": fingerprint})
    return result


def write(name, value, write_mode):
    data = value.encode("utf-8")
    path = HERE / name
    if write_mode:
        with path.open("xb") as stream:
            stream.write(data)
    else:
        assert path.read_bytes() == data, path
    return sha(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    calls_file = R02 / "原位素材用点.jsonl"
    assert read(R02 / "逐场复核.json")["files_sha256"][calls_file.name] == digest(calls_file)
    original_prints_file = R02 / "原正文核对.jsonl"
    assert read(R02 / "原成员复核.json")["print_sites_sha256"] == digest(original_prints_file)
    calls = rows(calls_file)
    dynamic = [r for r in calls if r["role"] == "synchronized_face_choice"]
    source_prints = {(r["scene"], r["site"]["CODE"]): r for r in rows(original_prints_file)}
    speakers = {r["original_recipe"]["speaker_sha256"] for r in dynamic}
    registry, setupface_sha = source_registry(speakers)
    sheets = source_sheets(registry)
    indexed = asset_index_aliases(registry)
    known_assets = {r["original_asset_key"] for r in calls if r["original_asset_key"]}
    current_catalog = R03 / "NP素材对位-r02.jsonl"
    assert read(R03 / "NP素材对位-r02-回执.json")["assets_manifest_sha256"] == digest(current_catalog)
    candidate_binding_ids = defaultdict(set)
    for row in rows(current_catalog):
        if row["role"] == "synchronized_face_crop" and row["canonical_id"]:
            candidate_binding_ids[row["asset_key"]].add(row["canonical_id"])
    draws = defaultdict(list)
    for r in calls:
        if r["role"] != "bustshot":
            continue
        face_name = r["name"].lower()[:7] + "s"
        if face_name in registry:
            draws[face_name].append({"scene": r["scene"], "site": r["site"], "draw_use_id": r["use_id"],
                                     "source_bustshot": r["name"]})
    source_entries = []
    for name, registration in sorted(registry.items()):
        asset = sheets[name]
        found = indexed.get(name, [])
        assert len(found) <= 1
        if found:
            assert found[0]["raw_sha256"] == asset["raw_sha256"]
        key = found[0]["asset_key"] if found else None
        source_entries.append({
            "original_face_request": name, "source_asset": asset, "explicit_registrations": registration,
            "indexed_asset_key": key, "has_selected_original_key": key in known_assets,
            "validated_crop_canonical_ids_in_current_library": sorted(candidate_binding_ids[key]),
            "selected_story_draw_producers": draws.get(name, []),
        })
    by_speaker = defaultdict(dict)
    for key, registrations in registry.items():
        for row in registrations:
            by_speaker[row["registered_speaker_sha256"]][key] = row
    conditions = []
    for call in dynamic:
        speaker = call["original_recipe"]["speaker_sha256"]
        line = source_prints[(call["scene"], call["site"]["CODE"])]
        assert line["original_speaker_cp932_sha256"] == speaker
        static_candidates = {
            name: [x["draw_use_id"] for x in draws.get(name, [])
                   if x["scene"] == call["scene"] and x["site"]["CODE"] < call["site"]["CODE"]]
            for name in sorted(by_speaker[speaker])
        }
        conditions.append({
            "source": "NP", "scene": call["scene"], "site": call["site"], "use_id": call["use_id"],
            "body_seq": line["body_seq"], "original_speaker": line["original_speaker"],
            "registered_speaker_sha256": speaker,
            "same_block_binding_evidence": call["original_recipe"].get("known_explicit_binding"),
            "lexically_prior_matching_additions_in_scene": [
                {"conditional_sheet_name": name, "potential_producer_use_ids": use_ids}
                for name, use_ids in static_candidates.items() if use_ids
            ],
            "condition": "original_registered_alias_matches_actual_active_binding_or_sprite_record",
            "required_context": "original_state_when_scrmsg_calls_scrgrp4",
            "choose_mode7_if_actual_all_lookups_miss": True,
        })
    entitled_draws = {r["original_face_request"] for r in source_entries if r["selected_story_draw_producers"]}
    unadmitted_draws = [r["original_face_request"] for r in source_entries
                       if r["selected_story_draw_producers"] and not r["has_selected_original_key"]]
    assert len(source_entries) == 390 and len(indexed) == 189
    assert len(conditions) == 336 and len(entitled_draws) == 85 and unadmitted_draws == ["asu_d03s"]
    have_local = [r for r in conditions if r["lexically_prior_matching_additions_in_scene"]]
    assert len(have_local) == 72
    result = {
        "revision": "np-r04-动态同步脸", "setupface_original_sha256": setupface_sha,
        "original_registry_candidates_for_speakers": len(source_entries), "original_archive_hits": len(sheets),
        "source_index_available_aliases": len(indexed), "no_final_admission_from_registration_alone": True,
        "candidate_names_from_selected_drawbs_calls": len(entitled_draws),
        "candidate_names_from_selected_drawbs_calls_but_no_selected_crop": unadmitted_draws,
        "dynamic_uses": len(conditions), "same_scene_lexical_candidates": len(have_local),
        "actual_original_selection_observed": 0,
        "speaker_counts": dict(sorted(Counter(r["original_speaker"] for r in conditions).items())),
        "source_gates": {
            "original_actor_binding": ["scrgrp4._bp", "FILE 0x40B6", "C+0x17704, 8 rows of 0x38"],
            "first_ordinary_group": ["scrgrp4._bp", "FILE 0x4205–0x42E7", "C+0xB504, 32 rows of 0x230, name +0x64"],
            "second_ordinary_group": ["scrgrp4._bp", "FILE 0x42E9–0x43E3", "C+0x938C record flags, C+0x8178 name table"],
        },
        "inputs": {str(path): digest(path) for path in (
            calls_file, original_prints_file, current_catalog, SOURCE_DB, FACE_SOURCE, FACE_REVIEW, FALLBACK_REVIEW)
        },
    }
    outputs = {
        "动态同步脸原始登记.jsonl": source_entries,
        "动态同步脸原位条件.jsonl": conditions,
    }
    result["output_sha256"] = {name: write(name, "".join(compact(row) + "\n" for row in records), args.write)
                               for name, records in outputs.items()}
    receipt = write("动态同步脸复核.json", json.dumps(result, ensure_ascii=False, indent=2) + "\n", args.write)
    print(compact({"dynamic_calls": len(conditions), "registered_sheets": len(source_entries),
                   "original_archive_hits": len(sheets), "one_new_drawn_candidate": unadmitted_draws,
                   "receipt_sha256": receipt}))


if __name__ == "__main__":
    main()
