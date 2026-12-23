"""Reuse the frozen OT alignment tool for all complete scenes in the r06 visit."""
from __future__ import annotations

import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "连续原录对齐-r01/原录对齐.py"
SCRIPT_SHA = "f04c374a92d27dcfba2c408e95c003f4201f6f5de924b0b8ef9ea926204c1d77"
PROFILE = HERE / "录像范围.json"
MANUAL = HERE / "复看片内定位.json"
INTERFACE = HERE / "原界面复看点.json"
SCENES = ("s01_02b", "s01_02c", "s01_02d1")


def read_inputs():
    tool = runpy.run_path(str(SCRIPT))
    assert tool["digest"](SCRIPT) == SCRIPT_SHA
    assert tool["digest"](tool["PARSER"]) == tool["PARSER_SHA"]
    profile = tool["read_json"](PROFILE)
    rows, pins = tool["relevant_sources"](profile, runpy.run_path(str(tool["PARSER"])))
    return tool, profile, rows, pins


def inspect_live_interface(tool, profile, rows):
    read = tool["read_json"]
    checks = read(INTERFACE)
    root = tool["ROOT"]
    clips = {clip["id"]: clip for clip in profile["recordings"]}
    clip = clips[checks["source_clip"]]
    previous_owner = root / clips["r05"]["receipt"]
    tail_correction = previous_owner.with_name("s01_02a-tail-coordinate-correction-r05a.json")
    owner = root / clip["receipt"]
    receipt = read(owner)
    assert receipt["capture"]["sha256"].lower() == clip["sha256"]
    tail = read(tail_correction)
    assert tail["recording_sha256"].lower() == clips["r05"]["sha256"]
    assert tail["rows"][-1]["correct_h462_pc"] == 848
    original_machine = tool["OT"] / "第一章-r03/机器"
    machines = {s: read(original_machine / (s + ".json")) for s in profile["sources"]}
    choices = machines["s01_02c"]["choice"]
    branch = receipt["first_branch"]
    assert choices["h491_pc"] == branch["original_h491_pc"] == 15612
    for frame, original in zip(branch["original_option_records"], choices["options"], strict=True):
        assert (frame["record_pc"], frame["release_code"]) == (original["record_pc"],
                                                                original["native_release_code"])
    captures = {}

    def frame_pin(rec, seconds):
        key = (rec, seconds)
        if key not in captures:
            captures[key] = tool["frame_at"](root / clips[rec]["path"], seconds)
        return {"recording": rec, "s": seconds,
                "gray_frame_sha256": sha256(captures[key].tobytes()).hexdigest()}

    bounds = []
    for bound in checks["window_brackets"]:
        before, after = bound["range_s"]
        rec = clip["id"]
        left, right = frame_pin(rec, before), frame_pin(rec, after)
        assert left["gray_frame_sha256"] != right["gray_frame_sha256"]
        diff = np.abs(captures[(rec, before)].astype(np.int16) - captures[(rec, after)])
        bounds.append({**bound, "left_frame": left, "right_frame": right,
                       "whole_frame_gray_mae": round(float(diff.mean()), 4)})

    story = {(r["scene"], r["line_id"]): r for r in rows}
    owner_edge_points = {(r["scene"], r["line"]): r for r in receipt["story_cues"]}

    def line_seen(scene, point):
        row = story[(scene, point["line"])]
        confirmed = owner_edge_points.get((scene, point["line"]))
        if confirmed:
            assert (confirmed["operand_pc"], confirmed["h462_pc"]) == (row["operand_pc"], row["h462_pc"])
        else:
            fix, = [r for r in tail["rows"] if r["scene"] == scene and r["anchor"] == point["line"]]
            assert (fix["correct_operand_pc"], fix["correct_h462_pc"]) == (row["operand_pc"], row["h462_pc"])
        return {
            "source": tool["anchor"](row), "line": point["line"], "operand_pc": row["operand_pc"],
            "frame": frame_pin(point["recording"], point["s"]),
        }

    edges = []
    for pair in checks["observed_edges"]:
        initial, following = pair["from"], pair["to"]
        named, = [r for r in machines[initial]["named_exits"] if r["target"] == following + ".sob"]
        edges.append({
            "from": initial, "to": following, "original_named_exit": named,
            "last": line_seen(initial, pair["last"]), "first": line_seen(following, pair["first"]),
        })

    zero = datetime.fromisoformat(receipt["capture"]["obs_start_utc"])
    commit = datetime.fromisoformat(branch["confirmed_save_utc"])
    assert branch["selected_top_recording_s"] == 1112.122
    return {
        "source": "r06 was the actual recorded original path through top option and S01_02D1",
        "receipt_inputs": [tool["pin"](owner), tool["pin"](tail_correction), tool["pin"](INTERFACE)],
        "choice_h491_pc": choices["h491_pc"],
        "original_option_records": branch["original_option_records"],
        "observed_top_release_s": branch["selected_top_recording_s"],
        "native_save": {
            "confirmed_s": (commit - zero).total_seconds(),
            "same_choice_before_and_after": True,
            "slot_sha256_in_capture_receipt": branch["slot_sha256"],
            "page": branch["page_number"], "position": branch["location"],
        },
        "video_brackets": bounds, "scene_edges": edges,
    }


def generate(args):
    tool, profile, rows, pins = read_inputs()
    if (args.visual is None) != (args.audio is None):
        raise ValueError("Supply both caches or run the full read-only scan")
    if args.visual:
        visual = tool["read_json"](args.visual)
        audio = tool["read_json"](args.audio)
    else:
        visual = tool["extract_visual"](profile, rows)
        audio = tool["extract_audio"](profile, rows, visual)
    manual = tool["reviewed_frames"](profile, rows, MANUAL)
    fixed_inputs = pins + [tool["pin"](PROFILE), tool["pin"](MANUAL), tool["pin"](SCRIPT)]
    selected = [tool["merge_timeline"]({**profile, "target_scene": s}, rows, fixed_inputs, visual, audio, manual)
                for s in SCENES]
    first = selected[0]
    artifact = {
        "schema": "ot-original-recording-scenes-alignment/1",
        "scope": "One unmodified original AUTO continuity across r05/r06, including the recorded save and top choice.",
        "recordings": first["recordings"], "overlap": first["overlap"],
        "caption_method": first["caption_method"], "input_pins": first["input_pins"],
        "observed_original_interface": inspect_live_interface(tool, profile, rows),
        "scenes": {s: {"counts": item["counts"], "rows": item["rows"]}
                   for s, item in zip(SCENES, selected, strict=True)},
    }
    args.output.write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.reader_dir:
        for s, item in zip(SCENES, selected, strict=True):
            path = args.reader_dir / f"{s}-逐句入口.md"
            path.write_text(tool["render_reader"](item, path.parent.resolve()), encoding="utf-8")
    print(json.dumps({s: item["counts"] for s, item in zip(SCENES, selected, strict=True)}, ensure_ascii=False))


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--visual", type=Path)
    parser.add_argument("--audio", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--reader-dir", type=Path)
    generate(parser.parse_args())


if __name__ == "__main__":
    main()
