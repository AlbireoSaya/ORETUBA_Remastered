"""Project the verified portrait study onto an explicitly supplied newer catalogue."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from contextlib import ExitStack, closing
from copy import deepcopy
import gzip
import json
from pathlib import Path

from PIL import Image

from asset_data import file_sha256
from asset_index import DEFAULT_DB, read_db
from build_picture_gallery import export_command, install_file, preview_key, preview_receipts
from build_portrait_expressions import (
    BASE, MEDIA, PATCH, PUBLISH_SCRIPT, RECIPES, RESEARCH, SCHEMA, WHOLE, OriginalReader, address,
    character_label, digest, encode, jbytes, load_recipes, original_db_asset, read_assignment,
    read_jsonl, rebuild_command,
)

STUDY_SHA = "2528eade90dd0619c33a4ab3165f298f9b1a58b638bc997ec3f0f4308205884a"

def study(path):
    old = gzip.decompress(path.read_bytes())
    if digest(old) != STUDY_SHA:
        raise ValueError("原 1410 卡差分研究的数据 SHA-256 不符")
    marker = b"window.PortraitExpressions = "
    if not old.startswith(marker):
        raise ValueError("无法读取固定差分研究数据")
    return json.loads(old[len(marker):].rstrip(b";\r\n "))

def catalogue(path):
    data = read_assignment(path/"catalog.js", "PictureCatalogue")
    portraits = {row["id"]:row for row in data["cards"] if "portrait" in row["categories"]}
    by_group = defaultdict(list)
    owning_card = {}
    for row in read_jsonl(path/"picture-members.jsonl"):
        if row["group"] not in portraits:
            continue
        if row["category"] != "portrait":
            raise ValueError(f"正式立绘卡来源分类有变 {address(row)}")
        by_group[row["group"]].append(row)
        key = address(row)
        if key in owning_card:
            raise ValueError(f"同一立绘原址被用于两张正式卡 {key}")
        owning_card[key] = row["group"]
    if set(by_group) != set(portraits):
        raise ValueError("图片清单与正式立绘卡的地址不相符")
    return portraits, by_group, owning_card

def ordinary_target(db, cid, picture, key, receipts):
    asset = original_db_asset(db, key)
    data = asset["original"]
    if not data.get("visual_sha256") or data.get("frame_count")!=1:
        raise ValueError(f"新主图缺少原生整帧 RGBA 证据 {key}")
    target = {
        "card":cid,"asset_id":picture["master"],"source":key[0],"key":key[1],"name":data["name"],
        "size":[data["width"],data["height"]],"preview":picture["preview"],"rgba_sha256":data["visual_sha256"],
        "full_url":receipts.get(preview_key(asset),{}).get("full"),"export_command":export_command(asset),
        "anchor":data.get("original_asset_anchor"),"original_locator":data["locator"],
    }
    return target,asset

def identity(row):
    return row["rgba_sha256"],tuple(row["size"])

def family_projection(older, active, overlaps):
    original_families = older["families"]
    membership = {cid: row["pose_family"] for cid,row in older["cards"].items()}
    parent = {fam:fam for fam in original_families}
    def find(fam):
        while parent[fam]!=fam:
            fam=parent[fam]
        return fam
    for candidates in overlaps.values():
        families=sorted({find(membership[cid]) for cid in candidates})
        for family in families[1:]:
            parent[family]=families[0]
    roots = defaultdict(list)
    original_to_active = defaultdict(set)
    for cid,row in active.items():
        families=sorted({find(membership[old]) for old in overlaps[cid]})
        group=families[0] if families else f"pose-outfit:current:{digest(cid.encode('utf8'))}"
        row["pose_family"]=group
        roots[group].append(cid)
        for key in overlaps[cid]:
            original_to_active[group].add(membership[key])
    projected = {}
    for gid, ids in roots.items():
        cards = [active[cid] for cid in ids]
        featured = list(dict.fromkeys(row["target"]["name"] for row in cards))[:6]
        labels = list(dict.fromkeys(row["character"] for row in cards))
        label = labels[0] if len(labels)==1 else cards[0]["character_code"].upper()
        base_grids = {address(row["base"]) for row in cards if row["status"]==PATCH}
        projected[gid] = {
            "id":gid,"cards":ids,"is_shared":len(ids)>1,"character":label,"label":f"{label} · {featured[0]}",
            "character_aliases":sorted({a for row in cards for a in row["character_aliases"]}),
            "verified_character_cards":[row["card"] for row in cards if row.get("character_source_evidence")],
            "featured_names":featured,"card_count":len(ids),"base_grid_count":len(base_grids),
            "patch_cards":sum(row["status"]==PATCH for row in cards),
            "retained_cards":sum(row["status"]==WHOLE for row in cards),
            "verified_pose_evidence":"frozen_original_study_and_official_exact_asset_address_projection",
            "prior_pose_families":sorted(original_to_active[gid]),
        }
    return projected

def migrate(snapshot, stage, media_root, out, db_path, native):
    older=study(snapshot)
    historical=older["cards"]
    recipes=load_recipes()["cards"]
    portraits, members, address_owner = catalogue(stage)
    overlaps=defaultdict(set)
    mapping={}
    for cid,row in historical.items():
        key=address(row["target"])
        if key not in address_owner:
            raise ValueError(f"新图录失去原研究主图地址 {key}")
        mapping[cid]=address_owner[key]
        for source in row["source_members"]:
            original_key=address(source)
            if original_key not in address_owner:
                raise ValueError(f"新图录失去原研究地址 {original_key}")
            overlaps[address_owner[original_key]].add(cid)
    if set(historical)&set(portraits) != {cid for cid,current in mapping.items() if cid==current}:
        raise ValueError("旧卡名保留作新卡时，原主图需能回查该卡")
    aliases={old:new for old,new in mapping.items() if old!=new}
    if set(aliases)&set(portraits):
        raise ValueError("保留的正式卡 ID 和折叠别名冲突")
    preview_rows={}
    for folder in (media_root,stage):
        path=folder/"预览/previews.jsonl"
        if path.is_file():
            preview_rows.update(preview_receipts(path))
    def media(url):
        if not url:
            raise ValueError("正式图像媒体未引用原预览")
        for folder in (stage,media_root):
            candidate=folder/url
            if candidate.is_file():
                return candidate
        raise FileNotFoundError(url)

    active={}
    historical_matches={}
    needed_bases=defaultdict(list)
    changed_master=[]
    effect_media={}
    with ExitStack() as stack:
        db=stack.enter_context(closing(read_db(db_path)))
        for number,(cid,picture) in enumerate(portraits.items()):
            previous=[historical[k] for k in sorted(overlaps[cid])]
            new_masters={address(m["main"]) for m in members[cid]}
            if len(new_masters)!=1:
                raise ValueError(f"多于一个当前正式主图 {cid}")
            new_key=next(iter(new_masters))
            target,asset=ordinary_target(db,cid,picture,new_key,preview_rows)
            media(target["preview"])
            assert any(address(m)==new_key and m["entity"]==asset["entity"] for m in members[cid]),(cid,new_key)
            exact=[row for row in previous if identity(row["target"])==identity(target)]
            exact.sort(key=lambda row:(address(row["target"])!=new_key,row["status"]!=PATCH,row["index"]))
            selection=exact[0] if exact else None
            person_hint=(selection or next(iter(previous),None) or {"character_code":target["name"].casefold()})["character_code"]
            token,person,person_aliases,evidence=character_label(person_hint,members[cid])
            all_aliases=sorted({*person_aliases,*(a for row in previous for a in row["character_aliases"])})
            card = {"index":selection["index"] if selection else len(recipes)+number,
                    "card":cid,"name":picture["name"],"status":WHOLE,"character_code":token,
                    "character":person,"character_aliases":all_aliases,"target":target,
                    "source_members":[{k:m[k] for k in ("source","key","name")} for m in members[cid]],
                    "historical_prerequisite_cards":sorted(overlaps[cid]),
                    "whole_retention_reason":"current_original_without_exact_existing_crop_recipe"}
            effects=picture.get("original_effect_variants",[])
            for effect in effects:
                if address_owner[address(effect)]!=cid:
                    raise ValueError(f"效果原件归到了其他原画卡 {effect['key']}")
                full=media(effect["full_url"])
                with Image.open(full) as picture_file:
                    if (picture_file.size!=tuple(effect["size"])
                            or digest(picture_file.convert("RGBA").tobytes())!=effect["rgba_sha256"]):
                        raise ValueError(f"效果原件全画布核验不符 {effect['key']}")
                for url in (effect["full_url"],effect["comparison_url"]):
                    path=media(url)
                    effect_media[url]={"sha256":file_sha256(path),"bytes":path.stat().st_size}
            if effects:
                card["original_effect_variants"]=effects
            if evidence:
                card["character_source_evidence"]=[{"source":s,"key":k,"basis":"user_confirmed_exact_asset"} for s,k in evidence]
            if selection:
                old_target=selection["target"]
                historical_matches[cid]=selection
                if target["anchor"] is None and address(old_target)==new_key:
                    card["target"]["anchor"]=old_target["anchor"]
                card["full_png_bytes"]=selection["full_png_bytes"]
                card["experimental_bytes"]=selection["full_png_bytes"]
                if selection["status"]==WHOLE:
                    card["whole_retention_reason"]=selection["whole_retention_reason"]
                if selection["status"]==PATCH:
                    protected=recipes[selection["index"]]
                    if protected["card"]!=selection["card"] or protected["status"]!=PATCH:
                        raise ValueError(f"冻结补块编号变化 {selection['card']}")
                    source_base=address(selection["base"])
                    target_base_id=address_owner[source_base]
                    pack=deepcopy(selection["patch"])
                    rebuilt=deepcopy(selection["reconstruction"])
                    rebuilt["export_command"]=rebuild_command(cid)
                    rebuilt["preview_reused"]=media(target["preview"]).read_bytes()==media(rebuilt["preview"]).read_bytes()
                    base=deepcopy(selection["base"])
                    base["card"]=target_base_id
                    card.update(status=PATCH,frozen_recipe_card=selection["card"],base=base,patch=pack,
                                reconstruction=rebuilt,overlay=selection["overlay"],
                                experimental_bytes=selection["experimental_bytes"])
                    card.pop("whole_retention_reason")
                    needed_bases[source_base].append(cid)
            else:
                reader=OriginalReader(stack,{number:asset},native)
                image,_=reader.get(number)
                if digest(image.tobytes())!=target["rgba_sha256"]:
                    raise ValueError(f"新正式主图的原生 RGBA 核验失败 {new_key}")
                count=len(encode(image,format="PNG",compress_level=6,optimize=False))
                card.update(full_png_bytes=count,experimental_bytes=count)
                del image
            if cid in historical and new_key!=address(historical[cid]["target"]):
                changed_master.append(cid)
            active[cid]=card
    for cid,row in active.items():
        registered=needed_bases.get(address(row["target"]))
        if registered and row["status"]!=PATCH:
            row.update(status=BASE,related_patch_cards=registered)
            row.pop("whole_retention_reason",None)
    families=family_projection(older,active,overlaps)
    file_ledger={}
    def check_file(url, expected):
        data=media(url).read_bytes()
        if digest(data)!=expected:
            raise ValueError(f"保留媒体的原字节 SHA-256 有变 {url}")
        if url.startswith(MEDIA+"/"):
            file_ledger[url]={"sha256":expected,"bytes":len(data)}
    patch_status=[row for row in active.values() if row["status"]==PATCH]
    used_base_grid={address(row["base"]) for row in patch_status}
    for row in patch_status:
        check_file(row["patch"]["url"],row["patch"]["sha256"])
        check_file(row["reconstruction"]["preview"],row["reconstruction"]["preview_sha256"])
        media(row["base"]["preview"])
        if row["target"]["rgba_sha256"]!=row["reconstruction"]["rgba_sha256"]:
            raise ValueError(f"复原的现行目标不是完全相同的原像素 {row['card']}")
    counts={"cards":len(active),"patches":len(patch_status),"bases":sum(r["status"]==BASE for r in active.values()),
            "unchanged":sum(r["status"]==WHOLE for r in active.values()),"family_count":len(families),
            "shared_families":sum(g["is_shared"] for g in families.values()),
            "source_members":len(address_owner)}
    cat_sha=file_sha256(stage/"catalog.js")
    members_sha=file_sha256(stage/"picture-members.jsonl")
    projection=[{"old_card":cid,"new_card":target,"old_card_master":historical[cid]["target"],
                 "new_card_master":active[target]["target"],
                 "kind":"folded_or_renamed" if cid!=target else "same_card",
                 "frozen_patch_used":active[target].get("frozen_recipe_card")==cid}
                for cid,target in sorted(mapping.items())]
    projection_url=MEDIA+"/portrait-card-projection.jsonl"
    (out/MEDIA).mkdir(parents=True,exist_ok=True)
    install_file(out/projection_url,b"".join(jbytes(row) for row in projection))
    own_exact_grid_count=sum(bool(needed_bases.get(address(row["target"]))) for row in active.values())
    info={"study_expression_data_sha256":STUDY_SHA,"study_counts":older["counts"],
          "catalogue_sha256":cat_sha,"picture_members_sha256":members_sha,"projection_url":projection_url,
          "projection_sha256":file_sha256(out/projection_url),"old_aliases":len(aliases),"new_master_addresses":len(changed_master),
          "changed_master_cards":sorted(changed_master),"current_cards_with_no_matching_old_rgba":len(active)-len(historical_matches),
          "old_patch_cards_removed_from_current_display":older["counts"]["patches"]-len(patch_status),
          "unique_active_patch_images":len({row["patch"]["url"] for row in patch_status}),
          "active_technical_base_grids":len(used_base_grid),"active_technical_base_grids_as_current_master":own_exact_grid_count}
    manifest_url=MEDIA+"/manifest.json"
    manifest={"schema":SCHEMA,"counts":counts,"study_input_sha256":RESEARCH,"recipes_sha256":file_sha256(RECIPES),
              "gallery_catalogue_sha256":cat_sha,"gallery_picture_members_sha256":members_sha,"projection":info,
              "media_files":file_ledger,"reused_media_count":len(file_ledger),
              "reused_media_bytes":sum(m["bytes"] for m in file_ledger.values()),"new_media_count":0,"new_media_bytes":0,
              "published_raw_full_size_copies":0,"verified_original_rgba_rebuilds":len(patch_status),
              "rebuilt_thumbnail_existing_byte_reuse":sum(row["reconstruction"]["preview_reused"] for row in patch_status),
              "new_rebuilt_thumbnails":0}
    effect_count=sum(len(row.get("original_effect_variants",[])) for row in active.values())
    if effect_count:
        manifest.update(original_effect_variant_count=effect_count,original_effect_media=effect_media)
    install_file(out/manifest_url,jbytes(manifest))
    urls={"manifest_url":manifest_url,"manifest_sha256":file_sha256(out/manifest_url),
          "fixed_receipt_url":MEDIA+"/publication-receipt.json",
          "verified_reconstructions":len(patch_status),"reused_thumbnails":manifest["rebuilt_thumbnail_existing_byte_reuse"],
          "generated_reconstruction_thumbnails":0}
    data={"schema":SCHEMA,"counts":counts,"totals":older["totals"],"totals_scope":"frozen_1410_card_study",
          "cards":active,"families":families,"media":urls,"card_aliases":aliases,"projection":info}
    if effect_count:
        data["original_effect_variant_count"]=effect_count
    install_file(out/PUBLISH_SCRIPT,b"window.PortraitExpressions = "+jbytes(data).strip()+b";\n")
    receipt={"schema":SCHEMA,**urls,"counts":counts,"canonical_picture_catalogue_sha256":cat_sha,
             "canonical_picture_members_sha256":members_sha,"portrait_expression_data_url":PUBLISH_SCRIPT,
             "portrait_expression_data_sha256":file_sha256(out/PUBLISH_SCRIPT),"projection":info,
             "new_media_count":0,"new_media_bytes":0,"recipes_sha256":manifest["recipes_sha256"]}
    if effect_count:
        receipt["original_effect_variant_count"]=effect_count
    install_file(out/urls["fixed_receipt_url"],jbytes(receipt))
    print(json.dumps({"counts":counts,**info},ensure_ascii=False),flush=True)

def main():
    opts=ArgumentParser(description=__doc__)
    opts.add_argument("--snapshot",type=Path,required=True)
    opts.add_argument("--catalogue",type=Path,required=True)
    opts.add_argument("--media-root",type=Path,required=True)
    opts.add_argument("--output",type=Path,required=True)
    opts.add_argument("--db",type=Path,default=DEFAULT_DB)
    opts.add_argument("--np-native",type=Path)
    a=opts.parse_args()
    migrate(a.snapshot,a.catalogue,a.media_root,a.output,a.db,a.np_native)

if __name__=="__main__":
    main()
