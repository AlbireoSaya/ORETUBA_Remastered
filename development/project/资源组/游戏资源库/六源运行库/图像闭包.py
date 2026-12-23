"""Admit signed projections and stage exact Godot image closures from the formal pool."""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import re
import sqlite3
import struct
from tempfile import TemporaryDirectory

from 入库实物 import LIB, ROOT, INPUT, IMAGE, INDEX_SHA, PLAN_SHA, PCK_SHA, digest, identity, load, walk

RELEASES = LIB / "图像闭包"
R09 = INPUT / "联合投影-r09/image-library"
R10 = INPUT / "联合投影-r10/image-library"
R10_INDEX = "bbfbecf071f76ccf7849448e95d4d264045d2dadb6f1423139b3ba7c55f144bc"
R10_PLAN = "0630628d2df06518758d64a6e0d2c80c9b46e63cc7eb6cb314480c31f2c1017a"
R10_RECEIPT = "7e7798f724a9b7b548467dc8a73c1c8232def515a7cc480c4d582193a7c3b1d6"
R01_CATALOG = "4aa0b4efd28858eb528afead27078bd6e5eec53057d149df09f54afd524a30fa"
HEX = re.compile(r"[a-f0-9]{64}")
PNG = b"\x89PNG\r\n\x1a\n"


def real_relative(text):
    parsed = PurePosixPath(text)
    if parsed.is_absolute() or not parsed.parts or ".." in parsed.parts or "\\" in text or ":" in text:
        raise ValueError(f"unsafe relative path: {text}")
    return Path(*parsed.parts)


def ensure_regular(file):
    if file.is_symlink() or not file.is_file():
        raise ValueError(f"missing or linked file: {file}")


def real_dirs(folder):
    for part in (folder, *folder.parents):
        if part.is_junction() or part.is_symlink():
            raise ValueError(f"directory is a reparse path: {part}")


def verify_hash(file, sha):
    ensure_regular(file)
    if not isinstance(sha, str) or not HEX.fullmatch(sha) or digest(file) != sha:
        raise ValueError(f"content digest differs: {file}")


def hard_link(file, target):
    ensure_regular(file)
    target.parent.mkdir(parents=True, exist_ok=True)
    os.link(file, target)
    if identity(file) != identity(target):
        raise ValueError(f"path does not share the physical NTFS file ID: {target}")


def open_plan(index_file, plan_file, index_sha, plan_sha):
    verify_hash(index_file, index_sha)
    verify_hash(plan_file, plan_sha)
    index, plan = load(index_file), load(plan_file)
    if index["schema"] != "wingless-image-rendition-index/2" or plan["schema"] != "wingless-image-objects-plan/2":
        raise ValueError("unknown image table schema")
    if index["portable_objects_plan"]["sha256"] != plan_sha:
        raise ValueError("index and physical image plan do not pin each other")
    entries, covered = {}, set()
    for row in plan["objects"]:
        sha = row["sha256"]
        if not HEX.fullmatch(sha) or row["path"] != f"objects/{sha[:2]}/{sha}.png" or sha in entries:
            raise ValueError(f"bad content plan row: {row['path']}")
        entries[sha] = row
    for row in index["objects"]:
        candidate = entries.get(row["sha256"])
        if not candidate or row["path"] != candidate["path"] or row["bytes"] != candidate["bytes"]:
            raise ValueError(f"index object outside signed portable closure: {row['path']}")
        covered.add(row["sha256"])
    if len(covered) != index["objects_plan"].get("unique_objects", len(index["objects"])):
        raise ValueError("index contains duplicate image object rows")
    metas = [*index["scenes"], index["restore_aliases"], {"file": "index.json", "sha256": index_sha}]
    metas.extend(value for key, value in index.items() if key.endswith("_non_dispatch_queries"))
    if platform_restore := index.get("r14_platform_view_restore"):
        if platform_restore["file"] != "platform-view-restore.json":
            raise ValueError("unexpected path for the platform view restore table")
        metas.append(platform_restore)
    leaves = {}
    for row in metas:
        path = real_relative(row["file"])
        if path.suffix != ".json" or path.parts[0] == "objects" or path in leaves:
            raise ValueError(f"unexpected metadata leaf: {path}")
        leaves[path] = row["sha256"]
    return entries, leaves


def verify_png(file, row, *, full=False):
    ensure_regular(file)
    real_dirs(file.parent)
    if file.stat().st_size != row["bytes"]:
        raise ValueError(f"size differs: {file}")
    with file.open("rb") as stream:
        header = stream.read(24)
    if len(header) != 24 or header[:8] != PNG or header[12:16] != b"IHDR":
        raise ValueError(f"not a PNG header: {file}")
    if list(struct.unpack(">II", header[16:24])) != row["raster_size"]:
        raise ValueError(f"physical image dimensions differ: {file}")
    if full and digest(file) != row["sha256"]:
        raise ValueError(f"image SHA check failed: {file}")


def release_input(version, index_sha, plan_sha):
    if not re.fullmatch(r"r[0-9]{2,}", version):
        raise ValueError("expected an admitted image projection rNN")
    release_root = RELEASES / version
    manifest = load(release_root / "release.json")
    if manifest["schema"] != "wingless-formal-image-closure/1" or manifest["version"] != version:
        raise ValueError("wrong release manifest")
    if (manifest["index_sha256"], manifest["plan_sha256"]) != (index_sha, plan_sha):
        raise ValueError("caller pins do not match admitted release")
    real_dirs(release_root / "runtime")
    objects, meta = open_plan(release_root / "runtime/index.json", release_root / "portable-objects-plan.json", index_sha, plan_sha)
    if len(objects) != manifest["portable_objects"] or len(meta) != manifest["runtime_metadata_files"]:
        raise ValueError("release inventory count does not match its source")
    return release_root, objects, meta


def freeze_release(version, metadata_source, signed_plan, index_sha, plan_sha, previous=None):
    objects, meta = open_plan(metadata_source / "index.json", signed_plan, index_sha, plan_sha)
    verified_new = {}
    removed = set()
    if previous:
        previous_objects, proof = previous
        removed = set(previous_objects) - set(objects)
        incoming = set(objects) - set(previous_objects)
        if (proof["base_index_sha256"] != INDEX_SHA or len(incoming) != proof["new_physical_object_count"]
                or removed != set(proof["removed_sha256s"]) or proof["physical_object_count"] != len(objects)):
            raise ValueError("adoption receipt does not authorize this candidate delta")
        for sha in sorted(incoming):
            row = objects[sha]
            if len(row["source_locations"]) != 1:
                raise ValueError(f"unexpected ambiguity in authorized original delivery path: {row['path']}")
            path = ROOT / real_relative(row["source_locations"][0])
            verify_png(path, row, full=True)
            verified_new[sha] = path
        for sha in removed:
            verify_png(LIB / previous_objects[sha]["path"], previous_objects[sha])
    for relative, sha in meta.items():
        verify_hash(metadata_source / relative, sha)
    for sha, row in objects.items():
        path = LIB / row["path"]
        if sha not in verified_new or path.exists():
            verify_png(path, row, full=sha in verified_new)
            if sha in verified_new and identity(verified_new[sha]) != identity(path):
                raise ValueError(f"an independent existing entity owns the admitted hash: {path}")

    RELEASES.mkdir(exist_ok=True)
    destination = RELEASES / version
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"already frozen: {destination}")
    real_dirs(RELEASES)
    # Create only a checked, versioned append. R09 objects outside this image closure remain in the pool.
    with TemporaryDirectory(prefix="admit-", dir=RELEASES) as tmp:
        stage = Path(tmp) / "release"
        stage.mkdir()
        hard_link(signed_plan, stage / "portable-objects-plan.json")
        for relative in meta:
            hard_link(metadata_source / relative, stage / "runtime" / relative)
        created = 0
        for sha, source in verified_new.items():
            target = LIB / objects[sha]["path"]
            if not target.exists():
                hard_link(source, target)
                created += 1
        document = {
            "schema": "wingless-formal-image-closure/1", "version": version,
            "index_sha256": index_sha, "plan_sha256": plan_sha,
            "portable_objects": len(objects), "runtime_metadata_files": len(meta),
            "new_hardlinks_to_pool": created, "media_bytes_copied": 0,
            "new_admitted_objects": [
                {"sha256": sha, "file": objects[sha]["path"], "source": f.relative_to(ROOT).as_posix()}
                for sha, f in sorted(verified_new.items())
            ],
            "historical_r09_only_objects": sorted(removed),
            "source_paths_used_for_future_staging": False,
            "provenance": {"signed_plan": signed_plan.relative_to(ROOT).as_posix(),
                           "metadata": metadata_source.relative_to(ROOT).as_posix()},
        }
        if previous:
            document["adoption_receipt_sha256"] = R10_RECEIPT
        (stage / "release.json").write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        stage.rename(destination)
    return document


def admit_r10():
    proof = R10 / "r10-adoption-receipt.json"
    verify_hash(proof, R10_RECEIPT)
    prior_plan = R09 / "portable-objects-plan.json"
    if not (RELEASES / "r09/release.json").exists():
        freeze_release("r09", IMAGE, prior_plan, INDEX_SHA, PLAN_SHA)
    _, old, _ = release_input("r09", INDEX_SHA, PLAN_SHA)
    result = freeze_release("r10", R10, R10 / "portable-objects-plan.json", R10_INDEX, R10_PLAN, (old, load(proof)))
    if len(result["new_admitted_objects"]) != 26 or len(result["historical_r09_only_objects"]) != 59:
        raise ValueError("r10 closure delta is outside approved scope")
    return result


def audit_output(stage, objects, meta, *, full=False):
    actual = {path.relative_to(stage) for path in walk(stage)}
    expected = {Path(row["path"]) for row in objects.values()} | meta.keys()
    if actual != expected:
        raise ValueError(f"wrong version closure: {len(expected-actual)} absent, {len(actual-expected)} unexpected")
    for rel, sha in meta.items():
        verify_hash(stage / rel, sha)
    for row in objects.values():
        path = Path(row["path"])
        verify_png(stage / path, row, full=full)
        if not full and identity(stage / path) != identity(LIB / path):
            raise ValueError(f"object isn't linked to the formal content pool: {path}")


def materialize_images(version, index_sha, plan_sha, destination, *, verify_bytes=False, _paired=False):
    """Assemble a new image-library directory without reading temporary staging sources."""
    destination = Path(destination).absolute()
    release, objects, meta = release_input(version, index_sha, plan_sha)
    if load(release / "release.json").get("companion_required") and not _paired:
        raise ValueError("this image projection must use the paired image and Prelude assembly entry point")
    if destination.exists() or destination.is_symlink() or not destination.parent.is_dir():
        raise FileExistsError("destination must be new under an existing physical directory")
    real_dirs(destination.parent)
    if destination.parent.stat().st_dev != LIB.stat().st_dev:
        raise ValueError("destination is not on the formal library NTFS volume")
    with TemporaryDirectory(prefix="image-assembly-", dir=destination.parent) as tmp:
        stage = Path(tmp) / "image-library"
        stage.mkdir()
        for relative, sha in meta.items():
            source = release / "runtime" / relative
            verify_hash(source, sha)
            hard_link(source, stage / relative)
        for row in objects.values():
            path = Path(row["path"])
            verify_png(LIB / path, row, full=verify_bytes)
            hard_link(LIB / path, stage / path)
        audit_output(stage, objects, meta)
        stage.rename(destination)
    return {"projection": version, "image_index_sha256": index_sha, "image_plan_sha256": plan_sha,
            "image_objects": len(objects), "image_leaves": len(meta), "bytes_copied": 0,
            "full_media_sha_readback": verify_bytes, "content_store_only": True}


def baseline_av_sources(pck_sha):
    """Map r04 package-relative AV paths to canonical local objects, with no staging paths."""
    if pck_sha != PCK_SHA:
        raise ValueError("caller must pin the frozen r04 PCK for this AV snapshot")
    cat = LIB / "r01/catalog.sqlite3"
    verify_hash(cat, R01_CATALOG)
    db = sqlite3.connect(cat.as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        return {relative: (LIB / real_relative(obj), sha, size)
                for relative, obj, sha, size in db.execute("""
                    SELECT p.package_path, o.path, o.sha256, o.bytes FROM package_file p
                    JOIN object o ON o.sha256=p.object_sha256 WHERE o.kind != 'image'
                """)}
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("admit-r10")
    for key in ("materialize", "audit"):
        tool = modes.add_parser(key)
        tool.add_argument("--version", required=True)
        tool.add_argument("--index-sha", required=True)
        tool.add_argument("--plan-sha", required=True)
        tool.add_argument("--destination", required=True, type=Path)
        tool.add_argument("--full", action="store_true")
    args = parser.parse_args()
    if args.mode == "admit-r10":
        receipt = admit_r10()
        result = {key: receipt[key] for key in ("version", "portable_objects", "runtime_metadata_files",
                                                "new_hardlinks_to_pool", "media_bytes_copied")}
    elif args.mode == "materialize":
        result = materialize_images(args.version, args.index_sha, args.plan_sha, args.destination, verify_bytes=args.full)
    else:
        _, objects, meta = release_input(args.version, args.index_sha, args.plan_sha)
        real_dirs(args.destination.absolute())
        audit_output(args.destination.absolute(), objects, meta, full=args.full)
        result = {"audit": "passed", "version": args.version, "image_objects": len(objects), "image_leaves": len(meta)}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()

