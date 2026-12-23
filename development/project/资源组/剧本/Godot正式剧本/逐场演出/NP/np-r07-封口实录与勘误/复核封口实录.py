"""Pin the original recordings and recheck the cited frames after capture closure."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from PIL import Image

HERE = Path(__file__).resolve().parent
NP = HERE.parent
R06 = NP / "np-r06-续录与勘误"
sys.path.insert(0, str(R06))
from 复核A02A03演出 import A03, A03_B0, MEDIA, REGISTRY, face_pixels, native_template
from 复核续录锚点 import digest, find_tool, png_frame, read, rows

ORIGINAL_PRINTS = NP / "np-r02/原正文核对.jsonl"
SOURCE_USES = NP / "np-r02/原位素材用点.jsonl"
INDEPENDENT_REVIEW = NP / "独审-续录与勘误-np-r06.md"
REVIEW_SHA = "088ae8ef0924b2d7149a77e70035f70db54c12ad0b4b512b2bd552a8f68ab672"
FINAL_RECORDINGS = (
    ("b5035559d259d72a8f7d6f4c314995ac2342a7999fc1504860b0d6100581980f", 106056638, "1193.733000"),
    ("361afaaab7a2f6e20bcad4c6136401736b458cb5197d3581cbf2298b43c662df", 93944312, "1578.433000"),
)

# Human observations from direct seeks, aligned to the original PRINT rows below.
# Columns are requested seek seconds, corresponding PRINT, and display phase.
A03_A0_STATES = (
    (704, 44, "complete"), (705, 44, "complete"), (710, 48, "empty"), (710.1, 48, "empty"),
    (710.15, 48, "name_only"), (710.25, 48, "partial"), (711, 48, "partial"),
    (711.25, 48, "complete"), (713, 50, "partial"), (714, 50, "complete"),
)
A03_B0_OPENING_STATES = (
    (1252, 4, "complete"), (1255, 4, "complete"), (1256, 6, "partial"),
    (1257, 6, "complete"), (1267, 9, "complete"),
)
# BG63 viewport x is also measured against the 173 source-image crop candidates.
A03_B0_SCROLL_STATES = (
    (1369.75, 43, "box_hidden", 0), (1370, 43, "box_appearing", 0), (1370.1, 43, "empty", 1),
    (1370.25, 43, "partial", 3), (1370.5, 43, "partial", 9), (1371, 43, "partial", 30),
    (1371.1, 43, "partial", 35), (1371.25, 43, "complete", 45), (1371.5, 43, "complete", 59),
    (1372, 43, "complete", 93), (1372.15, 43, "complete", 104),
    (1372.25, 44, "name_only", 110), (1372.35, 44, "partial", 116), (1372.5, 44, "partial", 125),
    (1373, 44, "partial", 151), (1373.5, 44, "complete", 167), (1373.75, 44, "complete", 171),
    (1374, 44, "complete", 172), (1386, 51, "complete", 172), (1387.5, 52, "complete", 172),
)
CONTENT_PHASES = {"partial", "complete"}


def media_profile(ffprobe, path, expected):
    command = [ffprobe, "-v", "error", "-show_entries",
               "format=duration,size,start_time:stream=index,codec_name,width,height,"
               "r_frame_rate,avg_frame_rate,sample_rate,channels,time_base,start_time", "-of", "json", str(path)]
    profile = json.loads(subprocess.check_output(command, timeout=20))
    info = profile["format"]
    checksum, size = digest(path), path.stat().st_size
    assert (checksum, size, info["duration"]) == expected and int(info["size"]) == size
    assert info["start_time"] == "0.000000"
    video, audio = profile["streams"]
    assert video == {"index": 0, "codec_name": "h264", "width": 1280, "height": 720, "r_frame_rate": "30/1",
                     "avg_frame_rate": "30/1", "time_base": "1/1000", "start_time": "0.000000"}
    assert audio == {"index": 1, "codec_name": "aac", "sample_rate": "48000", "channels": 2, "r_frame_rate": "0/0",
                     "avg_frame_rate": "0/0", "time_base": "1/1000", "start_time": "0.000000"}
    return {"path": path.as_posix(), "sha256": checksum, "bytes": size,
            "duration_s": float(info["duration"]), "start_s": float(info["start_time"]), "streams": profile["streams"]}


def cite(file):
    return {"path": "../" + file.relative_to(NP).as_posix(), "sha256": digest(file)}


def source_line(row):
    return {
        "body_seq": row["body_seq"], "CODE": row["site"]["CODE"], "FILE": row["site"]["FILE"],
        "text_literal_FILE": row["text_literal_FILE"], "text_cp932_sha256": row["original_text_cp932_sha256"],
        "original_speaker": row["original_speaker"] or None,
    }


def read_frame(ffmpeg, recording, at, source_print, phase):
    frame, sha = png_frame(ffmpeg, recording, at)
    name_visible = phase in CONTENT_PHASES or phase == "name_only"
    result = {
        "seek_s": at, "png_sha256": sha, "display_phase": phase,
        "observed_nameplate": source_print["original_speaker"] if name_visible else None,
        "original_print_ref": source_print,
    }
    if phase == "name_only":
        assert result["observed_nameplate"]
    return frame, result


def face_errors(frame, assets):
    observed = face_pixels(frame)
    return {name: round(float(np.abs(observed - tile[:, :, :3])[tile[:, :, 3] >= 254].mean()), 6)
            for name, tile in assets.items()}


def a03_text_frames(ffmpeg, recording, source, registry):
    source_map = {44: "hiy_e08s", 48: "asu_c03s", 50: "hiy_e24s"}
    raw_faces = {name: native_template(name, registry) for name in source_map.values()}
    result = []
    for at, seq, phase in A03_A0_STATES:
        frame, row = read_frame(ffmpeg, recording, at, source[A03, seq], phase)
        errors = face_errors(frame, raw_faces)
        reference = source_map[seq]
        if phase == "empty":
            assert min(errors.values()) > 45
            row["observed_sync_face"] = None
        else:
            assert errors[reference] < 8 and reference == min(errors, key=errors.get)
            row["observed_sync_face"] = reference
        row["face_template_opaque_rgb_mae"] = errors
        result.append(row)
    return result


def a03b0_opening_frames(ffmpeg, recording, source, registry):
    name = "asu_e15s"
    art = {name: native_template(name, registry)}
    result = []
    for at, seq, phase in A03_B0_OPENING_STATES:
        frame, row = read_frame(ffmpeg, recording, at, source[A03_B0, seq], phase)
        error = face_errors(frame, art)[name]
        assert (error < 8) if seq == 6 else (error > 50)
        row["asu_e15s_template_opaque_rgb_mae"] = error
        row["observed_asu_e15s"] = seq == 6
        if at in (1255, 1257, 1267):
            row["page_marker_visible"] = True
        result.append(row)
    return result


def a03b0_scroll_frames(ffmpeg, recording, source):
    bg = next(u for u in rows(SOURCE_USES) if u["use_id"] == 717559)["original_media"]
    png = MEDIA / bg["path"]
    assert digest(png) == bg["sha256"]
    with Image.open(png) as file:
        assert file.size == (1452, 720)
        source_image = np.asarray(file.convert("RGB"), dtype=np.int16)
    stripes = sliding_window_view(source_image[30:390:13], 1280, axis=1)[:, :, :, ::31].transpose(1, 0, 3, 2)
    assert len(stripes) == 173
    result = []
    for at, seq, phase, expected_x in A03_B0_SCROLL_STATES:
        frame, row = read_frame(ffmpeg, recording, at, source[A03_B0, seq], phase)
        band = frame[30:390:13, ::31].astype(np.int16)
        scores = np.abs(stripes - band).mean(axis=(1, 2, 3))
        x = int(scores.argmin())
        assert x == expected_x and scores[x] < 5
        row["source_visible_window_xywh"] = [x, 0, 1280, 720]
        row["bg63_rgb_mae"] = round(float(scores[x]), 6)
        result.append(row)
    return result


def collect():
    assert digest(INDEPENDENT_REVIEW) == REVIEW_SHA
    join = R06 / "勘误及画面接点.json"
    joined = read(join)
    assert digest(ORIGINAL_PRINTS) == joined["source_print_manifest"]["sha256"]
    clips = [Path(clip["path"]) for clip in joined["clips"]]
    resume = clips[1].parents[1] / "resume-capture-r01.json"
    assert read(resume)["capture"]["sha256"].lower() == FINAL_RECORDINGS[1][0]
    scan = find_tool("ffprobe.exe")
    metadata = [media_profile(scan, clip, expected) for clip, expected in zip(clips, FINAL_RECORDINGS, strict=True)]
    metadata[1]["closure_receipt"] = {"path": resume.as_posix(), "sha256": digest(resume)}
    manifest = {
        "revision": "np-r07", "original_recordings": metadata, "approved_join_and_a01_correction": cite(join),
        "r06_independent_review": cite(INDEPENDENT_REVIEW),
    }
    source = {(row["scene"], row["body_seq"]): source_line(row)
              for row in rows(ORIGINAL_PRINTS) if row["scene"] in (A03, A03_B0)}
    registry = {row["original_face_request"]: row for row in rows(REGISTRY)}
    ffmpeg = find_tool("ffmpeg.exe")
    groups = [
        (A03, "A03_A0真声及缺声抽点.json", a03_text_frames(ffmpeg, clips[1], source, registry)),
        (A03_B0, "A03_B0开场真声与底乐.json", a03b0_opening_frames(ffmpeg, clips[1], source, registry)),
        (A03_B0, "A03_B0背景卷动实录.json", a03b0_scroll_frames(ffmpeg, clips[1], source)),
    ]
    proof = {
        "revision": "np-r07", "recording_index": "封口录像.json#/original_recordings/1",
        "source_print_manifest": cite(ORIGINAL_PRINTS),
        "manual_observation_definition": {
            "box_hidden": "no dialogue box yet", "box_appearing": "box fading in and both text areas empty",
            "empty": "no body glyphs or name", "name_only": "nameplate visible before the first body glyph",
            "partial": "body drawing or final glyphs still fading in", "complete": "entire original PRINT legible",
        },
        "phase_labels": "visually reviewed using direct decoded frame seeks; machine check pins pixels and source anchors",
        "original_print_ref_scope": "in a frame before body text, links to the associated cue without asserting VM time",
        "groups": [{"scene": scene, "frames": frames, "reviewed_r06_asset_and_sound_evidence": cite(R06 / name),
                    "supersedes": "the prior frames array for visual timing; retain its reviewed sound and asset evidence"}
                   for scene, name, frames in groups],
    }
    return {"封口录像.json": manifest, "画面阶段及原位.json": proof}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    for name, data in collect().items():
        path = HERE / name
        if args.write:
            with path.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
        else:
            assert data == read(path), path
        print(f"{name} {digest(path)}")


if __name__ == "__main__":
    main()
