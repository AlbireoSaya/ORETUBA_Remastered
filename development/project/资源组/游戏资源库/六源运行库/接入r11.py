"""Admit the signed r11 projection and assemble its coupled Godot image directories."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from 图像闭包 import (
    LIB, ROOT, INPUT, RELEASES, R10_INDEX, R10_PLAN, load, verify_hash, verify_png,
    real_dirs, real_relative, identity, hard_link, open_plan, release_input,
)

from 成对组包 import check_prelude, materialize_pair as assemble_pair

UPSTREAM = INPUT / "联合投影-r11"
INDEX = "ff97e47dc5a46c2acb17368dd46c80411f19b877d9008e678e7cbe043e1c9c03"
PLAN = "cfb31e893d964ab44cc9da098a84b2c199af57215f411ae6ee7348bccc00a1e1"
PRELUDE = "5c7feb469bff9397710d718a0930f470ae14e96bee945f36b555787b615578f8"
RECEIPT = "533f8e40df14b564789d04b98d9326294b88f157845071ae145c8017b77b544e"
JOINT_AUDIT = "e0be7a22c82c1fea66cfb7897debe09014920339ef79ad4527290471615fdab0"
PRELUDE_DIR = "prelude-image-admission"
IMAGE_DIR = "image-library"


def prelude_inputs(folder, index_sha, image_index_sha, objects):
    leaves, registry, count = check_prelude(folder,index_sha,objects)
    prelude = load(folder / "index.json")
    assert prelude["recovered_historical_2x"]["picture_library_sha256"] == image_index_sha
    assert len(leaves) == 63 and count == 739
    return leaves, registry, count


def admit():
    _, old, _ = release_input("r10", R10_INDEX, R10_PLAN)
    images = UPSTREAM / IMAGE_DIR
    prelude_source = UPSTREAM / PRELUDE_DIR
    plan = images / "portable-objects-plan.json"
    adoption = images / "r11-adoption-receipt.json"
    audit = INPUT / "验收/r11-originals-and-crops-both-indexes.json"
    verify_hash(adoption, RECEIPT)
    verify_hash(audit, JOINT_AUDIT)
    reviewed = load(audit)
    assert (reviewed["image_index_sha256"], reviewed["prelude_index_sha256"]) == (INDEX, PRELUDE)
    assert reviewed["compared_originals"] == 4028 and not reviewed["multi_target_originals"] and not reviewed["multi_raster_originals"]
    objects, metadata = open_plan(images / "index.json", plan, INDEX, PLAN)
    prelude_metadata, prelude_catalog_file, prelude_objects = prelude_inputs(prelude_source, PRELUDE, INDEX, objects)
    added, retired = set(objects) - set(old), set(old) - set(objects)
    proof = load(adoption)
    assert proof["base"] == R10_INDEX
    assert proof["closed_physical_bodies"] == len(objects) == 4410
    assert set(proof["closure_new_hashes"]) == added and len(added) == proof["new_body_count"] == 97
    assert set(proof["removed_sha256s"]) == retired and len(retired) == proof["removed_body_count"] == 143
    assert set(proof["verifications_png_sha_size_raster"]) == set(objects)
    for leaf, sha in metadata.items():
        verify_hash(images / leaf, sha)
    wanted = {}
    for sha in sorted(added):
        row = objects[sha]
        assert len(row["source_locations"]) == 1
        physical = ROOT / real_relative(row["source_locations"][0])
        verify_png(physical, row, full=True)
        wanted[sha] = physical
    for sha in sorted(set(objects) - added):
        verify_png(LIB / objects[sha]["path"], objects[sha])
    assert all((LIB / old[sha]["path"]).is_file() for sha in retired)
    target = RELEASES / "r11"
    if target.exists() or target.is_symlink():
        raise FileExistsError("r11 is already frozen")
    real_dirs(RELEASES)
    with TemporaryDirectory(prefix="admit-r11-", dir=RELEASES) as temp:
        root = Path(temp) / "release"
        hard_link(plan, root / "portable-objects-plan.json")
        for leaf in metadata:
            hard_link(images / leaf, root / "runtime" / leaf)
        for leaf in (*prelude_metadata, prelude_catalog_file):
            hard_link(prelude_source / leaf, root / "prelude" / leaf)
        created = 0
        for sha, original in wanted.items():
            dest = LIB / objects[sha]["path"]
            if dest.exists():
                if identity(dest) != identity(original):
                    raise ValueError(f"unexpected duplicate physical entity owns {sha}")
                verify_png(dest, objects[sha], full=True)
            else:
                hard_link(original, dest)
                created += 1
        manifest = {
            "schema": "wingless-formal-image-closure/1", "version": "r11",
            "index_sha256": INDEX, "plan_sha256": PLAN, "adoption_receipt_sha256": RECEIPT, "joint_audit_sha256": JOINT_AUDIT,
            "portable_objects": len(objects), "runtime_metadata_files": len(metadata),
            "companion_required": True, "prelude_index_sha256": PRELUDE,
            "prelude_runtime_metadata_files": len(prelude_metadata), "prelude_picture_shas_in_common_pool": prelude_objects,
            "new_hardlinks_to_pool": created, "media_bytes_copied": 0,
            "new_admitted_objects": [
                {"sha256": sha, "file": objects[sha]["path"], "source": path.relative_to(ROOT).as_posix()}
                for sha, path in wanted.items()
            ],
            "historical_r10_only_objects": sorted(retired),
            "formal_pool_only_for_future_staging": True,
        }
        (root / "release.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        root.rename(target)
    return {"admitted": "r11", "new_media_links": created, "image_objects": len(objects),
            "prelude_unique_existing_media": prelude_objects, "historical_only": len(retired), "media_bytes_copied": 0}


def materialize_pair(destination, image_sha, plan_sha, companion_sha, *, verify_bytes=False):
    if (image_sha, plan_sha, companion_sha) != (INDEX, PLAN, PRELUDE):
        raise ValueError("caller must pin both approved r11 indexes and the physical plan")
    result = assemble_pair("r11",destination,image_sha,plan_sha,companion_sha,verify_bytes=verify_bytes)
    return {**result,"retired_r10_objects_excluded":143}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("admit")
    part = modes.add_parser("materialize")
    part.add_argument("--destination", type=Path, required=True)
    part.add_argument("--index-sha", required=True)
    part.add_argument("--plan-sha", required=True)
    part.add_argument("--prelude-index-sha", required=True)
    part.add_argument("--full", action="store_true")
    args = parser.parse_args()
    receipt = (admit() if args.mode == "admit" else materialize_pair(
        args.destination, args.index_sha, args.plan_sha, args.prelude_index_sha, verify_bytes=args.full))
    print(json.dumps(receipt, ensure_ascii=False))
