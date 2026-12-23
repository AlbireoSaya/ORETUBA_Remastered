"""Copy a verified set into a fresh directory. Never overwrite a media file."""
from hashlib import file_digest
import json
from pathlib import Path
import re
import shutil
import sys
from uuid import uuid4


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def ident(value):
    require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,100}", value), f"Bad identifier: {value}")
    return value


def checked(take):
    job, result = read(take / "job.json"), read(take / "encode.json")
    expected = {ident(s["id"]): s for s in job["output_segments"]}
    rows = result["segments"]
    require(result["pck"] == job["release_pck_sha256"]
            and result["master_sha256"] == read(take / "receipt.json")["capture_sha256"]
            and result["production_sha256"] == digest(take / "production.json"), "Wrong recording or package")
    require(result["ok"] is True and rows and len(expected) == len(rows)
            and set(expected) == set(job["delivers"]) == {s["id"] for s in rows}, "Segment mismatch")
    for segment in rows:
        key = segment["id"]
        path = take / segment["path"]
        require(path.resolve() == take / "segments" / key / "clip.mp4", "Unexpected source path")
        require(segment["frames"] > 0 and path.stat().st_size == segment["bytes"] > 0, "Invalid size")
        require(re.fullmatch("[0-9a-f]{64}", segment["sha256"]), "Missing segment SHA-256")
        require(segment["kind"] == expected[key]["kind"], "Unexpected segment kind")
        qa = path.parent / "qa.json"
        require(segment["audio_samples"] == 800 * segment["frames"]
                and digest(qa) == segment["qa_sha256"] and read(qa)["qualified"] is True
                and read(qa)["clip_sha256"] == segment["sha256"], "Missing or changed media checks")
    return rows


def publish(take, dest):
    require(take.is_absolute() and dest.is_absolute() and dest.name == take.name, "Take mismatch")
    require(dest.resolve() == dest, "Redirected destination")
    rows = checked(take)
    titles = {s["id"]: s["title"] for s in read(take / "job.json")["output_segments"]}
    meta = {"take": take.name, "encode_sha256": digest(take / "encode.json"), "segments": []}
    for row in rows:
        title = re.sub(r'[\x00-\x1f<>:"/\\|?*]', "_", titles[row["id"]])[:58].rstrip(". ")
        filename = f'{row["id"]} {title}.mp4'
        meta["segments"].append(dict(row, path=filename, title=titles[row["id"]]))
    if dest.exists():
        require(read(dest / "delivery.json") == meta, "Existing destination differs")
        for row in meta["segments"]:
            require(digest(dest / row["path"]) == row["sha256"], "Existing movie differs")
        return
    stage = dest.parent / (".writing-" + uuid4().hex)
    stage.mkdir()
    for source, output in zip(rows, meta["segments"]):
        path = stage / output["path"]
        require(shutil.disk_usage(stage).free >= output["bytes"] + (5 << 30), "Delivery space low")
        with (take / source["path"]).open("rb") as src, path.open("xb") as dst:
            shutil.copyfileobj(src, dst, 2 << 20)
        require(path.stat().st_size == output["bytes"] and digest(path) == output["sha256"], "Copy drift")
    with (stage / "delivery.json").open("x", encoding="utf8") as out:
        json.dump(meta, out, ensure_ascii=False, indent=2)
    stage.rename(dest)  # Windows refuses an existing destination.


if __name__ == "__main__":
    publish(Path(sys.argv[1]), Path(sys.argv[2]))
