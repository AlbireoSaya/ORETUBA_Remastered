"""Recompute the approved lookup and selected original-file frame evidence."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
from collections import Counter

import reader_server as reader


SCENES = reader.original_index.EXPECTED
SAMPLES = [
    ("s01_01a", 912, "caption", "首句可辨"),
    ("s01_01a", 912, "glyph", "首句实见首字"),
    ("s01_01a", 912, "voice", "首句声起"),
    ("s01_01a", 4224, "caption", "首章短标点，无新语音请求"),
    ("s01_01a", 5604, "caption", "首章末句，无新语音请求"),
    ("s01_02a", 1012, "glyph", "过章卡后的实见首字"),
    ("s01_02a", 1152, "caption", "r04 最后一处第二场字幕定位"),
    ("s01_02a", 3580, "caption", "跨至重叠的 r05"),
    ("s01_02a", 6684, "caption", "愿世界和平，第一次原位"),
    ("s01_02a", 12716, "caption", "愿世界和平，第二次原位"),
    ("s01_02a", 18472, "caption", "愿世界和平，第三次原位"),
    ("s01_02a", 47496, "caption", "愿世界和平，第四次原位"),
    ("s01_02a", 51524, "caption", "原尾部短句"),
    ("s01_02a", 51616, "caption", "02A 校正后的真末句"),
    ("s01_02b", 848, "caption", "02B 同片承接首句"),
    ("s01_02b", 2680, "caption", "相邻句在 r05"),
    ("s01_02b", 2844, "caption", "相邻句使用重叠 r06"),
    ("s01_02c", 10184, "voice", "同一语音 Y131002 第一次"),
    ("s01_02c", 13856, "voice", "同一语音 Y131002 第二次"),
    ("s01_02c", 15484, "caption", "选项出现前后该场末句"),
    ("s01_02d1", 972, "caption", "原上选回正文首句，无新语音请求"),
    ("s01_02d1", 2932, "caption", "D1 末句"),
]


def frame_data(file, second, pixel_type):
    command = [reader.FFMPEG, "-nostdin", "-v", "error", "-ss", str(second), "-i", str(file),
               "-map", "0:v:0", "-frames:v", "1", "-pix_fmt", pixel_type, "-f", "rawvideo", "pipe:1"]
    output = subprocess.run(command, capture_output=True, timeout=15, check=True, creationflags=reader.NO_WINDOW)
    return output.stdout


def media_metadata(data):
    records = {}
    for name, item in data["clips"].items():
        file = reader.base.resolve_url(item["url"])
        command = [shutil.which("ffprobe"), "-v", "error", "-show_entries",
                   "format=start_time,duration:stream=codec_type,width,height", "-of", "json", str(file)]
        probe = json.loads(subprocess.check_output(command, timeout=15, creationflags=reader.NO_WINDOW))
        clock = probe["format"]
        video, = [row for row in probe["streams"] if row["codec_type"] == "video"]
        assert any(row["codec_type"] == "audio" for row in probe["streams"])
        assert float(clock["start_time"]) == 0 and float(clock["duration"]) == item["duration_s"]
        assert (video["width"], video["height"]) == (800, 600)
        records[name] = {"start_s": float(clock["start_time"]), "duration_s": float(clock["duration"]),
                         "width": video["width"], "height": video["height"]}
    return records


def frame_samples(data):
    results = []
    pinned = {row["source"]: row["frame"] for edge in data["interface_reference"]
              for row in [edge["first"], edge["last"]]}
    for script, pc, at, category in SAMPLES:
        key = f"OT:{script}.sob@{pc}"
        item = data["rows"].get(key)
        if not item:
            continue
        mark = item["points"][at]
        file = reader.base.resolve_url(data["clips"][mark["clip"]]["url"])
        rgb = frame_data(file, mark["s"], "rgb24")
        assert len(rgb) == 800 * 600 * 3
        witness = pinned.get(key)
        gray_hash = None
        if witness and (witness["recording"], witness["s"]) == (mark["clip"], mark["s"]):
            gray = frame_data(file, mark["s"], "gray")
            gray_hash = hashlib.sha256(gray).hexdigest()
            assert gray_hash == witness["gray_frame_sha256"]
        results.append({"scene": item["scene"], "h462": pc, "operand": item["operand"], "line": item["line"],
                        "at": at, "caption": category, "clip": mark["clip"], "s": mark["s"],
                        "rgb24_sha256": hashlib.sha256(rgb).hexdigest(), "edge_reference_gray_sha256": gray_hash})
    return results


def playback_smoke(data):
    reader.seek = data
    env = {**os.environ, "SDL_VIDEODRIVER": "dummy", "SDL_AUDIODRIVER": "dummy"}
    output = []
    for key, at in (("OT:s01_01a.sob@912", "caption"), ("OT:s01_02a.sob@51616", "caption"),
                    ("OT:s01_02c.sob@10184", "voice"), ("OT:s01_02c.sob@13856", "voice")):
        item = data["rows"].get(key)
        if not item:
            continue
        point = item["points"][at]
        cmd = reader.playback_arguments(item, at, ("-t", "0.35", "-loglevel", "info"),
                                         (",showinfo", ",ashowinfo"))
        result = subprocess.run(cmd, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, encoding="utf-8", errors="replace", check=True, timeout=12,
                                creationflags=reader.NO_WINDOW)
        v = re.search(r"Parsed_showinfo_1.*? n:\s*0.*?pts_time:\s*(\d+(?:\.\d+)?)", result.stderr)
        a = re.search(r"Parsed_ashowinfo_1.*? n:\s*0.*?pts_time:\s*(\d+(?:\.\d+)?)", result.stderr)
        assert v and a, f"ffplay omitted a decoded output start: {key}"
        video, audio = float(v[1]), float(a[1])
        assert point["s"] - 0.001 <= video <= point["s"] + 0.034
        assert point["s"] - 0.001 <= audio <= point["s"] + 0.002
        output.append({"anchor": key, "mode": at, "clip": point["clip"], "requested_s": point["s"],
                       "first_video_pts_s": video, "first_audio_pts_s": audio, "driver": "SDL dummy video and audio"})
    return output


def derive(candidate=False, check_media=False):
    data = reader.build_index(candidate=candidate, check_media=check_media)
    refs = data["rows"]
    counts = Counter(item["scene"] for item in refs.values())
    if candidate or all(item["review"] for item in data["timeline_batches"].values()):
        assert counts == SCENES
    taken = []
    for item in refs.values():
        point = item["points"]["caption"]
        taken.append(point["s"] + data["clips"][point["clip"]]["r04_clock_shift_s"])
    assert all(first < second for first, second in zip(taken, taken[1:]))
    assert len(refs) == len({(x["scene"], x["operand"]) for x in refs.values()})
    return data, dict(counts)


def main(mode, check_media):
    candidate = mode == "candidate"
    data, counts = derive(candidate, check_media or mode == "generate")
    samples = frame_samples(data)
    outputs = {"原位检索.json": reader.r08.json_bytes(data), "原帧样本.json": reader.r08.json_bytes(samples)}
    if mode == "candidate":
        for name, contents in outputs.items():
            (reader.HERE / name).write_bytes(contents)
        print("candidate", len(data["rows"]), len(samples))
        return
    proof = {"r08_sha256": reader.PREVIOUS_SHA, "scenes": counts,
             "points": dict(Counter(point for x in data["rows"].values() for point in x["points"])),
             "clips": data["clips"], "overlap": data["overlap"], "timeline_batches": data["timeline_batches"],
             "media_metadata": media_metadata(data),
             "frame_samples": len(samples), "source_edge_frame_hashes": sum(bool(x["edge_reference_gray_sha256"]) for x in samples),
             "outputs_sha256": {name: hashlib.sha256(contents).hexdigest() for name, contents in outputs.items()}}
    for name in ("打开五源读本.vbs", "reader_server.py", "original_index.py", "发行输入.json", "原片链接.js",
                 "复算.py", "Windows点验.js", "Windows无窗点验.ps1", "Windows点验结果.json", "ffplay点验.json", "README.md"):
        proof["outputs_sha256"][name] = reader.older.file_sha(reader.HERE / name)
    outputs["固定回执.json"] = reader.r08.json_bytes(proof)
    for name, contents in outputs.items():
        path = reader.HERE / name
        if mode == "generate":
            path.write_bytes(contents)
        else:
            assert path.read_bytes() == contents, f"Freeze mismatch: {path}"
    print(reader.older.file_sha(reader.HERE / "固定回执.json"), sum(counts.values()), proof["points"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["generate", "verify", "candidate", "playback"], default="verify")
    parser.add_argument("--verify-media", action="store_true")
    args = parser.parse_args()
    if args.mode == "playback":
        data, _ = derive(candidate=True)
        proof = playback_smoke(data)
        (reader.HERE / "ffplay点验.json").write_bytes(reader.r08.json_bytes(proof))
        print(proof)
    else:
        main(args.mode, args.verify_media)

