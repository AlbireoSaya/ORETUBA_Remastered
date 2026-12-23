"""Freeze r04 from the accepted r12 pair and Windows common-r07, leaving all old catalogs immutable."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory

import 编制原位索引 as gen
import 升级r03 as delta
from 入库实物 import LIB, INPUT, digest, load
from 图像闭包 import R01_CATALOG, RELEASES, release_input, verify_hash
from 成对组包 import paired_inputs
from 接入r11 import INDEX as OLD_INDEX, PLAN as OLD_PLAN
from 接入r12 import INDEX, PLAN, PRELUDE, OT_PROGRAM

R03_CATALOG = "4cd6343a91218103bd9e09f1b25d84ac659a4fb9c0dd34c3268d11249788ed44"
PCK = "f4d303ff517b1856d6fe48a1270736bedd59de511a075100eb4f735049f3279e"
PACKAGE = delta.PACKAGE.with_name("windows-common-r07")
EVIDENCE, AUDIT = delta.EVIDENCE, delta.AUDIT
RELEASE = LIB / "r04"
EXPECTED_MEDIA = {**delta.EXPECTED_KINDS,"image":4388}
EXPECTED_COMMON = {
    ("OT","admitted_rendition"):433,("OT","held_no_current_consumer"):7,
    ("OTA","admitted_rendition"):62,("OTA","held_no_current_consumer"):22,
    ("OTR","admitted_rendition"):22,("OTR","held_no_current_consumer"):4,
}
SQL = """CREATE TABLE image_r04_delta(
   lane TEXT NOT NULL, source TEXT NOT NULL, scene TEXT NOT NULL, row_key TEXT NOT NULL,
   request_json TEXT NOT NULL, old_status TEXT NOT NULL, new_status TEXT NOT NULL,
   old_parts_json TEXT NOT NULL, new_parts_json TEXT NOT NULL,
   PRIMARY KEY(lane,source,scene,row_key)
) WITHOUT ROWID;"""


def write_delta(db,lane,key,req,old_status,new_status,old_parts,new_parts):
    db.execute("INSERT INTO image_r04_delta VALUES (?,?,?,?,?,?,?,?,?)",(
        lane,req["source"],req["scene"],key,gen.encode(req),old_status,new_status,gen.encode(old_parts),gen.encode(new_parts)))


def assert_package(index):
    eye1 = EVIDENCE / "windows-common-r07-ot-native-eye-window-r01"
    eye2 = EVIDENCE / "windows-common-r07-ot-native-eye-window-r02"
    otr = INPUT / "实机-OTR联合旧档-r03/direct-r07"
    file = {
        "r07_pck":(PACKAGE/"Wingless.pck",PCK),
        "r07_build":(EVIDENCE/"windows-common-r07-build/receipt.json","ff868fcde7faa581ba96f965ec627033ecc0f7c8c496c86acb284dd7252c31da"),
        "r07_data":(EVIDENCE/"windows-common-r07-data.json","dc2404bd03cc9511112de9a5806fa962339c0ece471690d65b748bdce0a297a2"),
        "r07_physical":(AUDIT/"windows-common-r07-physical-media.json","9b17c17374a4dcd70cc24eb3136dd2c255e70ea5c2a6f33f08116d1bb9fbdfc5"),
        "r07_raster_native_solids":(AUDIT/"windows-common-r07-raster-and-native-solids.json","c1064daa494ebc3e074ef9f202310821df8b4b7db3d582e0dd4ced8ca2fd935e"),
        "r07_legacy_service_image_uris":(AUDIT/"windows-common-r07-legacy-service-image-uris.json","ac5aa2495dcf6c82f5e2764b47a4557175d95f3bb937a703db312668ff0cc58e"),
        "r07_originals_crops":(AUDIT/"windows-common-r07-originals-and-crops.json","c4b72ebaf1f97f2c1f8a43ece343e5a5f705e28f29010c6d22a054dc52a37c97"),
        "r07_embedded":(AUDIT/"windows-common-r07-embedded.json","0a291c5c5ca27ae2c43ce4b82473176eb598a84ae44e8d2a928f74f2192e5741"),
        "r07_ot_eye_program":(PACKAGE/"formal_data/presentation-ot-native-eyecatch-r01.json",OT_PROGRAM),
        "r07_otr_visual_r05":(PACKAGE/"formal_data/presentation-otr-live-visual-r05.json",None),
        "r07_otr_visual_r06":(PACKAGE/"formal_data/presentation-otr-live-visual-r06.json",None),
        "r07_window_s04_inputs":(eye1/"inputs.json","ab6a5ec31d1ea431152664d29767f7035d99d2e05856b21f47f2cd49dfc15c69"),
        "r07_window_s04_result":(eye1/"result.json","8bf166676e89f456ea533ef997755f54f8b0416c74310574b6d0e4b453827a0e"),
        "r07_window_s03_inputs":(eye2/"inputs.json","b49a85ad1f307c3ad9eead3abc7e526007eb221da02478615057b9ea0561aea8"),
        "r07_window_s03_result":(eye2/"result.json","6b11df616ce8387d54b6a4d2b6e88762cf91fc9ddda5ddd33dedaff54f8f04f5"),
        "r07_window_otr_inputs":(otr/"inputs.json","ed4629d46057358d1496349c3c412b8954766e08cfae0d58d52a58046a193cf0"),
        "r07_window_otr_result":(otr/"receipt.json","1f6829b7d81e3082bcdf8e56d265357c003e3e92567e7178fecc3b05861bb390"),
        "r07_window_otr_run":(otr/"run.json","b688bf15149b1eaddcf38e7a62f153993421e43e49dcb9418ef59ac6c1889d75"),
        "r12_assembly":(RELEASES/"r12/assembly-verification.json","d080ff8d4f0620507a107aa549b7a5533f00c3a2406ceb1977e0b7e594ba0d81"),
        "r03_catalog_predecessor":(LIB/"r03/catalog.sqlite3",R03_CATALOG),
    }
    pins={key:{"sha256":index.pin(key,p,wanted),"path":delta.baseline.root_rel(p)} for key,(p,wanted) in file.items()}
    d=lambda key:load(file[key][0])
    build=d("r07_build")
    assert build["output"]["Wingless.pck"]==PCK and all(s["exit"]==0 and not s["errors"] for s in build["steps"])
    pack=d("r07_data")
    assert (pack["image_index_sha256"],pack["image_plan_sha256"],pack["prelude_index_sha256"],pack["ot_native_eye_sha256"]) == (INDEX,PLAN,PRELUDE,OT_PROGRAM)
    assert pack["runtime_media_from_common_repository"]==36521
    physical=d("r07_physical")
    assert physical["passed"] and physical["expected_objects"]==4388
    assert not physical["known_variant_pairs_present"] and not physical["known_lower_variant_only"]
    originals=d("r07_originals_crops")
    assert (originals["package_sha256"],originals["image_index_sha256"],originals["prelude_index_sha256"]) == (PCK,INDEX,PRELUDE)
    assert originals["compared_originals"]==4003 and not originals["multi_target_originals"] and not originals["multi_raster_originals"]
    assert d("r07_raster_native_solids")["review"]==[]
    assert d("r07_embedded")["pck_sha256"]==PCK and not d("r07_embedded")["embedded_media"]
    for key,scene in (("s04","s04_03a.sob"),("s03","s03_03a.sob")):
        inputs, res = d(f"r07_window_{key}_inputs"), d(f"r07_window_{key}_result")
        assert inputs["pck"]==PCK and inputs["scene"]==res["expected_scene"]==scene
        assert res["checks"] and all(res["checks"].values())
    result=d("r07_window_otr_result")
    assert d("r07_window_otr_inputs")["pck_sha256"]==PCK and d("r07_window_otr_run")["pinned_bytes_unchanged"]
    assert result["ok"] and result["goal"]["scene"]=="s03c_06c.tob" and result["goal"]["step"]=="line-51"
    index.note("r07_package_evidence",pins)
    return pins


def restore_changes(index, aliases):
    db=index.db
    old=delta.note(db,"image_restore_aliases")
    assert all(aliases[key]==value for key,value in old.items())
    assert set(aliases)-set(old)=={"r12_hiy03i_old_geometry_guard","scoped_ota_recipe_reconnect_proofs"}
    ota=aliases["scoped_ota_recipe_reconnect_proofs"]
    guard=aliases["r12_hiy03i_old_geometry_guard"]
    assert len(ota)==10 and guard["native_origin"]==[176,53] and guard["native_size"]==[372,547]
    assert all(guard[k] for k in ("geometry_never_derived_from_raster_size","leave_old_native_on_missing_context",
                                  "require_source_and_original_scene_site_role_if_upgrading"))
    for proof in [*aliases["scoped_hd_aliases"],*ota]:
        req=proof["expected_request"]
        query=db.execute("""SELECT u.recipe_id,u.geometry_json,u.gate_json,u.original_identity
            FROM original_use u WHERE domain='image_r12' AND source=? AND scene=? AND use_id=? AND
            asset_key=? AND role=? AND site_json=? AND status='admitted_rendition'""",
            (req["source"],req["scene"],str(req["use_id"]),req["asset_key"],req["role"],gen.encode(req["site"]))).fetchall()
        assert len(query)==1,(req,query)
        recipe, geometry, gate, native=query[0]
        assert recipe and json.loads(gate)["requires_original_gate"]
        parts=dict(db.execute("SELECT slot,object_sha256 FROM recipe_part WHERE recipe_id=?",(recipe,)))
        if req["source"]=="OTR":
            assert proof["requires_verified_snapshot_origin"] and proof["requires_current_original_selection_gate"]
            assert req["use_id"]==702793 and parts=={"main":proof["target_sha256"]}
        else:
            assert req["source"]=="OTA" and proof["requires_scoped_original_foreground_reconnect"]
            assert proof["native_identity"]==guard["native_asset_identity"]==native
            assert proof["old_png_sha256"]==guard["old_png_sha256"]
            native_meta=json.loads(geometry)
            assert proof["original_native_geometry"]=={k:native_meta[k] for k in ("native_origin","native_size")}
            binding=proof["binding"]
            assert parts=={p["role"]:p["sha256"] for p in binding["parts"]}
            operation,composition=db.execute("SELECT operation,composition_json FROM recipe WHERE recipe_id=?",(recipe,)).fetchone()
            assert operation==binding["operation"] and json.loads(composition)==binding["composition"]
    delta.baseline.replace_note(db,"image_restore_aliases",aliases)


def upgrade_special_consumers(index):
    p=AUDIT/"r12-known-hd-remaining.json"
    index.pin("r12_special_consumer_rows",p,"1adc30a8e1f30d210ee26e91496451cd9b343d986d10287d253fc5d3fa2dd305")
    report=load(p)
    assert report["index_sha256"]==INDEX and len(report["calls"])==1603
    index.db.execute("DELETE FROM backlog WHERE group_key='special_consumer'")
    for row in report["calls"]:
        r=row["request"]
        index.backlog("special_consumer",gen.encode([r["source"],r["scene"],r["use_id"],r["site"],r.get("role")]),row["result"],row)
    index.note("r12_special_consumer_totals",report["totals"])
    return report["totals"]


def compile_catalog(output=RELEASE):
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"catalog destination already exists: {output.name}")
    verify_hash(LIB/"r03/catalog.sqlite3",R03_CATALOG)
    old_root,old_items,_=release_input("r11",OLD_INDEX,OLD_PLAN)
    root,items,main,side,native=paired_inputs("r12",INDEX,PLAN,PRELUDE)
    assert native==740
    with TemporaryDirectory(prefix="r04-compile-",dir=LIB) as temporary:
        stage=Path(temporary)/"release"
        stage.mkdir()
        destination=stage/"catalog.sqlite3"
        with closing(delta.baseline.db_read(LIB/"r03/catalog.sqlite3")) as source,closing(sqlite3.connect(destination)) as db:
            source.backup(db)
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                db.executescript("BEGIN; "+SQL)
                index=gen.Index(db)
                pin=assert_package(index)
                data=PACKAGE/"formal_data"
                delta.pin_delivery(index,"r12_common_image_index",root/"runtime",data/"image-library",main)
                delta.pin_delivery(index,"r12_prelude_image_index",root/"prelude",data/"prelude-image-admission",side)
                admitted,retired=delta.apply_image_object_delta(db,items,old_items,delta=(102,124))
                manifest=load(root/"release.json")
                assert admitted=={row["sha256"] for row in manifest["new_admitted_objects"]}
                assert retired==set(manifest["historical_r11_only_objects"])
                copied=delta.carry_other_programs(index,predecessor=delta.PACKAGE,package=PACKAGE,image_domain="image_r11")
                index=gen.Index(db)
                index.known={sha:kind for sha,kind in index.known.items() if sha not in retired}
                index.recipes={row[0] for row in db.execute("SELECT recipe_id FROM recipe")}
                with closing(delta.baseline.db_read(gen.CATALOG)) as authority:
                    calls={key:(s,c,a,g,p) for key,s,c,a,g,p in authority.execute(
                        "SELECT call_key,source,scene,asset_key,geometry_json,gate_json FROM source_call")}
                art={r[0] for r in db.execute("SELECT item_key FROM backlog WHERE group_key='art_identity'")}
                shapes,counts,common_art=delta.common_updates(index,old_root/"runtime",root/"runtime",calls,art,
                    old_version="r11",version="r12",expected_shards=181,expected_selected=EXPECTED_COMMON,
                    expected_holds=(954,33),record=write_delta)
                side_shapes,side_count,side_art=delta.prelude_updates(index,old_root/"prelude",root/"prelude",art,
                    predecessor_prefix="r11_prelude_admission_scene:", next_prefix="r12_prelude_admission_scene:",
                    expected=(2,20),record=write_delta)
                assert not common_art and not side_art
                aliases_file=root/"runtime/restore-aliases.json"
                index.pin("r12_restore_aliases",aliases_file,"29d512a3a36dfa659d73f8f2fe2ba1862e90eee0847521009d08964e1420e888")
                aliases=load(aliases_file)
                restore_changes(index,aliases)
                assert db.execute("""SELECT COUNT(*) FROM recipe_part p JOIN original_use u USING(recipe_id)
                    WHERE p.object_sha256 IN(SELECT value FROM json_each(?))""",(gen.encode(sorted(retired)),)).fetchone()==(0,)
                referenced="SELECT recipe_id FROM original_use WHERE recipe_id IS NOT NULL"
                db.execute(f"DELETE FROM recipe_part WHERE recipe_id NOT IN ({referenced})")
                db.execute(f"DELETE FROM recipe WHERE recipe_id NOT IN ({referenced})")
                db.executemany("DELETE FROM object WHERE sha256=?",((sha,) for sha in sorted(retired)))
                special=upgrade_special_consumers(index)
                assert db.execute("SELECT COUNT(*) FROM object").fetchone()==(40921,)
                assert dict(db.execute("SELECT delivery_scope,count(*) FROM package_file GROUP BY delivery_scope"))=={
                    "runtime_media":40909,"packaged_text_sidecar":12}
                assert db.execute("SELECT COUNT(*) FROM image_r04_delta").fetchone()==(570,)
                assert db.execute("SELECT COUNT(*) FROM archive_alias").fetchone()==(29,)
                assert not list(db.execute("PRAGMA foreign_key_check")) and db.execute("PRAGMA integrity_check").fetchone()==("ok",)
                print("Verified 570 image requests and 12 exact snapshot redirects; reading real package file IDs",flush=True)
                pool_scope=delta.verify_package_media(db,admitted,package=PACKAGE,expected=EXPECTED_MEDIA)
                sources={s:{"rows":n,"with_recipe":r} for s,n,r in db.execute(
                    "SELECT source,count(*),count(recipe_id) FROM original_use GROUP BY source ORDER BY source")}
                assert len(sources)==6
                report={
                    "schema":"wingless-six-source-catalog-upgrade/1","current":"r04","predecessor":"r03","previous_catalog_sha256":R03_CATALOG,
                    "windows_baseline":"windows-common-r07","pck_sha256":PCK,"image_index_sha256":INDEX,"prelude_index_sha256":PRELUDE,
                    "image_plan_sha256":PLAN,"scope_counts":dict(pool_scope),"runtime_objects_same_file_id":40909,
                    "sidecar_text_files_same_file_id":12,"added_previously_admitted_images":sorted(admitted),
                    "retired_from_this_closure":sorted(retired),"runtime_retired_references":0,"r04_media_bytes_copied":0,"r04_new_media_links":0,
                    "common_delta_shards":shapes,"common_delta_options":[{"source":s,"status":t,"count":n} for (s,t),n in sorted(counts.items())],
                    "prelude_delta_shards":side_shapes,"prelude_delta_options":side_count,"prelude_media_in_common_pool":native,
                    "unchanged_other_source_pins":copied,"special_consumers":special,
                    "ota_scoped_recipe_reconnects":len(aliases["scoped_ota_recipe_reconnect_proofs"]),
                    "otr_preexisting_scoped_redirects":len(aliases["scoped_hd_aliases"]),
                    "source_queries":sources,"package_readback_pins":pin,"runtime_receipts_bound_to_actual_package":3,
                    "new_runtime_run_by_catalog_owner":False,
                }
                delta.baseline.replace_note(db,"scope",{
                    "release":"six-source-runtime-library/r04","windows_baseline":"windows-common-r07","pck_sha256":PCK,
                    "image_index_sha256":INDEX,"image_plan_sha256":PLAN,"prelude_index_sha256":PRELUDE,
                    "closed_runtime_objects":40909,"packaged_text_sidecars_excluded_from_runtime_count":12,
                    "source_queries":sources})
                index.note("r04_upgrade",report)
                db.execute("UPDATE inventory_info SET value=? WHERE key='readback'",(gen.encode({
                    "current_release":"r04","runtime_paths":40909,"packaged_text_sidecars":12,
                    "checked_against_actual_same_file_ids":40921,"media_bytes_copied":0,"new_hard_links_created_in_this_upgrade":0,
                }),))
            db.execute("VACUUM")
        for version,sha in (("r01",R01_CATALOG),("r02",delta.R02_CATALOG),("r03",R03_CATALOG)):
            verify_hash(LIB/version/"catalog.sqlite3",sha)
        report["catalog_sha256"]=digest(destination)
        (stage/"upgrade-receipt.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        stage.rename(output)
    print(json.dumps({k:report[k] for k in ("catalog_sha256","runtime_objects_same_file_id","common_delta_options",
        "prelude_delta_options","special_consumers")},ensure_ascii=False))


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review-output",metavar="r04-review-NAME")
    args=parser.parse_args()
    if args.review_output:
        name=args.review_output
        if not name.startswith("r04-review-") or not name.removeprefix("r04-review-").replace("-","").isalnum():
            parser.error("use a new local r04-review-NAME directory")
        compile_catalog(LIB/name)
    else:
        compile_catalog()
