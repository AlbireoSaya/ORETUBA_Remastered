"""Collect native PNGs and reconcile evidence from the proportional upscale lanes."""

from argparse import ArgumentParser
from collections import Counter, defaultdict
from contextlib import ExitStack, closing
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
from urllib.request import url2pathname
import json
import os
import sys
from zipfile import BadZipFile, ZipFile

from PIL import Image


HERE = Path(__file__).resolve().parent
PRODUCTION = HERE.parents[1]
PROJECT = PRODUCTION.parents[2]
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(PRODUCTION))
sys.path.insert(0, str(PROJECT / "编程组/统一素材索引"))

from build_picture_gallery import DEFAULT_OUTPUT, verified_local_png
from build_portrait_expressions import DEFAULT_DB, OriginalReader, original_db_asset, read_db
from production_index import digest, jsonl, load_worklist, tidy, write_json, write_rows, TRIAL
from size_prompt import target_size


LANE_ROLES = {
    "背景": "background", "事件甲": "cg", "事件乙": "cg",
    "立绘": "portrait", "切入": "cutin",
}
LEGACY = PRODUCTION / "本地超分交接"
AUDIT = LEGACY / "全角色事件CG盘点/全覆盖及原场索引.jsonl"
HANDOFF = LEGACY / "待超分原图_画面可确认H"
PATCH_ROOT = DEFAULT_OUTPUT
PRESCREEN_DISPOSITIONS = {
    "human_prescreen_unsubmitted", "human_adult_or_sexualized_prescreen_unsubmitted",
    "human_content_scope_hold_unsubmitted", "not_submitted_source_review",
    "not_submitted_content_scope", "not_submitted_dependency",
}


def read_records(path, anomalies):
    if not path.is_file():
        return
    for number, line in enumerate(path.read_bytes().split(b"\n"), 1):
        if not line.strip():
            continue
        where = {"file": str(path), "line": number, "line_sha256": sha256(line).hexdigest()}
        try:
            record = json.loads(line.decode("utf-8-sig"))
            if not isinstance(record, dict):
                raise ValueError("JSON 行应为对象")
        except (ValueError, UnicodeError) as exc:
            anomalies.append({"issue": "invalid_jsonl_record", "evidence": where, "detail": str(exc)})
            continue
        yield record, where


def native_size(job):
    if job["kind"] != "component":
        return job["source"]["native_canvas"]
    left, top, right, bottom = job["geometry"]["native_rect"]
    return [right - left, bottom - top]


def worklist():
    _, revisions, jobs, order = load_worklist(TRIAL)
    technical_file = TRIAL / "原技术基图.jsonl"
    for row in jsonl(technical_file):
        key = row["technical_base_id"]
        if key in jobs:
            raise ValueError(f"工单 ID 冲突 {key}")
        jobs[key] = dict(row, job_id=key, kind="technical_base", art_roles=["portrait"])
        order.append(key)
    return revisions, jobs, order


def work_rows(jobs, order):
    for job_id in order:
        job = jobs[job_id]
        source = job["source"]
        yield {
            "job_id": job_id, "queue_kind": job.get("queue_kind", job["art_roles"][0]),
            "kind": job["kind"], "art_roles": job["art_roles"],
            "batch_id": job.get("batch_id"), "source": source, "source_size": native_size(job),
            "source_members": job.get("source_members", []), "source_patch": job.get("source_patch"),
            "native_rect": job.get("geometry", {}).get("native_rect"),
            "depends_on_master_job": job.get("depends_on_master_job"),
            "technical_base_id": job.get("technical_base_id"),
            "component_routes": job.get("component_routes"),
        }


def source_map(jobs, order):
    mapping = defaultdict(list)
    for job_id in order:
        job = jobs[job_id]
        source = job["source"]
        for member in job.get("source_members", []):
            address = member["source"], member["key"]
            if address != (source["source"], source["key"]):
                mapping[address].append({"job_id": job_id, "job_kind": job["kind"], "role": "member",
                                         "name": member["name"], "relation": member["relation"]})
        role = {"master": "selected_original", "component": "patch_target",
                "technical_base": "technical_base"}[job["kind"]]
        mapping[source["source"], source["key"]].append(
            {"job_id": job_id, "job_kind": job["kind"], "role": role, "name": source["name"]})
        if job["kind"] == "component":
            base = job["base"]
            mapping[base["source"], base["key"]].append(
                {"job_id": job_id, "job_kind": job["kind"], "role": "patch_base", "name": base["name"]})
    return [{"source": source, "source_key": key, "uses": uses}
            for (source, key), uses in sorted(mapping.items())]


def source_agrees(claim, source):
    return isinstance(claim, dict) and all(
        claim.get(key, source[key]) == source[key] for key in ("source", "key", "rgba_sha256")
    )


def evidence_record(kind, where, record, reason=None, **details):
    return {"kind": kind, "evidence": where, "reason": reason if reason is not None else record.get("reason"),
            **details}


def audit_legacy(jobs, anomalies):
    audit = {}
    events = defaultdict(list)
    candidates = defaultdict(list)
    archives = defaultdict(list)
    for row, where in read_records(AUDIT, anomalies):
        job = jobs.get(row.get("id"))
        if not job or not source_agrees({"source": row.get("source"), "key": row.get("source_key"),
                                        "rgba_sha256": row.get("rgba")}, job["source"]):
            anomalies.append({"issue": "legacy_audit_source_mismatch", "evidence": where})
            continue
        audit[row["id"]] = {"job_id": row["id"], "content_class": row.get("class"),
                            "disposition": row.get("disposition"), "reason": row.get("reason"),
                            "generation_record": row.get("生成记录"), "scenes": row.get("calls", []),
                            "old_output": row.get("output"), "evidence": where}
    for row, where in read_records(HANDOFF / "索引.jsonl", anomalies):
        jid = row.get("ticket_id")
        if jid not in audit or not source_agrees({"source": row.get("source"), "key": row.get("source_key"),
                                                 "rgba_sha256": row.get("rgba_sha256")}, jobs[jid]["source"]):
            anomalies.append({"issue": "legacy_handoff_source_mismatch", "job_id": jid, "evidence": where})
            continue
        if [row.get("width"), row.get("height")] != native_size(jobs[jid]):
            anomalies.append({"issue": "legacy_handoff_canvas_mismatch", "job_id": jid, "evidence": where})
            continue
        name = row.get("file")
        if not isinstance(name, str) or Path(name).name != name:
            anomalies.append({"issue": "legacy_handoff_invalid_name", "job_id": jid, "evidence": where})
            continue
        candidates[jid].append((HANDOFF / name, None, where))
        archives[jid].append((HANDOFF.with_suffix(".zip"), name, None))
        disposition = row.get("disposition")
        kind = "legacy_prescreen_or_hold" if disposition in PRESCREEN_DISPOSITIONS else "legacy_handoff"
        events[jid].append(evidence_record(kind, where, row, disposition=disposition,
                                           content_class=audit[jid]["content_class"]))
    archive_members = defaultdict(list)
    for bundle in sorted(LEGACY.glob("事件CG_本地超分交接_*.zip"), reverse=True):
        try:
            with ZipFile(bundle) as archive:
                for member in archive.namelist():
                    if member.startswith("图片/") and "__" in Path(member).name:
                        jid = Path(member).name.split("__", 1)[0]
                        archive_members[jid].append((bundle, member))
        except (OSError, BadZipFile) as exc:
            anomalies.append({"issue": "legacy_refusal_zip_invalid", "path": str(bundle), "detail": str(exc)})
    for file in sorted((PRODUCTION / "lanes").glob("*/explicit-tool-refusals.jsonl")):
        for row, where in read_records(file, anomalies):
            jid = row.get("job_id")
            if row.get("kind") != "explicit_tool_refusal" or row.get("attempted") is not True \
                    or row.get("received_generated_file") is not False:
                anomalies.append({"issue": "legacy_incomplete_refusal_evidence", "job_id": jid, "evidence": where})
                continue
            source = jobs.get(jid, {}).get("source")
            if not source or not source_agrees(row.get("source"), source) \
                    or row.get("formal_source_rgba_sha256") != source["rgba_sha256"] \
                    or row.get("native_canvas") != native_size(jobs[jid]):
                anomalies.append({"issue": "legacy_refusal_source_mismatch", "job_id": jid, "evidence": where})
                continue
            original_receipt = Path(row["tool_receipt"])
            intact = original_receipt.is_file() and digest(original_receipt) == row["tool_receipt_sha256"]
            if not intact:
                anomalies.append({"issue": "legacy_raw_receipt_missing_or_changed", "job_id": jid,
                                  "evidence": where, "path": str(original_receipt)})
            events[jid].append(evidence_record(
                "historical_refusal" if intact else "historical_refusal_needs_verification", where, row,
                row.get("tool_error_verbatim"), tool=row.get("tool"), original_receipt=str(original_receipt),
                original_receipt_sha256=row.get("tool_receipt_sha256"),
                moderation_categories=row.get("tool_moderation_categories"),
                moderation_stage=row.get("tool_moderation_stage")))
            candidates[jid].insert(0, (Path(row["native_png"]), row["native_png_sha256"], where))
            archives[jid].extend((bundle, member, row["native_png_sha256"])
                                 for bundle, member in archive_members[jid])
    for lane in ("portrait-face-001-003", "portrait-face-longrun"):
        file = PRODUCTION / "lanes" / lane / "receipts.jsonl"
        for row, where in read_records(file, anomalies):
            error = row.get("tool_receipt")
            if not isinstance(error, str) or "moderation_blocked" not in error \
                    or row.get("generation_attempted") is not True:
                continue
            jid = row.get("job_id")
            if jid not in jobs or jobs[jid]["kind"] != "component" or not source_agrees(
                    row.get("source"), jobs[jid]["source"]):
                anomalies.append({"issue": "legacy_patch_refusal_source_mismatch", "job_id": jid, "evidence": where})
                continue
            events[jid].append(evidence_record("historical_refusal", where, row, error, tool=row.get("tool")))
    prior = PRODUCTION / "lanes/cg-ordinary-resume/other-attempt-decisions.jsonl"
    for row, where in read_records(prior, anomalies):
        jid = row["job_id"]
        if jid not in jobs:
            anomalies.append({"issue": "unknown_legacy_decision_job", "job_id": jid, "evidence": where})
            continue
        events[jid].append(evidence_record(
            "legacy_other_decision", where, row, disposition=row.get("kind"),
            resolved_before_current_round=row.get("resolved_before_current_resume"),
            original_receipt=row.get("tool_receipt") or row.get("production_receipt"),
            original_receipt_line=row.get("production_receipt_line"),
            original_receipt_sha256=row.get("tool_receipt_sha256") or row.get("production_receipt_sha256"),
            later_successful_tool_receipt=row.get("later_successful_tool_receipt"),
            later_successful_tool_receipt_sha256=row.get("later_successful_tool_receipt_sha256")))
    return audit, events, candidates, archives


def path_value(value, record_path):
    if not isinstance(value, str) or not value.strip():
        return None
    path = Path(value)
    return path if path.is_absolute() else record_path.parent / path


def record_attempted(row):
    values = [row[key] for key in ("attempted", "generation_attempted") if key in row]
    if not values or any(type(value) is not bool for value in values) or len(set(values)) != 1:
        return None
    return values[0]


def component_success(job, row, receipt_path):
    geometry = row.get("geometry") or {}
    if not isinstance(geometry, dict):
        raise ValueError("补块几何记录应为对象")
    rect = (row.get("texture_rect") or geometry.get("runtime_rect") or
            row.get("stage_rect") or row.get("base_master_patch_rect"))
    if not isinstance(rect, list) or len(rect) != 4 or any(type(value) is not int for value in rect):
        raise ValueError("补块需要实际贴图的整数矩形")
    left, top, right, bottom = rect
    if not 0 <= left < right or not 0 <= top < bottom:
        raise ValueError("补块贴图矩形无效")
    size = [right - left, bottom - top]
    if row.get("texture_size") is not None and row["texture_size"] != size:
        raise ValueError("补块回执贴图尺寸与矩形不符")
    base_job = (row.get("base_job_id") or row.get("base_job") or
                geometry.get("base_job_id") or geometry.get("technical_base_id"))
    expected_base = job.get("depends_on_master_job") or job.get("technical_base_id")
    if not base_job or base_job != expected_base:
        raise ValueError("补块贴图底图与冻结工单不符")
    base_size = row.get("base_master_size") or geometry.get("runtime_base_size")
    if base_size is not None:
        if not isinstance(base_size, list) or len(base_size) != 2 or any(type(v) is not int for v in base_size):
            raise ValueError("底图尺寸记录应为宽高整数")
        if right > base_size[0] or bottom > base_size[1]:
            raise ValueError("补块矩形超出底图尺寸")
    path_value_text = row.get("texture_path") or geometry.get("runtime_texture_path")
    use_master_as_texture = not path_value_text
    path = path_value(path_value_text or row.get("master_path"), receipt_path)
    if path is None or not path.resolve().is_relative_to(PRODUCTION.resolve()):
        raise ValueError("补块需要工作目录内的实际 RGBA 贴图")
    with Image.open(path) as image:
        if image.format != "PNG" or image.mode != "RGBA" or list(image.size) != size:
            raise ValueError(f"补块贴图须为 {size[0]}×{size[1]} RGBA PNG，实测 {image.size} {image.mode}")
        image.verify()
    fingerprint = digest(path)
    expected_sha = row.get("texture_sha256") or geometry.get("runtime_texture_sha256")
    if use_master_as_texture and expected_sha is None:
        expected_sha = row.get("master_sha256")
    if expected_sha and expected_sha != fingerprint:
        raise ValueError("补块贴图文件指纹与回执不符")
    return {"texture_path": str(path.resolve()), "texture_rect": rect, "texture_size": size,
            "texture_sha256": fingerprint, "base_job_id": base_job}


def cutin_layer_success(job, row, receipt_path, alpha_range):
    geometry = row.get("geometry")
    if not isinstance(geometry, dict):
        raise ValueError("切入的原作显示绑定待核")
    role = geometry.get("display_role")
    if not isinstance(role, str) or role not in {"fullscreen", "layer", "multi"}:
        raise ValueError("切入的原作显示角色待核")
    bindings = geometry.get("bindings")
    inputs = {entry["key"].casefold() for entry in job.get("source_members", [])}
    inputs.add(job["source"]["key"].casefold())
    if not isinstance(bindings, list) or not bindings or any(
            not isinstance(binding, dict) or not isinstance(binding.get("source_key"), str)
            or binding["source_key"].casefold() not in inputs or not binding.get("binding_id")
            for binding in bindings):
        raise ValueError("切入缺少可对回冻结来源的原作显示绑定")
    if role == "fullscreen":
        return None
    size = geometry.get("texture_size")
    if not isinstance(size, list) or len(size) != 2 or any(type(value) is not int or value < 1 for value in size):
        raise ValueError("切入局部纹理需要实际贴图宽高")
    path = path_value(row.get("texture_path") or row.get("master_path"), receipt_path)
    if path is None or not path.resolve().is_relative_to(receipt_path.parent.resolve()):
        raise ValueError("切入需要组目录内的实际纹理")
    with Image.open(path) as image:
        if image.format != "PNG" or list(image.size) != size:
            raise ValueError(f"切入纹理须读回为 {size[0]}×{size[1]} PNG，实测 {image.size}")
        if alpha_range != [255, 255] and image.mode != "RGBA":
            raise ValueError("带透明或透明属性待核的切入纹理需要 RGBA")
        image.verify()
    fingerprint = digest(path)
    expected_sha = row.get("texture_sha256")
    if expected_sha is None and not row.get("texture_path"):
        expected_sha = row.get("master_sha256")
    if expected_sha and expected_sha != fingerprint:
        raise ValueError("切入纹理指纹与回执不符")
    return {"texture_path": str(path.resolve()), "texture_size": size, "texture_sha256": fingerprint,
            "display_role": role, "bindings": bindings}


def success_receipt(job, row, receipt_path, originals):
    source_size = native_size(job)
    if row.get("source_size") != source_size:
        raise ValueError(f"回执原尺寸有误，正式应为 {source_size}")
    claimed_source = path_value(row.get("source_path"), receipt_path)
    claimed_rgba = row.get("source_rgba_sha256")
    claimed_png = row.get("source_png_sha256")
    expected_rgba = job["source"]["rgba_sha256"] if job["kind"] != "component" else None
    expected_png = job.get("source_patch", {}).get("sha256")
    if expected_rgba and claimed_rgba is not None and claimed_rgba != expected_rgba:
        raise ValueError("回执原图 RGBA 与冻结来源不符")
    if expected_png and claimed_png is not None and claimed_png != expected_png:
        raise ValueError("回执原图 PNG 与冻结补块不符")
    actual_source = {}
    if claimed_source and claimed_source.is_file():
        actual_source = originals.verify(job["job_id"], claimed_source.read_bytes(), claimed_png)
        if claimed_rgba and actual_source["rgba_sha256"] != claimed_rgba:
            raise ValueError("回执原图 RGBA 与原图读回不符")
    elif claimed_source and not ((expected_rgba and claimed_rgba == expected_rgba) or
                                 (expected_png and claimed_png == expected_png)):
        raise ValueError("原图来源文件不可读且没有可核验的指纹")
    if job["kind"] == "component":
        return component_success(job, row, receipt_path)
    if job.get("queue_kind") == "cutin":
        alpha_range = actual_source.get("alpha_range") or job["source"].get("alpha_range")
        layer = cutin_layer_success(job, row, receipt_path, alpha_range)
        if layer is not None:
            return layer
    path = path_value(row.get("master_path"), receipt_path)
    if path is None or not path.resolve().is_relative_to(receipt_path.parent.resolve()):
        raise ValueError("母版必须位于该组等比超分目录")
    with Image.open(path) as image:
        if image.format != "PNG" or list(image.size) != row.get("master_size"):
            raise ValueError("母版 PNG 格式或读回尺寸与回执不符")
        width, height = image.size
        image.verify()
    expected_size = target_size(*source_size)
    if (width, height) != expected_size:
        raise ValueError(f"母版读回 {width}×{height}，正式应为 {expected_size[0]}×{expected_size[1]}")
    fingerprint = digest(path)
    for key in ("master_sha256", "output_sha256"):
        if row.get(key) is not None and row[key] != fingerprint:
            raise ValueError(f"母版 {key} 与文件不符")
    return {"master_path": str(path.resolve()), "master_size": [width, height], "master_sha256": fingerprint}


def current_evidence(scale, jobs, events, candidates, anomalies, originals):
    successes = defaultdict(list)
    sprite_error_receipts = {}
    for raw_path in sorted((scale / "立绘/新返图").glob("*.jsonl")):
        for row, where in read_records(raw_path, anomalies):
            jid, source, error = row.get("job_id"), row.get("source_path"), row.get("error")
            if all(isinstance(value, str) and value for value in (jid, source, error)):
                sprite_error_receipts[jid, source, error] = where
    cutin_size_codes = {"native_size_below_floor_shared_tool_limit", "native_size_stalled_on_second_pass"}
    for lane, role in LANE_ROLES.items():
        evidence_files = ["failures.jsonl", "receipts.jsonl"]
        if lane == "切入":
            evidence_files.append("旧整屏门槛_尝试.jsonl")
        if lane == "立绘":
            evidence_files.append("审阅/补块重试前_失败回执.jsonl")
        for file_name in evidence_files:
            path = scale / lane / file_name
            records = read_records(path, anomalies)
            if file_name == "receipts.jsonl":
                latest = {}
                for row, where in records:
                    jid = row.get("job_id")
                    key = jid if isinstance(jid, str) else where["line"]
                    latest[key] = row, where
                records = latest.values()
            for row, where in records:
                jid = row.get("job_id")
                job = jobs.get(jid) if isinstance(jid, str) else None
                if not job or role not in job["art_roles"]:
                    anomalies.append({"issue": "unknown_or_wrong_lane_job", "job_id": jid, "evidence": where})
                    continue
                if "source" in row and isinstance(row["source"], dict) and not source_agrees(row["source"], job["source"]):
                    anomalies.append({"issue": "receipt_source_address_mismatch", "job_id": jid, "evidence": where})
                    continue
                if file_name == "receipts.jsonl":
                    try:
                        success = success_receipt(job, row, path, originals)
                    except (OSError, ValueError, Image.DecompressionBombError) as exc:
                        if role == "cutin":
                            events[jid].append(evidence_record("current_cutin_size_pending", where, row, str(exc),
                                                               lane=lane, classification="cutin_receipt_pending"))
                        anomalies.append({"issue": "success_receipt_rejected", "job_id": jid,
                                          "evidence": where, "detail": str(exc)})
                        continue
                    successes[jid].append({"lane": lane, "evidence": where, **success})
                    continue
                attempted = record_attempted(row)
                reason = row.get("reason")
                original_path = path_value(row.get("source_path"), path)
                if not isinstance(reason, str) or not reason.strip():
                    attempted = None
                classification = row.get("classification") or row.get("reason_code") or row.get("kind") or row.get("status")
                prior_status = row.get("prior_status")
                prior_record = row.get("prior_record")
                receipt_evidence = row.get("evidence") or row.get("tool_receipt")
                if not classification and prior_record:
                    classification = prior_status
                historical = next((event for event in events[jid] if event["kind"] == "historical_refusal"
                                   and event["reason"] == reason), None)
                if lane == "立绘" and original_path and isinstance(reason, str):
                    raw = sprite_error_receipts.get((jid, row["source_path"], reason))
                    if raw and attempted is not False:
                        attempted = True
                        receipt_evidence = raw
                        if not classification and "moderation_blocked" in reason:
                            classification = "explicit_tool_refusal"
                kind = {True: "current_failure", False: "current_unattempted", None: "current_unconfirmed"}[attempted]
                if attempted is False and isinstance(classification, str) and (
                        classification in PRESCREEN_DISPOSITIONS or classification == "manual_prescreen"):
                    kind = "current_prescreen_or_hold"
                if lane == "切入" and isinstance(classification, str) and classification in cutin_size_codes:
                    kind = "current_cutin_size_pending"
                if historical or (prior_record and prior_status == "explicit_tool_refusal" and not receipt_evidence):
                    kind = "current_legacy_reference"
                    if attempted is True:
                        anomalies.append({"issue": "current_failure_has_only_legacy_evidence", "job_id": jid,
                                          "evidence": where, "prior_record": prior_record})
                    attempted = False
                    if historical:
                        classification = "explicit_tool_refusal"
                        receipt_evidence = historical["evidence"]
                events[jid].append(evidence_record(
                    kind, where, row, lane=lane, attempted=attempted, tool=row.get("tool"),
                    classification=classification,
                    claimed_source_path=str(original_path) if original_path else None,
                    receipt_evidence=receipt_evidence, prior_record=prior_record, attempt_history=row.get("attempts"),
                    raw_path=row.get("raw_path"), raw_size=row.get("raw_size")))
                if attempted is None:
                    anomalies.append({"issue": "failure_attempt_or_reason_unconfirmed", "job_id": jid,
                                      "evidence": where})
                if attempted is True and original_path is None:
                    anomalies.append({"issue": "attempted_failure_without_source_path", "job_id": jid,
                                      "evidence": where})
                if original_path is not None:
                    candidates[jid].insert(0, (original_path, row.get("source_png_sha256"), where))
    return successes


class Originals:
    def __init__(self, jobs, stack):
        self.jobs = jobs
        self.stack = stack
        self.assets = {}
        self.reader = None

    def official_asset(self, jid):
        if self.reader is None:
            db = self.stack.enter_context(closing(read_db(DEFAULT_DB)))
            self.db = db
            self.reader = OriginalReader(self.stack, self.assets, None)
        if jid not in self.assets:
            expected = self.jobs[jid]["source"]
            asset = original_db_asset(self.db, (expected["source"], expected["key"]))
            record = asset["original"]
            if record.get("visual_sha256") != expected["rgba_sha256"] or \
                    record.get("raw_sha256") != expected["original_bytes_sha256"] or \
                    [record.get("width"), record.get("height")] != expected["native_canvas"]:
                raise ValueError("当前原作索引与冻结来源不一致")
            self.assets[jid] = asset
        return self.assets[jid]

    def verify(self, jid, data, expected_png=None):
        job = self.jobs[jid]
        png = sha256(data).hexdigest()
        if expected_png and png != expected_png:
            raise ValueError("PNG 文件 SHA256 不符")
        if job["kind"] == "component" and png != job["source_patch"]["sha256"]:
            raise ValueError("PNG 字节与冻结原尺寸补块不符")
        with Image.open(BytesIO(data)) as image:
            if image.format != "PNG" or list(image.size) != native_size(job):
                raise ValueError("PNG 格式或原尺寸不符")
            size = list(image.size)
            rgba_image = image.convert("RGBA")
            rgba = sha256(rgba_image.tobytes()).hexdigest()
            alpha_range = list(rgba_image.getchannel("A").getextrema())
        if job["kind"] != "component" and rgba != job["source"]["rgba_sha256"]:
            raise ValueError("PNG 原画 RGBA 像素指纹不符")
        return {"png_sha256": png, "rgba_sha256": rgba, "size": size, "alpha_range": alpha_range}

    def read(self, jid, choices, archives, anomalies):
        job = self.jobs[jid]
        for path, expected, evidence in choices:
            try:
                data = path.read_bytes()
                meta = self.verify(jid, data, expected)
                return data, meta, {"method": "verified_existing_original_png", "path": str(path.resolve())}
            except (OSError, ValueError) as exc:
                anomalies.append({"issue": "original_candidate_rejected", "job_id": jid,
                                  "path": str(path), "detail": str(exc), "evidence": evidence})
        if job["kind"] == "component":
            patch = job["source_patch"]
            path = PATCH_ROOT / patch["relative_path"]
            data = path.read_bytes()
            return data, self.verify(jid, data, patch["sha256"]), {
                "method": "frozen_native_component_png", "path": str(path)}
        for path, member, expected in archives:
            if not path.is_file():
                continue
            try:
                with ZipFile(path) as bundle:
                    data = bundle.read(member)
                return data, self.verify(jid, data, expected), {
                    "method": "verified_legacy_handoff_zip_png", "path": str(path), "member": member}
            except (OSError, BadZipFile, KeyError, ValueError) as exc:
                anomalies.append({"issue": "original_zip_candidate_rejected", "job_id": jid,
                                  "path": str(path), "member": member, "detail": str(exc)})
        asset = self.official_asset(jid)
        picture, existing = verified_local_png(asset, self.reader.candidates)
        if picture is not None and existing:
            path = Path(url2pathname(urlsplit(existing).path))
            data = path.read_bytes()
            return data, self.verify(jid, data), {"method": "indexed_verified_local_png", "path": str(path)}
        picture, provenance = self.reader.get(jid)
        buffer = BytesIO()
        picture.save(buffer, format="PNG")
        data = buffer.getvalue()
        return data, self.verify(jid, data), {
            "method": provenance, "original_locator": job["source"]["original_locator"]}


def materialize(out, meta, data, write):
    width, height = meta["size"]
    name = f"{width}x{height}-{meta['rgba_sha256']}"
    # A frozen patch is an addressable exact input even if encoded differently elsewhere.
    if meta.get("frozen_patch_sha256"):
        name += "-" + meta["frozen_patch_sha256"]
    path = out / "原图" / (name + ".png")
    if path.is_file():
        old_data = path.read_bytes()
        with Image.open(BytesIO(old_data)) as image:
            if image.format != "PNG" or list(image.size) != meta["size"] \
                    or sha256(image.convert("RGBA").tobytes()).hexdigest() != meta["rgba_sha256"]:
                raise ValueError(f"现有归集 PNG 与名称指纹不符 {path}")
        old_hash = sha256(old_data).hexdigest()
        if meta.get("frozen_patch_sha256") and old_hash != meta["frozen_patch_sha256"]:
            raise ValueError(f"现有补块字节指纹不符 {path}")
        return {"path": str(path.relative_to(out)), **meta, "png_sha256": old_hash}
    if write:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, prefix="native-", suffix=".tmp", delete=False) as stream:
            temp = Path(stream.name)
            stream.write(data)
        try:
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)
    return {"path": str(path.relative_to(out)), **meta}


def collect(scale, out, write):
    revisions, jobs, order = worklist()
    anomalies = []
    audit, events, candidates, archives = audit_legacy(jobs, anomalies)
    prior_exports = {}
    for name in ("未能超分索引.jsonl", "待核对尺寸.jsonl", "已解决.jsonl"):
        for row, _ in read_records(out / name, anomalies):
            placed = row.get("original")
            if placed and isinstance(placed.get("path"), str):
                path = (out / placed["path"]).resolve()
                if path.parent == (out / "原图").resolve():
                    prior_exports[row["job_id"]] = (path, placed, row.get("png_provenance"))
    open_rows, pending_size, resolved, observations = [], [], [], []
    eligible = {"historical_refusal", "historical_refusal_needs_verification",
                "legacy_prescreen_or_hold", "legacy_handoff", "current_prescreen_or_hold", "current_failure"}
    with ExitStack() as stack:
        originals = Originals(jobs, stack)
        successes = current_evidence(scale, jobs, events, candidates, anomalies, originals)
        for jid in order:
            if not events[jid]:
                continue
            job = jobs[jid]
            kinds = sorted({row["kind"] for row in events[jid]})
            item = {"job_id": jid, "kind": job["kind"], "art_roles": job["art_roles"],
                    "source": job["source"], "source_size": native_size(job),
                    "source_patch": job.get("source_patch"), "native_rect": job.get("geometry", {}).get("native_rect"),
                    "legacy_content_class": audit.get(jid, {}).get("content_class"),
                    "evidence_kinds": kinds, "events": events[jid]}
            observations.append(item)
            prior = prior_exports.get(jid)
            is_pending_size = "current_cutin_size_pending" in kinds
            if not eligible.intersection(kinds):
                if not is_pending_size:
                    continue
                if not successes.get(jid):
                    pending_size.append({**item, "original": prior[1] if prior else None,
                                         "png_provenance": prior[2] if prior else None})
                    continue
            if successes.get(jid):
                kept = None
                if prior:
                    path, placed, provenance = prior
                    try:
                        originals.verify(jid, path.read_bytes(), placed["png_sha256"])
                        kept = {"original": placed, "png_provenance": provenance}
                    except (OSError, ValueError, KeyError) as exc:
                        anomalies.append({"issue": "archived_original_unavailable", "job_id": jid,
                                          "path": str(path), "detail": str(exc)})
                resolved.append({**item, **(kept or {"original": None}), "successes": successes[jid]})
                continue
            try:
                choices = list(candidates[jid])
                if prior:
                    path, placed, _ = prior
                    choices.append((path, placed["png_sha256"], None))
                data, meta, method = originals.read(jid, choices, archives[jid], anomalies)
                if prior and method.get("path") == str(prior[0]):
                    method = prior[2] or method
                if job["kind"] == "component":
                    meta["frozen_patch_sha256"] = job["source_patch"]["sha256"]
                item = {**item, "original": materialize(out, meta, data, write), "png_provenance": method}
            except (OSError, ValueError, KeyError) as exc:
                anomalies.append({"issue": "original_unavailable", "job_id": jid, "detail": str(exc)})
                item = {**item, "original": None}
            open_rows.append(item)
    documents = {
        "工单索引.jsonl": list(work_rows(jobs, order)),
        "来源工单映射.jsonl": source_map(jobs, order),
        "未能超分索引.jsonl": open_rows,
        "待核对尺寸.jsonl": pending_size,
        "已解决.jsonl": resolved,
        "处理证据.jsonl": observations,
        "旧事件盘点.jsonl": list(audit.values()),
        "异常.jsonl": anomalies,
    }
    current_events = Counter(evt["kind"] for rows in events.values() for evt in rows)
    open_reasons = Counter(kind for row in open_rows for kind in row["evidence_kinds"])
    paths = {row["original"]["path"] for row in open_rows if row["original"]}
    summary = {
        "frozen_plan": revisions, "jobs": len(jobs),
        "worklist_by_kind": dict(Counter(job["kind"] for job in jobs.values())),
        "worklist_by_category": dict(Counter(job.get("queue_kind", job["art_roles"][0]) for job in jobs.values())),
        "source_addresses": len(documents["来源工单映射.jsonl"]),
        "source_addresses_by_version": dict(Counter(row["source"] for row in documents["来源工单映射.jsonl"])),
        "legacy_scene_audit_jobs": len(audit),
        "evidence_counts": dict(current_events), "open_reason_jobs": dict(open_reasons),
        "current_failures_by_classification": dict(Counter(
            row["classification"] if isinstance(row["classification"], str) else "unspecified"
            for rows in events.values() for row in rows if row["kind"] == "current_failure"
        )),
        "open_jobs": len(open_rows), "verified_native_pngs": len(paths),
        "open_original_unavailable": sum(row["original"] is None for row in open_rows),
        "archived_jobs": len(resolved), "cutin_size_pending_jobs": len(pending_size),
        "formal_verified_success_jobs": len(successes),
        "anomalies": len(anomalies),
    }
    return documents, summary


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--scale-root", type=Path, default=HERE.parent)
    parser.add_argument("--out", type=Path, default=HERE)
    parser.add_argument("--check", action="store_true", help="核对各清单和 PNG；正式回执新增后应先更新")
    opts = parser.parse_args()
    out = opts.out.resolve()
    documents, summary = collect(opts.scale_root.resolve(), out, not opts.check)
    if opts.check:
        differences = []
        for name, rows in documents.items():
            path = out / name
            if not path.is_file() or list(jsonl(path)) != rows:
                differences.append(name)
        path = out / "汇总.json"
        if not path.is_file() or json.loads(path.read_bytes()) != summary:
            differences.append(path.name)
        for row in documents["未能超分索引.jsonl"]:
            if row["original"] and not (out / row["original"]["path"]).is_file():
                differences.append(row["original"]["path"])
        if differences:
            print(tidy({"changed_or_missing": differences}))
            return 1
    else:
        for name, rows in documents.items():
            write_rows(out / name, rows)
        write_json(out / "汇总.json", summary)
    print(tidy({key: value for key, value in summary.items() if key != "frozen_plan"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

