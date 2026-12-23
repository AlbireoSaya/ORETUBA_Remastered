"""Build a local picture gallery from the published original-use index."""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack, closing
from hashlib import sha256
import json
from pathlib import Path, PureWindowsPath
import re
from tempfile import TemporaryDirectory

from PIL import Image

from asset_data import SOURCES, file_sha256
from asset_index import DEFAULT_DB, read_db
from compare_originals import PROJECT, ROOT, Sources
from export_picture import LPK_GAMES, read_static_picture

HERE = Path(__file__).resolve().parent
DEFAULT_OUTPUT = DEFAULT_DB.parent / "图片总目录"
LIBRARY = PROJECT / "资源组/krkr素材库"
NP_PRODUCT_SCOPE = HERE / "np-product-scope.json"
CARD_ALIASES = HERE / "picture-card-aliases.json"
PORTRAIT_WORKLIST = HERE / "portrait-worklist.json"
PREVIEW_SIZE = (320, 240)
CORE = {"portrait", "cutin", "cg", "background"}
CATEGORIES = {
    "portrait": "角色立绘",
    "cutin": "角色切入",
    "cg": "事件 CG",
    "background": "背景",
    "ui": "系统界面",
    "other": "其他画面",
}
PORTRAIT_ROLES = {
    "bustshot", "character_image", "character_pose", "character_staged_pose",
    "foreground_image", "gallery-composition-portrait", "portrait_image", "portrait_pose",
    "portrait_set", "reused_bustshot_motion_source", "synchronized_face_crop",
}
BACKGROUND_ROLES = {
    "background", "background_image", "draw_bg", "numbered_background_variant",
    "reused_background_motion_source", "stage-background",
}
CG_GALLERY_ROLES = {
    "gallery-full-image", "gallery_image", "listed-gallery-cg", "system.gallery_cg_large_picture",
}
SCENE_PICTURE_ROLES = {
    "ending_scene", "named_cg_or_overlay", "named_scene_image", "scene_main", "staged-picture",
}
MASK_ROLES = {
    "background_noise_texture", "background_particle_texture", "bustshot_time_zone_mask",
    "menu-rule-mask", "rule_mask", "scene_wipe", "sprite-deletion-mask", "sprite-layer-mask",
    "transition-rule-mask", "transition_mask", "transition_rule",
}
CREDIT_ROLES = {"credits_background", "credits_card", "credits_overlay", "reel-image", "system.credits_recipe_image"}
EFFECT_ONLY_ROLES = {"eye-mode0-halves", "eye-mode1-left-panel", "overlay_effect", "sprite_effect_layer"}
COLOR_EFFECTS = {"cin_red", "cin_red2", "st_cin_red", "st_cin_red2"}
CUTIN = re.compile(r"^(?:st_)?cin\d", re.I)
BACKGROUND = re.compile(r"^bg[0-9]", re.I)
TITLE_PICTURE = re.compile(r"^(?:ec\d|ec_|ece_|ef\d|op\d|ed\d)", re.I)


def install_file(file, payload):
    pending = file.with_suffix(file.suffix + ".building")
    pending.write_bytes(payload)
    pending.replace(file)


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def locator_parts(asset):
    row = asset["original"]
    locator = row["locator"]
    if isinstance(locator, str):
        name, separator, member = locator.partition("::")
        if separator:
            return Path(name), member
        return Path(name), None
    raw_path = row.get("archive_path") or locator.get("archive") or locator.get("path")
    return Path(raw_path or locator["file"]), locator.get("entry") or locator.get("member") or row.get("member")


def category_for(asset):
    source = asset["source"]
    path, _ = locator_parts(asset)
    archive = path.name.lower()
    stem = PureWindowsPath(asset["name"]).stem.lower()
    roles = set(asset["roles"])
    character_archive = archive in {"chr.lpk", "chr.cpk", "data02100.arc"}
    picture_archive = archive in {"pic.lpk", "cg.cpk", "data02200.arc"}
    if "indexed_transition_mask" == asset["original"].get("subkind") or (roles and roles <= MASK_ROLES):
        return "other", "原转场／特效掩模"
    if roles and roles <= CREDIT_ROLES:
        return "other", "原职员表字幕或片尾专用图层"
    if stem in COLOR_EFFECTS or (roles and roles <= EFFECT_ONLY_ROLES):
        return "other", "原特效叠加或眼幕图层"
    if CUTIN.match(stem):
        return "cutin", "人物库或画面库的 CIN 演出插图"
    if roles & PORTRAIT_ROLES:
        return "portrait", "原调用作角色姿势或同步表情"
    if character_archive:
        return "portrait", "原角色库成员，含鉴赏组合图层"
    if archive == "data02300.arc" or (picture_archive and BACKGROUND.match(stem)):
        return "background", "原背景库或画面库的 BG 系列"
    if roles & CG_GALLERY_ROLES and (picture_archive or source == "NP"):
        return "cg", "原鉴赏入口列作 CG"
    if roles & BACKGROUND_ROLES and not TITLE_PICTURE.match(stem):
        return "background", "原剧情调用作场景背景"
    if picture_archive:
        return "cg", "原事件画面库中的剩余画面"
    if roles & SCENE_PICTURE_ROLES and (archive == "data02400.arc" or TITLE_PICTURE.match(stem)):
        return "other", "剧情演出或标题画面"
    ui_like = any(
        token in role for role in roles
        for token in ("window", "choice", "button", "textbox", "slider", "interface", "cursor", "widget", "backlog")
    )
    if ui_like or archive in {"sys.lpk", "sysgrp.arc", "systemdata.cpk"}:
        return "ui", "原系统库或界面调用"
    return "other", "场景过场、特效或原职责待细分"


def load_index(db_path):
    assets = {}
    memberships = {}
    groups = {}
    with closing(read_db(db_path)) as db:
        query = """
            SELECT source,asset_key,name,entity_id,record_json FROM asset
            WHERE kind='image' AND presence='declared' AND EXISTS (
                SELECT 1 FROM asset_use WHERE source=asset.source
                AND asset_key=asset.asset_key AND resolved=1
            ) ORDER BY source,asset_key
        """
        for number, (source, key, name, entity, original) in enumerate(db.execute(query)):
            assets[source, key] = {
                "id": number, "source": source, "key": key, "name": name, "entity": entity,
                "original": json.loads(original), "roles": Counter(), "uses": defaultdict(list),
            }
        for source, key, scene, site, state, record in db.execute("""
            SELECT source,asset_key,scene,site_json,status,record_json FROM asset_use
            WHERE kind='image' AND resolved=1 ORDER BY use_id
        """):
            asset = assets[source, key]
            original = json.loads(record)
            role = original.get("role") or ""
            asset["roles"][role] += 1
            use = [json.loads(site), state, role]
            if original.get("condition"):
                use.append(original["condition"])
            asset["uses"][scene].append(use)
        for group, source, key, record in db.execute("""
            SELECT art_id,canonical_source,canonical_key,record_json FROM art_group ORDER BY art_id
        """):
            groups[group] = {"master": (source, key), "record": json.loads(record), "members": []}
        for group, source, key, mapping in db.execute("""
            SELECT art_id,source,asset_key,mapping_json FROM art_member ORDER BY art_id,source,asset_key
        """):
            address = source, key
            if address not in assets:
                raise ValueError(f"Art member has no resolved image use: {address}")
            if address in memberships:
                raise ValueError(f"Art member appears in two logical groups: {address}")
            memberships[address] = group
            groups[group]["members"].append(address)
            assets[address]["mapping"] = json.loads(mapping)
        build_summary = json.loads(db.execute(
            "SELECT document_json FROM build_metadata WHERE name='summary'"
        ).fetchone()[0])
    if len(assets) != build_summary["by_kind"]["image"]["assets"]["used_only"]["source_asset_rows"]:
        raise ValueError("Gallery picture denominator differs from the published used-image count")
    for asset in assets.values():
        asset["category"], asset["category_detail"] = category_for(asset)
    return assets, memberships, groups, build_summary


def apply_np_product_scope(assets, memberships, groups):
    """Apply the exact NP product exclusions while keeping the source index open for research."""
    if not NP_PRODUCT_SCOPE.is_file():
        return assets, memberships, groups, {}
    policy = json.loads(NP_PRODUCT_SCOPE.read_bytes())
    excluded = {}
    for item in policy["excluded_gallery_addresses"]:
        address = item["source"], item["key"]
        asset = assets.get(address)
        if (address[0] != "NP" or asset is None or asset["name"] != item["name"]
                or asset["original"]["visual_sha256"] != item["rgba_sha256"] or address in excluded):
            raise ValueError(f"Product exclusion does not match an exact indexed NP original: {address}")
        excluded[address] = {**asset, "scope_keep_preview": item.get("gallery_only", False)}
    if not excluded:
        return assets, memberships, groups, excluded
    product = {address: asset for address, asset in assets.items() if address not in excluded}
    active_members = {address: group for address, group in memberships.items() if address in product}
    active_groups = {}
    for identity, group in groups.items():
        kept = [address for address in group["members"] if address in product]
        if not kept:
            continue
        if kept == group["members"]:
            active_groups[identity] = group
            continue
        main = group["master"] if group["master"] in product else min(
            kept, key=lambda address: (SOURCES.index(address[0]), address[1])
        )
        if main != group["master"]:
            for address in kept:
                mapping = product[address].get("mapping")
                if mapping:
                    item = dict(mapping)
                    item.pop("transform", None)
                    item["placement_transfer"] = "original_source_asset"
                    product[address] = {**product[address], "mapping": item}
        active_groups[identity] = {"master": main, "members": kept,
                                   "record": {"evidence": "此卡只显示产品范围内的原图。研究索引可查完整原画关系。"}}
    return product, active_members, active_groups, excluded


def extraction_candidates():
    files = defaultdict(list)
    for source in SOURCES:
        base = LIBRARY / source.lower()
        for category in ("chr", "pic", "sys", "etc"):
            for path in (base / category).glob("*.png"):
                stem = path.stem.casefold().removeprefix(source.lower() + "_")
                files[source, stem].append(path)
    return files


def verified_local_png(asset, candidates):
    row = asset["original"]
    source, stem = asset["source"], PureWindowsPath(asset["name"]).stem.casefold()
    path, member = locator_parts(asset)
    options = candidates.get((source, stem), [])
    if member is None and path.suffix.lower() == ".png" and path.is_file():
        options = [path, *options]
    size = row.get("width"), row.get("height")
    for path in options:
        try:
            with Image.open(path) as picture:
                if picture.size == size:
                    rgba = picture.convert("RGBA")
                    if sha256(rgba.tobytes()).hexdigest() == row.get("visual_sha256"):
                        return rgba, path.resolve().as_uri()
        except (OSError, ValueError):
            continue
    return None, None


def read_preview(asset, decoders, context):
    source = asset["source"]
    row = asset["original"]
    if source not in LPK_GAMES or row.get("frame_count") != 1:
        return read_static_picture(source, row, context)
    path, member = locator_parts(asset)
    identity = source, path
    if identity not in decoders:
        spec = {"sources": {source: {"kind": "lpk-elg", "path": path, "game": LPK_GAMES[source]}}}
        decoders[identity] = Sources(spec, ROOT, context)
    decoder = decoders[identity]
    try:
        picture, _meta = decoder.picture({
            "source": source, "member": member or row["name"],
            "expected_input_sha256": row["raw_sha256"], "expected_rgba_sha256": row["visual_sha256"],
        })
        return picture
    finally:
        decoder.decoded.clear()


def preview_key(asset):
    row = asset["original"]
    fields = [asset["source"], asset["key"], row.get("raw_sha256"), row.get("visual_sha256")]
    return sha256(json_bytes(fields)).hexdigest()[:20]


def preview_receipts(path):
    if not path.is_file():
        return {}
    receipts = {}
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if line.endswith("\n"):
                key, value = json.loads(line)
                receipts[key] = value
    return receipts


def image_signature(asset):
    row = asset["original"]
    if row.get("frame_count") == 1 and row.get("visual_sha256"):
        return row["visual_sha256"], row.get("width"), row.get("height")
    return None


def build_previews(assets, output, forced, aliases=()):
    preview_dir = output / "预览"
    preview_dir.mkdir(parents=True, exist_ok=True)
    ledger = preview_dir / "previews.jsonl"
    receipts = preview_receipts(ledger)
    thumbnails_by_pixels = {}
    for asset in assets.values():
        received = receipts.get(preview_key(asset))
        if received and received.get("thumb") and (output / received["thumb"]).is_file():
            thumbnails_by_pixels[image_signature(asset)] = received["thumb"]

    candidates = extraction_candidates()
    decoders = {}
    work = sorted(assets.values(), key=lambda asset: (
        asset["category"] in {"other", "ui"},
        ("OTV", "OT", "OTA", "OTR", "NP").index(asset["source"]),
        asset["key"],
    ))
    written = decoded = 0
    with ExitStack() as context, ledger.open("a", encoding="utf-8", newline="\n") as journal:
        for asset in work:
            if (asset["source"], asset["key"]) in aliases:
                continue
            key = preview_key(asset)
            receipt = receipts.get(key)
            if receipt and receipt.get("thumb") and (output / receipt["thumb"]).is_file():
                continue
            signature = image_signature(asset)
            if signature is None:
                continue
            relative = thumbnails_by_pixels.get(signature)
            picture, existing = verified_local_png(asset, candidates)
            address = asset["source"], asset["key"]
            if picture is None and relative is None and asset["category"] not in CORE and address not in forced:
                continue
            try:
                if relative is None:
                    if picture is None:
                        with ExitStack() as one:
                            picture = read_preview(asset, decoders, context if asset["source"] in LPK_GAMES else one)
                    picture.thumbnail(PREVIEW_SIZE, Image.Resampling.LANCZOS)
                    thumb = preview_dir / (key + ".webp")
                    picture.save(thumb, format="WEBP", quality=78, method=2)
                    relative = "预览/" + thumb.name
                    thumbnails_by_pixels[signature] = relative
                    decoded += 1
            except (OSError, ValueError, KeyError, RuntimeError) as error:
                print(f"Preview unavailable {asset['source']} {asset['key']}: {error}", flush=True)
                continue
            receipt = {"thumb": relative, "full": existing}
            receipts[key] = receipt
            journal.write(json.dumps([key, receipt], ensure_ascii=False) + "\n")
            journal.flush()
            written += 1
            if written % 250 == 0:
                print(f"{written:,} new preview references, {decoded:,} distinct thumbnails", flush=True)
    print(f"{len(receipts):,} verified previews, {written:,} newly generated", flush=True)
    return receipts

def assembly(assets, memberships, groups):
    by_entity = defaultdict(list)
    for address, asset in assets.items():
        by_entity[asset["entity"] or address].append(address)
    families = {name: {"master": value["master"], "members": list(value["members"]), "kind": "art"}
                for name, value in groups.items()}
    for entity, addresses in by_entity.items():
        tagged = {memberships[address] for address in addresses if address in memberships}
        free = [address for address in addresses if address not in memberships]
        if len(tagged) == 1:
            families[next(iter(tagged))]["members"].extend(free)
        elif free:
            winner = min(free, key=lambda address: (SOURCES.index(address[0]), address[1]))
            families[str(entity)] = {
                "master": winner, "members": free, "kind": "exact" if len(free) > 1 else "source",
            }
    all_members = [address for family in families.values() for address in family["members"]]
    if len(all_members) != len(assets) or set(all_members) != set(assets):
        raise ValueError("Every used original picture must appear in exactly one gallery card")
    return families


def np_size_preview_aliases(assets, families):
    """The verified NP size variants share one derived thumbnail per current card."""
    return {
        address: family["master"]
        for family in families.values()
        for address in family["members"]
        if address != family["master"] and address[0] == "NP"
        and assets[address].get("mapping", {}).get("np_size_variant", {}).get("share_thumbnail")
    }


def compact_np_size_previews(assets, families, output, excluded=()):
    """Remove only superseded generated WebP files unused by any remaining receipt."""
    aliases = np_size_preview_aliases(assets, families)
    ledger = output / "预览/previews.jsonl"
    receipts = preview_receipts(ledger)
    suppress = {preview_key(assets[address]) for address in aliases}
    abandoned = defaultdict(list)
    hidden = {preview_key(asset) for asset in excluded.values() if not asset.get("scope_keep_preview")} if excluded else set()
    for key in suppress | hidden:
        old = receipts.get(key)
        if not old:
            continue
        if old.get("thumb"):
            abandoned[old["thumb"]].append(key)
        if key in hidden:
            receipts.pop(key)
        else:
            receipts[key] = {"thumb": None, "full": old["full"]}
    live_paths = {receipt["thumb"] for receipt in receipts.values() if receipt.get("thumb")}
    if not abandoned and not hidden:
        return []
    previews = ledger.parent.resolve()
    targets = []
    for relative, keys in sorted(abandoned.items()):
        if relative in live_paths:
            continue
        candidate = output / relative
        if (not re.fullmatch(r"预览/[a-f0-9]{20}\.webp", relative)
                or candidate.resolve().parent != previews or candidate.is_symlink()):
            raise ValueError(f"Unsafe generated thumbnail path {relative}")
        if candidate.is_file():
            targets.append((candidate, {
                "thumbnail": relative, "receipts": sorted(keys),
                "bytes": candidate.stat().st_size, "sha256": file_sha256(candidate),
            }))
    for candidate, _ in targets:
        candidate.unlink()
    install_file(ledger, b"".join(json_bytes([k, v]) + b"\n" for k, v in receipts.items()))
    return [receipt for _, receipt in targets]


def export_command(asset):
    name = re.sub(r"[^A-Za-z0-9_.-]", "_", PureWindowsPath(asset["name"]).stem)
    output = f"{asset['source']}-{name or 'picture'}.png"
    script = HERE / "export_picture.py"
    key = asset["key"].replace("'", "''")
    return f"python -B -X utf8 '{script}' {asset['source']} '{key}' '.\\{output}'"


def lookup_command(asset):
    script = HERE / "asset_index.py"
    key = asset["key"].replace("'", "''")
    return f"python -B -X utf8 '{script}' asset {asset['source']} '{key}' --limit 0 --json"


def detail_record(asset, previews, shared_preview=None):
    result = {key: asset[key] for key in ("id", "source", "key", "name", "category", "category_detail", "entity")}
    row = asset["original"]
    result.update(
        locator=row["locator"], size=[row.get("width"), row.get("height")],
        roles=list(asset["roles"].most_common()), uses=list(asset["uses"].items()),
        preview=previews.get(preview_key(asset)), command=None, lookup=lookup_command(asset),
    )
    if shared_preview is not None:
        own_preview = result["preview"] or {}
        result["preview"] = {"thumb": shared_preview.get("thumb"), "full": own_preview.get("full")}
        result["shared_np_size_preview"] = True
    effect = asset.get("mapping", {}).get("original_effect_variant")
    if effect:
        result["original_effect_variant"] = effect["display"]
        result["preview"] = {
            "thumb": (result["preview"] or {}).get("thumb") or effect["display"]["full_url"],
            "full": effect["display"]["full_url"],
        }
    if row.get("frame_count") == 1 and row.get("visual_sha256"):
        result["command"] = export_command(asset)
    if "mapping" in asset:
        mapping = asset["mapping"]
        result["mapping"] = {key: mapping[key] for key in (
            "original_scene_placement", "original_asset_anchor", "texture_reconstruction",
            "texture_fallback", "placement_transfer", "transform", "presentation", "np_size_variant",
        ) if key in mapping}
    return result


def install_background_interface(output):
    install_file(output / "index.html", (HERE / "picture_gallery.html").read_bytes())
    if not (output / "background-variants.js").is_file():
        return
    folder = output / "背景差分"
    folder.mkdir(exist_ok=True)
    for source, destination in (
        ("background_variants.html", "index.html"),
        ("background_variants.css", "review.css"),
        ("background_variants.js", "review.js"),
    ):
        install_file(folder / destination, (HERE / source).read_bytes())


def install_picture_interfaces(output, card_ids, aliases=None):
    if aliases is None:
        aliases = json.loads(CARD_ALIASES.read_bytes()) if CARD_ALIASES.is_file() else {}
    if set(aliases) & card_ids or not set(aliases.values()) <= card_ids:
        raise ValueError("A retired gallery card redirects from or to the wrong version")
    install_file(output / "picture-card-aliases.js", b"window.PictureCardAliases = " + json_bytes(aliases) + b";\n")
    worklist = json.loads(PORTRAIT_WORKLIST.read_bytes()) if PORTRAIT_WORKLIST.is_file() else None
    if worklist:
        worklist_ids = set(worklist["main_cards"])
        for group in worklist["groups"].values():
            worklist_ids.update(group["component_cards"])
            worklist_ids.update(group["retained_variant_cards"])
        if not worklist_ids <= card_ids:
            raise ValueError("The portrait worklist targets a different gallery revision")
        install_file(output / "portrait-worklist.js", b"window.PortraitWorklist = " + json_bytes(worklist) + b";\n")
    else:
        install_file(output / "portrait-worklist.js", b"window.PortraitWorklist = null;\n")
    install_background_interface(output)
    expression = output / "立绘差分"
    expression.mkdir(exist_ok=True)
    for source, destination in (
        ("portrait_expression.html", "index.html"),
        ("portrait_expression.css", "review.css"),
        ("portrait_expression.js", "review.js"),
    ):
        install_file(expression / destination, (HERE / source).read_bytes())
    return worklist


def publish_pages(assets, groups, families, previews, output, summary, excluded=(), aliases=None):
    cards = []
    card_counts = Counter()
    preview_counts = Counter()
    direct_counts = Counter()
    export_counts = Counter()
    row_counts = Counter()
    source_counts = defaultdict(Counter)
    category_basis = Counter()
    relation_counts = Counter()
    direct_full_masters = static_masters = 0
    size_aliases = np_size_preview_aliases(assets, families)
    for asset in assets.values():
        row_counts[asset["category"]] += 1
        source_counts[asset["source"]][asset["category"]] += 1
        category_basis[asset["category"], asset["category_detail"]] += 1
    for identity, family in families.items():
        master = assets[family["master"]]
        members = [assets[address] for address in family["members"]]
        categories = sorted({member["category"] for member in members})
        sources = [source for source in SOURCES if any(member["source"] == source for member in members)]
        hits = sorted({scene for member in members for scene in member["uses"]})
        names = sorted({member["name"] for member in members})
        preview = previews.get(preview_key(master))
        if preview and not preview.get("thumb"):
            preview = None
        record = groups.get(identity, {}).get("record", {})
        effects = [member["mapping"]["original_effect_variant"]["display"] for member in members
                   if member.get("mapping", {}).get("original_effect_variant")]
        cards.append({
            "id": identity, "name": master["name"], "source": master["source"], "kind": family["kind"],
            "categories": categories, "sources": sources, "aliases": names,
            "scenes": hits, "members": [member["id"] for member in members], "master": master["id"],
            "preview": preview["thumb"] if preview else None, "evidence": record.get("evidence"),
            **({"original_effect_variants": effects} if effects else {}),
        })
        card_counts.update(categories)
        relation_counts[family["kind"]] += 1
        direct_full_masters += bool(preview and preview["full"])
        static_masters += image_signature(master) is not None
        if preview:
            preview_counts.update(categories)
            if preview["full"]:
                direct_counts.update(categories)
        if image_signature(master) is not None:
            export_counts.update(categories)
    cards.sort(key=lambda row: (len(row["sources"]) == 1, row["name"].casefold(), row["source"]))
    details = output / "条目"
    details.mkdir(exist_ok=True)
    batch = {}
    for address, asset in assets.items():
        main = size_aliases.get(address)
        shared = previews.get(preview_key(assets[main]), {}) if main is not None else None
        batch.setdefault(asset["id"] // 64, {})[asset["id"]] = detail_record(asset, previews, shared)
    for shard, rows in batch.items():
        wrapper = f"window.PictureGallery.receive({shard}, ".encode()
        install_file(details / f"{shard}.js", wrapper + json_bytes(rows) + b");\n")
    if excluded:
        faded = {asset["id"] // 64 for asset in excluded.values()} - batch.keys()
        for shard in faded:
            generated = details / f"{shard}.js"
            if generated.is_file() and not generated.is_symlink():
                with generated.open("rb") as stream:
                    managed = stream.readline(len(f"window.PictureGallery.receive({shard}, ")) == f"window.PictureGallery.receive({shard}, ".encode()
                if managed:
                    generated.unlink()
    metrics = {
        "assets": len(assets), "cards": len(cards), "uses": sum(sum(a["roles"].values()) for a in assets.values()),
        "research_excluded_assets": len(excluded),
        "research_excluded_uses": sum(sum(a["roles"].values()) for a in excluded.values()) if excluded else 0,
        "art_groups": summary["logical_art"]["confirmed_groups"],
        "art_sha256": summary["logical_art"]["curated_input"]["sha256"],
        "by_category": {
            key: {"label": label, "assets": row_counts[key], "cards": card_counts[key],
                  "previews": preview_counts[key], "without_preview": card_counts[key] - preview_counts[key],
                  "existing_full_size_png": direct_counts[key], "on_demand_full_size_png": export_counts[key]}
            for key, label in CATEGORIES.items()
        },
        "all_previews": sum(card["preview"] is not None for card in cards),
        "core_catalogue_cards": sum(bool(set(card["categories"]) & CORE) for card in cards),
        "core_catalogue_previews": sum(bool(set(card["categories"]) & CORE) and bool(card["preview"]) for card in cards),
        "direct_full_masters": direct_full_masters, "static_masters": static_masters,
        "relation_counts": dict(relation_counts),
        "multi_category_cards": sum(len(card["categories"]) > 1 for card in cards),
        "single_source_cards": sum(len(card["sources"]) == 1 for card in cards),
        "source_category_assets": {key: dict(source_counts[key]) for key in SOURCES},
        "shared_np_size_thumbnails": len(size_aliases),
        "category_basis": [[category, evidence, total] for (category, evidence), total in category_basis.items()],
    }
    catalog = {"cards": cards, "metrics": metrics}
    member_index = []
    for identity, family in families.items():
        source, key = family["master"]
        for address in family["members"]:
            asset = assets[address]
            row = {field: asset[field] for field in ("source", "key", "name", "category", "category_detail", "entity")}
            row.update(group=identity, relation=family["kind"], main={"source": source, "key": key},
                       selection="main" if address == family["master"] else "version_original")
            member_index.append(row)
    member_index.sort(key=lambda row: (row["source"], row["key"]))
    install_file(output / "picture-members.jsonl", b"".join(json_bytes(row) + b"\n" for row in member_index))
    install_file(output / "catalog.js", b"window.PictureCatalogue = " + json_bytes(catalog) + b";\n")
    worklist = install_picture_interfaces(output, set(families), aliases)
    if worklist:
        metrics["portrait_worklist"] = {
            "default_view": "masters",
            "source_archive_cards": card_counts["portrait"],
            **worklist["counts"],
        }
    metrics["files"] = {name: file_sha256(output / name) for name in (
        "index.html", "catalog.js", "picture-members.jsonl", "picture-card-aliases.js", "portrait-worklist.js"
    )}
    background_index = output / "background-variants.js"
    if background_index.is_file():
        metrics["files"][background_index.name] = file_sha256(background_index)
    install_file(output / "gallery-summary.json", json_bytes(metrics) + b"\n")
    print(json.dumps({key: value for key, value in metrics.items() if key != "category_basis"},
                     ensure_ascii=False), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare-previews", action="store_true", help="Generate cached previews without changing the page")
    mode.add_argument("--compact-np-size-previews", action="store_true", help="Delete only redundant managed NP-size WebP files")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    assets, memberships, groups, summary = load_index(args.db)
    assets, memberships, groups, excluded = apply_np_product_scope(assets, memberships, groups)
    families = assembly(assets, memberships, groups)
    if args.prepare_previews:
        forced = {family["master"] for family in families.values()
                  if any(assets[address]["category"] in CORE for address in family["members"])}
        build_previews(assets, output, forced, np_size_preview_aliases(assets, families))
        return
    if args.compact_np_size_previews:
        print(json.dumps(compact_np_size_previews(assets, families, output, excluded), ensure_ascii=False))
        return
    previews = preview_receipts(output / "预览/previews.jsonl")
    with closing(read_db(args.db)) as db:
        if json.loads(db.execute("SELECT document_json FROM build_metadata WHERE name='summary'").fetchone()[0]) != summary:
            raise ValueError("Published image relationships changed during gallery generation")
    publish_pages(assets, groups, families, previews, output, summary, excluded)


if __name__ == "__main__":
    main()
