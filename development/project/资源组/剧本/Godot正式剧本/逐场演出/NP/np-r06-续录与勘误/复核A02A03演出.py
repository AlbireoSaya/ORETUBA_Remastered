"""Recheck A02_B0 face samples and A03_A0 voice windows from the original recording."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from PIL import Image

from 复核续录锚点 import compact, decode, digest, find_tool, music_in_cue_window, native_ogg, png_frame, read, rows
from 核对A01B0首组画音 import MEDIA
from 复核动态脸录像 import REGISTRY, SIZE, native_template

HERE = Path(__file__).resolve().parent
NP = HERE.parent
sys.path.insert(0, str(NP / "np-r04-启动缺声"))
from 核对入场捕获音轨 import RATE, normalized_scores, sha

R02 = NP / "np-r02"
A02 = "np-v101-bgi1539:data01100.arc:a02_b0"
A03 = "np-v101-bgi1539:data01100.arc:a03_a0"
A03_B0 = "np-v101-bgi1539:data01100.arc:a03_b0"
EXTRA_FACE = (
    (382, 32, 0x111C, 717147, "partial"),
    (386, 34, 0x1200, 717148, "visible"),
    (390, 36, 0x12E4, 717149, "visible"),
    (392, 38, 0x1414, 717150, "partial"),
    (396, 40, 0x1544, 717151, "visible"),
    (398, 41, 0x15E0, 717152, "visible"),
    (402, 43, 0x1710, 717153, "visible"),
    (580, 127, 0x545C, 717232, "visible"),
    (582, 128, 0x54F8, 717233, "visible"),
    (586, 130, 0x55DC, 717234, "visible"),
    (596, 135, 0x5798, 717235, "visible"),
)
POSITIVE_FACE = ((451.2, 66, 0x2D04, 717184, "asu_d12s"),
                 (455.6, 68, 0x2EA8, 717186, "asu_d06s"))
A03_FRAMES = ((704, 44, "complete", 717268), (705, 44, "complete", 717268),
              (710, 48, "partial", None), (710.25, 48, "partial", 717269), (711, 48, "complete", 717269),
              (713, 50, "partial", 717270), (714, 50, "complete", 717270))


def frame_ref(ffmpeg, recording, at, source, display):
    frame, fingerprint = png_frame(ffmpeg, recording, at)
    record = {
        "recording_s": at, "display": display,
        "original_print": {"CODE": source["site"]["CODE"], "FILE": source["site"]["FILE"],
                           "seq": source["body_seq"], "speaker": source["original_speaker"]},
        "png_sha256": fingerprint,
    }
    return frame, record


def face_pixels(frame):
    crop = Image.fromarray(frame[416:720, :320].astype(np.uint8))
    return np.asarray(crop.resize(SIZE, Image.Resampling.BOX), dtype=np.float32)


def face_scores(frame, templates):
    observed = face_pixels(frame)
    base = templates["asu_d03s"]
    opaque = np.logical_and.reduce([item[:, :, 3] >= 254 for item in templates.values()])
    differs = [np.abs(base[:, :, :3] - item[:, :, :3]).mean(axis=2) > 18
               for name, item in templates.items() if name != "asu_d03s"]
    discriminative = opaque & np.logical_and.reduce(differs)
    result = {}
    for name, item in templates.items():
        difference = np.abs(observed - item[:, :, :3])
        result[name] = {"opaque_rgb_mae": round(float(difference[opaque].mean()), 6),
                        "discriminative_rgb_mae": round(float(difference[discriminative].mean()), 6)}
    return {"compared_size": list(SIZE), "discriminative_points": int(discriminative.sum()), "scores": result}


def a02_faces(ffmpeg, recording, prints):
    early = HERE / "A02_B0六处原画音.json"
    scan = HERE / "A02_B0动态脸候选窗全量扫描.json"
    uses = {u["use_id"]: u for u in rows(R02 / "原位素材用点.jsonl") if u["scene"] == A02}
    dynamic_file = REGISTRY.with_name("动态同步脸原位条件.jsonl")
    dynamic = {u["use_id"]: u for u in rows(dynamic_file) if u["scene"] == A02}
    registry = {r["original_face_request"]: r for r in rows(REGISTRY)}
    templates = {name: native_template(name, registry) for name in ("asu_d03s", "asu_d06s", "asu_d12s")}
    extra, positives = [], []
    for at, seq, code, use_id, display in EXTRA_FACE:
        source, use = prints[A02, seq], uses[use_id]
        site = dynamic[use_id]
        assert source["site"]["CODE"] == code and site["body_seq"] == seq and use["site"] == site["site"]
        _, record = frame_ref(ffmpeg, recording, at, source, display)
        assert record["original_print"]["speaker"] == "明日香"
        record["source_dynamic_face"] = {"use_id": use_id, "site": use["site"],
                                         "static_candidate_in_scan": "asu_d03s"}
        assert any(c["conditional_sheet_name"] == "asu_d03s" for c in site["lexically_prior_matching_additions_in_scene"])
        record["left_face_display"] = "base imagery visible; no synchronized cutout seen"
        extra.append(record)
    for at, seq, code, use_id, name in POSITIVE_FACE:
        source, use = prints[A02, seq], uses[use_id]
        assert source["site"]["CODE"] == code and use["name"].casefold() == name
        frame, record = frame_ref(ffmpeg, recording, at, source, "visible")
        record["source_nominal_face"] = {"use_id": use_id, "name": use["name"], "site": use["site"]}
        record["left_face_display"] = name
        record["face_pixel_comparison"] = face_scores(frame, templates)
        detail = record["face_pixel_comparison"]["scores"]
        assert detail[name]["discriminative_rgb_mae"] < 10
        assert detail["asu_d03s"]["discriminative_rgb_mae"] > 70
        positives.append(record)
    early_rows = read(early)["frames"]
    first_ids = range(717138, 717138 + len(early_rows))
    assert all(dynamic[use_id]["body_seq"] == row["original_print"]["seq"]
               for use_id, row in zip(first_ids, early_rows, strict=True))
    assert set(first_ids) | {r[3] for r in EXTRA_FACE} == set(dynamic)
    scan_summary = read(scan)
    return {
        "scene": A02, "recording_ref": "勘误及画面接点.json#/clips/1",
        "early_samples": {"path": early.name, "sha256": digest(early), "count": len(early_rows),
                          "source_nominal_face_use_ids_in_order": list(first_ids)},
        "additional_samples": extra, "same_scene_positive_controls": positives,
        "bounded_scene_scan": {"path": scan.name, "sha256": digest(scan), "start_s": scan_summary["start_s"],
                              "end_s": scan_summary["end_s"], "samples": scan_summary["samples"],
                              "distinct_rgb_mae_best_for_d03s": scan_summary["best"]["asu_d03s"][0]["distinct_rgb_mae"]},
        "scope": "seventeen frame samples on the recorded original route and the listed 10fps face search",
    }


def original_sound(ffmpeg, archive, name, expected=None):
    raw, bw = native_ogg(archive, name)
    proof = {"name": name, "archive": archive, "raw_sha256": sha(raw), "ogg_sha256": sha(bw["payload"])}
    if expected is not None:
        assert proof["raw_sha256"] == expected["raw_sha256"]
        assert proof["ogg_sha256"] == expected["ogg_sha256"]
    audio, _ = decode(ffmpeg, ["-f", "ogg", "-i", "pipe:0"], bw["payload"])
    return audio, proof


def voice_matches(captured, start, source, starts=(0.05, 0.25, 0.50, 0.75)):
    result = []
    for at in starts:
        first = round(at * RATE)
        scores = normalized_scores(captured, source[first:first + RATE // 2])
        peak = int(scores.argmax())
        result.append({"source_window_start_s": at,
                       "observed_source_start_s": round(start + peak / RATE - at, 6),
                       "normalized_peak": round(float(scores[peak]), 6)})
    return result


def a03_frames(ffmpeg, recording, prints, uses):
    registry = {r["original_face_request"]: r for r in rows(REGISTRY)}
    templates = {use_id: native_template(uses[use_id]["name"], registry) for use_id in (717268, 717269, 717270)}
    results = []
    for at, seq, display, face_id in A03_FRAMES:
        frame, proof = frame_ref(ffmpeg, recording, at, prints[A03, seq], display)
        pixels = face_pixels(frame)
        comparison = {uses[use_id]["name"]: round(float(np.abs(pixels - art[:, :, :3])[art[:, :, 3] >= 254].mean()), 6)
                      for use_id, art in templates.items()}
        face = None
        if face_id is not None:
            use = uses[face_id]
            name = use["name"]
            assert use["site"]["CODE"] == proof["original_print"]["CODE"]
            assert min(comparison, key=comparison.get) == name and comparison[name] < 8
            face = {"name": name, "use_id": face_id, "site": use["site"],
                    "raw_sha256": registry[name]["source_asset"]["raw_sha256"]}
        else:
            assert min(comparison.values()) > 45
        proof["left_face_display"] = face if face else "base imagery visible; no synchronized cutout seen"
        proof["face_template_opaque_rgb_mae"] = comparison
        results.append(proof)
    return results


def a03_sound(ffmpeg, recording, prints):
    uses = {u["use_id"]: u for u in rows(R02 / "原语音用点.jsonl") if u["scene"] == A03}
    media = {u["use_id"]: u for u in rows(R02 / "原位素材用点.jsonl") if u["scene"] == A03}
    frames = a03_frames(ffmpeg, recording, prints, media)
    start, length = 699, 16
    audio, audio_hash = decode(ffmpeg, ["-ss", str(start), "-i", str(recording), "-t", str(length)])
    assert audio.size == length * RATE
    voices = []
    for use_id, seq, onset, minimum_strong_windows in ((725221, 44, 703.05225, 3), (725223, 50, 712.31225, 2)):
        voice = uses[use_id]
        assert voice["following_print"]["site"]["CODE"] == prints[A03, seq]["site"]["CODE"]
        assert voice["lookup_rule"] == "np.voice.1a8.present"
        source, proof = original_sound(ffmpeg, voice["verified_retail_archive"],
                                       voice["requested_name"], voice["offline_playability"])
        matches = voice_matches(audio, start, source)
        assert sum(r["normalized_peak"] > 0.85 for r in matches) >= minimum_strong_windows
        assert max(abs(r["observed_source_start_s"] - onset) for r in matches) <= 0.002
        voices.append({**proof, "use_id": use_id, "site": voice["site"], "body_seq": seq, "matches": matches})
    source, negative = original_sound(ffmpeg, "data04300.arc", "HIY30003")
    negative["matches"] = voice_matches(audio, start, source)
    assert max(r["normalized_peak"] for r in negative["matches"]) < 0.20
    missing = uses[725222]
    assert missing["lookup_rule"] == "np.voice.1a8.first_miss"
    assert missing["following_print"]["site"]["CODE"] == prints[A03, 48]["site"]["CODE"]
    nearby_start = 710.75
    nearby, nearby_hash = decode(ffmpeg, ["-ss", str(nearby_start), "-i", str(recording), "-t", "0.5"])
    music_candidates = []
    for name in ("bgm22A", "bgm22B", "bgm06A", "bgm06B"):
        wave, proof = original_sound(ffmpeg, "data05100.arc", name)
        scores = normalized_scores(wave, nearby)
        maximum = int(scores.argmax())
        fit = wave[maximum:maximum + nearby.size]
        gain = np.dot(nearby, fit) / np.dot(fit, fit)
        music_candidates.append({**proof, "normalized_peak": round(float(scores[maximum]), 6),
                                 "fitted_source_position_s": round(maximum / RATE, 6),
                                 "residual_rms": round(float(np.linalg.norm(nearby - gain * fit)
                                                             / np.linalg.norm(nearby)), 6)})
    assert music_candidates[0]["normalized_peak"] > .9
    assert max(r["normalized_peak"] for r in music_candidates[1:]) < .6
    bgm_use = media[725219]
    assert music_candidates[0]["raw_sha256"] == bgm_use["original_media"]["original_sha256"]
    music_candidates[0].update(use_id=bgm_use["use_id"], site=bgm_use["site"])
    return {
        "scene": A03, "recording_ref": "勘误及画面接点.json#/clips/1", "frames": frames,
        "mixed_audio": {"start_s": start, "duration_s": length, "sample_rate": RATE, "mono_f32_sha256": audio_hash},
        "original_voices_in_capture": voices, "unrelated_voice_control": negative,
        "missing_request": {"use_id": 725222, "name": missing["requested_name"], "site": missing["site"],
                            "body_seq": 48, "availability": missing["availability"],
                            "mixed_window": {"start_s": nearby_start, "duration_s": 0.5,
                                             "mono_f32_sha256": nearby_hash, "music_matches": music_candidates},
                            "scope": "verified source asset absent and original dialogue advances; "
                                     "mixed audio residual remains unclassified"},
    }


def a03b0_opening(ffmpeg, recording, prints):
    voices = {u["use_id"]: u for u in rows(R02 / "原语音用点.jsonl") if u["scene"] == A03_B0}
    media = {u["use_id"]: u for u in rows(R02 / "原位素材用点.jsonl") if u["scene"] == A03_B0}
    voice, missing = voices[725335], voices[725336]
    assert voice["lookup_rule"] == "np.voice.1a8.present"
    assert missing["lookup_rule"] == "np.voice.1a8.first_miss"
    for use, seq in ((voice, 4), (missing, 6)):
        assert use["following_print"]["site"]["CODE"] == prints[A03_B0, seq]["site"]["CODE"]
    start, length = 1235, 32
    mix, mix_hash = decode(ffmpeg, ["-ss", str(start), "-i", str(recording), "-t", str(length)])
    assert mix.size == RATE * length
    speech, voice_proof = original_sound(ffmpeg, voice["verified_retail_archive"],
                                        voice["requested_name"], voice["offline_playability"])
    matches = voice_matches(mix, start, speech, (.05, .25, 1.2, 1.4, 1.6, 2.0))
    assert all(r["normalized_peak"] > 0.85 for r in matches)
    onset = matches[0]["observed_source_start_s"]
    assert all(abs(r["observed_source_start_s"] - onset) < 0.001 for r in matches)
    control, control_proof = original_sound(ffmpeg, "data04300.arc", "HIY30054")
    control_matches = voice_matches(mix, start, control)
    assert all(r["normalized_peak"] < 0.25 for r in control_matches)

    bgm, bgm_proof = original_sound(ffmpeg, "data05100.arc", "bgm82")
    bgm_uses = [media[use_id] for use_id in (725333, 725334)]
    assert all(u["original_media"]["sha256"] == bgm_proof["ogg_sha256"] for u in bgm_uses)
    assert all(u["original_media"]["original_sha256"] == bgm_proof["raw_sha256"] for u in bgm_uses)
    at = 1257
    half_second, _ = decode(ffmpeg, ["-ss", str(at), "-i", str(recording), "-t", "0.5"])
    bgm_where = normalized_scores(bgm, half_second)
    phase = round(at - int(bgm_where.argmax()) / RATE, 6)
    windows = [music_in_cue_window(ffmpeg, recording, t, bgm, {"name": "bgm82", "observed_start_s": phase})
               for t in (1256.25, 1256.75, 1257.0, 1257.25)]
    music_gain = []
    voice_offset, music_offset = round((onset - start) * RATE), round((onset - phase) * RATE)
    for at in (0, .2, .4, .6, .8, 1.2, 2.0):
        first, samples = round(at * RATE), RATE // 5
        first_voice = speech[first:first + samples]
        mix_first, music_first = voice_offset + first, music_offset + first
        first_music = bgm[music_first:music_first + samples]
        audio = mix[mix_first:mix_first + samples]
        gains = np.linalg.lstsq(np.column_stack((first_voice, first_music)), audio, rcond=None)[0]
        music_gain.append({"window_start_s_after_voice": at, "window_s": .2,
                           "fitted_voice_gain": round(float(gains[0]), 6), "fitted_bgm_gain": round(float(gains[1]), 6)})
    assert .019 <= onset - phase <= .021
    assert music_gain[0]["fitted_bgm_gain"] < .03
    assert music_gain[4]["fitted_bgm_gain"] > .45

    registry = {r["original_face_request"]: r for r in rows(REGISTRY)}
    face_use = media[717533]
    template = native_template(face_use["name"], registry)
    assert face_use["site"]["CODE"] == prints[A03_B0, 6]["site"]["CODE"]
    frames = []
    samples = ((1252, 4, "complete"), (1255, 4, "complete with page marker"),
               (1256, 6, "partial"), (1257, 6, "complete"), (1267, 9, "complete"))
    for at, seq, display in samples:
        frame, ref = frame_ref(ffmpeg, recording, at, prints[A03_B0, seq], display)
        error = float(np.abs(face_pixels(frame) - template[:, :, :3])[template[:, :, 3] >= 254].mean())
        assert error < 8 if seq == 6 else error > 50
        ref["asu_e15s_opaque_rgb_mae"] = round(error, 6)
        ref["left_face_display"] = face_use["name"] if seq == 6 else "no asu_e15s cutout seen"
        frames.append(ref)
    return {
        "scene": A03_B0, "recording_ref": "勘误及画面接点.json#/clips/1", "frames": frames,
        "mixed_audio": {"start_s": start, "duration_s": length, "sample_rate": RATE, "mono_f32_sha256": mix_hash},
        "original_voice_in_capture": {**voice_proof, "use_id": voice["use_id"], "site": voice["site"], "matches": matches},
        "unrelated_voice_control": {**control_proof, "matches": control_matches},
        "original_bgm_in_capture": {**bgm_proof, "use_ids": [u["use_id"] for u in bgm_uses], "site": bgm_uses[0]["site"],
                                    "phase_start_s": phase, "paired_voice_and_bgm_gain_windows": music_gain},
        "missing_request": {"use_id": missing["use_id"], "name": missing["requested_name"], "site": missing["site"],
                            "availability": missing["availability"], "body_seq": 6, "music_windows": windows,
                            "face_use_id": face_use["use_id"], "face_raw_sha256": registry[face_use["name"]]["source_asset"]["raw_sha256"]},
    }


def a03b0_scroll(ffmpeg, recording, prints):
    uses = {u["use_id"]: u for u in rows(R02 / "原位素材用点.jsonl") if u["scene"] == A03_B0}
    native, motion = uses[717559], uses[717561]
    assert native["original_media"] == motion["original_media"]
    assert native["site"]["CODE"] == motion["original_recipe"]["background_producer_CODE"]
    assert uses[717560]["original_recipe"]["callee_pop"] == [0, 0, 4000, 0, 1, 0, 172]
    reference = MEDIA / native["original_media"]["path"]
    assert digest(reference) == native["original_media"]["sha256"]
    with Image.open(reference) as picture:
        assert picture.size == (1452, 720)
        texture = np.asarray(picture.convert("RGB"), dtype=np.int16)
    texture_band = sliding_window_view(texture[30:390:13], 1280, axis=1)
    stripes = texture_band[:, :, :, ::31].transpose(1, 0, 3, 2)
    assert len(stripes) == 173
    visual = (
        (1369.75, 0, None, "background and empty text box"),
        (1370, 0, 43, "partial"), (1370.5, 9, 43, "partial"), (1371, 30, 43, "complete"),
        (1371.5, 59, 43, "complete"), (1372, 93, None, "text box clearing before line 44"),
        (1372.25, 110, 44, "partial"), (1372.5, 125, 44, "partial"),
        (1373, 151, 44, "partial"), (1373.5, 167, 44, "complete"), (1373.75, 171, 44, "complete"),
        (1374, 172, 44, "complete"), (1386, 172, 51, "complete"), (1387.5, 172, 52, "complete"),
    )
    frames = []
    for at, x, seq, display in visual:
        if seq is None:
            frame, fingerprint = png_frame(ffmpeg, recording, at)
            row = {"recording_s": at, "display": display, "png_sha256": fingerprint}
        else:
            frame, row = frame_ref(ffmpeg, recording, at, prints[A03_B0, seq], display)
        observed = frame[30:390:13, ::31].astype(np.int16)
        scores = np.abs(stripes - observed).mean(axis=(1, 2, 3))
        left = int(scores.argmin())
        assert left == x and scores[left] < 5
        row.update(source_visible_window_xywh=[left, 0, 1280, 720], bg_rgb_mae=round(float(scores[left]), 6))
        frames.append(row)

    start, length = 1368, 12
    audio, audio_hash = decode(ffmpeg, ["-ss", str(start), "-i", str(recording), "-t", str(length)])
    assert audio.size == length * RATE
    sound_results = []
    for use_id, archive, starts in ((725365, "data05100.arc", (1.0, 3.0, 5.0)),
                                   (725366, "data05100.arc", (1.0, 3.0, 5.0)),
                                   (725364, "data03100.arc", (.03, .12, .25))):
        use = uses[use_id]
        source, proof = original_sound(ffmpeg, archive, use["name"])
        assert proof["raw_sha256"] == use["original_media"]["original_sha256"]
        assert proof["ogg_sha256"] == use["original_media"]["sha256"]
        matches = voice_matches(audio, start, source, starts)
        origin = matches[0]["observed_source_start_s"]
        assert all(r["normalized_peak"] > .97 and abs(r["observed_source_start_s"] - origin) < .002 for r in matches)
        sound_results.append({**proof, "use_id": use_id, "site": use["site"], "matches": matches})
    assert min(a["normalized_peak"] - b["normalized_peak"]
               for a, b in zip(sound_results[0]["matches"], sound_results[1]["matches"], strict=True)) > .0003
    return {
        "scene": A03_B0, "recording_ref": "勘误及画面接点.json#/clips/1", "frames": frames,
        "background": {"original_use_id": native["use_id"], "motion_use_id": motion["use_id"],
                       "media": native["original_media"], "motion": motion["site"],
                       "expected": {"x_px": 172, "y_px": 0, "duration_ms": 4000}, "search_offsets": [0, 172]},
        "background_wait": {"CODE": 8588, "FILE": 8652, "original_arg": 1,
                            "observed": "AUTO reached lines 51 and 52 after the texture was already stationary",
                            "unknown": "delay and cancellation while background task is still active at this opcode"},
        "mixed_audio": {"start_s": start, "duration_s": length, "sample_rate": RATE, "mono_f32_sha256": audio_hash},
        "audio_texture_matches": sound_results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    clip = Path(read(HERE / "勘误及画面接点.json")["clips"][1]["path"])
    ffmpeg = find_tool("ffmpeg.exe")
    prints = {(r["scene"], r["body_seq"]): r for r in rows(R02 / "原正文核对.jsonl")
              if r["scene"] in (A02, A03, A03_B0)}
    results = {"A02_B0动态脸17处及两项正例.json": a02_faces(ffmpeg, clip, prints),
               "A03_A0真声及缺声抽点.json": a03_sound(ffmpeg, clip, prints),
               "A03_B0开场真声与底乐.json": a03b0_opening(ffmpeg, clip, prints),
               "A03_B0背景卷动实录.json": a03b0_scroll(ffmpeg, clip, prints)}
    for name, result in results.items():
        path = HERE / name
        if args.write:
            with path.open("w", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        else:
            assert result == read(path), path
        print(compact({"verified": name, "sha256": digest(path)}))


if __name__ == "__main__":
    main()
