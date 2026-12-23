"""Compare source audio identities and their timing in sealed OT chapter captures."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
WORKSPACE = next(path for path in HERE.parents if (path / "Galgame.md").is_file())
FORMAL = HERE.parents[1]
NP = FORMAL / "逐场演出/NP/np-r06-续录与勘误"
CONTRACT = HERE.with_name("OT首章原作编译-r02") / "候选数据/chapter-contract.json"
LIBRARY = FORMAL.parents[1] / "游戏资源库/五源定稿候选/r04"
NP_CAPTURE = (WORKSPACE / "临时/FIVE-SEM-20261128-godot-cues/ot-original-capture-r01"
              / "np-v101-original/natural-02/resume-capture-r01.json")
sys.path.insert(0, str(NP))
from 复核A02A03演出 import RATE, decode, digest, find_tool, normalized_scores, original_sound

# Positive matches need two partial messages at a common alignment. A single
# peak is retained as a lead for review, alongside its local search interval.
VOICE_FLOOR = 0.42
VOICE_STRONG = 0.50
MUSIC_FLOOR = 0.50
PEAK_SEPARATION_S = 0.08
PHASE_TOLERANCE_S = 0.008


def read(path):
    return json.loads(path.read_bytes())


def write(path, content):
    path = path.resolve()
    if not path.is_relative_to(HERE):
        raise ValueError("Report path must be inside the work package")
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(content, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def record_window(ffmpeg, recording, start, end):
    if not 0 <= start < end:
        raise ValueError(f"Invalid recording interval: {start}, {end}")
    audio, fingerprint = decode(ffmpeg, ["-ss", str(start), "-i", str(recording), "-t", str(end - start)])
    if audio.size < round((end - start - 0.065) * RATE):
        raise ValueError("Recording does not contain the requested audio interval")
    return audio, fingerprint


def rms(samples):
    return float(np.sqrt(np.mean(np.square(samples)))) if samples.size else 0.0


def peaks(scores, limit=3):
    scores = scores.copy()
    separation = round(RATE * PEAK_SEPARATION_S)
    for _ in range(limit):
        pos = int(scores.argmax())
        score = float(scores[pos])
        if not np.isfinite(score):
            break
        yield pos, score
        scores[max(0, pos - separation):pos + separation + 1] = -np.inf


def source_windows(voice, length=0.24):
    window = min(round(length * RATE), voice.size)
    if not window or rms(voice) < 1e-5:
        return []
    last_start = max(0, voice.size - window)
    offsets = sorted({0, *(min(last_start, round(t * RATE)) for t in (0.07, 0.19, 0.34, 0.54, 0.8)),
                      round(last_start * .50), round(last_start * .82), last_start})
    energy = max(rms(voice[t:t + window]) for t in offsets)
    return [(start, voice[start:start + window]) for start in offsets
            if rms(voice[start:start + window]) >= .12 * energy]


def locate(capture, first_s, source, lo, hi, *, voice=True):
    lo_i = max(0, round((lo - first_s) * RATE))
    hi_i = min(capture.size, round((hi - first_s) * RATE))
    found = []
    for relative, excerpt in source_windows(source, 0.24 if voice else 0.42):
        space_start = lo_i + relative
        space_end = min(capture.size, hi_i + relative + excerpt.size)
        if space_end < space_start + excerpt.size:
            continue
        observed = capture[space_start:space_end]
        marks = normalized_scores(observed, excerpt)
        for pos, score in peaks(marks):
            found.append((first_s + (lo_i + pos) / RATE, relative / RATE, score))
    if not found:
        return {"onset_s": None, "best_unconfirmed": None, "windows": []}

    floor = VOICE_FLOOR if voice else MUSIC_FLOOR
    clusters = []
    for at, _, _ in sorted(found, key=lambda row: row[2], reverse=True):
        cluster = [row for row in found if abs(row[0] - at) <= PHASE_TOLERANCE_S and row[2] >= floor]
        offsets = {row[1] for row in cluster}
        if len(offsets) >= 2 and max(offsets) - min(offsets) >= (0.115 if voice else .12):
            clusters.append(cluster)
    best_unconfirmed = max(found, key=lambda row: row[2])
    if not clusters:
        return {"onset_s": None, "best_unconfirmed": round(best_unconfirmed[2], 6), "windows": []}
    best = max(clusters, key=lambda rows: (len({r[1] for r in rows}), sum(r[2] ** 2 for r in rows)))
    max_positive = max(row[2] for row in best)
    if max_positive < (VOICE_STRONG if voice else MUSIC_FLOOR):
        return {"onset_s": None, "best_unconfirmed": round(best_unconfirmed[2], 6), "windows": []}
    onset = float(np.median([row[0] for row in best]))
    return {
        "onset_s": round(onset, 6), "best_unconfirmed": None,
        "windows": [{"source_offset_s": round(offset, 6), "aligned_onset_s": round(at, 6),
                     "correlation": round(score, 6)} for at, offset, score in sorted(best, key=lambda row: row[1])],
    }


def fit_at(capture, first_s, source, source_s, recording_s, length_s=0.16, drift_s=0.012):
    left = round(source_s * RATE)
    nominal = round((recording_s - first_s) * RATE)
    width = round(length_s * RATE)
    drift = round(drift_s * RATE)
    sample = source[left:left + width]
    start, end = max(0, nominal - drift), min(capture.size, nominal + width + drift)
    if left < 0 or sample.size != width or end - start < width or rms(sample) < 1e-5:
        return None
    scores = normalized_scores(capture[start:end], sample)
    index = int(scores.argmax())
    match = capture[start + index:start + index + width]
    gain = np.dot(match, sample) / np.dot(sample, sample)
    return {"recording_s": round(first_s + (start + index) / RATE, 6), "source_s": round(source_s, 6),
            "correlation": round(float(scores[index]), 6), "gain": round(float(gain), 6),
            "source_rms": rms(sample)}


def calibrate(ffmpeg):
    sealed = read(NP_CAPTURE)
    rec = NP_CAPTURE.parent / sealed["capture"]["relative_path"]
    file_sha = digest(rec)
    if file_sha != sealed["capture"]["sha256"].lower():
        raise ValueError("NP A03 recording differs from its seal")
    capture, cap_sha = record_window(ffmpeg, rec, 699, 715)
    prior = read(NP / "A03_A0真声及缺声抽点.json")
    if cap_sha != prior["mixed_audio"]["mono_f32_sha256"]:
        raise ValueError("NP mixed audio differs from the reviewed window")
    samples = []
    for name, nominal, start, stop, uid in (
        ("HIY30001", 703.052250, 702.5, 704.0, 725221),
        ("HIY30002", 712.312250, 711.7, 713.0, 725223),
    ):
        reference = next(match for match in prior["original_voices_in_capture"] if match["use_id"] == uid)
        source, original = original_sound(ffmpeg, "data04300.arc", name, reference)
        item = locate(capture, 699, source, start, stop)
        if item["onset_s"] is None or abs(item["onset_s"] - nominal) > 0.002:
            raise ValueError(f"Calibration voice was not found at the original point: {name}: {item}")
        samples.append({**original, "use_id": uid, **item})
    wrong, wrong_proof = original_sound(ffmpeg, "data04300.arc", "HIY30003")
    negative = locate(capture, 699, wrong, 699, 714)
    missing = prior["missing_request"]
    no_request = locate(capture, 699, wrong, 710.25, 711.5)
    if negative["onset_s"] is not None or no_request["onset_s"] is not None:
        raise ValueError("Falsely identified unused NP voice")
    near, near_hash = record_window(ffmpeg, rec, 710.75, 711.25)
    if near_hash != missing["mixed_window"]["mono_f32_sha256"]:
        raise ValueError("NP missing-voice control window digest changed")
    music, music_proof = original_sound(ffmpeg, "data05100.arc", "bgm22A")
    scores = normalized_scores(music, near)
    phase = int(scores.argmax())
    selected = music[phase:phase + near.size]
    gain = np.dot(near, selected) / np.dot(selected, selected)
    residual = np.linalg.norm(near - gain * selected) / np.linalg.norm(near)
    if float(scores[phase]) <= 0.9:
        raise ValueError("NP missing-voice window lost the known BGM")
    return {"recording": str(rec), "recording_sha256": file_sha, "window_sha256": cap_sha,
            "positive_voices": samples, "unrelated_voice": {**wrong_proof, **negative},
            "missing_command": {"name": missing["name"], "use_id": missing["use_id"], "source_file_is_missing": True,
                                "status": "source asset unavailable, BGM present, residual unattributed",
                                "wrong_available_voice_control": no_request, "window_start_s": 710.75,
                                "music": {**music_proof, "correlation": round(float(scores[phase]), 6),
                                          "source_offset_s": round(phase / RATE, 6),
                                          "normalized_residual_rms": round(float(residual), 6)}}}


def source_audio(ffmpeg, contract, use):
    binding = contract["assets"][str(use)]
    row = contract["objects"][binding["parts"]["main"]]
    path = LIBRARY / row["r04_path"]
    if digest(path) != row["sha256"]:
        raise ValueError(f"r04 PCM source mismatch at use {use}")
    samples, _ = decode(ffmpeg, ["-i", str(path)])
    return samples, {"asset_key": binding["asset_key"], "canonical_id": binding["canonical_id"],
                     "path": str(path), "sha256": row["sha256"]}


def locate_music(capture, clock, source, lower, upper):
    early = locate(capture, clock, source[:4 * RATE], lower, upper, voice=False)
    if early["onset_s"] is not None:
        return {**early, "method": "early_source_templates"}
    # A voice can mask the start of the song. Locate later clean recording
    # windows in the same source stem, then derive the earlier time origin.
    full_match_span = min(source.size, 11 * RATE)
    matches = []
    for at in np.arange(lower, min(upper + 10, clock + capture.size / RATE - .45), .35):
        begin = round((at - clock) * RATE)
        if begin < 0:
            continue
        observed = capture[begin:begin + 7200]
        if observed.size != 7200 or rms(observed) < 1e-4 or observed.size > full_match_span:
            continue
        scores = normalized_scores(source[:full_match_span], observed)
        peak = int(scores.argmax())
        reference_start = at - peak / RATE
        if scores[peak] >= .70 and lower - .01 <= reference_start <= upper + .01:
            matches.append((at, float(scores[peak]), reference_start, peak / RATE))
    clusters = []
    for _, _, onset, _ in matches:
        aligned = [r for r in matches if abs(r[2] - onset) < PHASE_TOLERANCE_S]
        if len(aligned) > 1 and aligned[-1][0] - aligned[0][0] >= .35:
            clusters.append(aligned)
    if not clusters:
        return early
    best = max(clusters, key=lambda rows: (len(rows), sum(r[1] for r in rows)))
    return {"onset_s": round(float(np.median([r[2] for r in best])), 6), "best_unconfirmed": None,
            "method": "reverse_match_later_clean_mix_windows",
            "windows": [{"recording_window_s": round(at, 6), "correlation": round(score, 6),
                         "aligned_onset_s": round(onset, 6), "source_offset_s": round(s, 6)}
                        for at, score, onset, s in best]}


def read_track(ffmpeg, capture, start, contract, bounds):
    begin, end = bounds
    a, proof_a = source_audio(ffmpeg, contract, 4967)
    b, proof_b = source_audio(ffmpeg, contract, 4968)
    # Only the heads can locate an onset. Looking after the reference phase
    # would allow a B loop to match the same source at the wrong iteration.
    intro = locate_music(capture, start, a, begin, min(end, begin + 8))
    if intro["onset_s"] is None:
        return {"intro": {**proof_a, **intro}, "loops": [], "fade_samples": []}, []
    next_expected = intro["onset_s"] + a.size / RATE
    loops = []
    for index in range(10):
        lo, hi = max(begin, next_expected - .35), min(end, next_expected + .6)
        if lo >= hi:
            break
        matched = locate_music(capture, start, b, lo, hi)
        if matched["onset_s"] is None:
            break
        loops.append(matched)
        next_expected = matched["onset_s"] + b.size / RATE
    active_stems = [(intro["onset_s"], "53A", a)] + [(loop["onset_s"], "53B", b) for loop in loops]
    return {"intro": {**proof_a, **intro, "source_duration_s": a.size / RATE},
            "loop": {**proof_b, "source_duration_s": b.size / RATE},
            "loops": loops, "fade_samples": track_fade(capture, start, end, loops, b)}, active_stems


def track_fade(capture, start, end, loops, source):
    if not loops:
        return []
    onset = loops[-1]["onset_s"]
    out = []
    begin = max(onset, end - 12.0)
    for at in np.arange(begin, end + .6, .08):
        ref = fit_at(capture, start, source, at - onset, at, .12, .035)
        if ref is not None:
            out.append({k: ref[k] for k in ("recording_s", "source_s", "correlation", "gain")})
    return out


def summarize_bgm_fade(rows):
    # Gain measures the part of the mix explained by the correctly phased B
    # stem. Near silence the correlation guard prevents a noise peak from
    # being labeled continued music.
    steady = [r["gain"] for r in rows[:40] if r["correlation"] > .82 and r["gain"] > 0]
    if len(steady) < 8:
        return {"status": "no_stable_bgm_reference"}
    reference = float(np.median(steady))
    normalized = [(r["recording_s"], r["gain"] / reference if r["correlation"] > .5 else 0)
                  for r in rows]
    approach = [index for index, (_, level) in enumerate(normalized) if level > .82]
    if not approach:
        return {"status": "no_stable_bgm_reference"}
    last_steady = approach[-1]
    falling = [(at, level) for at, level in normalized[last_steady + 1:] if .12 <= level <= .82]
    if not falling:
        return {"status": "fade_slope_unresolved", "last_steady_sample_s": normalized[last_steady][0]}
    below = [at for at, level in normalized if at > falling[-1][0] and level < .12]
    return {"status": "falling_bgm_reference", "nominal_sample_gain": round(reference, 6),
            "last_sample_above_82_percent_s": normalized[last_steady][0],
            "first_sample_in_falling_band_s": falling[0][0],
            "last_sample_in_falling_band_s": falling[-1][0],
            "first_sample_below_12_percent_s": below[0] if below else None,
            "scope": "sampled thresholds, not exact native stop or EOF"}


def accurate_extent(capture, start, original, onset):
    seconds = original.size / RATE
    bins = []
    energies = [rms(original[i:i + 2400]) for i in range(0, original.size - 2400, 1280)]
    if not energies:
        return {"asset_duration_s": seconds, "active_windows": 0, "matched": [], "unmatched": []}
    energy = max(energies)
    for i, value in enumerate(energies):
        if value >= .09 * energy:
            offset = i * .08
            row = fit_at(capture, start, original, offset, onset + offset, .15)
            if row is not None:
                bins.append(row)
    confirmed = [row for row in bins if row["correlation"] >= VOICE_FLOOR and row["gain"] > 0]
    if not confirmed:
        return {"asset_duration_s": seconds, "last_confirmed_s": None,
                "expected_last_active_s": None, "active_windows": len(bins), "confirmed_windows": 0}
    last = confirmed[-1]
    return {"asset_duration_s": round(seconds, 6), "last_confirmed_s": round(last["recording_s"] + .15, 6),
            "expected_last_active_s": round(onset + bins[-1]["source_s"] + .15, 6),
            "active_windows": len(bins), "confirmed_windows": len(confirmed)}


def intersect(intervals, lo, hi):
    if lo >= hi:
        return []
    return [[max(lo, start), min(hi, end)] for start, end in intervals if end > lo and start < hi]


def classify(row, next_voice, actions, gaps):
    if row["onset_s"] is None:
        return "unidentified"
    extent = row["extent"]
    last = extent.get("last_confirmed_s")
    expected_end = extent.get("expected_last_active_s")
    if last is None or expected_end is None:
        return "heard_onset_tail_unverified"
    if next_voice is not None and last - next_voice["onset_s"] > 0.04:
        row["overlap_next_voice_s"] = round(last - next_voice["onset_s"], 4)
    gap = expected_end - last
    if gap <= .19:
        if missing := intersect(gaps, row["onset_s"], expected_end):
            row["uncaptured_voice_interval_s"] = missing
            return "heard_onset_and_tail_with_capture_gap"
        if extent["confirmed_windows"] >= .75 * extent["active_windows"]:
            return "heard_through_active_tail"
        return "heard_onset_and_tail_with_unresolved_intervals"
    if missing := intersect(gaps, last, expected_end):
        row["uncaptured_tail_interval_s"] = missing
        return "heard_prefix_uncaptured_tail"
    if (near := [a for a in actions if abs(a["at_s"] - last) < .26 and a.get("operation") == "advance"]):
        row["advance_near_end"] = near
        return "heard_prefix_ends_near_recorded_advance"
    return "heard_prefix_tail_unverified"


def scan_voices(ffmpeg, capture, start, contract, entry, gaps):
    mark = {row["id"]: row for row in entry.get("line_anchors", [])}
    confirmed = entry["chapter_start_s"] - .6
    results, missing_streak = [], 0
    rows = sorted(contract["lines"].items(), key=lambda row: int(row[0]))
    for seq, (pc, line) in enumerate(rows):
        shot = mark.get(line["id"])
        if shot is not None:
            confirmed = max(confirmed, shot["at_s"] - shot.get("lookback_s", 2))
        item = {"site": int(pc), "seq": seq + 1, "line_id": line["id"], "operand_pc": line["text_operand_pc"],
                "voice_use_id": line["voice_use_id"], "anchor": shot}
        if line["voice_use_id"] is None:
            results.append({**item, "status": "original_line_has_no_voice_request"})
            continue
        upcoming = [mark[r["id"]]["at_s"] for _, r in rows[seq + 1:] if r["id"] in mark]
        lo = max(start, confirmed + .015)
        hi = min(entry["chapter_end_s"] + .2, lo + 24 + 12 * missing_streak, *(t + .05 for t in upcoming))
        if shot is not None:
            hi = min(hi, shot["at_s"] + shot.get("lookahead_s", 1))
        source, proof = source_audio(ffmpeg, contract, line["voice_use_id"])
        match = (locate(capture, start, source, lo, hi) if lo < hi else
                 {"onset_s": None, "best_unconfirmed": None, "windows": []})
        result = {**item, **proof, **match, "search_s": [round(lo, 6), round(hi, 6)]}
        if missing := intersect(gaps, lo, hi):
            result["uncaptured_search_interval_s"] = missing
        results.append(result)
        if match["onset_s"] is None:
            missing_streak += 1
            continue
        confirmed = match["onset_s"]
        result["extent"] = accurate_extent(capture, start, source, confirmed)
        missing_streak = 0
    heard = [r for r in results if r.get("onset_s") is not None]
    next_for = {r["site"]: next_row for r, next_row in zip(heard, heard[1:])}
    for row in results:
        if row["voice_use_id"] is not None:
            row["status"] = classify(row, next_for.get(row["site"]), entry.get("input_actions", []), gaps)
    return results


def note_bgm_with_voice(lines, capture, start, stems):
    for line in lines:
        onset = line.get("onset_s")
        if onset is None:
            continue
        for match in line["windows"]:
            at = onset + match["source_offset_s"]
            candidates = [(phase, name, sound) for phase, name, sound in stems
                          if phase <= at < phase + sound.size / RATE - .16]
            if not candidates:
                continue
            phase, name, sound = candidates[-1]
            simultaneous = fit_at(capture, start, sound, at - phase, at)
            if simultaneous and simultaneous["correlation"] > .54 and simultaneous["gain"] > 0:
                line["bgm_present_in_voice_window"] = {"track": name, **simultaneous}
                break


def video_evidence(ffmpeg, path, begin, end, layout):
    filter_args = "fps=30"
    if layout:
        filter_args += ",crop=" + ":".join(map(str, layout))
    filter_args += ",scale=96:72"
    response = subprocess.run([str(ffmpeg), "-v", "error", "-nostdin", "-ss", str(begin), "-i", str(path),
                               "-t", str(end - begin), "-an", "-vf", filter_args,
                               "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"],
                              capture_output=True, check=True, timeout=30)
    if response.stderr or len(response.stdout) % (96 * 72 * 3):
        raise ValueError("Incomplete recording video decode")
    frames = np.frombuffer(response.stdout, dtype=np.uint8).reshape(-1, 72, 96, 3)
    if not len(frames):
        return {"frames": 0, "white_samples": []}
    target = frames[:, 6:-21, 6:-6]
    white = (target.min(axis=3) >= 242).mean(axis=(1, 2))
    luminance = target.mean(axis=(1, 2, 3))
    return {"frames": len(frames), "frame_duration_s": 1 / 30,
            "transformed_rgb_sha256": hashlib.sha256(response.stdout).hexdigest(),
            "white_samples": [{"at_s": round(begin + i / 30, 6), "near_white_fraction": round(float(w), 6),
                               "mean_luminance": round(float(y), 4)} for i, (w, y) in enumerate(zip(white, luminance))]}


def summarize_white(video, window):
    rows = [r for r in video["white_samples"] if window[0] <= r["at_s"] <= window[1]]
    settled = next((i for i in range(len(rows) - 2)
                    if all(r["near_white_fraction"] > .86 for r in rows[i:i + 3])), None)
    if settled is None:
        return {"status": "no_sustained_white_in_selected_stage_crop", "search_s": window}
    near = rows[max(0, settled - 54):settled + 1]
    before = [r["mean_luminance"] for r in near[:10]]
    baseline = float(np.median(before))
    ceiling = rows[settled]["mean_luminance"]
    gain = ceiling - baseline
    if gain < 20:
        return {"status": "white_visible_onset_unresolved", "first_sustained_white_s": rows[settled]["at_s"]}
    onset = next((r["at_s"] for i, r in enumerate(near[:-2])
                  if all(p["mean_luminance"] >= baseline + .10 * gain for p in near[i:i + 3])), None)
    return {"status": "white_fade_rise", "first_over_10_percent_rise_s": onset,
            "first_sustained_white_s": rows[settled]["at_s"], "search_s": window}


def fade_overlap(bgm, white):
    needed = (bgm.get("first_sample_in_falling_band_s"), bgm.get("last_sample_in_falling_band_s"),
              white.get("first_over_10_percent_rise_s"), white.get("first_sustained_white_s"))
    if any(value is None for value in needed):
        return {"confirmed_threshold_overlap_s": None}
    begin, end = max(needed[0], needed[2]), min(needed[1], needed[3])
    return {"threshold_overlap_window_s": [begin, end] if end > begin else None,
            "confirmed_threshold_overlap_s": round(max(0, end - begin), 6),
            "scope": "Only the overlap of detected threshold windows, not engine callback timing."}


def verify_media_segments(entry):
    segments = entry.get("segments")
    if segments is None:
        segments = [{**entry, "offset_s": 0.0}]
    checked = []
    for segment in segments:
        rec = Path(segment["path"])
        file_sha = digest(rec)
        if file_sha != segment["sha256"].lower():
            raise ValueError(f"Capture differs from its sealed digest: {rec}")
        start = segment["offset_s"]
        first, last = segment.get("use_local_s", [0, segment["duration_s"]])
        if not 0 <= first < last <= segment["duration_s"]:
            raise ValueError("Selected segment lies outside the sealed capture")
        if audio_path := segment.get("audio_path"):
            audio_sha = digest(Path(audio_path))
            if audio_sha != segment["audio_sha256"].lower():
                raise ValueError(f"Alternate sealed mix differs from its digest: {audio_path}")
        checked.append({**segment, "path": str(rec), "sha256": file_sha,
                        "begin_s": start + first, "end_s": start + last})
    for before, after in zip(checked, checked[1:]):
        if before["end_s"] > after["begin_s"] + 1e-6:
            raise ValueError("The selected part of each file must be unique on the time axis")
    return checked


def read_audio_segments(ffmpeg, segments, begin, end):
    samples = np.zeros(round((end - begin) * RATE), dtype=np.float64)
    parts, gaps = [], []
    cursor = 0
    for segment in segments:
        offset = segment["offset_s"]
        lo, hi = max(begin, segment["begin_s"]), min(end, segment["end_s"])
        if hi <= lo:
            continue
        audio_path = Path(segment.get("audio_path", segment["path"]))
        pcm, fingerprint = record_window(ffmpeg, audio_path, lo - offset, hi - offset)
        at = round((lo - begin) * RATE)
        count = min(pcm.size, samples.size - at, round((hi - lo) * RATE))
        if at > cursor:
            gaps.append([round(begin + cursor / RATE, 6), lo])
        samples[at:at + count] = pcm[:count]
        cursor = at + count
        parts.append({"path": str(audio_path), "global_begin_s": lo,
                      "global_end_s": round(begin + cursor / RATE, 6), "mono_f32_sha256": fingerprint})
    if cursor < samples.size:
        gaps.append([round(begin + cursor / RATE, 6), end])
    return samples, parts, gaps


def read_video_segments(ffmpeg, segments, begin, end):
    result = {"segments": [], "white_samples": []}
    for segment in segments:
        offset = segment["offset_s"]
        lo, hi = max(begin, segment["begin_s"]), min(end, segment["end_s"])
        if hi <= lo:
            continue
        data = video_evidence(ffmpeg, Path(segment["path"]), lo - offset, hi - offset,
                              segment.get("stage_crop_xywh_for_ffmpeg"))
        samples = data.pop("white_samples")
        for row in samples:
            row["at_s"] = round(row["at_s"] + offset, 6)
        result["segments"].append({"path": segment["path"], "interval_s": [lo, hi], **data})
        result["white_samples"].extend(samples)
    return result


def compare_overlapping_clock(ffmpeg, segments):
    probes = []
    for old, new in zip(segments, segments[1:]):
        old_origin, new_origin = old["offset_s"], new["offset_s"]
        lower = max(old_origin, new_origin)
        upper = min(old_origin + old["duration_s"], new_origin + new["duration_s"])
        if upper - lower < 3:
            continue
        windows = []
        for at in np.linspace(lower + .5, upper - 1.05, 4):
            new_sample, _ = record_window(ffmpeg, Path(new["path"]), at - new_origin, at - new_origin + .6)
            if rms(new_sample) < 1e-4:
                continue
            old_start = at - old_origin - .18
            old_mix, _ = record_window(ffmpeg, Path(old["path"]), old_start, old_start + .96)
            scores = normalized_scores(old_mix, new_sample)
            peak = int(scores.argmax())
            windows.append({"master_time_s": round(float(at), 6),
                            "new_vs_old_local_offset_correction_s": round(old_start + peak / RATE + old_origin - at, 6),
                            "correlation": round(float(scores[peak]), 6)})
        strong = [row["new_vs_old_local_offset_correction_s"] for row in windows if row["correlation"] > .80]
        probes.append({
            "old_path": old["path"], "new_path": new["path"], "file_overlap_master_s": [lower, upper],
            "probes": windows,
            "observed_relative_audio_offset_s": round(float(np.median(strong)), 6) if len(strong) >= 2 else None,
            "scope": "checks the declared clock mapping against concurrent waveform; does not fill gaps",
        })
    return probes


def compare_capture(ffmpeg, contract, entry):
    segments = verify_media_segments(entry)
    begin = max(0, entry["chapter_start_s"] - 3)
    ordinary_end = entry["chapter_end_s"]
    next_scene = entry.get("next_scene")
    final = min(segments[-1]["end_s"], max(ordinary_end + 5, next_scene["at_s"] + .2 if next_scene else 0))
    capture, parts, gaps = read_audio_segments(ffmpeg, segments, begin, final)
    lines = scan_voices(ffmpeg, capture, begin, contract, entry, gaps)
    music, stems = read_track(ffmpeg, capture, begin, contract,
                              (max(begin, entry["chapter_start_s"] - 2), ordinary_end))
    note_bgm_with_voice(lines, capture, begin, stems)
    tail = read_video_segments(ffmpeg, segments, max(begin, ordinary_end - 8), final)
    bgm_fade = summarize_bgm_fade(music["fade_samples"])
    white = summarize_white(tail, entry.get("white_search_s", [ordinary_end - 4, ordinary_end + .5]))
    return {"label": entry["label"], "sealed_recordings": segments,
            "scope": "sealed media and explicitly attributed input/line annotations",
            "analysis_audio": {"start_s": begin, "end_s": final, "rate": RATE,
                               "captured_intervals": parts, "uncaptured_intervals_s": gaps},
            "overlapping_recording_clock_check": compare_overlapping_clock(ffmpeg, segments),
            "status_counts": dict(Counter(r["status"] for r in lines)), "lines": lines,
            "bgm_53": music, "tail_video": tail, "bgm_fade": bgm_fade, "white_fade": white,
            "end_of_chapter_overlap": fade_overlap(bgm_fade, white), "next_scene": next_scene,
            "capture_basis": entry.get("capture_basis"), "comparison_conditions": entry.get("conditions")}


def joint_differences(original, godot):
    table = []
    for reference, candidate in zip(original["lines"], godot["lines"], strict=True):
        if (reference["site"], reference["voice_use_id"]) != (candidate["site"], candidate["voice_use_id"]):
            raise ValueError("Original and Godot match results use different chapter anchors")
        delta = None
        if reference.get("anchor") and candidate.get("anchor") and reference.get("onset_s") is not None \
                and candidate.get("onset_s") is not None:
            if reference["anchor"].get("kind") == candidate["anchor"].get("kind") == "line_first_visible":
                original_latency = reference["onset_s"] - reference["anchor"]["at_s"]
                godot_latency = candidate["onset_s"] - candidate["anchor"]["at_s"]
                delta = round(godot_latency - original_latency, 6)
        table.append({"line_id": reference["line_id"], "site": reference["site"],
                      "voice_use_id": reference["voice_use_id"],
                      "original_status": reference["status"], "godot_status": candidate["status"],
                      "original_onset_s": reference.get("onset_s"), "godot_onset_s": candidate.get("onset_s"),
                      "difference_from_matching_visual_anchor_s": delta})
    return table


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--captures", type=Path, help="Sealed recording descriptions. Omit to rerun NP calibration.")
    args = parser.parse_args()
    ffmpeg = find_tool("ffmpeg.exe")
    if args.captures is None:
        report = calibrate(ffmpeg)
    else:
        plan = read(args.captures)
        contract = read(CONTRACT)
        captures = [compare_capture(ffmpeg, contract, entry) for entry in plan["captures"]]
        report = {"contract_sha256": digest(CONTRACT), "capture_plan_sha256": digest(args.captures),
                  "captures": captures}
        if len(captures) == 2:
            report["original_to_godot_by_source_pc"] = joint_differences(*captures)
    write(args.output, report)


if __name__ == "__main__":
    main()
