"""Resolve and materialize a formally admitted paired image release."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from 图像闭包 import (
    LIB, load, verify_hash, real_dirs, real_relative, hard_link,
    release_input, materialize_images, audit_output, walk,
)

IMAGE_DIR = "image-library"
PRELUDE_DIR = "prelude-image-admission"


def check_prelude(folder, index_sha, objects):
    path = folder / "index.json"
    verify_hash(path, index_sha)
    index = load(path)
    if index["schema"] != "wingless-prelude-original-admission/1" or index["activation"]:
        raise ValueError("wrong Prelude index scope")
    rows_file = real_relative(index["objects"]["file"])
    verify_hash(folder / rows_file, index["objects"]["sha256"])
    registry = load(folder / rows_file)
    if registry["activation"]:
        raise ValueError("unexpected Prelude registry activation")
    active = {row["sha256"]: row for row in registry["objects"]}
    if len(active) != len(registry["objects"]) or len(active) != index["unique_objects"]:
        raise ValueError("Prelude registry disagrees with its pinned unique count")
    seen = set()
    leaves = {Path("index.json"): index_sha}
    for row in index["scenes"]:
        relative = real_relative(row["file"])
        if relative.parts[0] != "scenes" or relative.suffix != ".json" or relative in leaves:
            raise ValueError(f"bad Prelude shard path: {relative}")
        verify_hash(folder / relative, row["sha256"])
        shard = load(folder / relative)
        if (row["scene"],row["source_sha256"]) != (shard["scene"],shard["source_sha256"]) or shard["activation"]:
            raise ValueError(f"wrong Prelude original source shard: {relative}")
        leaves[relative] = row["sha256"]
        for call in shard.get("calls", {}).values():
            for entry in call["rows"]:
                for part in entry["parts"].values():
                    sha = part["sha256"]
                    main = objects.get(sha)
                    if not main or any(part.get(key) != main[key] for key in ("path","bytes","raster_size")):
                        raise ValueError(f"Prelude part not covered by main partition: {relative} / {sha}")
                    seen.add(sha)
    if seen != set(active) or len(leaves) != len(index["scenes"]) + 1:
        raise ValueError("Prelude source calls do not match their declared physical image set")
    for sha, row in active.items():
        if any(row.get(key) != objects[sha][key] for key in ("path","bytes","raster_size")):
            raise ValueError(f"Prelude registry part differs from main closure: {sha}")
    return leaves, rows_file, len(active)


def paired_inputs(version, index_sha, plan_sha, prelude_sha):
    root, objects, primary_meta = release_input(version, index_sha, plan_sha)
    manifest = load(root / "release.json")
    if manifest.get("companion_required") is not True or manifest.get("prelude_index_sha256") != prelude_sha:
        raise ValueError("caller must choose the pinned Prelude companion of this release")
    secondary_root = root / "prelude"
    real_dirs(secondary_root)
    secondary_meta, _, n = check_prelude(secondary_root, prelude_sha, objects)
    if n != manifest.get("prelude_picture_shas_in_common_pool") or len(secondary_meta) != manifest.get("prelude_runtime_metadata_files"):
        raise ValueError("paired manifest has a wrong companion count")
    return root, objects, primary_meta, secondary_meta, n


def materialize_pair(version, destination, index_sha, plan_sha, prelude_sha, *, verify_bytes=False):
    release, _, _, leaves, n = paired_inputs(version, index_sha, plan_sha, prelude_sha)
    folder = Path(destination).absolute()
    real_dirs(folder)
    if not folder.is_dir() or folder.stat().st_dev != LIB.stat().st_dev:
        raise ValueError("scope must be an existing physical formal_data directory on the formal library volume")
    if any((folder / name).exists() or (folder / name).is_symlink() for name in (IMAGE_DIR, PRELUDE_DIR)):
        raise FileExistsError("both paired destination directories must be new")
    with TemporaryDirectory(prefix="paired-image-", dir=folder) as tmp:
        stage = Path(tmp)
        main = materialize_images(version, index_sha, plan_sha, stage / IMAGE_DIR, verify_bytes=verify_bytes, _paired=True)
        for relative, sha in leaves.items():
            target = stage / PRELUDE_DIR / relative
            hard_link(release / "prelude" / relative, target)
            verify_hash(target, sha)
        (stage / IMAGE_DIR).rename(folder / IMAGE_DIR)
        try:
            (stage / PRELUDE_DIR).rename(folder / PRELUDE_DIR)
        except OSError:
            (folder / IMAGE_DIR).rename(stage / IMAGE_DIR)
            raise
    return {**main, "prelude_index_sha256":prelude_sha, "prelude_image_leaves":len(leaves),
            "prelude_media_from_shared_pool":n}


def inspect_pair(version, destination, index_sha, plan_sha, prelude_sha, *, verify_bytes=False):
    _, objects, main_meta, companion_meta, companion_objects = paired_inputs(version,index_sha,plan_sha,prelude_sha)
    scope = Path(destination).absolute()
    real_dirs(scope)
    audit_output(scope / IMAGE_DIR,objects,main_meta,full=verify_bytes)
    companion = scope / PRELUDE_DIR
    real_dirs(companion)
    found = {p.relative_to(companion) for p in walk(companion)}
    if found != companion_meta.keys():
        raise ValueError("installed Prelude file set disagrees with its paired closure")
    for leaf, sha in companion_meta.items():
        verify_hash(companion / leaf,sha)
    return {"projection":version,"image_objects":len(objects),"image_leaves":len(main_meta),
            "prelude_image_leaves":len(companion_meta),"prelude_media_from_shared_pool":companion_objects}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=("describe","materialize","audit"))
    parser.add_argument("--version",required=True)
    parser.add_argument("--index-sha",required=True)
    parser.add_argument("--plan-sha",required=True)
    parser.add_argument("--prelude-index-sha",required=True)
    parser.add_argument("--destination",type=Path)
    parser.add_argument("--full",action="store_true")
    args = parser.parse_args()
    if args.mode == "describe":
        _, rows, main, side, n = paired_inputs(args.version,args.index_sha,args.plan_sha,args.prelude_index_sha)
        result = {"projection":args.version,"image_objects":len(rows),"image_leaves":len(main),
                  "prelude_image_leaves":len(side),"prelude_media_from_shared_pool":n}
    else:
        if not args.destination:
            parser.error("materialization and audit require --destination")
        action = materialize_pair if args.mode == "materialize" else inspect_pair
        result = action(args.version,args.destination,args.index_sha,args.plan_sha,args.prelude_index_sha,
                        verify_bytes=args.full)
    print(json.dumps(result,ensure_ascii=False))


if __name__ == "__main__":
    main()
