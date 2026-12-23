"""Match original OT dialogue coordinates to existing native recording frames and voice."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import file_digest, sha256
import json
from os.path import relpath
from pathlib import Path
import runpy
import sqlite3
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = next(path for path in HERE.parents if (path / "Galgame.md").is_file())
FORMAL = HERE.parents[2]
OT = FORMAL / "逐场演出/OT"
SOURCE = ROOT / "工程/我们没有翅膀/解包/SCRIPT"
ASSETS = FORMAL.parents[1] / "游戏资源库/五源定稿候选/r05"
PARSER = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114/sol-3145-ot-text-control-language/scan_controls.py")
PARSER_SHA = "12db75d290c5fb3e38aed2792d41186ae4e1140d5a4beaf24236e8e35564589a"
AUDIO_RATE = 8000


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(path):
    with path.open("rb") as file:
        return file_digest(file, "sha256").hexdigest()


def pin(path):
    try:
        label = path.relative_to(ROOT).as_posix()
    except ValueError:
        label = path.as_posix()
    return {"path": label, "sha256": digest(path)}


def read_source(scene, parser):
    local = OT / f"全篇-r02/机器/{scene}.json"
    atlas = OT / f"各场/{scene}.json"
    sob_path = SOURCE / (scene + ".sob")
    sob_bytes = sob_path.read_bytes()
    assert read_json(atlas)["source_sha256"] == sha256(sob_bytes).hexdigest()
    original = parser["parse_container"](sob_bytes)
    evidence = read_json(local)
    rows = evidence["original_dialogue_submissions"]
    assert {row["h462_pc"] for row in rows} == {
        call["pc"] for call in read_json(atlas)["calls"] if call["function"] == "H462"
    }
    for row in rows:
        start = original["header"] + row["record_pc"]
        end = sob_bytes.index(b"\0", start + 3)
        raw = sob_bytes[start:end]
        assert sha256(raw).hexdigest() == row["raw_record_sha256_excluding_NUL"]
        row["glyphs"] = "".join(
            b.decode("cp932") for _, b in parser["record_parts"](raw)["glyphs"]
        )
        row["scene"] = scene
    return rows, [pin(local), pin(atlas), pin(sob_path)]


def font_image(glyphs, font, step=22, x=0, y=0, width=264, height=24):
    picture = Image.new("L", (width, height))
    draw = ImageDraw.Draw(picture)
    pos = x
    for char in glyphs:
        if pos >= width:
            break
        draw.text((pos, y), char, fill=255, font=font)
        pos += step // 2 if ord(char) < 128 else step
    return np.asarray(picture)


def frame_at(file, t):
    output = subprocess.check_output([
        "ffmpeg", "-nostdin", "-v", "error", "-ss", str(t), "-i", str(file),
        "-frames:v", "1", "-pix_fmt", "gray", "-f", "rawvideo", "pipe:1",
    ])
    return np.frombuffer(output, np.uint8).reshape(600, 800)


def glyph_pixels(image):
    center = image[1:-1, 1:-1]
    floor = np.minimum.reduce([image[:-2, 1:-1], image[2:, 1:-1],
                               image[1:-1, :-2], image[1:-1, 2:]])
    return (center >= 146) & (center.astype(np.int16) - floor.astype(np.int16) >= 31)


def occupancy(image):
    height, width = image.shape
    return image.reshape(height // 2, 2, width // 2, 2).mean(axis=(1, 3), dtype=np.float32)


def calibration(profile):
    assert digest(PARSER) == PARSER_SHA
    parser = runpy.run_path(str(PARSER))
    rows = {}
    for scene in sorted({point["scene"] for point in profile["visual_fixed"]}):
        current, _ = read_source(scene, parser)
        rows.update({(scene, row["line_id"]): row for row in current})
    clips = {rec["id"]: ROOT / rec["path"] for rec in profile["recordings"]}
    fixed = []
    for mark in profile["visual_fixed"]:
        scene, line, rec, when = (mark[key] for key in ("scene", "line", "recording", "t"))
        frame = frame_at(clips[rec], when)
        fixed.append((rows[(scene, line)]["glyphs"][:12], frame))
    fonts = [(name, size) for name in ("msgothic.ttc", "YuGothM.ttc") for size in (21, 22, 23, 24)]
    rankings = []
    for name, size in fonts:
        font = ImageFont.truetype(f"C:/Windows/Fonts/{name}", size)
        for step in (21, 22, 23):
            templates = [occupancy((font_image(g, font, step=step, y=-2) >= 120)).ravel()
                         for g, _ in fixed]
            for left in range(28, 36):
                for top in range(476, 484):
                    observed = [occupancy(glyph_pixels(im[top-1:top+25, left-1:left+265])).ravel()
                                for _, im in fixed]
                    scores = [float(a @ b / max(1, np.linalg.norm(a) * np.linalg.norm(b)))
                              for a, b in zip(templates, observed, strict=True)]
                    rankings.append((round(float(np.median(scores)), 4), name, size, step, left, top,
                                     [round(s, 3) for s in scores]))
    print(json.dumps(sorted(rankings, reverse=True)[:10], ensure_ascii=False))


FPS = 10
ROI_LEFT, ROI_TOP = 31, 480
ROI_WIDTH, ROI_HEIGHT = 264, 24
FONT = Path("C:/Windows/Fonts/msgothic.ttc")


def clip_frames(file, start, end):
    width, height = ROI_WIDTH + 2, ROI_HEIGHT + 2
    commands = [
        "ffmpeg", "-nostdin", "-v", "error", "-ss", str(start), "-i", str(file),
        "-t", str(end - start), "-vf",
        f"fps=fps={FPS}:start_time=0,crop={width}:{height}:{ROI_LEFT - 1}:{ROI_TOP - 1},format=gray",
        "-f", "rawvideo", "pipe:1",
    ]
    columns = np.empty((round((end - start) * FPS) + 1, ROI_HEIGHT // 2, ROI_WIDTH // 2), dtype=np.float32)
    with subprocess.Popen(commands, stdout=subprocess.PIPE) as process:
        for i in range(len(columns)):
            raw = process.stdout.read(width * height)
            if not raw:
                break
            assert len(raw) == width * height
            columns[i] = occupancy(glyph_pixels(np.frombuffer(raw, np.uint8).reshape(height, width)))
        else:
            raise ValueError("Unexpected number of sampled frames")
        if process.wait():
            raise RuntimeError(f"FFmpeg video extraction failed: {file}")
    return columns[:i]


def render_templates(rows):
    font = ImageFont.truetype(str(FONT), 23)
    matrices, widths, prefixes = [], [], []
    for row in rows:
        glyphs = row["glyphs"]
        tmpl = occupancy(font_image(glyphs, font, y=-2) >= 120)
        width = min((tmpl.shape[1] - 1), sum(11 if ord(char) < 128 else 22 for char in glyphs) // 2)
        matrices.append(tmpl.ravel())
        widths.append(width)
        prefixes.append(glyphs[:12].strip())
    return np.stack(matrices), widths, prefixes


def frame_scores(templates, widths, features):
    flat = features.reshape(len(features), -1)
    norms = np.linalg.norm(templates, axis=1)
    energy = np.cumsum((features ** 2).sum(axis=1), axis=1, dtype=np.float32)
    denominators = np.sqrt(energy[:, widths]).T
    return (templates @ flat.T) / (norms[:, None] * denominators).clip(min=1)


def score_groups(times, scores, margin, threshold):
    indexes = np.flatnonzero(scores >= threshold)
    splits = np.split(indexes, np.flatnonzero(np.diff(indexes) > 2) + 1)
    found = []
    for group in splits:
        if not len(group):
            continue
        best = int(group[scores[group].argmax()])
        found.append({
            "first_sample_s": round(float(times[group[0]]), 3),
            "last_sample_s": round(float(times[group[-1]]), 3),
            "best_s": round(float(times[best]), 3),
            "score": round(float(scores[best]), 4),
            "margin_at_best": round(float(margin[best]), 4),
            "points": len(group),
            "distinctive_points": int(np.sum(margin[group] >= .055)),
        })
    return sorted(found, key=lambda item: (item["score"], item["points"]), reverse=True)[:14]


def remove_static_pixels(features):
    baseline = features.copy()
    stride = round(1.2 * FPS)
    for distance in (stride, stride * 2, stride * 3):
        np.minimum(baseline[:-distance], features[distance:], out=baseline[:-distance])
        np.minimum(baseline[distance:], features[:-distance], out=baseline[distance:])
    return features - baseline


def score_pass(templates, widths, prefixes, features, times, threshold):
    scores = frame_scores(templates, widths, features)
    ranks = np.argsort(scores, axis=0)[-8:][::-1]
    _, prefix_ids = np.unique(prefixes, return_inverse=True)
    rank_prefixes = prefix_ids[ranks]
    penalties = np.take_along_axis(scores, ranks, axis=0)
    result = []
    for i, array in enumerate(scores):
        rivals = np.max(np.where(rank_prefixes == prefix_ids[i], 0, penalties), axis=0)
        result.append(score_groups(times, array, array - rivals, threshold))
    return result


def extract_visual(profile, rows):
    templates, widths, prefixes = render_templates(rows)
    visual = [[] for _ in rows]
    for recording in profile["recordings"]:
        start, end = recording["bounds"]
        print(f"Visual scan {recording['id']} {start}–{end}s", file=sys.stderr, flush=True)
        features = clip_frames(ROOT / recording["path"], start, end)
        times = start + np.arange(len(features)) / FPS
        for method, image, threshold in (
            ("native_prefix", features, .61),
            ("native_prefix_static_background_subtracted", remove_static_pixels(features), .60),
        ):
            for i, groups in enumerate(score_pass(templates, widths, prefixes, image, times, threshold)):
                visual[i] += [dict(recording=recording["id"], method=method, **item) for item in groups]
    result = {}
    for row, prefix, intervals in zip(rows, prefixes, visual, strict=True):
        result[anchor(row)] = {
            "prefix_count": sum(prefix == p for p in prefixes),
            "glyph_count": len(row["glyphs"]),
            "candidates": sorted(intervals, key=lambda v: v["score"], reverse=True),
        }
    return result


def anchor(row):
    return f"OT:{row['scene']}.sob@{row['h462_pc']}"


def relevant_sources(profile, parser):
    names = profile.get("sources", dict())
    all_rows, fingerprints = [], []
    for name, boundary in names.items():
        rows, inputs = read_source(name, parser)
        all_rows.extend(rows[slice(*boundary)])
        fingerprints.extend(inputs)
    return all_rows, fingerprints


def audio_tool(profile):
    tool = ROOT / profile["audio_template_tool"]
    functions = runpy.run_path(str(tool))
    assert functions["RATE"] == AUDIO_RATE
    return tool, functions


def pcm_clip(pcm, media, start, end):
    return pcm(["-ss", str(start), "-i", str(media), "-t", str(end - start)])


def check_overlap(profile, functions):
    mark = profile.get("overlap")
    if not mark:
        return None
    clips = {rec["id"]: ROOT / rec["path"] for rec in profile["recordings"]}
    a, b = (clips[name] for name in mark["recordings"])
    a0, a1 = mark["first_audio_span"]
    b0, b1 = mark["second_audio_span"]
    u = pcm_clip(functions["pcm"], a, a0, a1)
    v = pcm_clip(functions["pcm"], b, b0, b1)
    results = []
    for t in mark["audio_sample_s"]:
        i = round((t - b0) * AUDIO_RATE)
        sample = v[i:i + AUDIO_RATE]
        if float(np.mean(sample ** 2)) > 1e-8:
            results.append(functions["match"](u, sample, a0, t))
    offsets = Counter(item["recording_zero_estimate_s"] for item in results
                      if item["normalized_match"] >= .80)
    measured, support = offsets.most_common(1)[0]
    assert support >= 4 and abs(measured - mark["nominal_utc_offset_s"]) <= .20
    relative_offsets = (-.15, 0, .15)
    visual_proof = []
    for t in mark["visual_sample_s"]:
        frame = frame_at(b, t).astype(np.int16)
        errors = [np.abs(frame_at(a, t + measured + delta).astype(np.int16) - frame)
                  for delta in relative_offsets]
        visual_proof.append({
            "second_s": t,
            "mae_gray": [round(float(error.mean()), 5) for error in errors],
            "mae_caption_roi": [round(float(error[480:558, 31:760].mean()), 5)
                                for error in errors],
        })
    assert sum(np.argmin(row["mae_gray"]) == 1 for row in visual_proof) >= 3
    return {
        "recordings": mark["recordings"], "measured_offset_s": measured,
        "nominal_utc_offset_s": mark["nominal_utc_offset_s"],
        "audio_template_matches": results,
        "visual_probe_relative_to_audio_offset_s": relative_offsets,
        "visual_cross_check": visual_proof,
    }


def voice_file(database, row):
    candidate = row["voice_asset_candidate"]
    call = database.execute(
        """select asset_call.asset_key, asset_call.selection_status, media_object.relative_path,
                  media_object.byte_sha256
           from asset_call join asset_part using (canonical_id)
           join media_object using (object_id)
           where asset_call.source = 'OT' and asset_call.use_id = ?
             and asset_part.part = 'main'""",
        (candidate["use_id"],),
    ).fetchone()
    if not call:
        return None
    asset_key, selection, media_path, expected_hash = call
    assert asset_key == "OT:VOICE.LPK/" + candidate["archive_member"]
    assert selection == "selected_original"
    file = ASSETS / media_path
    assert digest(file) == expected_hash
    return asset_key, file, expected_hash


def audio_windows(raw):
    step = round(.32 * AUDIO_RATE)
    if len(raw) < step:
        return [(0, raw)] if len(raw) >= round(.12 * AUDIO_RATE) else []
    blocks = [
        (start, raw[start:start + step]) for start in range(0, len(raw) - step + 1, step)
    ]
    return sorted(blocks, key=lambda block: np.dot(block[1], block[1]), reverse=True)[:5]


def find_voice(functions, recording, bounds, windows):
    start, end = bounds
    if not (part := recording[start:end]).size:
        return []
    if not np.any(part):
        return []
    assert end > start
    return [
        functions["match"](part, block, start / AUDIO_RATE, offset / AUDIO_RATE)
        for offset, block in windows if .00002 < np.mean(block ** 2) and len(block) <= len(part)
    ]


def voice_groups(matches):
    best = {}
    for key, result in matches:
        if result["normalized_match"] < .40:
            continue
        onset = result["recording_zero_estimate_s"]
        group = min(
            (group for group in best if group[0] == key and abs(group[1] - onset) <= .009),
            key=lambda group: abs(group[1] - onset),
            default=(key, onset),
        )
        matched = best.setdefault(group, {})
        time = result["source_window_start_s"]
        if time not in matched or matched[time]["normalized_match"] < result["normalized_match"]:
            matched[time] = result
    ranked = []
    for (recording, onset), distinct in best.items():
        proof = sorted(distinct.values(), key=lambda result: result["normalized_match"], reverse=True)
        ranked.append({
            "recording": recording,
            "onset_s": onset,
            "windows": proof,
            "corroborating_windows": sum(row["normalized_match"] >= .47 for row in proof),
        })
    return sorted(ranked, key=lambda group: (group["corroborating_windows"],
                                                group["windows"][0]["normalized_match"]),
                  reverse=True)[:7]


def time_origin(profile, overlap):
    clocks = {rec["id"]: float(rec.get("timeline_offset_seconds", 0)) for rec in profile["recordings"]}
    if overlap:
        first, second = overlap["recordings"]
        clocks[first] = clocks[second] - overlap["measured_offset_s"]
    return clocks


def stable_visual(candidate):
    border = .71 if candidate.get("method") == "native_prefix_static_background_subtracted" else .72
    return candidate["score"] >= border and candidate["points"] >= 2 and candidate["distinctive_points"] >= 2


def primary_visual(candidates):
    return [item for item in candidates if stable_visual(item)]


def best_signal(candidates):
    return [item for item in candidates if item["corroborating_windows"] >= 2]


def cue_chain(rows, visual, audio, offsets, manual=None):
    manual = manual or {}
    items = []
    for index, row in enumerate(rows):
        key = anchor(row)
        if key in manual:
            item = manual[key]
            items.append((index, cue_time("reviewed_visual", item, offsets), 12.0, "reviewed_visual", item))
            continue
        if row["continuation"]["kind"] == "replaced_by_next_H462_without_wait":
            continue
        for v in primary_visual(visual[key]["candidates"]):
            t = offsets[v["recording"]] + v["first_sample_s"]
            weight = 3.0 + 2 * v["score"] + min(v["distinctive_points"], 13) / 13
            items.append((index, t, weight, "visual", v))
        for a in best_signal(audio.get(key, {}).get("candidates", [])):
            t = offsets[a["recording"]] + a["onset_s"]
            weight = 5.1 + a["windows"][0]["normalized_match"] + min(a["corroborating_windows"], 4) / 4
            items.append((index, t, weight, "voice", a))
    if not items:
        return {}
    idxs, times, weights = (np.array(values) for values in zip(*(item[:3] for item in items), strict=True))
    ranks = np.empty_like(weights)
    previous = np.full(len(items), -1, dtype=np.int32)
    for k, (index, t, weight, _, _) in enumerate(items):
        valid = np.flatnonzero((idxs[:k] < index) & (times[:k] <= t - .08))
        if len(valid):
            previous[k] = valid[ranks[valid].argmax()]
        ranks[k] = weight + (ranks[previous[k]] if previous[k] >= 0 else 0)
    chosen = {}
    j = int(ranks.argmax())
    while j >= 0:
        index, _, _, source, occurrence = items[j]
        chosen[anchor(rows[index])] = (source, occurrence)
        j = int(previous[j])
    return chosen


def cue_time(source, occurrence, offsets):
    field = "onset_s" if source == "voice" else "first_sample_s"
    return offsets[occurrence["recording"]] + occurrence[field]


def neighbor_spans(rows, chosen, offsets):
    landmarks = [(i, *chosen[anchor(row)]) for i, row in enumerate(rows) if anchor(row) in chosen]
    sequence = {}
    for k, row in enumerate(rows):
        prev = next((x for x in reversed(landmarks) if x[0] < k), None)
        nxt = next((x for x in landmarks if x[0] > k), None)
        bounds = tuple(
            {"anchor": anchor(rows[i]),
             "timestamp_in_common_clock_s": round(cue_time(kind, actual, offsets), 6),
             "evidence_basis": kind}
             if side else None
            for side in (prev, nxt) for i, kind, actual in [side or (None, None, None)]
        )
        sequence[anchor(row)] = bounds
    return sequence


def occurrence_window(spans):
    a, b = spans
    return (
        a["timestamp_in_common_clock_s"] if a else -np.inf,
        b["timestamp_in_common_clock_s"] if b else np.inf,
    )


def close_visuals(key, visual, offsets, center, spans):
    lo, hi = occurrence_window(spans)
    return sorted((
        found for found in visual[key]["candidates"]
        if lo + .06 <= cue_time("visual", found, offsets) <= hi + .56
        and abs(cue_time("visual", found, offsets) - center) <= 1.55
    ), key=lambda v: (stable_visual(v), v["score"], v["distinctive_points"]), reverse=True)


def extract_audio(profile, rows, visual):
    tool, functions = audio_tool(profile)
    overlap = check_overlap(profile, functions)
    voice_rows = [row for row in rows if row["voice_token"] and
                  row.get("voice_asset_candidate", {}).get("use_id") is not None]
    by_clip = {}
    for rec in profile["recordings"]:
        print(f"Audio scan {rec['id']}", file=sys.stderr, flush=True)
        lo, hi = rec["bounds"]
        actual_start = max(0, lo - 3)
        observed = pcm_clip(functions["pcm"], ROOT / rec["path"], actual_start, hi)
        absolute = np.zeros(round(actual_start * AUDIO_RATE) + len(observed))
        absolute[round(actual_start * AUDIO_RATE):] = observed
        by_clip[rec["id"]] = absolute, actual_start
    catalog = ASSETS / "catalog.sqlite3"
    asset_database = sqlite3.connect(catalog.as_uri() + "?mode=ro", uri=True)
    offsets = time_origin(profile, overlap)
    seed = cue_chain(rows, visual, {}, offsets)
    reference = {key: (seed[key][1] if key in seed else None) for key in visual}
    at_row = {anchor(row): index for index, row in enumerate(rows)}
    # Scene positions only narrow fallback search. A voice is accepted from waveform evidence.
    inferred_time = []
    for row in rows:
        if spoken := reference[anchor(row)]:
            rec, t = spoken["recording"], spoken["first_sample_s"]
            inferred_time.append(t + offsets[rec])
        else:
            inferred_time.append(np.nan)
    valid = np.flatnonzero(np.isfinite(inferred_time))
    inferred_time = np.interp(np.arange(len(rows)), valid, np.array(inferred_time)[valid])
    result = {}
    for index, row in enumerate(voice_rows):
        key = anchor(row)
        file = voice_file(asset_database, row)
        if file is None:
            result[key] = {"asset_missing": True, "candidates": []}
            continue
        asset_key, path, asset_hash = file
        windows = audio_windows(functions["pcm"](["-i", str(path)]))
        matches = []
        if v := reference[key]:
            recording, low, high = v["recording"], v["first_sample_s"] - 2, v["last_sample_s"] + 1.8
            data, start = by_clip[recording]
            bounds = (round(max(start, low) * AUDIO_RATE), min(len(data), round(high * AUDIO_RATE)))
            matches.extend((recording, match) for match in find_voice(functions, data, bounds, windows))

        best = voice_groups(matches)
        if not best or best[0]["corroborating_windows"] < 2:
            guess = inferred_time[at_row[key]]
            for rec, (data, start) in by_clip.items():
                clip_guess = guess - offsets[rec]
                bounds = (
                    round(max(start, clip_guess - 16) * AUDIO_RATE),
                    min(len(data), round((clip_guess + 16) * AUDIO_RATE)),
                )
                if bounds[1] <= bounds[0]:
                    continue
                matches.extend((rec, match) for match in find_voice(functions, data, bounds, windows))
            best = voice_groups(matches)
        result[key] = {
            "source_asset_key": asset_key,
            "source_asset_sha256": asset_hash,
            "distinct_source_windows": len(windows),
            "candidates": best,
        }
        if (index + 1) % 25 == 0:
            print(f"Audio templates {index + 1}/{len(voice_rows)}", file=sys.stderr, flush=True)
    asset_database.close()
    return {"source_inputs": [pin(tool), pin(catalog)], "overlap": overlap, "rows": result}


def reviewed_frames(profile, rows, manual_path):
    profiles = read_json(manual_path)["rows"] if manual_path else []
    clips = {rec["id"]: ROOT / rec["path"] for rec in profile["recordings"]}
    lohi = {rec["id"]: rec["bounds"] for rec in profile["recordings"]}
    source_map = {(row["scene"], row["line_id"]): row for row in rows}
    answers = {}
    crop = [30, 474, 740, 87]
    x, y, w, h = crop
    for item in profiles:
        current = source_map[(item["scene"], item["line"])]
        k = anchor(current)
        assert k not in answers
        clip, t = item["recording"], item["t"]
        lo, hi = lohi[clip]
        assert lo <= t <= hi
        viewport = frame_at(clips[clip], t)[y:y + h, x:x + w]
        answers[k] = {
            "recording": clip, "first_sample_s": t,
            "observed_caption_s": t, "caption_gray_roi_xywh": crop,
            "decoded_caption_gray_sha256": sha256(viewport.tobytes()).hexdigest(),
            "basis": "settled_readback_frame",
        }
    return answers


def candidate_payload(key, visual, audio, limit, offsets):
    lo, hi = occurrence_window(limit)
    return {
        "visual_in_neighbor_interval": [
            x for x in visual[key]["candidates"]
            if lo <= cue_time("visual", x, offsets) <= hi
        ][:4],
        "audio_in_neighbor_interval": [
            x for x in audio.get(key, {}).get("candidates", [])
            if lo - .3 <= cue_time("voice", x, offsets) <= hi + .3
        ][:3],
        "distinct_visual_candidates_elsewhere": sum(
            stable_visual(item) and not lo <= cue_time("visual", item, offsets) <= hi
            for item in visual[key]["candidates"]
        ),
    }


def caption_result(key, selection, opt, manual, matched_voice, spans, offsets):
    if key in manual:
        direct = manual[key]
        time = cue_time("reviewed_visual", direct, offsets)
        confidence = ("manual_readback_with_ordered_neighbors" if opt["prefix_count"] > 1
                      else "manual_readback")
        options = [v for v in opt["candidates"]
                   if v["recording"] == direct["recording"]
                   and v["first_sample_s"] <= direct["observed_caption_s"] <= v["last_sample_s"] + .08]
        return {**direct, "first_sample_s": None,
                "nearest_local_algorithm_candidate": options[0] if options else None,
                "confidence": confidence, "common_clock_s": round(time, 6)}

    if not selection:
        return None
    kind, chosen = selection
    center = cue_time(kind, chosen, offsets)
    alternatives = close_visuals(key, {key: opt}, offsets, center, spans)
    options = [item for item in alternatives if stable_visual(item)]
    if kind == "visual" and chosen not in options:
        options.insert(0, chosen)
    if not options or (opt["prefix_count"] > 1 and not matched_voice):
        return None

    best = options[0]
    if any(abs(cue_time("visual", item, offsets) - cue_time("visual", best, offsets)) > 1.0
           and (item["last_sample_s"] + offsets[item["recording"]] <
                best["first_sample_s"] + offsets[best["recording"]])
           for item in options[1:]):
        return None
    siblings = [
        item for item in opt["candidates"] if item["recording"] != best["recording"]
        and stable_visual(item) and abs(
            cue_time("visual", item, offsets) - cue_time("visual", best, offsets)
        ) < .85
    ]
    return {
        **best, "observed_caption_s": best["best_s"], "overlap_alternates": siblings,
        "confidence": ("distinct_prefix_and_local_voice" if matched_voice else "distinct_prefix"),
        "common_clock_s": round(cue_time("visual", {**best, "first_sample_s": best["best_s"]}, offsets), 6),
    }


def voice_result(row, opts, selection, spans, offsets, duplicate, manual):
    if not row["voice_token"]:
        return {"status": "no_source_voice_token"}
    if not opts or opts.get("asset_missing"):
        return {"status": "source_voice_resource_unresolved", "source_token": row["voice_token"]}
    lo, hi = occurrence_window(spans)
    selected_kind, selected = selection or (None, None)
    center = (cue_time(selected_kind, selected, offsets) if selected_kind else None)
    results = {
        "source_token": row["voice_token"], "asset": opts["source_asset_key"],
        "asset_sha256": opts["source_asset_sha256"], "asset_digest_repeat_count": duplicate,
    }
    if center is None:
        return {**results, "status": "no_observed_dialogue_identity_in_corridor"}
    for candidate in opts["candidates"]:
        time = cue_time("voice", candidate, offsets)
        if not (lo - .35 <= time <= hi + .25 and center - 1.6 <= time <= center + .65):
            continue
        if duplicate > 1 and selected_kind == "voice":
            continue
        supportive = candidate["corroborating_windows"]
        strongest = candidate["windows"][0]["normalized_match"]
        if supportive >= 2 or (manual and supportive == 1 and strongest >= .72):
            return {**results, **candidate, "common_clock_s": round(time, 6),
                    "status": ("matched_two_independent_windows" if supportive >= 2
                               else "one_window_with_manual_caption_crosscheck")}
    return {**results, "status": "source_voice_match_unresolved"}


def both_scene_edges(profile, rows):
    evidence = {}
    if item := profile.get("prior_chapter_timeline"):
        path = ROOT / item
        data = read_json(path)
        next_line = data["next"]
        following = next(row for row in rows if row["scene"] + ".sob" == next_line["scene"])
        assert next_line["original_h462_pc"] == following["h462_pc"]
        assert next_line["original_operand_pc"] == following["operand_pc"]
        evidence["preceding_chapter"] = {
            "proof": pin(path), "decisive_stage_events_s": data["parent_end"],
            "entry_caption": next_line, "recording": "r04",
        }
    if item := profile.get("corrected_tail_receipt"):
        path = ROOT / item
        data = read_json(path)
        assert data["recording_sha256"].casefold() == next(
            rec["sha256"] for rec in profile["recordings"] if rec["id"] == "r05"
        )
        positions = {(row["scene"], row["line_id"]): row for row in rows}
        matched = []
        for fix in data["rows"]:
            target = positions[(fix["scene"], fix["anchor"])]
            assert fix["correct_operand_pc"] == target["operand_pc"]
            assert fix["correct_h462_pc"] == target["h462_pc"]
            matched.append({"ref": anchor(target), "line": target["line_id"], "s": fix["s"]})
        evidence["tail_and_following_caption"] = {"proof": pin(path), "recording": "r05", "rows": matched}
        latest = OT / f"第一章-r03/机器/{profile['target_scene']}.json"
        evidence["tail_and_following_caption"]["source_edges"] = read_json(latest)["named_exits"]
    return evidence


def merge_timeline(profile, rows, source_inputs, visual, audio, manual):
    offsets = time_origin(profile, audio["overlap"])
    shot = cue_chain(rows, visual, audio["rows"], offsets, manual)
    spans = neighbor_spans(rows, shot, offsets)
    voice_digests = Counter(
        v["source_asset_sha256"] for v in audio["rows"].values() if "source_asset_sha256" in v
    )
    out = []
    for row in rows:
        if row["scene"] != profile["target_scene"]:
            continue
        k = anchor(row)
        selection = shot.get(k)
        voices = audio["rows"].get(k, {})
        prior = spans[k]
        source = {
            "source": "OT", "scene": row["scene"] + ".sob", "h462_pc": row["h462_pc"],
            "operand_pc": row["operand_pc"], "read_id": row["read_id"],
            "source_record_pc": row["record_pc"],
            "record_sha256": row["raw_record_sha256_excluding_NUL"],
            "continuation": row["continuation"], "line": row["line_id"],
        }
        reader = {"path": (OT / f"全篇-r05/各场/{row['scene']}.html").relative_to(ROOT).as_posix(),
                  "fragment": row["line_id"] or row["director_anchor"]}
        assert (ROOT / reader["path"]).is_file()
        exact_voice = voice_result(row, voices, selection, prior, offsets,
                                   voice_digests[voices.get("source_asset_sha256")], k in manual)
        confirmed_voice = exact_voice.get("onset_s") is not None
        caption = caption_result(k, selection, visual[k], manual, confirmed_voice, prior, offsets)
        item = {
            "anchor": k, "original": source, "reader": reader,
            "scope": "observed_natural_original_auto",
            "caption": caption, "voice": exact_voice,
        }
        if k in manual or not caption:
            item["ordered_surrounding_identities"] = prior
        if not caption or row["voice_token"] and not confirmed_voice:
            item["pending_recheck"] = candidate_payload(k, visual, audio["rows"], prior, offsets)
            item["pending_recheck"]["reason"] = (
                "caption_match_lacks_disambiguating_evidence" if not caption else exact_voice["status"]
            )
        out.append(item)

    recordings = []
    for rec in profile["recordings"]:
        input_media = pin(ROOT / rec["path"])
        assert input_media["sha256"] == rec["sha256"]
        recordings.append({**rec, "clock_offset_s": offsets[rec["id"]],
                           "receipt": pin(ROOT / rec["receipt"])})
    total = {
        "target_h462": len(out), "caption_identified": sum(r["caption"] is not None for r in out),
        "voice_tokens": sum(r["voice"]["status"] != "no_source_voice_token" for r in out),
        "voice_onsets": sum(r["voice"].get("onset_s") is not None for r in out),
        "two_window_voice_onsets": sum(r["voice"]["status"] == "matched_two_independent_windows" for r in out),
        "manual_caption_readbacks": sum(r["anchor"] in manual for r in out),
        "unresolved_rows": sum("pending_recheck" in r for r in out),
    }
    return {
        "schema": "ot-original-recording-caption-alignment/1", "scope":
            "Original AUTO one natural visit; caption samples and voices in recorded file clocks. "
            "No input experiment, replay branch, or Godot playback acceptance.",
        "target_scene": profile["target_scene"] + ".sob", "counts": total,
        "recordings": recordings, "overlap": audio["overlap"],
        "observed_scene_edges": both_scene_edges(profile, rows),
        "input_pins": [*source_inputs, *audio["source_inputs"], pin(PARSER), pin(FONT)],
        "caption_method": {
            "sample_fps": FPS, "gray_caption_prefix_roi_xywh": [ROI_LEFT, ROI_TOP, ROI_WIDTH, ROI_HEIGHT],
            "caption_prefix_rows_are_image_evidence_not_vm_timestamps": True,
            "repeated_caption_requires_independent_source_neighbor_or_voice": True,
            "positions_do_not_assume_even_line_spacing": True,
        },
        "rows": out,
    }


def shell_seek(artifact, request):
    hits = [row for row in artifact["rows"]
            if request in (row["anchor"], row["original"]["line"])]
    if len(hits) != 1:
        raise SystemExit(f"Anchor must identify one row: {request}")
    row = hits[0]
    code = row["caption"] or row["voice"]
    if "recording" not in code:
        raise SystemExit(f"No independently observed point for {row['anchor']}")
    time = code["observed_caption_s"] if row["caption"] else code["onset_s"]
    recording = next(rec for rec in artifact["recordings"] if rec["id"] == code["recording"])
    # Print a command for the evidence viewer. Do not start a desktop player.
    return subprocess.list2cmdline(["ffplay", "-ss", str(max(0, round(time - .45, 3))),
                                  "-autoexit", "-t", "4", str(ROOT / recording["path"])])


def render_reader(artifact, directory):
    rows = [
        f"# {artifact['target_scene']} 逐句原录入口",
        "",
        "画面列是实际可复看的字幕帧。原声列是单独匹配出的起声位置。"
        "两个都用标出的原录像片内秒数。",
        "",
    ]
    for rec in artifact["recordings"]:
        path = Path(relpath(ROOT / rec["path"], directory)).as_posix()
        rows.append(f"- [{rec['id']} 原录像](<{path}>)")
    rows.extend([
        "", "| 原场锚与导演页 | 字幕画面 | 原声起点 | 画面凭据 |",
        "| --- | --- | --- | --- |",
    ])
    labels = {
        "distinct_prefix": "原字幕字形",
        "distinct_prefix_and_local_voice": "原字幕字形、原波形",
        "manual_readback": "复看原字幕",
        "manual_readback_with_ordered_neighbors": "原字幕、相邻原位区别同字",
    }
    for row in artifact["rows"]:
        reader = row["reader"]
        link = Path(relpath(ROOT / reader["path"], directory)).as_posix()
        link = f"{link}#{reader['fragment']}"
        index = row["original"]["h462_pc"]
        caption, voice = row["caption"], row["voice"]
        frame = f"{caption['recording']} {caption['observed_caption_s']:.3f}" if caption else "待证"
        if voice.get("onset_s") is not None:
            sound = f"{voice['recording']} {voice['onset_s']:.6f}"
            if voice["status"] == "one_window_with_manual_caption_crosscheck":
                sound += " 单窗、画面复核"
        else:
            sound = "原记录无语音" if voice["status"] == "no_source_voice_token" else "待证"
        proof = labels[caption["confidence"]] if caption else "候选区间见机读稿"
        rows.append(f"| [{row['original']['line']} @{index}](<{link}>) | {frame} | {sound} | {proof} |")
    return "\n".join(rows) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("calibrate", "visual", "audio", "merge", "reader", "seek"))
    ap.add_argument("--profile", type=Path, default=HERE / "录像范围.json")
    ap.add_argument("--output", type=Path)
    ap.add_argument("--visual", type=Path)
    ap.add_argument("--audio", type=Path)
    ap.add_argument("--review", type=Path)
    ap.add_argument("--artifact", type=Path)
    ap.add_argument("--anchor")
    args = ap.parse_args()
    if args.mode == "seek":
        print(shell_seek(read_json(args.artifact), args.anchor))
        return
    if args.mode == "reader":
        args.output.write_text(render_reader(read_json(args.artifact), args.output.resolve().parent), encoding="utf-8")
        return
    profile = read_json(args.profile)
    if args.mode == "calibrate":
        calibration(profile)
        return
    assert digest(PARSER) == PARSER_SHA
    parser = runpy.run_path(str(PARSER))
    rows, inputs = relevant_sources(profile, parser)
    if args.mode == "visual":
        artifact = extract_visual(profile, rows)
    elif args.mode == "audio":
        artifact = extract_audio(profile, rows, read_json(args.visual))
    else:
        visual, audio = read_json(args.visual), read_json(args.audio)
        manual = reviewed_frames(profile, rows, args.review)
        pins = inputs + [pin(args.profile.resolve())] + ([pin(args.review.resolve())] if args.review else [])
        artifact = merge_timeline(profile, rows, pins, visual, audio, manual)
    args.output.write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
