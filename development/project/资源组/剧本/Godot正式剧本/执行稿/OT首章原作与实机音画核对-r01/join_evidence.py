"""Join the fixed original and Godot chapter reports by original H462 position."""

import argparse
from pathlib import Path

from compare_audio import CONTRACT, HERE, digest, joint_differences, read, write


def fingerprint(path):
    return {"file": str(path), "sha256": digest(path)}


def single_result(filename, expected_input):
    path = HERE / filename
    report = read(path)
    plan = HERE / expected_input
    if report["contract_sha256"] != digest(CONTRACT) or report["capture_plan_sha256"] != digest(plan):
        raise ValueError(f"Input digest mismatch for {path}")
    capture, = report["captures"]
    if capture["status_counts"] != {"heard_through_active_tail": 50, "original_line_has_no_voice_request": 2}:
        raise ValueError(f"Complete source-side voice verification missing in {path}")
    return capture, fingerprint(path), fingerprint(plan)


def track_timing(result):
    audio = result["bgm_53"]
    intro = audio["intro"]["onset_s"]
    return {
        "intro_source_use_id": 4967, "loop_source_use_id": 4968,
        "intro_at_s": intro, "loop_onsets_s": [item["onset_s"] for item in audio["loops"]],
        "intro_to_first_loop_s": round(audio["loops"][0]["onset_s"] - intro, 6),
        "first_voice_offset_from_intro_s": round(result["lines"][0]["onset_s"] - intro, 6),
        "voices_with_confirmed_same_window_bgm": sum("bgm_present_in_voice_window" in r for r in result["lines"]),
        "music_white_overlap": result["end_of_chapter_overlap"],
    }


def nearest_stage_sample(result, at):
    sample = min(result["tail_video"]["white_samples"], key=lambda row: abs(row["at_s"] - at))
    if abs(sample["at_s"] - at) > .034:
        raise ValueError("Video sample missed its target timestamp")
    return sample


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("godot_final_verification", type=Path)
    args = parser.parse_args()
    original, source_report, source_plan = single_result(
        "ot-original-chapter-audio.json", "original-capture-inputs.json")
    godot, godot_report, godot_plan = single_result(
        "godot-chapter-audio.json", "godot-capture-inputs.json")
    program_path = args.godot_final_verification.resolve()
    receipt = read(program_path)
    program_movie, = godot["sealed_recordings"]
    if receipt["sha256"]["game.avi"] != program_movie["sha256"] or (
            receipt["sha256"]["timeline.json"] != godot["capture_basis"]["timeline_sha256"]):
        raise ValueError("Program writer's closed movie and timeline do not match observed inputs")

    reference_line = original["next_scene"]
    candidate_line = godot["next_scene"]
    if {r["scene"] for r in (reference_line, candidate_line)} != {"s01_02a.sob"} or (
            {r["id"] for r in (reference_line, candidate_line)} != {"line-10"}):
        raise ValueError("Next chapter needs a common original anchor")
    reference_visual = nearest_stage_sample(original, reference_line["at_s"])
    godot_visual = nearest_stage_sample(godot, candidate_line["at_s"] + .633333)
    if reference_visual["mean_luminance"] > 2 or godot_visual["near_white_fraction"] < .90:
        raise ValueError("Next-chapter stage contrast differs from the manually inspected witnesses")
    next_source = HERE.parents[1] / "逐场演出/OT/第一章-r03/机器/s01_02a.json"
    next_machine = read(next_source)
    eye_catch, = (row for row in next_machine["source_calls"] if row["pc"] == 964)
    if (eye_catch["function"] != "H0" or eye_catch["stack_top_first"][0]["literal"] != "EyeCatch" or
            next_machine["h462_lines"]["1012"]["operand_pc"] != 1008):
        raise ValueError("Original title interlude or first line source identity changed")
    picture = Path(reference_line["frame_proof"])
    candidate_frames = program_path.with_name("frame-samples.png")
    exe = Path("D:/Gal/[Navel]我们没有翅膀/ORE_TUBA.EXE")
    original_exe = fingerprint(exe)
    if original_exe["sha256"] != "b269980423e9c85281046e358804b0d66d86001084bae23f5ac75b30ae9d8a4b":
        raise ValueError("Original OT fingerprint changed")
    report = {
        "version": "ot-chapter01-live-comparison-r01",
        "inputs": {"source_contract": fingerprint(CONTRACT), "original_next_scene_machine": fingerprint(next_source),
                   "original_exe": {**original_exe, "file_version": "1, 0, 0, 1"},
                   "original_plan": source_plan, "original_report": source_report, "godot_plan": godot_plan,
                   "godot_report": godot_report, "godot_capture_verification": fingerprint(program_path),
                   "np_controls": fingerprint(HERE / "np-a03-calibration.json"),
                   "compare_audio": fingerprint(HERE / "compare_audio.py"),
                   "join_evidence": fingerprint(Path(__file__).resolve())},
        "same_source_voices_through_active_tail": 50,
        "unvoiced_original_rows": ["line-85", "line-115"],
        "reading_pace": {"original": original["comparison_conditions"], "godot": godot["comparison_conditions"],
                         "same_input_pace_verified": False},
        "dialogue_by_original_pc": joint_differences(original, godot),
        "music": {"original": track_timing(original), "godot": track_timing(godot)},
        "next_scene": {
            "source": {"scene": "s01_02a.sob", "code": 1012, "operand": 1008, "anchor": "line-10"},
            "original_full_stage_at_line": {**reference_visual, "character_frame": fingerprint(picture)},
            "godot_stage_at_line": {**godot_visual, "contact_sheet": fingerprint(candidate_frames)},
            "original_eye_catch_master_s": reference_line["chapter_title_seen_at_s"],
            "original_eye_catch_parent_call_pc": 964,
            "original_eye_catch_source_asset_use_ids": eye_catch["use_ids"],
            "candidate_eye_catch_status": "not displayed on the observed transition before the same line",
            "visible_stage_difference": "Original cuts from its title interlude to black. Candidate's next narration retains white.",
        },
    }
    write(args.output, report)


if __name__ == "__main__":
    main()
