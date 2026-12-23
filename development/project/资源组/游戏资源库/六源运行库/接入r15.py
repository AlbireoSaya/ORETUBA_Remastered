"""Admit the r15 compatibility-r02 pair into the one formal file pool."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from 成对组包 import check_prelude
from 图像闭包 import (LIB, ROOT, INPUT, RELEASES, hard_link, identity, load, open_plan,
                    real_dirs, real_relative, release_input, verify_hash, verify_png)
from 接入r14 import INDEX as OLD_INDEX, PLAN as OLD_PLAN, PRELUDE as OLD_PRELUDE

INDEX = "44482ea1fea406e758a5aaff27f1c78b98c9029f013e498d19b632b9f2d85838"
PLAN = "b29946ba0c82c3ce1a7d147719066fe9216afebf118d838f8ad8c38d629b21a3"
PRELUDE = "23a2dfca0d16ef829bab8f8e20351c509790ef023cd0b0a42cf5cb37d0e1cf6d"
ADOPTION = "ddf7daf445553c2d333d7171788f9ff30d3bf2643fef2fc2d94a757068191d0c"
RESTORE = "d5e8b1eb12aeb0d91e0f9751529035f048873e8f64fb2e3a1c3b0cc1dfde69eb"
COMPAT_DELTA = "0c44d2949571aa4f3acfefcb5d53332ff200600315745a734385fca52ef80da0"
UPSTREAM = INPUT / "联合投影-r15-兼容-r02"


def admit():
    destination = RELEASES / "r15"
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("r15 is already frozen")
    previous, prior, _ = release_input("r14", OLD_INDEX, OLD_PLAN)
    previous_manifest = load(previous / "release.json")
    assert previous_manifest["prelude_index_sha256"] == OLD_PRELUDE
    public, companion = UPSTREAM / "image-library", UPSTREAM / "prelude-image-admission"
    plan_path = public / "portable-objects-plan.json"
    receipt_path = public / "r15-adoption-receipt.json"
    verify_hash(receipt_path, ADOPTION)
    receipt = load(receipt_path)
    assert receipt["schema"] == "wingless-r15-paired-image-acceptance/1"
    fixed = receipt["fixed_inputs"]
    assert (fixed["r14_public"], fixed["r14_portable"], fixed["r14_prelude"]) == (OLD_INDEX, OLD_PLAN, OLD_PRELUDE)
    compat = receipt["r15_compat_r02"]
    assert (compat["unchanged_portable_plan_sha256"], compat["delta_compat_sha256"], compat["prior_aliases"],
            compat["new_raw_aliases"], receipt["narrow_background_old_descriptors"]) == (PLAN, COMPAT_DELTA, 14, 4, 18)
    assert receipt["exact_changes"] == {"PSV_actor":797,"Prelude_stage":3,"cross_name_native_background":29,"inactive_gallery":4}
    assert receipt["Vita_remaining_native_uses"] == 114
    objects, main = open_plan(public / "index.json", plan_path, INDEX, PLAN)
    side, registry, shared = check_prelude(companion, PRELUDE, objects)
    side_index = load(companion / "index.json")
    for field in ("recovered_historical_2x","r12_hiy03i_paired","r13_exact_image_pair","r14_platform_view_pair","r15_cross_name_view_pair"):
        assert side_index[field]["picture_library_sha256"] == INDEX
    assert side_index["r15_cross_name_view_pair"]["exact_bg39a_slots"] == 3
    assert (len(objects),len(main),len(side),shared) == (4198,770,63,739)
    for leaf, sha in main.items():
        verify_hash(public / leaf, sha)
    assert main[Path("platform-view-restore.json")] == RESTORE
    table = load(public / "platform-view-restore.json")
    assert table["schema"] == "wingless-r14-platform-view-restore/1"
    assert table["works_only_after_verified_saved_source_and_visual_channel"]
    assert table["rejects_asset_key_without_a_verified_source_channel"]
    assert table["r15_raw_stage_restore"]["delta_sha256"] == COMPAT_DELTA and len(table["aliases"]) == 18
    old_forms = set()
    for alias in table["aliases"]:
        target = alias["target"]
        assert all(target[k] == objects[target["sha256"]][k] for k in ("path","bytes","raster_size"))
        key = (alias["source"], alias["asset_key"], alias["old_sha256"])
        assert key not in old_forms and alias["channels"] and alias["original_producers"]
        assert alias["old_sha256"] not in objects
        old_forms.add(key)
    assert sum("old_descriptor_catalog_evidence" in alias for alias in table["aliases"]) == 4
    index = load(public / "index.json")
    old_index = load(previous / "runtime/index.json")
    archived = load(public / index["r09_non_dispatch_queries"]["file"])["items"]
    old_archive = load(previous / "runtime" / old_index["r09_non_dispatch_queries"]["file"])["items"]
    assert len(archived) == receipt["total_archival_lookups"] == 1066
    assert set(old_archive) <= set(archived) and len(set(archived) - set(old_archive)) == 4
    assert all(archived[uid]["runtime_lookup_admitted"] is False for uid in old_archive)
    new_archive_ids = set(archived) - set(old_archive)
    assert new_archive_ids == {"2183","2242","4053","4112"}
    for uid in new_archive_ids:
        row = archived[uid]
        assert row.get("runtime_lookup_admitted") is not True and row["lookup_only"] and row["held_no_current_consumer"]
        assert row["request"]["role"] == "gallery_viewer_layer"
    added, retired = set(objects) - set(prior), set(prior) - set(objects)
    assert added == set(receipt["added"]) and retired == set(receipt["retirements"])
    assert (len(added),len(retired)) == (2,181)
    assert sum(objects[sha]["bytes"] for sha in added) == receipt["new_bytes"]
    assert sum(prior[sha]["bytes"] for sha in retired) == receipt["retired_bytes"]
    assert set(receipt["verifications_png_sha_size_raster"]) == set(objects)
    assert all((LIB / prior[sha]["path"]).is_file() for sha in retired)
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
    with TemporaryDirectory(prefix="r15-", dir=RELEASES) as temporary:
        stage = Path(temporary) / "release"
        hard_link(plan_path, stage / "portable-objects-plan.json")
        for leaf in main:
            hard_link(public / leaf, stage / "runtime" / leaf)
        for leaf in (*side, registry):
            hard_link(companion / leaf, stage / "prelude" / leaf)
        links = 0
        for sha, origin in wanted.items():
            target = LIB / objects[sha]["path"]
            if target.exists():
                if identity(target) != identity(origin):
                    raise ValueError(f"existing file identity differs: {sha}")
            else:
                hard_link(origin, target)
                links += 1
        manifest = {
            "schema":"wingless-formal-image-closure/1","version":"r15","variant":"compatibility-r02",
            "index_sha256":INDEX,"plan_sha256":PLAN,"prelude_index_sha256":PRELUDE,"companion_required":True,
            "adoption_receipt_sha256":ADOPTION,"portable_objects":len(objects),"runtime_metadata_files":len(main),
            "prelude_runtime_metadata_files":len(side),"prelude_picture_shas_in_common_pool":shared,
            "platform_view_restore_sha256":RESTORE,"old_background_compatibility_records":18,"r15_raw_restore_delta_sha256":COMPAT_DELTA,
            "required_ot_eye_program_sha256":previous_manifest["required_ot_eye_program_sha256"],
            "otr_23a_service_cas_only":previous_manifest["otr_23a_service_cas_only"],
            "exact_changes":receipt["exact_changes"],"new_hardlinks_to_pool":links,"media_bytes_copied":0,
            "new_admitted_objects":[{"sha256":sha,"file":objects[sha]["path"],"source":origin.relative_to(ROOT).as_posix()}
                                    for sha,origin in wanted.items()],
            "historical_r14_only_objects":sorted(retired),"formal_pool_only_for_future_staging":True,
        }
        (stage / "release.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n", encoding="utf-8")
        stage.rename(destination)
    return manifest


if __name__ == "__main__":
    d = admit()
    print(json.dumps({k:d[k] for k in ("portable_objects","runtime_metadata_files","prelude_runtime_metadata_files",
                                      "old_background_compatibility_records","new_hardlinks_to_pool")},ensure_ascii=False),flush=True)
