#!/usr/bin/env python3
"""Validate the r01 query surface and decode representative frames in memory."""

from __future__ import annotations

import hashlib
import json
import shutil
import struct
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from original_evidence_api import OriginalEvidenceIndex  # noqa: E402


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def only(index: OriginalEvidenceIndex, **query) -> dict:
    rows = index.query(**query)
    require(len(rows) == 1, f"Expected one row for {query}, got {len(rows)}")
    return rows[0]


def png_info(data: bytes) -> tuple[int, int]:
    require(data.startswith(b"\x89PNG\r\n\x1a\n"), "ffmpeg did not return a PNG frame")
    require(len(data) >= 24, "PNG output is truncated")
    return struct.unpack(">II", data[16:24])


def decode_one(index: OriginalEvidenceIndex, row: dict, ffmpeg: str) -> dict:
    argv = index.ffmpeg_frame_argv(row, ffmpeg=ffmpeg)
    result = subprocess.run(argv, capture_output=True, timeout=120, check=False)
    if result.returncode:
        detail = result.stderr.decode("utf-8", errors="replace")[-1200:]
        raise RuntimeError(f"Frame decode failed for {row['record_id']}: {detail}")
    width, height = png_info(result.stdout)
    require(width > 0 and height > 0, f"Invalid frame dimensions: {width}x{height}")
    target = index.jump_spec(row)
    return {
        "record_id": row["record_id"],
        "source": row["source"],
        "route_id": row["route_id"],
        "scene_id": row.get("scene_id"),
        "pts_s": target["video_time_s"],
        "recording_path": target["recording_path"],
        "recording_sha256_from_source_index": target.get("recording_sha256"),
        "evidence_status": row.get("evidence_status"),
        "decoded_frame_width": width,
        "decoded_frame_height": height,
        "decoded_png_sha256": hashlib.sha256(result.stdout).hexdigest(),
        "decoded_png_bytes": len(result.stdout),
        "written_to_disk": False,
    }


def main() -> None:
    ffmpeg = shutil.which("ffmpeg")
    require(bool(ffmpeg), "ffmpeg must be available on PATH for the frame checks")
    index = OriginalEvidenceIndex(HERE, verify_hashes=True)

    # Verify every jumpable row resolves to an existing original recording.
    jumpable = [row for row in index.rows if row.get("jumpable")]
    used_recording_ids = {row["recording_id"] for row in jumpable}
    used_recording_paths = set()
    for recording_id in sorted(used_recording_ids):
        rows = [row for row in jumpable if row["recording_id"] == recording_id]
        target = index.jump_spec(rows[0])
        used_recording_paths.add(target["recording_path"].casefold())
    require(len(used_recording_paths) == 13, f"Unexpected jumpable recording path count: {len(used_recording_paths)}")

    ot = only(index, source="OT", scene="s01_01a", anchor="line-13", point_kind="caption")
    require(abs(ot["video_time_s"] - 389.466667) < 0.000001, "OT caption PTS changed")

    ota_main = only(index, source="OTA", scene="13_4d", anchor="VOICE/KAA1022.OGG")
    require(abs(ota_main["video_time_s"] - 5695.033) < 0.001, "OTA main-reel PTS changed")
    require("not an audio match" in ota_main["evidence_status"], "OTA frame/text evidence was upgraded to audio")

    ota_weekend = only(index, source="OTA", scene="13_3c2", anchor="VOICE/AI_1029.OGG")
    require(abs(ota_weekend["video_time_s"] - 57.727) < 0.001, "OTA weekend-reel PTS changed")
    require("parent-reported" in ota_weekend["evidence_status"], "OTA weak voice evidence was upgraded")

    otr = only(index, source="OTR", scene="s01_01a", anchor="TAK1004")
    require(abs(otr["video_time_s"] - 353.785563) < 0.000001, "OTR first-scene anchor PTS changed")
    require("two_window" in otr["evidence_status"], "OTR first-scene anchor lost its two-window status")

    np_seq5 = index.query(source="NP", scene="a06_b4", anchor="a06_b4:5",
                          point_kind="line-visible-sample", exact_anchor_only=True)
    np_seq11 = index.query(source="NP", scene="a06_b4", anchor="a06_b4:11",
                           point_kind="line-visible-sample", exact_anchor_only=True)
    np_seq5_general = index.query(source="NP", scene="a06_b4", anchor="a06_b4:5",
                                  point_kind="line-visible-sample")
    np_seq11_general = index.query(source="NP", scene="a06_b4", anchor="a06_b4:11",
                                   point_kind="line-visible-sample")
    require([x["video_time_s"] for x in np_seq5] == [1655.0, 1656.0], "NP seq5 sample mapping changed")
    require([x["video_time_s"] for x in np_seq11] == [1665.0, 1666.0], "NP seq11 sample mapping changed")
    require([x["video_time_s"] for x in np_seq5_general] == [1655.0, 1656.0],
            "NP general seq5 query leaked the group sample onto another line")
    require([x["video_time_s"] for x in np_seq11_general] == [1665.0, 1666.0],
            "NP general seq11 query leaked a different line sample")
    require(all(x["source_anchor"].get("body_seq") == 5 for x in np_seq5),
            "NP seq5 query leaked a different body sequence through grouped aliases")
    require(all(x["source_anchor"].get("body_seq") == 11 for x in np_seq11),
            "NP seq11 query leaked a different body sequence through grouped aliases")
    require(all("independently_reviewed" in x["evidence_status"] for x in np_seq5 + np_seq11),
            "NP tail frame evidence lost its reviewed status")

    np_candidate_5820 = only(index, source="NP", scene="a03_b0", anchor="CODE:5820")
    np_candidate_6420 = only(index, source="NP", scene="a03_b0", anchor="CODE:6420")
    require(np_candidate_5820["video_time_s"] == 1352.0 and np_candidate_6420["video_time_s"] == 1355.0,
            "NP sword-insert candidate PTS changed")
    require(all("independently_reviewed" in x["evidence_status"]
                for x in (np_candidate_5820, np_candidate_6420)),
            "NP sword-insert points lost their independent review status")
    require(all(any(ref.get("review_id") == "NP_sword_insert_r01"
                    and ref.get("review_sha256") == "aa229fe5011afcff8a18ed6d3b852272a5590ac8c2a4005fafa9e583e28d0491"
                    for ref in x["provenance"])
                for x in (np_candidate_5820, np_candidate_6420)),
            "NP sword-insert independent review provenance is missing")

    otv_title = only(index, source="OTV", anchor="title")
    require(otv_title["video_time_s"] == 145.0, "OTV title PTS changed")
    otv_body = only(index, source="OTV", scene="M01_01")
    require(not otv_body["jumpable"] and otv_body["video_time_s"] is None,
            "OTV unrecorded story scene was assigned a fake PTS")

    frame_rows = [
        ot,
        ota_main,
        ota_weekend,
        otr,
        np_seq5[0],
        np_candidate_5820,
        otv_title,
    ]
    decoded = [decode_one(index, row, ffmpeg) for row in frame_rows]
    require(len({item["recording_path"].casefold() for item in decoded}) == 7,
            "Frame checks should cover seven distinct source recordings/reels")
    ffplay_argv = index.ffplay_argv(otr)
    require(Path(ffplay_argv[0]).name.casefold() == "ffplay.exe"
            and ffplay_argv[1] == "-ss"
            and abs(float(ffplay_argv[2]) - otr["video_time_s"]) < 0.000001,
            "The reader's ffplay command does not preserve the indexed per-file PTS")

    receipt = {
        "schema": "five-source-original-evidence-verification/1",
        "verified_at_utc": datetime.now(timezone.utc).isoformat(),
        "package_status": index.manifest["status"],
        "index_sha256": index.manifest["index_sha256"],
        "ffmpeg_executable": ffmpeg,
        "ffplay_command_sample": ffplay_argv,
        "jumpable_rows_resolved": len(jumpable),
        "unique_recording_paths_resolved": len(used_recording_paths),
        "frame_decode_checks": decoded,
        "checks": {
            "five_source_queries": "passed",
            "source_evidence_levels_preserved": "passed",
            "all_jumpable_recordings_exist": "passed",
            "representative_frame_decodes": "passed",
            "ffplay_arguments_preserve_per_file_pts": "passed",
            "np_a06_b4_line_sample_aliases_exactly_paired": "passed",
            "np_a03_b0_drawbs_points_carry_independent_review": "passed",
            "otv_unrecorded_body_has_no_pts": "passed",
        },
        "limitations": [
            "This check proves resolvable PTS paths and decodable frames, not that every scene or route was recorded.",
            "Decoded frames were held in memory and not saved; no whole-file hash was computed for dynamic OTR capture.",
            "The OTA weekend voice status remains parent-reported and was not upgraded by this check.",
            "The two NP DrawBS points are reviewed settled-picture samples, not call-onset times.",
        ],
    }
    out = HERE / "verification-r01.json"
    out.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "verification": str(out),
        "index_sha256": receipt["index_sha256"],
        "jumpable_rows_resolved": len(jumpable),
        "unique_recording_paths_resolved": len(used_recording_ids),
        "decoded_frames": len(decoded),
        "frames_written_to_disk": 0,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
