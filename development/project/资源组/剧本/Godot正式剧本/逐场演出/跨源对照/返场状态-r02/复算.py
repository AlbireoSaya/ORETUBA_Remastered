"""Freeze the review corrections against the same installation and evidence."""
import importlib.util
import json
from hashlib import sha256
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
R01 = HERE.with_name("返场状态-r01")
R01_PIN = "347ce1dee3dd7a778e68be708b6009c04641d21d85582a1a69f602e93b6ef043"
REVIEW_PIN = "5f36eeea1bc2f4a54817678467c196b2ec06156c308ed953204a576c4a936a77"
SE815_DIGEST = "dfda5f5cbcbc029c1c13269c9aa72a31f87472d457921ba5e15c0ff3b73522d7"


def prior_module():
    spec = importlib.util.spec_from_file_location("restore_r01", R01 / "复算.py")
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(R01))
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.pop(0)
    return module


def vorbis_duration(data):
    """Read the identification packet and final granule of this single-stream Ogg."""
    assert data[28:35] == b"\x01vorbis"
    rate = struct.unpack_from("<I", data, 40)[0]
    offset = 0
    serial = data[14:18]
    granule = 0
    ended = False
    while offset < len(data) and not ended:
        assert data[offset:offset + 4] == b"OggS" and data[offset + 14:offset + 18] == serial
        granule = struct.unpack_from("<Q", data, offset + 6)[0]
        ended = bool(data[offset + 5] & 4)
        segments = data[offset + 26]
        start = offset + 27
        offset = start + segments + sum(data[start:start + segments])
    assert ended and offset <= len(data)
    return {"sample_rate": rate, "final_granule": granule, "seconds": round(granule / rate, 6),
            "bytes_after_end_of_stream": len(data) - offset}


def prove_se815(base, state):
    data = base.DATA
    manifest = base.obj(base.R07 / "manifest.json")
    entry = next(row for row in manifest["scenes"] if (row["source"], row["scene"]) == ("OT", "s01_02a.sob"))
    formal_file = base.R07 / entry["file"]
    formal_bytes = base.read(formal_file)
    assert sha256(formal_bytes).hexdigest() == entry["sha256"]
    steps = json.loads(formal_bytes)["steps"]
    step_id = "g08:ot_s01_02a:stage[87]"
    i = next(i for i, step in enumerate(steps) if step["id"] == step_id)
    preceding, step, following = steps[i - 1:i + 2]
    assert (preceding["id"], following["id"]) == ("line-830", "line-833")
    assert step["command"] == "audio.se_play" and step["priority"] == "production_fallback"
    assert step["wait"] == "none"
    overlays = ["presentation-visual-chapter01-v2.json", "presentation-audio-chapter01.json"]
    loader = base.read(base.PROGRAM / "session_cues.gd").decode("utf-8-sig")
    assert 'const FILES := ["presentation-visual-chapter01-v2.json", "presentation-audio-chapter01.json"]' in loader
    suppression = {}
    for leaf in overlays:
        overlay = base.obj(data / leaf)
        assert overlay["scene_tree_sha256"] == manifest["scene_tree_sha256"]
        patch = next(row for row in overlay["scenes"] if (row["source"], row["scene"]) == ("OT", entry["scene"]))
        assert patch["scene_sha256"] == entry["sha256"]
        suppression[leaf] = step_id in patch["suppress"]
    assert not any(suppression.values())

    original = base.original_ot(entry["scene"])
    source_calls = [row for row in original["source_calls"] if 36396 <= row["pc"] <= 36500]
    assert [(row["pc"], row["function"]) for row in source_calls] == [
        (36396, "H462"), (36428, "FUNC_LIB+11324"), (36500, "H462"),
    ]
    assert source_calls[1]["performance"]["operation"] == "dialogue.wait"
    assert preceding["origin"]["site"]["source_address"] == original["h462_lines"]["36396"]["operand_pc"] == 36392
    assert following["origin"]["site"]["source_address"] == original["h462_lines"]["36500"]["operand_pc"] == 36496

    loaded_case = next(value for value in state["OT_legacy_visual_slots"] if value["slot"] == 6)
    snapshot = loaded_case["old"]
    assert snapshot["position"] == {"source": "OT", "scene": entry["scene"], "step": "line-935"}
    assert loaded_case["source_pc"] == base.line_pc(original, "line-935") == 41096
    assert original["h462_lines"]["41096"]["operand_pc"] == 41092
    fallback = loaded_case["legacy_extra_sound"]
    assert fallback["product_asset"] == step["media"]["product_asset"] and fallback["step_id"] == step_id
    assert snapshot["audio"]["se:0"]["loop"] is False
    ogg_path = snapshot["audio"]["se:0"]["path"]
    assert ogg_path == f"res://media/df/{SE815_DIGEST}.ogg"
    payload = base.read(data / ogg_path.removeprefix("res://"))
    assert sha256(payload).hexdigest() == SE815_DIGEST
    duration = vorbis_duration(payload)
    assert duration == {"sample_rate": 44100, "final_granule": 88192, "seconds": 1.999819, "bytes_after_end_of_stream": 14}

    nearby_se = next(event for sequence in original["focused_sequences"] for event in sequence["events"]
                     if event["pc"] == 12956)["execution"]
    assert nearby_se["media"]["asset_key"] == "OT:SE.LPK/se809.ogg" and nearby_se["audio_slot"] == 8
    index = base.obj(data / "presentation-media-index.json")
    other_scene = next(row["file"] for row in index["scenes"]
                       if (row["source"], row["scene"]) == ("OT", "s02_06h.sob"))
    other_uses = [row["reference"] for row in base.obj(data / other_scene)
                  if row.get("files", {}).get("main") == ogg_path]
    assert len(other_uses) == 2

    window_path = base.HOTFIX / "build-16-fast/result.json"
    observations = base.obj(window_path)["visual_samples"]
    tracks = {}
    for name in ("fresh-kazuma-later", "flow-kazuma-later", "old-kazuma-later"):
        sample = observations[name]
        assert sample["reference"] == snapshot["position"]
        assert sample["sounds"]["bgm"]["ot_track"] == 7
        tracks[name] = sample["sounds"]
    assert set(tracks["fresh-kazuma-later"]) == set(tracks["flow-kazuma-later"]) == {"bgm", "voice"}
    assert set(tracks["old-kazuma-later"]) == {"bgm", "voice", "se:0"}
    assert tracks["old-kazuma-later"]["se:0"]["path"] == ogg_path
    assert round(snapshot["audio"]["se:0"]["position"], 6) == 0.467302
    assert round(tracks["old-kazuma-later"]["se:0"]["position"], 6) == 0.748821

    old_path = base.HOTFIX / "legacy-seed/slot-06.a.save"
    saved, _ = base.save(old_path)
    assert "cue_revision" not in saved["bookmark"]["runtime"]
    return {
        "installed_source": {"source": "OT", "scene": entry["scene"], "scene_file": entry["file"], "sha256": entry["sha256"]},
        "normal_dispatch": {
            "evidence": "fixed_formal_scene_and_actual_loaded_overlays",
            "installed_trigger_index_zero_based": i, "installed_action": step,
            "preceding_line": preceding["id"], "following_line": following["id"],
            "suppression_in_build16": suppression,
            "original_SOB_CODE_calls": [
                {k: row[k] for k in ("pc", "function", "stack_top_first")} for row in source_calls
            ],
            "expected_SE815_start_requests_in_interval": 0,
        },
        "old_bookmark_resume": {
            "evidence": "verified_isolated_save_and_existing_build16_window_player_snapshots",
            "old_save_file": old_path.relative_to(base.ROOT).as_posix(),
            "old_save_has_cue_revision": False,
            "reference": snapshot["position"],
            "SOB_CODE": {"operand_pc": 41092, "H462_pc": 41096},
            "match": {"sound_channel": "se:0", "file_path": ogg_path, "file_sha256": SE815_DIGEST},
            "product_save_fields": snapshot["audio"]["se:0"],
            "existing_window_tracks": tracks,
            "window_audio_evidence": "active_player_snapshots",
            "expected_SE815_resume_requests_for_stated_snapshot": 0,
        },
        "packed_sound": duration | {"installed_sha256": SE815_DIGEST},
        "scope_controls": {
            "preserve_original_other_SE": nearby_se,
            "same_pack_file_unreviewed_fallback_uses_in_other_scene": other_uses,
        },
    }


def main():
    base = prior_module()
    prior = (R01 / "回执.json").read_bytes()
    assert sha256(prior).hexdigest() == R01_PIN
    old = base.main()
    assert json.loads(prior) == old
    review = base.ROOT / "工程记录/2026-11-28_对于五源原位存档日志和流程图返场差分r01的独立审查.md"
    assert sha256(base.read(review)).hexdigest() == REVIEW_PIN

    se815 = prove_se815(base, old)
    branches = base.obj(base.OLD / "build-10-main-resume/result.json")
    assert branches["status"] == "passed"
    targets = {name: branches[name]["state"]["reference"] for name in ("row-0", "row-1")}
    assert targets["row-0"]["scene"] == "s01_02d1.sob" and targets["row-1"]["scene"] == "s01_02d2.sob"
    otv = old["OTV_J2"]
    assert otv["active_SE_on_NextScene"]["source_task"] == "Task970"
    otr = old["OTR_01D"]
    otr["OT_to_OTR_product_admission"] = otr.pop("scope_boundary")

    np_source = base.obj(base.SOURCE / "NP/np-r02/各场/a01_b0.json")
    np_use = next(row for row in np_source["sites"] if row["site"]["CODE"] == 512)
    assert np_use["resource_use_ids"] == [724954, 724955]
    np_pair = old["NP"]["A01_B0_CODE_0x200"]
    np_pair["original_requested_parameters"] = {
        "logical_row": 0, "intro_use_id": 724954, "loop_use_id": 724955,
        "loop_value": 1, "gain_original_units": 110, "entry_ms": 800,
    }
    np_pair.pop("build16_resume")
    np_pair["build16_bookmark_consequence"] = "code_only_existing_snapshots_have_no_source_B_successor"

    old["schema"] = "wingless-restore-delta-r02"
    old["r01_sha256"] = R01_PIN
    old["independent_review_sha256"] = REVIEW_PIN
    old["OT_SE815_delta"] = se815
    old["OT_menu_slot"]["branch_target_window_version"] = "build10"
    old["OT_menu_slot"]["branch_targets_from_window"] = targets
    old["OT_menu_slot"]["build16_restore_audio_evidence"] = "fixed_code_and_old_snapshot"
    otv["OT_to_OTV_flow_entry_acceptance_or_replay_observed"] = False
    otv["original_slot_handoff_requires_Task970_submitted"] = True
    otr["build16_choice_rows_evidence"] = "fixed_combined_product_code_only"
    return old


if __name__ == "__main__":
    result = json.dumps(main(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if sys.argv[1:] == ["--verify"]:
        assert result == (HERE / "回执.json").read_text(encoding="utf-8")
        print("Pinned r01, review, build16 and r02 restore evidence match.")
    elif not sys.argv[1:]:
        sys.stdout.write(result)
    else:
        raise SystemExit("Usage: python -B -X utf8 复算.py [--verify]")
