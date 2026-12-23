"""Recover text presentation and native AUTO timing from the sealed original video."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from analyze_fullframe_audio import CAPTURE_DIR, HERE, RECORDING, SHA256, compare_audio


FPS = 30
START_S = 386
END_S = 881
BODY_RECT = "740:90:36:475"
HEIGHT, WIDTH = 45, 370


def measured_masks(ffmpeg):
    command = [ffmpeg, "-v", "error", "-nostdin", "-ss", str(START_S), "-i", str(RECORDING),
               "-t", str(END_S - START_S), "-an",
               "-vf", f"fps={FPS},crop={BODY_RECT},scale={WIDTH}:{HEIGHT}:flags=area,format=gray",
               "-pix_fmt", "gray", "-f", "rawvideo", "pipe:1"]
    counts, additions, removals, pixel_bytes = [], [], [], hashlib.sha256()
    previous = np.zeros((1, HEIGHT, WIDTH), dtype=bool)
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as decoder:
        while raw := decoder.stdout.read(60 * HEIGHT * WIDTH):
            if len(raw) % (HEIGHT * WIDTH):
                raise ValueError("Incomplete video sample")
            pixel_bytes.update(raw)
            frames = np.frombuffer(raw, dtype=np.uint8).reshape(-1, HEIGHT, WIDTH)
            board = frames >= 180
            led = np.concatenate((previous, board[:-1]), axis=0)
            counts.extend(board.sum(axis=(1, 2)).tolist())
            additions.extend((board & ~led).sum(axis=(1, 2)).tolist())
            removals.extend((led & ~board).sum(axis=(1, 2)).tolist())
            previous = board[-1:]
        errors = decoder.stderr.read()
        if decoder.wait() or errors:
            raise RuntimeError(errors.decode(errors="replace"))
    if len(counts) != (END_S - START_S) * FPS:
        raise ValueError("Capture sample length differs")
    return {"frames": len(counts), "gray_sha256": pixel_bytes.hexdigest(), "counts": counts,
            "additions": additions, "removals": removals}


def read_time(index):
    return round(START_S + index / FPS, 6)


def resets(sampled):
    counts, additions, removals = (sampled[key] for key in ("counts", "additions", "removals"))
    rows = []
    for i in range(1, len(counts)):
        long_reset = counts[i - 1] >= 12 and removals[i] >= max(8, counts[i - 1] * .41)
        punctuation_reset = counts[i - 1] >= 3 and counts[i] == 0 and removals[i] == counts[i - 1]
        if long_reset or punctuation_reset:
            rows.append({"frame": i, "at_s": read_time(i), "before_foreground": counts[i - 1],
                         "after_foreground": counts[i], "additions": additions[i], "removals": removals[i]})
    return rows


def frame_number(seconds):
    return round((seconds - START_S) * FPS)


def line_regions(sampled, observed):
    boundaries = resets(sampled)
    lines = observed["lines"]
    first_onset = lines[0]["onset_s"]
    first_i = frame_number(first_onset - .12)
    starts = [next(i for i in range(first_i, first_i + 12) if sampled["counts"][i] > 5)]
    for i, line in enumerate(lines[1:], 1):
        onset = line.get("onset_s")
        if onset is not None:
            nearby = [row for row in boundaries if onset - .13 <= row["at_s"] <= onset + .04]
            if not nearby:
                raise ValueError(f"missing visual reset around a confirmed original line {line['line_id']}")
            reset = max(nearby, key=lambda row: (row["removals"], -abs(row["at_s"] - onset)))
        else:
            lower = lines[i - 1]["onset_s"] + .7
            upper = lines[i + 1]["onset_s"] - .2 if i + 1 < len(lines) else 869.1
            nearby = [row for row in boundaries if lower <= row["at_s"] <= upper and row["before_foreground"] >= 70]
            reset, = nearby
        if reset["frame"] <= starts[-1]:
            raise ValueError("Original source captions do not map monotonically")
        starts.append(reset["frame"])

    # Ending contrast starts to fall before the +5700 UI hide terminal frame.
    # Stop the last caption plateau at the first pronounced mask loss.
    tail = next(row for row in boundaries if 870.75 <= row["at_s"] <= 871.1
                and row["after_foreground"] < .65 * row["before_foreground"])
    tail_reset = tail["frame"]
    if len(starts) != 52 or tail_reset <= starts[-1]:
        raise ValueError("Original chapter caption denominator drift")
    return list(zip(starts, starts[1:] + [tail_reset], strict=True))


def caption_frame(sampled, start, end, short=False):
    counts = sampled["counts"]
    visible = next(index for index in range(start, min(start + 35, end)) if counts[index] >= (1 if short else 3))
    target = float(np.median(counts[max(visible, end - 10):end - 1]))
    tolerance = max(1, target * .012)
    settled = next((index for index in range(visible, end - 4)
                    if counts[index] >= target - tolerance and
                    all(abs(counts[i] - target) <= tolerance for i in range(index, index + 4))), None)
    if settled is None:
        raise ValueError(f"Missing held text pattern in {read_time(visible)}–{read_time(end)}")
    return {"first_visible_glyph_s": read_time(visible), "first_settled_text_pattern_s": read_time(settled),
            "clear_or_fade_observed_s": read_time(end), "hold_after_settled_pattern_s": round((end - settled) / FPS, 6),
            "settled_text_mask_pixels": round(target, 2)}


def silent_bgm(ffmpeg, source, loop, row, phases):
    start = row["first_settled_text_pattern_s"] + .23
    end = min(start + .45, row["clear_or_fade_observed_s"] - .05)
    mix, capture_sha = compare_audio.record_window(ffmpeg, RECORDING, start, end)
    onset = max(phase for phase in phases if phase < start)
    source_at = round((start - onset) * compare_audio.RATE)
    search = round(.022 * compare_audio.RATE)
    excerpt = loop[source_at - search:source_at + mix.size + search]
    scores = compare_audio.normalized_scores(excerpt, mix)
    peak = int(scores.argmax())
    model = excerpt[peak:peak + mix.size]
    gain = np.dot(mix, model) / np.dot(model, model)
    return {"source_voice_requested": False, "capture_interval_s": [round(start, 6), round(end, 6)],
            "mono_f32_sha256": capture_sha, "bgm_source": source, "bgm_loop_starts_at_s": onset,
            "phase_match": round(float(scores[peak]), 6),
            "rms_fraction_after_aligned_bgm": round(float(np.linalg.norm(mix - gain * model) / np.linalg.norm(mix)), 6),
            "residual": "not attributed to a source"}


def ellipsis_frame(ffmpeg):
    raw = subprocess.check_output([ffmpeg, "-v", "error", "-nostdin", "-ss", "806.3", "-i", str(RECORDING),
                                   "-frames:v", "1", "-vf", "crop=320:100:4:425",
                                   "-f", "image2pipe", "-vcodec", "png", "pipe:1"], timeout=10)
    fingerprint = hashlib.sha256(raw).hexdigest()
    if fingerprint != "a6c5b15ec263fb2af771006137a56af1be0d63b6fcdfb29806d9b5507c963fa5":
        raise ValueError("Original ellipsis visual witness changed")
    return {"at_s": 806.3, "roi_xywh": [4, 425, 320, 100], "png_sha256": fingerprint,
            "observed": "鷹志の名札と省略点、句点"}


def next_statement(sampled):
    # The raw title card is bright in the caption crop. Start after the
    # observed hard return to black, then take the first growing text mask.
    start = next(i for i in range(frame_number(876.4), frame_number(877.0))
                 if sampled["counts"][i - 1] > 5000 and sampled["counts"][i] == 0)
    approach = next(i for i in range(frame_number(879.4), frame_number(879.9))
                    if sampled["counts"][i - 1] >= 75 and sampled["counts"][i] == 0)
    return {"scene": "s01_02a.sob", "id": "line-10", "original_h462_pc": 1012, "original_operand_pc": 1008,
            "black_frame_after_eye_catch_s": read_time(start), **caption_frame(sampled, start, approach)}


def prepare_timeline(ffmpeg, sampled, audio_path, audio):
    capture = audio["capture"]
    if capture["status_counts"] != {"heard_through_active_tail": 50, "original_line_has_no_voice_request": 2}:
        raise ValueError("The continuous recording did not resolve original voice identities")
    if capture["sealed_recordings"][0]["sha256"] != SHA256:
        raise ValueError("Audio and visual reports must use the same sealed recording")
    lines = []
    regions = line_regions(sampled, capture)
    contract = compare_audio.read(compare_audio.CONTRACT)
    loop, source = compare_audio.source_audio(ffmpeg, contract, 4968)
    phases = [phase["onset_s"] for phase in capture["bgm_53"]["loops"]]
    for audio_line, (start, end) in zip(capture["lines"], regions, strict=True):
        name = audio_line["line_id"]
        visual = caption_frame(sampled, start, end, short=name == "line-85")
        row = {"line": name, "source_call_pc": audio_line["site"], "source_operand_pc": audio_line["operand_pc"],
               "source_wait_pc": contract["lines"][str(audio_line["site"])]["wait_pc"],
               "r04_voice_use_id": audio_line["voice_use_id"],
               "caption_reset_s": read_time(start), **visual,
               "line_gate_context": "held before the sole AUTO activation" if not lines else "original AUTO",
               "advance_evidence": "next source line transition" if name != "line-115" else "caption fade starts"}
        if audio_line["voice_use_id"] is None:
            row["silent_source_line_mix_witness"] = silent_bgm(ffmpeg, source, loop, row, phases)
            if name == "line-85":
                row["observed_caption_frame"] = ellipsis_frame(ffmpeg)
        else:
            row["matched_voice_onset_s"] = audio_line["onset_s"]
            row["last_verified_active_voice_s"] = audio_line["extent"]["last_confirmed_s"]
            row["first_glyph_minus_voice_onset_s"] = round(visual["first_visible_glyph_s"] - audio_line["onset_s"], 6)
            if abs(row["first_glyph_minus_voice_onset_s"]) > .23:
                raise ValueError(f"Visual cue did not align to the original voice for {name}: {row}")
        lines.append(row)
    next_scene = next_statement(sampled)
    if next_scene["first_visible_glyph_s"] <= lines[-1]["clear_or_fade_observed_s"]:
        raise ValueError("Next scene presented before previous chapter cleared")
    a = capture["bgm_53"]["intro"]["onset_s"]
    fog = CAPTURE_DIR / "native-fog-period-r04.json"
    movie = CAPTURE_DIR / "op1-audio-fullframe-r04.json"
    return {
        "version": "ot-chapter01-native-auto-r01",
        "boundary": "Native full client, one fresh visit; PTS-based picture and mixed sound, no internal flag instrumentation.",
        "recording": str(RECORDING), "sha256": SHA256,
        "input_contract_sha256": audio["source_contract_sha256"],
        "audio_evidence": {"path": str(audio_path), "sha256": compare_audio.digest(audio_path)},
        "video_sampling": {"interval_s": [START_S, END_S], "fps": FPS, "roi_xywh": [36, 475, 740, 90],
                           "sample_size": [WIDTH, HEIGHT], "frame_count": sampled["frames"],
                           "roi_gray_u8_sha256": sampled["gray_sha256"]},
        "inputs": [{"t": 82.414, "label": "original title START"},
                   {"t": 432.005, "label": "sole original AUTO activation before the next scene"}],
        "lines": lines,
        "music": {"BGM53A_start_s": a, "BGM53B_loop_starts": phases,
                  "BGM53A_to_BGM53B_s": round(phases[0] - a, 6),
                  "BGM_white_overlap": capture["end_of_chapter_overlap"]},
        "parent_end": {"last_line_fade_observed_s": lines[-1]["clear_or_fade_observed_s"],
                       "white_rise": capture["white_fade"],
                       "eye_catch_display_window_s": [873, 876]},
        "next": next_scene,
        "other_same_recording_observations": {
            "op1_original_audio": {"path": str(movie), "sha256": compare_audio.digest(movie)},
            "fog_on_first_line": {"path": str(fog), "sha256": compare_audio.digest(fog)},
        },
        "program_auto_comparison": "pending corresponding first-line AUTO capture or original-reference timing receipt",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--audio", type=Path, default=HERE / "fullframe-original-audio.json")
    args = parser.parse_args()
    if compare_audio.digest(RECORDING) != SHA256:
        raise ValueError("Original sealed video does not match")
    out = args.output.resolve()
    if not out.is_relative_to(HERE):
        raise ValueError("Output must be inside this work package")
    ffmpeg = compare_audio.find_tool("ffmpeg.exe")
    sampled = measured_masks(ffmpeg)
    report = prepare_timeline(ffmpeg, sampled, args.audio.resolve(), compare_audio.read(args.audio))
    with out.open("x", encoding="utf-8", newline="\n") as file:
        json.dump(report, file, ensure_ascii=False, indent=2)
        file.write("\n")
    print(len(report["lines"]), sum(line["r04_voice_use_id"] is not None for line in report["lines"]))


if __name__ == "__main__":
    main()
