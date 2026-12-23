"""Freeze the minimal browser projection of the game-media catalog."""

import argparse
import base64
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date
from functools import lru_cache
import gzip
import html
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from urllib.parse import quote, urlencode
from urllib.request import url2pathname

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
import asset_library as catalog

VERSION = "library-navigation-r03"
GALLERY = catalog.UPSTREAM.parent / "图片总目录"
WORK_ORDERS = ROOT / "美术/工单索引.jsonl"
CATEGORIES = {
    "background": "背景", "cg": "事件 CG", "portrait": "角色立绘", "cutin": "角色切入",
    "background_component": "广告补块", "portrait_component": "表情补块", "technical_base": "技术底图",
    "ui": "系统界面", "legacy_cg_background": "历史 CG 与背景", "other": "其他素材",
    "image": "其他画面", "video": "影片", "bgm": "背景音乐", "se": "音效", "voice": "语音", "audio": "其他音频",
}
REPRESENTATIONS = {
    "proportional_master": "等比母版", "portrait_master": "立绘母版", "technical_base_master": "技术底图母版",
    "component_master": "补块母版", "viewport_crop": "选框整帧", "runtime_sprite": "立绘贴图",
    "component_texture": "补块贴图", "technical_base_texture": "底图贴图", "legacy_2x": "历史 2× 母版",
    "legacy_jpeg": "历史 JPEG", "legacy_outpaint": "历史扩图", "legacy_cutin_stage": "历史切入整帧",
    "legacy_wide_stage": "历史宽屏整帧", "generated_raw": "生成中间图", "upscale_1080p60_h264": "1080p60 H.264 超分影片",
    "godot_theora": "原片 Godot 播放版（Theora）", "psv_mpegps": "PSV 历史影片（MPEG-PS）",
    "original_payload": "原始载荷", "native_pixels": "原尺寸解码图", "native_pcm": "原音频解码",
    "original_archive": "原档案载荷", "gallery_original": "既有图录原尺寸图",
}
CATEGORY_ALIASES = {"system_ui": "ui"}
ROLE_CATEGORIES = {
    "background": "background", "cg": "cg", "portrait": "portrait", "cutin": "cutin",
}
AUDIO_ROLE_CATEGORIES = {"bgm": "bgm", "music": "bgm", "sound": "se", "se": "se", "voice": "voice"}
RELATIONS = {"selected_source": "选用原件", "art": "已核同原画", "exact": "精确内容一致",
             "component_target": "补块目标", "component_base": "依赖底图"}
ORIGINAL_REASONS = {
    "incomplete_archive_extent": "原档案范围不完整", "original_archive_member_not_found": "未找到原档案内的对应文件",
    "missing_verified_psv_pcm_contract": "PSV 音频解码依据待核", "psv_audio_decoder_flagged_corruption": "PSV 音频解码发现损坏",
    "psv_audio_decoder_rejected_stream": "PSV 音频解码失败", "decoded_pcm_does_not_match_index": "解码音频与原索引不一致",
    "invalid_bgi_audio_wrapper": "BGI 音频外层格式无效", "original_audio_has_no_verified_playable_representation": "暂无已核可播放原音频",
    "non_media_or_unhandled_control_format": "控制数据或待适配格式", "original_image_has_no_verified_native_raster": "暂无已核原尺寸解码图",
    "decoded_pixels_do_not_match_index": "解码像素与原索引不一致", "no_indexed_raw_identity": "暂无可核对的原始字节标识",
    "source_program_outside_media": "原程序文件仅保留源索引", "archive_bytes_do_not_match_index": "原档案字节与索引不一致",
    "FileNotFoundError": "原文件尚未找到",
}


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def categories(values):
    known = {CATEGORY_ALIASES.get(value, value) for value in values}
    return [value for value in CATEGORIES if value in known]


def locator_text(locator):
    if isinstance(locator, str):
        return locator
    if not isinstance(locator, dict):
        return ""
    location = locator.get("archive") or locator.get("path") or ""
    member = locator.get("member") or locator.get("entry") or ""
    return "::".join(str(value) for value in (location, member) if value)


def size(row):
    dimensions = row.get("size") or [row.get("width"), row.get("height")]
    valid = isinstance(dimensions, (list, tuple)) and len(dimensions) == 2
    return dimensions if valid and all(type(n) is int and n > 0 for n in dimensions) else None


@lru_cache(maxsize=None)
def href(path):
    if not path.is_relative_to(catalog.WORKSPACE):
        return path.as_uri()
    relative = os.path.relpath(path, HERE)
    return quote(Path(relative).as_posix(), safe="/")


@lru_cache(maxsize=None)
def physical(value):
    if not value:
        return None
    path = ROOT / value
    return path if path.is_file() else None


def read_gallery():
    gallery_source = (GALLERY / "catalog.js").read_text(encoding="utf-8-sig")
    cards = json.loads(gallery_source.removeprefix("window.PictureCatalogue = ").strip().removesuffix(";"))["cards"]
    grouped = {}
    details = {}
    # The shards already contain native paths. Reuse them without shipping the thumbnails or use tables.
    for shard in (GALLERY / "条目").glob("*.js"):
        script = shard.read_text(encoding="utf-8-sig")
        for row in json.loads(script[script.index(",") + 1:script.rindex(")")]).values():
            details[row["id"]] = row["source"], row["key"], row["category"], (row.get("preview") or {}).get("full")
    for card in cards:
        card["categories"] = ["image" if category == "other" else category for category in card["categories"]]
        for member_id in card["members"]:
            source, asset_key, category, full = details[member_id]
            if full and full.startswith("file:///"):
                full = Path(url2pathname(full.removeprefix("file://")))
            elif full:
                full = GALLERY / url2pathname(full)
            grouped[source, asset_key] = (card, "image" if category == "other" else category, full)
    return grouped


def read_origin(db, identity):
    row = db.execute("""
        SELECT a.name,a.kind,a.locator_json,a.presence,a.entity_id,e.basis,
               json_extract(a.record_json,'$.width') AS width,json_extract(a.record_json,'$.height') AS height
        FROM origin.asset a LEFT JOIN origin.entity e USING (entity_id)
        WHERE a.source=? AND a.asset_key=?
        """, identity).fetchone()
    return dict(row) if row else {}


def origin_categories(identity, origin, gallery, scopes):
    roles = scopes.get(identity, ())
    kind = origin.get("kind", "other")
    if kind == "audio":
        tokens = {token for role in roles if role for token in re.split(r"[._-]", role)}
        inherited = [category for token, category in AUDIO_ROLE_CATEGORIES.items() if token in tokens]
    else:
        inherited = [ROLE_CATEGORIES[role] for role in roles if role in ROLE_CATEGORIES]
    if identity in gallery:
        inherited.append(gallery[identity][1])
    matches = categories(inherited)
    if matches:
        return matches
    if kind == "audio":
        name = origin.get("name", "").casefold()
        locator = origin.get("locator_json", "").casefold()
        for prefix, classification in (("bgm", "bgm"), ("se", "se"), ("voice", "voice")):
            if name.startswith(prefix) or re.search(rf"[/\\\\]{prefix}([.]|[/\\\\])", locator):
                return [classification]
    return [kind] if kind in CATEGORIES else ["other"]


def read_scope(db):
    seen = defaultdict(set)
    for row in db.execute(catalog.USE_QUERY + """
        WHERE u.asset_key IS NOT NULL AND (sc.status IN ('selected','candidate') OR
            EXISTS (SELECT 1 FROM scope_use WHERE use_id=u.use_id))
        """):
        data = catalog.use_data(row, catalog.scoped(row))
        if data["product_status"] in {"selected", "candidate", "missing"}:
            seen[row["source"], row["asset_key"]].add(data["role"])
    return seen


def new_file(**overrides):
    data = {"sources": [], "categories": [], "layers": [], "status": "", "completion": "",
            "availability": "index", "binding": {}, "jobs": [], "aliases": [], "owners": [], "purposes": []}
    data.update(overrides)
    return data


def variant_identities(record):
    for alias in record.get("source_identities", []):
        if alias.get("source") and alias.get("asset_key"):
            yield (alias["source"], alias["asset_key"]), alias.get("name"), alias.get("relation")


def variant_binding(binding):
    evidence = binding.get("evidence") or {}
    mapping = (binding.get("geometry") or {}).get("texture_mapping") or {}
    sites = mapping.get("use_ids")
    if binding["runtime_binding"] == "verified" and sites:
        return {"status": "site_verified", "scope": {
            "source": binding["source"], "key": binding["asset_key"], "nativeSize": mapping.get("native_size"),
            "origin": evidence.get("original_origin"), "scene": evidence.get("scene"), "site": evidence.get("site"),
            "useIds": sites,
        }}
    detail = "Godot 导入与播放烟测" if binding.get("runtime_import_status") == "headless_resource_load_and_playback" else None
    return {"status": binding["runtime_binding"], "detail": detail}


class Projection:
    def __init__(self, db, gallery, scopes):
        self.db = db
        self.gallery = gallery
        self.scopes = scopes
        self.groups = {}
        self.origins = {}
        self.files_by_group = defaultdict(dict)

    def origin(self, identity):
        if identity not in self.origins:
            self.origins[identity] = read_origin(self.db, identity)
        return self.origins[identity]

    def group_id(self, identity):
        if identity in self.gallery:
            return ("gallery", self.gallery[identity][0]["id"])
        original = self.origin(identity)
        if original.get("entity_id"):
            return ("entity", original["entity_id"])
        return identity

    def group(self, identity, label, alternate_key=None):
        original = self.origin(identity) if all(identity) else {}
        key = self.group_id(identity) if all(identity) else alternate_key
        if key not in self.groups:
            card = self.gallery[identity][0] if identity in self.gallery else {}
            relation = card.get("kind") or ("exact" if original.get("basis") in {"raw", "raw+decoded", "decoded"} else "source")
            self.groups[key] = {
                "name": card.get("name") or original.get("name") or label, "relation": relation,
                "categories": set(card.get("categories", [])), "sources": set(), "origins": {}, "files": [],
            }
            if card:
                category = card["categories"][0]
                self.groups[key]["gallery"] = href(GALLERY / "index.html") + "?" + urlencode({
                    "category": "other" if category == "image" else category, "view": "all", "group": card["id"],
                })
        return key, self.groups[key]

    def add_origin(self, group, identity):
        original = self.origin(identity)
        if not original or identity in group["origins"]:
            return
        source, asset_key = identity
        tags = origin_categories(identity, original, self.gallery, self.scopes)
        group["origins"][identity] = {"source": source, "key": asset_key, "name": original["name"],
            "size": size(original), "categories": tags, "locator": locator_text(json.loads(original["locator_json"]))}
        group["sources"].add(source)
        group["categories"].update(tags)

    def add_file(self, key, group, item):
        group["sources"].update(item["sources"])
        group["categories"].update(item["categories"])
        # Only fold catalog records that open the same physical catalog file and have identical applicability status.
        unique = (item.get("href"), item["label"], tuple(item["layers"]), item["status"], item["completion"],
                  compact(item["binding"]), item.get("adult"), compact(item.get("visualReview")))
        if item.get("href") and unique in self.files_by_group[key]:
            existing = self.files_by_group[key][unique]
            for name in ("sources", "categories", "jobs", "aliases", "owners", "purposes"):
                existing[name] = sorted(set(existing[name] + item[name]))
            return
        if item.get("href"):
            self.files_by_group[key][unique] = item
        group["files"].append(item)

    def add_variant(self, indexed, binding_rows):
        identity = (indexed["source"], indexed["asset_key"])
        record = json.loads(indexed["record_json"])
        representation = indexed["representation"] or ""
        catalog_category = indexed["category"]
        source_reason = record.get("reason")
        if source_reason == "outside_product_scope":
            return
        index_only = source_reason == "source_program_outside_media"
        label = REPRESENTATIONS.get(representation) or representation or ("原程序索引" if index_only else "原件待补")
        path = physical(indexed["path"])
        original = self.origin(identity) if all(identity) else {}
        alias_list = list(variant_identities(record))
        source_tags = sorted({item[0][0] for item in alias_list} | ({identity[0]} if identity[0] else set()))
        alias_tags = [item.get("source_category") for item in record.get("source_identities", [])
                      if item.get("relation") in {"art", "exact"}]
        tags = categories([record.get("category"), *record.get("art_roles", []),
                          *alias_tags,
                          *(origin_categories(identity, original, self.gallery, self.scopes) if original else [])])
        if catalog_category == "original":
            layers = ["original"] if index_only else ["original", "fallback"]
        else:
            result = indexed["is_result"] or (catalog_category == "video" and
                                               representation == "upscale_1080p60_h264" and path is not None)
            layers = (["master"] if indexed["is_master"] else []) + (["result"] if result else [])
        jobs = [indexed["job_id"]] if indexed["job_id"] else []
        key, group = self.group(identity, record.get("original_name") or (path.name if path else label),
                                ("job", indexed["job_id"] or indexed["variant_id"]))
        if all(identity):
            self.add_origin(group, identity)
        for alias, _, relation in alias_list:
            if self.group_id(alias) == key and relation not in {"component_base"}:
                self.add_origin(group, alias)
        binding = binding_rows.get((*identity, record.get("sha256"))) or record
        reason = ORIGINAL_REASONS.get(source_reason, source_reason)
        if indexed["path"] and path is None:
            reason = "索引路径当前缺失"
        elif record.get("requires_format_adapter"):
            reason = "该原始载荷需要对应格式适配器"
        if record.get("media_acceptance") == "user_dimension_table_pass":
            purpose = "2026-11-27 交付 · 尺寸核验通过"
        else:
            purpose = record.get("purpose")
        item = new_file(
            label=label, sources=source_tags, categories=tags or ["other"], layers=layers or ["derivative"],
            status="" if index_only else indexed["status"], completion=indexed["completion_status"],
            availability="available" if path else "index" if index_only else "missing",
            representation=representation, binding=variant_binding(binding) if binding.get("runtime_binding") else {},
            jobs=jobs, size=size(record) or (size(original) if catalog_category == "original" else None),
            path=indexed["path"], href=href(path) if path else None, reason=reason,
            adult=(record.get("content_review") or {}).get("classification") == "adult_confirmed",
            fps=record.get("fps"), duration=record.get("duration_seconds"),
            aliases=sorted({str(alias) for alias in [*record.get("aliases", []), record.get("original_name"),
                            *(item[1] for item in alias_list)] if alias}),
            owners=[f"{source} · {asset_key}" + (f" · {RELATIONS.get(relation, relation)}" if relation else "")
                    for (source, asset_key), _, relation in alias_list]
                   or ([f"{identity[0]} · {identity[1]}"] if all(identity) else []),
            purposes=[purpose] if purpose else [],
        )
        review = record.get("visual_review") or {}
        if (path and indexed["status"] == "selected" and record.get("media_acceptance") == "user_visual_review_passed"
                and review.get("status") == "passed"):
            item["visualReview"] = {"number": review["review_number"], "source": identity[0]}
        self.add_file(key, group, item)

    def add_work_order(self, job):
        if job["selected_paths"]:
            return
        identity = job["source"], job["asset_key"]
        original = self.origin(identity)
        job_id = job["job_id"]
        key, group = self.group(identity, job_id)
        self.add_origin(group, identity)
        tag_list = categories([job["category"], *job.get("art_roles", []),
                               *origin_categories(identity, original, self.gallery, self.scopes)])
        status = "已有候选，待确认现行成果" if job["candidate_paths"] else "待补现行成果"
        source_tags = sorted({item[0][0] for item in variant_identities(job)} | {identity[0]})
        self.add_file(key, group, new_file(label=status, sources=source_tags, categories=tag_list,
            layers=(["master", "result"] if job["kind"] in {"master", "technical_base"} else ["result"]),
            availability="review" if job["candidate_paths"] else "missing", completion="pending", jobs=[job_id],
            adult=(job.get("content_review") or {}).get("classification") == "adult_confirmed",
            aliases=[job.get("batch_id") or "", *(item[1] for item in variant_identities(job) if item[1])],
            reason=f"生产台账状态 {job['previous_ledger_status']}" if job.get("previous_ledger_status") else None,
        ))

    def add_scoped_original(self, identity):
        original = self.origin(identity)
        if not original:
            return
        key, group = self.group(identity, original["name"])
        self.add_origin(group, identity)
        if any(identity[0] in item["sources"] and "original" in item["layers"] and
               f"{identity[0]} · {identity[1]}" in item["owners"] for item in group["files"]):
            return
        gallery_path = self.gallery[identity][2] if identity in self.gallery else None
        path = physical(str(gallery_path)) if gallery_path else None
        tags = origin_categories(identity, original, self.gallery, self.scopes)
        self.add_file(key, group, new_file(label="既有图录原尺寸图" if path else "已登记原件",
            representation="gallery_original" if path else "", layers=["original"],
            availability="available" if path else "missing" if original.get("presence") == "missing" else "index",
            categories=tags, sources=[identity[0]], size=size(original), aliases=[original["name"]],
            owners=[f"{identity[0]} · {identity[1]}"], path=str(path) if path else None, href=href(path) if path else None,
            reason=None if path else "暂无此原件的独立文件入口",
        ))

    def finish(self):
        for group in self.groups.values():
            group["categories"] = categories(group["categories"])
            group["sources"] = sorted(group["sources"])
            group["origins"] = sorted(group["origins"].values(), key=lambda row: (row["source"], row["key"]))
            group["files"].sort(key=file_priority)
        return sorted(self.groups.values(), key=lambda row: (file_priority(row["files"][0]), row["name"].casefold()))


def file_priority(row):
    if row["availability"] != "available":
        return (7,)
    if row["binding"].get("status") in {"verified", "site_verified"}:
        return (0,)
    if row["status"] == "selected" and ("result" in row["layers"] or "master" in row["layers"]):
        return (1, "2026-11-27 交付 · 尺寸核验通过" not in row["purposes"])
    if "fallback" in row["layers"]:
        return (2,)
    return (3, {"selected": 0, "candidate": 1, "historical": 2}.get(row["status"], 3))


def build(args):
    if args.out.parent.resolve() != HERE:
        raise ValueError("生成目录必须位于本工具目录，才能保持相对链接")
    if args.out.exists():
        raise FileExistsError(args.out)
    gallery = read_gallery()
    with closing(catalog.open_catalog(args)) as db:
        meta = {name: json.loads(value) for name, value in db.execute("SELECT name,value FROM metadata")}
        if meta["preflight"] and (not args.preflight or args.out.name == "资源检索.html"):
            raise ValueError("预检索引须显式指定 --preflight，且另用预检文件名")
        scopes = read_scope(db)
        projection = Projection(db, gallery, scopes)
        bindings = {tuple(row[:3]): json.loads(row[3]) for row in db.execute("SELECT * FROM runtime_binding")}
        for row in db.execute("SELECT * FROM variant ORDER BY variant_id"):
            projection.add_variant(row, bindings)
        if WORK_ORDERS.is_file():
            order_digest = catalog.sha256(WORK_ORDERS)
            for job in catalog.read_rows(WORK_ORDERS):
                projection.add_work_order(job)
            if catalog.sha256(WORK_ORDERS) != order_digest:
                raise ValueError("构建期间美术工单索引改变")
        elif not args.preflight:
            raise FileNotFoundError(WORK_ORDERS)
        originals = set(scopes)
        originals.update(identity for group in projection.groups.values() for identity in group["origins"])
        for identity in sorted(originals):
            projection.add_scoped_original(identity)
        groups = projection.finish()
    script = (HERE / "目录.js").read_text(encoding="utf-8")
    template = (HERE / "目录模板.html").read_text(encoding="utf-8")
    version = VERSION + "（预检）" if meta["preflight"] else VERSION
    reviewed_jobs = {job for group in groups for file in group["files"] if file.get("visualReview")
                     for job in file["jobs"]}
    data = {"version": version, "catalog": args.catalog.name, "date": args.date, "categories": CATEGORIES,
            "reviewedJobs": len(reviewed_jobs), "groups": groups}
    packed = base64.b64encode(gzip.compress(compact(data).encode("utf-8"), compresslevel=9, mtime=0)).decode("ascii")
    output = template.replace("@@GALLERY@@", html.escape(href(GALLERY / "index.html"), quote=True))
    output = output.replace("@@SCRIPT@@", script).replace("@@PAYLOAD@@", packed)
    with tempfile.TemporaryDirectory(prefix=".目录生成-", dir=HERE) as scratch:
        staged = Path(scratch) / args.out.name
        with staged.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(output)
        catalog.no_overwrite(staged, args.out.resolve())
    totals = Counter(file["availability"] for group in groups for file in group["files"])
    layers = Counter(layer for group in groups for file in group["files"] if file["availability"] == "available"
                     for layer in file["layers"])
    print(compact({"version": VERSION, "groups": len(groups), "visual_reviewed_jobs": len(reviewed_jobs),
                   "availability": totals, "available_layers": layers,
                   "bytes": args.out.stat().st_size, "catalog_sha256": catalog.sha256(args.catalog),
                   "output_sha256": catalog.sha256(args.out)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=catalog.CATALOG)
    parser.add_argument("--upstream", type=Path, default=catalog.UPSTREAM)
    parser.add_argument("--out", type=Path, default=HERE / "资源检索.html")
    parser.add_argument("--date", default=date.today().isoformat())
    parser.add_argument("--preflight", action="store_true")
    build(parser.parse_args())
