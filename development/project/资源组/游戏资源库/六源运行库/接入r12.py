"""Admit only the signed r12 image/Prelude closure into the formal shared pool."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from 图像闭包 import (
    LIB, ROOT, INPUT, RELEASES, load, verify_hash, verify_png, real_dirs, real_relative,
    identity, hard_link, open_plan, release_input,
)
from 成对组包 import check_prelude
from 接入r11 import INDEX as OLD_INDEX, PLAN as OLD_PLAN, PRELUDE as OLD_PRELUDE, RECEIPT as OLD_RECEIPT

UPSTREAM = INPUT / "联合投影-r12"
INDEX = "89de38cffa99964ebb30b9577a626d94c5f2c1857d3702fc5734d24975a9f665"
PLAN = "0b782c140018edff464d7af20a2f51218e7fd582f7a82f85197e15dcd7d7c17c"
PRELUDE = "31d27d169598e32ac16903510d5f14a17665cf4e7ac0c7060d953d806f8e7406"
ADOPTION = "28a51df19682c01d7c671e8019574372d1508cdb00cca152bf99e6966154b729"
COMPARISON = "6500da5962bca868b6cf5b8a1629a8129e11771c10fc61086218d82b0ea59640"
OT_PROGRAM = "02d39fac2245231408d08a95f83efd0362cf70e589016681338b357bd5933ab7"


def admit():
    dst = RELEASES / "r12"
    if dst.exists() or dst.is_symlink():
        raise FileExistsError("r12 is already frozen")
    _, prior, _ = release_input("r11",OLD_INDEX,OLD_PLAN)
    src = UPSTREAM / "image-library"
    prelude = UPSTREAM / "prelude-image-admission"
    plan = src / "portable-objects-plan.json"
    receipt = src / "r12-adoption-receipt.json"
    verify_hash(receipt,ADOPTION)
    accepted = load(receipt)
    assert accepted["schema"] == "wingless-r12-combined-six-source-image-readback/1"
    base = accepted["base_inputs"]
    assert (base["index"],base["portable"],base["prelude"],base["readback"]) == (OLD_INDEX,OLD_PLAN,OLD_PRELUDE,OLD_RECEIPT)
    assert accepted["waiting_ot_runtime_program"] == OT_PROGRAM
    audit = INPUT / "验收/r12-originals-and-crops-both-indexes.json"
    verify_hash(audit,COMPARISON)
    measured = load(audit)
    assert (measured["image_index_sha256"],measured["prelude_index_sha256"]) == (INDEX,PRELUDE)
    assert measured["compared_originals"] == 4003 and not measured["multi_target_originals"] and not measured["multi_raster_originals"]
    bodies, main = open_plan(src / "index.json",plan,INDEX,PLAN)
    assert load(prelude / "index.json")["recovered_historical_2x"]["picture_library_sha256"] == INDEX
    side, side_registry, n = check_prelude(prelude,PRELUDE,bodies)
    assert n == 740 and len(side) == 63 and len(main) == 769
    added, retired = set(bodies) - set(prior), set(prior) - set(bodies)
    assert (len(bodies),len(added),len(retired)) == (4388,102,124)
    assert (accepted["current_r12_count"],accepted["added_bodies"]) == (4388,102) and set(accepted["retired_objects"]) == retired
    assert set(accepted["verifications_png_sha_size_raster"]) == set(bodies)
    for leaf, sha in main.items():
        verify_hash(src / leaf,sha)
    admitted = {}
    for sha in sorted(added):
        row = bodies[sha]
        if len(row["source_locations"]) != 1:
            raise ValueError(f"new body has an ambiguous approved source: {sha}")
        source = ROOT / real_relative(row["source_locations"][0])
        verify_png(source,row,full=True)
        admitted[sha] = source
    for sha in sorted(set(bodies) - added):
        verify_png(LIB / bodies[sha]["path"],bodies[sha])
    assert all((LIB / prior[sha]["path"]).is_file() for sha in retired)
    real_dirs(RELEASES)
    with TemporaryDirectory(prefix="admit-r12-",dir=RELEASES) as scratch:
        stage = Path(scratch) / "release"
        hard_link(plan,stage / "portable-objects-plan.json")
        for leaf in main:
            hard_link(src / leaf,stage / "runtime" / leaf)
        for leaf in (*side,side_registry):
            hard_link(prelude / leaf,stage / "prelude" / leaf)
        created = 0
        for sha, original in admitted.items():
            path = LIB / bodies[sha]["path"]
            if path.exists():
                if identity(path) != identity(original):
                    raise ValueError(f"same hash has an independent physical entity: {sha}")
            else:
                hard_link(original,path)
                created += 1
        record = {
            "schema":"wingless-formal-image-closure/1","version":"r12","index_sha256":INDEX,
            "plan_sha256":PLAN,"prelude_index_sha256":PRELUDE,"companion_required":True,
            "adoption_receipt_sha256":ADOPTION,"joint_audit_sha256":COMPARISON,
            "portable_objects":len(bodies),"runtime_metadata_files":len(main),
            "prelude_runtime_metadata_files":len(side),"prelude_picture_shas_in_common_pool":n,
            "required_ot_eye_program_sha256":OT_PROGRAM,"program_release_acceptance":"pending actual package",
            "new_hardlinks_to_pool":created,"media_bytes_copied":0,
            "new_admitted_objects":[{"sha256":sha,"file":bodies[sha]["path"],"source":f.relative_to(ROOT).as_posix()}
                                    for sha,f in admitted.items()],
            "historical_r11_only_objects":sorted(retired),"formal_pool_only_for_future_staging":True,
        }
        (stage / "release.json").write_text(json.dumps(record,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        stage.rename(dst)
    return {key:record[key] for key in ("version","portable_objects","new_hardlinks_to_pool",
                                        "prelude_picture_shas_in_common_pool","required_ot_eye_program_sha256")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(admit(),ensure_ascii=False))


