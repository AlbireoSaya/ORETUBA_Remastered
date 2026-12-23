"""Admit the frozen r13 pair into the same formal object pool without moving current."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from 图像闭包 import (
    LIB, ROOT, INPUT, RELEASES, load, verify_hash, verify_png, real_dirs, real_relative,
    identity, hard_link, open_plan, release_input,
)
from 成对组包 import check_prelude
from 接入r12 import INDEX as OLD_INDEX, PLAN as OLD_PLAN, PRELUDE as OLD_SIDE, ADOPTION as OLD_ADOPTION

UPSTREAM=INPUT/"联合投影-r13"
INDEX="bcef5f1e95450f4c5d54c3c261d7e833f67e975f4ef2266b1e7b241cd760a063"
PLAN="25273922b2997d0de0b6756b47e1b6a149bc3d2e3a427961c4f37077b20e1b6f"
PRELUDE="96a6a0eab0570e655c840eea2b76c46e0140870a714d6582631a2f8148e8b38d"
ADOPTION="8a18c59cd13648b173202c98b2026084adcf071b5f96463cc30cd094c5912227"
EYE_PROGRAM="90801b65687b71b6b0ab9d098d00954359026bc09ea5238ac3bc8996f9da7314"


def admit():
    destination=RELEASES/"r13"
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("r13 is already frozen")
    old, prior, _=release_input("r12",OLD_INDEX,OLD_PLAN)
    src, prelude=UPSTREAM/"image-library",UPSTREAM/"prelude-image-admission"
    plan=src/"portable-objects-plan.json"
    receipt=src/"r13-adoption-receipt.json"
    verify_hash(receipt,ADOPTION)
    proof=load(receipt)
    assert proof["schema"]=="wingless-r13-paired-image-acceptance/1"
    mark=proof["fixed_r12"]
    assert (mark["index"],mark["portable"],mark["prelude"],mark["receipt"])==(OLD_INDEX,OLD_PLAN,OLD_SIDE,OLD_ADOPTION)
    verify_hash(old/"runtime/restore-aliases.json",mark["restore"])
    assert proof["input_packets"]["eye_program"]==EYE_PROGRAM
    assert proof["source_identity_scan"]["original_full_identities"]==4000
    assert not proof["source_identity_scan"]["full_identities_with_different_phys_rasters"]
    bodies, main=open_plan(src/"index.json",plan,INDEX,PLAN)
    side, registry, n=check_prelude(prelude,PRELUDE,bodies)
    assert load(prelude/"index.json")["recovered_historical_2x"]["picture_library_sha256"]==INDEX
    assert len(main)==769 and len(side)==63 and n==739
    added, retired=set(bodies)-set(prior),set(prior)-set(bodies)
    assert (len(bodies),len(added),len(retired))==(4385,7,10)
    assert proof["full_picture_bodies"]==len(bodies) and added==set(proof["new"]) and retired==set(proof["removed"])
    assert set(proof["verifications_png_sha_size_raster"])==set(bodies)
    service=proof["otr_23a_service_cas_only"]
    assert service["activation_bindings_created"]==0 and service["ordinary_scene_shards_changed"]==0
    service_sha=service["part"]["sha256"]
    assert service_sha in added and service["exact_consumer"]["use_id"]==696925
    for leaf,sha in main.items():
        verify_hash(src/leaf,sha)
    wanted={}
    for sha in sorted(added):
        row=bodies[sha]
        assert len(row["source_locations"])==1
        origin=ROOT/real_relative(row["source_locations"][0])
        verify_png(origin,row,full=True)
        wanted[sha]=origin
    for sha in sorted(set(bodies)-added):
        verify_png(LIB/bodies[sha]["path"],bodies[sha])
    assert all((LIB/prior[sha]["path"]).is_file() for sha in retired)
    real_dirs(RELEASES)
    with TemporaryDirectory(prefix="admit-r13-",dir=RELEASES) as scratch:
        stage=Path(scratch)/"release"
        hard_link(plan,stage/"portable-objects-plan.json")
        for leaf in main:
            hard_link(src/leaf,stage/"runtime"/leaf)
        for leaf in (*side,registry):
            hard_link(prelude/leaf,stage/"prelude"/leaf)
        created=0
        for sha,origin in wanted.items():
            target=LIB/bodies[sha]["path"]
            if target.exists():
                if identity(target)!=identity(origin):
                    raise ValueError(f"same hash has an independent physical entity: {sha}")
            else:
                hard_link(origin,target)
                created+=1
        manifest={
            "schema":"wingless-formal-image-closure/1","version":"r13","index_sha256":INDEX,"plan_sha256":PLAN,
            "prelude_index_sha256":PRELUDE,"companion_required":True,"adoption_receipt_sha256":ADOPTION,
            "portable_objects":len(bodies),"runtime_metadata_files":len(main),"prelude_runtime_metadata_files":len(side),
            "prelude_picture_shas_in_common_pool":n,"required_ot_eye_program_sha256":EYE_PROGRAM,
            "otr_23a_service_cas_only":{"candidate_sha256":service_sha,"ordinary_new_activation_bindings":0,
                                       "source_use_id":service["exact_consumer"]["use_id"]},
            "new_hardlinks_to_pool":created,"media_bytes_copied":0,
            "new_admitted_objects":[{"sha256":sha,"file":bodies[sha]["path"],"source":path.relative_to(ROOT).as_posix()}
                                    for sha,path in wanted.items()],
            "historical_r12_only_objects":sorted(retired),"formal_pool_only_for_future_staging":True,
        }
        (stage/"release.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        stage.rename(destination)
    return {k:manifest[k] for k in ("version","portable_objects","new_hardlinks_to_pool",
                                   "prelude_picture_shas_in_common_pool","required_ot_eye_program_sha256")}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    print(json.dumps(admit(),ensure_ascii=False),flush=True)

