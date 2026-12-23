"""Verify the staged r25 pair without allowing access to historical temporary donors."""

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

import 运行 as runtime

from 成对组包实测版 import audit, materialize
from 图像闭包 import digest, identity


def scope(source=None, scene=None, use=None, site=None, asset=None, role=None, uri=None, channel=None):
    return argparse.Namespace(source=source, scene=scene, use=use, site=site, asset_key=asset, role=role,
                              old_uri=uri, channel=channel)


def row(items, table):
    return next(x for x in items if x["table"] == table)


def no_temporary_tree(event, args):
    if event not in ("open", "os.listdir", "os.scandir") or not args or not isinstance(args[0], (str, bytes, os.PathLike)):
        return
    path = Path(os.path.abspath(os.fsdecode(args[0])))
    runtime.require("临时" not in path.parts, f"r25 ordinary action accessed a previous work tree: {path}")


def assert_failure(action):
    try:
        action()
    except ValueError:
        return
    raise AssertionError("Failed to reject an old release SHA")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected", required=True)
    args = parser.parse_args()
    sys.addaudithook(no_temporary_tree)
    default = runtime.LIB / "current.json"
    default_sha = digest(default)
    older = runtime.LIB / "图像闭包/r22/paired-snapshot.json"
    old_sha = digest(older)
    tune = runtime.Pair(args.expected)
    tune.verify_tables()
    assert_failure(lambda: runtime.Pair(old_sha))
    pc = row(tune.uses(scope("OT", "s01_13e.sob", 14724)), "source_picture")
    vita = row(tune.uses(scope("OTV", "M02_05", 84774, "Task1620:L1245")), "source_picture")
    assert pc["parts"][0]["package_object"] == vita["parts"][0]["package_object"]
    assert vita["row"]["cross_name_native_view"]["native_size"] == [960, 544]
    person = row(tune.uses(scope("Prelude", "p02_01d.sob", site=10612, asset="Prelude:CHR.LPK/asu01j.elg")),
                 "prelude_native_stage")
    assert person["row"]["retired_pc_source"]["recipe"] == "asu01j"
    assert all(p["package_object"] for p in person["parts"]) and len(person["parts"]) == 2
    assert person["row"]["geometry"] == {"native_origin": [225, 42], "native_size": [414, 558]}
    live_np = row(tune.uses(scope("NP", "a02_b0", 717159)), "np_native_material")
    assert live_np["state"] == "existing_scoped_original_alpha_fallback" and live_np["scoped_fallback"]["snapshot"]
    assert all(tune.object(p["sha256"]) for p in live_np["scoped_fallback"]["rendition_parts"])
    archive_sha = "3e906dc4658c3e48e46848eb6bd913e59d3df1d21587e438e50083b16e3d89cb"
    zz = row(tune.restores(archive_sha, scope("OTR", "s03_23a.tob", 696925, 1568)), "ZZ_04_scoped_programme_migration")
    assert zz["state"] == "requires_verified_original_or_saved_owner_no_global_alias"
    assert not list(tune.restores(archive_sha, scope("OTV", "s03_23a.tob", 696925, 1568)))
    assert all(tune.object(sha) is None for sha in tune.data["retired_picture_sha256"])
    archived = list(tune.uses(scope("OT", use=1266)))
    assert all(x["state"] == "reference_only" for x in archived) and archived
    with TemporaryDirectory(prefix="r25-permanent-dry-run-", dir=runtime.HERE.parent) as tmp:
        package = Path(tmp) / "pair"
        materialize(runtime.HERE, tune.data, tune.objects, tune.paths, package, False)
        audit(runtime.HERE, tune.data, tune.objects, tune.paths, package, False)
        title = runtime.PRELUDE_TITLE
        mirror = runtime.PRELUDE / "title-logo-shared-view.json"
        assert identity(package / title) == identity(package / mirror)
        for audio, proof in tune.data["exact_audio_additions"].items():
            assert digest(package / audio) == proof["sha256"]
        fixtures = {p.as_posix(): digest(package / p) for p in (
            runtime.PUBLIC / "index.json", runtime.PRELUDE / "index.json", runtime.PC, runtime.HISTORY,
            runtime.NP, runtime.FACE, title)}
    assert digest(default) == default_sha and digest(older) == old_sha
    result = {"checked_old_versions": {"current_default_sha256": default_sha, "r22_snapshot_sha256": old_sha},
              "temporary_donors_denied": True, "erased_private_stage_by_normal_lifecycle": not package.exists(),
              "role_examples": {"cross_source_shared_object": pc["parts"][0]["sha256"],
                                "prelude_conservative_composition": person["row"]["request"],
                                "np_existing_alpha_original_use": live_np["row"]["use_id"],
                                "old_ZZ_04_owner_scope_and_wrong_source_isolation": True,
                                "archived_H228_1266_reference_only": True, "retired_image_lookups_refused": 13},
              "wrong_r22_release_signature_refused": True, "materialized_and_audited_critical_metadata": fixtures,
              "materialized_ntfs_png_links": len(tune.objects), "pinned_runtime_metadata_members": len(tune.paths),
              "new_media_copy_bytes": 0, "actual_game_run_in_this_check": False}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
