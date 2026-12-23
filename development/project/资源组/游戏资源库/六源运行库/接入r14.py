"""Admit r14 into the existing formal pool and freeze its paired delivery closure."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from 图像闭包 import (
    LIB, ROOT, INPUT, RELEASES, hard_link, identity, load, open_plan,
    real_dirs, real_relative, release_input, verify_hash, verify_png,
)
from 成对组包 import check_prelude
from 接入r13 import INDEX as OLD_INDEX, PLAN as OLD_PLAN, PRELUDE as OLD_PRELUDE

UPSTREAM = INPUT / "联合投影-r14"
INDEX = "abac19002b3b7654739bde15ac345c5cb13c047d4d90b3356e84f53a1b1e2a61"
PLAN = "737108007fd91450c430afee6f21a6577550df630d8cbe37c2b593f43ab0da39"
PRELUDE = "1250e1c2bddbfd6b1e30d6fd0f7d06116dd457d154d172ae1edc541a27083f5b"
ADOPTION = "53edbb92a9a4d1b9c3c85e96dfff336b33dfb0f53c4280978cc47bc112378c46"
RESTORE = "cd217e1ac608c045c5ece151348fc0e1f03ef372d90b9be359dcee94d52f3e98"
QUALIFIED_SIZES = "ade470d7dabcfe6624e22b2cc719763b2a7659335179e43812f203c1b47d54f2"


def admit():
    destination = RELEASES / "r14"
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("r14 already admitted")
    older, prior, _ = release_input("r13", OLD_INDEX, OLD_PLAN)
    previous = load(older / "release.json")
    if previous["prelude_index_sha256"] != OLD_PRELUDE:
        raise ValueError("predecessor is not the frozen r13 pair")

    public, companion = UPSTREAM / "image-library", UPSTREAM / "prelude-image-admission"
    plan = public / "portable-objects-plan.json"
    receipt_path = public / "r14-adoption-receipt.json"
    verify_hash(receipt_path, ADOPTION)
    receipt = load(receipt_path)
    fixed = receipt["fixed_inputs"]
    assert receipt["schema"] == "wingless-r14-paired-image-acceptance/1"
    assert (fixed["public"], fixed["portable"], fixed["prelude"]) == (OLD_INDEX, OLD_PLAN, OLD_PRELUDE)
    assert receipt["exact_changes"] == {"Prelude_dispatch":3,"held_gallery":6,"otv_native_pose":47,"stage_background_or_cg":61}
    exact = receipt["native_identity_scan"]
    assert exact["original_full_identities"] == 4000 and not exact["full_identities_with_different_phys_rasters"]
    assert not exact["same_raster_multi_target_identities"]

    objects, primary = open_plan(public / "index.json", plan, INDEX, PLAN)
    secondary, registry, shared = check_prelude(companion, PRELUDE, objects)
    prelude_index = load(companion / "index.json")
    for field in ("recovered_historical_2x", "r12_hiy03i_paired", "r13_exact_image_pair", "r14_platform_view_pair"):
        assert prelude_index[field]["picture_library_sha256"] == INDEX
    assert prelude_index["r14_platform_view_pair"]["exact_bg44a_slots"] == 3
    assert shared == receipt["prelude_admission_objects"] == 739
    assert len(primary) == 770 and len(secondary) == 63
    assert primary[Path("platform-view-restore.json")] == RESTORE
    for leaf, signed in primary.items():
        verify_hash(public / leaf, signed)
    restore = load(public / "platform-view-restore.json")
    assert restore["schema"] == "wingless-r14-platform-view-restore/1"
    assert len(restore["aliases"]) == 7 and len(restore["op_parent_not_replaced_by_snapshot_alias"]) == 9
    assert restore["works_only_after_verified_saved_source_and_visual_channel"]
    assert restore["rejects_asset_key_without_a_verified_source_channel"]

    index, old_index = load(public / "index.json"), load(older / "runtime/index.json")
    archive = load(public / index["r09_non_dispatch_queries"]["file"])["items"]
    previous_archive = load(older / "runtime" / old_index["r09_non_dispatch_queries"]["file"])["items"]
    assert len(archive) == receipt["r13_archive_plus_gallery_count"] == 1062
    assert set(previous_archive) <= set(archive) and len(set(archive) - set(previous_archive)) == 6
    assert all(row["runtime_lookup_admitted"] is False for row in archive.values())
    added, retired = set(objects) - set(prior), set(prior) - set(objects)
    assert len(objects) == receipt["portable_objects"] == 4377
    assert added == set(receipt["added"]) and len(added) == 1
    assert retired == set(receipt["retirements"]) and len(retired) == 9
    assert sum(prior[sha]["bytes"] for sha in retired) == receipt["retired_bytes"]
    assert sum(objects[sha]["bytes"] for sha in added) == receipt["new_bytes"]
    assert set(receipt["verifications_png_sha_size_raster"]) == set(objects)
    assert all((LIB / prior[sha]["path"]).is_file() for sha in retired)
    proof_path = INPUT / "验收/confirmed-mixed-raster-pairs-r03.json"
    verify_hash(proof_path, QUALIFIED_SIZES)
    pairs = {row["lower"]["sha256"]: row["preferred"]["sha256"] for row in load(proof_path)["pairs"]}
    assert len(pairs) == 46 and not set(pairs) & objects.keys()
    assert retired == set(pairs) & prior.keys() and all(pairs[sha] in objects for sha in retired)
    wanted = {}
    for sha in sorted(added):
        row = objects[sha]
        source, = row["source_locations"]
        origin = ROOT / real_relative(source)
        verify_png(origin, row, full=True)
        wanted[sha] = origin
    for sha in sorted(set(objects) - added):
        verify_png(LIB / objects[sha]["path"], objects[sha])

    real_dirs(RELEASES)
    with TemporaryDirectory(prefix="r14-", dir=RELEASES) as scratch:
        stage = Path(scratch) / "release"
        hard_link(plan, stage / "portable-objects-plan.json")
        hard_link(proof_path, stage / "qualified-size-pairs.json")
        for leaf in primary:
            hard_link(public / leaf, stage / "runtime" / leaf)
        for leaf in (*secondary, registry):
            hard_link(companion / leaf, stage / "prelude" / leaf)
        linked = 0
        for sha, origin in wanted.items():
            target = LIB / objects[sha]["path"]
            if target.exists():
                if identity(target) != identity(origin):
                    raise ValueError(f"object already has a different file identity: {sha}")
            else:
                hard_link(origin, target)
                linked += 1
        manifest = {
            "schema":"wingless-formal-image-closure/1","version":"r14","index_sha256":INDEX,"plan_sha256":PLAN,
            "prelude_index_sha256":PRELUDE,"companion_required":True,"adoption_receipt_sha256":ADOPTION,
            "portable_objects":len(objects),"runtime_metadata_files":len(primary),"prelude_runtime_metadata_files":len(secondary),
            "prelude_picture_shas_in_common_pool":shared,"platform_view_restore_sha256":RESTORE,
            "qualified_size_pairs":{"file":"qualified-size-pairs.json","sha256":QUALIFIED_SIZES,
                                    "known_lowers_in_version":0,"confirmed_pairs":len(pairs)},
            "required_ot_eye_program_sha256":previous["required_ot_eye_program_sha256"],
            "r14_program_evidence":{"ot_op_patch_sha256":fixed["ot_op_patch"],"otv_program_sha256":fixed["otv_program"]},
            "otr_23a_service_cas_only":previous["otr_23a_service_cas_only"],
            "exact_changes":receipt["exact_changes"],"new_hardlinks_to_pool":linked,"media_bytes_copied":0,
            "new_admitted_objects":[{"sha256":sha,"file":objects[sha]["path"],"source":path.relative_to(ROOT).as_posix()}
                                    for sha,path in wanted.items()],
            "historical_r13_only_objects":sorted(retired),"formal_pool_only_for_future_staging":True,
        }
        (stage / "release.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n", encoding="utf-8")
        stage.rename(destination)
    return manifest


if __name__ == "__main__":
    print(json.dumps(admit(),ensure_ascii=False),flush=True)
