"""Freeze a comparison of matching OT events and preserve one-sided evidence."""

from collections import Counter
from itertools import pairwise
from pathlib import Path
import hashlib
import json
import statistics
import sys

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "Galgame.md").is_file())
CANDIDATE = ROOT / "临时/Godot-build16-r04-素材接入-r01/chapter/auto-comparison/natural-r01"
MOVIES = CANDIDATE.parents[1] / "formal_data/presentation-movies.json"
NATIVE = HERE.with_name("OT首章完整原窗口AUTO-r01")
STARTUP = (Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114/sol-3124-ot-startup")
           / "original-startup-behavior-index-r01.json")
PINNED = {
    CANDIDATE / "receipt.json": "692eae89d7e6009b5d665ce4d4f27dc17049fbb75584376420c320dbdd93f6e2",
    CANDIDATE / "comparison.json": "dcc2efe80c10b476e829fd6ea3a52ae677b6dc4f15fe85361682a044504de685",
    CANDIDATE / "run.json": "c9f17be75ad40346a2ed33b9197d7b8565a341cdddb0724a695f00b62ecc3b20",
    MOVIES: "7ea4b548fca4ebcf65bd20fac210405a217033520d9fc9cfda912869dab25297",
    CANDIDATE / "inputs.json": "ca5876fe8121b75384dc3130da0d173db5a15517c8849335b913b45dd4356eab",
    NATIVE / "fullframe-auto-timeline.json": "f740e6fba3c25ea48d7dadf0d972da1a98c451f55478bc9052bd82ff9b78bf69",
    NATIVE / "fullframe-original-audio.json": "382a212ab37215b7fb2c31f65598678ea5b55b70f8084ced0adb97a290a1dad6",
    STARTUP: "53a7e8bf7921855c65bdbbbccd16b3fa331be059f6406425b1443329169e9c27",
}


def read(path, expected=None):
    data = path.read_bytes()
    if expected is not None and hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Input drifted: {path}")
    return json.loads(data)


def ms(seconds):
    return round(seconds * 1000, 3) if seconds is not None else None


def f(value):
    return round(value, 3)


def action(report, scene, pc, event):
    return next(x for x in report["actions"] if (x["scene"], x["pc"], x["event"]) == (scene, pc, event))


def opening(native, prog, index, grid, movies):
    native_start = ms(native["inputs"][0]["t"])
    native_glyph = ms(native["lines"][0]["first_visible_glyph_s"])
    title_down, title_release, _ = (item["ms"] for item in prog["inputs"])
    h0 = "s00_00.sob"
    h0_enter = action(prog, h0, 668, "dispatch")["ms"]
    h0_return = action(prog, h0, 668, "receipt")
    film_enter = action(prog, h0, 756, "dispatch")["ms"]
    film_return = action(prog, h0, 756, "receipt")
    for reply in (h0_return, film_return):
        if not (reply["did_start"] and reply["status"] == "ended" and reply["cancel_input"] == ""):
            raise ValueError("Non-natural opening route")
    host_glyph = prog["auto_observations"][0]["first_glyph_ms"]
    op1 = native["other_same_recording_observations"]["op1_original_audio"]
    audio = read(Path(op1["path"]), op1["sha256"])
    estimates = {row["recording_zero_estimate_s"] for row in audio["results"]}
    native_film = ms(estimates.pop())
    if estimates:
        raise ValueError("Independent OP1 windows diverged")
    duration = ms(audio["source_audio_decoded_seconds"])
    movie = next(row for row in movies["movies"] if row["contract_id"] == "ot.op1")
    if (movie["sha256"] != prog["movie"]["sha256"]
            or movie["subtitle_carriage"] != "approved_mp4_raster_byte_identical"):
        raise ValueError("Candidate OP1 does not use the approved film")

    original_calls = index["op_animation_subtitle_and_voice_calls"]
    if [x["source_call"] for x in original_calls] != [x["op_call_pc"] for x in grid["rows"]]:
        raise ValueError("Opening grid does not contain the 40 original anchors")
    sound_grid = [x for x in grid["rows"] if "voice" in x]
    if len(sound_grid) != 36 or any(x["evidence"]["onset_s"] is None for x in sound_grid):
        raise ValueError("Incomplete opening voice identification")
    if any(prev["evidence"]["onset_s"] >= now["evidence"]["onset_s"] for prev, now in pairwise(sound_grid)):
        raise ValueError("Source voices are out of order")
    first_voice, last_voice = sound_grid[0], sound_grid[-1]
    first_onset, last_onset = (ms(x["evidence"]["onset_s"]) for x in (first_voice, last_voice))
    markers = {
        5632: [5240, 5268, 5308, 5500, 5572],
        6960: [5940, 5972, 6024, 6128, 6636, 6828, 6900],
        8776: [7784, 7820, 7872, 7976, 8420, 8520, 8628, 8716],
        10648: [9920, 9956, 10008, 10156, 10248, 10348, 10412, 10600],
        11620: [11312, 11348, 11400, 11548],
        12808: [12284, 12320, 12372, 12520, 12736],
        14336: [13312, 13348, 13400, 13504, 14012, 14204, 14276],
        14776: [14644],
        15068: [14924],
        16288: [15216, 15248, 15300, 15404, 15864, 16156, 16228],
        17040: [16484, 16520, 16572, 16620, 16680, 16720, 16780, 16824, 16912, 17040],
    }
    available = {x["pc"] for x in index["module_instruction_rows"]["op"]}
    if any(pc not in available for group in markers.values() for pc in group):
        raise ValueError("Missing original instruction anchor in timing map")
    spans = []
    previous_onset, previous_plan = native_start, 0
    for x in sound_grid:
        current_pc = x["op_call_pc"]
        onset = ms(x["evidence"]["onset_s"])
        planned = x["planned_time_from_first_cue_ms"]
        spans.append({
            "from_original_anchor": spans[-1]["to_op_call_pc"] if spans else "title_START",
            "to_op_call_pc": current_pc, "native_anchored_sound_ms": onset,
            "native_interval_ms": f(onset - previous_onset), "candidate_authored_interval_ms": planned - previous_plan,
            "native_minus_authored_ms": f(onset - previous_onset - (planned - previous_plan)),
            "original_intervening_pcs_for_followup": markers.get(current_pc, []),
        })
        previous_onset, previous_plan = onset, planned
    spans.append({
        "from_original_anchor": last_voice["op_call_pc"], "to_original_anchor": "S00_00+756 OP1 acoustic zero",
        "native_anchored_sound_ms": native_film, "native_interval_ms": f(native_film - last_onset),
        "candidate_authored_interval_ms": last_voice["planned_hold_ms"],
        "native_minus_authored_ms": f(native_film - last_onset - last_voice["planned_hold_ms"]),
        "original_intervening_pcs_for_followup": markers[17040],
    })
    return {
        "native": {"title_START_ms": native_start, "first_OP_voice_ms": first_onset, "last_OP_voice_ms": last_onset,
                   "op1_acoustic_zero_ms": native_film, "op1_raw_audio_duration_ms": duration,
                   "op1_implied_audio_endpoint_ms": f(native_film + duration), "first_visible_glyph_ms": native_glyph,
                   "op1_corr_min": min(x["normalized_match"] for x in audio["results"]),
                   "op1_corr_max": max(x["normalized_match"] for x in audio["results"])},
        "host": {"title_press_ms": title_down, "title_release_ms": title_release,
                 "op_script_dispatch_ms": h0_enter, "op_script_return_ms": h0_return["ms"],
                 "op_script_authored_caption_holds_ms": grid["authored_wait_total_ms"],
                 "op1_dispatch_ms": film_enter, "op1_return_ms": film_return["ms"],
                 "op1_exact_candidate_sha256": movie["sha256"], "first_label_glyph_ms": host_glyph,
                 "op1_file_duration_ms": ms(movie["duration_seconds"]),
                 "op_script_did_end_without_cancel": True, "op1_did_end_without_cancel": True},
        "native_minus_host_ms": {
            "raw_first_glyph": f(native_glyph - host_glyph),
            "title_clock_offset_release": native_start - title_release,
            "title_to_first_glyph": f((native_glyph - native_start) - (host_glyph - title_release)),
            "title_to_first_glyph_if_host_press_basis": f((native_glyph - native_start) - (host_glyph - title_down)),
            "title_to_op1_acoustic_zero_native_vs_dispatch_host": f((native_film - native_start) - (film_enter - title_release)),
            "op1_zero_native_vs_dispatch_host_to_first_glyph": f((native_glyph - native_film) - (host_glyph - film_enter)),
        },
        "scope": ("Source OP voice times are waveform estimates, not caption onsets or native subroutine timestamps. "
                  "Intervals are compared to the candidate authored waits. Actual candidate per-caption timing and "
                  "output-device audio are not sampled in this run. OP1 dispatch is not an acoustic-zero witness."),
        "source_op_sound_vs_authored_caption_spans": spans,
    }


def lane(original, host, voice):
    use_id = original["r04_voice_use_id"]
    if use_id != host["voice_use_id"] or use_id != voice["voice_use_id"]:
        raise ValueError(f"Unmatched voice use at {original['line']}")
    if use_id is None:
        if voice["status"] != "original_line_has_no_voice_request" or host.get("voice_first_busy_ms") is not None:
            raise ValueError(f"Unexpected voice at {original['line']}")
        return {"original_request": None, "native_mixed_onset_ms": None, "host_first_busy_ms": None,
                "host_first_idle_sample_ms": host["voice_first_idle_ms"], "host_output_device_onset_ms": None}
    asset = host["voice_playback"]
    if voice["sha256"] != asset["sha256"] or not asset["playing"] or voice["status"] != "heard_through_active_tail":
        raise ValueError(f"Voice evidence drifted at {original['line']}")
    return {"original_request": use_id, "r04_sha256": asset["sha256"], "source_asset": voice["asset_key"],
            "source_duration_ms": ms(voice["extent"]["asset_duration_s"]),
            "native_mixed_onset_ms": ms(voice["onset_s"]),
            "native_last_verified_active_sample_ms": ms(voice["extent"]["last_confirmed_s"]),
            "host_first_busy_ms": host["voice_first_busy_ms"], "host_first_idle_sample_ms": host["voice_first_idle_ms"],
            "host_stream_playing": asset["playing"], "host_output_device_onset_ms": None}


def comparison_lines(native, prog, mixed):
    native_a = ms(native["inputs"][1]["t"])
    host_a = prog["auto_protocol"]["a_dispatch_ms"]
    original, host, original_audio = native["lines"], prog["auto_observations"], mixed["lines"]
    if not len(original) == len(host) == len(original_audio) == 52:
        raise ValueError("Incomplete chapter receipt")
    rows = []
    for i, (a, b, voice) in enumerate(zip(original, host, original_audio, strict=True)):
        anchors = a["line"], a["source_operand_pc"], a["source_call_pc"], a["source_wait_pc"]
        if (anchors != (b["id"], b["operand_pc"], b["submit_pc"], b["wait_pc"])
                or anchors[:3] != (voice["line_id"], voice["operand_pc"], voice["site"])):
            raise ValueError(f"Wrong chapter anchor: {anchors}")
        if b["accepted_by"] != "auto" or b["voice_busy_at_accepted"]:
            raise ValueError(f"Unexpected host action at {anchors}")
        af, ast, ac = (ms(a[k]) for k in ("first_visible_glyph_s", "first_settled_text_pattern_s",
                                         "clear_or_fade_observed_s"))
        bf, bst, wait, idle, accepted = (b[k] for k in ("first_glyph_ms", "full_text_ms", "wait_phase_ms",
                                                       "voice_first_idle_ms", "accepted_phase_ms"))
        # Before the sole A activation the displayed line is deliberately held.
        timer_target = max(host_a, wait) + 1000
        earliest = max(timer_target, idle)
        gate = "A_and_1000ms" if i == 0 else ("voice_idle_sample" if idle > timer_target else "1000ms")
        audio = lane(a, b, voice)
        if audio["original_request"] is not None:
            duration = audio["source_duration_ms"]
            source_end = audio["native_mixed_onset_ms"] + duration
            audio["original_visible_clear_minus_aligned_asset_endpoint_ms"] = f(ac - source_end)
            audio["host_busy_to_idle_sample_minus_asset_duration_ms"] = f(idle - audio["host_first_busy_ms"] - duration)
        edge = None
        if i + 1 < len(original):
            next_a = ms(original[i + 1]["first_visible_glyph_s"])
            next_b = host[i + 1]["first_glyph_ms"]
            reveal_diff = f((bst - bf) - (ast - af))
            stable_tail_diff = f((next_b - bst) - (next_a - ast))
            gap = f((next_b - bf) - (next_a - af))
            if abs(reveal_diff + stable_tail_diff - gap) > 0.002:
                raise ValueError(f"Inconsistent interval decomposition at {anchors}")
            if i == 0:
                detail = "first_line_manually_held_before_A"
            elif next_b - accepted > 80:
                detail = "host_post_acceptance_observation_gap"
            elif abs(gap) <= 100 and reveal_diff * stable_tail_diff < 0 and abs(reveal_diff) > 100:
                detail = "opposing_reveal_and_post_stable_components"
            elif abs(gap) <= 70:
                detail = "bounded_net_difference"
            elif abs(reveal_diff) > abs(stable_tail_diff):
                detail = "reveal_interval_is_larger_observed_component"
            else:
                detail = "post_stable_interval_is_larger_observed_component"
            edge = {"next_line": original[i+1]["line"], "native_first_to_next_first_ms": f(next_a - af),
                    "host_first_to_next_first_ms": next_b - bf, "host_minus_native_first_to_next_first_ms": gap,
                    "host_minus_native_reveal_ms": reveal_diff, "host_minus_native_post_stable_to_next_first_ms": stable_tail_diff,
                    "native_clear_to_next_first_ms": f(next_a - ac), "host_accept_sample_to_next_label_first_ms": next_b - accepted,
                    "largest_observed_contribution": detail}
        rows.append({
            "id": anchors[0], "source_pc": {"operand": anchors[1], "h462": anchors[2], "wait": anchors[3]},
            "original": {"actual_h462_submit_ms": None, "actual_h762_or_auto_accept_ms": None,
                         "visible_glyph_ms": af, "stable_text_pattern_ms": ast, "clear_or_fade_ms": ac},
            "candidate": {"actual_h462_submit_ms": None, "first_line_state_sample_ms": b["line_observed_ms"],
                          "label_first_visible_character_ms": bf, "label_fully_revealed_ms": bst,
                          "displayed_character_count": b["visible_characters_total"],
                          "wait_state_first_sample_ms": wait, "acceptance_first_sample_ms": accepted,
                          "waited_s_at_acceptance": b["waited_s_at_accepted"], "voice_busy_at_acceptance": False,
                          "gate_basis": gate, "full_label_to_wait_sample_ms": wait - bst,
                          "acceptance_sample_minus_estimated_latest_gate_ms": accepted - earliest},
            "audio": audio,
            "host_minus_native_first_glyph_after_A_ms": f((bf - host_a) - (af - native_a)),
            "host_minus_native_label_full_vs_stable_after_A_ms": f((bst - host_a) - (ast - native_a)),
            "outgoing_same_chapter": edge,
        })
    return rows


def stats(values):
    return {"n": len(values), "min": min(values), "median": f(statistics.median(values)), "max": max(values)}


def build():
    pinned = {path: read(path, digest) for path, digest in PINNED.items()}
    source = pinned[NATIVE / "fullframe-auto-timeline.json"]
    mixed = pinned[NATIVE / "fullframe-original-audio.json"]["capture"]
    host = pinned[CANDIDATE / "receipt.json"]
    inputs = pinned[CANDIDATE / "inputs.json"]
    check_id = inputs["fixed"]["pins"]["loaded_contract"]
    if len(host["inputs"]) != 3 or host["inputs"][2]["input"] != "single AUTO A press/release":
        raise ValueError("Candidate input protocol changed")
    if not host["ok"] or host["media_issues"] or source["input_contract_sha256"] != check_id:
        raise ValueError("Candidate receipt failed or source anchor contract differs")
    if host["environment"]["display"] != "headless" or host["environment"]["audio"] != "Dummy":
        raise ValueError("Candidate receipt boundary changed")

    grid_path = HERE / "opening-native-voice-grid.json"
    grid = read(grid_path)
    if grid["original_recording_sha256"] != source["sha256"] or grid["candidate_service_sha256"] != inputs["fixed"]["pins"]["services"]:
        raise ValueError("Opening voice evidence belongs to a different run")
    rows = comparison_lines(source, host, mixed)
    edges = [x["outgoing_same_chapter"] for x in rows[1:-1]]
    tail_pcs = {"s01_01a.sob": (5700, 5796, 5828, 5868, 5900, 5940, 5972), "s01_02a.sob": (964,)}
    tail = {scene: {str(pc): {event: action(host, scene, pc, event)["ms"] for event in ("dispatch", "receipt")}
                    for pc in pcs} for scene, pcs in tail_pcs.items()}
    after = host["next_line"]
    if (after["scene"], after["step"], after["original_h462_pc"]) != ("s01_02a.sob", "line-10", 1012):
        raise ValueError("Candidate reached a different successor")
    input_files = {path.as_posix(): digest for path, digest in PINNED.items()}
    input_files[grid_path.as_posix()] = hashlib.sha256(grid_path.read_bytes()).hexdigest()
    return {
        "schema": "ot-chapter01-bilateral-auto-r01",
        "scope": ("Original full-client picture and recorded mix, one clean uninterrupted natural run. Godot real "
                  "player scene headless with Dummy, live Label and player state plus scoped internal mix checks. "
                  "These clocks do not share a wall origin. No output-device onset or photographed candidate pixels."),
        "inputs": input_files,
        "original_recording_sha256": source["sha256"],
        "candidate_contract_sha256": check_id,
        "candidate_service_sha256": inputs["fixed"]["pins"]["services"],
        "startup": opening(source, host, pinned[STARTUP], grid, pinned[MOVIES]),
        "chapter": {"original_A_input_ms": ms(source["inputs"][1]["t"]),
                    "candidate_A_key_ms": host["auto_protocol"]["a_dispatch_ms"],
                    "candidate_A_active_first_sample_ms": host["auto_protocol"]["auto_active_first_sample_ms"],
                    "candidate_max_sample_gap_ms_anywhere": host["auto_protocol"]["max_sample_gap_ms"]},
        "statistics": {
            "ordinary_interline_attributions": dict(Counter(x["largest_observed_contribution"] for x in edges)),
            "source_confirmed_voice_requests": sum(x["audio"]["original_request"] is not None for x in rows),
            "candidate_gates": dict(Counter(x["candidate"]["gate_basis"] for x in rows)),
            "ordinary_interline_host_minus_native_ms": stats([x["host_minus_native_first_to_next_first_ms"] for x in edges]),
            "ordinary_interline_absolute_delta_le_100ms": sum(abs(x["host_minus_native_first_to_next_first_ms"]) <= 100 for x in edges),
            "ordinary_interline_absolute_delta_le_150ms": sum(abs(x["host_minus_native_first_to_next_first_ms"]) <= 150 for x in edges),
            "all_52_reveal_host_minus_original_stable_ms": stats([
                f((row["candidate"]["label_fully_revealed_ms"] - row["candidate"]["label_first_visible_character_ms"])
                  - (row["original"]["stable_text_pattern_ms"] - row["original"]["visible_glyph_ms"])) for row in rows]),
            "timing_proxy_scope": ("Asset-end proxies use known duration, not the original voice-idle callback. "
                                   "Dummy busy-to-idle includes sample timing and audio buffer behavior."),
            "ordinary_candidate_accept_to_next_first_ms": stats([x["host_accept_sample_to_next_label_first_ms"] for x in edges]),
            "ordinary_native_clear_to_next_first_ms": stats([x["native_clear_to_next_first_ms"] for x in edges]),
        },
        "original_end_observations": {"parent_end": source["parent_end"], "original_BGM": source["music"], "next": source["next"]},
        "candidate_end_observations": {"action_wall_times_ms": tail,
                                       "body_exit_trace_original_pc": host["tail_frame"]["trace"][-12:],
                                       "eye_catch_first_layer_sample_ms": host["card_samples"][0]["ms"],
                                       "next_scene_admission": after, "next_label_first_glyph_ms": None,
                                       "eye_catch_black_committed": action(host, "s01_02a.sob", 964, "receipt")["black_committed"]},
        "rows": rows,
    }


def markdown(report):
    review = [
        "# 52 句 AUTO 双边时标", "",
        "所有时间单位为秒。原版列按原录像 PTS，候选列按 Godot runner 单调时钟。差值均为候选减原版。每行的句距是本行首字到下一原句首字的间隔。候选是 Label 状态，原版是完整客户区像素。两种稳定证据和声轨证据见 README。", "",
        "| 原句／H462 | 原首字 | 原稳定 | 原混音声起 | 候选入句样本 | 候选字符初显 | 候选 Label 完整 | 候选槽忙始见 | 候选 AUTO 受理 | A 后首字差 | 句距差 | 展字分量 | 稳定后分量 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    def cell(value):
        return "—" if value is None else f"{value / 1000:.3f}"

    for row in report["rows"]:
        a, b, v = row["original"], row["candidate"], row["audio"]
        diff = row["outgoing_same_chapter"] or {}
        fields = [a["visible_glyph_ms"], a["stable_text_pattern_ms"], v["native_mixed_onset_ms"],
                  b["first_line_state_sample_ms"], b["label_first_visible_character_ms"],
                  b["label_fully_revealed_ms"], v["host_first_busy_ms"], b["acceptance_first_sample_ms"],
                  row["host_minus_native_first_glyph_after_A_ms"], diff.get("host_minus_native_first_to_next_first_ms"),
                  diff.get("host_minus_native_reveal_ms"), diff.get("host_minus_native_post_stable_to_next_first_ms")]
        review.append(f"| {row['id']} / +{row['source_pc']['h462']} | " + " | ".join(map(cell, fields)) + " |")
    return "\n".join(review) + "\n"


def main():
    report = build()
    text = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    for filename, content in {"bilateral-auto.json": text, "52句双边时标.md": markdown(report)}.items():
        path = HERE / filename
        if "--verify" in sys.argv:
            if path.read_bytes() != content.encode("utf-8"):
                raise ValueError(f"Rebuilt output differs: {path}")
        else:
            with path.open("x", encoding="utf-8", newline="\n") as file:
                file.write(content)
    print(json.dumps(report["statistics"], ensure_ascii=True))


if __name__ == "__main__":
    main()

