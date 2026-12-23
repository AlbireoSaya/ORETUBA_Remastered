"""Stage fixed image data, Prelude and source companions from the permanent pool only."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from 成对组包 import check_prelude
from 图像闭包 import LIB, RELEASES, hard_link, identity, load, open_plan, real_dirs, real_relative, verify_hash, verify_png, walk

PUBLIC = Path("formal_data/image-library")
PRELUDE = Path("formal_data/prelude-image-admission")
NP = Path("np-media/index.json")
PRELUDE_TITLE = Path("formal_data/prelude-chapter-finish/source-admission.json")
REQUIRED_PUBLIC = ("retired_portrait_recipes", "r16_pc_native_portrait_overlay", "r17_pc_receipt_history")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def checked_tables(root, data):
    plan = root / "portable-objects-plan.json"
    index = root / "metadata" / PUBLIC / "index.json"
    real_dirs(index.parent)
    objects, runtime_base = open_plan(index, plan, data["index_sha256"], data["plan_sha256"])
    paths = {real_relative(name): sha for name, sha in data["metadata"].items()}
    require(len(paths) == len(data["metadata"]), "Two manifest rows share one file name")
    for path, sha in runtime_base.items():
        require(paths.get(PUBLIC / path) == sha, f"Missing or different main metadata {path}")
    index_data = load(index)
    for field in REQUIRED_PUBLIC:
        exact = index_data[field]
        require(paths.get(PUBLIC / real_relative(exact["file"])) == exact["sha256"], f"Wrong runtime recipe companion {field}")
    prelude = root / "metadata" / PRELUDE
    real_dirs(prelude)
    calls, registry, article_objects = check_prelude(prelude, data["prelude_index_sha256"], objects)
    for path, sha in calls.items():
        require(paths.get(PRELUDE / path) == sha, f"Wrong Prelude file {path}")
    pi = load(prelude / "index.json")
    for tag, entry in pi.items():
        if isinstance(entry, dict) and "picture_library_sha256" in entry:
            require(entry["picture_library_sha256"] == data["index_sha256"], f"Wrong Prelude cross-pin {tag}")
    portrait = pi["r17_master_rebase_pair"]
    require(paths.get(NP) == portrait["np_index_sha256"] and
            paths.get(PUBLIC / "pc-native-portraits-r16.json") == portrait["pc_sidecar_sha256"], "Paired actor and Prelude manifests disagree")
    title = pi["prelude_title_logo_shared_view"]
    service = pi["prelude_chapter_finish_runtime"]
    recorded_title = PRELUDE / real_relative(title["file"])
    require(paths.get(PRELUDE_TITLE) == paths.get(recorded_title) == title["sha256"] == service["source_admission_sha256"] and
            paths.get(PRELUDE / real_relative(service["file"])) == service["sha256"], "Actual title and its registry leaf disagree")
    title_data = load(root / "metadata" / recorded_title)
    require(title_data["library_sha256"] == data["index_sha256"] and title["bindings"] == len(title_data["bindings"]) == 61,
            "Wrong title object contract")
    for entry in title_data["bindings"].values():
        p = entry["part"]
        physical = objects[p["sha256"]]
        require(all(p[k] == physical[k] for k in ("path", "bytes", "raster_size")), "Title image falls outside the paired pool")
    for path, sha in paths.items():
        real_dirs((root / "metadata" / path).parent)
        verify_hash(root / "metadata" / path, sha)
    require(len(objects) == data["portable_objects"] and len(calls) == 63 and article_objects == 685,
            "Incomplete physical or Prelude execution closure")
    require((root / "metadata" / PRELUDE / registry).is_file(), "Permanent Prelude validation inventory missing")
    return objects, paths


def open_pair(version, release_sha):
    require(version in ("r21", "r22"), "This tool accepts the two fixed pair variants only")
    root = RELEASES / version
    real_dirs(root)
    verify_hash(root / "paired-snapshot.json", release_sha)
    doc = load(root / "paired-snapshot.json")
    require(doc["schema"] == "wingless-tested-window-image-pair/1" and doc["version"] == version
            and doc["activation"] is False and doc["development_current_changed"] is False, "Wrong isolated permanent pair")
    objects, paths = checked_tables(root, doc)
    return root, doc, objects, paths


def image_sources(objects, full):
    for row in objects.values():
        rel = real_relative(row["path"])
        source = LIB / rel
        verify_png(source, row, full=full)
        yield PUBLIC / rel, source


def audio_sources(doc):
    for relative, row in doc["exact_audio_additions"].items():
        sha = row["sha256"]
        require(relative == f"formal_data/media/{sha[:2]}/{sha}.ogg" and row["object"] == f"objects/{sha[:2]}/{sha}.ogg",
                "Exact sound file leaves the permanent pool")
        source = LIB / real_relative(row["object"])
        real_dirs(source.parent)
        verify_hash(source, sha)
        require(source.stat().st_size == row["bytes"], "Wrong exact sound length")
        yield real_relative(relative), source


def materialize(root, doc, objects, paths, destination, full):
    if destination is None:
        raise ValueError("A new destination is required")
    destination = destination.absolute()
    real_dirs(destination.parent)
    require(destination.parent.is_dir() and destination.parent.stat().st_dev == LIB.stat().st_dev
            and not destination.exists() and not destination.is_symlink(), "Destination must be a new path on the permanent library volume")
    with TemporaryDirectory(prefix="paired-formal-media-", dir=destination.parent) as tmp:
        stage = Path(tmp) / "pair"
        for rel in paths:
            hard_link(root / "metadata" / rel, stage / rel)
        for rel, source in image_sources(objects, full):
            hard_link(source, stage / rel)
        for rel, source in audio_sources(doc):
            hard_link(source, stage / rel)
        audit(root, doc, objects, paths, stage, False)
        stage.rename(destination)


def audit(root, doc, objects, paths, destination, full):
    if destination is None:
        raise ValueError("An existing materialized destination is required")
    destination = destination.absolute()
    real_dirs(destination)
    payloads = dict(image_sources(objects, full)) | dict(audio_sources(doc))
    require({p.relative_to(destination) for p in walk(destination)} == paths.keys() | payloads.keys(), "Unexpected destination files or missing pair member")
    for rel, sha in paths.items():
        verify_hash(destination / rel, sha)
    for rel, original in payloads.items():
        require(identity(destination / rel) == identity(original), f"Destination was not read from the permanent pool: {rel}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("describe", "materialize", "audit"))
    parser.add_argument("--version", choices=("r21", "r22"), required=True)
    parser.add_argument("--release-sha", required=True)
    parser.add_argument("--destination", type=Path)
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    root, doc, objects, paths = open_pair(args.version, args.release_sha)
    if args.mode == "describe":
        if args.full:
            for _ in image_sources(objects, True):
                pass
        for _ in audio_sources(doc):
            pass
    else:
        action = materialize if args.mode == "materialize" else audit
        action(root, doc, objects, paths, args.destination, args.full)
    print(json.dumps({"version": args.version, "scope": doc["scope"], "image_files": len(objects), "metadata_files": len(paths),
                      "exact_ogg": len(doc["exact_audio_additions"]), "from_permanent_pool_only": True,
                      "payload_bytes_copied": 0, "verified_full_png_sha": args.full}, ensure_ascii=False))


if __name__ == "__main__":
    main()
