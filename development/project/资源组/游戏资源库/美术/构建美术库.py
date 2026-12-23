"""Collect delivered artwork and preserve each original-use identity."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import errno
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3

from PIL import Image


ROOT = Path(__file__).resolve().parent
RESOURCE = ROOT.parents[1]
PROJECT = RESOURCE.parent
WORKSPACE = PROJECT.parents[1]
PLAN = RESOURCE / "美术统一/1080p超分试制_20261125"
PRODUCTION = RESOURCE / "美术统一/1080p批量超分"
EQUAL = PRODUCTION / "等比超分"
CROP = EQUAL / "裁剪"
CATALOG = WORKSPACE / "工具/五源素材索引/asset-index.sqlite3"
SCHEMA = "five-source-game-art/1"
RELEASE = "2026112701/art-r03"
PREVIOUS_RELEASE = "2026112701/art-r02"
REVIEW_DECISIONS = ROOT / "立绘补块采用.jsonl"
APPROVED_PORTRAIT_METHODS = {"source_faithful": 26, "retry_registered": 2, "production_registered": 1}
PORTRAIT_RECEIPTS = EQUAL / "立绘/receipts.jsonl"
DELIVERY_SIZE = {
    (800, 600): (1920, 1440, 544),
    (967, 725): (1934, 1450, 344),
    (1280, 720): (1920, 1080, 58),
    (960, 544): (1920, 1088, 31),
    (800, 1200): (1600, 2400, 23),
    (1200, 600): (1920, 960, 13),
    (1440, 544): (1935, 731, 3),
    (967, 1451): (1934, 2902, 2),
    (798, 600): (1995, 1500, 1),
    (800, 900): (1600, 1800, 1),
    (960, 540): (1920, 1080, 1),
    (1452, 720): (1936, 960, 1),
}
STATUS = {"selected": "现行", "candidate": "候选", "historical": "历史"}
LABEL = {
    "cg": "事件CG", "background": "背景", "portrait": "立绘",
    "cutin": "切入", "background_component": "广告补块", "portrait_component": "表情补块",
    "technical_base": "技术底图", "system_ui": "系统UI", "legacy_cg_background": "CG与背景",
}
KNOWN_GEOMETRY = (
    "native_canvas", "native_anchor", "source_stage_reference", "stage_size",
    "relative_scale", "candidate_stage_box", "candidate_work_size", "stage_position",
    "actual_scene_transform_proof_pending", "actual_stage_binding_pending",
    "native_rect", "native_patch_rect", "native_origin_shift", "native_target_canvas",
    "stage_rect", "stage_rect_coordinate_space", "stage_box_float",
    "candidate_1920x1080_stage_rect", "runtime_rect", "runtime_rect_space",
    "runtime_replace_mode", "runtime_base_sha256", "base_output_sha256",
    "base_job_id", "source_context_key", "source_to_master_scale", "alpha_policy",
    "source_size", "source_box", "master_box", "stage_box", "target_canvas",
    "mode", "master_sha256", "framing_sha256",
)
SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
MASTER_REPRESENTATIONS = {"proportional_master", "portrait_master", "technical_base_master", "component_master"}


def compact(row):
    return json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def show(path):
    path = Path(path).absolute()
    return path.relative_to(WORKSPACE).as_posix() if path.is_relative_to(WORKSPACE) else str(path)


def pick(row, fields):
    return {key: row[key] for key in fields if key in row}


def geom(row):
    return pick(row, KNOWN_GEOMETRY)


def workspace_file(value):
    path = (WORKSPACE / value).resolve(strict=True)
    if not path.is_relative_to(WORKSPACE) or not path.is_file():
        raise ValueError(f"expected workspace media file: {value}")
    return path


def identity(row, relation):
    if not row:
        return None
    fields = pick(row, ("source", "name", "native_canvas", "original_anchor", "rgba_sha256",
                        "original_locator", "original_bytes_sha256", "source_category"))
    return {**fields, "asset_key": row.get("key"), "relation": relation}


def image_spec(path, previous=None):
    data = path.read_bytes()
    digest = sha(data)
    signatures = {"sha256": digest, "bytes": len(data), "md5": hashlib.md5(data).hexdigest()}
    if previous and previous["origin_sha256"] == digest:
        return {**pick(previous, ("width", "height", "mode", "format", "pixel_spec",
                                  "rgba_sha256", "alpha_range")), **signatures}
    with Image.open(io.BytesIO(data)) as im:
        if getattr(im, "n_frames", 1) != 1:
            raise ValueError(f"expected a static image: {path}")
        info = pick(im.info, ("gamma", "chromaticity", "srgb", "dpi", "transparency"))
        for key in ("icc_profile", "exif"):
            if key in im.info:
                info[key] = sha(im.info[key])
        for key, value in info.items():
            if isinstance(value, bytes):
                info[key] = {"sha256": sha(value)}
        rgba = im.convert("RGBA")
        return {"width": im.width, "height": im.height, "mode": im.mode, "format": im.format,
                "pixel_spec": info, "rgba_sha256": sha(rgba.tobytes()),
                "alpha_range": list(rgba.getchannel("A").getextrema()),
                **signatures}


class Collection:
    def __init__(self, previous=()):
        self.jobs = {}
        self.asset_keys = set()
        self.inputs = {}
        self.items = []
        self.item_keys = set()
        self.issues = []
        self.latest = set()
        self.ledger = {}
        self.equal_portraits = {}
        self.previous_pixels = {r["origin_path"]: r for r in previous}
        self.previous_wides = {r["origin_path"]: r for r in previous if r["representation"] == "legacy_outpaint"}
        self.excluded_retry_raw = set()

    def pin(self, path, data):
        name = show(path)
        digest = sha(data)
        if name in self.inputs and self.inputs[name] != digest:
            raise ValueError(f"input changed while reading: {name}")
        self.inputs[name] = digest

    def read(self, path):
        data = path.read_bytes()
        self.pin(path, data)
        return data.decode("utf-8-sig")

    def json(self, path):
        return json.loads(self.read(path))

    def jsonl(self, path):
        return [(number, json.loads(line)) for number, line in
                enumerate(self.read(path).splitlines(), 1) if line.strip()]

    def tsv(self, path):
        return csv.DictReader(io.StringIO(self.read(path)), delimiter="\t")

    def jobs_from_plan(self):
        frozen = self.json(PLAN / "覆盖与试制摘要.json")
        for name, expected in frozen["output_sha256"].items():
            self.read(PLAN / name)
            if self.inputs[show(PLAN / name)] != expected:
                raise ValueError(f"frozen work list fingerprint changed: {name}")
        uri = CATALOG.as_uri() + "?mode=ro"
        with sqlite3.connect(uri, uri=True) as db:
            self.asset_keys = set(db.execute("SELECT source,asset_key FROM asset"))
        for filename, kind in (("原画排单.jsonl", "master"), ("组件排单.jsonl", "component"),
                               ("原技术基图.jsonl", "technical_base")):
            file = PLAN / filename
            for line, row in self.jsonl(file):
                job_id = row.get("job_id") or row["technical_base_id"]
                if job_id in self.jobs:
                    raise ValueError(f"duplicate work order: {job_id}")
                if kind == "component":
                    identities = [identity(row["target"], "component_target"),
                                  identity(row["base"], "component_base")]
                    category = "background_component" if job_id.startswith("BG-") else "portrait_component"
                else:
                    identities = [identity(row["source"], "selected_source")]
                    main = (row["source"]["source"], row["source"]["key"])
                    identities.extend(identity(member, member["relation"])
                                      for member in row.get("source_members", [])
                                      if (member["source"], member["key"]) != main)
                    category = row.get("queue_kind", "technical_base")
                for source in identities:
                    if (source["source"], source["asset_key"]) not in self.asset_keys:
                        raise ValueError(f"unknown formal asset identity: {job_id} {source}")
                self.jobs[job_id] = {
                    "job_id": job_id, "kind": kind, "category": category,
                    "art_roles": row.get("art_roles", []), "batch_id": row.get("batch_id"),
                    "source": identities[0]["source"], "asset_key": identities[0]["asset_key"],
                    "source_identities": identities, "geometry": row.get("geometry"),
                    "source_context_key": row.get("source_context_key"),
                    "component_routes": row.get("component_routes"), "source_patch": row.get("source_patch"),
                    "background_original_recipe": row.get("background_original_recipe"),
                    "depends_on_master_job": row.get("depends_on_master_job"),
                    "technical_base_id": row.get("technical_base_id"),
                    "evidence": {"path": show(file), "line": line},
                    "selected_paths": [], "candidate_paths": [], "historical_paths": [],
                    "content_review": None,
                }
        if Counter(job["kind"] for job in self.jobs.values()) != {
            "master": 1505, "component": 868, "technical_base": 9,
        }:
            raise ValueError("unexpected frozen work order count")

    def load_content_reviews(self):
        path = EQUAL / "未能超分原图/旧事件盘点.jsonl"
        for line, row in self.jsonl(path):
            label = row["content_class"]
            level = ("adult_confirmed" if label == "画面可确认 H" else
                     "ordinary_confirmed" if label == "普通画面" else "unclassified")
            self.jobs[row["job_id"]]["content_review"] = {
                "classification": level, "prior_review_label": label,
                "evidence": {"path": show(path), "line": line},
            }

    def load_equal_portraits(self):
        self.equal_portraits = {row["job_id"]: (line, row) for line, row in self.jsonl(PORTRAIT_RECEIPTS)}

    def portrait_placement(self, job_id, rec, geometry):
        line, receipt = self.equal_portraits[job_id]
        equal = receipt["geometry"]
        actual_base = rec.get("composition_base_output") or rec.get("base_output") or rec.get("technical_base_output")
        actual_sha = rec.get("composition_base_output_sha256") or rec["base_output_sha256"]
        if (receipt["master_sha256"] != rec["output_sha256"]
                or Path(equal["runtime_base_path"]) != Path(actual_base)
                or equal["runtime_base_sha256"] != actual_sha
                or equal["runtime_rect"] != rec["stage_rect"]
                or equal["runtime_rect_space"] != rec["stage_rect_coordinate_space"]):
            raise ValueError(f"unproven portrait placement contract for {job_id}")
        geometry.update(pick(equal, ("runtime_replace_mode", "runtime_base_sha256", "runtime_rect",
                                     "runtime_rect_space", "base_job_id")))
        source = {"path": show(PORTRAIT_RECEIPTS), "line": line}
        placement = {"placement_receipt": source, "actual_base_path": actual_base,
                     "worklist_base_path": rec.get("base_output") or rec.get("technical_base_output"),
                     "worklist_base_sha256": rec["base_output_sha256"]}
        if rec.get("composition_base_output"):
            base_job_id = geometry["base_job_id"]
            base = self.jobs[base_job_id]
            composite = equal["runtime_composite_verification"]
            geometry["base_output_sha256"] = actual_sha
            self.add(actual_base, "selected", "portrait", "runtime_reprojected_base",
                     source, job_id=base_job_id,
                     geometry={"native_canvas": base["source_identities"][0]["native_canvas"],
                               "runtime_rect_space": equal["runtime_rect_space"]},
                     integrity={"sha256": actual_sha, "format": "PNG", "mode": "RGBA",
                                "size": composite["stage_size"]},
                     label="既有重投影底图", acceptance="pinned_component_placement_base")
            known = image_spec(Path(composite["path"]))
            if known["sha256"] != composite["sha256"]:
                raise ValueError(f"historical composition evidence differs from its fingerprint: {job_id}")
            placement["composite_rgba_sha256"] = known["rgba_sha256"]
        return placement

    def add(self, origin, status, category, representation, evidence, *, job_id=None,
            geometry=None, integrity=None, aliases=(), identities=None, label=None,
            acceptance=None, number=None, context=None):
        origin = Path(origin)
        if not origin.is_file():
            self.issues.append({"reason": "recorded_media_missing", "job_id": job_id,
                                "path": show(origin), "representation": representation,
                                "evidence": evidence})
            return
        if origin.suffix.lower() not in SUFFIXES:
            raise ValueError(f"unexpected image format: {origin}")
        job = self.jobs.get(job_id, {})
        geometry = geometry or {}
        item_key = (origin, status, category, representation, job_id)
        if item_key in self.item_keys:
            return
        self.item_keys.add(item_key)
        identities = identities if identities is not None else job.get("source_identities", [])
        source = identities[0] if identities else {}
        parent = STATUS[status], LABEL[category], label or representation
        filename = origin.name
        # Job-specific names keep same-name source aliases addressable on Windows.
        if job_id and job_id not in origin.stem and label != "2026-11-27-1022":
            filename = f"{origin.stem}__{job_id}{origin.suffix.lower()}"
        self.items.append({
            "_origin": origin, "_integrity": integrity or {},
            "_context": [category, representation, context if context is not None else geom(geometry)],
            "_parent": parent, "_filename": filename,
            "job_id": job_id, "source": source.get("source"), "asset_key": source.get("asset_key"),
            "source_identities": identities, "art_roles": job.get("art_roles", []),
            "aliases": list(dict.fromkeys(x for x in
                        (origin.name, origin.stem, job_id, number, *aliases, *(s.get("name") for s in identities)) if x)),
            "status": status, "category": category, "representation": representation,
            "runtime_binding": "pending", "geometry": geometry, "origin_path": show(origin),
            "evidence": evidence, "media_acceptance": acceptance,
            "content_review": job.get("content_review"),
        })

    def latest_full_frames(self):
        windows_path = CROP / "窗口清单.jsonl"
        windows = {row["job_id"]: (n, row) for n, row in self.jsonl(windows_path)}
        if len(windows) != 1022:
            raise ValueError("expected the complete 1,022-job viewport plan")
        observed = Counter()
        files = sorted((PROJECT / "素材超分").glob("*.png"))
        for path in files:
            match = re.fullmatch(r"(.+)__((?:cg|background)-[a-f0-9]{16})_(\d+)\.png", path.name)
            if not match:
                raise ValueError(f"unexpected current delivery name: {path.name}")
            name, job_id, revision = match.groups()
            line, window = windows[job_id]
            job = self.jobs[job_id]
            source = job["source_identities"][0]
            if (job_id in self.latest or Path(source["name"]).stem != name
                    or window["source_key"] != job["asset_key"]):
                raise ValueError(f"mismatched current delivery identity: {path.name}")
            native = tuple(source["native_canvas"])
            if tuple(window["source_size"]) != native:
                raise ValueError(f"mismatched viewport original dimensions: {job_id}")
            w, h, _ = DELIVERY_SIZE[native]
            observed[native] += 1
            self.latest.add(job_id)
            job["crop_plan"] = window
            geometry = {"native_canvas": list(native), "target_canvas": [w, h],
                        "source_to_output_scale_xy": [w / native[0], h / native[1]], "crop_plan": window}
            self.add(path, "selected", job["category"], "proportional_master",
                     {"path": show(windows_path), "line": line, "filename_revision": revision},
                     job_id=job_id, geometry=geometry, integrity={"size": [w, h], "format": "PNG"},
                     label="2026-11-27-1022", acceptance="user_dimension_table_pass",
                     context={"native_canvas": native, "target_canvas": [w, h],
                              "crop_box": window["source_box"], "crop_mode": window["mode"],
                              "stage_box": window["stage_box"]})
        if self.latest != set(windows) or observed != {key: size[2] for key, size in DELIVERY_SIZE.items()}:
            raise ValueError(f"current delivery completeness differs from dimension table: {observed}")

    def crop_media(self):
        crop_plan = CROP / "广告补块坐标.jsonl"
        for line, row in self.jsonl(crop_plan):
            self.jobs[row["job_id"]]["crop_plan"] = {**row, "evidence": {"path": show(crop_plan), "line": line}}
        for file in (CROP / "成品回执.jsonl", CROP / "切入全屏成品回执.jsonl",
                     *sorted((CROP / "历史裁片").rglob("原回执.jsonl"))):
            for line, row in self.jsonl(file):
                job_id = row["job_id"]
                job = self.jobs[job_id]
                history = "history_path" in row
                self.add(row["history_path"] if history else row["output_path"],
                         "historical" if history else "selected", job["category"], "viewport_crop",
                         {"path": show(file), "line": line}, job_id=job_id, geometry=geom(row),
                         integrity={"sha256": row["output_sha256"], "size": row["output_size"]},
                         label=file.parent.name if history else "有效选框",
                         acceptance="archived_crop" if history else "viewport_receipt")

    def equal_media(self):
        for lane in ("背景", "立绘", "切入", "事件甲", "事件乙"):
            path = EQUAL / lane / "receipts.jsonl"
            for line, row in self.jsonl(path):
                job_id = row["job_id"]
                job = self.jobs[job_id]
                category = job["category"]
                evidence = {"path": show(path), "line": line}
                geometry = {**geom(row.get("geometry") or {}), **geom(row)}
                if category.endswith("_component"):
                    if lane == "背景":
                        geometry.update({"base_job_id": row.get("base_job"),
                                         "runtime_rect": row.get("stage_rect"),
                                         "runtime_rect_space": "registered_prior_viewport"})
                        self.add(row["texture_path"], "candidate", category, "component_texture", evidence,
                                 job_id=job_id, geometry=geometry, number=row.get("number"),
                                 integrity={"sha256": row.get("texture_sha256"), "size": row.get("texture_size"),
                                            "mode": "RGBA", "format": "PNG"},
                                 label="等比广告纹理", acceptance="prior_viewport_texture_base_not_pinned")
                        original = row.get("calibration_before_texture") or {}
                        if original.get("path"):
                            self.add(original["path"], "historical", category, "component_master", evidence,
                                     job_id=job_id, geometry=geometry, number=row.get("number"),
                                     integrity=pick(original, ("sha256", "size")), label="配准前母版")
                    else:
                        details = row.get("geometry") or {}
                        archive = row.get("archived_independent_candidate")
                        if archive and archive.get("master_path"):
                            self.add(archive["master_path"], "historical", category, "component_master", evidence,
                                     job_id=job_id, geometry=geometry,
                                     integrity={"sha256": archive["master_sha256"], "size": archive["master_size"]},
                                     label="曾独立超分", acceptance="archived_independent_component_master",
                                     context={"source_patch_sha256": (job["source_patch"] or {}).get("sha256"),
                                              "native_rect": geometry.get("native_rect"),
                                              "runtime_rect_space": geometry.get("runtime_rect_space")})
                        previous = self.ledger[job_id]
                        same_accepted = (previous["status"] == "ready" and
                                         (previous.get("output_check") or {}).get("sha256") == row["master_sha256"])
                        self.add(row["master_path"], "selected" if same_accepted else "candidate",
                                 category, "component_texture", evidence,
                                 job_id=job_id, geometry=geometry,
                                 integrity={"sha256": row.get("master_sha256"), "size": row.get("master_size"),
                                            "mode": "RGBA", "format": "PNG"},
                                 label="等比立绘纹理", acceptance=row.get("delivery_policy"))
                        job["equal_texture_evidence"] = {
                            "record": evidence, "geometry": geometry,
                            "base_path": details.get("runtime_base_path"),
                            "base_master_path": details.get("runtime_base_master_path"),
                            "runtime_composite_verification": details.get("runtime_composite_verification"),
                        }
                    continue
                if job_id in self.latest:
                    status, representation = "historical", "proportional_master"
                elif category in {"portrait", "technical_base"}:
                    status, representation = "selected", (
                        "portrait_master" if category == "portrait" else "technical_base_master")
                else:
                    status, representation = "candidate", "proportional_master"
                self.add(row["master_path"], status, category, representation, evidence,
                         job_id=job_id, geometry=geometry,
                         integrity={"sha256": row.get("master_sha256"), "size": row.get("master_size"),
                                    "format": "PNG"},
                         label="等比母版", acceptance="registration_receipt")
                details = row.get("geometry") or {}
                if category == "technical_base" and details.get("runtime_texture_path"):
                    self.add(details["runtime_texture_path"], "selected", category, "technical_base_texture",
                             evidence, job_id=job_id, geometry=geometry,
                             integrity={"sha256": details.get("runtime_texture_sha256")},
                             label="已登记底图贴图", acceptance="registration_receipt")

    def production_media(self):
        file = PRODUCTION / "ledger/index.json"
        ledger = self.json(file)["jobs"]
        self.ledger = ledger
        if set(ledger) != {cid for cid, job in self.jobs.items() if job["kind"] != "technical_base"}:
            raise ValueError("production ledger work order set differs from frozen plan")
        for job_id, row in ledger.items():
            job = self.jobs[job_id]
            category = job["category"]
            job["previous_ledger_status"] = row["status"]
            rec = row.get("receipt") or {}
            check = row.get("output_check") or {}
            evidence = {"path": show(file), "job_id": job_id, "receipt_refs": row.get("receipt_refs", [])}
            geometry = {**geom(rec.get("geometry") or {}), **geom(rec)}
            geometry.setdefault("native_canvas", job["source_identities"][0].get("native_canvas"))
            if job["kind"] == "component":
                geometry["base_job_id"] = job["depends_on_master_job"] or job["technical_base_id"]
                component_evidence = {
                    "record": evidence, "geometry": geometry, "base_path": rec.get("base_output"),
                    "technical_base_path": rec.get("technical_base_output"),
                }
                if category == "portrait_component" and row["status"] == "ready":
                    placement = self.portrait_placement(job_id, rec, geometry)
                    component_evidence.update(placement)
                    evidence.update(placement)
                job["production_component_evidence"] = component_evidence
            output = rec.get("output")
            if output and Path(output).suffix.lower() in SUFFIXES:
                representation = {
                    "portrait": "runtime_sprite", "cutin": "legacy_cutin_stage",
                    "cg": "legacy_wide_stage", "background": "legacy_wide_stage",
                    "portrait_component": "component_texture", "background_component": "component_texture",
                }[category]
                status = "candidate"
                if row["status"] == "ready":
                    status = "selected" if category in ("portrait", "portrait_component") else "historical"
                if Path(output).is_file() or row["status"] == "ready":
                    self.add(output, status, category, representation, evidence,
                             job_id=job_id, geometry=geometry,
                             integrity={"sha256": rec.get("output_sha256"), "size": check.get("canvas"),
                                        "mode": check.get("mode"), "format": check.get("format")},
                             label="台账贴图或成品", acceptance="production_ledger_" + row["status"])
            for field, spec_field in (("native_candidate", "native_candidate_spec"),
                                      ("raw_imagegen_output", "raw_output_spec"),
                                      ("raw_output", "raw_output_spec")):
                path = rec.get(field)
                if path and Path(path).is_file():
                    spec = rec.get(spec_field) or {}
                    self.add(path, "candidate", category, "generated_raw", evidence,
                             job_id=job_id, geometry=geometry, integrity=pick(spec, ("sha256", "size", "mode")),
                             label="台账原生候选", acceptance="native_candidate")

    def cutin_candidates(self):
        file = EQUAL / "切入/旧整屏门槛_尝试.jsonl"
        for line, row in self.jsonl(file):
            for attempt in row.get("attempts", []):
                path = attempt.get("raw_path")
                if path and Path(path).is_file():
                    self.add(path, "candidate", "cutin", "generated_raw",
                             {"path": show(file), "line": line, "generation": attempt["generation"]},
                             job_id=row["job_id"], geometry={"native_canvas": row["source_size"]},
                             integrity={"size": attempt.get("raw_size")}, label="等比中间返图",
                             acceptance="cutin_geometry_pending")

    def supplemental_media(self):
        directory = EQUAL / "立绘/运行贴图修复"
        file = directory / "修复回执.jsonl"
        for line, row in self.jsonl(file):
            if row.get("status") != "ready":
                continue
            path = Path(row["output"])
            if not path.is_file():
                # The old journal records the intended subdirectory before the files were gathered.
                path = directory / path.name
            if not path.is_file():
                matches = sorted(directory.glob(f"*{row['job_id']}*.png"))
                if len(matches) == 1:
                    path = matches[0]
            if path.is_file():
                self.add(path, "candidate", "portrait_component", "component_texture",
                         {"path": show(file), "line": line}, job_id=row["job_id"], geometry=geom(row),
                         integrity={"sha256": row.get("output_sha256")},
                         label="修复候选", acceptance="repair_receipt_visual_or_geometry_pending")

    def reviewed_portrait_components(self):
        records = self.jsonl(REVIEW_DECISIONS)
        if (len(records) != 29
                or {row["review_number"] for _, row in records} != {f"{n:02d}" for n in range(1, 30)}
                or len({row["job_id"] for _, row in records}) != 29
                or Counter(row["selection_method"] for _, row in records) != APPROVED_PORTRAIT_METHODS):
            raise ValueError("user adoption table does not match the complete reviewed set")
        by_job = defaultdict(list)
        for item in self.items:
            if item["job_id"]:
                by_job[item["job_id"]].append(item)
        pending_jobs = {
            job_id for job_id, items in by_job.items()
            if self.jobs[job_id]["category"] == "portrait_component"
            and not any(item["status"] == "selected" for item in items)
            and any(item["status"] == "candidate" for item in items)
        }
        if pending_jobs != {row["job_id"] for _, row in records}:
            raise ValueError("adoption records do not cover exactly the previous portrait-component candidates")
        self.excluded_retry_raw = {row["excluded_retry_raw_sha256"] for _, row in records
                                   if row.get("excluded_retry_raw_sha256")}
        if len(self.excluded_retry_raw) != 3:
            raise ValueError("expected three explicitly identified review raw images")
        for line, review in records:
            job_id = review["job_id"]
            job = self.jobs[job_id]
            if (review["status"] != "passed"
                    or (review["source"], review["asset_key"]) != (job["source"], job["asset_key"])):
                raise ValueError(f"adopted target differs from the exact original: {job_id}")
            texture = review["texture"]
            base = review["base"]
            composite = review["composite"]
            placement = review["placement"]
            texture_path = workspace_file(texture["origin_path"])
            base_path = workspace_file(base["origin_path"])
            composite_path = workspace_file(composite["origin_path"])
            matching = [item for item in by_job[job_id] if item["status"] == "candidate"
                        and item["representation"] == "component_texture"
                        and item["_origin"] == texture_path and item["_integrity"].get("sha256") == texture["sha256"]]
            actual_base_job = job["depends_on_master_job"] or job["technical_base_id"]
            anchor = [item for item in by_job[actual_base_job] if item["status"] == "selected"
                      and item["_origin"] == base_path and item["_integrity"].get("sha256") == base["sha256"]]
            if len(matching) != 1 or len(anchor) != 1:
                raise ValueError(f"exact candidate and existing placement base required: {job_id}")
            geometry = dict(matching[0]["geometry"])
            receipt_rect = geometry.get("runtime_rect") or geometry.get("stage_rect")
            rect_space = geometry.get("runtime_rect_space") or geometry.get("stage_rect_coordinate_space")
            rect = placement["rect"]
            if (rect != receipt_rect or rect_space != placement["coordinate_space"]
                    or placement["mode"] != "replace_rgba_without_alpha_blend"):
                raise ValueError(f"accepted placement differs from registered texture: {job_id}")
            for evidence, path in ((texture, texture_path), (base, base_path), (composite, composite_path)):
                if file_sha(path) != evidence["sha256"]:
                    raise ValueError(f"reviewed media changed: {path}")
            left, top, right, bottom = rect
            with Image.open(texture_path) as patch, Image.open(base_path) as original, Image.open(composite_path) as proof:
                if (patch.mode != "RGBA" or patch.size != tuple(texture["size"])
                        or patch.size != (right - left, bottom - top)
                        or original.size != tuple(base["size"]) or proof.size != tuple(composite["size"])
                        or not (0 <= left < right <= original.width and 0 <= top < bottom <= original.height)):
                    raise ValueError(f"invalid reviewed rectangle: {job_id}")
                if sha(patch.tobytes()) != texture["rgba_sha256"]:
                    raise ValueError(f"reviewed texture RGBA changed: {job_id}")
                replayed = original.convert("RGBA")
                replayed.paste(patch, (left, top))
                reference = proof.convert("RGBA")
                if (replayed.size != reference.size or replayed.tobytes() != reference.tobytes()
                        or sha(reference.tobytes()) != composite["rgba_sha256"]):
                    raise ValueError(f"reviewed composition is not reproducible: {job_id}")
            geometry.update(runtime_rect=rect, runtime_rect_space=rect_space,
                            runtime_replace_mode=placement["mode"], base_job_id=actual_base_job,
                            runtime_base_sha256=base["sha256"], base_output_sha256=base["sha256"])
            evidence = {"path": show(REVIEW_DECISIONS), "line": line, "approved_review": review.get("evidence")}
            self.add(texture_path, "selected", "portrait_component", "component_texture", evidence,
                     job_id=job_id, geometry=geometry, label="用户目视采用",
                     integrity={"sha256": texture["sha256"], "size": texture["size"],
                                "format": "PNG", "mode": "RGBA"},
                     acceptance="user_visual_review_passed")
            self.items[-1]["visual_review"] = review
            job["visual_review"] = review

    def legacy_media(self):
        legacy = RESOURCE / "美术统一"
        master = RESOURCE / "美术统一_超分"
        delivery = RESOURCE / "美术统一_交付"
        wide = RESOURCE / "美术统一_交付_16比9"
        named = {(row["类别"], row["统一名"]): row for row in self.tsv(legacy / "交付清单.tsv")}
        references = defaultdict(list)
        base = PRODUCTION / "lanes/background-prior-deliveries"
        for filename in ("verified-prior-widescreen.jsonl", "verified-sources-2x.jsonl"):
            for line, row in self.jsonl(base / filename):
                for field in ("historic_wide", "legacy_16_9_source", "legacy_2x_source"):
                    if isinstance(row.get(field), str):
                        references[Path(row[field])].append(row["job_id"])
        categories = {"立绘": "portrait", "CG背景": "legacy_cg_background", "系统UI": "system_ui"}

        def details(row):
            old = named[(row["类别"], row["统一名"])]
            source = {"source": old["选中源"].upper(), "asset_key": None,
                      "name": old["选中原名"], "relation": "legacy_selected_name"}
            category = categories[row["类别"]]
            if category == "legacy_cg_background":
                category = {"CG": "cg", "背景": "background"}.get(old["判读类别"], category)
                if old["统一名"].lower().startswith("cin"):
                    category = "cutin"
            context = pick(old, ("尺寸(w,h)", "内容bbox(w,h)", "分片角色", "判读类别", "图片化日文"))
            return category, source, context

        def provenance(old_source, job_id, old_original, selection_name):
            if not job_id:
                return [old_source]
            identities = self.jobs[job_id]["source_identities"]
            selected = identities[0]
            if old_source["source"] == selected["source"]:
                return identities
            # The historical selection table gives the source, and decoded RGBA disambiguates archives.
            expected = image_spec(old_original)["rgba_sha256"]
            proof = show(old_original)
            with sqlite3.connect(CATALOG.as_uri() + "?mode=ro", uri=True) as db:
                hits = db.execute("SELECT asset_key,name,record_json FROM asset "
                                  "WHERE source=? AND LOWER(name)=?",
                                  (old_source["source"], selected["name"].lower()))
                matches = [(key, name, details) for key, name, blob in hits
                           if (details := json.loads(blob)).get("visual_sha256") == expected]
            historical = dict(old_source, legacy_selected_name=selection_name, legacy_png=proof,
                              rgba_sha256=expected)
            if len(matches) == 1:
                key, name, details = matches[0]
                historical.update(asset_key=key, name=name, relation="legacy_selected_exact_rgba",
                                  native_canvas=[details["width"], details["height"]])
            return [historical, {**selected, "relation": "associated_current_job_source"}]

        def add_old(path, row, representation, file, line, md5, label):
            category, source, context = details(row)
            known_jobs = list(dict.fromkeys(references[path]))
            job_id = known_jobs[0] if len(known_jobs) == 1 else None
            identities = provenance(source, job_id, legacy / row["类别"] / row["统一名"], source["name"])
            self.add(path, "historical", category, representation, {"path": show(file), "line": line},
                     job_id=job_id, aliases=(row["统一名"], source["name"]), identities=identities,
                     geometry={"legacy_spec": context, "associated_job_ids": known_jobs},
                     integrity={"md5": md5}, label=label, context=context,
                     acceptance="previous_delivery")

        file = master / "超分清单.tsv"
        for line, row in enumerate(self.tsv(file), 2):
            origin = master / row["类别"] / row["统一名"]
            add_old(origin.resolve(), row, "legacy_2x", file, line, row["输出md5"], "2026-09-19-2x")
        file = delivery / "交付清单.tsv"
        for line, row in enumerate(self.tsv(file), 2):
            origin = delivery / row["交付相对路径"]
            # Untranscoded PNG has the same representation as the upstream 2× mother image.
            representation = "legacy_2x" if row["是否转码"] == "否" else "legacy_jpeg"
            add_old(origin.resolve(), row, representation, file, line, row["交付md5"], "2026-10-01-取件层")
        file = wide / "交付清单.tsv"
        for line, row in enumerate(self.tsv(file), 2):
            origin = (RESOURCE / row["新件路径"]).resolve()
            known_jobs = list(dict.fromkeys(references[origin]))
            job_id = known_jobs[0] if len(known_jobs) == 1 else None
            name = Path(row["原件交付层路径"]).with_suffix(".png").name
            legacy_row = named.get(("CG背景", name))
            identities = None
            if legacy_row:
                _, source, _ = details(legacy_row)
                identities = provenance(source, job_id, legacy / "CG背景" / name, source["name"])
            md5_prefix = row["md5"].lower()
            if not re.fullmatch("[a-f0-9]{16}", md5_prefix):
                raise ValueError(f"unexpected historical widescreen digest format in row {line}")
            self.add(origin, "historical", "background", "legacy_outpaint",
                     {"path": show(file), "line": line, "md5_prefix": md5_prefix},
                     job_id=job_id, number=row["编号"], identities=identities,
                     geometry={"target_canvas": [1920, 1080], "associated_job_ids": known_jobs},
                     integrity={"md5_prefix": md5_prefix, "size": [1920, 1080]},
                     label="2026-10-03-定稿扩图", acceptance="previous_user_visual_approval")

    def inspect(self, threads):
        paths = {}
        for item in self.items:
            path = item["_origin"]
            stat = path.stat()
            key = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns)
            paths.setdefault(key, path)
            item["_source_stat"] = key
        with ThreadPoolExecutor(max_workers=threads) as pool:
            specs = dict(zip(paths, pool.map(
                lambda path: image_spec(path, self.previous_pixels.get(show(path))), paths.values())))
        for item in self.items:
            path = item["_origin"]
            spec = specs[item["_source_stat"]]
            for field, expected in item["_integrity"].items():
                if field == "size":
                    actual = [spec["width"], spec["height"]]
                elif field == "md5_prefix":
                    actual = spec["md5"][:len(expected)]
                else:
                    actual = spec[field]
                if expected is not None and expected != actual:
                    error = {"reason": "receipt_spec_mismatch", "field": field, "expected": expected,
                             "actual": actual, "job_id": item["job_id"], "path": show(path),
                             "evidence": item["evidence"]}
                    if item["media_acceptance"] == "user_dimension_table_pass":
                        raise ValueError(error)
                    self.issues.append(error)
                    item["status"] = "candidate"
                    item["_parent"] = (STATUS["candidate"], *item["_parent"][1:])
                    item["media_acceptance"] = "receipt_spec_mismatch"
            item["_spec"] = spec
        if any(spec["sha256"] in self.excluded_retry_raw for spec in specs.values()):
            raise ValueError("a specifically omitted retry raw is referenced by media collection")

    def install(self):
        canonical = {}
        used = set()
        media = []
        storage = Counter()
        for item in self.items:
            parent = ROOT.joinpath(*item["_parent"])
            dest = parent / item["_filename"]
            if dest.as_posix().casefold() in used:
                token = sha(item["origin_path"].encode())[:12]
                dest = parent / f"{dest.stem}__{token}{dest.suffix}"
            relative = dest.relative_to(ROOT).as_posix()
            if relative.casefold() in used:
                raise ValueError(f"colliding library destination: {relative}")
            used.add(relative.casefold())
            parent.mkdir(parents=True, exist_ok=True)
            spec = item["_spec"]
            dedupe = sha(compact([item["_context"], pick(spec, (
                "width", "height", "mode", "format", "pixel_spec", "rgba_sha256",
            ))]).encode("utf-8"))
            prior = canonical.get(dedupe)
            selection = prior["destination"] if prior else item["_origin"]
            output_sha = prior["sha256"] if prior else spec["sha256"]
            if not prior:
                stat = selection.stat()
                if (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns) != item["_source_stat"]:
                    raise ValueError(f"source changed while collecting: {selection}")
            old = self.previous_wides.get(item["origin_path"])
            if (item["representation"] == "legacy_outpaint" and old and old["path"] != relative
                    and old["status"] == "candidate" and item["status"] == "historical"):
                former_path = ROOT / old["path"]
                if (not former_path.resolve().is_relative_to(ROOT) or dest.exists()
                        or old["sha256"] != output_sha or not os.path.samefile(former_path, selection)):
                    raise ValueError(f"cannot relocate old library reference: {former_path}")
                former_path.rename(dest)
            if dest.is_file():
                if not os.path.samefile(dest, selection) and file_sha(dest) != output_sha:
                    raise ValueError(f"existing artifact differs from frozen version: {dest}")
                if prior and not os.path.samefile(dest, selection):
                    raise ValueError(f"duplicate destination has a different file record: {dest}")
                if not prior and not os.path.samefile(dest, selection):
                    storage["copied_source_bytes"] += dest.stat().st_size
                if prior:
                    storage["within_library_hardlinks"] += 1
            else:
                try:
                    os.link(selection, dest)
                except OSError as exc:
                    if prior or not (exc.errno == errno.EXDEV or getattr(exc, "winerror", None) == 17):
                        raise
                    shutil.copyfile(selection, dest)
                    if file_sha(dest) != output_sha:
                        raise ValueError(f"cross-volume source changed during copy: {selection}")
                    storage["copied_source_bytes"] += dest.stat().st_size
                if prior:
                    storage["within_library_hardlinks"] += 1
            canonical.setdefault(dedupe, {"destination": dest, "sha256": output_sha})
            record = {key: val for key, val in item.items() if not key.startswith("_")}
            record.update({**spec, "origin_sha256": spec["sha256"], "origin_bytes": spec["bytes"],
                           "path": relative, "sha256": output_sha, "bytes": dest.stat().st_size,
                           "canonical_path": canonical[dedupe]["destination"].relative_to(ROOT).as_posix(),
                           "dedupe_sha256": dedupe})
            rep = record["representation"]
            status = record["status"]
            if rep == "generated_raw":
                stage = "intermediate"
            elif rep in MASTER_REPRESENTATIONS or rep == "legacy_2x":
                stage = "upscale_master"
            elif status == "historical":
                stage = "historical_derivative"
            else:
                stage = "runtime_derivative"
            record["processing_stage"] = stage
            record["completion_status"] = {"selected": "completed", "candidate": "pending",
                                           "historical": "archived"}[status]
            record["is_upscale_result"] = status in {"selected", "historical"} and stage != "intermediate"
            geometry = record["geometry"]
            record["derived_from"] = []
            if rep == "viewport_crop" and geometry.get("master_sha256"):
                record["derived_from"].append({"kind": "crop_master", "job_id": record["job_id"],
                                               "sha256": geometry["master_sha256"]})
            base_sha = geometry.get("runtime_base_sha256") or geometry.get("base_output_sha256")
            if (rep == "component_texture" and
                    (geometry.get("base_job_id") or base_sha)):
                record["derived_from"].append({"kind": "placement_base", "job_id": geometry.get("base_job_id"),
                                               "sha256": base_sha})
            record.pop("md5")
            media.append(record)
            if record["job_id"]:
                self.jobs[record["job_id"]][record["status"] + "_paths"].append(relative)
        by_origin_sha = defaultdict(list)
        for row in media:
            by_origin_sha[row["origin_sha256"]].append(row)
        file_records = {}
        for row in media:
            for derived in row["derived_from"]:
                derived["paths"] = [
                    anchor["path"] for anchor in by_origin_sha[derived["sha256"]]
                    if derived["job_id"] is None or derived["job_id"] == anchor["job_id"]
                ]
                derived["binding_status"] = "verified_file" if derived["paths"] else "external_or_unresolved"
            physical = (ROOT / row["path"]).stat()
            file_records[(physical.st_dev, physical.st_ino)] = physical.st_size
        storage.update({"logical_files": len(media), "unique_file_records": len(file_records),
                        "logical_bytes": sum(row["bytes"] for row in media),
                        "unique_file_record_bytes": sum(file_records.values()),
                        "exact_context_groups": len(canonical)})
        return media, dict(storage)


def write_index(name, rows):
    content = "".join(compact(row) + "\n" for row in rows).encode("utf-8")
    path = ROOT / name
    if path.is_file() and path.read_bytes() == content:
        return
    temporary = path.with_suffix(".pending")
    temporary.write_bytes(content)
    os.replace(temporary, path)


def published_predecessor():
    path = ROOT / "摘要.json"
    if not path.is_file():
        return []
    report = json.loads(path.read_text(encoding="utf-8"))
    if report["release"] != PREVIOUS_RELEASE:
        return []
    for name, expected in report["manifest_sha256"].items():
        if file_sha(ROOT / name) != expected:
            raise ValueError(f"predecessor manifest differs from its published fingerprint: {name}")
    snapshot = ROOT / "版本" / PREVIOUS_RELEASE.rsplit("/", 1)[-1]
    snapshot.mkdir(parents=True, exist_ok=True)
    for name in ("摘要.json", "自测回执-art-r02.json", *report["manifest_sha256"]):
        if not (snapshot / name).exists():
            os.link(ROOT / name, snapshot / name)
    with (ROOT / "索引.jsonl").open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def build(threads):
    c = Collection(published_predecessor())
    c.jobs_from_plan()
    c.load_content_reviews()
    c.latest_full_frames()
    c.crop_media()
    c.load_equal_portraits()
    c.production_media()
    c.equal_media()
    c.cutin_candidates()
    c.supplemental_media()
    c.reviewed_portrait_components()
    c.legacy_media()
    print(f"Reading {len(c.items)} media records, using {threads} worker(s).", flush=True)
    c.inspect(threads)
    print("Installing indexed media.", flush=True)
    media, storage = c.install()
    counts = defaultdict(Counter)
    for row in media:
        counts[row["status"]][row["category"]] += 1
    write_index("索引.jsonl", media)
    write_index("工单索引.jsonl", c.jobs.values())
    write_index("来源异常.jsonl", c.issues)
    report = {
        "schema": SCHEMA, "release": RELEASE, "work_orders": len(c.jobs),
        "latest_cg_background_masters": 1022,
        "latest_dimension_table": [
            {"source": source, "output": new[:2], "count": new[2]} for source, new in DELIVERY_SIZE.items()
        ],
        "status_category_counts": counts,
        "representation_counts": Counter(row["representation"] for row in media),
        "user_approved_portrait_components": Counter(
            row["visual_review"]["selection_method"] for row in media if row.get("visual_review")),
        "inputs_sha256": c.inputs, "formal_asset_index_sha256": file_sha(CATALOG),
        "issues": Counter(row["reason"] for row in c.issues),
        "storage": storage,
        "manifest_sha256": {name: file_sha(ROOT / name) for name in
                            ("索引.jsonl", "工单索引.jsonl", "来源异常.jsonl", REVIEW_DECISIONS.name)},
    }
    write_index("摘要.json", [report])
    print(json.dumps(pick(report, ("release", "status_category_counts", "issues", "storage")),
                     ensure_ascii=False), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()
    build(args.threads)
