"""Verify the frozen r07 evidence destinations without copying any input."""

import argparse
import json

import reader_server as reader


def verify(check_video):
    reader.older.pin(reader.OTV_OLD, reader.OTV_OLD_SHA)
    reader.older.pin(reader.REVIEW_R06, reader.REVIEW_R06_SHA)
    rows = reader.previous.load_current()
    evidence = reader.expanded_evidence(rows)
    chapter = next(group for group in evidence if group["id"] == "ot-picture")
    video, = [item for item in chapter["files"] if item["file"].suffix == ".avi"]
    size = video["size"]
    assert reader.requested_range(None, size) == (0, size - 1)
    assert reader.requested_range("bytes=0-63", size) == (0, 63)
    assert reader.requested_range("bytes=-64", size) == (size - 64, size - 1)
    assert reader.requested_range(f"bytes={size - 2}-", size) == (size - 2, size - 1)
    for invalid in ("bytes=0-0,5-9", f"bytes={size}-", "bytes=-0"):
        try:
            reader.requested_range(invalid, size)
        except ValueError:
            pass
        else:
            raise AssertionError(f"Accepted invalid AVI range: {invalid}")
    with video["file"].open("rb") as stream:
        riff = stream.read(12)
    assert riff[:4] == b"RIFF" and riff[8:12] == b"AVI "
    if check_video:
        reader.older.pin(video["file"], video["sha256"])
    current = next(group for group in evidence if group["id"] == "otv-build16")
    assert reader.base.to_url(reader.OTV_NOW) in [item["href"] for item in current["files"]]
    local = ["README.md", "打开五源读本.vbs", "reader_server.py", "证据增补.json", "复算.py", "Windows点验.js"]
    return {"base_r06_sha256": reader.R06_SHA, "base_review_sha256": reader.REVIEW_R06_SHA, "scene_scope": len(rows),
            "fixed_evidence": [{"id": group["id"],
                                "files": [{key: item[key] for key in ("href", "sha256")} for item in group["files"]],
                                "source_anchors": group["sites"]} for group in evidence],
            "original_avi": {"sha256": video["sha256"], "bytes": size, "response_chunk_limit": reader.CHUNK_SIZE},
            "outputs_sha256": {name: reader.older.file_sha(reader.HERE / name) for name in local}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate", action="store_true")
    parser.add_argument("--verify-video", action="store_true", help="Stream the 1 GiB source AVI to verify SHA-256")
    args = parser.parse_args()
    data = (json.dumps(verify(args.generate or args.verify_video), ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    output = reader.HERE / "固定回执.json"
    if args.generate:
        output.write_bytes(data)
    else:
        assert output.read_bytes() == data
    print(len(data), reader.older.file_sha(output))
