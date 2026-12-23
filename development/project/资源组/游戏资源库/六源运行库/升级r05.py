"""Compile the r13 media catalog against the observed common-r08 package."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory

import 编制原位索引 as gen
import 升级r03 as delta
import 升级r04 as prior
from 入库实物 import LIB, ROOT, INPUT, digest, load
from 图像闭包 import R01_CATALOG, verify_hash
from 成对组包 import paired_inputs
from 接入r12 import INDEX as PRIOR_INDEX, PLAN as PRIOR_PLAN, PRELUDE as PRIOR_PRELUDE
from 接入r13 import INDEX, PLAN, PRELUDE, EYE_PROGRAM, ADOPTION, UPSTREAM

PCK = "a92875ce703a47c080985217cecf2491e59f1158c16c39a9d6743657b6c6a0a6"
PACKAGE = prior.PACKAGE.with_name("windows-common-r08")
DATA = PACKAGE / "formal_data"
EVIDENCE, AUDIT = delta.EVIDENCE, delta.AUDIT
R04_CATALOG = "99ed2d10ec344325d366821127b73033860772a1842a8fdff4b426d74283ba66"
SERVICE_SHA = "05ad2630811e87d70c92e4655cc63f7d86ce0b1377a2aeca2ddaea0c1ff4229a"
PREVIOUS_SERVICE_SHA = "d20eaccc92091cd5ec460f5968effbf99d01e1c6355f661ceed40f8d061c8e59"
ZZ04 = "3e906dc4658c3e48e46848eb6bd913e59d3df1d21587e438e50083b16e3d89cb"
HIY_E = "e4dedec82d300f130a2e72a061f3c2417d82104ce0310945de808fec2598ae37"
HIY_I = "528b524c55979680a440e248bc20d884ff256254d7a59de18b8117c842c464e2"
EXPECTED_MEDIA = {**prior.EXPECTED_MEDIA, "image":4385}
EXPECTED_COMMON = {
    ("OT","admitted_rendition"):92, ("OT","held_no_current_consumer"):63,
    ("OTR","held_no_current_consumer"):40, ("OTA","admitted_rendition"):10,
}
HISTORY = {"r01":R01_CATALOG, "r02":delta.R02_CATALOG, "r03":prior.R03_CATALOG, "r04":R04_CATALOG}
R08_WINDOW = EVIDENCE / "windows-common-r08-s02-window-r01"
WINDOW_CASES = {
    "np_legacy":("np-legacy-r01","inputs.json","e2b5a4d8731a2af030fe18020e69fd341ecf9aa5b4cd5fe2c190910003f1b6f5",
                 "4718c8d005fe48f851ca4fc7c1074371f6e076aac23dd0c0602c3449b87eaeeb"),
    "np_r10":("np-r10-r01","inputs.json","a6a3c714190ded3bca23a5241be63038bd90257692785b8a8eb3f4de05b13fd6",
              "2fb3fb1db9d3544d989925304db099f7c71c699dc44e36609693066081fd601b"),
    "otr_23a":("otr-23a-r01","inputs.json","554924ef029579a85da6d9b119651863fc5d6862c2a1d7a1eca497f6f7b758c4",
               "8cdafa4d46bf818de6c3fba133f7e78881cdb3f7b449330b0694bfa14c7c261a"),
    "ot_eye_02_03a":("eye-02-03a-window-r01","run.json","9f528b3392be15c11896aaf602507467d9217ab61a4ede3c3fe2d678ebce559a",
                     "b323470d36fa678b60070296d6e1b5fa420d6632b59b4293becdb5b606bfd935"),
    "ot_eye_01_04a":("eye-01-04a-window-r02","run.json","633dbfed81ffa089cec058cdccc2e3e10f2fad3b42dbe6a4a6b9e7d3927cc980",
                     "7bc18b41a5b30884d0adb1bf3d2db451ebe30dd5520a3a07d4f5f8eaa941584e"),
}
EYE_HANDOFF = INPUT / "可玩图像未有高清的缺口-r01/r11-further-parents-r01/r12-handoff-r01"
OTR_HANDOFF = INPUT / "OTR未定用点与高清取件-r01"
SQL = prior.SQL.replace("image_r04_delta", "image_r05_delta")


def record(db, lane, key, req, old_status, new_status, old_parts, new_parts):
    db.execute("INSERT INTO image_r05_delta VALUES (?,?,?,?,?,?,?,?,?)",(
        lane,req["source"],req["scene"],key,gen.encode(req),old_status,new_status,gen.encode(old_parts),gen.encode(new_parts)))


def pin_evidence(index, release):
    files = {
        "r08_pck":(PACKAGE/"Wingless.pck",PCK),
        "r08_build":(EVIDENCE/"windows-common-r08-build/receipt.json","566a88224e00608fd900c518b47453279a577b1301ff9bc6699cc55d17f153d6"),
        "r08_data":(EVIDENCE/"windows-common-r08-data.json","297ed6187835c0b10dbbcb4947d323de71bd214d7c756a8106e7b46de86917b9"),
        "r08_images":(AUDIT/"windows-common-r08-loose-media-verified-services.json","bcee8972e380768d92faf6694507419d519999d516a303535cb6b558e5146041"),
        "r08_originals":(AUDIT/"windows-common-r08-originals-and-crops.json","f6f48ebcd09224539b2bea977ab74a670365d12110bed8086647c23c2a838347"),
        "r08_embedded":(AUDIT/"windows-common-r08-embedded.json","0eda910693f0b2a767f379fc7b09b1187a959a9cecf23c57c927cecd872ae0c0"),
        "r08_movie_edition":(AUDIT/"windows-common-r08-original-mp4-readback.json","6c372cf736d133c04d1f9d88b2492667937f43a206746fcf5a4cc1392f18ae65"),
        "r08_s02_inputs":(R08_WINDOW/"inputs.json","d71edac259aa9c74cbbb5cd18c722b7ae02e869f7dda120a4292de790a9dffdc"),
        "r08_s02_result":(R08_WINDOW/"result.json","dea62d5bece51271f93cde19ef8c7688d61e96a65249fe0f7c4ed45c9a894b27"),
        "r08_s02_run":(R08_WINDOW/"run.json","90674da8e86f05f9068a54cebd29801b5dfc905c340d31e859121a5535b73910"),
        "r08_s02_wasapi":(R08_WINDOW/"audio-receipt.json","23cc56bc76373dcf9450e35d4e4fb9a6c29cfb7c5341b950dd3ab3fceefaf6cc"),
        "r08_exact_services":(DATA/"presentation-services.json",SERVICE_SHA),
        "r07_previous_exact_services":(prior.PACKAGE/"formal_data/presentation-services.json",PREVIOUS_SERVICE_SHA),
        "r08_eye_program":(DATA/"presentation-ot-native-eyecatch-r01.json",EYE_PROGRAM),
        "r13_raster_variant_inputs":(AUDIT/"confirmed-mixed-raster-pairs-r02.json","279a820de93d972592d782c5fa655448a78d4b5b994ab254527f33182d03c19c"),
        "r13_special_consumer_input":(AUDIT/"r13-known-hd-remaining.json","c95a6dc281d522ec52fdf53b23d9a4f15f5bf647004e7d1aadecb6b8ca6358e9"),
        "r13_adoption":(UPSTREAM/"image-library/r13-adoption-receipt.json",ADOPTION),
        "r13_eye_selected_rows":(EYE_HANDOFF/"selected-parent-rows.jsonl","909ca4546fa351b394b97d8a1b86c305c7b2c97fbf865a8f1cf00a9a6f4fa9c6"),
        "r13_eye_handoff":(EYE_HANDOFF/"receipt.json","c5f404d456beb303793a30ec48063a67147992e185068bac48e0c1c36c0c4e87"),
        "r13_hiy_godot":(INPUT/"Windows实物异分辨率增量复核-r01/hiy03i-godot-r03/result.json","1000ef3fef56ad2f2c0bb96a313e783a3d2b950b6af42453a22f583d5cc86848"),
        "r13_23a_cas_delta":(OTR_HANDOFF/"cas-delta-r01/delta.json","537c7b4c3f7f82a2445791eea9a068f3899c36bbe284a645d4cc34cc7967207a"),
        "r13_23a_original_uses":(ROOT/"临时/Godot-r07-program-stage/otr-23a-service-r01/presentation-otr-23a-receipt.json",
                                 "01eb7f3909fd1bab9f083a0e80b8892a119dfb06a5332480faa0ccb516ac5028"),
        "r13_restore_aliases":(release/"runtime/restore-aliases.json","17ca2b7df9ee4324d597feb1ab16a44c03b80a001069ee9706088f636b94f3cb"),
        "r13_application_data_readback":(release/"windows-common-r08-image-readback.json","add4cdfbcbac3f2f842196eb96794cb1386df4fd966dd10df5cd9289bb655435"),
        "r04_catalog_predecessor":(LIB/"r04/catalog.sqlite3",R04_CATALOG),
    }
    for key,(case,binding,binding_sha,result_sha) in WINDOW_CASES.items():
        folder=EVIDENCE/f"windows-common-r08-{case}"
        files[f"r08_{key}_binding"]=(folder/binding,binding_sha)
        files[f"r08_{key}_result"]=(folder/"result.json",result_sha)
    pins={key:{"sha256":index.pin(key,path,wanted),"path":gen.root_rel(path)} for key,(path,wanted) in files.items()}
    document=lambda key:load(files[key][0])
    build= document("r08_build")
    assert build["output"]["Wingless.pck"]==PCK and all(x["exit"]==0 and not x["errors"] for x in build["steps"])
    package=document("r08_data")
    assert tuple(package[k] for k in ("image_index_sha256","image_plan_sha256","prelude_index_sha256",
                 "ot_native_eye_sha256","services_sha256","otr_23a_image_sha256"))==(INDEX,PLAN,PRELUDE,EYE_PROGRAM,SERVICE_SHA,ZZ04)
    assert package["runtime_media_from_common_repository"]==36521 and package["payload_bytes_copied"]==0
    loose=document("r08_images")
    assert loose["passed"] and loose["expected_objects"]==4385 and loose["audio_video_paths"]==36519
    assert loose["known_variant_proof_sha256"]==pins["r13_raster_variant_inputs"]["sha256"]
    assert not any(loose[k] for k in ("known_variant_pairs_present","known_lower_variant_only","retired_png_paths"))
    assert loose["verified_service_readmissions"]=={ZZ04:f"formal_data/image-library/objects/{ZZ04[:2]}/{ZZ04}.png"}
    origins=document("r08_originals")
    assert (origins["package_sha256"],origins["image_index_sha256"],origins["prelude_index_sha256"])==(PCK,INDEX,PRELUDE)
    assert origins["compared_originals"]==4000 and not origins["multi_target_originals"] and not origins["multi_raster_originals"]
    assert origins["originals_with_one_rendition_shared_by_number_of_sources"]=={"2":754,"3":402,"4":55}
    embedded=document("r08_embedded")
    assert embedded["passed"] and embedded["pck_sha256"]==PCK and not embedded["embedded_media"]
    assert document("r08_s02_inputs")["pck"]==PCK
    window=document("r08_s02_result")
    assert all(window["checks"].values()) and len(window["checks"])==18
    assert window["samples"]["loaded"]["step"]["step"]=="line-13"
    assert window["samples"]["continued"]["ref"]=={"source":"OT","scene":"s02_01a.sob","step":"line-15"}
    run=document("r08_s02_run")
    assert run["exit"]==0 and run["unchanged"] and not run["errors"]
    audio=document("r08_s02_wasapi")
    assert not audio["ok"] and audio["reason"]=="target_exited_during_capture"
    for case in WINDOW_CASES:
        assert document(f"r08_{case}_binding")["pck"]==PCK
    for case,count in (("np_legacy",479),("np_r10",11)):
        np=document(f"r08_{case}_result")
        assert np["exit"]==0 and np["lines"]==count and np["terminal"]["title_operable"]
        assert np["terminal"]["same_parent_and_root"] and np["terminal"]["public_pictures"]
        assert tuple(np["pictures"][key]["catalog_bytes_sha"][:8] for key in ("backdrop","strip","tail"))==(
            "5ebabd41","d576fb1a","43b65c04")
    otr=document("r08_otr_23a_result")
    assert otr["ok"] and otr["end"]["service"]["sha"]==ZZ04 and otr["end"]["service"]["status"]=="ended"
    assert otr["services"][0]["args"]["fresh"] and otr["package_readback"]["unfresh_otr_rejected"]
    assert otr["package_readback"]["ordinary_otr_held"] and otr["end"]["step"]=="line-14"
    eye=document("r08_ot_eye_02_03a_result")
    assert all(eye["checks"].values()) and eye["receipt"]["child_returned"] and eye["position_after"]["step"]=="line-15"
    gap=document("r08_ot_eye_01_04a_result")
    assert gap["expected_scene"]=="s01_04a.sob" and not gap["checks"]["normal continuation emits actual chapter-card source action"]
    index.note("r08_package_evidence",pins)
    return pins, document


def matching_selection(db, domain, req, status):
    rows=db.execute("""SELECT recipe_id,original_identity,geometry_json,source_crop_json,gate_json,provenance_json
        FROM original_use WHERE domain=? AND source=? AND scene=? AND use_id=? AND asset_key=? AND role=?
        AND site_json=? AND status=?""",(
        domain,req["source"],req["scene"],str(req["use_id"]),req["asset_key"],req["role"],gen.encode(req["site"]),status)).fetchall()
    assert len(rows)==1,(domain,req)
    formula,native,*payload=rows[0]
    return formula,native,*(json.loads(v) for v in payload)


def register_eye_proofs(index, document):
    rows=list(gen.json_stream(EYE_HANDOFF/"selected-parent-rows.jsonl"))
    program=document("r08_eye_program")["scenes"]
    result=[]
    for row in rows:
        req=row["request"]
        layer,= [part for part in program[req["scene"]]["loaded_layers"] if part["request"]==req]
        source=row["after"]["evidence"]["r11_immediate_original_consumer"]
        owner=program[req["scene"]]
        assert (owner["call_pc"],owner["dispatch"]["site"],owner["resume_pc"],layer["child_load_pc"])==(
            req["site"],source["source_wait"],source["same_parent_resume"],source["child_load"])
        formula,native,geometry,crop,gate,_=matching_selection(index.db,"image_r13",req,"admitted_rendition")
        assert formula and gate["requires_original_gate"] and native==layer["native_identity"]
        parts=dict(index.db.execute("SELECT slot,object_sha256 FROM recipe_part WHERE recipe_id=?",(formula,)))
        assert parts==delta.baseline.parts_of(row["after"])
        result.append({"request":req,"recipe_id":formula,"parts":parts,"native_layout":layer,
                       "source_crop":crop,"geometry":geometry,"parent_call":owner["call_pc"],
                       "source_wait":owner["dispatch"]["site"],"same_parent_return":owner["resume_pc"]})
    assert len(result)==7
    archive=document("r13_adoption")["exact_changes"]["archival_source"]
    assert archive==103
    index.note("r13_ot_eye_registration",{"program_sha256":EYE_PROGRAM,"registered_original_calls":result,
               "archive_only_requests_added":archive,"runtime_verification_scope":"static call and installed program linkage"})
    return len(result)


def restore_aliases(index, document):
    before=delta.note(index.db,"image_restore_aliases")
    after=document("r13_restore_aliases")
    copy="scoped_ota_recipe_reconnect_proofs"
    assert {k:v for k,v in before.items() if k!=copy}=={k:v for k,v in after.items() if k!=copy}
    assert len(before[copy])==len(after[copy])==10
    for old,new in zip(before[copy],after[copy],strict=True):
        assert {k:v for k,v in old.items() if k!="binding"}=={k:v for k,v in new.items() if k!="binding"}
        req=new["expected_request"]
        formula,native,geometry,_,gate,_=matching_selection(index.db,"image_r13",req,"admitted_rendition")
        assert formula and native==new["native_identity"] and gate["requires_original_gate"]
        assert new["original_native_geometry"]=={k:geometry[k] for k in ("native_origin","native_size")}
        assert new["original_native_geometry"]=={"native_origin":[176,53],"native_size":[372,547]}
        assert new["requires_scoped_original_foreground_reconnect"]
        binding=new["binding"]
        assert binding["operation"]=="file" and [p["sha256"] for p in binding["parts"]]==[HIY_I]
        assert index.db.execute("SELECT slot,object_sha256 FROM recipe_part WHERE recipe_id=?",(formula,)).fetchall()==[("main",HIY_I)]
    delta.baseline.replace_note(index.db,"image_restore_aliases",after)


def uri_sha(index, path):
    assert isinstance(path,str) and path.startswith("res://media/")
    leaf=Path(path.removeprefix("res://"))
    sha=leaf.stem
    assert leaf.parent.name==sha[:2] and re.fullmatch(r"[a-f0-9]{64}",sha)
    assert index.known.get(sha) in {"audio","image"}
    return sha


def register_services(index, document):
    all_services=document("r08_exact_services")["services"]
    prior_services=document("r07_previous_exact_services")["services"]
    name="np-asuka-ending"
    assert set(all_services)==set(prior_services) and all(all_services[k]==prior_services[k] for k in all_services if k!=name)
    service,=all_services[name].values()
    assert service["source"]=="NP" and service["allow_skip"] is False
    start,pause,last=service["steps"]
    assert (start["site"],pause["site"],last["site"])==(1048,1648,616)
    assert start["rect"]==[430,720,421,6531] and start["image_motion"]["to"]==[430,-6531]
    assert start["wait_ms"]==293800 and pause["wait_ms"]==1200 and last["wait_ms"]==2400
    assert start["background_size"]==last["background_size"]==[1280,720]
    assert last["first_watch_only"] and last["wait_input"] and "transition_mask" not in last
    assert last["unbound_voice_request"]=="SP_ASU_1011"
    np_index=load(PACKAGE/"np-media/index.json")
    scene=service["scene"]
    for uid,code,arc,asset,role,step,part in (
        (718293,1104,"data02400","9","credits_measure",start,"image"),
        (718294,1160,"data02400","8","ending_scene",start,"background"),
        (718295,1404,"data02400","9","credits_sprite",start,"image"),
        (718292,616,"data02200","158","ending_scene",last,"background"),
    ):
        req={"source":"NP","scene":scene,"use_id":uid,"role":role,"asset_key":f"np-v101-bgi1539:{arc}.arc:{asset}",
             "site":{"coordinate":"CODE","offset":code,"CODE":code,"FILE":code+80}}
        formula,native,original_geometry,crop,gate,_=matching_selection(index.db,"image_r13",req,"admitted_rendition")
        sha=uri_sha(index,step[part])
        assert index.db.execute("SELECT slot,object_sha256 FROM recipe_part WHERE recipe_id=?",(formula,)).fetchall()==[("main",sha)]
        index.use("np_r08_ending_service",uid,req,"image","packaged_original_service_binding",formula,"r08_exact_services",
                  native=native,crop=crop,geometry={"original":original_geometry,"canvas":step["canvas"],
                      "host_sprite_xywh":step.get("rect") if part=="image" else None},
                  gate={"service":name,"original_selection":gate,"first_watch_only":step.get("first_watch_only",False)},
                  proof={"host_step_site":step["site"],"payload_role":part,"logical_motion":step.get("image_motion") if part=="image" else None})
    for uid,code,step,available in ((725833,1048,start,True),(725832,656,last,False)):
        req=dict(np_index["by_use_id"][str(uid)],use_id=uid)
        assert (req["source"],req["scene"],req["site"]["CODE"])==("NP",scene,code)
        formula=index.recipe("file",{"main":uri_sha(index,step["bgm"])}) if available else None
        assert (req["selection_status"]=="selected_original") is available
        index.use("np_r08_ending_service",uid,req,"audio",
                  "packaged_original_service_binding" if available else "original_voice_unbound",formula,"r08_exact_services",
                  gate={"service":name,"first_watch_only":step.get("first_watch_only",False)},
                  proof={"host_step_site":step["site"],"original_miss":step.get("unbound_voice_request")})
    r23=document("r13_23a_cas_delta")
    exact=r23["exact_consumer"]
    opening=all_services[exact["service"]][exact["scene"]]
    assert (opening["source"],opening["scene"],opening["requires_fresh"])==("OTR",exact["scene"],True)
    assert (exact["native_entry"],exact["original_parent"],exact["G734"])==(158,"s03c_20a.tob@16588",0)
    ordinary={"source":"OTR","scene":exact["scene"],"site":exact["site"],"use_id":696925,
              "asset_key":exact["asset_key"],"role":"background_image"}
    assert matching_selection(index.db,"image_r13",ordinary,"held_unresolved_source_media")[0] is None
    assert r23["activation_bindings_created"]==0 and opening["background"]["size"]==[800,600]
    gate={"service":exact["service"],"requires_fresh":True,"G734":0,"native_entry":158,"original_parent":exact["original_parent"]}
    uses=document("r13_23a_original_uses")["uses"]
    for row,kind,role,pc,uri in zip(uses,("audio","audio","image"),("bgm_intro","bgm_loop","background_image"),
                                   (1473,1473,1568),(opening["bgm"]["intro"],opening["bgm"]["loop"],opening["background"]["file"]),strict=True):
        assert row["source"]=="OTR" and row["scene"]==exact["scene"] and row["sha256"]==uri_sha(index,uri)
        assert row["path"]==uri.removeprefix("res://")
        req=dict(row,site={"coordinate":"TOB_FILE","offset":pc},role=role)
        index.use("otr_23a_original_service",row["use_id"],req,kind,"packaged_original_service_binding",
                  index.recipe("file",{"main":row["sha256"]}),"r13_23a_original_uses",gate=gate,
                  geometry={"logical_rect_xywh":r23["logical_rect_xywh"]} if kind=="image" else None,
                  proof={"source_record_sha256":row["record_sha256"],"original_service_uri":uri,
                         "host_scene":exact["host_scene"],"host_step":exact["host_step"],"service_table_sha256":SERVICE_SHA})
    index.note("r13_original_service_bindings",{
        "np_ending":{"uses":[718293,718294,718295,718292,725833],"unbound_voice":725832,
                     "scope":"packaged end_oretuba host service table; original 718291 remains its own query"},
        "otr_23a_open":{"uses":[696923,696924,696925],"ordinary_image_admissions_added":0,"fresh_gate":gate},
        "service_table_sha256":SERVICE_SHA})


def compile_catalog(output):
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"catalog destination already exists: {output.name}")
    verify_hash(LIB/"r04/catalog.sqlite3",R04_CATALOG)
    old,prior_objects,*_=paired_inputs("r12",PRIOR_INDEX,PRIOR_PLAN,PRIOR_PRELUDE)
    release,objects,main,side,native=paired_inputs("r13",INDEX,PLAN,PRELUDE)
    assert native==739
    with TemporaryDirectory(prefix="r05-compile-",dir=LIB) as temporary:
        stage=Path(temporary)/"release"
        stage.mkdir()
        destination=stage/"catalog.sqlite3"
        with closing(delta.baseline.db_read(LIB/"r04/catalog.sqlite3")) as source,closing(sqlite3.connect(destination)) as db:
            source.backup(db)
            db.execute("PRAGMA foreign_keys=ON")
            with db:
                db.executescript("BEGIN; "+SQL)
                index=gen.Index(db)
                pins,document=pin_evidence(index,release)
                delta.pin_delivery(index,"r13_common_image_index",release/"runtime",DATA/"image-library",main)
                delta.pin_delivery(index,"r13_prelude_image_index",release/"prelude",DATA/"prelude-image-admission",side)
                admitted,retired=delta.apply_image_object_delta(db,objects,prior_objects,delta=(7,10))
                adopt=document("r13_adoption")
                assert admitted==set(adopt["new"]) and retired==set(adopt["removed"])
                copied=delta.carry_other_programs(index,predecessor=prior.PACKAGE,package=PACKAGE,image_domain="image_r12")
                index=gen.Index(db)
                index.known={sha:kind for sha,kind in index.known.items() if sha not in retired}
                index.recipes={row[0] for row in db.execute("SELECT recipe_id FROM recipe")}
                with closing(delta.baseline.db_read(gen.CATALOG)) as authority:
                    calls={key:(s,c,a,g,p) for key,s,c,a,g,p in authority.execute(
                        "SELECT call_key,source,scene,asset_key,geometry_json,gate_json FROM source_call")}
                art={row[0] for row in db.execute("SELECT item_key FROM backlog WHERE group_key='art_identity'")}
                changes,counts,art_hits=delta.common_updates(index,old/"runtime",release/"runtime",calls,art,
                    old_version="r12",version="r13",expected_shards=40,expected_selected=EXPECTED_COMMON,
                    expected_holds=(1056,103),reinstated_ids=("6298",),record=record)
                side_changes,side_count,side_art=delta.prelude_updates(index,old/"prelude",release/"prelude",art,
                    predecessor_prefix="r12_prelude_admission_scene:",next_prefix="r13_prelude_admission_scene:",
                    expected=(2,20),record=record)
                restore_aliases(index,document)
                active_eyes=register_eye_proofs(index,document)
                register_services(index,document)
                special=document("r13_special_consumer_input")
                assert special["index_sha256"]==INDEX and len(special["calls"])==1603
                db.execute("DELETE FROM backlog WHERE group_key='special_consumer'")
                for row in special["calls"]:
                    r=row["request"]
                    index.backlog("special_consumer",gen.encode([r["source"],r["scene"],r["use_id"],r["site"],r.get("role")]),row["result"],row)
                index.note("r13_special_consumer_totals",special["totals"])
                lows={r["lower"]["sha256"] for r in document("r13_raster_variant_inputs")["pairs"]}
                assert len(lows)==37 and lows.isdisjoint(index.known) and HIY_E in index.known and HIY_I in index.known
                absent=gen.encode(sorted(lows|retired))
                assert not db.execute("""SELECT 1 FROM recipe_part p JOIN original_use u USING(recipe_id)
                    WHERE p.object_sha256 IN(SELECT value FROM json_each(?)) LIMIT 1""",(absent,)).fetchone()
                live="SELECT recipe_id FROM original_use WHERE recipe_id IS NOT NULL"
                db.execute(f"DELETE FROM recipe_part WHERE recipe_id NOT IN ({live})")
                db.execute(f"DELETE FROM recipe WHERE recipe_id NOT IN ({live})")
                db.executemany("DELETE FROM object WHERE sha256=?",((sha,) for sha in sorted(retired)))
                assert not db.execute("SELECT 1 FROM object WHERE sha256 IN(SELECT value FROM json_each(?)) LIMIT 1",(absent,)).fetchone()
                assert db.execute("SELECT count(*) FROM image_r05_delta").fetchone()==(225,)
                assert db.execute("SELECT count(*) FROM object").fetchone()==(40918,)
                assert dict(db.execute("SELECT delivery_scope,count(*) FROM package_file GROUP BY delivery_scope"))=={
                    "runtime_media":40906,"packaged_text_sidecar":12}
                assert db.execute("SELECT count(*) FROM archive_alias").fetchone()==(29,)
                assert not list(db.execute("PRAGMA foreign_key_check")) and db.execute("PRAGMA integrity_check").fetchone()==("ok",)
                media=delta.verify_package_media(db,admitted,package=PACKAGE,expected=EXPECTED_MEDIA)
                sources={s:{"rows":n,"with_recipe":r} for s,n,r in db.execute(
                    "SELECT source,count(*),count(recipe_id) FROM original_use GROUP BY source ORDER BY source")}
                assert len(sources)==6
                summary={"release":"six-source-runtime-library/r05","windows_baseline":"windows-common-r08","pck_sha256":PCK,
                         "image_index_sha256":INDEX,"image_plan_sha256":PLAN,"prelude_index_sha256":PRELUDE,
                         "closed_runtime_objects":40906,"packaged_text_sidecars_excluded_from_runtime_count":12,"source_queries":sources}
                report={"schema":"wingless-six-source-catalog-upgrade/1","catalog_version":"r05","predecessor":"r04",
                        "previous_catalog_sha256":R04_CATALOG,**summary,"runtime_same_file_id":40906,
                        "scope_counts":dict(media),"new_media_hard_links":0,"media_bytes_copied":0,
                        "admitted_previously":sorted(admitted),"retired_from_this_version":sorted(retired),
                        "confirmed_low_variants_absent":sorted(lows),"hiy_current_normal_e_sha256":HIY_E,
                        "hiy_current_i_sha256":HIY_I,"same_art_shared_by_number_of_sources":{"2":754,"3":402,"4":55},
                        "common_delta_shards":changes,"common_delta_options":[{"source":s,"status":t,"count":n} for (s,t),n in sorted(counts.items())],
                        "prelude_delta_shards":side_changes,"prelude_delta_options":side_count,"prelude_media_in_common_pool":native,
                        "archive_only_requests_added":103,"eye_program_registrations":active_eyes,"known_art_identities_touched":sorted(art_hits|side_art.keys()),
                        "special_consumers":special["totals"],"unchanged_other_source_pins":copied,"package_readback_pins":pins,
                        "runtime_receipts":{
                            "ot_s02_01a":"private window loaded old slot at line-13 and continued to line-15; audio streams present, WASAPI sample did not close cleanly",
                            "ot_s02_03a":"private window rendered original eye card and received child return before line-15",
                            "np_legacy_and_r10":"both actual exported Player paths entered ending from real saves, drew the three catalog objects and returned to a usable title under accelerated headless execution",
                            "otr_23a":"on new epoch from authentic saved parent, opened actual exact fresh service and resolved ZZ04 from the single pool",
                            "promotion_hold":"private-window s01_04a original path reached line-15 without emitting the expected chapter-card action",
                        },
                        "catalog_owner_launched_game":False,"current_pointer_changed_by_compiler":False}
                delta.baseline.replace_note(db,"scope",summary)
                index.note("r05_upgrade",report)
                db.execute("UPDATE inventory_info SET value=? WHERE key='readback'",(gen.encode({
                    "catalog_release":"r05","runtime_paths":40906,"packaged_text_sidecars":12,
                    "checked_against_actual_same_file_ids":40918,"media_bytes_copied":0,"new_hard_links_created_in_this_upgrade":0,
                }),))
            db.execute("VACUUM")
        for name,sha in HISTORY.items():
            verify_hash(LIB/name/"catalog.sqlite3",sha)
        report["catalog_sha256"]=digest(destination)
        (stage/"upgrade-receipt.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        stage.rename(output)
    print(json.dumps({k:report[k] for k in ("catalog_sha256","runtime_same_file_id","common_delta_options",
              "prelude_delta_options","eye_program_registrations","archive_only_requests_added","current_pointer_changed_by_compiler")},ensure_ascii=False))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review-output",required=True,metavar="r05-review-NAME")
    args=parser.parse_args()
    if not re.fullmatch(r"r05-review-[a-zA-Z0-9-]+",args.review_output):
        parser.error("use an unoccupied r05-review-NAME directory")
    compile_catalog(LIB/args.review_output)
