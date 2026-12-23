"""Recheck A04's sealed sound window and the two existing original SUDs without writing save data."""

import argparse
import gc
from hashlib import sha256
import json
from pathlib import Path
import runpy
import struct
import sys

from 复算短篇对账 import DATA, FINAL_DB, HERE, NATIVE, NP, ROOT, digest, json_lines, project_ref, read

sys.path.insert(0, str(NP / "np-r06-续录与勘误"))
from 复核A02A03演出 import RATE, decode, find_tool, original_sound, png_frame, voice_matches
from 核对原成员 import original_c_string, raw_member

SAVE_EVIDENCE = ROOT / "临时/FIVE-SEM-20261128-godot-cues/ot-original-capture-r01/np-v101-original"
SUD_WHEEL = ("X:/E盘暂存/codex借用/临时/unified-semantics-20261114/"
             "np-20261121-save/slot-r02/native_slot_decode.py")
EXE_SHA = "d1484f6c5504eb7d4b26dcc6a475e478c746684867eef69cf2bde9f6c9bfb6c8"
SLOTS = (
    (0, 1, "a01_a0", "06feafa73c27f26c2c7b45dc2dd0af514dd6c637db23c35945bce2643e4263a7"),
    (1, 501, "a04_a0", "e1214b0f6bdc238ef02ddba8d3c1d19ba861095b06ba363d9da22f67ea4b2cb0"),
)
STRIDE = 0x17914
PAIRS = (
    ("a01_a0", "bgm53a", (724951, 724952)),
    ("a01_b0", "bgm05a", (724954, 724955)),
    ("a02_b0", "bgm05a", (725153, 725154)),
    ("a03_a0", "bgm22a", (725219, 725220)),
    ("a03_b0", "bgm82", (725333, 725334)),
    ("a03_b0", "bgm81a", (725365, 725366)),
    ("a04_a0", "bgm07a", (725376, 725377)),
)


def read_existing_slot(content, expected_count, fixture):
    assert content[0xA9E0:0xA9F0] == b"SDC FORMAT 1.00\0"
    header = struct.unpack_from("<III", content, 0x10C)
    assert header[:2] == (0x10000, len(content) - 0xA9E0)
    env = fixture()
    assert env["word"](0x4BC8C8 + 4 * 0xC5) == 0x46A7C0
    assert sha256(env["raw"]).hexdigest() == EXE_SHA
    guest = env["u"]
    source, destination = 0x31000000, 0x33000000
    guest.mem_map(source, 0x20000)
    # The original reader can serialize hundreds of records. A one-record buffer is too small for slot 001.
    guest.mem_map(destination, 0x5000000)
    guest.mem_write(source, content[0xA9E0:])
    operands = iter((source, destination))

    def pop(cpu, *_):
        stack = cpu.reg_read(env["UC_X86_REG_ESP"])
        assert env["word"](stack + 4) == env["CTX"]
        env["ret"](next(operands))

    guest.hook_add(env["UC_HOOK_CODE"], pop, begin=0x46CDB0, end=0x46CDB0)
    guest.emu_start(0x46A7C0, env["END"], count=185_000_000, timeout=20_000_000)
    assert guest.reg_read(env["UC_X86_REG_EIP"]) == env["END"]
    count, = env["pushes"]
    assert count == expected_count
    last = bytes(guest.mem_read(destination + (count - 1) * STRIDE, STRIDE))
    del guest, env
    gc.collect()
    return header, last


def a04_prints():
    prints = {r["body_seq"]: r for r in json_lines(NATIVE / "原正文核对.jsonl") if r["scene"].endswith(":a04_a0")}
    return {s: {k: prints[s][k] for k in ("site", "body_seq", "text_literal_FILE", "original_text_cp932_sha256",
                                          "original_speaker")} for s in (1, 19, 38, 39)}


def slots():
    fixture = runpy.run_path(SUD_WHEEL)["fixture"]
    receipt = SAVE_EVIDENCE / "natural-02/resume-capture-r01.json"
    sealed = read(receipt)["save"]["slots"]
    prints = a04_prints()
    script = raw_member(read(NP / "各场/a04_a0.json"))
    text_39 = original_c_string(script, prints[39]["text_literal_FILE"])
    assert sha256(text_39).hexdigest() == prints[39]["original_text_cp932_sha256"]
    result = []
    for (number, amount, active, snap_sha), row in zip(SLOTS, sealed, strict=True):
        path = SAVE_EVIDENCE / "game/UserData" / row["name"]
        assert path.name == f"NavelPlus{number:03d}.sud"
        reference = project_ref(path, row["sha256"].lower())
        content = path.read_bytes()
        assert len(content) == row["bytes"]
        fields, last = read_existing_slot(content, amount, fixture)
        assert sha256(last).hexdigest() == snap_sha
        parent = last.lower().index(b"start_oretuba\0")
        active_at = last.lower().index(active.encode("ascii") + b"\0")
        data = {
            "file": reference, "bytes": len(content), "header_0x10c_0x110_0x114": list(fields),
            "original_c5_decoded_count": amount, "last_snapshot_sha256": snap_sha,
            "active_module": active, "parent_module": "start_oretuba",
            "module_string_offsets_in_snapshot": {active: active_at, "start_oretuba": parent},
            "snapshot_cursor_words_0x24c_0x250": list(struct.unpack_from("<II", last, 0x24C)),
        }
        if number == 1:
            found = last.index(text_39)
            assert last.count(text_39) == 1
            data["corresponding_original_print"] = {**prints[39], "full_cp932_at_last_snapshot_offset": found}
        result.append(data)
    return {"original_exe_sha256": EXE_SHA, "original_slot_read_C5": "0x46A7C0", "capture_receipt": project_ref(receipt),
            "slots": result, "verified_natural_load_A04_slot": False}


def current_pair_media(ffmpeg):
    scenes = {r["scene"].split(":")[-1]: r for r in json_lines(HERE / "逐场对照.jsonl")}
    assets = {r["use_id"]: r for r in json_lines(HERE / "素材用点对照.jsonl")}
    with_pairs = []
    for scene, name, selected in PAIRS:
        legacy = next(s for s in scenes[scene]["legacy_steps"] if s["media"].get("product_asset", "").endswith(name + ".ogg"))
        installed = DATA / legacy["lookup"]["path"].removeprefix("res://")
        actual, actual_pcm = decode(ffmpeg, ["-i", str(installed)])
        members = []
        for uid in selected:
            asset = assets[uid]
            item, = asset["parts"]
            path = FINAL_DB.parent / item["relative_path"]
            ref = project_ref(path, item["byte_sha256"])
            pcm, pcm_sha = decode(ffmpeg, ["-i", str(path)])
            members.append({"use_id": uid, "canonical_id": asset["canonical_id"],
                            "part": ref, "sample_count_mono_16khz": len(pcm), "sha256_mono_f32le": pcm_sha})
        with_pairs.append({
            "scene": scene, "site": assets[selected[0]]["site"], "legacy_step": legacy["id"],
            "legacy_before_line": legacy["before_line_step"], "legacy_loop": legacy["args"]["loop"],
            "old_track": {**project_ref(installed), "sample_count_mono_16khz": len(actual), "sha256_mono_f32le": actual_pcm},
            "original_A_B": members,
        })
    return with_pairs


def field_capture(ffmpeg):
    source = NP / "np-r07-封口实录与勘误/封口录像.json"
    recording = read(source)["original_recordings"][1]
    clip = Path(recording["path"])
    assert digest(clip) == recording["sha256"]
    prints = a04_prints()
    frames = []
    at_seq = ((1392.5, 1, "complete"), (1428, 19, "partial"), (1477, 38, "complete"))
    for at, seq, display in at_seq:
        _, checksum = png_frame(ffmpeg, clip, at)
        frames.append({"seek_s": at, "image_png_sha256": checksum, "original_print": prints[seq], "display": display})
    _, sha = png_frame(ffmpeg, clip, 1530)
    frames.append({"seek_s": 1530, "image_png_sha256": sha,
                   "display": "original SAVE page 1 left row 2 now shows the new private slot"})
    start, duration = 1391, 49
    captured, pcm_sha = decode(ffmpeg, ["-ss", str(start), "-i", str(clip), "-t", str(duration)])
    assert len(captured) == RATE * duration
    source_assets = {r["use_id"]: r for r in json_lines(HERE / "素材用点对照.jsonl")}
    sound = []
    for uid, archive, name, starts, minimum in (
        (725376, "data05100.arc", "bgm07A", (1., 2.), .99),
        (725377, "data05100.arc", "bgm07B", (.3, 1., 2.), .99),
        (725373, "data03100.arc", "SE769", (.03, .1, .2, 8.1, 8.5), .99),
        (725375, "data03100.arc", "SE207", (.03, .15, .3), .73),
    ):
        waveform, proof = original_sound(ffmpeg, archive, name)
        asset = source_assets[uid]
        part, = asset["parts"]
        assert proof["ogg_sha256"] == part["byte_sha256"]
        cues = voice_matches(captured, start, waveform, starts)
        assert all(r["normalized_peak"] > minimum for r in cues)
        assert max(r["observed_source_start_s"] for r in cues) - min(r["observed_source_start_s"] for r in cues) < .001
        sound.append({**proof, "use_id": uid, "original_site": asset["site"], "duration_s": len(waveform) / RATE,
                      "capture_matches": cues})
    a, b = sound[:2]
    gap = b["capture_matches"][0]["observed_source_start_s"] - a["capture_matches"][0]["observed_source_start_s"]
    assert abs(gap - a["duration_s"]) < .001
    se769, se207 = sound[2:]
    late_window = se769["capture_matches"][-1]
    assert late_window["observed_source_start_s"] + late_window["source_window_start_s"] > a["capture_matches"][0]["observed_source_start_s"]
    overlap_begin = se207["capture_matches"][0]["observed_source_start_s"]
    se769_waveform, _ = original_sound(ffmpeg, "data03100.arc", "SE769")
    overlap, = voice_matches(captured, start, se769_waveform, (7.3,))
    overlap_start = overlap["observed_source_start_s"] + overlap["source_window_start_s"]
    assert overlap_begin < overlap_start < overlap_begin + se207["duration_s"]
    assert overlap["normalized_peak"] > .7
    se769["mixed_window_while_SE207_active"] = overlap
    return {"recording": project_ref(clip, recording["sha256"]), "frames": frames,
            "mono_f32_capture": {"start_s": start, "duration_s": duration, "sha256": pcm_sha},
            "sounds": sound, "a_to_b_gap_s": round(gap, 6)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    ffmpeg = find_tool("ffmpeg.exe")
    result = {"sealed_a04": field_capture(ffmpeg), "same_pair_installed_file_checks": current_pair_media(ffmpeg),
              "isolated_original_slots": slots()}
    p = HERE / "A04原画音与隔离档.json"
    if args.write:
        with p.open("w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    else:
        assert result == read(p)
    print(p.name, digest(p))


if __name__ == "__main__":
    main()
