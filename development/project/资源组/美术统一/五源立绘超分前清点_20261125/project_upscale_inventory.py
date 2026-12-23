"""Project the common-pose artwork worklist and role labels onto a new formal catalogue."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from contextlib import ExitStack, closing
from copy import deepcopy
import gzip
from hashlib import sha256
import json
from pathlib import Path

from compile_inventory import (
    HERE, RAW_BASE, RAW_FULL, RAW_PATCH,
    addr, counters, digest, gallery_link, json_dump, jsonl, read_js, relative_gallery_card, save_jsonl,
    target_ref, choose,
)
from measure_candidates import (
    OriginalReader, compose, inverse, family_metrics, DEFAULT_DB, original_db_asset, read_db,
)
from build_portrait_expressions import MEDIA, PUBLISH_SCRIPT, jbytes, install_file

ROLE = {
    "chosen_art_master":"master",
    "exact_current_patch_from_master":"exact_component",
    "existing_patch_preserve_its_base":"retained_component",
    "retain_own_full_original":"retained_full",
}

def historical_data(path, name):
    summary = json.loads((path/"快照摘要.json").read_bytes())
    record = summary[name]
    packed = (path/record["entry"]).read_bytes()
    data = gzip.decompress(packed) if record["entry"].endswith(".gz") else packed
    if sha256(data).hexdigest()!=record["sha256"]:
        raise ValueError(f"1410 卡快照数据变化 {name}")
    return data

def snapshot_rows(path, name):
    return [json.loads(line) for line in historical_data(path,name).splitlines()]

def related_sets(ids, links):
    roots = {i:i for i in ids}
    def find(i):
        while roots[i]!=i:
            i=roots[i]
        return i
    for members in links:
        current=sorted({find(m) for m in members})
        for child in current[1:]:
            roots[child]=current[0]
    return find

def native_identity(row):
    return row["rgba_sha256"],tuple(row["size"])

def old_geometry(older, fresh, proofs):
    graph=defaultdict(dict)
    def add(i,j,g,rank,label):
        if i==j:
            return
        graph[i][j]=g,rank,label
        graph[j][i]=inverse(g),rank,label
    reverse={}
    for group in older:
        records=group["reference_cards"]
        anchor=min(records,key=lambda row:row["index"])
        root=anchor["index"]
        central=tuple(anchor["image_metrics"]["scale_and_offset_to_group"])
        for row in records:
            src=row["source"]
            i=row["index"]
            reverse[addr(src)]=i
            for m in row["original_members"]:
                if m["rgba_sha256"]==src["rgba_sha256"] and m["native_canvas"]==src["size"]:
                    reverse[addr(m)]=i
            g=tuple(row["image_metrics"]["scale_and_offset_to_group"])
            add(i,root,compose(g,inverse(central)),1,{"kind":"frozen_original_pose_grid","pair":[i,root]})
    for r in fresh.values():
        reverse[addr(r["target"])]=r["index"]
    for proof in proofs:
        left=reverse.get(addr(proof["left"]))
        right=reverse.get(addr(proof["right"]))
        if left is None or right is None:
            continue
        t=proof["left_to_right"]
        g=(float(t["scale"]),*map(float,t["translation"]))
        if len(g)!=3 or g[0]<=0:
            raise ValueError(f"正式尺寸配准没有转换坐标 {proof}")
        add(left,right,g,3,{"kind":"official_native_size_registration","pair":[left,right],
                           "evidence":proof.get("evidence",[])})
    return graph

def frame_links(graph, all_indices, current_indices):
    from measure_candidates import frame_tree
    _, paths = frame_tree(graph,all_indices)
    if not set(current_indices).issubset(paths):
        return None
    fits=defaultdict(dict)
    pivot=min(current_indices)
    pivot_map=paths[pivot][0]
    for i in current_indices:
        if i==pivot:
            continue
        g=compose(paths[i][0],inverse(pivot_map))
        proof={"kind":"frozen_grid_with_official_size_bridge","pair":[i,pivot],
               "registered_path":paths[i][1]+paths[pivot][1]}
        fits[i][pivot]=g,1,proof
        fits[pivot][i]=inverse(g),1,proof
    return fits

def plan_detail(card, old_exact, native, main):
    old=old_exact
    status=card["status"]
    if card["card"]==main["card"]:
        action="chosen_art_master"
    elif status==RAW_PATCH:
        exactly=card["base"]["card"]==main["card"] and native_identity(card["base"])==native_identity(main["target"])
        action="exact_current_patch_from_master" if exactly else "existing_patch_preserve_its_base"
    else:
        action="retain_own_full_original"
    dst={"index":card["index"],"card":card["card"],"source":target_ref(card),
         "official_portrait_role":status,"art_inventory_action":action,
         "catalogue_entry":relative_gallery_card(card["card"]),
         "original_members":[{**native[addr(m)],"relation_to_card_master":
             "exact_rgba" if native[addr(m)]["rgba_sha256"]==card["target"]["rgba_sha256"]
             else "original_source_variant_keep_its_address"} for m in card["source_members"]],
         "historical_card_aliases":card["historical_prerequisite_cards"]}
    if old:
        dst["group_identity"]=old["group_identity"]
        dst["composition"]=old["composition"]
        dst["image_metrics"]=old["image_metrics"]
        if "known_variant_preserve_reason" in old:
            dst["known_variant_preserve_reason"]=old["known_variant_preserve_reason"]
    else:
        dst["composition"]="current_native_portrait_framing"
    if status==RAW_PATCH:
        p=card["patch"]
        dst["verified_existing_patch"]={k:p[k] for k in ("url","rect","translation","sha256","bytes")}
        dst["verified_existing_patch"].update(
            prior_base_card=card["base"]["card"],prior_base_source=card["base"]["source"],
            prior_base_key=card["base"]["key"],original_rgba_verified=card["reconstruction"]["rgba_sha256"],
            input_rule="frozen_original_size_rgba_only",
        )
    return dst

def project(stage, snapshot, output, proofs, db_path, native_decoder, geometry_files):
    old_summary=json.loads(historical_data(snapshot,"统计摘要.json"))
    previous=snapshot_rows(snapshot,"主图分组.jsonl")
    exclusions=snapshot_rows(snapshot,"非人物用途.jsonl")
    data=read_js(stage/PUBLISH_SCRIPT,"PortraitExpressions")
    receipt=json.loads((stage/MEDIA/"publication-receipt.json").read_bytes())
    if digest(stage/PUBLISH_SCRIPT)!=receipt["portrait_expression_data_sha256"]:
        raise ValueError("计划投影需绑定同批新差分数据")
    cards=data["cards"]
    all_new_original={addr(m):cid for cid,row in cards.items() for m in row["source_members"]}
    archived_groups={r["pose_group_id"]:r for r in previous}
    old_by_card={}
    old_group_by_card={}
    originals={}
    for group in previous:
        gid=group["pose_group_id"]
        for row in group["reference_cards"]:
            old_by_card[row["card"]]=row
            old_group_by_card[row["card"]]=gid
            for m in row["original_members"]:
                originals[addr(m)]=m
    standalone=[]
    for record in exclusions:
        old=record["card"]
        new=all_new_original[addr(record["source"])]
        standalone.append({**record,"card":new,"historical_card":old})
        for m in record["all_original_addresses"]:
            if all_new_original[addr(m)]!=new:
                raise ValueError(f"非人物用途与人物当前卡发生混合 {new}")
    excluded={row["card"] for row in standalone}
    graph=old_geometry(previous,cards,proofs)
    groups_touch={}
    for cid,row in cards.items():
        if cid not in excluded:
            groups_touch[cid]={old_group_by_card[k] for k in row["historical_prerequisite_cards"] if k in old_group_by_card}
            if not groups_touch[cid]:
                raise ValueError(f"新增正式立绘卡需补真人和姿势审核 {cid}")
            if len({archived_groups[k]["character_id"] for k in groups_touch[cid]})!=1:
                raise ValueError(f"原画归并同时合入几个不同真实角色 {cid}")
    find=related_sets(archived_groups,groups_touch.values())
    bridge=defaultdict(set)
    current_groups=defaultdict(list)
    for cid,pre in groups_touch.items():
        gid=find(min(pre))
        bridge[gid].update(pre)
        current_groups[gid].append(cid)
    for group in previous:
        for rule in group["preserved_other_pose_evidence"]:
            left=all_new_original.get(addr(rule["left"]))
            right=all_new_original.get(addr(rule["right"]))
            if left and right and left==right:
                overlaps=set(cards[left]["historical_prerequisite_cards"])
                if not set(rule["left_cards"])&set(rule["right_cards"]) and len(overlaps)>1:
                    raise ValueError(f"新正式卡涉及原图已证不同手势 {left}")
            elif left in groups_touch and right in groups_touch and find(min(groups_touch[left]))==find(min(groups_touch[right])):
                raise ValueError(f"新工作单把原图已知不同姿势列到同一组 {left}/{right}")

    results=[]
    lacking_grid=[]
    with ExitStack() as stack:
        db=stack.enter_context(closing(read_db(db_path)))
        for root,cids in current_groups.items():
            parents=sorted(bridge[root])
            current={cid:cards[cid] for cid in cids}
            exact_rows={}
            for cid,row in current.items():
                if row["index"]>=1410:
                    continue
                possible=[old_by_card[k] for k in row["historical_prerequisite_cards"] if k in old_by_card]
                exact_rows[cid]=next((v for v in possible if v["index"]==row["index"]
                    and native_identity(v["source"])==native_identity(row["target"])),None)
            parent=max((archived_groups[k] for k in parents),key=lambda r:(r["counts"]["cards"],r["number"]))
            original_main=parent["proposed_master"]["card"]
            mapped_main=data["card_aliases"].get(original_main,original_main)
            registered_candidates=None
            refreshed=False
            if len(parents)==1 and all(exact_rows.get(cid) for cid in current):
                registered_candidates=[exact_rows[cid]["image_metrics"]|{"card":cid} for cid in current]
            else:
                old_indices={r["index"] for g in parents for r in archived_groups[g]["reference_cards"]}
                new_indices=[r["index"] for r in current.values()]
                fits=frame_links(graph,sorted(old_indices|set(new_indices)),new_indices)
                if fits is not None:
                    assets={r["index"]:original_db_asset(db,addr(r["target"])) for r in current.values()}
                    borrowed=OriginalReader(stack,assets,native_decoder)
                    lookup={r["index"]:r for r in current.values()}
                    analysis=family_metrics(root,new_indices,fits,borrowed,lookup)
                    registered_candidates=analysis["candidates"]
                    refreshed=True
            if registered_candidates:
                selected,why=choose(registered_candidates,cards)
                master=selected["card"]
            else:
                lacking_grid.append({"group":root,"old_groups":parents,"current_candidates":cids})
                master=mapped_main if mapped_main in current else min(current,key=lambda cid:(cid not in exact_rows,cid))
                why="沿用该衣装动作在正式图录的完整原图；各原尺寸按正式几何证据独立归档"
            metrics_by_id={r["card"]:r for r in registered_candidates or []}
            details=[]
            for cid,row in current.items():
                detail=plan_detail(row,exact_rows.get(cid),originals,cards[master])
                if cid in metrics_by_id:
                    detail["image_metrics"]=metrics_by_id[cid]
                details.append(detail)
            selected=next(r for r in details if r["card"]==master)
            modes=Counter(r["art_inventory_action"] for r in details)
            count=counters()
            count.update(cards=len(details),groups=1,art_masters=1,
                        existing_base_cards=sum(v["official_portrait_role"]==RAW_BASE for v in details),
                        existing_patch_cards=sum(v["official_portrait_role"]==RAW_PATCH for v in details),
                        existing_full_cards=sum(v["official_portrait_role"]==RAW_FULL for v in details),
                        exact_current_patch_from_master=modes["exact_current_patch_from_master"],
                        existing_patch_preserve_its_base=modes["existing_patch_preserve_its_base"],
                        retain_own_full_original=modes["retain_own_full_original"],
                        other_differences=modes["existing_patch_preserve_its_base"]+modes["retain_own_full_original"])
            all_parents=[archived_groups[g] for g in parents]
            result=deepcopy(parent)
            result.update(pose_group_id=root,proposed_master=selected,reason_for_master=why,
                          prior_art_inventory_pose_groups=parents,reference_cards=details,counts=dict(count),
                          original_source_members=len({addr(m) for row in details for m in row["original_members"]}),
                          folded_previous_card_count=sum(old!=cid for cid in current for old,next_id in data["card_aliases"].items()
                                                         if next_id==cid),
                          geometry_remeasured_for_current_union=refreshed,
                          source_pose_hints=sorted({name for r in all_parents for name in r["source_pose_hints"]}),
                          evidence_pose_descriptions=sorted({name for r in all_parents for name in r["evidence_pose_descriptions"]}),
                          physical_patch_files_already_identified=sorted({v["verified_existing_patch"]["url"] for v in details
                    if "verified_existing_patch" in v and v["art_inventory_action"]!="chosen_art_master"}))
            results.append(result)

    by_character={}
    total=counters()
    known_current=set()
    available={}
    for r in sorted(results,key=lambda r:(r["character_id"],r["number"])):
        gid=r["number"]
        if gid in available:
            raise ValueError(f"计入了两个相同的主图组号 {gid}")
        group_plan={"id":gid,"character":r["character"],"main_card":r["proposed_master"]["card"],
                    "component_cards":[],"retained_variant_cards":[]}
        entries=by_character.setdefault(r["character_id"],{"character":r["character"],"groups":[],
                         "counts":counters(),"patch_urls":set(),"folded_previous_cards":0,"source_archive_members":0})
        entries["groups"].append(gid)
        entries["counts"].update(r["counts"])
        entries["patch_urls"].update(r["physical_patch_files_already_identified"])
        entries["folded_previous_cards"]+=r["folded_previous_card_count"]
        entries["source_archive_members"]+=r["original_source_members"]
        total.update(r["counts"])
        for item in r["reference_cards"]:
            cid=item["card"]
            if cid in known_current:
                raise ValueError(f"一张当前卡被计入多个拟主图组 {cid}")
            known_current.add(cid)
            role=ROLE[item["art_inventory_action"]]
            cards[cid]["art_worklist"]={"group_id":gid,"role":role,"main_card":group_plan["main_card"]}
            if role in {"exact_component","retained_component"}:
                group_plan["component_cards"].append(cid)
            if role=="retained_full":
                group_plan["retained_variant_cards"].append(cid)
            cards[cid]["character"]=r["character"]
            cards[cid]["character_aliases"]=sorted({*cards[cid]["character_aliases"],*r["character_aliases"],r["character"]})
        available[gid]=group_plan
    for cid in excluded:
        cards[cid]["art_worklist"]={"role":"non_portrait"}
    if known_current|excluded!=set(cards) or known_current&excluded:
        raise ValueError("现行主图和来源档漏卡")
    unique={u for r in results for u in r["physical_patch_files_already_identified"]}
    counts={"masters":len(results),"component_cards":total["exact_current_patch_from_master"]+
                    total["existing_patch_preserve_its_base"],"component_files":len(unique),
                "retained_variant_cards":total["retain_own_full_original"],"exact_main_component_cards":total["exact_current_patch_from_master"],
            "alternate_base_component_cards":total["existing_patch_preserve_its_base"],
            "whole_appearance_variant_cards":total["retain_own_full_original"],"non_portrait_cards":len(excluded),
            "source_archive_members":sum(x["source_archive_members"] for x in by_character.values()),
            "folded_previous_cards":len(data["card_aliases"])}
    effects=[effect for row in cards.values() for effect in row.get("original_effect_variants",[])]
    if effects:
        counts["retained_original_effect_variants"]=len(effects)
    assert counts["masters"]+counts["component_cards"]+counts["retained_variant_cards"]+len(excluded)==len(cards)
    for scope in data["families"].values():
        labels={cards[cid]["character"] for cid in scope["cards"]}
        if len(labels)==1:
            scope["character"]=next(iter(labels))
            scope["label"]=scope["character"]+" · "+scope["featured_names"][0]
        scope["character_aliases"]=sorted({alias for cid in scope["cards"] for alias in cards[cid]["character_aliases"]})
    data["art_worklist"]={"counts":counts,"groups":available,"main_cards":[g["main_card"] for g in available.values()]}
    index_path=stage/PUBLISH_SCRIPT
    install_file(index_path,b"window.PortraitExpressions = "+jbytes(data).strip()+b";\n")
    receipt["portrait_expression_data_sha256"]=digest(index_path)
    receipt["art_worklist_counts"]=counts
    install_file(stage/MEDIA/"publication-receipt.json",jbytes(receipt))
    out=output
    out.mkdir(parents=True,exist_ok=True)
    results.sort(key=lambda r:(r["character_id"],r["number"]))
    save_jsonl(out/"主图分组.jsonl",results)
    save_jsonl(out/"非人物用途.jsonl",standalone)
    save_jsonl(out/"实名待核.jsonl",[r for r in results if not r["character_identity_status"].startswith("verified")])
    for char in by_character.values():
        char["patch_files"]=len(char.pop("patch_urls"))
        char["counts"]=dict(char["counts"])
    summary={"current_art_worklist":counts,"in_scope":dict(total),"current_technical_index":data["counts"],
             "fixed_1410_card_study":old_summary["baseline"],"by_character":by_character,
             "portrait_expression_data_sha256":receipt["portrait_expression_data_sha256"],
             "current_catalogue_sha256":receipt["canonical_picture_catalogue_sha256"],
             "frozen_card_projection_sha256":receipt["projection"]["projection_sha256"],
             "geometry_inputs_sha256":{str(path):digest(path) for path in geometry_files},
             "merge_groups_using_prior_main_without_common_grid":lacking_grid,
             "output_files_sha256":{key:digest(out/key) for key in ("主图分组.jsonl","非人物用途.jsonl","实名待核.jsonl")}}
    if effects:
        summary["original_effect_variants"]={"count":len(effects),"items":effects}
    json_dump(out/"统计摘要.json",summary)
    (out/"五源立绘超分前清点.md").write_text(render(summary,results),encoding="utf8")
    print(json.dumps(counts,ensure_ascii=False),flush=True)

def render(summary,results):
    counts=summary["current_art_worklist"]
    portraits=summary["current_technical_index"]
    archived=summary["fixed_1410_card_study"]
    exact=counts["exact_main_component_cards"]
    alternate=counts["alternate_base_component_cards"]
    whole=counts["whole_appearance_variant_cards"]
    note=(f"现行图录有 **{counts['masters']} 张立绘主图**，覆盖 {len(summary['by_character'])} 位人物。"
          "每张代表一个已核衣装和动作组合。")
    lines=[
        "# 五源立绘超分前清点","",note,"",
        "| 口径 | 数量 |","| --- | ---: |",
        f"| 立绘主图 | {counts['masters']} |",
        f"| 补块组件目标 | {counts['component_cards']} |",
        f"| 唯一补块 PNG | {counts['component_files']} |",
        f"| 其中可用本组主图按原尺寸逐像素恢复 | {exact} |",
        f"| 其中仍需其它原技术基图 | {alternate} |",
        f"| 保留独立整图的画面差异 | {whole} |",
        f"| 同动作卡内保留的重绘效果 | {counts.get('retained_original_effect_variants',0)} |",
        f"| 人物原件档案地址 | {counts['source_archive_members']} |",
        f"| 减少的重复原始版本入口 | {archived['cards']-portraits['cards']} |",
        f"| 可从现行卡回查的旧编号 | {counts['folded_previous_cards']} |",
        f"| 单列的文字与遮罩 | {counts['non_portrait_cards']} |","",
        f"现行原始版本索引覆盖 {portraits['cards']} 卡，保留原素材的各档尺寸、源地址、画布和锚点。"
        "补块的逐像素结论适用于冻结原尺寸的 RGBA。变手势、独立水滴、取景和原锚点均可回查。","",
        "## 按人物汇总","",
        "| 人物 | 立绘主图 | 组件目标 | 组件文件 | 其它基图依赖 | 独立整图差异 | 原料档案地址 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for effect in summary.get("original_effect_variants",{}).get("items",[]):
        gallery=Path(r"X:\ZCode Workspace\Galgame\工具\五源素材索引\图片总目录")
        full=(gallery/effect["full_url"]).as_posix()
        comparison=(gallery/effect["comparison_url"]).as_posix()
        lines[4:4]=[f"{effect['name']} 的独立效果可保留作单独超分。{effect['description']} "
                    f"[原尺寸 PNG](<{full}>) · [等尺度对照](<{comparison}>)",""]
    for person in summary["by_character"].values():
        q=person["counts"]
        component_count=q["exact_current_patch_from_master"]+q["existing_patch_preserve_its_base"]
        lines.append(f"| {person['character']} | {q['art_masters']} | {component_count} | {person['patch_files']} | "
                     f"{q['existing_patch_preserve_its_base']} | {q['retain_own_full_original']} | {person['source_archive_members']} |")
    lines.extend(["","## 每个衣装动作的主图","",
                  "| 组号 | 人物 | 原姿势编号 | 主图原文件 | 来源 | 可直接用的组件 | 其它版本 |",
                  "| --- | --- | --- | --- | --- | ---: | ---: |"])
    for group in results:
        a=group["proposed_master"]
        f=a["source"]
        q=group["counts"]
        label=" / ".join(group["source_pose_hints"][:4])
        if len(group["evidence_pose_descriptions"])==1:
            label+="（"+group["evidence_pose_descriptions"][0]+"）"
        if group["composition"]=="白边头像／近景":
            label+="（白边近景）"
        lines.append(f"| {group['number']} | {group['character']} | {label} | "
                     f"[{f['name']}]({gallery_link(a['card'])}) | {f['source']} | "
                     f"{q['exact_current_patch_from_master']} | {q['other_differences']} |")
    lines.extend(["","## 原研究与当前入口","",
        f"原研究快照固定 {archived['cards']} 卡、{archived['bases']} 个编码基图、"
        f"{archived['unchanged']} 张整图、{archived['patches']} 条补块配方和 "
        f"{archived['distinct_historical_patch_png_files']} 个独立补块 PNG。"
        "现行图录沿原尺寸核验可用配方，并把折叠后的旧卡号指向当前卡；各来源原件仍可按地址逐一找到。","",
        "[逐组、原档及组件](主图分组.jsonl) · [统计摘要](统计摘要.json) · [非人物用途](非人物用途.jsonl) · "
        "[1410 卡研究快照](1410卡研究快照/五源立绘超分前清点.md) · [复跑](复跑说明.md)",""])
    return "\n".join(lines)

def geometry_proofs(files):
    for path in files:
        for row in jsonl(path):
            if row.get("kind")=="merge_pose_groups":
                yield row
            elif row.get("status") in {"same_art_size_variants","partial_evidence_hold"} and "master" in row:
                for member in row["members"]:
                    if member["relationship_to_master"]!="same_art_size_variant":
                        continue
                    yield {"left":row["master"],"right":member,
                           "left_to_right":member["geometry_from_master"],
                           "evidence":[{"path":str(path),"record":row["family"],"target":member["name"]}]}

def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--stage",type=Path,required=True)
    parser.add_argument("--snapshot",type=Path,default=HERE/"1410卡研究快照")
    parser.add_argument("--output",type=Path,default=HERE)
    parser.add_argument("--geometry",type=Path,action="append",default=[])
    parser.add_argument("--db",type=Path,default=DEFAULT_DB)
    parser.add_argument("--np-native",type=Path)
    args=parser.parse_args()
    proofs=list(geometry_proofs(args.geometry))
    project(args.stage,args.snapshot,args.output,proofs,args.db,args.np_native,args.geometry)

if __name__=="__main__":
    main()
