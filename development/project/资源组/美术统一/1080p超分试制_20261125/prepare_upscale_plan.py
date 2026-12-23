"""Prepare a read-only, source-pinned 1080p worklist. This script creates plans only."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from contextlib import closing
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import json
import sys

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[2]
GALLERY=PROJECT.parents[1]/"工具/五源素材索引/图片总目录"
TOOLS=PROJECT/"编程组/统一素材索引"
POSES=HERE.parent/"五源立绘超分前清点_20261125"
STAGE=(1920,1080)
OUTPAINT_MODEL="image2.6-sunburst"
KIND=("portrait","cutin","cg","background")
LABEL={"portrait":"角色立绘","cutin":"角色切入","cg":"事件 CG","background":"背景"}
BASE_KEY=("OT","OT:PIC.LPK/bg06_0.elg")
STATE_KEY=("OT","OT:PIC.LPK/bg06_1.elg")
REFERENCE_PNG="pc-bg06_1.png"
STAGE_EVIDENCE={"stage_size":list(STAGE),"origin":"top_left_y_down",
    "source":str(PROJECT/"编程组/krkr/game/ui_movie.tjs"),"line":170}
PENDING="planned_not_started"
TRIAL="test_planned_pending"
sys.path.insert(0,str(TOOLS))
from build_portrait_expressions import DEFAULT_DB, original_db_asset, read_db, read_assignment

def address(reference):
    return reference["source"],reference["key"]

def digest_file(path):
    return sha256(path.read_bytes()).hexdigest()

def stable_id(prefix,*parts):
    return prefix+"-"+sha256(json.dumps(parts,ensure_ascii=False,sort_keys=True).encode("utf8")).hexdigest()[:16]

def read_rows(path):
    with path.open(encoding="utf-8-sig") as f:
        yield from map(json.loads,f)

def save_json(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf8")

def save_rows(path,values):
    with path.open("w",encoding="utf8",newline="\n") as f:
        for item in values:
            f.write(json.dumps(item,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n")

def half_up(v):
    return (2*v.numerator+v.denominator)//(2*v.denominator)

def visible_fit(size,cutin):
    w,h=size
    s=min(Fraction(STAGE[0],w),Fraction(STAGE[1],h))
    fw,fh=half_up(s*w),half_up(s*h)
    x,y=(STAGE[0]-fw)//2,(STAGE[1]-fh)//2
    r,b=x+fw,y+fh
    edge_regions=[[0,0,STAGE[0],y],[0,y,x,b],[r,y,STAGE[0],b],[0,b,STAGE[0],STAGE[1]]]
    missing=[q for q in edge_regions if q[0]<q[2] and q[1]<q[3]]
    dims_differ=tuple(size)!=STAGE
    return {"contract":"full_stage_png_preserve_original_composition",
            "source_canvas":size,"target_canvas":list(STAGE),
            "provisional_content_rect":[x,y,r,b],
            "uniform_scale_numerator":s.numerator,"uniform_scale_denominator":s.denominator,
            "rois":"all coordinates half-open, top-left; after filter expand component support if needed",
            "outpainting":{"source_dimensions_differ":dims_differ,
                "planned_model":OUTPAINT_MODEL if dims_differ else None,
                "missing_stage_regions":missing,"needs_edge_outpainting":bool(missing),
                "source_pixels_protected":True,
                "edge_completion":"outpaint_missing_artwork_and_continue_truncated_foreground",
                "acceptance":"native_transparency_preserved_and_missing_artwork_verified",
                "placeholder_borders_accepted":False},
            "alpha":{"preserve_native_transparent_regions":True,
                "preserve_cut_in_transparency":cutin,
                "continue_edge_truncated_foreground_in_missing_regions":True},
            "composition_review_pending":True}

def fit_patch_envelope(rect,fit):
    n,d=fit["uniform_scale_numerator"],fit["uniform_scale_denominator"]
    xo,yo=fit["provisional_content_rect"][:2]
    l,t,r,b=rect
    return [xo+l*n//d,yo+t*n//d,xo+(r*n+d-1)//d,yo+(b*n+d-1)//d]

def blank_result():
    return {"output_path":None,"output_sha256":None,"rgba_sha256":None,"model_or_tool_receipt":None,
            "composite_verification":None,"visual_acceptance":None,"runtime_acceptance":None}

class Originals:
    def __init__(self,gallery,db):
        self.gallery=gallery
        self.db=db
        self.master_map={}
        self.members=defaultdict(list)
        for row in read_rows(gallery/"picture-members.jsonl"):
            m=address(row["main"])
            key=row["group"]
            if key in self.master_map and self.master_map[key]!=m:
                raise ValueError(f"正式画卡来源不唯一 {key}")
            self.master_map[key]=m
            self.members[key].append(row)
        self.assets={}
    def from_address(self,where,card=None):
        if where not in self.assets:
            o=original_db_asset(self.db,where)["original"]
            item={"source":where[0],"key":where[1],"name":o["name"],
                 "native_canvas":[o["width"],o["height"]],"rgba_sha256":o.get("visual_sha256"),
                 "original_bytes_sha256":o["raw_sha256"],"source_format":o.get("format") or o.get("visual_format"),
                 "original_locator":o["locator"],"original_anchor":o.get("original_asset_anchor"),
                 "alpha_range":o.get("alpha_range"),"readback_status":"formal_original_fingerprint",
                 "original_uses":{"source":where[0],"key":where[1],"lookup":"formal_original_asset_index"}}
            if o.get("frame_count")!=1 or not item["rgba_sha256"]:
                raise ValueError(f"排单源缺单帧原件指纹 {where}")
            self.assets[where]=item
        return {**self.assets[where],"formal_card_id":card}
    def frame(self,reference,card=None):
        raw=self.from_address(address(reference),card)
        if "rgba_sha256" in reference:
            assert raw["rgba_sha256"]==reference["rgba_sha256"]
        if "size" in reference:
            assert raw["native_canvas"]==reference["size"]
        if "anchor" in reference and reference["anchor"] is not None:
            raw["original_anchor"]=reference["anchor"]
        return raw
    def shortlist(self,cid):
        return [{"source":r["source"],"key":r["key"],"name":r["name"],"source_category":r["category"],
                 "relation":r["relation"]} for r in self.members[cid]]

def empty_job(cid,classification,source,profile,roles):
    job={"card":cid,"art_roles":sorted(roles),"queue_kind":classification,
         "source":source,"status":PENDING,"geometry":profile,"batch_id":None,
         "test_authorized":False,"result":blank_result()}
    job["job_id"]=stable_id(classification,source["rgba_sha256"],source["native_canvas"],
                            profile["contract"],cid if classification=="portrait" else None)
    return job

def archive_entry(role,cid,raw,extra=None):
    return {"policy":role,"card":cid,"source":raw,"plan":"archive_reference_only_no_generation",
            "result":blank_result(),**(extra or {})}

def curate_inputs(gallery,poses,db):
    paths={
        "catalogue":gallery/"catalog.js","member_mapping":gallery/"picture-members.jsonl",
        "portrait_recipes":gallery/"portrait-expressions.js","portrait_worklist":poses/"主图分组.jsonl",
        "background_recipes":gallery/"background-variants.js",
        "background_manifest":gallery/"背景差分/manifest.json"
    }
    pins={k:{"path":str(p),"sha256":digest_file(p)} for k,p in paths.items()}
    data=read_assignment(paths["catalogue"],"PictureCatalogue")
    expr=read_assignment(paths["portrait_recipes"],"PortraitExpressions")
    bg=read_assignment(paths["background_recipes"],"BackgroundVariants")
    assert bg["verified_patch_manifest"]["sha256"]==pins["background_manifest"]["sha256"]
    assert bg["gallery_catalogue_sha256"]==pins["catalogue"]["sha256"]
    assert bg["gallery_picture_members_sha256"]==pins["member_mapping"]["sha256"]
    catalog={r["id"]:r for r in data["cards"]}
    por=expr["cards"]
    base_cards=set(expr["art_worklist"]["main_cards"])
    own=Originals(gallery,db)
    groups={r["proposed_master"]["card"]:r for r in read_rows(paths["portrait_worklist"])}
    assert set(groups)==base_cards and len(base_cards)==327
    raw_members=defaultdict(set)
    for r in read_rows(paths["member_mapping"]):
        if r["category"] in KIND:
            raw_members[r["category"]].add(address(r))
    canonical_by_role={k:{r["id"] for r in catalog.values() if k in r["categories"]} for k in KIND}
    archive=[]
    jobs=[]
    unique_screen={}
    for cid,r in sorted(groups.items(),key=lambda it:it[1]["number"]):
        raw=own.frame(por[cid]["target"],cid)
        profile={"contract":"native_sprite_via_actual_stage_binding","stage":STAGE_EVIDENCE,"target_canvas":None,
                 "required_original_stage_anchor":raw["original_anchor"],"destination_stage_position":None,
                 "scale_into_stage":None,"actual_scene_transform_proof_pending":True,
                 "alpha":"retain_straight_rgba_and_native_silhouette"}
        job=empty_job(cid,"portrait",raw,profile,["portrait"])
        job.update(character=r["character"],character_id=r["character_id"],pose_group=r["number"],
                   pose_evidence=r["source_pose_hints"],selection_basis=r["reason_for_master"],
                   source_members=own.shortlist(cid),preview=catalog[cid]["preview"],prompt_id="P-portrait")
        jobs.append(job)
    for c in por.values():
        role=c["art_worklist"]["role"]
        cid=c["card"]
        if role in {"retained_full","non_portrait"}:
            archive.append(archive_entry("portrait_full_original_retained" if role=="retained_full" else "non_portrait_text_or_mask",
                cid,own.frame(c["target"],cid),{"pose_group":c["art_worklist"].get("group_id"),
                "reason":c.get("whole_retention_reason")}))
        for fx in c.get("original_effect_variants",()):
            entry=archive_entry("independent_original_effect",cid,own.frame(fx,cid),
                               {"description":fx["description"],"original_gallery_png":fx.get("full_url"),
                                "comparison_url":fx.get("comparison_url")})
            archive.append(entry)
    used_bg={card:bg["cards"][original] for card,original in bg["formal_selected_recipes"].items()}
    ads={k for k,v in used_bg.items() if v["status"]=="patch"}
    indexed_thumbnail={k for k,v in used_bg.items() if v.get("retain_reason")=="original_gallery_thumbnail_as_its_own_file"}
    for cid in sorted(indexed_thumbnail):
        archive.append(archive_entry("background_family_system_gallery_thumb",cid,own.frame(used_bg[cid]["target"],cid)))
    source_cross=[]
    for cid,c in sorted(catalog.items()):
        roles=set(c["categories"])&{"cutin","cg","background"}
        if not roles or cid in ads|indexed_thumbnail:
            continue
        raw=own.from_address(own.master_map[cid],cid)
        # Shared CG/background cards have the identical output geometry and retain both original uses.
        slot="cutin" if "cutin" in roles else ("background" if "background" in roles else "cg")
        profile=visible_fit(raw["native_canvas"],slot=="cutin")
        job=empty_job(cid,slot,raw,profile,roles)
        signature=(raw["rgba_sha256"],tuple(raw["native_canvas"]),slot=="cutin")
        alias=unique_screen.get(signature)
        if alias:
            alias["same_exact_frame_cards"].append(cid)
            alias["art_roles"]=sorted(set(alias["art_roles"])|roles)
            source_cross.append({"formal_card":cid,"shared_job_id":alias["job_id"],"roles":slot,
                                 "relation":"identical_rgba_and_target_contract"})
            continue
        job.update(same_exact_frame_cards=[cid],preview=c["preview"],source_members=own.shortlist(cid),
                   selection_basis="formal_picture_master_verified_at_original_archive",
                   prompt_id={"cutin":"P-cutin","cg":"P-cg","background":"P-background"}[slot])
        if cid in used_bg:
            v=used_bg[cid]
            job["background_original_recipe"]=v["id"]
            job["foreground_time_group"]=v["group"]
        unique_screen[signature]=job
        jobs.append(job)
        if len(roles)>1:
            source_cross.append({"formal_card":cid,"shared_job_id":job["job_id"],"roles":sorted(roles),
                                 "relation":"same_catalogue_card_dual_usage_roles"})
    by_card={}
    for job in jobs:
        for cid in job.get("same_exact_frame_cards",[job["card"]]):
            by_card[cid]=job
    modules=[]
    native_technical={}
    for cid,row in sorted(por.items()):
        work=row["art_worklist"]
        if work["role"] not in {"exact_component","retained_component"}:
            continue
        target=own.frame(row["target"],cid)
        base=own.frame(row["base"],row["base"]["card"])
        patch=row["patch"]
        mode="direct_current_master" if work["role"]=="exact_component" else "preserve_required_original_technical_base"
        ref=by_card[work["main_card"]]
        if mode=="direct_current_master":
            assert base["rgba_sha256"]==ref["source"]["rgba_sha256"]
            tech=None
        else:
            key=address(base)
            if key not in native_technical:
                native_technical[key]={"technical_base_id":stable_id("BASE",key,base["rgba_sha256"]),"source":base,
                    "policy":"preserve_native_and_test_stage_binding_later","component_routes":[],"result":blank_result()}
            tech=native_technical[key]["technical_base_id"]
        raw_rect=patch["rect"]
        module={"job_id":stable_id("P-MODULE",cid),"art_roles":["portrait"],"target_card":cid,"pose_group":work["group_id"],
                "depends_on_master_job":ref["job_id"] if tech is None else None,
                "technical_base_id":tech,"base_selection":mode,"base":base,"target":target,
                "source_patch":{"relative_path":patch["url"],"sha256":patch["sha256"],"bytes":patch["bytes"]},
                "geometry":{"native_rect":raw_rect,"native_origin_shift":patch["translation"],"native_target_canvas":target["native_canvas"],
                            "stage":STAGE_EVIDENCE,"target_stage_rect":None,"actual_stage_binding_pending":True},
                "source_context_key":stable_id("CROP",patch["sha256"],base["rgba_sha256"],raw_rect,patch["translation"],target["native_canvas"]),
                "prompt_id":"P-face-module","status":PENDING,"test_authorized":False,"batch_id":None,"result":blank_result()}
        if tech:
            native_technical[key]["component_routes"].append(module["job_id"])
        modules.append(module)
    bg_by_id=bg["cards"]
    for cid in sorted(ads):
        row=used_bg[cid]
        origin=bg_by_id[row["base_id"]]
        base=own.frame(origin["target"],origin["target"]["card"])
        ref=by_card[base["formal_card_id"]]
        target=own.frame(row["target"],cid)
        patch=row["patch"]
        envelope=fit_patch_envelope(patch["rect"],ref["geometry"])
        module={"job_id":stable_id("BG-MODULE",cid),"art_roles":["background"],"target_card":cid,
                "depends_on_master_job":ref["job_id"],"technical_base_id":None,
                "base_selection":"native_layout_and_time_must_match",
                "base":base,"target":target,"display_time":row["display_time"],"state":row["state"],"platform":row["platform"],
                "source_patch":{"relative_path":patch["url"],"sha256":patch["sha256"],"bytes":patch["bytes"]},
                "geometry":{"native_rect":patch["rect"],"native_origin_shift":patch["shift"],"native_target_canvas":target["native_canvas"],
                            "planned_1080p_enclosing_rect":envelope,"target_stage_rect":None,
                            "final_expanded_or_cropped_rect_pending_resampling_verification":True},
                "source_context_key":stable_id("CROP",patch["sha256"],base["rgba_sha256"],patch["rect"],patch["shift"],target["native_canvas"]),
                "prompt_id":"P-bg-module","status":PENDING,"test_authorized":False,"batch_id":None,"result":blank_result()}
        modules.append(module)
    bg_alternatives=[]
    for family in bg["families"]:
        for group in family["groups"]:
            if group["platform"]!="PSV":
                continue
            base=bg_by_id[group["base_id"]]
            item={"family":family["id"],"group_id":group["id"],"display_time":group["display_time"],
                "scope":"archive_native_platform_alternative_no_default_generation","base":base["target"],
                "geometry":visible_fit(base["target"]["size"],False),"states":[]}
            for vid in group["variant_ids"]:
                r=bg_by_id[vid]
                item["states"].append({"state":r["state"],"native_ref":r["target"],"formal_card_id":r["target"]["card"],
                    "native_patch":{"source_canvas":r["target"]["size"],"rect":r["patch"]["rect"],"shift":r["patch"]["shift"],
                      "url":r["patch"]["url"],"sha256":r["patch"]["sha256"]},
                    "planned_stage_enclosing_rect":fit_patch_envelope(r["patch"]["rect"],item["geometry"])})
            bg_alternatives.append(item)
    test_master=next(row for row in jobs if address(row["source"])==BASE_KEY)
    test_patch=next(row for row in modules if address(row["target"])==STATE_KEY)
    assert test_patch["depends_on_master_job"]==test_master["job_id"]
    assert test_master["source"]["native_canvas"]==[800,600] and test_patch["geometry"]["native_rect"]==[284,173,549,394]
    assert test_master["geometry"]["provisional_content_rect"]==[240,0,1680,1080]
    for row in (test_master,test_patch):
        row.update(status=TRIAL,test_authorized=True,batch_id="TEST-01",execution_owner="main_agent_actual_receipts_only")
    test_master["geometry"]["trial_only_requested_outer_operation"]="complete_both_side_regions_with_image2.6-sunburst"
    test_master["geometry"]["trial_protected_center"]=[240,0,1680,1080]
    test_master["geometry"]["trial_side_regions"]=[[0,0,240,1080],[1680,0,1920,1080]]
    assert test_master["geometry"]["outpainting"]["missing_stage_regions"]==test_master["geometry"]["trial_side_regions"]
    test_patch["source_patch"]["original_verified_component_label"]=REFERENCE_PNG
    assert test_patch["geometry"]["planned_1080p_enclosing_rect"]==[751,311,1229,710]
    assert len(jobs)==1505 and len(modules)==868 and len(native_technical)==9
    assert Counter(x["policy"] for x in archive)=={"portrait_full_original_retained":203,
            "independent_original_effect":1,"non_portrait_text_or_mask":30,"background_family_system_gallery_thumb":1}
    expected_coverage=base_cards|canonical_by_role["cutin"]|canonical_by_role["cg"]|canonical_by_role["background"]
    allocated=set(by_card)|{m["target_card"] for m in modules if m["art_roles"]==["background"]}
    assert allocated==expected_coverage
    return pins,canonical_by_role,raw_members,jobs,modules,archive,native_technical,source_cross,bg_alternatives,test_master,test_patch

def plan_batches(jobs,modules,master,patch):
    batches=[{"batch_id":"TEST-01","phase":"current_small_trial","status":TRIAL,"authorized":True,
              "items":[master["job_id"],patch["job_id"]],"dependency_order":[master["job_id"],patch["job_id"]]}]
    def chunks(rows_in,kind,size,phase):
        pending=[x for x in rows_in if x["status"]==PENDING]
        for n in range(0,len(pending),size):
            block=pending[n:n+size]
            batch=f"PLAN-{kind.upper()}-{n//size+1:03d}"
            for row in block:
                row["batch_id"]=batch
            depends=sorted({r["depends_on_master_job"] for r in block if r.get("depends_on_master_job")})
            bases=sorted({r["technical_base_id"] for r in block if r.get("technical_base_id")})
            batches.append({"batch_id":batch,"phase":phase,"authorized":False,"status":PENDING,
                            "items":[r["job_id"] for r in block],"requires_accepted_master_jobs":depends,
                            "requires_native_technical_bases":bases})
    for k,size in (("portrait",8),("cutin",6),("cg",8),("background",8)):
        options=[r for r in jobs if r["queue_kind"]==k]
        options.sort(key=lambda r:(r.get("character_id",r.get("foreground_time_group","")),r["source"]["native_canvas"],
                                   r["source"]["name"].casefold(),r["card"]))
        chunks(options,k,size,"future_full_image")
    active=[r for r in modules if r["art_roles"]==["portrait"] and r["technical_base_id"] is None]
    active.sort(key=lambda r:(r["depends_on_master_job"],r["pose_group"],r["target"]["name"]))
    chunks(active,"portrait-direct",12,"future_module_after_main_approval")
    alt=[r for r in modules if r["technical_base_id"]]
    alt.sort(key=lambda r:(r["technical_base_id"],r["target"]["name"]))
    chunks(alt,"portrait-native-base",7,"future_technical_grid_after_stage_review")
    streets=[r for r in modules if r["art_roles"]==["background"]]
    streets.sort(key=lambda r:(r["depends_on_master_job"],r["state"],r["target"]["name"]))
    chunks(streets,"background-ads",7,"future_module_after_main_approval")
    jobs_in_order=[k for b in batches for k in b["items"]]
    assert len(set(jobs_in_order))==len(jobs_in_order)==len(jobs)+len(modules)
    return batches

def write_plan(gallery,poses,output,db):
    with closing(read_db(db)) as connection:
        bundle=curate_inputs(gallery,poses,connection)
    pins,roles,sources,jobs,modules,archive,tech,cross,alts,sample_master,sample_patch=bundle
    batches=plan_batches(jobs,modules,sample_master,sample_patch)
    tables={"原画排单.jsonl":jobs,"组件排单.jsonl":modules,"批次计划.jsonl":batches,"原样保留.jsonl":archive,
            "原技术基图.jsonl":list(tech.values()),"交叉用途.jsonl":cross,"背景PSV原生另档.jsonl":alts}
    output.mkdir(parents=True,exist_ok=True)
    for file,value in tables.items():
        save_rows(output/file,value)
    p=[m for m in modules if m["art_roles"]==["portrait"]]
    b=[m for m in modules if m["art_roles"]==["background"]]
    intersections=[{"class_a":left,"class_b":right,"shared_formal_cards":len(roles[left]&roles[right])}
                   for i,left in enumerate(KIND) for right in KIND[i+1:] if roles[left]&roles[right]]
    count={"formal_cards":{k:len(v) for k,v in roles.items()},"formal_addresses":{k:len(v) for k,v in sources.items()},
           "distinct_formal_card_union":len(set.union(*roles.values())),"cross_category_overlap":intersections,
           "full_picture_jobs":len(jobs),"full_picture_job_owner_counts":dict(Counter(r["queue_kind"] for r in jobs)),
           "full_picture_job_role_counts":{k:sum(k in row["art_roles"] for row in jobs) for k in KIND},
           "exact_rgba_cross_distinct_card_jobs":sum(x["relation"]=="identical_rgba_and_target_contract" for x in cross),
           "duplicate_role_only_shared_jobs":sum(x["relation"]=="same_catalogue_card_dual_usage_roles" for x in cross),
           "component_routes":{"portrait":len(p),"background":len(b)},
           "component_native_pngs":{"portrait":len({m["source_patch"]["sha256"] for m in p}),
                                    "background":len({m["source_patch"]["sha256"] for m in b})},
           "component_native_source_contexts":{"portrait":len({m["source_context_key"] for m in p}),
                                               "background":len({m["source_context_key"] for m in b})},
           "portrait_components_direct_master":sum(r["technical_base_id"] is None for r in p),
           "portrait_components_other_base":sum(r["technical_base_id"] is not None for r in p),
           "distinct_original_technical_bases":len(tech),
           "archive_reference_counts":dict(Counter(r["policy"] for r in archive)),
           "bg_06_07_source_only_alternative_psv_bases":len(alts),
           "bg_06_07_source_only_alternative_psv_components":sum(len(g["states"]) for g in alts),
           "current_trial_tasks":sum(x["test_authorized"] for x in jobs+modules),
           "planned_only_no_results":sum(x["status"]==PENDING for x in jobs+modules),
           "verified_outputs":0,"future_planning_boxes":len(batches)-1}
    assert count["component_native_pngs"]=={"portrait":725,"background":42}
    summary={"schema":"five-source-1080p-worklist/1","state":"planning_only","source_pins":pins,"native_stage":STAGE_EVIDENCE,
             "counts":count,"current_trial":{"batch_id":"TEST-01","status":TRIAL,"items":[sample_master["job_id"],sample_patch["job_id"]],
                "master":sample_master["source"],"patch_target":sample_patch["target"],"source_component":sample_patch["source_patch"],
                "visual_input_center":sample_master["geometry"]["trial_protected_center"],
                "source_patch_xyxy_exclusive":sample_patch["geometry"]["native_rect"],
                "provisional_output_patch_envelope":sample_patch["geometry"]["planned_1080p_enclosing_rect"],
                "planned_model_for_missing_artwork":OUTPAINT_MODEL,
                "actual_receipt_relative_path":"TEST-01/试制回执.json",
                "results":"to_be_written_from_actual_test_receipts_by_main_agent"},
             "output_sha256":{f:digest_file(output/f) for f in tables}}
    save_json(output/"覆盖与试制摘要.json",summary)
    print(json.dumps(count,ensure_ascii=False))

if __name__=="__main__":
    p=ArgumentParser(description=__doc__)
    p.add_argument("--gallery",type=Path,default=GALLERY)
    p.add_argument("--poses",type=Path,default=POSES)
    p.add_argument("--output",type=Path,default=HERE)
    p.add_argument("--db",type=Path,default=DEFAULT_DB)
    a=p.parse_args()
    write_plan(a.gallery,a.poses,a.output,a.db)
