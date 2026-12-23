"""Check visible original nameplates, original face art and mixed audio at three NP cues."""

import argparse
import io
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
R02 = HERE.parent / "np-r02"
R04 = HERE.parent / "np-r04-启动缺声"
sys.path.insert(0, str(R04))
from 核对入场捕获音轨 import RATE, decode, find_tool, native_ogg, normalized_scores, read, rows, sha
from 核验原语音 import compact, digest

MEDIA = HERE.parents[4] / "游戏资源库/原始媒体"
SCENE = "np-v101-bgi1539:data01100.arc:a01_b0"
CUES = ((427, 1292, 716843, "bgm05A"), (430, 1576, 716844, "bgm05B"), (433, 1860, 716845, "bgm05B"))
SOUNDS = {
    "bgm05A": ("data05100.arc", 512, 1, 415.57, 415.59),
    "bgm05B": ("data05100.arc", 512, 0.25, 427.58, 427.61),
    "SE768": ("data03100.arc", 280, 0.25, 411.44, 411.47),
}


def png_frame(ffmpeg, recording, t):
    data = subprocess.check_output(
        [ffmpeg, "-v", "error", "-nostdin", "-ss", str(t), "-i", str(recording), "-frames:v", "1",
         "-c:v", "png", "-f", "image2pipe", "pipe:1"], timeout=20,
    )
    with Image.open(io.BytesIO(data)) as image:
        assert image.size == (1280, 720)
        return np.array(image.convert("RGB"), dtype=np.float64), sha(data)


def template(use):
    path = MEDIA / use["original_media"]["path"]
    assert digest(path) == use["original_media"]["sha256"]
    x, y, width, height = use["original_recipe"]["crop_xywh"]
    assert (x, y, width, height) == (480, 0, 400, 380)
    with Image.open(path) as source:
        cutout = source.convert("RGBA").crop((x, y, x + width, y + height))
        return np.array(cutout.resize((320, 304), Image.Resampling.BILINEAR), dtype=np.float64)


def scores(frame, templates):
    left, right = templates.values()
    opaque = (left[:, :, 3] >= 254) & (right[:, :, 3] >= 254)
    differences = np.abs(left[:, :, :3] - right[:, :, :3]).mean(axis=2) > 18
    distinct = opaque & differences
    observed = frame[416:720, :320]
    error = {}
    for name, art in templates.items():
        delta = np.abs(observed - art[:, :, :3])
        error[name] = {"all_shared_opaque_rgb_mae": round(float(delta[opaque].mean()), 6),
                       "discriminative_rgb_mae": round(float(delta[distinct].mean()), 6)}
    return {"screen_xy": [0, 416], "compared_size": [320, 304],
            "shared_opaque_pixels": int(opaque.sum()), "discriminative_opaque_pixels": int(distinct.sum()), "scores": error}


def locate_sound(ffmpeg, capture, use, name, archive, source_window_start, bounds):
    raw, original = native_ogg(archive, name)
    proof = use["original_media"]
    assert (sha(raw), sha(original["payload"])) == (proof["original_sha256"], proof["sha256"])
    source, _ = decode(ffmpeg, ["-f", "ogg", "-i", "pipe:0"], original["payload"])
    index = round(RATE * source_window_start)
    corr = normalized_scores(capture, source[index:index + RATE])
    match = int(corr.argmax())
    start = round(400 + match / RATE - source_window_start, 6)
    assert bounds[0] <= start <= bounds[1]
    return source, {"source_use_id": use["use_id"], "name": name, "site": use["site"],
                    "raw_sha256": sha(raw), "source_seconds": round(original["samples"] / original["sample_rate"], 6),
                    "source_window_start_s": source_window_start, "observed_start_s": start,
                    "normalized_peak": round(float(corr[match]), 6)}


def music_in_cue_window(ffmpeg, recording, at, music_from, sound_location):
    from_second = at - 0.25
    amp, fingerprint = decode(ffmpeg, ["-ss", str(from_second), "-i", str(recording), "-t", "0.5"])
    start = int((from_second - sound_location["observed_start_s"]) * RATE)
    edges = round(0.04 * RATE)
    source = music_from[start - edges:start + amp.size + edges]
    corr = normalized_scores(source, amp)
    sample_offset = int(corr.argmax())
    aligned = source[sample_offset:sample_offset + amp.size]
    gain = np.dot(amp, aligned) / np.dot(aligned, aligned)
    residual = amp - gain * aligned
    assert float(corr[sample_offset]) > 0.99
    return {"recording_start_s": from_second, "seconds": 0.5, "music": sound_location["name"],
            "decoded_mono_f32_sha256": fingerprint,
            "normalized_peak": round(float(corr[sample_offset]), 6),
            "unexplained_normalized_rms": round(float(np.linalg.norm(residual) / np.linalg.norm(amp)), 6)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    original_capture = R04 / "原剧情入场观察.json"
    recording = Path(read(original_capture)["original_playthrough_capture"]["path"])
    ffmpeg = find_tool("ffmpeg.exe")
    original_use_file = R02 / "原位素材用点.jsonl"
    assert read(R02 / "逐场复核.json")["files_sha256"][original_use_file.name] == digest(original_use_file)
    uses = [use for use in rows(original_use_file) if use["scene"] == SCENE]
    by_id = {use["use_id"]: use for use in uses}
    pictures = {by_id[uid]["name"]: template(by_id[uid]) for uid in (716843, 716844)}
    local_voice = {row["following_print"]["site"]["CODE"]: row for row in rows(R02 / "原语音用点.jsonl")
                   if row["scene"] == SCENE and row["following_print"]}
    source_prints = {row["site"]["CODE"]: row for row in rows(R02 / "原正文核对.jsonl") if row["scene"] == SCENE}
    capture, capture_hash = decode(ffmpeg, ["-ss", "400", "-i", str(recording), "-t", "45"])
    assert capture.size == RATE * 45
    sound, locations = {}, {}
    for name, (archive, code, source_start, lower, upper) in SOUNDS.items():
        match, = (u for u in uses if u["site"]["CODE"] == code and u["name"] == name)
        sound[name], locations[name] = locate_sound(ffmpeg, capture, match, name, archive, source_start, (lower, upper))
        assert locations[name]["normalized_peak"] > 0.8
    observed = []
    for t, code, use_id, music in CUES:
        use = by_id[use_id]
        frame, frame_hash = png_frame(ffmpeg, recording, t)
        results = scores(frame, pictures)
        match = results["scores"][use["name"]]["discriminative_rgb_mae"]
        wrong, = (r["discriminative_rgb_mae"] for k, r in results["scores"].items() if k != use["name"])
        assert match < 15 and wrong > 60, (t, results)
        print_ref, voice = source_prints[code], local_voice[code]
        assert print_ref["original_speaker"] == "明日香" and voice["lookup_rule"] == "np.voice.1a8.first_miss"
        observed.append({
            "recording_t_s": t, "original_print": {"site": print_ref["site"], "seq": print_ref["body_seq"],
                                                    "original_speaker": print_ref["original_speaker"]},
            "missing_retail_voice": {"site": voice["site"], "name": voice["requested_name"], "use_id": voice["use_id"]},
            "original_sync_face": {"use_id": use_id, "name": use["name"], "crop_xywh": use["original_recipe"]["crop_xywh"],
                                   "raw_reference_sha256": use["original_media"]["original_sha256"]},
            "captured_window_png_sha256": frame_hash, "face_pixel_comparison": results,
            "music_window": music_in_cue_window(ffmpeg, recording, t, sound[music], locations[music]),
        })
    result = {
        "source": "NP", "scene": SCENE, "recording": str(recording), "recording_event_note": digest(original_capture),
        "visual_observations": observed, "music_and_effect_anchors": locations,
        "decoded_recording_400s_to_445s_mono_f32_sha256": capture_hash,
        "scope": "three completed dialogue screens and their adjacent captured mono audio windows; no whole-scene audio claim",
    }
    target = HERE / "A01_B0首组画音复核.json"
    data = (json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    if args.write:
        with target.open("xb") as stream:
            stream.write(data)
    else:
        assert target.read_bytes() == data
    print(compact({"visible_original_nameplates": len(observed), "matching_face_assets": len(observed),
                   "real_captured_music_windows": len(observed), "report_sha256": sha(data)}))


if __name__ == "__main__":
    main()
