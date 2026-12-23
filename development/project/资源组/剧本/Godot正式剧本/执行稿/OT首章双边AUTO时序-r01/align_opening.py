"""Locate the 36 authored OT opening voices in the sealed original client mix."""

import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "Galgame.md").is_file())
CANDIDATE = ROOT / "临时/Godot-build16-r04-素材接入-r01/chapter"
NATIVE = HERE.with_name("OT首章完整原窗口AUTO-r01")
sys.path.insert(0, str(HERE.with_name("OT首章原作与实机音画核对-r01")))
from compare_audio import decode, find_tool, locate, record_window  # noqa: E402


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def main():
    native = read(NATIVE / "fullframe-auto-timeline.json")
    recording = Path(native["recording"])
    if digest(recording) != native["sha256"]:
        raise ValueError("Native whole-client recording drifted")
    service = CANDIDATE / "formal_data/presentation-services.json"
    pins = read(CANDIDATE / "auto-comparison/natural-r01/inputs.json")["fixed"]["pins"]
    if digest(service) != pins["services"]:
        raise ValueError("Runtime opening program drifted")
    steps = read(service)["services"]["ot-animated-opening"]["steps"]

    ffmpeg = find_tool("ffmpeg.exe")
    start, end = 82.0, 262.84
    capture, pcm_hash = record_window(ffmpeg, recording, start, end)
    predicted = 82.414
    planned = 0
    last_native = predicted
    rows = []
    for item in steps:
        duration = item["wait_ms"]
        row = {"op_call_pc": item["site"], "source_image": item["image_asset_key"],
               "planned_time_from_first_cue_ms": planned, "planned_hold_ms": duration,
               "source_caption_fallback_ms": item["text_wait_ms"]}
        if item.get("voice"):
            # A missing or weak match does not advance the acoustic anchor.
            # The windows allow accumulated drift from unvoiced captions.
            media = CANDIDATE / "formal_data" / item["voice"].removeprefix("res://")
            asset_hash = digest(media)
            if asset_hash != media.stem:
                raise ValueError(f"Opening voice identity drifted at {item['site']}")
            dry, _ = decode(ffmpeg, ["-i", str(media)])
            lo, hi = max(last_native + 0.1, predicted - 1.5), min(end - .2, predicted + 7.0)
            evidence = locate(capture, start, dry, lo, hi)
            onset = evidence["onset_s"]
            if onset is not None:
                predicted = last_native = onset
            row.update(voice=item["voice_asset_key"], media_sha256=asset_hash,
                       search_window_s=[round(lo, 6), round(hi, 6)], evidence=evidence)
        rows.append(row)
        predicted += duration / 1000
        planned += duration

    out = {"schema": "ot-opening-native-voice-grid/1",
           "boundary": "Recorded native acoustic estimates versus the candidate's authored schedule, not observed candidate cue starts.",
           "original_recording_sha256": native["sha256"], "candidate_service_sha256": pins["services"],
           "recording_window_s": [start, end], "analysis_pcm_sha256": pcm_hash,
           "authored_wait_total_ms": planned, "rows": rows}
    text = json.dumps(out, ensure_ascii=False, indent=2) + "\n"
    if "--verify" in sys.argv:
        if (HERE / "opening-native-voice-grid.json").read_bytes() != text.encode("utf-8"):
            raise ValueError("Opening grid drifted")
    else:
        with (HERE / "opening-native-voice-grid.json").open("x", encoding="utf-8", newline="\n") as file:
            file.write(text)
    matches = sum(row.get("evidence", {}).get("onset_s") is not None for row in rows)
    print(f"native opening voice matches {matches}/{sum('voice' in row for row in rows)}")


if __name__ == "__main__":
    main()

