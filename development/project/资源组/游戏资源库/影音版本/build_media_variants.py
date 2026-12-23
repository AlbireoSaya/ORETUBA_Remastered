"""Build and verify the media-r01 derivative inventory beside this script."""

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
from collections import Counter

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
WORKSPACE = PROJECT.parents[1]
RESOURCE = PROJECT / "资源组"
DELIVERY = PROJECT / "编程组/视频超分_1080p60_H264_交付"
PSV_PROJECT = WORKSPACE / "工程/我们没有翅膀PSV"
INDEX = WORKSPACE / "工具/五源素材索引/asset-index.sqlite3"
NP_SCOPE = Path("X:/E盘暂存/codex借用/临时/five-source-used-assets-20261122/") / (
    "integrated/np-product-exclusive-media-publication/np-product-sources.jsonl"
)
MAPPING = {
    "ot_op1": ("OT", "OT:DATA.LPK/op1.mpg", "片头 OP1"),
    "ot_op2": ("OT", "OT:DATA.LPK/op2.mpg", "片头 OP2"),
    "ota_op": ("OTA", "ota:data.lpk:op.mpg", "After Story 片头"),
    "ota_pv1": ("OTA", "ota:data.lpk:pv1.mpg", "After Story 鉴赏宣传片 PV1"),
    "ota_pv2": ("OTA", "ota:data.lpk:pv2.mpg", "After Story 鉴赏宣传片 PV2"),
    "np_makerlogo": ("NP", "np-v101-bgi1539:data02999.arc:0", "明日香产品范围内的共用启动厂标"),
    "np_navelplusop": ("NP", "np-v101-bgi1539:data02999.arc:1", "明日香产品范围内的共用启动及鉴赏片头"),
}
PSV_PURPOSES = {
    "ED_ai.usm": "亚衣结局片尾",
    "ED_asuka.usm": "明日香结局片尾",
    "ED_hiyoko.usm": "日和子结局片尾",
    "ED_kobato.usm": "小鸠结局片尾",
    "ED_misaki.usm": "美咲结局片尾",
    "ED_miyako.usm": "京结局片尾",
    "ED_naru.usm": "凤鸣结局片尾",
    "OP00.usm": "影片鉴赏 OP00",
    "OP01.usm": "序章片头 OP01 及鉴赏",
    "OP02.usm": "片头 OP02 及鉴赏",
    "OP03.usm": "美咲线相关片头 PRECIOUS 及鉴赏",
    "Poem.usm": "序章诗影片",
}
PSV_ALTERNATES = {
    "otv_ed_misaki": ("ed_misaki", "见原转码链，选用原 MPEG-1 视频流重封装作为超分输入的版本"),
    "otv_op03": ("OP03", "见原转码链，选用直接解复用 USM 作为超分输入的版本"),
}
EXTRA_FFMPEG_STREAMS = (
    "codec_type,codec_name,profile,width,height,sample_rate,channels,pix_fmt,"
    "avg_frame_rate,r_frame_rate,nb_frames,start_time,duration"
)


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def relative(path):
    return Path(os.path.relpath(path, HERE)).as_posix()


def probe(path):
    args = [
        "ffprobe", "-v", "error", "-show_entries",
        f"format=format_name,duration:stream={EXTRA_FFMPEG_STREAMS}", "-of", "json",
        str(path),
    ]
    result = json.loads(subprocess.check_output(args))
    data = result["format"]
    video, = [stream for stream in result["streams"] if stream["codec_type"] == "video"]
    audio = [stream for stream in result["streams"] if stream["codec_type"] == "audio"]
    need(len(audio) <= 1, f"Unexpected audio stream count in {path}")
    return {
        "path": relative(path),
        "sha256": sha256(path),
        "bytes": path.stat().st_size,
        "width": video["width"],
        "height": video["height"],
        "fps": video["avg_frame_rate"] if video["avg_frame_rate"] != "0/0" else video["r_frame_rate"],
        "duration_seconds": float(data["duration"]),
        "file_format": data["format_name"],
        "video": video,
        "audio": audio[0] if audio else None,
    }


def video_stream_sha(path):
    args = [
        "ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-map", "0:v:0",
        "-c:v", "copy", "-f", "hash", "-hash", "sha256", "-",
    ]
    return subprocess.check_output(args).decode("ascii").strip().split("=", 1)[1]


def psv_binding(name):
    return "OTV", f"loose::media/data/{name}", PSV_PURPOSES[name]


def indexed_originals():
    with sqlite3.connect(INDEX.as_uri() + "?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        assets = {
            (row["source"], row["asset_key"]): dict(row)
            for row in db.execute(
                "SELECT source, asset_key, name, raw_sha256, entity_id "
                "FROM asset WHERE kind = 'video' AND raw_reason = 'qualified'"
            )
        }
        for a in assets.values():
            a["uses"] = [
                {
                    "scene": use["scene"],
                    "site": json.loads(use["site_coordinates"]),
                    "name": use["name"],
                    "status": use["status"],
                }
                for use in db.execute(
                    "SELECT scene, site_coordinates, name, status FROM asset_use "
                    "WHERE source = ? AND asset_key = ? AND resolved = 1 "
                    "ORDER BY scene, site_coordinates",
                    (a["source"], a["asset_key"]),
                )
            ]
    return assets


def original_inputs(originals):
    paths = {}
    for stem, binding in MAPPING.items():
        source, key, _ = binding
        path = RESOURCE / f"krkr素材库/{source.lower()}/movie/{stem}.mpg"
        expected = originals[(source, key)]["raw_sha256"]
        actual = sha256(path)
        check = {"path": relative(path), "sha256": actual, "relationship": "exact_original_bytes"}
        if stem == "ot_op1":
            with path.open("rb") as stream:
                body = stream.read(path.stat().st_size - 9)
            need(body.endswith(b"\x00\x00\x01\xb9"), "OT OP1 canonical MPEG end marker missing")
            need(hashlib.sha256(body).hexdigest() == expected, "OT OP1 prefix mismatch")
            check.update(
                relationship="exact_original_prefix_followed_by_9_bytes",
                original_prefix_sha256=expected,
                extra_trailing_bytes=9,
            )
        else:
            need(actual == expected, f"Source cache differs from indexed original: {path}")
        paths[stem] = check
    np_product = {row["key"]: row for row in map(json.loads, NP_SCOPE.read_text("utf8").splitlines())}
    for stem in ("np_makerlogo", "np_navelplusop"):
        _, key, _ = MAPPING[stem]
        need(np_product[key]["raw_sha256"] == paths[stem]["sha256"], f"Outside NP scope: {stem}")
    return paths


def make_row(originals, binding, media, *, representation, status, runtime, purpose_input,
             evidence, container, import_status="pending"):
    source, key, purpose = binding
    a = originals[(source, key)]
    need(a["uses"], f"No resolved original use: {source} {key}")
    return {
        "source": source, "asset_key": key, "path": media["path"],
        "status": status, "representation": representation, "runtime_binding": runtime,
        "runtime_import_status": import_status, "media_format": container, "kind": "video",
        "purpose": purpose, "original_name": a["name"], "original_raw_sha256": a["raw_sha256"],
        "width": media["width"], "height": media["height"], "fps": media["fps"],
        "duration_seconds": media["duration_seconds"], "sha256": media["sha256"],
        "bytes": media["bytes"], "video_codec": media["video"]["codec_name"],
        "audio_codec": media["audio"]["codec_name"] if media["audio"] else None,
        "use_count": len(a["uses"]), "original_uses": a["uses"],
        "purpose_input": purpose_input, "evidence": evidence,
    }


def psv_transcodes(originals, rows):
    paths = {}
    for name in PSV_PURPOSES:
        source, key, purpose = psv_binding(name)
        raw = PSV_PROJECT / f"解密/PCSG00299/media/data/{name}"
        raw_hash = sha256(raw)
        need(raw_hash == originals[(source, key)]["raw_sha256"], f"USM SHA mismatch: {name}")
        path = {"path": relative(raw), "sha256": raw_hash, "relationship": "exact_original_bytes"}
        paths[name] = path
        if not name.startswith("ED_"):
            continue
        mpg = RESOURCE / f"片尾/_src/psv_ed/{raw.stem.lower()}.mpg"
        item = probe(mpg)
        stream_hash = video_stream_sha(raw)
        need(video_stream_sha(mpg) == stream_hash, f"ED video stream differs: {mpg}")
        need(
            (item["video"]["codec_name"], item["audio"]["codec_name"]) == ("mpeg1video", "mp2"),
            f"Unexpected ED transcode streams: {mpg}",
        )
        paths[name] = {
            "path": item["path"],
            "sha256": item["sha256"],
            "relationship": "source_transcode_video_stream_copied_audio_reencoded",
            "video_stream_sha256": stream_hash,
            "original": path,
        }
        rows.append(make_row(
            originals, (source, key, purpose), item,
            representation="psv_mpegps", status="historical", runtime="pending", container="mpegps",
            purpose_input=path, evidence=f"{relative(RESOURCE / '片尾/片尾说明_PSV侧.md')}；本次比对 USM/MPEG-PS 视频 ES SHA-256",
        ))
    return paths


def psv_h264_transcodes(originals, rows):
    archive = PSV_PROJECT / "解密/PCSG00299/media/data"
    evidence = relative(PSV_PROJECT / "美咲线资源与重构说明.md")
    for old, name in {"otv_ed_misaki": "ED_misaki.usm", "otv_op03": "OP03.usm"}.items():
        binding = psv_binding(name)
        item = probe(RESOURCE / f"krkr素材库/otv/movie/{old}.mp4")
        need(
            (item["video"]["codec_name"], item["audio"]["codec_name"]) == ("h264", "aac"),
            f"Unexpected PSV H.264 transcode streams: {old}",
        )
        rows.append(make_row(
            originals, binding, item, representation="psv_h264_transcode",
            status="historical", runtime="pending", container="mp4",
            purpose_input={
                "path": relative(archive / name),
                "sha256": originals[binding[:2]]["raw_sha256"],
                "relationship": "source_transcode_h264_aac",
            },
            evidence=f"{evidence} §二及附录；资源组/krkr素材库/_命名映射表.tsv",
        ))


def shared_pc_binding(originals, binding):
    source, key, purpose = binding
    a = originals[(source, key)]
    otr_key = f"OTR:data.lpk:{a['name']}"
    b = originals[("OTR", otr_key)]
    need(a["raw_sha256"] == b["raw_sha256"] and a["entity_id"] == b["entity_id"], f"OTR differs: {key}")
    return "OTR", otr_key, purpose


def upscale_batch(originals, pc_inputs, psv_inputs, rows):
    manifest = DELIVERY / "处理清单_1080p60_H264.tsv"
    reports = []
    with manifest.open(encoding="utf-8-sig", newline="") as f:
        for line, entry in enumerate(csv.DictReader(f, delimiter="\t"), 2):
            name = entry["原名"]
            item = probe(DELIVERY / entry["新名"].replace("\\", "/"))
            audio = item["audio"]
            need(
                (item["width"], item["height"], item["fps"], item["video"]["codec_name"])
                == (1920, 1080, "60/1", "h264"),
                f"Incorrect upscale specs: {name}",
            )
            need(
                item["video"]["nb_frames"] == entry["帧数"]
                and abs(item["duration_seconds"] - float(entry["时长秒"])) < 0.002,
                f"Actual frames or duration differ from delivery TSV: {name}",
            )
            need(
                (audio is None if name == "np_makerlogo" else audio and audio["codec_name"] == "aac"),
                f"Unexpected upscale audio: {name}",
            )
            status = "selected"
            if name == "otp_op":
                status = "outside_five_sources"
            elif name in PSV_ALTERNATES:
                status = "superseded_same_original"
            else:
                if name in MAPPING:
                    binding = MAPPING[name]
                    parent = pc_inputs[name]
                else:
                    raw_name = f"ED_{name.removeprefix('ed_')}.usm" if name.startswith("ed_") else f"{name}.usm"
                    binding = psv_binding(raw_name)
                    parent = psv_inputs[raw_name]
                evidence = f"{relative(manifest)} 第 {line} 行；正式五源 SQLite 原键和用点"
                if binding[0] == "NP":
                    evidence += "；经 NP 产品源键清单确认"
                definitions = [binding]
                if binding[0] == "OT":
                    definitions.append(shared_pc_binding(originals, binding))
                for identity in definitions:
                    rows.append(make_row(
                        originals, identity, item, representation="upscale_1080p60_h264",
                        status="selected", runtime="pending", container="mp4",
                        purpose_input={**parent, "delivery_crop": entry["画幅处理"]}, evidence=evidence,
                    ))
            reports.append({"name": name, "delivery_tsv_line": line, "status": status, **item})
            if name in PSV_ALTERNATES:
                reports[-1]["selected_name"], reports[-1]["selection_reason"] = PSV_ALTERNATES[name]
    need(len(reports) == 22, "Expected the fixed 22 delivered MP4s")
    need(len({report["sha256"] for report in reports}) == 22, "Duplicate delivery bytes")
    return reports


def add_godot(originals, pc_inputs, rows):
    item = probe(HERE / "ot_op2_original.ogv")
    receipt = json.loads((HERE / "验收/Godot-OP2.json").read_text("utf-8-sig"))
    need(
        (item["width"], item["height"], item["fps"], item["video"]["codec_name"],
         item["audio"]["codec_name"], item["audio"]["channels"], item["audio"]["sample_rate"])
        == (800, 600, "30000/1001", "theora", "vorbis", 2, "44100"),
        "Invalid Godot OP2 format",
    )
    need(receipt["sha256"] == item["sha256"] and receipt["verified"], "OP2 runtime receipt mismatch")
    need(receipt["input_sha256"] == pc_inputs["ot_op2"]["sha256"], "OP2 source receipt mismatch")
    ot = MAPPING["ot_op2"]
    for binding in (ot, shared_pc_binding(originals, ot)):
        rows.append(make_row(
            originals, binding, item, representation="godot_theora", status="selected",
            runtime="verified", container="ogv", import_status="headless_resource_load_and_playback",
            purpose_input=pc_inputs["ot_op2"], evidence="验收/Godot-OP2.json；从已校验的原 MPEG-PS 转码",
        ))


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Recompute and check fixed inventory without writes.")
    options = parser.parse_args()
    originals = indexed_originals()
    rows = []
    pc_inputs = original_inputs(originals)
    psv_inputs = psv_transcodes(originals, rows)
    psv_h264_transcodes(originals, rows)
    reports = upscale_batch(originals, pc_inputs, psv_inputs, rows)
    add_godot(originals, pc_inputs, rows)
    rows.sort(key=lambda row: (row["source"], row["asset_key"], row["representation"]))
    joined = {(row["source"], row["asset_key"], row["representation"]) for row in rows}
    need(len(joined) == len(rows), "Duplicate source/key/representation")
    physical = {row["sha256"]: row for row in rows}
    need(len({row["path"] for row in rows}) == len(physical), "Redundant physical derivative paths")
    omitted = [
        {"source": source, "asset_key": key, "name": originals[(source, key)]["name"]}
        for source, key in sorted(originals.keys() - {(row["source"], row["asset_key"]) for row in rows})
    ]
    summary = {
        "task": "2026112705",
        "version": "media-r01",
        "index": {"path": relative(INDEX), "sha256": sha256(INDEX)},
        "np_scope": {"path": NP_SCOPE.as_posix(), "sha256": sha256(NP_SCOPE)},
        "submitted_delivery_count": len(reports),
        "row_count": len(rows),
        "rows_by_representation": dict(sorted(Counter(row["representation"] for row in rows).items())),
        "unique_media_count": len(physical),
        "unique_media_bytes": sum(row["bytes"] for row in physical.values()),
        "unique_files_by_representation": dict(sorted(Counter(row["representation"] for row in physical.values()).items())),
        "new_media_bytes": physical[next(row["sha256"] for row in rows if row["media_format"] == "ogv")]["bytes"],
        "originals_without_derivative": omitted,
        "upscale_deliveries": reports,
    }
    payload = {
        "影音变体.jsonl": "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        "media-r01.json": json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
    }
    for name, data in payload.items():
        path = HERE / name
        if options.check:
            need(path.read_bytes() == data.encode("utf-8"), f"Fixed inventory differs from actual files: {path}")
        else:
            with path.open("xb") as out:
                out.write(data.encode("utf-8"))
    print(f"{len(rows)} bindings / {len(physical)} files / {len(reports)} delivered MP4s checked")


if __name__ == "__main__":
    run()

