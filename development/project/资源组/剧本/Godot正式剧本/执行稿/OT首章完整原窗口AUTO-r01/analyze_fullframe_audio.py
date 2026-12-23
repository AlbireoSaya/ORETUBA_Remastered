"""Recheck the continuous original OT first chapter with the r01 audio analyzer."""

import argparse
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.with_name("OT首章原作与实机音画核对-r01")))
import compare_audio

CAPTURE_DIR = (compare_audio.WORKSPACE / "临时/FIVE-SEM-20261128-godot-cues/ot-original-capture-r01/"
               "ot-jp-original/natural-r04-clean-fullframe")
RECORDING = CAPTURE_DIR / "recordings/2026-11-28 17-55-10.mkv"
SHA256 = "febea7fe81bb5fec46933667a83c649dd05955775481ed2404f36bca2a42ad6a"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    if not out.is_relative_to(HERE):
        raise ValueError("Output must be inside this work package")
    source = compare_audio.read(compare_audio.CONTRACT)
    plan = {
        "label": "OT Japanese original, full client, uninterrupted",
        "path": str(RECORDING), "sha256": SHA256, "duration_s": 900.2,
        "chapter_start_s": 385.5, "chapter_end_s": 877,
        "line_anchors": [
            {"id": "line-13", "at_s": 388.0, "lookback_s": 3.0, "kind": "coarse_first_line_audio_search_bound"},
            {"id": "line-15", "at_s": 432.005, "lookback_s": .25, "lookahead_s": 16,
             "kind": "first_Auto_activation_before_second_line"},
            {"id": "line-115", "at_s": 870.0, "kind": "visible_complete_text"}
        ],
        "input_actions": [{"at_s": 432.005, "operation": "auto_on"}],
        "white_search_s": [870.8, 874.0],
        "next_scene": {"at_s": 879.0, "first_approx_visible_s": 877.0, "scene": "s01_02a.sob",
                       "id": "line-10", "source_call_pc": 1012, "source_operand_pc": 1008,
                       "frame_proof": str(CAPTURE_DIR / "fullframe-s01_02a-first-t879.png")},
        "conditions": {"exe_version": "1, 0, 0, 1", "profile": "new isolated profile",
                       "starts_at_s": 82.414, "auto_on_at_s": 432.005,
                       "chapter_inputs": "no further input until next scene",
                       "capture": "800x600 full original client 30 fps; AAC 48000 stereo"},
    }
    result = compare_audio.compare_capture(compare_audio.find_tool("ffmpeg.exe"), source, plan)
    with out.open("x", encoding="utf-8", newline="\n") as file:
        json.dump({"source_contract_sha256": compare_audio.digest(compare_audio.CONTRACT),
                   "audio_analyzer_sha256": compare_audio.digest(Path(compare_audio.__file__)),
                   "capture": result}, file, ensure_ascii=False, indent=2)
        file.write("\n")
    print(result["status_counts"])


if __name__ == "__main__":
    main()
