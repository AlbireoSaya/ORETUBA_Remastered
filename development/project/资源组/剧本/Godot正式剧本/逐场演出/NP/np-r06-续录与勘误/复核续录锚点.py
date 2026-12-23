"""Verify the published NP frame corrections and the A02_B0 audio samples."""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
NP = HERE.parent
sys.path.insert(0, str(NP / "np-r05-原作实录"))
from 核对A01B0首组画音 import (
    compact, decode, digest, find_tool, music_in_cue_window, native_ogg, png_frame, read, rows,
)


def proof_path(root, entry):
    path = root / entry["path"]
    assert digest(path) == entry["sha256"], path
    return path


def main():
    correction = read(HERE / "勘误及画面接点.json")
    anchor_file = proof_path(HERE, correction["source_print_manifest"])
    proof_path(HERE, correction["independent_review"])
    proof_path(HERE, correction["same_session"]["evidence"])
    by_site = {(r["scene"], r["site"]["CODE"]): r for r in rows(anchor_file)}
    clips = [Path(entry["path"]) for entry in correction["clips"]]
    assert digest(clips[0]) == correction["clips"][0]["sha256"]
    ffmpeg = find_tool("ffmpeg.exe")
    for entry in correction["frames"]:
        if site := entry["print"]:
            source = by_site[entry["scene"], site["CODE"]]
            assert source["site"]["FILE"] == site["FILE"] and source["body_seq"] == site["seq"]
        _, frame_hash = png_frame(ffmpeg, clips[entry["clip"]], entry["seek_s"])
        assert frame_hash == entry["sha256"], entry
    check = read(HERE / "A02_B0六处原画音.json")
    voices = {r["use_id"]: r for r in rows(NP / "np-r02/原语音用点.jsonl")}
    _, original = native_ogg("data05100.arc", "bgm05B")
    music, _ = decode(ffmpeg, ["-f", "ogg", "-i", "pipe:0"], original["payload"])
    music_location = {"name": "bgm05B", "observed_start_s": check["method"]["music_loop_onset_s"]}
    for row in check["frames"]:
        _, frame_hash = png_frame(ffmpeg, clips[1], row["recording_s"])
        assert frame_hash == row["png_sha256"]
        site = row["original_print"]
        source = by_site[check["scene"], site["CODE"]]
        assert source["site"]["FILE"] == site["FILE"] and source["original_speaker"] == site["speaker"]
        voice = voices[row["original_voice_request"]["use_id"]]
        assert voice["site"]["CODE"] == row["original_voice_request"]["CODE"]
        assert voice["following_print"]["site"]["CODE"] == site["CODE"]
        assert voice["lookup_rule"] == "np.voice.1a8.first_miss"
        measured = music_in_cue_window(ffmpeg, clips[1], row["recording_s"], music, music_location)
        assert measured["decoded_mono_f32_sha256"] == row["captured_mono_f32_sha256"]
        assert abs(measured["normalized_peak"] - row["bgm05B_normalized_correlation"]) < 1e-6
        assert abs(measured["unexplained_normalized_rms"] - row["residual_rms"]) < 1e-6
    print(compact({"correction_frames": len(correction["frames"]), "a02_b0_frame_and_audio_samples": len(check["frames"])}))


if __name__ == "__main__":
    main()
