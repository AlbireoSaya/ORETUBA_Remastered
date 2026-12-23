"""Freeze the common-r09 query catalog without changing current."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory

import 编制原位索引 as gen
import 升级r03 as delta
import 升级r05 as previous
from 入库实物 import LIB, digest, load
from 图像闭包 import verify_hash
from 成对组包 import paired_inputs
from 接入r13 import INDEX as OLD_INDEX, PLAN as OLD_PLAN, PRELUDE as OLD_PRELUDE
from 接入r14 import INDEX, PLAN, PRELUDE, RESTORE, QUALIFIED_SIZES

PCK = "52c7a0996cc7fd6e661fd65eb5eebdc86528585c3678e6a3d14a5dfaed496fa0"
PACKAGE = previous.PACKAGE.with_name("windows-common-r09")
DATA = PACKAGE / "formal_data"
PATH = LIB / "r05"
CANDIDATE = LIB / "r05-review-a92875ce/catalog.sqlite3"
CANDIDATE_SHA = "c87eed088fa417bacca3be149c5c6b719fc539a507c917cc2ea5bb4f6682bab0"
EVIDENCE, AUDIT = previous.EVIDENCE, previous.AUDIT
SIZE = 40889
EXPECTED_MEDIA = {**previous.EXPECTED_MEDIA, "image":4377,"audio":36498}
PUBLIC_COUNTS = {("OT","admitted_rendition"):47,("OTA","admitted_rendition"):13,("OTR","admitted_rendition"):1,
                 ("OTV","admitted_rendition"):47,("OT","held_no_current_consumer"):6}
CASES = {
    "eye":("eye-01-04a-window-r01","run.json","daa571bb6c2ef4aebcccc1c34fe31845afb80ad40a4bd4dcc0b01f21cc3b9daf",
           "result.json","02c2e3c40f9e7244bf64a0d6ae885c7c781bb27bdc296d5ab8cddc3693bca558"),
    "opening":("opening-window-r02","inputs.json","f46e7851dd0b096457d5d6d9d6f690399e27112faba6c494faf53780af400bb6",
               "receipt.json","54f4c51927a276be5fa83d91f528d88cc05d0fa698c17fc32cdadad15fb5a137"),
    "np":("np-bg63-r01","inputs.json","da4295d055eb350f8262e650964adfad97a505709e555fc89903ad2791baa7d7",
          "result.json","c68cf0725d1607535b89f70ac478cad5b618c3293457527d9d38593f22111f29"),
    "otv":("otv-r01","inputs.json","b252bb4d7fdb6145f368f77a6224af98433ff9ff4f6b83c5a08ebb50f5bd75b1",
           "result.json","4ab03be6d2078da81bd8588d32d762f2fcbda0db48a404d7c2510a989c05de01"),
    "reconcile04b":("04b-r01","inputs.json","b99833c6773a9279fd9bf3e3942e69722c6126e342c8b2653db260f7d95c334b",
                    "receipt.json","70598227a892906d4035496676dda2de334be02e1311bdbccf29d508bb8911ec"),
    "otr20a":("otr20a-r01","inputs.json","0e0840eec995c8c93a4fafad43e7bc82e9fd81b9a87a5f7a6475664596dc2596",
              "result.json","3bb072d365e44a71c0689d9947d7206b4417f524ff908c48db7e2b3b1bedcfc1"),
    "history":("history-slot-r01","inputs.json","2e1ee94a2ad4680bb5c9f3748f89381cc68e19d409787ad55b3957da2db6363d",
               "result.json","78671d0e1459901a4e1dfcd1c3bc94f872baa60607ae0576bcf076b8a960b381"),
    "audio":("audio-r01","inputs.json","eeea37b4d54845b7c865b5ae6635b113235370b5b6790ea21acf5a0d72b9d63d",
             "receipt.json","5e503be516d9cb2202105f3a260f7ac6ec117505f560cf5ff6b585aad20e5922"),
    "prelude":("prelude-r01","inputs.json","b1bfaa54303d35e1cca119f40e17eb419f6660d1ca8071bf22d4e540fd8cc90c",
               "result.json","1735d7d243d1966f8859dac3f1449f5c8900af5e276d107dfb4e5506c42dbf3a"),
}
SQL = """CREATE TABLE legacy_media_link (
    old_sha256 TEXT NOT NULL,original_use_id INTEGER NOT NULL REFERENCES original_use(id),
    channel TEXT NOT NULL,old_uri TEXT NOT NULL,scope TEXT NOT NULL,details_json TEXT NOT NULL,
    evidence_label TEXT NOT NULL REFERENCES evidence_input(label),
    PRIMARY KEY(old_sha256,original_use_id,channel,old_uri)
) WITHOUT ROWID;""" + previous.SQL.replace("image_r05_delta", "image_r14_delta")


def record(db,lane,key,req,old_status,new_status,old_parts,new_parts):
    db.execute("INSERT INTO image_r14_delta VALUES (?,?,?,?,?,?,?,?,?)",(
        lane,req["source"],req["scene"],key,gen.encode(req),old_status,new_status,
        gen.encode(old_parts),gen.encode(new_parts)))


def inputs(index, release):
    fixed = {
        "r09_pck":(PACKAGE/"Wingless.pck",PCK),
        "r09_build":(EVIDENCE/"windows-common-r09-build/receipt.json","6e5eb0bfbb4298782e57dcdd6d7760aa2c3edd70a911a33fa134c74cf7463345"),
        "r09_data":(EVIDENCE/"windows-common-r09-data.json","a3f81cf375dc51f361aef629ef0c18dabe294b4662fcb0f07b539d6c3c05d59a"),
        "r09_physical":(AUDIT/"windows-common-r09-stage-physical-46.json","07f0d8c8812ebe9d205a4213d753f5ac81e9ef18693f3c71684f0a2273b3c029"),
        "r09_originals":(AUDIT/"windows-common-r09-originals-and-recipes.json","472febd07f5dea6990d1fb99e3986c2dd2146aad96afd1f4373389742370e498"),
        "r09_embedded":(AUDIT/"windows-common-r09-embedded.json","b23bf53e7b100dc8802fde1debf0c159802ff047aedcbfb6ab0c607f39380138"),
        "r09_bg63_frames":(AUDIT/"windows-common-r09-bg63-actual-transition-frames.json","67cdc058b270abd655504a5bf2bbfe021942dcd63590cb39104082b342bf1dc5"),
        "r09_audio_payloads":(DATA/"audio-payload-r01.json","00be7761cc18bc7e90403a0a6728fde37a9ffff58452c890662b3ef19941914e"),
        "r14_view_restore":(DATA/"image-library/platform-view-restore.json",RESTORE),
        "r14_qualified_pairs":(release/"qualified-size-pairs.json",QUALIFIED_SIZES),
        "r14_closure":(release/"release.json","d54fcbc1aa38685ef792c3357995ad92c708b8531574ed6580bf20d54a483ad6"),
        "r13_index_preparation":(CANDIDATE,CANDIDATE_SHA),
    }
    for name,(folder,binding,binding_sha,result,result_sha) in CASES.items():
        directory=EVIDENCE/f"windows-common-r09-{folder}"
        fixed[f"r09_{name}_binding"]=(directory/binding,binding_sha)
        fixed[f"r09_{name}_result"]=(directory/result,result_sha)
    pins={key:{"path":gen.root_rel(f),"sha256":index.pin(key,f,sha)} for key,(f,sha) in fixed.items()}
    document=lambda key:load(fixed[key][0])
    build=document("r09_build")
    assert build["output"]["Wingless.pck"]==PCK and all(x["exit"]==0 and not x["errors"] for x in build["steps"])
    data=document("r09_data")
    assert (data["image_index_sha256"],data["image_plan_sha256"],data["prelude_index_sha256"])==(INDEX,PLAN,PRELUDE)
    assert data["image_release_sha256"]==pins["r14_closure"]["sha256"] and data["payload_bytes_copied"]==0
    physical=document("r09_physical")
    assert physical["passed"] and physical["expected_objects"]==4377 and physical["audio_video_paths"]==36510
    assert not physical["known_variant_pairs_present"] and not physical["known_lower_variant_only"]
    assert physical["known_variant_proof_sha256"]==QUALIFIED_SIZES
    originals=document("r09_originals")
    assert (originals["package_sha256"],originals["image_index_sha256"],originals["prelude_index_sha256"])==(PCK,INDEX,PRELUDE)
    assert originals["compared_originals"]==4000 and not originals["multi_target_originals"] and not originals["multi_raster_originals"]
    assert document("r09_embedded")["pck_sha256"]==PCK and not document("r09_embedded")["embedded_media"]
    assert document("r09_bg63_frames")["pck"]==PCK
    for case in CASES:
        assert document(f"r09_{case}_binding")["pck"]==PCK
    for case in ("eye","opening","np","reconcile04b","history"):
        assert all(document(f"r09_{case}_result")["checks"].values())
    eye=document("r09_eye_result")
    assert eye["receipt"]["child_returned"] and eye["r13_layer"]["asset"]["image_selection_request"]["use_id"]==6298
    assert eye["position_after"]["scene"]=="s01_04a.sob"
    assert document("r09_otv_result")["source_plan_bound"] and document("r09_otv_result")["ok"]
    assert document("r09_otr20a_result")["ok"] and document("r09_audio_result")["ok"]
    assert document("r09_prelude_result")["passed_prefix_and_playing_bgm"]
    assert not document("r09_prelude_result")["reached_page1512_with_bgm_and_body_se"]
    index.note("r09_package_evidence",pins)
    return pins,document


def exact_use(db,domain,req):
    rows=db.execute("""SELECT id,pc,recipe_id,status,geometry_json,source_crop_json,provenance_json
        FROM original_use WHERE domain=? AND source=? AND scene=? AND use_id IS ? AND asset_key IS ?
        AND role=? AND site_json=?""",(domain,req["source"],req["scene"],None if req.get("use_id") is None else str(req["use_id"]),
        req.get("asset_key"),req["role"],gen.encode(req["site"]))).fetchall()
    assert len(rows)==1,(domain,req)
    return rows[0]


def legacy_link(db,old,use,channel,scope,details,evidence):
    uris=details.get("old_uris") or [details.get("old_uri","")]
    for uri in uris:
        db.execute("INSERT INTO legacy_media_link VALUES (?,?,?,?,?,?,?)",(
            old,use,channel,uri,scope,gen.encode(details),evidence))


def restore_links(index,document,retired):
    db=index.db
    table=document("r14_view_restore")
    aliases=table["aliases"]
    assert len(aliases)==7 and table["works_only_after_verified_saved_source_and_visual_channel"]
    assert table["rejects_asset_key_without_a_verified_source_channel"]
    counts={"snapshot_background":0,"scoped_prior_visual":0,"otv_fingerprint":0}
    for alias in aliases:
        assert alias["old_sha256"] in retired
        target=alias["target"]["sha256"]
        for producer in alias["original_producers"]:
            r=producer["request"]
            assert r["source"]==alias["source"] and r["asset_key"]==alias["asset_key"]
            domain="prelude_image_admission" if r["source"]=="Prelude" else "image_r14"
            uid,_,recipe,status,*_=exact_use(db,domain,r)
            assert status in {"admitted_rendition","guarded_prelude_admission"}
            canonical=db.execute("SELECT object_sha256 FROM recipe_part WHERE recipe_id=?",(recipe,)).fetchall()
            assert canonical==[(target,)],(r,canonical,target)
            for channel in alias["channels"]:
                details={k:alias[k] for k in ("old_uris","geometry","replacement_view","target")}
                details.update({"owner":producer["owner"],"valid_saved_source_and_channel_required":True})
                if producer["owner"]=="ot_animated_opposite_overlay":
                    details["ordinary_parent_contract"]=table["op_parent_not_replaced_by_snapshot_alias"]
                legacy_link(db,alias["old_sha256"],uid,channel,"verified_saved_original_use_only",details,"r14_view_restore")
                counts["snapshot_background"]+=1
    assert counts["snapshot_background"]==64
    early=delta.note(db,"image_restore_aliases")
    for entry in (*early["scoped_hd_aliases"],*early["scoped_ota_recipe_reconnect_proofs"]):
        req=entry["expected_request"]
        uid,_,recipe,status,*_=exact_use(db,"image_r14",req)
        assert recipe and status=="admitted_rendition"
        sha=entry["old_png_sha256"] if req["source"]=="OTA" else entry["old_sha256"]
        channel="ota_saved_original_foreground" if req["source"]=="OTA" else "otr_saved_original_visual"
        legacy_link(db,sha,uid,channel,"pre-existing_exact_scope",entry,"r13_restore_aliases")
        counts["scoped_prior_visual"]+=1
    by_use={int(row["use_id"]):row for row in document("r09_otv_result")["cases"]}
    for req_json,parts_json,new_json in db.execute("""SELECT request_json,old_parts_json,new_parts_json
            FROM image_r14_delta WHERE source='OTV' AND new_status='admitted_rendition' ORDER BY row_key"""):
        req,parts,new=map(json.loads,(req_json,parts_json,new_json))
        row=by_use[int(req["use_id"])]
        assert row["ok"] and row["counted_real_stage_row"] and row["old_fingerprint_retained"] and row["scene"]==req["scene"]
        uid,_,recipe,status,*_=exact_use(db,"image_r14",req)
        assert status=="admitted_rendition" and all(sha in retired for sha in parts.values())
        assert dict(db.execute("SELECT slot,object_sha256 FROM recipe_part WHERE recipe_id=?",(recipe,)))==new
        for slot,sha in parts.items():
            legacy_link(db,sha,uid,"otv_native_pose_fingerprint","exact_original_pose_identity",{"old_slot":slot,
                        "program_observed_texture_size":row["texture_size"],"no_generic_snapshot_fallback":True},"r09_otv_result")
            counts["otv_fingerprint"]+=1
    assert len(by_use)==counts["otv_fingerprint"]==47
    index.note("r14_legacy_visual_restore",{"counts":counts,"deprecated_background_replacements":len(aliases),
        "scope":"request geometry, saved visual channel and original source remain mandatory"})
    return counts


def np_movement(index,document):
    db=index.db
    received=document("r09_np_result")
    assert received["ok"]
    sample=received["sample"]
    scene="np-v101-bgi1539:data01100.arc:a03_b0"
    master="6c299f710a5f0d03832ea45661dc1ea992b7124d839c7c1d866b0809cea2ddb2"
    assert sample["7520"]["background_use_id"]==717559 and sample["7704"]["active_use_id"]==717559
    assert sample["7704"]["new_file_loads"]==0 and sample["7704"]["task_slot"]==64 and sample["8588"]["released"]
    motion=sample["scroll"]
    assert (motion["origin"],motion["duration_ms"],motion["from"],motion["to"],sample["canvas"])==(
        "a03_b0/CODE/7704",4000,[0,0],[-172,0],"(1452.0, 720.0)")
    facts={"active_use_id":717559,"selected_master_sha256":master,"full_canvas":[1452,720],"scroll_from":[0,0],
           "scroll_to":[-172,0],"duration_ms":4000,"task_slot":64,"new_file_loads_in_scroll":0,"released_at":8588,
           "evidence_label":"r09_np_result","scope":"actual exported Windows NP presentation on its original graph sites"}
    roles=((7520,717559,"scene_main","admitted_rendition"),(7704,717561,"reused_background_motion_source","reuse_active_no_new_load"),
           (8588,717562,"graphic_procedure","verified_no_new_media_wait"))
    for site,uid,role,state in roles:
        req={"source":"NP","scene":scene,"use_id":uid,"role":role,"asset_key":"np-v101-bgi1539:data02300.arc:110" if site!=8588 else None,
             "site":{"CODE":site,"FILE":site+64,"coordinate":"CODE","offset":site}}
        row_id,_,formula,before,geometry,_,proof=exact_use(db,"image_r14",req)
        if site==7520:
            assert before==state and json.loads(geometry)["native_size"]==facts["full_canvas"]
            assert db.execute("SELECT object_sha256 FROM recipe_part WHERE recipe_id=?",(formula,)).fetchall()==[(master,)]
        else:
            assert not formula and before in {"reuse_active_no_new_load","unaddressable_original_request"}
        updated=json.loads(proof)
        updated["r09_observed_source_motion"]={"source_site":site,**facts}
        db.execute("UPDATE original_use SET status=?,provenance_json=? WHERE id=?",(state,gen.encode(updated),row_id))
    index.note("r09_np_bg63_motion",facts)


def audio_links(index,document):
    db=index.db
    records=document("r09_audio_payloads")["entries"]
    assert len(records)==10
    retired=document("r09_data")["retired_audio"]
    assert len(retired)==9 and len(document("r09_audio_result")["checks"])==57
    result=[]
    for item in records:
        old=item["old_sha256"]
        new=item["read_sha256"]
        old_path="formal_data/"+item["old_uri"].removeprefix("res://")
        new_path="formal_data/"+item["read_uri"].removeprefix("res://")
        assert index.paths[old_path]==old and index.paths[new_path]==new
        owner=dict(item["owner"])
        ota=owner["source"]=="OTA"
        owner["site"]={"coordinate":"TOB_FILE" if ota else "SOB_CODE","offset":owner["site"]}
        if not ota:
            owner["use_id"]=None
        formula=index.recipe("file",{"main":new})
        assert formula and (PACKAGE/new_path).is_file()
        if ota:
            assert not (PACKAGE/old_path).exists()
            assert retired[old_path]["sha256"]==old and retired[old_path]["retained_sha256"]==new
            assert not db.execute("SELECT 1 FROM recipe_part WHERE object_sha256=?",(old,)).fetchone()
            db.execute("DELETE FROM package_file WHERE package_path=? AND object_sha256=?",(old_path,old))
            db.execute("DELETE FROM object WHERE sha256=?",(old,))
        else:
            assert item["group"]==31 and (PACKAGE/old_path).is_file()
        index.use("r09_audio_payload",item["group"],owner,"audio","owner_scoped_payload",formula,"r09_audio_payloads",
                  gate={"exact_original_owner":True,"legacy_unique_page_voice":item.get("legacy_unique_page_voice")},
                  proof={"old_sha256":old,"pcm_sha256":item["pcm_sha256"],"active_payload_sha256":new,
                         "old_media_exists_in_this_package":not ota,"bookmark_step":item.get("bookmark_step"),
                         "source_contract_sha256":item.get("source_contract_sha256")})
        use,=db.execute("SELECT id FROM original_use WHERE domain='r09_audio_payload' AND record_key=?",(str(item["group"]),)).fetchone()
        legacy_link(db,old,use,"ota_saved_original_voice" if ota else "ot_saved_original_bgm_intro",
                    "owner_and_original_site_only",item,"r09_audio_payloads")
        result.append({"old":old,"selected":new,"retired_from_this_package":ota})
    index.note("r09_audio_payloads",{"scoped_owner_rows":10,"retired":9,"records":result})
    return result


def compile_catalog(output=PATH):
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"target already exists: {output}")
    verify_hash(CANDIDATE,CANDIDATE_SHA)
    old,prior_objects,*_=paired_inputs("r13",OLD_INDEX,OLD_PLAN,OLD_PRELUDE)
    release,objects,main,side,shared=paired_inputs("r14",INDEX,PLAN,PRELUDE)
    lock_hash=digest(LIB/"current.json")
    with TemporaryDirectory(prefix="r09-query-",dir=LIB) as tmp:
        stage=Path(tmp)/"release"
        stage.mkdir()
        database=stage/"catalog.sqlite3"
        with closing(delta.baseline.db_read(CANDIDATE)) as source, closing(sqlite3.connect(database)) as db:
            source.backup(db)
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                db.executescript("BEGIN; "+SQL)
                index=gen.Index(db)
                pinned,doc=inputs(index,release)
                delta.pin_delivery(index,"r14_common_image_index",release/"runtime",DATA/"image-library",main)
                delta.pin_delivery(index,"r14_prelude_image_index",release/"prelude",DATA/"prelude-image-admission",side)
                added,retired=delta.apply_image_object_delta(db,objects,prior_objects,delta=(1,9))
                declared=doc("r14_closure")
                assert added=={row["sha256"] for row in declared["new_admitted_objects"]}
                assert retired==set(declared["historical_r13_only_objects"])
                moved=delta.carry_other_programs(index,predecessor=previous.PACKAGE,package=PACKAGE,image_domain="image_r13")
                index=gen.Index(db)
                index.known={sha:kind for sha,kind in index.known.items() if sha not in retired}
                index.recipes={row[0] for row in db.execute("SELECT recipe_id FROM recipe")}
                with closing(delta.baseline.db_read(gen.CATALOG)) as authority:
                    calls={key:(s,c,a,g,p) for key,s,c,a,g,p in authority.execute(
                        "SELECT call_key,source,scene,asset_key,geometry_json,gate_json FROM source_call")}
                art={r[0] for r in db.execute("SELECT item_key FROM backlog WHERE group_key='art_identity'")}
                changed,counts,_=delta.common_updates(index,old/"runtime",release/"runtime",calls,art,
                    old_version="r13",version="r14",expected_shards=54,expected_selected=PUBLIC_COUNTS,
                    expected_holds=(1062,6),record=record)
                secondary,total,_=delta.prelude_updates(index,old/"prelude",release/"prelude",art,
                    predecessor_prefix="r13_prelude_admission_scene:",next_prefix="r14_prelude_admission_scene:",
                    expected=(2,3),record=record)
                aliases=restore_links(index,doc,retired)
                np_movement(index,doc)
                audio=audio_links(index,doc)
                lows={item["lower"]["sha256"] for item in doc("r14_qualified_pairs")["pairs"]}
                assert len(lows)==46 and not lows & index.known.keys()
                deps=gen.encode(sorted(retired))
                assert not db.execute("""SELECT 1 FROM recipe_part JOIN original_use USING(recipe_id)
                    WHERE object_sha256 IN(SELECT value FROM json_each(?)) LIMIT 1""",(deps,)).fetchone()
                live="SELECT recipe_id FROM original_use WHERE recipe_id IS NOT NULL"
                db.execute(f"DELETE FROM recipe_part WHERE recipe_id NOT IN ({live})")
                db.execute(f"DELETE FROM recipe WHERE recipe_id NOT IN ({live})")
                db.executemany("DELETE FROM object WHERE sha256=?",((sha,) for sha in sorted(retired)))
                assert db.execute("SELECT COUNT(*) FROM image_r14_delta").fetchone()==(117,)
                assert db.execute("SELECT COUNT(*) FROM legacy_media_link").fetchone()==(133,)
                assert db.execute("SELECT COUNT(*) FROM object").fetchone()==(SIZE+12,)
                assert db.execute("SELECT COUNT(*) FROM archive_alias").fetchone()==(29,)
                assert not list(db.execute("PRAGMA foreign_key_check")) and db.execute("PRAGMA integrity_check").fetchone()==("ok",)
                media=delta.verify_package_media(db,added,package=PACKAGE,expected=EXPECTED_MEDIA)
                src={s:{"rows":n,"with_recipe":r} for s,n,r in db.execute(
                    "SELECT source,count(*),count(recipe_id) FROM original_use GROUP BY source ORDER BY source")}
                assert len(src)==6
                scope={"release":"six-source-runtime-library/r05","windows_baseline":"windows-common-r09","pck_sha256":PCK,
                       "image_index_sha256":INDEX,"image_plan_sha256":PLAN,"prelude_index_sha256":PRELUDE,
                       "closed_runtime_objects":SIZE,"packaged_text_sidecars_excluded_from_runtime_count":12,"source_queries":src}
                report={"schema":"wingless-six-source-catalog-upgrade/1",**scope,"previous_data_preparation_sha256":CANDIDATE_SHA,
                        "previous_public_catalog_sha256":previous.R04_CATALOG,"common_delta_shards":changed,
                        "common_delta_options":[{"source":s,"status":t,"count":n} for (s,t),n in sorted(counts.items())],
                        "prelude_delta_shards":secondary,"prelude_delta_options":total,"prelude_unique_main_pool_objects":shared,
                        "media_by_kind":dict(media),"closed_runtime_media_same_file_id":SIZE,"text_sidecars_same_file_id":12,
                        "retired_images":sorted(retired),"newly_cataloged_already_admitted_images":sorted(added),
                        "retired_audio":9,"scoped_audio_links":len(audio),"legacy_links":aliases,"known_low_dimensions_absent":46,
                        "retargeted_other_evidence":moved,"pinned_actual_package_and_samples":pinned,
                        "runtime_scope":"same exported PCK sample receipts; Prelude stops at original unresolved movement before page 1512.",
                        "current_pointer_changed_by_compiler":False}
                delta.baseline.replace_note(db,"scope",scope)
                db.execute("UPDATE index_note SET key='r05_r08_data_preparation' WHERE key='r05_upgrade'")
                index.note("r05_upgrade",report)
                db.execute("UPDATE inventory_info SET value=? WHERE key='readback'",(gen.encode({
                    "catalog_release":"r05","runtime_paths":SIZE,"packaged_text_sidecars":12,
                    "checked_against_actual_same_file_ids":SIZE+12,"media_bytes_copied":0,"new_hard_links_created_in_this_upgrade":0,
                }),))
            db.execute("VACUUM")
        for name,sha in previous.HISTORY.items():
            verify_hash(LIB/name/"catalog.sqlite3",sha)
        verify_hash(LIB/"current.json",lock_hash)
        report["catalog_sha256"]=digest(database)
        (stage/"upgrade-receipt.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        stage.rename(output)
    print(json.dumps({k:report[k] for k in ("catalog_sha256","windows_baseline","closed_runtime_objects",
                                          "legacy_links","known_low_dimensions_absent")},ensure_ascii=False))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review-output",metavar="r09-review-NAME")
    args=parser.parse_args()
    if args.review_output and not re.fullmatch(r"r09-review-[a-zA-Z0-9-]+",args.review_output):
        parser.error("choose a new local r09-review-NAME directory")
    compile_catalog(LIB/args.review_output if args.review_output else PATH)
