"""Reconcile all S01_02A sound starts and the five stop commands with the original recording."""
from pathlib import Path
import json
import runpy
import subprocess

import numpy as np


HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "教室原版音效对照-r03"
audio = runpy.run_path(str(PREVIOUS / "复核声起.py"))
RATE = audio["RATE"]


def extra_windows(mix, reference, caption, intervals, second_play=False):
    start = int(caption - 12)
    center = int(caption - start)
    clip = mix[start * RATE:(start + 24) * RATE]
    noise = np.r_[clip[(center - 3) * RATE:(center - 1) * RATE],
                  clip[(center + 2) * RATE:(center + 4) * RATE]]
    white_mix = audio["suppress_background"](clip, noise)
    white_source = audio["suppress_background"](reference, noise)
    rows = []
    for lo, hi in intervals:
        first, end = round(lo * RATE), round(hi * RATE)
        scores = audio["normalized_correlation"](white_mix, white_source[first:end])
        peaks = []
        for _ in range(2 if second_play else 1):
            peak = int(scores.argmax())
            peaks.append({"onset_sample": start * RATE + peak - first, "correlation": round(float(scores[peak]), 6)})
            scores[max(0, peak - RATE // 10):peak + RATE // 10 + 1] = -1
        rows.append({"source_start_sample": first, "samples": end - first,
                     "ranked_peaks": peaks, "next_score": round(float(scores.max()), 6)})
    return rows


def cluster(windows):
    samples = [w["onset_sample"] for w in windows]
    best = max(([w for w in windows if abs(w["onset_sample"] - s) <= RATE // 1000]
                for s in samples), key=lambda group: (len(group), sum(w["correlation"] for w in group)))
    assert len(best) >= 2
    return round(float(np.median([w["onset_sample"] for w in best])) / RATE, 6)


def frame(movie, seconds):
    args = ["ffmpeg", "-v", "error", "-ss", str(seconds), "-i", str(movie), "-frames:v", "1",
            "-vf", "scale=80:60,format=gray", "-f", "rawvideo", "pipe:1"]
    return np.frombuffer(subprocess.check_output(args), np.uint8).reshape(60, 80)


def main():
    old = PREVIOUS / "timeline.json"
    assert audio["digest"](old) == "f9cd72e5c5d1c1ed610eb38b6e6a58cf697c9e73f9c0b9d2c00085e804b401a9"
    ledger = json.loads(old.read_bytes())
    movie = audio["PROJECT"] / ledger["input"]["recording"]
    assert audio["digest"](movie) == ledger["input"]["recording_sha256"]
    mix = audio["decode"](movie, RATE, 1210).mean(axis=1)
    results = {}
    for event in ledger["events"]:
        pc = event["coordinate"]["value"]
        source = audio["LIBRARY"] / event["r05_object"]
        assert audio["digest"](source) == event["source_sha256"]
        reference = audio["decode"](source, RATE).mean(axis=1)
        caption = event["line_context"]["caption_time_s"]
        windows = audio["locate"](mix, reference, caption)
        row = {"original_pc": pc, "original_key": event["key"], "previous_onset_s": event["acoustic_onset_s"],
               "caption_search_center_s": caption, "broad_search_windows": windows}
        if pc in (2344, 2856):
            # Same effect requested twice before the same text. Rank both acoustic occurrences for each window.
            ranges = [(w["source_start_sample"] / RATE, (w["source_start_sample"] + w["samples"]) / RATE)
                      for w in windows]
            pairs = extra_windows(mix, reference, caption, ranges, second_play=True)
            occurrence = 0 if pc == 2344 else 1
            selected = [sorted(pair["ranked_peaks"], key=lambda x: x["onset_sample"])[occurrence] for pair in pairs]
            row["repeat_peaks"] = pairs
            assert min(w["correlation"] for w in selected) > .5
        elif pc == 21584:
            # The audible attack is much shorter than the decaying file.
            attack = extra_windows(mix, reference, caption, [(.012, .032), (.054, .078)])
            row["attack_windows"] = attack
            selected = [w["ranked_peaks"][0] for w in attack]
            assert min(w["correlation"] for w in selected) > .6
        else:
            selected = windows
        onset = cluster(selected)
        agreeing = [w for w in selected if abs(w["onset_sample"] / RATE - onset) <= .001]
        assert max(w["correlation"] for w in agreeing) > .55
        row["onset_s"] = onset
        results[str(pc)] = row
        event["acoustic_onset_s"] = onset
        event["acoustic_status"] = "matched_disjoint_original_windows_r04"
        event["acoustic_evidence"] = {"revision": "r04", "lookup": "revision_r04.observations." + str(pc)}
        duration = event["boundaries"]["source_payload_duration_s"]
        event["boundaries"]["nominal_source_end_s"] = round(onset + duration, 6)

    corrected = [int(k) for k,v in results.items() if abs(v["onset_s"] - v["previous_onset_s"]) > .01]
    assert corrected == [18904, 51256]
    fade = [{"sample_s": t, "max_luma_top_75_percent": int(frame(movie,t)[:45].max())}
            for t in (1192.267, 1192.3, 1192.4, 1192.467, 1192.5, 1192.533, 1192.567, 1192.633)]
    assert fade[2]["max_luma_top_75_percent"] > fade[4]["max_luma_top_75_percent"] > 0
    assert fade[5]["max_luma_top_75_percent"] == 0
    ledger["revision_r04"] = {"parent_sha256": audio["digest"](old), "observations": results,
        "large_timing_corrections_pc": corrected, "fade_out_samples": fade,
        "stop_order": {
            "13192": {"play_pc":12956, "supports_after_nominal_end":True, "witness":"line-298 is still revealing text between 226.200 and 226.460 s; H462 @13112 and its wait precede the stop"},
            "19296": {"play_pc":18904, "supports_after_nominal_end":None, "witness":"last characters of line-436 finish near the nominal sound end, 334.123 s; frame sampling alone does not settle their exact order"},
            "21984": {"play_pc":21584, "supports_after_nominal_end":True, "witness":"later dialogue lines appear after 380.707 s; line-499, reached before stop, is visible at 388.4 s"},
            "46208": {"play_pc":45724, "supports_after_nominal_end":True, "witness":"line-1054, reached before stop, is revealing text at 1111.8 s, after the nominal end of 1110.982 s"},
            "52120": {"play_pc":51856, "supports_after_nominal_end":True, "witness":"1,200 ms fade is still running at 1192.400 s after the nominal sound end at 1192.283 s; picture.wait @52012 precedes stop"}},
        "interpretation":"The stop-order findings compare a nominal full-file duration to later visible source actions. The exact wall time of each Stop and the last audible sample in the mix remain unknown.",
        "state":"self_checked_pending_independent_review"}
    return ledger


if __name__ == "__main__":
    print(json.dumps(main(), ensure_ascii=False, indent=2))
