"""Recheck the three outstanding S01_02A sound starts using the original mix."""
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np


HERE = Path(__file__).resolve().parent
SOURCE_LEDGER = HERE.parent / "教室原版音效对照-r02" / "timeline.json"
PROJECT = next(parent for parent in HERE.parents if (parent / "Galgame.md").is_file())
LIBRARY = HERE.parents[4] / "游戏资源库" / "五源定稿候选" / "r05"
RATE = 24000
FILTER_LENGTH = 512


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def decode(path, rate, duration=None):
    command = ["ffmpeg", "-v", "error", "-i", str(path)]
    if duration is not None:
        command += ["-t", str(duration)]
    command += ["-map", "0:a:0", "-ac", "2", "-ar", str(rate), "-f", "f32le", "pipe:1"]
    return np.frombuffer(subprocess.check_output(command), "<f4").reshape(-1, 2)


def suppress_background(signal, neighborhood):
    taper = np.hanning(FILTER_LENGTH)
    blocks = np.lib.stride_tricks.sliding_window_view(neighborhood, FILTER_LENGTH)[::FILTER_LENGTH // 2]
    power = np.median(abs(np.fft.rfft(blocks * taper, axis=1)) ** 2, axis=0)
    floor = np.median(power) * 0.015 + 1e-15
    weights = 1 / np.sqrt(np.maximum(power, floor))
    kernel = np.fft.fftshift(np.fft.irfft(weights)) * taper
    return np.convolve(signal, kernel, "same")


def normalized_correlation(mix, template):
    size = 1 << (len(mix) + len(template) - 2).bit_length()
    dot = np.fft.irfft(np.fft.rfft(mix, size) * np.fft.rfft(template[::-1], size), size)
    dot = dot[len(template) - 1:len(mix)]
    prefix = np.r_[0.0, np.cumsum(mix.astype("d") ** 2)]
    energy = prefix[len(template):] - prefix[:-len(template)]
    valid = energy > max(energy.max() * 1e-8, 1e-24)
    scores = np.zeros_like(dot)
    scores[valid] = dot[valid] / np.sqrt(energy[valid] * (template @ template))
    return scores


def locate(mix, reference, caption):
    start = int(caption - 12)
    clip = mix[start * RATE:(start + 24) * RATE]
    center = int(caption - start)
    noise = np.r_[clip[(center - 3) * RATE:(center - 1) * RATE],
                  clip[(center + 2) * RATE:(center + 4) * RATE]]
    template = suppress_background(reference, noise)
    recording = suppress_background(clip, noise)
    length = min(round(RATE * .075), len(template) // 6)
    prefix = np.r_[0.0, np.cumsum(template ** 2)]
    usable = prefix[length:] - prefix[:-length]
    guard = FILTER_LENGTH // 2
    usable[:guard] = -1
    usable[-guard:] = -1
    windows = []
    for _ in range(3):
        offset = int(usable.argmax())
        if usable[offset] <= 0:
            break
        # Separate the raw source support as well as the filtered windows.
        gap = length + FILTER_LENGTH
        usable[max(0, offset - gap):offset + gap + 1] = -1
        scores = normalized_correlation(recording, template[offset:offset + length])
        peak = int(scores.argmax())
        alternative = max(scores[:max(0, peak - RATE // 10)].max(initial=0),
                          scores[peak + RATE // 10:].max(initial=0))
        windows.append({"source_start_sample": offset, "samples": length,
                        "onset_sample": start * RATE + peak - offset,
                        "correlation": round(float(scores[peak]), 6),
                        "best_alternative_over_100ms_away": round(float(alternative), 6)})
    return windows


def main():
    assert digest(SOURCE_LEDGER) == "b26f095ede144843b5285f31dd72b27a70c1715e9582bc73c0c227c56a7b05fd"
    ledger = json.loads(SOURCE_LEDGER.read_bytes())
    movie = PROJECT / ledger["input"]["recording"]
    assert digest(movie) == ledger["input"]["recording_sha256"]
    mix = decode(movie, RATE, 255).mean(axis=1)
    checks = []
    for event in ledger["events"]:
        pc = event["coordinate"]["value"]
        if pc not in (6964, 9476, 12592, 14012):
            continue
        path = LIBRARY / event["r05_object"]
        assert digest(path) == event["source_sha256"]
        source = decode(path, RATE).mean(axis=1)
        caption = event["line_context"]["caption_time_s"]
        windows = locate(mix, source, caption)
        # A millisecond allows for the codec and resampling of short effects.
        first = windows[0]["onset_sample"]
        matched = [w for w in windows if abs(w["onset_sample"] - first) <= RATE // 1000
                   and w["correlation"] > w["best_alternative_over_100ms_away"]]
        assert len(matched) >= 2 and matched[0]["correlation"] >= .6
        measured = float(np.median([w["onset_sample"] for w in matched])) / RATE
        checks.append({"pc": pc, "source_key": event["key"], "source_file_sha256": digest(path),
                       "caption_search_center_seconds": caption, "onset_seconds": round(measured, 6),
                       "windows": windows, "role": "known_control" if pc == 14012 else "new_localization"})
        if pc == 14012:
            assert abs(event["acoustic_onset_s"] - measured) < .001
        else:
            assert event["acoustic_onset_s"] is None
            event["acoustic_onset_s"] = round(measured, 6)
            event["acoustic_status"] = "matched_separate_source_windows_r03"
            event["acoustic_evidence_r03"] = checks[-1]
    rate = 12000
    voice_hash = "344a539a34a9b56a05fd76947224f52fb742acd4f34b7e40019835812d6d1a25"
    voice_path = LIBRARY / "objects" / voice_hash[:2] / (voice_hash + ".ogg")
    assert digest(voice_path) == voice_hash
    sound = next(e for e in ledger["events"] if e["coordinate"]["value"] == 6964)
    voice_start = sound["line_context"]["voice_onset_s"]
    assert abs(sound["acoustic_onset_s"] - voice_start) < .001
    position = round(voice_start * rate)
    length = round(.22 * rate)
    def difference(path, duration=None):
        return np.diff(decode(path, rate, duration).mean(axis=1))
    observed = difference(movie, 100)[position:position + length].astype(float)
    effects = difference(LIBRARY / sound["r05_object"])[:length]
    voice = difference(voice_path)[:length]
    results = {}
    for label, components in (("sound_only", [effects]), ("voice_only", [voice]), ("joint", [effects, voice])):
        design = np.column_stack(components)
        fit = np.linalg.lstsq(design, observed, rcond=None)[0]
        residual = observed - design @ fit
        results[label] = {"gains": fit.tolist(), "r2_uncentered": 1 - float(residual @ residual / (observed @ observed))}
    assert results["joint"]["r2_uncentered"] > max(results[k]["r2_uncentered"] for k in ("sound_only", "voice_only")) + .20
    assert len(checks) == 4 and sum(x["acoustic_onset_s"] is not None for x in ledger["events"]) == 24
    ledger["revision_r03"] = {"parent_file": "../教室原版音效对照-r02/timeline.json",
                              "parent_sha256": digest(SOURCE_LEDGER), "sample_rate": RATE,
                              "checks": checks, "kaz1002_se001_fit_0_to_220ms": results,
                              "kaz1002_sha256": voice_hash, "status": "self_checked_pending_independent_review"}
    return ledger


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False, indent=2))
