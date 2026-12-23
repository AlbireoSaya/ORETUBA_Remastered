
"""Publish verified portrait expression comparisons for the offline five-source catalogue."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from contextlib import ExitStack, closing
from functools import lru_cache
import gzip
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import struct

from PIL import Image

from asset_data import file_sha256
from asset_index import DEFAULT_DB, read_db
from build_picture_gallery import (
    DEFAULT_OUTPUT, PREVIEW_SIZE, export_command, extraction_candidates, install_file,
    preview_key, preview_receipts, read_preview, verified_local_png,
)

HERE = Path(__file__).resolve().parent
RECIPES = HERE / "portrait-expression-recipes.json.gz"
PUBLISH_SCRIPT = "portrait-expressions.js"
MEDIA = "立绘差分"
SCHEMA = "five-source-portrait-expressions/1"
COUNTS = {"cards":1410,"patches":832,"bases":215,"unchanged":363,
          "shared_families":240,"family_count":436,"source_members":4374}
GALLERY_MEMBERS = "f276368981da4edacb05b86adff3d28d9ce9aafd96f1a662161938fa7c61b0a7"
GALLERY_CATALOGUE = "52cdb037d962fc1a3c5c5c1ae6aeb7ead85e798da861728e6e88bd1ca71e5c80"
RESEARCH = {
    "portrait-expression-plan.jsonl":"d39cd06196b0840e628457015bd4cbeab884292f9f48c82164e9b4b21d6c9407",
    "pose-outfit-families.jsonl":"db720a58296fc9027e3998d68ca258af93e3d91b33834d8e7ef6265c1100a0b2",
    "patch-mapping.bin":"f61b42290956e9a34c2eb8e9041affd759e8b6d20ce52043be5102604ed0c18c",
    "expression-summary.json":"5ea159f08e2e1b22fac21e4d26b2e6824b98a3e2781733b18c97a1ed1ed28246",
}
PATCH, BASE, WHOLE = "replace_original_rgba_rectangle", "full_png_base", "full_png_unchanged"
HEADER, RECORD = struct.Struct("<4sII"), struct.Struct("<Iii6I")
NP_DLL_SHA = "8761df752e148f9d7beefa492765ffd106ae9481ef78cfe9efef6d997bad0786"
CHARACTERS = {"asu":("渡来明日香","明日香"),"hiy":("玉泉日和子","日和子")}
# User-confirmed source addresses in character-label-correction-verification.json.
CONFIRMED_FENG = {("OTV",f"CHR.cpk::{name}.png") for name in ("ST_KAA01","ST_KAA01E","ST_KAA01A")}

def digest(blob):
    return sha256(blob).hexdigest()


def jbytes(data):
    return (json.dumps(data,ensure_ascii=False,separators=(",",":"),sort_keys=True)+"\n").encode("utf8")


def read_jsonl(path):
    with path.open(encoding="utf-8-sig") as file:
        return list(map(json.loads,file))


def read_assignment(path,global_name):
    before,mark,contents=path.read_text(encoding="utf-8-sig").partition(" = ")
    if before.strip()!=f"window.{global_name}" or not mark:
        raise ValueError(f"无法读取离线数据 {path}")
    return json.loads(contents.rstrip(";\r\n "))


def verify_recipe_mapping(encoded, rows):
    signature,num,count=HEADER.unpack_from(encoded)
    if signature!=b"FPR1" or num!=len(rows):
        raise ValueError("研究映射的卡号不符")
    start=HEADER.size
    bitmap_size=(num+7)//8
    active=encoded[start:start+bitmap_size]
    buf=encoded[start+bitmap_size:]
    if len(buf)!=RECORD.size*count:
        raise ValueError("研究映射的条目长度不符")
    mappings=iter(RECORD.iter_unpack(buf))
    active_count=0
    for row in rows:
        index=row["index"]
        info=row["representation"]
        marked=bool(active[index//8]&(1<<(index%8)))
        if marked!=(info["type"]==PATCH):
            raise ValueError(f"研究映射的卡型不符 {index}")
        if marked:
            x,y,r,b=info["patch_bounds"]
            needed=(info["base_index"],*info["integer_shift_target"],*row["original_canvas"],x,y,r-x,b-y)
            if next(mappings)!=needed:
                raise ValueError(f"研究映射的坐标不符 {index}")
            active_count+=1
    if active_count!=count:
        raise ValueError("研究映射的记录数不符")


def freeze_research(path):
    for name,expected in RESEARCH.items():
        if file_sha256(path/name)!=expected:
            raise ValueError(f"研究冻结文件有变 {name}")
    plan=read_jsonl(path/"portrait-expression-plan.jsonl")
    summary=json.loads((path/"expression-summary.json").read_bytes())
    families=read_jsonl(path/"pose-outfit-families.jsonl")
    if [r["index"] for r in plan]!=list(range(COUNTS["cards"])):
        raise ValueError("研究目录卡号有变")
    verify_recipe_mapping((path/"patch-mapping.bin").read_bytes(),plan)
    rows=[]
    for record in plan:
        info=record["representation"]
        status=info["type"]
        item={k:record[k] for k in ("index","card","public_name","pose_outfit_family","native_label_hint",
                                     "source_rgba_sha256","original_canvas","original_anchor",
                                     "original_full_png_bytes","experimental_encoded_bytes")}
        item["master"]={k:record["master"][k] for k in ("source","key","name","raw_sha256")}
        item["status"]=status
        if status==PATCH:
            item["patch"]={k:info[k] for k in ("base_index","integer_shift_target","patch_bounds",
                                               "patch_png_bytes","mapping_bytes")}
            if info.get("visual_classification"):
                item["patch"]["visual_classification"]=info["visual_classification"]
        elif status==BASE:
            item["compatible_members"]=info["compatible_members"]
        else:
            item["reason"]=info["reason"]
        rows.append(item)
    artifact={"schema":SCHEMA,"research_input_sha256":RESEARCH,"cards":rows,"families":families,
              "totals":{k:summary[k] for k in ("before_full_png_bytes","after_experimental_bytes",
                                              "saved_bytes","saved_fraction","mapping_total_bytes")},
              "expected_picture_members_sha256":GALLERY_MEMBERS,
              "expected_picture_catalogue_sha256":GALLERY_CATALOGUE}
    install_file(RECIPES,gzip.compress(jbytes(artifact),mtime=0))


def load_recipes():
    d=json.loads(gzip.decompress(RECIPES.read_bytes()))
    if d["schema"]!=SCHEMA or d["research_input_sha256"]!=RESEARCH:
        raise ValueError("正式差分配方与研究版本不符")
    return d


def address(member):
    return member["source"],member["key"]


def original_db_asset(db,key):
    result=db.execute(
        "SELECT name,entity_id,record_json FROM asset WHERE source=? AND asset_key=? AND kind='image' AND presence='declared'",
        key,
    ).fetchone()
    if result is None:
        raise ValueError(f"正式索引缺少原件 {key}")
    return dict(source=key[0],key=key[1],name=result[0],entity=result[1],original=json.loads(result[2]))


def check_original(asset,recipe):
    d=asset["original"]
    expected=recipe["source_rgba_sha256"]
    actual=d.get("visual_sha256")
    if (actual!=expected or d.get("frame_count")!=1 or
        [d.get("width"),d.get("height")]!=recipe["original_canvas"] or
        d["raw_sha256"]!=recipe["master"]["raw_sha256"] or d["name"]!=recipe["master"]["name"]):
        raise ValueError(f"正式索引原件有变 {address(asset)}")


def gallery_context(gallery, frozen, db):
    cat_path=gallery/"catalog.js"
    source_file=gallery/"picture-members.jsonl"
    if (file_sha256(cat_path)!=frozen["expected_picture_catalogue_sha256"] or
        file_sha256(source_file)!=frozen["expected_picture_members_sha256"]):
        raise ValueError("正式图录版本与本次差分研究配方不符")
    catalogue=read_assignment(cat_path,"PictureCatalogue")
    official={v["id"]:v for v in catalogue["cards"] if "portrait" in v["categories"]}
    member=defaultdict(list)
    entries=read_jsonl(source_file)
    for row in entries:
        if row["group"] in official:
            member[row["group"]].append(row)
    if (set(official)!={r["card"] for r in frozen["cards"]} or
        sum(map(len,member.values()))!=COUNTS["source_members"]):
        raise ValueError("研究立绘卡与正式来源索引不符")
    receipts=preview_receipts(gallery/"预览/previews.jsonl")
    assets, originals={},{}
    for row in frozen["cards"]:
        cid=row["card"]
        key=address(row["master"])
        assert {address(m["main"]) for m in member[cid]}=={key}
        match=next((m for m in member[cid] if address(m)==key),None)
        assert match is not None and all(m["category"]=="portrait" for m in member[cid])
        asset=original_db_asset(db,key)
        check_original(asset,row)
        if asset["entity"]!=match["entity"]:
            raise ValueError(f"正式主图的原像素实体有变 {key}")
        picture=official[cid]
        preview=picture["preview"]
        if not preview or not (gallery/preview).is_file():
            raise ValueError(f"正式目标图缩略缺失 {cid}")
        original=asset["original"]
        prior=receipts.get(preview_key(asset),{})
        originals[row["index"]]={"card":cid,"asset_id":picture["master"],"source":key[0],"key":key[1],
                                 "name":original["name"],"size":row["original_canvas"],"preview":preview,
                                 "rgba_sha256":row["source_rgba_sha256"],"full_url":prior.get("full"),
                                 "export_command":export_command(asset),"anchor":row["original_anchor"],
                                 "original_locator":original["locator"]}
        assets[row["index"]]=asset
    return official,member,assets,originals


class OriginalReader:
    def __init__(self, stack, assets, native):
        self.stack=stack
        self.assets=assets
        self.candidates=extraction_candidates()
        self.readers={}
        self.handles={}
        self.native=None
        if native:
            import ctypes
            if file_sha256(native)!=NP_DLL_SHA:
                raise ValueError("NP 加速解码器指纹有变")
            self.ctypes=ctypes
            self.native=ctypes.CDLL(str(native))
            self.native.np_cbg_rgba.argtypes=(
                ctypes.c_void_p,ctypes.c_size_t,ctypes.c_void_p,ctypes.c_size_t,
            )
            self.native.np_cbg_rgba.restype=ctypes.c_int

    def faster_np(self, original):
        if self.native is None or original.get("format")!="BGI-CBG":
            return None
        location=original["locator"]
        archive=location["archive"]
        if archive not in self.handles:
            self.handles[archive]=self.stack.enter_context(Path(archive).open("rb"))
        file=self.handles[archive]
        file.seek(location["offset"])
        data=file.read(location["raw_bytes"])
        if digest(data)!=original["raw_sha256"]:
            raise ValueError(f"NP 原档素材字节有变 {original['name']}")
        if not data.startswith(b"CompressedBG"):
            return None
        w,h=original["width"],original["height"]
        out=self.ctypes.create_string_buffer(w*h*4)
        if self.native.np_cbg_rgba(data,len(data),out,w*h*4):
            raise ValueError(f"NP 原档图像无法解码 {original['name']}")
        return Image.frombytes("RGBA",(w,h),out.raw)

    @lru_cache(maxsize=28)
    def get(self,index):
        asset=self.assets[index]
        original=asset["original"]
        picture,existing=verified_local_png(asset,self.candidates)
        readback="indexed_original_archive"
        if picture is None:
            picture=self.faster_np(original) if asset["source"]=="NP" else None
            if picture is None:
                picture=read_preview(asset,self.readers,self.stack)
        else:
            readback="full_rgba_verified_original_png"
        measured=digest(picture.tobytes())
        if (picture.mode!="RGBA" or picture.size!=(original["width"],original["height"])
            or measured!=original["visual_sha256"]):
            raise ValueError(f"原画布或 RGBA 校验失败 {address(asset)}")
        return picture,readback


def encode(im,**options):
    buf=BytesIO()
    im.save(buf,**options)
    return buf.getvalue()


def rebuild_rgba(base,patch_png,canvas,rect,shift):
    l,t,r,b=rect
    w,h=canvas
    if not (0<=l<r<=w and 0<=t<b<=h):
        raise ValueError("补块坐标超出原画布")
    with Image.open(BytesIO(patch_png)) as patch:
        if patch.mode!="RGBA" or patch.size!=(r-l,b-t):
            raise ValueError("补块像素尺寸与已证矩形不一致")
        result=Image.new("RGBA",(w,h))
        # Omit the mask so all four source channels are copied, including
        # RGB under a fully transparent pixel in the original.
        result.paste(base,tuple(shift))
        result.paste(patch,(l,t))
        patch_rgba=digest(patch.tobytes())
    return result,patch_rgba


def save_media(root,directory,ext,payload,ledger):
    checksum=digest(payload)
    relative=f"{MEDIA}/{directory}/{checksum}.{ext}"
    path=root/relative
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.is_file():
        if file_sha256(path)!=checksum:
            raise ValueError(f"按指纹命名的差分文件已被更改 {path}")
    else:
        install_file(path,payload)
    ledger[relative]={"sha256":checksum,"bytes":len(payload)}
    return relative


def rebuild_command(card):
    key=card.replace("'","''")
    stem=re.sub(r"[^A-Za-z0-9_.-]","_",key)
    # Windows filenames stay short even for scoped original art group IDs.
    default=f"复原-{stem[-44:]}.png"
    return (f"python -B -X utf8 '{Path(__file__).resolve()}' --rebuild-card '{key}' "
            f"--out '.\\{default}'")


def image_metadata(row,originals,reader,gallery,files):
    point=row["patch"]
    i=int(row["index"])
    target,target_proof=reader.get(i)
    base,base_proof=reader.get(point["base_index"])
    rect=point["patch_bounds"]
    l,t,r,b=rect
    encoded_patch=encode(target.crop(tuple(rect)),format="PNG",compress_level=6,optimize=False)
    image,patch_hash=rebuild_rgba(base,encoded_patch,row["original_canvas"],rect,point["integer_shift_target"])
    restored=digest(image.tobytes())
    if restored!=row["source_rgba_sha256"]:
        raise ValueError(f"差分补块无法逐像素复原 {row['card']}")
    patch_file=save_media(gallery,"补块","png",encoded_patch,files)
    # A preview is generated from the rebuilt RGBA, even when its
    # encoded bytes later prove reusable from the original gallery.
    image.thumbnail(PREVIEW_SIZE,Image.Resampling.LANCZOS)
    rebuilt_preview=encode(image,format="WEBP",quality=78,method=2)
    thumbnail_digest=digest(rebuilt_preview)
    existing=originals[i]["preview"]
    identical=file_sha256(gallery/existing)==thumbnail_digest
    thumbnail=existing if identical else save_media(gallery,"复原预览","webp",rebuilt_preview,files)
    patch={"url":patch_file,"rect":rect,"width":r-l,"height":b-t,"translation":point["integer_shift_target"],
           "method":"replace_rgba","sha256":digest(encoded_patch),"rgba_sha256":patch_hash,"bytes":len(encoded_patch)}
    if point.get("visual_classification"):
        patch["visual_classification"]=point["visual_classification"]
    reconstruction={
        "source":"decoded_reconstructed_rgba","verified":True,"rgba_sha256":restored,"preview":thumbnail,
        "preview_reused":identical,"preview_sha256":thumbnail_digest,"preview_size":list(image.size),
        "preview_lossless":False,"export_command":rebuild_command(row["card"]),
        "verification":{"base_original_readback":base_proof,"target_original_readback":target_proof,
                        "base_rgba_sha256":originals[point["base_index"]]["rgba_sha256"],
                        "target_rgba_sha256":restored,"comparison":"full_rgba8_exact"},
    }
    return patch,reconstruction


def character_label(native_hint,members):
    token=re.match(r"[a-z]+",native_hint.removeprefix("f_"))
    raw=token[0] if token else native_hint
    evidence=sorted(address(m) for m in members if address(m) in CONFIRMED_FENG)
    display=("凤翔","凤凰寺翔","鳳翔") if evidence else CHARACTERS.get(raw,(raw.upper(),))
    return raw,display[0],list(display),evidence


def family_data(rows,frozen):
    memberships=defaultdict(list)
    for cid,m in rows.items():
        memberships[m["pose_family"]].append(cid)
    groups={}
    for family in frozen["families"]:
        gid=family["family"]
        cards=memberships[gid]
        assert len(cards)==family["cards"]
        verified=family["cards"]>1
        people=list(dict.fromkeys(rows[cid]["character"] for cid in cards))
        explicit=[cid for cid in cards if rows[cid].get("character_source_evidence")]
        title=people[0] if len(people)==1 else rows[cards[0]]["character_code"].upper()
        hint=family["featured_names"][0]
        groups[gid]={"id":gid,"cards":cards,"is_shared":verified,
                     "character":title,"label":f"{title} · {hint}",
                     "character_aliases":sorted({alias for cid in cards for alias in rows[cid]["character_aliases"]}),
                     "verified_character_cards":explicit,
                     "featured_names":family["featured_names"],"card_count":len(cards),
                     "base_grid_count":family["base_grid_count"],"patch_cards":family["patch_cards"],
                     "retained_cards":family["retained_cards"],"verified_pose_evidence":family["verified_pose_evidence"]}
    if len(groups)!=COUNTS["family_count"] or sum(v["is_shared"] for v in groups.values())!=COUNTS["shared_families"]:
        raise ValueError("姿势分族的覆盖数有变")
    return groups


def build(gallery,db_path,native):
    frozen=load_recipes()
    files={}
    rows={}
    stats=Counter()
    with ExitStack() as stack:
        db=stack.enter_context(closing(read_db(db_path)))
        official,members,assets,originals=gallery_context(gallery,frozen,db)
        source=OriginalReader(stack,assets,native)
        for row in frozen["cards"]:
            i,cid,status=row["index"],row["card"],row["status"]
            token,character,aliases,evidence=character_label(row["native_label_hint"],members[cid])
            record={"index":i,"card":cid,"name":official[cid]["name"],"status":status,
                    "pose_family":row["pose_outfit_family"],"character_code":token,
                    "character":character,"character_aliases":aliases,"target":originals[i],
                    "source_members":[{k:m[k] for k in ("source","key","name")} for m in members[cid]],
                    "full_png_bytes":row["original_full_png_bytes"],"experimental_bytes":row["experimental_encoded_bytes"]}
            if evidence:
                record["character_source_evidence"]=[{"source":s,"key":k,"basis":"user_confirmed_exact_asset"} for s,k in evidence]
            if status==PATCH:
                patch,rebuild=image_metadata(row,originals,source,gallery,files)
                record.update(base=originals[row["patch"]["base_index"]],patch=patch,reconstruction=rebuild,
                              overlay={"coordinate_space":"target_canvas","rect":patch["rect"]})
                stats["preview_existing_reused" if rebuild["preview_reused"] else "preview_new_from_rebuild"]+=1
            elif status==BASE:
                record["related_patch_cards"]=[frozen["cards"][i]["card"] for i in row["compatible_members"]]
            else:
                record["whole_retention_reason"]=row["reason"]
            rows[cid]=record
            stats[status]+=1
            if (i+1)%200==0:
                print(f"{i+1}/{COUNTS['cards']} 立绘卡",flush=True)
        families=family_data(rows,frozen)
    if {k:stats[k] for k in (PATCH, BASE, WHOLE)}!={PATCH:COUNTS["patches"],BASE:COUNTS["bases"],WHOLE:COUNTS["unchanged"]}:
        raise ValueError("导出差分数量与冻结研究不符")
    media=root_publish(gallery,rows,families,frozen,files,stats)
    print(json.dumps(media,ensure_ascii=False),flush=True)


def root_publish(gallery,rows,families,frozen,files,stats):
    manifest_path=f"{MEDIA}/manifest.json"
    entry=gallery/manifest_path
    entry.parent.mkdir(parents=True,exist_ok=True)
    manifest={"schema":SCHEMA,"counts":COUNTS,"study_input_sha256":RESEARCH,
              "gallery_catalogue_sha256":GALLERY_CATALOGUE,"gallery_picture_members_sha256":GALLERY_MEMBERS,
              "recipes_sha256":file_sha256(RECIPES),"media_files":files,
              "new_media_count":len(files),"new_media_bytes":sum(v["bytes"] for v in files.values()),
              "rebuilt_thumbnail_existing_byte_reuse":stats["preview_existing_reused"],
              "new_rebuilt_thumbnails":stats["preview_new_from_rebuild"],
              "published_raw_full_size_copies":0,"verified_original_rgba_rebuilds":stats[PATCH]}
    install_file(entry,jbytes(manifest))
    media={"manifest_url":manifest_path,"manifest_sha256":file_sha256(entry),
           "fixed_receipt_url":f"{MEDIA}/publication-receipt.json",
           "verified_reconstructions":stats[PATCH],"reused_thumbnails":stats["preview_existing_reused"],
           "generated_reconstruction_thumbnails":stats["preview_new_from_rebuild"]}
    data={"schema":SCHEMA,"counts":COUNTS,"totals":frozen["totals"],"cards":rows,"families":families,"media":media}
    script=gallery/PUBLISH_SCRIPT
    install_file(script,b"window.PortraitExpressions = "+jbytes(data).strip()+b";\n")
    receipt={"schema":SCHEMA,**media,"portrait_expression_data_url":PUBLISH_SCRIPT,
             "portrait_expression_data_sha256":file_sha256(script),
             "recipes_sha256":file_sha256(RECIPES),"counts":COUNTS,
             "new_media_bytes":manifest["new_media_bytes"],"new_media_count":manifest["new_media_count"],
             "canonical_picture_catalogue_sha256":GALLERY_CATALOGUE}
    install_file(gallery/media["fixed_receipt_url"],jbytes(receipt))
    return receipt


def rebuild_card(gallery,db_path,card_id,out,native):
    frozen=load_recipes()
    data=read_assignment(gallery/PUBLISH_SCRIPT,"PortraitExpressions")
    card_id=data.get("card_aliases",{}).get(card_id,card_id)
    item=data["cards"].get(card_id)
    if not item or item["status"]!=PATCH:
        raise ValueError("本卡按整张原图保存，可使用原件导出")
    i=item["index"]
    recipe=frozen["cards"][i]
    if (
        recipe["card"]!=item.get("frozen_recipe_card",card_id) or recipe["status"]!=PATCH
        or item["target"]["rgba_sha256"]!=recipe["source_rgba_sha256"]
        or item["target"]["size"]!=recipe["original_canvas"]
    ):
        raise ValueError("正式卡片的目标原像素与冻结配方不一致")
    point=recipe["patch"]
    base_recipe=frozen["cards"][point["base_index"]]
    if (
        address(item["base"])!=address(base_recipe["master"])
        or item["base"]["rgba_sha256"]!=base_recipe["source_rgba_sha256"]
        or item["patch"]["rect"]!=point["patch_bounds"]
        or item["patch"]["translation"]!=point["integer_shift_target"]
    ):
        raise ValueError("正式补块的原基图或原位坐标与冻结配方不一致")
    with ExitStack() as stack:
        db=stack.enter_context(closing(read_db(db_path)))
        base=original_db_asset(db,address(base_recipe["master"]))
        check_original(base,base_recipe)
        reader=OriginalReader(stack,{base_recipe["index"]:base},native)
        original,_=reader.get(base_recipe["index"])
        patch=item["patch"]
        encoded=(gallery/patch["url"]).read_bytes()
        if digest(encoded)!=patch["sha256"]:
            raise ValueError("正式补块字节已变")
        im,_=rebuild_rgba(original,encoded,recipe["original_canvas"],point["patch_bounds"],point["integer_shift_target"])
        actual=digest(im.tobytes())
        if actual!=recipe["source_rgba_sha256"]:
            raise ValueError("复原原尺寸图未通过整帧 RGBA 验证")
        with out.open("xb") as file:
            im.save(file,format="PNG",compress_level=6,optimize=False)
    print(f"{out.resolve()} {im.width}×{im.height}  RGBA SHA-256 {actual}")


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--gallery",type=Path,default=DEFAULT_OUTPUT)
    parser.add_argument("--db",type=Path,default=DEFAULT_DB)
    parser.add_argument("--np-native",type=Path,help="可选的已验 NP CBG 加速解码器")
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--freeze-research",type=Path,help="由固定研究结果生成小型可再生配方再导出")
    mode.add_argument("--rebuild-card",help="从正式真实补块按需导出单卡的原尺寸复原 PNG")
    parser.add_argument("--out",type=Path,help="按需导出时使用的新 PNG 路径")
    args=parser.parse_args()
    if args.rebuild_card:
        if not args.out or args.out.suffix.lower()!=".png":
            parser.error("单卡复原需要给出新的 --out .png 路径")
        rebuild_card(args.gallery,args.db,args.rebuild_card,args.out,args.np_native)
    else:
        if args.out:
            parser.error("--out 仅用于单卡复原")
        if args.freeze_research:
            freeze_research(args.freeze_research)
        build(args.gallery,args.db,args.np_native)


if __name__=="__main__":
    main()

