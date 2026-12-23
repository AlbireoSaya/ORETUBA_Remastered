"""Freeze the existing Windows r04 media bytes into the shared CAS by hard link."""
import argparse
from collections import Counter
from hashlib import file_digest
import json
import os
from pathlib import Path
import sqlite3

LIB = Path(__file__).resolve().parent
ROOT = LIB.parents[4]
INPUT = ROOT / "临时/六源高清素材统一"
PACKAGE = INPUT / "共同宿主候选-r01/windows-common-r04"
IMAGE = PACKAGE / "formal_data/image-library"
PROJECTION = INPUT / "联合投影-r09/image-library"
PARTIAL = LIB / "r01/编制中.sqlite3"
PCK_SHA = "e8a0aa834d35f18ccbd35114a9348f7980beac95242ff0ca2ce5278fd2126262"
INDEX_SHA = "183e2f7b72e6fa73540633e57d72e2f4dd220214e7947a4b8dfa9b1bd1d65eda"
PLAN_SHA = "b60215867a7968fbe76571a2affadd7dc4588106e99f2767c07cfcfcb2fd4599"
AV_FORMAT = {
    ".ogg": "audio", ".wav": "audio", ".mp3": "audio", ".m4a": "audio",
    ".flac": "audio", ".mp4": "video", ".ogv": "video",
}
SIDE_DATA = {".txt", ".dat"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS object (
    sha256 TEXT PRIMARY KEY, path TEXT NOT NULL UNIQUE, kind TEXT NOT NULL,
    bytes INTEGER NOT NULL, rgba_sha256 TEXT, width INTEGER, height INTEGER
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS package_file (
    package_path TEXT PRIMARY KEY, object_sha256 TEXT NOT NULL
        REFERENCES object(sha256), initial_hard_link INTEGER NOT NULL
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS inventory_info (
    key TEXT PRIMARY KEY, value TEXT NOT NULL
) WITHOUT ROWID;
"""


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def walk(folder):
    for root, folders, files in os.walk(folder, followlinks=False):
        here = Path(root)
        for name in folders:
            child = here / name
            if child.is_junction() or child.is_symlink():
                raise ValueError(f"linked input directory: {child}")
        for name in sorted(files):
            child = here / name
            if child.is_symlink():
                raise ValueError(f"linked input file: {child}")
            yield child


def identity(path):
    stat = path.stat()
    if not stat.st_ino:
        raise ValueError(f"{path} has no readable filesystem file ID")
    return stat.st_dev, stat.st_ino


def plan():
    index = IMAGE / "index.json"
    plan_file = PROJECTION / "portable-objects-plan.json"
    if (digest(PACKAGE / "Wingless.pck"), digest(index), digest(plan_file)) != (PCK_SHA, INDEX_SHA, PLAN_SHA):
        raise ValueError("the frozen Windows r04 and image r09 pins changed")
    data = load(index)
    expected = {o["path"]: o for o in load(plan_file)["objects"]}
    if len(expected) != 4489 or any(expected[x["path"]]["sha256"] != x["sha256"] for x in data["objects"]):
        raise ValueError("portable image closure differs from the installed index")
    rows, found = [], set()
    distribution = Counter()
    for path in walk(PACKAGE):
        ext = path.suffix.lower()
        if path.is_relative_to(IMAGE / "objects"):
            rel = path.relative_to(IMAGE).as_posix()
            object_info = expected[rel]
            found.add(rel)
            rows.append((path, "image", object_info))
            distribution["image"] += 1
        elif ext in AV_FORMAT:
            rows.append((path, AV_FORMAT[ext], {}))
            distribution[AV_FORMAT[ext]] += 1
        elif ext in SIDE_DATA and path.is_relative_to(PACKAGE / "formal_data/media"):
            rows.append((path, "auxiliary_media_data", {}))
            distribution["auxiliary_media_data"] += 1
        elif ext in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gmp", ".elg", ".g00", ".tga", ".ctex"}:
            raise ValueError(f"unexpected alternate visual payload: {path}")
    if found != set(expected) or distribution != {"image": 4489, "audio": 36507, "video": 12, "auxiliary_media_data": 14}:
        raise ValueError(f"unexpected r04 loose media closure {distribution}")
    return rows, distribution


def add_object(db, path, kind, expected, identities):
    st = path.stat()
    identity_pair = (st.st_dev, st.st_ino)
    if not st.st_ino:
        raise ValueError(f"unavailable physical file ID for {path}")
    sha = identities.get(identity_pair)
    if sha is None:
        sha = digest(path)
        identities[identity_pair] = sha
    if expected and (expected["sha256"] != sha or expected["bytes"] != st.st_size):
        raise ValueError(f"image content or byte count differs: {path}")
    package_rel = path.relative_to(PACKAGE).as_posix()
    known = db.execute("SELECT path, kind, bytes FROM object WHERE sha256=?", (sha,)).fetchone()
    hard_link = 0
    if known:
        local, previous_kind, size = known
        if size != st.st_size or previous_kind != kind:
            raise ValueError(f"content address conflict for {path}")
        target = LIB / local
        if identity(target) != identity_pair and digest(target) != sha:
            raise ValueError(f"existing content address has changed: {target}")
    else:
        local = f"objects/{sha[:2]}/{sha}{path.suffix.lower()}"
        target = LIB / local
        target.parent.mkdir(exist_ok=True)
        if target.parent.is_junction() or target.parent.is_symlink() or target.is_symlink():
            raise ValueError(f"linked target: {target}")
        if not target.exists():
            os.link(path, target)
            hard_link = 1
        if identity(target) != identity_pair:
            raise ValueError(f"target isn't the source's NTFS file record: {target}")
        size = expected.get("raster_size", [None, None])
        db.execute("INSERT INTO object VALUES (?,?,?,?,?,?,?)", (
            sha, local, kind, st.st_size, expected.get("rgba8_sha256"), *size))
    db.execute("INSERT OR IGNORE INTO package_file VALUES (?,?,?)", (package_rel, sha, hard_link))
    if db.execute("SELECT object_sha256 FROM package_file WHERE package_path=?", (package_rel,)).fetchone() != (sha,):
        raise ValueError(f"frozen package mapping changed for {package_rel}")


def build_inventory():
    inputs, inventory = plan()
    (LIB / "objects").mkdir(exist_ok=True)
    if (LIB / "r01/catalog.sqlite3").exists():
        raise FileExistsError("r01 is frozen")
    parent = LIB / "objects"
    if parent.is_junction() or parent.is_symlink() or parent.stat().st_dev != PACKAGE.stat().st_dev:
        raise ValueError("formal object root must be a same-volume real directory")
    PARTIAL.parent.mkdir(exist_ok=True)
    identities = {}
    with sqlite3.connect(PARTIAL) as db:
        db.executescript(SCHEMA)
        db.execute("PRAGMA foreign_keys=ON")
        for count, (path, kind, wanted) in enumerate(inputs, 1):
            add_object(db, path, kind, wanted, identities)
            if count % 4000 == 0:
                db.commit()
                print(f"Read and linked {count}/{len(inputs)} package payloads", flush=True)
        actual_count = db.execute("SELECT count(*) FROM package_file").fetchone()[0]
        if actual_count != len(inputs):
            raise ValueError(f"partial DB contains paths not in r04: {actual_count}")
        data = dict(db.execute("""
            SELECT kind, json_object('unique', count(*), 'bytes', sum(bytes)) FROM object GROUP BY kind
        """))
        rows = {
            "paths": len(inputs),
            "physical_file_ids_read": len(identities),
            "source_paths_by_kind": inventory,
            "unique_by_kind": {kind: json.loads(row) for kind, row in data.items()},
            "hard_links_created": db.execute("SELECT sum(initial_hard_link) FROM package_file").fetchone()[0],
            "media_bytes_copied": 0,
        }
        db.execute("INSERT OR REPLACE INTO inventory_info VALUES ('readback', ?)", (json.dumps(rows),))
        print(json.dumps(rows, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    build_inventory()

