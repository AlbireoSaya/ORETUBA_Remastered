"""Read only the NP face window in a bounded original video interval."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
R02 = HERE.parent / "np-r02"
sys.path.insert(0, str(R02))
from 核验原语音 import ArcFile, ORIGINAL, compact, digest, find_tool, read, rows, sha
from cbg_decode import decode as decode_cbg

REGISTRY = HERE.parent / "np-r04-动态同步脸/动态同步脸原始登记.jsonl"
SIZE = (80, 76)
RATE = 10
WANTED = ("asu_d03s", "asu_d05s", "asu_d12s")


def native_template(name, reg):
    metadata = reg[name]["source_asset"]
    with ArcFile(ORIGINAL / metadata["archive"]) as arc:
        member = arc.entries[metadata["member_index"]]
        assert member.name.casefold() == name
        raw = arc.read(member)
    assert sha(raw) == metadata["raw_sha256"]
    header, body = decode_cbg(raw)
    assert (header["w"], header["h"], header["pix"]) == (1280, 720, 4)
    image = Image.frombytes("RGBA", (1280, 720), body, "raw", "BGRA")
    rect = reg[name]["explicit_registrations"][0]["crop_xywh"]
    assert rect == [480, 0, 400, 380]
    resized = image.crop((480, 0, 880, 380)).resize((320, 304), Image.Resampling.BILINEAR)
    return np.array(resized.resize(SIZE, Image.Resampling.BOX), dtype=np.float32)


def sample_video(recording, start, duration):
    ffmpeg = find_tool("ffmpeg.exe")
    cmd = [ffmpeg, "-loglevel", "error", "-nostdin", "-ss", f"{start:.3f}", "-i", str(recording),
           "-t", f"{duration:.3f}", "-map", "0:v:0", "-vf",
           f"crop=320:304:0:416,scale={SIZE[0]}:{SIZE[1]}:flags=area,fps={RATE}:start_time=0",
           "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"]
    size = SIZE[0] * SIZE[1] * 3
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as child:
        while batch := child.stdout.read(size * 40):
            assert len(batch) % size == 0
            yield np.frombuffer(batch, dtype=np.uint8).reshape((-1, SIZE[1], SIZE[0], 3))
        assert child.wait() == 0


def compare(recording, start, end, templates):
    base = templates[WANTED[0]]
    opaque = np.logical_and.reduce([item[:, :, 3] >= 254 for item in templates.values()])
    differs = [
        np.abs(base[:, :, :3] - templates[name][:, :, :3]).mean(axis=2) > 18 for name in WANTED[1:]
    ]
    distinct = opaque & np.logical_and.reduce(differs)
    assert distinct.sum() > 15
    records = []
    for batch in sample_video(recording, start, end - start):
        cols = []
        for name, template in templates.items():
            sample = np.abs(batch[:, opaque, :].astype(np.float32) - template[opaque, :3]).mean(axis=(1, 2))
            detail = np.abs(batch[:, distinct, :].astype(np.float32) - template[distinct, :3]).mean(axis=(1, 2))
            cols.extend((sample, detail))
        records.append(np.column_stack(cols))
    scores = np.concatenate(records)
    expected = int(round((end - start) * RATE))
    assert expected - 1 <= len(scores) <= expected + 1, (len(scores), expected)
    best = {}
    for i, name in enumerate(templates):
        positions = np.argsort(scores[:, 2*i+1])[:5]
        best[name] = [{
            "sample_offset_s": round(int(index) / RATE, 3),
            "estimated_videopos_s": round(start + int(index) / RATE, 3),
            "opaque_rgb_mae": round(float(scores[index, 2*i]), 6),
            "distinct_rgb_mae": round(float(scores[index, 2*i+1]), 6),
        } for index in positions]
    return {"video": str(recording), "start_s": start, "end_s": end, "samples": len(scores),
            "opaque_points": int(opaque.sum()), "distinct_points": int(distinct.sum()), "best": best}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("recording", type=Path)
    p.add_argument("start_s", type=float)
    p.add_argument("end_s", type=float)
    p.add_argument("--output", type=str)
    args = p.parse_args()
    assert 0 <= args.start_s < args.end_s
    registry = {r["original_face_request"]: r for r in rows(REGISTRY)}
    original = {name: native_template(name, registry) for name in WANTED}
    result = compare(args.recording, args.start_s, args.end_s, original)
    result["source_registry_sha256"] = digest(REGISTRY)
    result["video_samples_are_search_candidates"] = True
    result["original_texture_size_compared"] = list(SIZE)
    result["video_face_crop_xywh"] = [0, 416, 320, 304]
    if args.output:
        path = HERE / args.output
        assert path.parent == HERE and path.suffix == ".json"
        with path.open("x", encoding="utf-8", newline="\n") as out:
            json.dump(result, out, ensure_ascii=False, indent=2)
            out.write("\n")
    print(compact(result))


if __name__ == "__main__":
    main()
