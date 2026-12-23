
"""Assemble the five-source character dossier and select proposed native artwork masters."""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import quote

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[2]
WORKSPACE=PROJECT.parents[1]
GALLERY=WORKSPACE/"工具/五源素材索引/图片总目录"
FROZEN=HERE/"候选画幅与清晰度.jsonl"
CIT_HISTORICAL=HERE.parent/"交付统计.md"
ROOT_COUNTS={"cards":1410,"patches":832,"bases":215,"unchanged":363,"shared_families":240,
             "family_count":436,"source_members":4374}
RAW_PATCH,RAW_BASE,RAW_FULL="replace_original_rgba_rectangle","full_png_base","full_png_unchanged"
MANUAL={"asuka-black-smile-04a":"黑衣微笑 ASU04A 沿用户已定 OTR 主图",
        "original-art:lr201":"LR201 沿用户已定 OT 主图"}
EFFECT_HOLD={851:"MIS03M 的脸侧独立水滴与其余 MIS03 状态不同，保留整图"}
PRESERVE_EXPRESSION={305:"NP ASU A18 有额外腮红，只按已验证的原尺寸补块保留该表情版本"}
ORIGINAL_GESTURES=[
    ("ST_ASU01A","ST_ASU01B","明日香同服装，贴脸食指与向前伸手分别保留"),
    ("ST_HIY01A","ST_HIY01B","日和子同服装，手臂贴胸与放下分别保留"),
    ("ST_KAA01","ST_KAA01A","凤翔同围巾服装，举手与插手分别保留"),
]
PRIOR_NAMES={"asu":("渡来明日香",["明日香"]),"hiy":("玉泉日和子",["日和子"])}

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def jsonl(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(map(json.loads,f))

def save_jsonl(path,data):
    with path.open("w",encoding="utf8",newline="\n") as f:
        for row in data:
            f.write(json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n")

def json_dump(path,d):
    path.write_text(json.dumps(d,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf8")

def read_js(path,key):
    header,marker,body=path.read_text(encoding="utf8").partition(" = ")
    assert header==f"window.{key}" and marker
    return json.loads(body.rstrip(";\r\n "))

def addr(row):
    return row["source"],row["key"]

def relative_gallery_card(id):
    return "工具/五源素材索引/图片总目录/立绘差分/index.html#card="+quote(id,safe="")

def gallery_link(id):
    root=(GALLERY/"立绘差分/index.html").as_posix()
    return f'<{root}#card={quote(id,safe="")}>'

def nonportrait(card):
    target=card["target"]
    if (card["character_code"]=="cit" and target["source"]=="OTA" and target["size"]==[541,42]
        and re.fullmatch(r"cit\d{3}\.elg",target["name"],re.I)):
        return {"reason":"541×42 日文文字条，全部29条用正式缩略逐张目视确证",
                "class":"rasterized_japanese_game_text","evidence":[str(CIT_HISTORICAL),target["preview"]]}
    if card["card"]=="original-art:cin_blk2":
        return {"reason":"原图是深蓝暗角／眼幕遮罩，没有人物像素",
                "class":"vignette_mask_overlay","evidence":[target["preview"]]}
    return None

def lookup_rule(data,addresses,cards):
    req=data["match"]
    if "source" in req and "key" in req:
        return set(addresses.get((req["source"],req["key"]),()))
    if "card" in req:
        return {req["card"]} if req["card"] in cards else set()
    prefix=req.get("native_code")
    if prefix:
        def matches(row):
            if row["character_code"]!=prefix:
                return False
            allowed=req.get("source")
            def select(m):
                return (not allowed or m["source"]==allowed) and (
                    not req.get("include") or m["key"] in req["include"] or m["name"] in req["include"]
                ) and m["key"] not in req.get("exclude",()) and m["name"] not in req.get("exclude",())
            return any(select(m) for m in row["source_members"])
        return {cid for cid,r in cards.items() if matches(r)}
    raise ValueError(f"无法识别来源证据 {req}")

def load_aliases(coord,cards):
    assets=defaultdict(set)
    for cid,card in cards.items():
        for m in card["source_members"]:
            assets[addr(m)].add(cid)
    assigned=defaultdict(list)
    excluded=defaultdict(list)
    seen_separations=[]
    paths={}
    for name in ("aliases-otv.jsonl","aliases-np.jsonl","pose-review.jsonl","pose-alpha-review.jsonl"):
        file=coord/name
        if not file.is_file():
            if name in {"aliases-np.jsonl","pose-review.jsonl","pose-alpha-review.jsonl"}:
                continue
            raise FileNotFoundError(file)
        paths[name]=digest(file)
        for rule in jsonl(file):
            case=rule.get("kind")
            if case=="merge_pose_groups":
                continue
            if case=="separate_pose":
                left,right=rule["left"],rule["right"]
                seen_separations.append({"left":left,"right":right,"left_cards":sorted(assets.get(addr(left),())),
                                         "right_cards":sorted(assets.get(addr(right),())),
                                         "reason":rule["reason"],"evidence":rule["evidence"]})
                continue
            matches=lookup_rule(rule,assets,cards)
            if case=="exclude_non_portrait":
                for cid in matches:
                    excluded[cid].append(rule)
                continue
            assert rule.get("evidence") and rule.get("scope") in {"verified_addresses","verified_prefix"},rule
            rank=2 if "key" in rule["match"] else 1
            for cid in matches:
                assigned[cid].append((rank,rule))
    return assigned,excluded,seen_separations,paths

def identity(card,asserted):
    raw=card["character_code"]
    top=max((p[0] for p in asserted),default=0)
    items=[a[1] for a in asserted if a[0]==top]
    found={a["character_id"] for a in items}
    if len(found)>1:
        return {"id":"source-code:"+raw,"name":"原编号 "+raw.upper(),"status":"conflicting_character_evidence",
                "identities_in_conflict":sorted(found),"aliases":[raw.upper()],"evidence":[]}
    if found:
        key=next(iter(found))
        names=Counter(r["label"] for r in items)
        label=min(names,key=lambda n:(-names[n],-len(n),n))
        append={label,raw.upper()}
        for item in items:
            append.update(item.get("aliases",()))
        unique={}
        for item in items:
            for proof in item["evidence"]:
                unique[json.dumps(proof,ensure_ascii=False,sort_keys=True)]=proof
        return {"id":key,"name":label,"status":"verified_character_alias","aliases":sorted(append),
                "evidence":[unique[k] for k in sorted(unique)],"witness_count":len(items)}
    if raw in PRIOR_NAMES:
        name,aliases=PRIOR_NAMES[raw]
        return {"id":raw,"name":name,"status":"verified_official_character_alias","aliases":aliases,
                "evidence":[{"path":str(GALLERY/"portrait-expressions.js"),"record":card["card"],
                             "reason":"正式图录既有角色名。"}]}
    return {"id":"source-code:"+raw,"name":"原编号 "+raw.upper(),"status":"native_code_only",
            "aliases":[raw.upper()],"evidence":[]}

def choose(rows,cards):
    selected=next((r for r in rows if r["card"] in MANUAL),None)
    if selected:
        return selected,MANUAL[selected["card"]]
    if len(rows)==1:
        return rows[0],"该组独立保留一张已核的原画"
    max_coverage=max(r["coverage_on_common_registered_union"] for r in rows)
    available=[r for r in rows if r["coverage_on_common_registered_union"]>=max_coverage-.006]
    safe=[r for r in available if r["index"] not in EFFECT_HOLD]
    if safe:
        available=safe
    visible_count=len(available)
    edge=[r for r in available if r["median_common_body_edge_ratio"] is not None]
    clarified=False
    if len(edge)>1:
        lo=min(r["median_common_body_edge_ratio"] for r in edge)
        hi=max(r["median_common_body_edge_ratio"] for r in edge)
        if hi-lo>=.045:
            sharper=[r for r in edge if r["median_common_body_edge_ratio"]>=hi-.016]
            clarified=len(sharper)<len(available)
            available=sharper
    def rank(r):
        card=cards[r["card"]]
        common=len(card.get("related_patch_cards",()))
        return common,card["status"]==RAW_BASE,r["coverage_on_common_registered_union"],-r["index"]
    best=max(available,key=rank)
    if visible_count==1:
        why="原画可见范围更完整"
    elif clarified:
        why="可见范围接近，共同像素网格衣身边缘更清楚"
    elif len(cards[best["card"]].get("related_patch_cards",())):
        why="原画可见范围与清晰度接近，沿用能复原更多现有脸块的原技术基图"
    else:
        why="原画可见范围与共同网格清晰度接近，沿用证据稳定的原画"
    return best,why

def target_ref(card):
    t=card["target"]
    return {k:t[k] for k in ("source","key","name","size","anchor","rgba_sha256","original_locator")}

def detail(order,card,measure,original_versions,who,proposed):
    originals=original_versions[order]["source_members"]
    current=card["status"]
    base=card.get("base")
    if proposed["card"]==card["card"]:
        mode="chosen_art_master"
    elif current==RAW_PATCH:
        current_exact=base["card"]==proposed["card"] and base["rgba_sha256"]==proposed["target"]["rgba_sha256"]
        mode="exact_current_patch_from_master" if current_exact else "existing_patch_preserve_its_base"
    else:
        mode="retain_own_full_original"
    d={"index":order,"card":card["card"],"source":target_ref(card),"group_identity":who,
       "official_portrait_role":current,"art_inventory_action":mode,"image_metrics":measure,
       "catalogue_entry":relative_gallery_card(card["card"]),
       "composition":"framed_face_portrait" if re.fullmatch(r"f_mis\d{2}[a-z]?\.elg",card["target"]["name"],re.I)
        and card["target"]["source"]=="OTA" else "original_standing_portrait_framing"}
    d["original_members"]=[
        {"source":m["source"],"key":m["key"],"name":m["name"],"native_canvas":m["original_canvas"],
         "rgba_sha256":m["rgba_sha256"],"inherited_original_anchor":m["placement"],
         "relation_to_card_master":"exact_rgba"
            if m["rgba_sha256"]==card["target"]["rgba_sha256"] else "original_source_variant_keep_its_address"}
        for m in originals
    ]
    if current==RAW_PATCH:
        patch=card["patch"]
        info=card["reconstruction"]
        assert info["verified"] and info["rgba_sha256"]==card["target"]["rgba_sha256"]
        d["verified_existing_patch"]={k:patch[k] for k in ("url","rect","translation","sha256","bytes")}
        d["verified_existing_patch"].update(prior_base_card=base["card"],
                                             prior_base_source=base["source"],prior_base_key=base["key"],
                                             original_rgba_verified=info["rgba_sha256"],
                                             input_rule="frozen_original_size_rgba_only")
    if order in EFFECT_HOLD or order in PRESERVE_EXPRESSION:
        d["known_variant_preserve_reason"]=EFFECT_HOLD.get(order) or PRESERVE_EXPRESSION[order]
    return d

def counters():
    return Counter({k:0 for k in ("cards","groups","art_masters","existing_base_cards","existing_full_cards",
                                 "existing_patch_cards","exact_current_patch_from_master",
                                 "existing_patch_preserve_its_base","retain_own_full_original","other_differences")})

def groups_proposal(measured,identities,separations):
    use=[(m["pose_family"],m,m["candidates"]) for m in measured]
    pinned_conflicts=[]
    for family,node,candidates in use:
        confirmed={identities[x["card"]]["id"] for x in candidates
                   if identities[x["card"]]["status"].startswith("verified")}
        if len(confirmed)>1:
            pinned_conflicts.append({"pose_family":family,"reason":"同一视觉组内存在两个不同角色实名",
                                     "named_people":sorted(confirmed)})
        cids={x["card"] for x in candidates}
        cuts={k for p in separations
              for a in set(p["left_cards"])&cids for b in set(p["right_cards"])&cids
              if a!=b for k in (a,b)}
        if len(confirmed)>1:
            parts=defaultdict(list)
            for item in candidates:
                parts[identities[item["card"]]["id"]].append(item)
            bins=list(parts.values())
        else:
            bins=[candidates]
        for bi,b in enumerate(bins,1):
            remaining=[i for i in b if i["card"] not in cuts]
            components=([remaining] if remaining else [])+[[i] for i in b if i["card"] in cuts]
            for ci,items in enumerate(components,1):
                bucket=family if len(bins)==len(components)==1 else f"{family}:分{bi}-{ci}"
                yield bucket,family,node,items,pinned_conflicts

def publish(research,coord):
    receipt=json.loads((GALLERY/"立绘差分/publication-receipt.json").read_bytes())
    assert digest(GALLERY/"portrait-expressions.js")==receipt["portrait_expression_data_sha256"]
    official=read_js(GALLERY/"portrait-expressions.js","PortraitExpressions")
    cards=official["cards"]
    assert official["counts"]==ROOT_COUNTS
    stored_families={r["family"]:r for r in jsonl(research/"pose-outfit-families.jsonl")}
    assert set(stored_families)==set(official["families"])
    assert all(stored["cards"]==len(official["families"][family]["cards"])
               for family,stored in stored_families.items())
    assert sum(k["status"]==RAW_PATCH for k in cards.values())==ROOT_COUNTS["patches"]
    assert len({k["patch"]["url"] for k in cards.values() if k["status"]==RAW_PATCH})==731
    original_versions={k["index"]:k for k in jsonl(research/"source-members.jsonl")}
    name_hints={k["card"]:k["native_label_hint"] for k in jsonl(research/"portrait-expression-plan.jsonl")}
    measured=jsonl(FROZEN)
    supplied,exclusion_rules,separations,input_hashes=load_aliases(coord,cards)
    official_member_to_card={addr(m):c for c,v in cards.items() for m in v["source_members"]}
    review=research/"visual/sample-evidence.json"
    for a,b,reason in ORIGINAL_GESTURES:
        sides=[]
        for n in (a,b):
            key=f"CHR.cpk::{n}.png"
            sides.append(({"source":"OTV","key":key},official_member_to_card["OTV",key]))
        separations.append({"left":sides[0][0],"right":sides[1][0],"left_cards":[sides[0][1]],"right_cards":[sides[1][1]],
                            "reason":reason,"evidence":[{"path":str(review),"record":f"{a}/{b}"}]})
    excluded=[]
    for cid,card in cards.items():
        decision=nonportrait(card)
        if decision:
            assert card["status"]==RAW_FULL
            if cid in exclusion_rules:
                decision["supporting_classification_records"]=exclusion_rules[cid]
            excluded.append({"card":cid,"index":card["index"],"source":target_ref(card),
                             "baseline_technically_full":True,"all_original_addresses":card["source_members"],
                             "official_card":relative_gallery_card(cid),**decision})
        elif cid in exclusion_rules:
            raise ValueError(f"新增排除证据尚需逐图回读 {cid}")
    omit={x["card"] for x in excluded}
    assert len(omit)==30 and sum(len(x["all_original_addresses"]) for x in excluded)==33
    active=set(cards)-omit
    assert set(i["card"] for group in measured for i in group["candidates"])==active
    by_card_character={cid:identity(cards[cid],supplied.get(cid,[])) for cid in active}
    character_names=defaultdict(Counter)
    character_aliases=defaultdict(set)
    for found in by_card_character.values():
        if found["status"].startswith("verified"):
            character_names[found["id"]][found["name"]]+=1
            character_aliases[found["id"]].update(found["aliases"])
    for found in by_card_character.values():
        labels=character_names.get(found["id"])
        if labels:
            found["name"]=min(labels,key=lambda name:(-labels[name],-len(name),name))
            found["aliases"]=sorted(character_aliases[found["id"]])
    results=[]
    alias_conflicts=[]
    previous_ids=set()
    for gid,old_id,pose,poses,conflicts in groups_proposal(measured,by_card_character,separations):
        alias_conflicts=conflicts
        best,why=choose(poses,cards)
        master=cards[best["card"]]
        known={by_card_character[x["card"]]["id"]:by_card_character[x["card"]] for x in poses
               if by_card_character[x["card"]]["status"].startswith("verified")}
        unknown_members=[x["card"] for x in poses if not by_card_character[x["card"]]["status"].startswith("verified")]
        person=next(iter(known.values())) if len(known)==1 else by_card_character[master["card"]]
        cat=person["id"]
        retained_card_ids={v["card"] for v in poses}
        controls=[p for p in separations if retained_card_ids.intersection(p["left_cards"]+p["right_cards"])]
        people=[detail(t["index"],cards[t["card"]],t,original_versions,by_card_character[t["card"]],master) for t in poses]
        ordinal=Counter(p["art_inventory_action"] for p in people)
        total=counters()
        total.update(cards=len(people),groups=1,art_masters=1,
                     existing_base_cards=sum(p["official_portrait_role"]==RAW_BASE for p in people),
                     existing_full_cards=sum(p["official_portrait_role"]==RAW_FULL for p in people),
                     existing_patch_cards=sum(p["official_portrait_role"]==RAW_PATCH for p in people),
                     exact_current_patch_from_master=ordinal["exact_current_patch_from_master"],
                     existing_patch_preserve_its_base=ordinal["existing_patch_preserve_its_base"],
                     retain_own_full_original=ordinal["retain_own_full_original"],
                     other_differences=ordinal["existing_patch_preserve_its_base"]+ordinal["retain_own_full_original"])
        assert total["cards"]==1+total["exact_current_patch_from_master"]+total["other_differences"]
        qualified=[by_card_character[x["card"]]["status"].startswith("verified") for x in poses]
        results.append({"character_id":cat,"character":person["name"],
                        "character_identity_status":person["status"],
                        "character_aliases":person["aliases"],"character_evidence":person["evidence"],
                        "named_card_count":sum(qualified),"source_code_cards_preserved":unknown_members,
                        "pose_group_id":gid,"published_pose_family":old_id,
                        "published_pose_families":pose.get("published_pose_families",[old_id]),
                        "independent_cross_family_evidence":pose.get("independent_cross_family_evidence",[]),
                        "source_pose_hints":sorted({name_hints[k["card"]].upper() for k in poses}),
                        "evidence_pose_descriptions":sorted({proof["reason"].partition("。")[0]
                            for proof in pose.get("independent_cross_family_evidence",[])
                            if Path(proof["review_ledger"]).name=="pose-review.jsonl"}),
                        "composition":("白边头像／近景" if all(p["composition"]=="framed_face_portrait" for p in people)
                          else "原立绘构图（含原裁切）"),
                        "source_pose_labels":sorted({cards[t["card"]]["character_code"]+":"+
                                                     re.sub(r"\.(elg|png)$","",cards[t["card"]]["target"]["name"],flags=re.I)
                                                     for t in poses}),
                        "reason_for_master":why,"proposed_master":detail(best["index"],master,best,original_versions,
                                                        by_card_character[master["card"]],master),
                        "preserved_other_pose_evidence":controls,"counts":dict(total),
                        "physical_patch_files_already_identified":sorted({p["verified_existing_patch"]["url"] for p in people
                                                                         if "verified_existing_patch" in p}),
                        "compare_scope":"exact_or_registered_original_body_pose_and_clothes",
                        "analysis_grid":pose["analysis_grid"],"reference_cards":people})
        assert gid not in previous_ids
        previous_ids.add(gid)
    results.sort(key=lambda r:(r["character_id"].removeprefix("source-code:"),r["proposed_master"]["source"]["name"],r["pose_group_id"]))
    serial=Counter()
    persons={}
    aliases_unknown=[]
    for r in results:
        code=r["character_id"]
        serial[code]+=1
        display=code.removeprefix("source-code:").upper()
        r["number"]=f"{display}-{serial[code]:03d}"
        when=persons.setdefault(code,{"id":code,"character":r["character"],"named_card_count":0,"counts":counters(),
                                        "physical_patch_files":set(),"groups":[]})
        when["counts"].update(r["counts"])
        when["named_card_count"]+=r["named_card_count"]
        when["physical_patch_files"].update(r["physical_patch_files_already_identified"])
        when["groups"].append(r["number"])
    totals=counters()
    for p in persons.values():
        totals.update(p["counts"])
        p["physical_patch_files"]=len(p["physical_patch_files"])
        p["counts"]=dict(p["counts"])
    all_results={v["card"] for row in results for v in row["reference_cards"]}
    assert all_results==active and totals["cards"]==1380 and totals["existing_base_cards"]==215
    assert totals["existing_full_cards"]==333 and totals["existing_patch_cards"]==832
    retain=set(x for r in results for x in r["physical_patch_files_already_identified"])
    assert len(retain)==731
    for cid,person in sorted(by_card_character.items()):
        if person["status"].startswith("verified"):continue
        aliases_unknown.append({"card":cid,"source":target_ref(cards[cid]),"display":person["name"],
                                "status":person["status"],"catalogue_entry":relative_gallery_card(cid),
                                "possible_conflict_ids":person.get("identities_in_conflict",[])})
    filenames={
        "groups":"主图分组.jsonl",
        "excluded":"非人物用途.jsonl",
        "unknown":"实名待核.jsonl",
        "summary":"统计摘要.json",
        "markdown":"五源立绘超分前清点.md",
    }
    for k,data in (("groups",results),("excluded",excluded),("unknown",aliases_unknown)):
        save_jsonl(HERE/filenames[k],data)
    checked_positive=Counter()
    for source in ("pose-review.jsonl","pose-alpha-review.jsonl"):
        proof_file=coord/source
        if proof_file.is_file():
            checked_positive[source]=sum(r.get("kind")=="merge_pose_groups" for r in jsonl(proof_file))
    summary={
        "baseline":{**ROOT_COUNTS,"distinct_historical_patch_png_files":731,
                    "official_expression_data_sha256":receipt["portrait_expression_data_sha256"]},
        "in_scope":dict(totals),"person_count":len(persons),
        "named_character_count":sum(not n.startswith("source-code:") for n in persons),
        "name_as_original_code":sum(n.startswith("source-code:") for n in persons),
        "main_source_distribution":dict(Counter(r["proposed_master"]["source"]["source"] for r in results)),
        "proposed_masters_by_official_role":dict(Counter(r["proposed_master"]["official_portrait_role"] for r in results)),
        "other_full_versions_by_official_role":dict(Counter(v["official_portrait_role"] for r in results
            for v in r["reference_cards"] if v["art_inventory_action"]=="retain_own_full_original")),
        "original_source_member_addresses_in_scope":sum(len(v["original_members"]) for r in results for v in r["reference_cards"]),
        "existing_patch_files_in_scope":len(retain),
        "framed_portrait_card_count":sum(p["composition"]=="framed_face_portrait" for r in results for p in r["reference_cards"]),
        "excluded_non_portrait_cards":len(omit),"excluded_non_portrait_source_addresses":33,
        "unverified_card_character_labels":len(aliases_unknown),
        "alias_sources_sha256":input_hashes,"historical_alias_cross_conflicts":alias_conflicts,
        "separate_original_pose_checked_pairs":len(separations),
        "reviewed_positive_cross_old_group_links_by_ledger":dict(checked_positive),
        "verified_cross_old_group_links":sum(len(m.get("independent_cross_family_evidence",())) for m in measured),
        "verified_cross_old_group_links_by_ledger":dict(Counter(Path(p["review_ledger"]).name for m in measured
            for p in m.get("independent_cross_family_evidence",()))),
        "original_source_members_sha256":digest(research/"source-members.jsonl"),
        "historical_pose_family_sha256":digest(research/"pose-outfit-families.jsonl"),
        "historical_rgba_plan_sha256":digest(research/"portrait-expression-plan.jsonl"),
        "same_official_card_separate_pose_sources":[p for p in separations if set(p["left_cards"])&set(p["right_cards"])],
        "by_character":list(persons.values()),
        "measurements_sha256":digest(FROZEN),
        "output_files_sha256":{filenames[k]:digest(HERE/filenames[k]) for k in ("groups","excluded","unknown")},
    }
    json_dump(HERE/filenames["summary"],summary)
    (HERE/filenames["markdown"]).write_text(render(summary,results,excluded),encoding="utf8")
    print(json.dumps({k:v for k,v in summary.items() if k not in {"by_character","historical_alias_cross_conflicts",
                                                                 "same_official_card_separate_pose_sources"}},ensure_ascii=False))

def render(s,results,omit):
    count=s["in_scope"]
    raw=s["baseline"]
    named=s["named_character_count"]
    unknown=s["name_as_original_code"]
    result=[
        "# 五源立绘超分前清点","",
        f"本版有 {raw['cards']:,} 张正式立绘卡。单列 {s['excluded_non_portrait_cards']} 张文字或遮罩后，"
        f"纳入 {count['cards']:,} 张人物画面和 {s['original_source_member_addresses_in_scope']:,} 个来源地址。"
        f"逐组核可见范围和同一采样网格的衣身边缘，选出 **{count['art_masters']} 张拟超分主图**。"
        f"当前按 {s['person_count']} 个人物归档，{named} 个已有实名证据。"+(
            f"{unknown} 个仍以原编号显示。" if unknown else ""
        ),"",
        "拟主图来源分布为 "+"、".join(f"{src} {s['main_source_distribution'].get(src,0)}"
            for src in ("OT","OTA","OTR","OTV","NP"))+"。","",
        "## 正式压缩和拟处理数量","",
        "| 口径 | 卡或文件数 |","| --- | ---: |",
        f"| 现行图录的编码基图 | {raw['bases']} |",
        f"| 现行图录的整图保留 | {raw['unchanged']} |",
        f"| 现行图录的已验证补块卡 | {raw['patches']} |",
        f"| 正式存储的独立补块 PNG | {raw['distinct_historical_patch_png_files']} |",
        f"| 本轮拟超分主图 | {count['art_masters']} |",
        f"| 本轮拟主图来自现有编码基图 | {s['proposed_masters_by_official_role'].get(RAW_BASE,0)} |",
        f"| 本轮拟主图来自现有整图 | {s['proposed_masters_by_official_role'].get(RAW_FULL,0)} |",
        f"| 本轮拟主图来自现有补块目标的原图 | {s['proposed_masters_by_official_role'].get(RAW_PATCH,0)} |",
        f"| 主图之外可按本主图原尺寸直接复原的既有补块 | {count['exact_current_patch_from_master']} |",
        f"| 其他差异版本仍按原关系保留 | {count['other_differences']} |","",
        f"其他差异包括 {count['existing_patch_preserve_its_base']} 张仍依赖其他原技术基图的补块和 "
        f"{count['retain_own_full_original']} 张整图，其中含 {s['other_full_versions_by_official_role'].get(RAW_BASE,0)} 张原编码基图、"
        f"{s['other_full_versions_by_official_role'].get(RAW_FULL,0)} 张现行整图。"
        "以上逐像素复原只适用于冻结的原尺寸原图，坐标和 RGBA 指纹随卡留存。"
        "画面参考主图按证据完整性择一。手势、腮红、独立效果和各来源裁切仍可回查。"
        f"OTA 的 {s['framed_portrait_card_count']} 张白边近景头像保留原构图，单列画幅。","",
        "## 按人物汇总","",
        "| 人物或原编号 | 人物画面 | 拟主图 | 已有补块卡 | 补块文件* | 可从本主图按原尺寸复原 | 其他差异 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for p in s["by_character"]:
        a=p["counts"]
        result.append(f"| {p['character']} | {a['cards']} | {a['art_masters']} | {a['existing_patch_cards']} | "
                      f"{p['physical_patch_files']} | {a['exact_current_patch_from_master']} | {a['other_differences']} |")
    result.extend(["","* 补块文件按各人物内部唯一媒体计，全库唯一数见上表。","",
                   "## 每组一件拟主图","",
                   "| 组号 | 人物或原编号 | 原服装或姿势编号 | 主文件 | 来源 | 卡数 | 本主直用补块 | 其他差异 | 主图依据 |",
                   "| --- | --- | --- | --- | --- | ---: | ---: | ---: | --- |"])
    for r in results:
        q=r["proposed_master"]
        a=r["counts"]
        f=q["source"]
        hints=" / ".join(r["source_pose_hints"][:4])
        if r["composition"]=="白边头像／近景":
            hints+="（白边头像／近景）"
        if len(r["evidence_pose_descriptions"])==1:
            hints+="（"+r["evidence_pose_descriptions"][0]+"）"
        result.append(f"| {r['number']} | {r['character']} | {hints} | [{f['name']}]({gallery_link(q['card'])}) | {f['source']} | "
                      f"{a['cards']} | {a['exact_current_patch_from_master']} | {a['other_differences']} | {r['reason_for_master']} |")
    result.extend(["","## 非人物用途","",
                   "29 张 OTA 的 CIT 541×42 日文提示条和 CIN_BLK2 暗角遮罩不进入拟超分主图。"
                   "逐项原地址、原图依据与卡号另列。角色实名证据随卡保存。缺少角色证据的条目继续使用原编号。","",
                   "## 编号与版本说明","",
                   "组号为本轮清点的短编号。原服装或姿势编号来自原图命名，完整的图录姿势关系与各版原址随组保留。"
                   f"额外收入 {s['verified_cross_old_group_links']} 条跨旧组原画同姿势证据。"
                   "原图已证同衣但换手的明日香、日和子和凤翔样本，继续分入不同姿势组。"
                   "MIS03M 的脸旁独立水滴继续保留整图，明日香 A18 的额外腮红沿现有已证原尺寸补块保留。"
                   "遇到仍缺少同衣同姿势证据的原图，按独立版本保留。", "",
                   "## 回查与复跑","",
                   "点主文件名进入正式图录差分页，再以卡号或原名搜索。机器清单保留原包定位、画布、锚点与完整 RGBA 指纹。"
                   "用 [画幅测量器](measure_candidates.py) 针对原包和证据目录复跑，再用 [清点编译器](compile_inventory.py)"
                   "生成本表。命令见 [复跑说明](复跑说明.md)。","",
                   "[逐组、逐源和补块关系](主图分组.jsonl) · [统计摘要](统计摘要.json) · "
                   "[非人物用途](非人物用途.jsonl) · [实名待核](实名待核.jsonl) · [原画幅和清晰度](候选画幅与清晰度.jsonl)",""])
    return "\n".join(result)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("research",type=Path)
    parser.add_argument("alias_dir",type=Path)
    a=parser.parse_args()
    publish(a.research,a.alias_dir)

