"""Compare the captured NP opening audio with original BGM payloads."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
R02 = HERE.parent / "np-r02"
sys.path.insert(0, str(R02))
from 核验原语音 import ArcFile, ORIGINAL, compact, digest, find_tool, parse_bw, read, rows, sha

RATE = 16000
ORIGINAL_BGM = "data05100.arc"
WINDOW_START = 248
WINDOW_DURATION = 29
PHASES = ("bgm53A", "bgm53B")
CONTROL_NAMES = ("bgm05A", "bgm05B", "ed_ore")


def native_ogg(archive, name):
    with ArcFile(ORIGINAL / archive) as source:
        row, = (entry for entry in source.entries if entry.name.casefold() == name.casefold())
        raw = source.read(row)
    original = parse_bw(raw, verify_crc=True)
    assert original["kind"] == "ogg" and not original["crc_bad"]
    return raw, original


def decode(ffmpeg, arguments, input_bytes=None):
    command = [ffmpeg, "-v", "error", "-nostdin", *arguments, "-map", "0:a:0", "-ac", "1",
               "-ar", str(RATE), "-f", "f32le", "pipe:1"]
    reply = subprocess.run(command, input=input_bytes, capture_output=True, check=True, timeout=30)
    assert not reply.stderr and len(reply.stdout) % 4 == 0
    decoded = np.frombuffer(reply.stdout, dtype="<f4")
    return decoded.astype(np.float64), sha(reply.stdout)


def normalized_scores(observed, sample):
    band = sample - sample.mean()
    n = band.size
    fft_size = 1 << (observed.size + n - 1).bit_length()
    spectrum = np.fft.rfft(observed, fft_size) * np.fft.rfft(band, fft_size).conj()
    cross = np.fft.irfft(spectrum, fft_size)[: observed.size - n + 1]
    sums, squared = np.r_[0, np.cumsum(observed)], np.r_[0, np.cumsum(np.square(observed))]
    power = squared[n:] - squared[:-n] - (sums[n:] - sums[:-n]) ** 2 / n
    return cross / np.sqrt(np.maximum(power, 1e-12) * np.dot(band, band))


def compare(ffmpeg, name, observed):
    raw, source = native_ogg(ORIGINAL_BGM, name)
    clip, _ = decode(ffmpeg, ["-f", "ogg", "-i", "pipe:0"], source["payload"])
    matches = []
    for at in (0.1, 0.6):
        start = int(at * RATE)
        score = normalized_scores(observed, clip[start:start + RATE])
        q = int(score.argmax())
        matches.append({"source_window_start_s": at, "window_s": 1,
                        "estimated_audio_start_s": round(WINDOW_START + q / RATE - at, 6),
                        "normalized_peak": round(float(score[q]), 6)})
    return {"archive": ORIGINAL_BGM, "name": name, "raw_sha256": sha(raw), "ogg_sha256": sha(source["payload"]),
            "source_sample_rate": source["sample_rate"], "source_channels": source["channels"],
            "source_duration_s": round(source["samples"] / source["sample_rate"], 6),
            "matches": matches}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    observation = HERE / "原剧情入场观察.json"
    recording = Path(read(observation)["original_playthrough_capture"]["path"])
    ffmpeg = find_tool("ffmpeg.exe")
    captured, decoded_hash = decode(ffmpeg, ["-ss", str(WINDOW_START), "-i", str(recording), "-t", str(WINDOW_DURATION)])
    assert captured.size == WINDOW_DURATION * RATE
    source_uses = {x["name"]: x for x in rows(R02 / "原位素材用点.jsonl")
                   if x["scene"].endswith(":a01_a0") and x["site"].get("CODE") == 0x248}
    assert set(source_uses) == set(PHASES)
    positive = [compare(ffmpeg, name, captured) for name in PHASES]
    controls = [compare(ffmpeg, name, captured) for name in CONTROL_NAMES]
    for item in positive:
        src = source_uses[item["name"]]
        assert item["raw_sha256"] == src["original_media"]["original_sha256"]
        assert item["ogg_sha256"] == src["original_media"]["sha256"]
        item["source_use_id"] = src["use_id"]
        assert all(m["normalized_peak"] > 0.9 for m in item["matches"])
        assert abs(item["matches"][0]["estimated_audio_start_s"] - item["matches"][1]["estimated_audio_start_s"]) < 0.02
    assert max(m["normalized_peak"] for a in controls for m in a["matches"]) < 0.6
    real_gap = positive[1]["matches"][0]["estimated_audio_start_s"] - positive[0]["matches"][0]["estimated_audio_start_s"]
    assert abs(real_gap - positive[0]["source_duration_s"]) < 0.02
    result = {
        "source": "NP", "scene": "np-v101-bgi1539:data01100.arc:a01_a0",
        "original_site": {"CODE": 584, "FILE": 648},
        "actual_observed": "capture_has_original_A01_A0_BGM_intro_and_loop",
        "recording": str(recording), "recording_observation_sha256": digest(observation),
        "basis": "cross-correlation of separately decoded original Ogg and captured AAC, two one-second windows per asset",
        "audio_segment": {"file_start_s": WINDOW_START, "seconds": WINDOW_DURATION, "resample_hz": RATE,
                          "monophonic_decoded_f32_sha256": decoded_hash,
                          "rms": round(float(np.sqrt(np.mean(np.square(captured)))), 9)},
        "phase_delta_s": round(real_gap, 6), "positive_matches": positive,
        "unrelated_control_tracks": controls,
    }
    target = HERE / "原入场音轨复核.json"
    data = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    if args.write:
        with target.open("xb") as stream:
            stream.write(data)
    else:
        assert target.read_bytes() == data
    print(compact({"actual_original_intro_loop": True, "phase_delta_s": result["phase_delta_s"], "sha256": sha(data)}))


if __name__ == "__main__":
    main()
