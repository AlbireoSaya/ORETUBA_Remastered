"""Match NP EC28 frames and its SE809 cue to the original movie and sound sources."""

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

from 核对A01B0首组画音 import MEDIA, R02, R04, SCENE, compact, digest, find_tool, native_ogg, png_frame, read, rows, sha
from 核对入场捕获音轨 import RATE, decode, normalized_scores

HERE = Path(__file__).resolve().parent


def selected_uses():
    return {(r["site"]["CODE"], r["name"]): r
            for r in rows(R02 / "原位素材用点.jsonl") if r["scene"] == SCENE}


def strip_height(pixel_means):
    black = np.flatnonzero(pixel_means < 150)
    return int(black[0]) if len(black) else len(pixel_means)


def verify_image(ffmpeg, recording, use):
    media_path = MEDIA / use["original_media"]["path"]
    assert digest(media_path) == use["original_media"]["sha256"]
    with Image.open(media_path) as source:
        original = np.array(source.convert("RGB"), dtype=np.float64)
    assert original.shape == (720, 1280, 3)
    cuts = []
    for time in (721.75, 722.0, 722.25, 722.5, 722.75, 723, 723.25):
        frame, fingerprint = png_frame(ffmpeg, recording, time)
        gray = frame.mean(axis=(1, 2))
        upper = strip_height(gray)
        lower = strip_height(gray[::-1])
        record = {"seek_s": time, "captured_png_sha256": fingerprint, "upper_visible_rows": upper, "lower_visible_rows": lower}
        assert upper == lower <= 360, (time, upper, lower)
        if upper:
            top = np.abs(frame[:upper] - original[360-upper:360]).mean()
            bottom = np.abs(frame[-lower:] - original[360:360+lower]).mean()
            assert top < 6 and bottom < 6, (time, top, bottom)
            record["same_texture_rgb_mae"] = [round(float(top), 6), round(float(bottom), 6)]
        cuts.append(record)
    assert [r["upper_visible_rows"] for r in cuts] == [0, 0, 8, 283, 232, 67, 0]
    return cuts


def raw_audio(ffmpeg, archive, name, use=None):
    raw, parsed = native_ogg(archive, name)
    if use:
        proof = use["original_media"]
        assert sha(raw) == proof["original_sha256"] and sha(parsed["payload"]) == proof["sha256"]
    signal, _ = decode(ffmpeg, ["-f", "ogg", "-i", "pipe:0"], parsed["payload"])
    return signal


def music_residual(mix, song):
    corr = normalized_scores(song, mix[:RATE])
    origin_at = int(corr.argmax())
    confidence = float(corr[origin_at])
    assert confidence > 0.99 and 70.78 < origin_at / RATE < 70.9
    subtraction = np.zeros_like(mix)
    local = []
    stride = RATE // 2
    edge = 200
    for idx in range(0, mix.size, stride):
        observed = mix[idx:idx + stride]
        start = origin_at + idx
        snippet = song[start-edge:start+stride+edge]
        scores = normalized_scores(snippet, observed)
        match = int(scores.argmax())
        aligned = snippet[match:match+stride]
        gain = np.dot(observed, aligned) / np.dot(aligned, aligned)
        subtraction[idx:idx+stride] = observed - gain * aligned
        local.append({"start_s": 720 + idx / RATE, "normalized_peak": round(float(scores[match]), 6),
                      "amplitude_ratio": round(float(gain), 6)})
    return subtraction, {"source_offset_at_capture_720_s": origin_at / RATE, "initial_normalized_peak": round(confidence, 6),
                         "background_music_matches_by_half_second": local}


def detect_effect(residual, source):
    matches = []
    for at in (0.03, 0.15):
        start = int(RATE * at)
        window = source[start:start + RATE // 3]
        scores = normalized_scores(residual, window)
        match = int(scores.argmax())
        matches.append({"source_offset_s": at, "normalized_peak": round(float(scores[match]), 6),
                        "capture_estimated_onset_s": round(720 + match / RATE - at, 6)})
    return matches


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    ffmpeg = find_tool("ffmpeg.exe")
    captures = R04 / "原剧情入场观察.json"
    recording = Path(read(captures)["original_playthrough_capture"]["path"])
    use = selected_uses()
    eye = use[0x5614, "EC28"]
    sound_effect = use[0x566C, "SE809"]
    music = use[0x3830, "bgm02B"]
    visuals = verify_image(ffmpeg, recording, eye)
    scene = read(R02 / "各场/a01_b0.json")
    assert next(row for row in scene["sites"] if row["site"]["CODE"] == 0x56F4)["verified_scene_variant"]["eye_exit_ms"] == 500
    assert next(row for row in scene["sites"] if row["site"]["CODE"] == 0x573C)["line_ref"]["seq"] == 147
    capture, capture_hash = decode(ffmpeg, ["-ss", "720", "-i", str(recording), "-t", "6"])
    assert capture.size == RATE * 6
    song = raw_audio(ffmpeg, "data05100.arc", "bgm02B", music)
    residual, match = music_residual(capture, song)
    signal = raw_audio(ffmpeg, "data03100.arc", "SE809", sound_effect)
    positive = detect_effect(residual, signal)
    negative = {name: detect_effect(residual, raw_audio(ffmpeg, "data03100.arc", name)) for name in ("SE135", "SE768")}
    assert all(row["normalized_peak"] > 0.95 and 722.59 < row["capture_estimated_onset_s"] < 722.61 for row in positive)
    assert max(row["normalized_peak"] for seq in negative.values() for row in seq) < 0.4
    result = {
        "source": "NP", "scene": SCENE, "recording": str(recording),
        "frame_anchors": visuals,
        "original_eye": {"asset_use_id": eye["use_id"], "source_media": eye["original_media"], "site": eye["site"]},
        "original_eye_link": {"replace_scene_CODE": 0x56F4, "first_following_print_CODE": 0x573C, "body_seq": 147},
        "original_audio_mix": {"capture_start_s": 720, "duration_s": 6, "decoded_mono_f32_sha256": capture_hash},
        "background_music": {"asset_use_id": music["use_id"], "site": music["site"], "name": "bgm02B", **match},
        "sound_effect": {"asset_use_id": sound_effect["use_id"], "site": sound_effect["site"], "name": "SE809",
                         "positive_windows_after_removing_fitted_BGM": positive, "control_windows": negative},
        "scope": "exact original continuous-capture EC28 strips, local BGM, and the short SE809 cue; actual date and unrelated scene behavior not inferred",
    }
    target = HERE / "A01_B0眼幕画音复核.json"
    data = (json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    if args.write:
        with target.open("xb") as stream:
            stream.write(data)
    else:
        assert target.read_bytes() == data
    print(compact({"verified_eye_captures": sum(r["upper_visible_rows"] > 0 for r in visuals),
                   "se809_capture_start": positive[0]["capture_estimated_onset_s"], "report_sha256": sha(data)}))


if __name__ == "__main__":
    main()
