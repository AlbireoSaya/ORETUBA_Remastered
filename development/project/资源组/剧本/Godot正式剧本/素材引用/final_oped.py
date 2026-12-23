"""Derive a portable stage with the approved subtitle MP4s at their original bytes."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tempfile

from runtime_assets import file_sha, write_json
from asset_variants import LIBRARY


def read_json(path):
    return json.loads(path.read_bytes())


def resource_file(rel):
    pieces = PurePosixPath(rel).parts
    if len(pieces) != 3 or pieces[0] != "media" or any(part in {".", ".."} for part in pieces):
        raise ValueError(f"invalid staged media path: {rel}")
    return rel


def relative_output(digest):
    if len(digest) != 64 or any(character not in "0123456789abcdef" for character in digest):
        raise ValueError("invalid approved MP4 fingerprint")
    return f"media/{digest[:2]}/{digest}.mp4"


def inspect_master(row, ffmpeg, ffprobe):
    source = Path(row["path"])
    digest = row["sha256"]
    if source.stat().st_size != row["bytes"] or file_sha(source) != digest:
        raise ValueError(f"approved MP4 fingerprint differs: {source}")
    probe = json.loads(subprocess.check_output([
        ffprobe, "-v", "error", "-show_entries",
        "stream=index,codec_type,codec_name,width,height,duration,avg_frame_rate,channels,sample_rate:format=duration",
        "-of", "json", str(source),
    ], encoding="utf-8"))
    videos = [entry for entry in probe["streams"] if entry["codec_type"] == "video"]
    sounds = [entry for entry in probe["streams"] if entry["codec_type"] == "audio"]
    if (len(videos) != 1 or len(sounds) != 1 or len(probe["streams"]) != 2
            or videos[0]["codec_name"] != "h264" or sounds[0]["codec_name"] != "aac"):
        raise ValueError(f"unexpected MP4 stream combination: {source}")
    subprocess.run([
        ffmpeg, "-nostdin", "-v", "error", "-xerror", "-threads", "2", "-i", str(source),
        "-map", "0:v:0", "-map", "0:a:0", "-f", "null", "-",
    ], check=True)
    if file_sha(source) != digest:
        raise ValueError(f"approved MP4 changed during validation: {source}")
    return {
        "path": relative_output(digest), "source": str(source), "source_sha256": digest,
        "output_sha256": digest, "bytes": row["bytes"], "streams": probe["streams"],
        "raster_size": [videos[0]["width"], videos[0]["height"]],
        "duration_seconds": float(probe["format"]["duration"]),
        "source_bytes_unchanged": True, "full_av_decode": True,
    }


def link_verified(origin, target, row):
    if origin.stat().st_size != row["bytes"] or file_sha(origin) != row["output_sha256"]:
        raise ValueError(f"source asset changed: {origin}")
    target.parent.mkdir(parents=True, exist_ok=True)
    os.link(origin, target)
    if not target.samefile(origin):
        raise ValueError(f"unable to verify staged hard link: {target}")


def rewrite_runtime(portable, resolved, original_fallbacks):
    replaced = []
    for row in portable["assets"]:
        ref = row["reference"]
        key = ref.get("source"), ref.get("asset_key")
        match = resolved.get(key)
        if not match:
            continue
        former = row.get("files", {}).get("main")
        if row["kind"] != "video" or row.get("operation") != "file" or not former:
            raise ValueError(f"movie key does not correspond to a staged video use: {ref}")
        row["files"]["main"] = match["resource_path"]
        row["backend"] = match["backend"]
        row["file_relative_path"] = match["file_relative_path"]
        row["reason"] = "final_subtitled_movie"
        row["runtime_binding"] = "mp4_plugin_pending"
        row["geometry"].update(raster_size=match["raster_size"], preserve_video_aspect=True,
                               video_fit=match["video_fit"])
        fallback = original_fallbacks.get(key)
        if fallback:
            row["fallback_resource_path"] = fallback
        replaced.append({"reference": ref, "before": former, "after": match["resource_path"]})
    return replaced


def attach_final(args):
    output = args.out.resolve()
    if output.exists():
        raise ValueError(f"stage output already exists: {output}")
    base = args.base.resolve()
    if base == output or base.parent != output.parent:
        raise ValueError("base and new stage must be separate directories sharing the output parent")
    mapping = read_json(args.mapping)
    if mapping["schema"] != "vn-final-oped-mapping/1" or Path(mapping["stage_root"]).resolve() != output:
        raise ValueError("output does not match the canonical final OP/ED stage")
    if mapping["approved_source_manifest_sha256"] != file_sha(args.input):
        raise ValueError("adopted OP/ED mapping points to a different approved source manifest")
    sources = read_json(args.input)["files"]
    source_root = Path("X:/超分视频/最终版").resolve()
    if any(Path(row["path"]).resolve().parent != source_root for row in sources):
        raise ValueError("movie source outside the authorized final directory")
    if {Path(row["path"]).resolve() for row in sources} != set(source_root.glob("*.mp4")):
        raise ValueError("approved source manifest does not match final MP4 directory")
    base_check = read_json(base / "物化核验-r01.json")
    portable_path = base / "media-resources.json"
    stage_receipt_path = base / "media-stage.json"
    if (file_sha(portable_path) != base_check["portable_manifest_sha256"]
            or file_sha(stage_receipt_path) != base_check["stage_receipt_sha256"]):
        raise ValueError("baseline media manifest or receipt changed")
    portable = read_json(portable_path)
    stage_receipt = read_json(stage_receipt_path)
    base_items = {row["path"]: row for row in stage_receipt["files"]}
    if len(base_items) != len(stage_receipt["files"]):
        raise ValueError("duplicate base media path")
    ffmpeg = args.ffmpeg or shutil.which("ffmpeg")
    ffprobe = args.ffprobe or shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise ValueError("ffmpeg and ffprobe are required")
    with ThreadPoolExecutor(max_workers=2) as pool:
        verified = list(pool.map(lambda row: inspect_master(row, ffmpeg, ffprobe), sources))
    final_files = {row["source_sha256"]: row for row in verified}
    if len(final_files) != len(sources) or set(final_files) != {row["source_movie_sha256"] for row in mapping["movies"]}:
        raise ValueError("verified MP4s differ from the adopted source set")
    old_ogv = {
        (row["reference"]["source"], row["reference"]["asset_key"]): row["files"]["main"]
        for row in portable["assets"] if row["kind"] == "video" and row["status"] == "staged"
        and row.get("files", {}).get("main", "").endswith(".ogv")
    }
    op2_digest = "bfecded2ccb5fa3538010a1ac195693f682c138ae9ddacec70abb651b88c0163"
    op2_rel = f"media/{op2_digest[:2]}/{op2_digest}.ogv"
    op2_original = LIBRARY / "影音版本/ot_op2_original.ogv"
    op2_receipt = {"path": op2_rel, "source": str(op2_original), "source_sha256": op2_digest,
                   "output_sha256": op2_digest, "bytes": op2_original.stat().st_size}
    fallback_by_key = {**old_ogv, ("OT", "OT:DATA.LPK/op2.mpg"): f"res://{op2_rel}",
                       ("OTR", "OTR:data.lpk:op2.mpg"): f"res://{op2_rel}"}
    resolved = {}
    for row in mapping["movies"]:
        key = row["source"], row["asset_key"]
        media = final_files[row["source_movie_sha256"]]
        if row["size"] != media["raster_size"]:
            raise ValueError(f"approved video raster differs: {key}")
        resolved[key] = {
            "source": key[0], "asset_key": key[1],
            "source_movie_sha256": media["source_sha256"], "sha256": media["output_sha256"],
            "resource_path": f"res://{media['path']}", "file_relative_path": media["path"],
            "raster_size": media["raster_size"], "duration_seconds": media["duration_seconds"],
            "subtitle_carriage": "approved_mp4_raster_byte_identical", "video_fit": "contain",
            "backend": "mp4_plugin", "runtime_verified": False,
        }
        fallback = fallback_by_key.get(key)
        if not fallback and key == ("OTR", "OTR:data.lpk:op1.mpg"):
            fallback = old_ogv.get(("OT", "OT:DATA.LPK/op1.mpg"))
        if fallback:
            resolved[key]["fallback_resource_path"] = fallback
    if len(resolved) != len(mapping["movies"]):
        raise ValueError("duplicate final OP/ED source key")
    replaced = rewrite_runtime(portable, resolved, old_ogv)
    if len(replaced) != len(old_ogv):
        raise ValueError("unexpected difference between baseline dispatch and adopted resource mapping")
    additions = {row["path"]: row for row in [*verified, op2_receipt]}
    if set(base_items) & set(additions):
        raise ValueError("approved MP4 path overlaps a baseline media file")
    combined = {**base_items, **additions}
    with tempfile.TemporaryDirectory(prefix=".oped-stage-", dir=output.parent) as temporary:
        work = Path(temporary) / "payload"
        work.mkdir()
        for relative, media in sorted(combined.items()):
            origin = Path(media["source"]) if relative in additions else base / resource_file(relative)
            link_verified(origin, work / resource_file(relative), media)
        write_json(work / "media-resources.json", portable)
        write_json(work / "oped-resources.json", {
            "schema": "vn-final-oped-resources/1", "movies": list(resolved.values()),
            "unbound": mapping["unbound"],
        })
        rows = [{key: item[key] for key in ("path", "source_sha256", "output_sha256", "bytes")}
                for _, item in sorted(combined.items())]
        write_json(work / "media-stage.json", {**stage_receipt, "files": rows})
        write_json(work / "最终字幕物化回执.json", {
            "schema": "vn-final-oped-stage/1", "stage": str(output),
            "base_portable_sha256": base_check["portable_manifest_sha256"],
            "base_stage_sha256": base_check["stage_receipt_sha256"],
            "mapping_sha256": file_sha(args.mapping), "source_manifest_sha256": file_sha(args.input),
            "portable_manifest_sha256": file_sha(work / "media-resources.json"),
            "oped_resources_sha256": file_sha(work / "oped-resources.json"),
            "stage_receipt_sha256": file_sha(work / "media-stage.json"),
            "hard_linked_unchanged_media": len(base_items), "new_movies": len(final_files),
            "added_existing_ogv_fallbacks": [op2_rel],
            "file_count": len(combined), "runtime_reference_counts": dict(Counter(row["status"] for row in portable["assets"])),
            "movies_mapped_to_exact_keys": len(resolved), "runtime_replacements": replaced,
            "op_ed_bytes": sum(row["bytes"] for row in final_files.values()),
            "logical_media_bytes": sum(row["bytes"] for row in rows),
            "media_payload_copied_bytes": 0, "new_transcodes": 0,
            "plugin_runtime_verified": False, "verified_masters": verified,
        })
        work.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--mapping", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ffmpeg")
    parser.add_argument("--ffprobe")
    attach_final(parser.parse_args())


if __name__ == "__main__":
    main()

