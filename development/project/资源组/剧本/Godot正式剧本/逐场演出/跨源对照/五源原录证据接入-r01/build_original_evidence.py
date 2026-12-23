#!/usr/bin/env python3
"""Compile the reviewed original-capture indexes into one read-only lookup table.

The source recordings remain in their original capture directories. This script
copies only timepoint metadata and provenance references, never media bytes.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import unquote, urlsplit


HERE = Path(__file__).resolve().parent


def find_project_root() -> Path:
    for parent in HERE.parents:
        if (parent / "AGENTS.md").is_file() and (parent / "Galgame.md").is_file():
            return parent
    raise RuntimeError("Could not find the Galgame project root")


PROJECT = find_project_root()
OUT_INDEX = HERE / "原录证据-r01.jsonl"
OUT_MANIFEST = HERE / "manifest-r01.json"
OUT_COVERAGE = HERE / "coverage-r01.json"


def rel(path: Path) -> str:
    return path.resolve().relative_to(PROJECT.resolve()).as_posix()


def path_from_rel(value: str) -> Path:
    return (PROJECT / Path(*value.replace("\\", "/").split("/"))).resolve()


PINNED_INPUTS = {
    "OT_r09_reader_server": (
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/跨源对照/路线与读本-r09/reader_server.py",
        "371a3dcb8e158a8cfca0984942d72931facf7b04bb5e20d2ccad14bd80c4dcb4",
    ),
    "OT_r09_original_index": (
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/跨源对照/路线与读本-r09/original_index.py",
        "9956d690c707c0ed4955031705da89d0077cc6fb238d5d4b13e51b90fa97fe90",
    ),
    "OT_r09_fixed_search_output": (
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/跨源对照/路线与读本-r09/原位检索.json",
        "cb880e01b7199564d1569e4457a58232d7ce2ff549303c1d3a88c943a0beeaf4",
    ),
    "OT_master_r05": (
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/跨源对照/完整路线实录-r05/原片时间索引-r05.jsonl",
        "20395b8fd7b577c68f9dfcce283dba54a665daa9e1d802443a6f6791ce5691c6",
    ),
    "OTA_jump_r01": (
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/OTA/隼人篇原录对照-r01/原片跳点-r01.jsonl",
        "01020dfa666d8cf60c576e6060e627feb576ec07ced614c2fdc9d2d751b2ff74",
    ),
    "OTA_boundaries_r01": (
        "临时/FIVE-SEM-20261128-godot-cues/ota-hayato-scene-boundaries-r01/scene-boundaries-r01.json",
        "cc4812ab9b3c55f40f8ae06ae01849457e3ca477d946f781f1f24fb4c7fb8827",
    ),
    "OTR_scene_index_r02_c01": (
        "临时/FIVE-SEM-20261128-godot-cues/otr-route-scene-index-r02/场景索引-r02-c01.jsonl",
        "fe8503d1b162c16473f0b8b674ef3638ad276cc3e8174f1976f40a9cf6d64d37",
    ),
    "OTR_scene_index_r03_a02": (
        "临时/FIVE-SEM-20261128-godot-cues/otr-route-scene-index-r03/场景索引-r03-a02.jsonl",
        "d609b7bc6533d9ff53bb6ac133e5884e8ae56e237970225cb8f3f7016af4f232",
    ),
    "OTR_processed_state_r03": (
        "临时/FIVE-SEM-20261128-godot-cues/otr-route-scene-index-r03/resume-state-r03.json",
        "3f2e01bda7f6b1be2edcd84f6d49627a81da0593e4cfd6e260a94d75af0dd9d4",
    ),
    "OTR_first_scene_timepoints_r01": (
        "临时/FIVE-SEM-20261128-godot-cues/otr-route-timepoints-r01/原声时轴-r01.jsonl",
        "90b385c05f7d34270ed8f3b87ba59cbfcc3d6d9aba61c2ed82973f948c48ac94",
    ),
    "NP_route_map_r12": (
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/NP/np-r12-明日香路线实录/同源路线映射.json",
        "e7472647a9de746aa3f81a367b33fbd2a2b5bebf79ac86f66f7fe0e0edd0d748",
    ),
    "NP_tail_correction_r02": (
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/NP/明日香后段原录同步脸-r02/1654媒体时点勘误.json",
        "d36d056c5c40f81a1296c1befa5194ecb67b1dcffdee0d064d4bd7cd9781b076",
    ),
    "NP_sword_insert_r01": (
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/NP/明日香剑图切入-r01/原调用与实录.json",
        "77d3504776a38b566091310760962c6608b138f4eaa5483189a8a1351453c052",
    ),
    "OTV_scene_index": (
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/OTV/逐场索引.jsonl",
        "24430cc4bd17313a753d86d6052c56276b62b97ac2be3f4545c7effc0c56c784",
    ),
    "OTV_firstboot_r01": (
        "临时/FIVE-SEM-20261128-godot-cues/ot-original-capture-r01/otv-firstboot/firstboot-fixed-r01.json",
        "92875fed3e25d6a8dae166f4bf18c0fb133071dd8b0cb82873034ce627ef7177",
    ),
}


REVIEW_REFERENCES = {
    "OT_r09": {
        "path": "工程记录/2026-11-28_对于五源路线与逐场读本r09的组合独审.md",
        "sha256": "ef7edbcf64ca84c53f8044850dcd890f34beaeedd7e10f3f0555e67f8056a4bd",
        "scope": "727句/5原场、1454次定位及22帧通过；Edge对MKV currentTime跳播失败，ffplay同句定位成功；不等于整篇通过",
    },
    "OTA_jump_r01": {
        "path": "工程记录/2026-11-29_对于OTA隼人篇原录对照r01的独立审查.md",
        "sha256": "349f4769e534a2eb21a9c42c9797428cbe0f9c3346478bd9b49385b69a944e92",
        "scope": "20条目、73跳点的索引/路径及证据等级核对；弱点仍保持弱状态",
    },
    "OTA_boundaries_r01": {
        "path": "工程记录/2026-11-29_对于OTA隼人场景边界r01的独立审查.md",
        "sha256": "6edb60094678bea7a0a839e15eb01f4f40e358df0810f2023434fe91c67a5bc8",
        "scope": "19个剧情场、38个唯一首末音请求及相邻场区间；首帧均未定位",
    },
    "OTR_r02_c01": {
        "path": "工程记录/2026-11-29_对于OTR路线录像场景目录r02-c01的独立审查.md",
        "sha256": "a43e92e22797bbe54ab349be0f35bcffb5073c9bfe243e582bd415ed0b12109b",
        "scope": "64个确认锚、21个场；不等于路线全程",
    },
    "OTR_r03_a02": {
        "path": "工程记录/2026-11-29_对于OTR原版后继场自动计划与持续录制r03的独立审查.md",
        "sha256": "1c9a48ec100dcf877d73945ae22de86c86efe7a8870823e5a90a4b982f1657ee",
        "scope": "r03本批另确认3个；64+3=67，不代表全线",
    },
    "OTR_first_scene_r01": {
        "path": "工程记录/2026-11-29_对于OTR亚衣原作录制时间点索引r01的独立审查.md",
        "sha256": "c99a53380864bd86be67466873017991ac21a562cf061dcbe78dda1ca2342152",
        "scope": "S01_01A中14个双窗原声锚；只覆盖已审窗口",
    },
    "NP_tail_r02": {
        "path": "工程记录/2026-11-29_对于NP明日香后段原录同步脸r02的独立审查.md",
        "sha256": "5355434c18d628958bd51a8a93bab0d4118a58830709982d79bc15a08b2e9512",
        "scope": "1654至1666秒的五帧画面及可见原文归位；不推断活动脸状态",
    },
    "NP_route_map_r12": {
        "path": "工程记录/2026-11-28_对于NP明日香路线实录r12的独立核对.md",
        "sha256": "086573cb3edad67dd6e176e5f2ccddf40c159ab3806ed1335387c5896c118675",
        "scope": "路线顺序/18场/47双锚/菜单边界复核；r12仍要求补齐r02时标独审回链，故此处保持逐样本证据等级",
    },
    "NP_sword_insert_r01": {
        "path": "工程记录/2026-11-29_对于NP明日香剑图切入r01的独立审查.md",
        "sha256": "aa229fe5011afcff8a18ed6d3b852272a5590ac8c2a4005fafa9e583e28d0491",
        "scope": "A03_B0 CODE 5820/6420 两个原调用及1352/1355秒首张稳定画面点通过独立审查",
    },
    "master_r05": {
        "path": "工程记录/2026-11-29_对于五源完整路线实录排队表r05的独立审查.md",
        "sha256": None,
        "scope": "各源录像清单与已固定时间点；每个样本仍按自身精度解释",
    },
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def pin_inputs() -> dict:
    result = {}
    for key, (relative_path, expected) in PINNED_INPUTS.items():
        path = path_from_rel(relative_path)
        if not path.is_file():
            raise FileNotFoundError(f"Pinned input missing: {relative_path}")
        digest = sha256_bytes(path.read_bytes())
        if expected and digest != expected:
            raise ValueError(f"Pinned input drift: {key}: expected {expected}, got {digest}")
        result[key] = {"path": relative_path, "sha256": digest, "bytes": path.stat().st_size}
    return result


def pin_review_records() -> dict:
    result = {}
    for key, entry in REVIEW_REFERENCES.items():
        path = path_from_rel(entry["path"])
        if not path.is_file():
            result[key] = {**entry, "available": False}
            continue
        digest = sha256_bytes(path.read_bytes())
        if entry.get("sha256") and digest != entry["sha256"]:
            raise ValueError(f"Review record drift: {key}: {digest}")
        result[key] = {**entry, "available": True, "sha256": digest}
    return result


def load_r09_search():
    relative = PINNED_INPUTS["OT_r09_reader_server"][0]
    server_path = path_from_rel(relative)
    sys.dont_write_bytecode = True
    if str(server_path.parent) not in sys.path:
        sys.path.insert(0, str(server_path.parent))
    spec = importlib.util.spec_from_file_location("r09_reader_server_for_original_evidence", server_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load the frozen r09 reader builder")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.build_index(candidate=False, check_media=False)
    serialized = module.r08.json_bytes(result)
    actual = sha256_bytes(serialized)
    expected = PINNED_INPUTS["OT_r09_fixed_search_output"][1]
    if actual != expected:
        raise ValueError(f"r09 reader build output drift: expected {expected}, got {actual}")
    return module, result, actual


def clean_scene(value):
    if value is None:
        return None
    text = str(value).strip()
    if text.startswith("OT:"):
        text = text[3:]
    return text


def coverage_scene_key(value):
    text = clean_scene(value)
    if text and text.casefold().endswith(".sob"):
        text = text[:-4]
    return text.casefold() if text else None


def norm_media_path(value: str) -> str:
    path = Path(value)
    if not path.is_absolute():
        path = PROJECT / Path(*value.replace("\\", "/").split("/"))
    path = path.resolve()
    return rel(path)


def main():
    pinned = pin_inputs()
    reviews = pin_review_records()
    master_path = path_from_rel(PINNED_INPUTS["OT_master_r05"][0])
    master_rows = load_jsonl(master_path)

    recordings = {}
    alias_to_recording = {}
    records = []
    record_by_id = {}

    def register_recording(source, alias, path_value, sha256=None, media_bytes=None,
                           duration_s=None, status=None, dynamic_read_limit_s=None,
                           identity_note=None):
        if not path_value:
            return None
        relative_path = norm_media_path(path_value)
        media_key = relative_path.casefold()
        alias_key = (source, str(alias))
        if media_key in recordings:
            recording_id = recordings[media_key]["recording_id"]
            item = recordings[media_key]
            if sha256 and item.get("sha256") and sha256.lower() != item["sha256"].lower():
                raise ValueError(f"Same media path has conflicting hashes: {relative_path}")
            if sha256 and not item.get("sha256"):
                item["sha256"] = sha256.lower()
            if media_bytes is not None and item.get("media_bytes") not in (None, media_bytes):
                raise ValueError(f"Same media path has conflicting sizes: {relative_path}")
            if media_bytes is not None:
                item["media_bytes"] = media_bytes
            if duration_s is not None and item.get("duration_s") not in (None, duration_s):
                # Some source tables use a clipped observation duration. Keep both as aliases.
                item.setdefault("duration_observations_s", []).append(duration_s)
            elif duration_s is not None:
                item["duration_s"] = duration_s
            item.setdefault("aliases", []).append({"source": source, "id": str(alias)})
            if identity_note and identity_note not in item.setdefault("identity_notes", []):
                item["identity_notes"].append(identity_note)
        else:
            safe = re.sub(r"[^A-Za-z0-9._-]+", "-", str(alias)).strip("-") or "recording"
            recording_id = f"{source}:{safe}"
            file_path = path_from_rel(relative_path)
            if media_bytes is None and file_path.exists() and dynamic_read_limit_s is None:
                media_bytes = file_path.stat().st_size
            recordings[media_key] = {
                "recording_id": recording_id,
                "source": source,
                "path": relative_path,
                "sha256": sha256.lower() if sha256 else None,
                "media_bytes": media_bytes,
                "duration_s": duration_s,
                "status": status,
                "dynamic_read_limit_s": dynamic_read_limit_s,
                "aliases": [{"source": source, "id": str(alias)}],
                "identity_notes": [identity_note] if identity_note else [],
            }
        alias_to_recording[alias_key] = recording_id
        return recording_id

    def source_ref(input_id, record_id=None, extra=None):
        ref = {"input_id": input_id, "path": pinned[input_id]["path"], "sha256": pinned[input_id]["sha256"]}
        if record_id is not None:
            ref["record_id"] = record_id
        if extra:
            ref.update(extra)
        return ref

    def add_record(*, source, route_id, scene_id=None, scene_candidates=None,
                   anchor_kind, source_anchor=None, point_kind=None, recording_id=None,
                   video_time_s=None, video_interval_s=None, status=None,
                   evidence_relation=None, time_basis=None, provenance=None,
                   search_keys=None, jumpable=None, notes=None):
        source_anchor = source_anchor or {}
        scene_id = clean_scene(scene_id)
        scene_candidates = [clean_scene(x) for x in (scene_candidates or []) if x]
        scene_candidates = sorted(set(x for x in scene_candidates if x))
        jumpable = bool(recording_id and (video_time_s is not None or video_interval_s)) if jumpable is None else bool(jumpable)
        if jumpable and recording_id not in {v["recording_id"] for v in recordings.values()}:
            raise ValueError(f"Unknown recording id: {recording_id}")
        keys = set(str(x).strip() for x in (search_keys or []) if x is not None and str(x).strip())
        keys.update([source, route_id])
        if scene_id:
            keys.add(scene_id)
        keys.update(scene_candidates)
        if source_anchor:
            for key, value in source_anchor.items():
                if isinstance(value, (str, int)) and value not in ("", None):
                    keys.add(str(value))
        record_id = f"{source}:{len(records)+1:06d}"
        item = {
            "schema": "five-source-original-capture-point/1",
            "record_id": record_id,
            "source": source,
            "route_id": route_id,
            "scene_id": scene_id,
            "scene_candidates": scene_candidates,
            "anchor_kind": anchor_kind,
            "source_anchor": source_anchor,
            "point_kind": point_kind,
            "recording_id": recording_id,
            "video_time_s": video_time_s,
            "video_interval_s": video_interval_s,
            "jumpable": jumpable,
            "evidence_status": status,
            "evidence_relation": evidence_relation,
            "time_basis": time_basis,
            "provenance": provenance or [],
            "search_keys": sorted(keys, key=lambda value: value.casefold()),
            "notes": notes,
        }
        records.append(item)
        record_by_id[record_id] = item
        return item

    # OT: obtain all five scenes and their 727 sentence anchors from the same
    # readbook builder that emits the existing reader's seek["rows"] table.
    r09_module, r09_seek, r09_output_sha = load_r09_search()
    for clip_alias, clip in r09_seek["clips"].items():
        media_path = r09_module.base.resolve_url(clip["url"])
        register_recording("OT", clip_alias, str(media_path), clip.get("sha256"), clip.get("bytes"),
                           clip.get("duration_s"), "sealed readbook clip", identity_note="r09 seek clips")
    ot_line_count = 0
    ot_point_count = 0
    for row_key, item in r09_seek["rows"].items():
        ot_line_count += 1
        scene = clean_scene(item["scene"])
        anchor = {
            "kind": "line",
            "scene": scene,
            "line_id": item["line"],
            "h462_pc": item["h462"],
            "operand_pc": item["operand"],
            "voice_use_id": item.get("voice_use_id"),
            "anchor_key": row_key,
        }
        for point_name, point in item.get("points", {}).items():
            if not point:
                continue
            clip_id = alias_to_recording[("OT", str(point["clip"]))]
            ot_point_count += 1
            add_record(
                source="OT", route_id="OT-S01-shared-natural-run", scene_id=scene,
                anchor_kind="line", source_anchor=anchor, point_kind=point_name,
                recording_id=clip_id, video_time_s=float(point["s"]),
                status="fixed_r09_line_point", evidence_relation="exact same original line H462 anchor",
                time_basis=point.get("basis"),
                provenance=[source_ref("OT_r09_fixed_search_output", row_key,
                                       {"batch": item.get("batch"), "reader_build_sha256": r09_output_sha})],
                search_keys=[row_key, item["line"], f"H462:{item['h462']}",
                             f"operand:{item['operand']}",
                             f"UseID:{item.get('voice_use_id')}" if item.get("voice_use_id") else None],
                notes="按 r09 逐句读本索引给出的单片 PTS；caption/glyph/voice 为不同时间锚，不拼接录像时钟。",
            )

    # Register all previously catalogued capture files by reference. Aliases
    # which point to the same physical path collapse to one recording entry.
    master_clip_by_id = {}
    for clip in master_rows:
        if clip.get("type") != "clip" or not clip.get("clip_path"):
            continue
        capture_root = clip.get("capture_root")
        if not capture_root:
            continue
        media_path = str(Path(capture_root) / clip["clip_path"])
        recording_id = register_recording(
            clip.get("source", "unknown"), clip["id"], media_path,
            clip.get("sha256"), clip.get("media_bytes"), clip.get("duration_s"),
            clip.get("status"), identity_note="master r05 recording inventory",
        )
        if recording_id:
            master_clip_by_id[clip["id"]] = recording_id

    # OT: preserve the already reviewed native choice/save checkpoints. These
    # are action/state samples, not sentence-onset timestamps.
    ot_master_events = 0
    for clip in master_rows:
        if clip.get("source") != "OT" or clip.get("type") != "clip":
            continue
        recording_id = master_clip_by_id.get(clip["id"])
        for n, point in enumerate(clip.get("timepoints", []), start=1):
            scene = clean_scene(point.get("original_scene"))
            anchor = {
                "kind": "native-operation-or-state-sample",
                "source_index_anchor": point.get("anchor"),
                "choice": point.get("choice"),
                "target_scene": point.get("target"),
                "event": point.get("event"),
                "time_basis": point.get("time_basis"),
            }
            ot_master_events += 1
            add_record(
                source="OT", route_id=clip.get("route_id") or "OT-S01-branch-checkpoints",
                scene_id=scene, anchor_kind="operation-or-state", source_anchor=anchor,
                point_kind="native-action-sample", recording_id=recording_id,
                video_time_s=float(point["video_s"]), status="fixed_r05_operation_sample",
                evidence_relation="operation/save/choice point or explicitly described scene-state sample",
                time_basis=point.get("time_basis"),
                provenance=[source_ref("OT_master_r05", f"{clip['id']}:timepoints[{n-1}]", {"clip_status": clip.get("status")})],
                search_keys=[point.get("anchor"), point.get("choice"), point.get("target"), point.get("event")],
                notes="这是原操作或场内状态样本；没有原脚本 PC 的点不伪装成精确指令调用时刻。",
            )

    # OTA: merge the fixed jump table and the independently reviewed scene
    # boundary supplement. Preserve weak, parent-reported and visual-only labels.
    ota_jump_path = path_from_rel(PINNED_INPUTS["OTA_jump_r01"][0])
    ota_rows = load_jsonl(ota_jump_path)
    ota_clips = {x["clip_id"]: x for x in ota_rows if x.get("record_type") == "clip"}
    ota_recordings = {}
    for alias, clip in ota_clips.items():
        media_path = str(Path(clip["capture_root"]) / clip["clip_path"])
        ota_recordings[alias] = register_recording(
            "OTA", alias, media_path, clip.get("sha256"), clip.get("media_bytes"), clip.get("duration_s"),
            clip.get("status"), identity_note="fixed Hayato route index clip",
        )
    ota_anchor_seen = set()
    ota_fixed_jump_count = 0
    ota_boundary_added = 0
    ota_plot_scene_ids = set()
    for row_no, row in enumerate(ota_rows):
        record_type = row.get("record_type")
        if record_type == "scene":
            scene = row.get("scene")
            if scene != "title.sob":
                ota_plot_scene_ids.add(scene)
            for i, anchor in enumerate(row.get("anchors", [])):
                clip_alias = anchor.get("clip_id")
                if not clip_alias:
                    continue
                recording_id = ota_recordings[clip_alias]
                routes = row.get("route_ids", [])
                route_id = "13-school" if clip_alias == "main-school" else "13-weekend" if clip_alias == "weekend-side" else ",".join(routes)
                kind = anchor.get("kind", "scene-anchor")
                source_anchor = {
                    "kind": kind,
                    "voice": anchor.get("voice"),
                    "use_id": anchor.get("use_id"),
                    "tob_file": anchor.get("tob_file"),
                    "voice_request_tob_file": anchor.get("voice_request_tob_file"),
                    "original_text_byte": anchor.get("original_text_byte"),
                    "source_site": anchor.get("source_site"),
                    "asset": anchor.get("asset"),
                    "phase": anchor.get("phase"),
                    "title_zh": row.get("title_zh"),
                    "anchor_status": anchor.get("status"),
                    "scores": anchor.get("scores"),
                }
                key = (scene, clip_alias, anchor.get("voice"), anchor.get("use_id"),
                       anchor.get("tob_file"), anchor.get("video_time_s"), kind)
                ota_anchor_seen.add(key)
                ota_fixed_jump_count += 1
                point = anchor.get("video_time_s")
                if point is None:
                    continue
                add_record(
                    source="OTA", route_id=route_id, scene_id=scene,
                    anchor_kind="original-call-or-line", source_anchor=source_anchor,
                    point_kind=kind, recording_id=recording_id, video_time_s=float(point),
                    status=anchor.get("status", "fixed_jump_index_sample"),
                    evidence_relation="keep source index evidence class; do not upgrade weak or visual-only anchors",
                    time_basis=anchor.get("timebase") or anchor.get("time_precision") or kind,
                    provenance=[source_ref("OTA_jump_r01", f"jsonl-row:{row_no+1}:anchors[{i}]")],
                    search_keys=[scene, anchor.get("voice"), anchor.get("use_id"), anchor.get("tob_file"),
                                 anchor.get("voice_request_tob_file"), anchor.get("source_site"),
                                 anchor.get("original_text_byte"), anchor.get("asset"),
                                 anchor.get("text_ja"), row.get("title_zh")],
                    notes=anchor.get("event"),
                )
        elif record_type == "branch_visual_evidence":
            clip_alias = row["clip_id"]
            recording_id = ota_recordings[clip_alias]
            scene = row.get("scene")
            route_id = "13-weekend" if clip_alias == "weekend-side" else "13-school"
            key = (scene, clip_alias, "branch", row.get("row"), row.get("video_time_s"))
            ota_anchor_seen.add(key)
            ota_fixed_jump_count += 1
            add_record(
                source="OTA", route_id=route_id, scene_id=scene,
                anchor_kind="branch-choice-state", source_anchor={
                    "kind": "branch-choice-state", "row": row.get("row"),
                    "text_ja": row.get("text_ja"), "reader_tob_file": row.get("reader_tob_file"),
                    "target_scene": row.get("target_scene"),
                }, point_kind="visual-choice-sample", recording_id=recording_id,
                video_time_s=float(row["video_time_s"]), status=row.get("status"),
                evidence_relation="visual menu state only; no physical key or mouse edge inferred",
                provenance=[source_ref("OTA_jump_r01", f"jsonl-row:{row_no+1}")],
                search_keys=[scene, row.get("text_ja"), row.get("target_scene"), f"choice-row:{row.get('row')}"],
                notes=row.get("status"),
            )

    ota_boundary = load_json(path_from_rel(PINNED_INPUTS["OTA_boundaries_r01"][0]))
    for scene_observation in ota_boundary.get("scenes", []):
        scene = scene_observation["scene"]
        clip_alias = scene_observation["route_clip_id"]
        recording_id = ota_recordings[clip_alias]
        route_id = "13-school" if clip_alias == "main-school" else "13-weekend"
        for edge_name in ("first_audible_request_edge", "last_audible_request_edge"):
            edge = scene_observation.get(edge_name) or {}
            call = edge.get("confirmed_boundary_call")
            if not call or call.get("matched_audio_onset_s") is None:
                continue
            key = (scene, clip_alias, call.get("voice"), call.get("use_id"), None,
                   call.get("matched_audio_onset_s"), "boundary_voice")
            # The reviewed boundary package says edge data can overlap the fixed
            # index; deduplicate by exact source request and clip.
            duplicate = any(k[0] == scene and k[1] == clip_alias and k[2] == call.get("voice") and k[3] == call.get("use_id") for k in ota_anchor_seen)
            if duplicate:
                continue
            ota_anchor_seen.add(key)
            ota_boundary_added += 1
            add_record(
                source="OTA", route_id=route_id, scene_id=scene,
                anchor_kind="scene-edge-voice-request", source_anchor={
                    "kind": "voice-request", "edge": "first" if "first" in edge_name else "last",
                    "voice": call.get("voice"), "use_id": call.get("use_id"),
                    "site": call.get("site"), "site_file_offset": call.get("site_file_offset"),
                    "tob_source_sha256": call.get("tob_source_sha256"),
                }, point_kind="voice-onset", recording_id=recording_id,
                video_time_s=float(call["matched_audio_onset_s"]), status="independently_reviewed_boundary_voice",
                evidence_relation="voice onset confirms requested first/last audible call; not first rendered frame",
                time_basis="two-window or targeted excerpt confirmation per boundary package",
                provenance=[source_ref("OTA_boundaries_r01", f"{scene}:{edge_name}")],
                search_keys=[scene, call.get("voice"), call.get("use_id"), call.get("site"),
                             f"edge:{edge.get('edge') or edge_name}"],
                notes="不把声起时刻冒充场景首帧。",
            )

    # The old common index also has the separately captured cold-open/title
    # sample. Keep it as its own reel, separate from the two Hayato route reels.
    ota_cold = next((x for x in master_rows if x.get("id") == "OTA-clip-192233"), None)
    if ota_cold:
        cold_recording = master_clip_by_id.get(ota_cold["id"])
        for i, point in enumerate(ota_cold.get("timepoints", [])):
            add_record(
                source="OTA", route_id=ota_cold.get("route_id") or "OTA-cold-open-title",
                scene_id=point.get("original_scene"), anchor_kind="cold-open-or-title-state",
                source_anchor={"kind": "scene/title sample", "anchor": point.get("anchor"),
                               "event": point.get("event")}, point_kind="scene-sample",
                recording_id=cold_recording, video_time_s=float(point["video_s"]),
                status="fixed_r05_scene_sample", evidence_relation="scene/title sample; not sentence-specific",
                time_basis="fixed common route index sample",
                provenance=[source_ref("OT_master_r05", f"{ota_cold['id']}:timepoints[{i}]")],
                search_keys=[point.get("original_scene"), point.get("anchor"), point.get("event")],
                notes="独立于 main-school/weekend-side 的早先冷开场到标题片段。",
            )

    # OTR: union the reviewed first-scene anchors with the 64+3 reviewed
    # route-index anchors by the original R scene/voice/call-site key.
    otr_path = "临时/FIVE-SEM-20261128-godot-cues/ot-original-capture-r01/otr-jp-original/natural-r01/recordings/2026-11-29 00-22-33.mkv"
    otr_clip = register_recording(
        "OTR", "natural-r01", otr_path, None, None, None,
        "continuous natural original recording; stable processed prefix only",
        dynamic_read_limit_s=14432.0,
        identity_note="dynamic capture; no full-file hash or read beyond processed prefix",
    )
    otr_c01 = load_jsonl(path_from_rel(PINNED_INPUTS["OTR_scene_index_r02_c01"][0]))
    c01_keys = {(r["source_scene"], r["voice"], r["r_original_call_site"]) for r in otr_c01}
    otr_r03 = load_jsonl(path_from_rel(PINNED_INPUTS["OTR_scene_index_r03_a02"][0]))
    otr_first = load_jsonl(path_from_rel(PINNED_INPUTS["OTR_first_scene_timepoints_r01"][0]))
    otr_seen = set()

    def add_otr(row, source_ref_id, row_key, review_id, review_status):
        key = (row["source_scene"], row["voice"], row["r_original_call_site"])
        if key in otr_seen:
            return False
        otr_seen.add(key)
        scene = row["source_scene"]
        source_anchor = {
            "kind": "R-original-op25-voice-line",
            "voice": row.get("voice"),
            "r_call_site": row.get("r_original_call_site"),
            "r_opcode": row.get("r_original_opcode"),
            "body_byte_range_half_open": row.get("r_body_byte_range_half_open"),
            "shared_ot_scene": row.get("shared_ot_scene"),
            "shared_ot_line_id": row.get("shared_ot_line_id"),
            "shared_ot_use_id": row.get("shared_ot_use_id"),
            "source_asset_sha256": row.get("source_asset_sha256"),
            "source_asset_mode": row.get("source_asset_mode"),
        }
        status = "reviewed_two_window_voice_anchor" if review_status else "reviewed_voice_anchor"
        add_record(
            source="OTR", route_id="OTR-AI-natural-long-recording", scene_id=scene,
            anchor_kind="original-line-voice-request", source_anchor=source_anchor,
            point_kind="voice-onset", recording_id=otr_clip,
            video_time_s=float(row["video_time_s"]), status=status,
            evidence_relation=row.get("evidence"), time_basis="media-relative audio sample onset; source reports six decimals but not microsecond clock accuracy",
            provenance=[source_ref(source_ref_id, row_key),
                        {"review_id": review_id, "review_path": reviews[review_id]["path"],
                         "review_sha256": reviews[review_id]["sha256"]}],
            search_keys=[scene, row.get("voice"), row.get("shared_ot_scene"),
                         row.get("shared_ot_line_id"), f"R-call:{row.get('r_original_call_site')}",
                         f"UseID:{row.get('shared_ot_use_id')}" if row.get("shared_ot_use_id") is not None else None],
            notes="OT 是公共正文/字节等同音源参照；录像归属保持 OTR。OTR 原清单不可用项不冒称已取得。",
        )
        return True

    otr_r03_added = 0
    for i, row in enumerate(otr_r03):
        key = (row["source_scene"], row["voice"], row["r_original_call_site"])
        if key in c01_keys:
            add_otr(row, "OTR_scene_index_r02_c01", f"row:{i+1}", "OTR_r02_c01", True)
        else:
            if add_otr(row, "OTR_scene_index_r03_a02", f"row:{i+1}", "OTR_r03_a02", True):
                otr_r03_added += 1
    otr_first_added = 0
    for i, row in enumerate(otr_first):
        if add_otr(row, "OTR_first_scene_timepoints_r01", f"row:{i+1}", "OTR_first_scene_r01", True):
            otr_first_added += 1

    # NP: attach every route-map sample to the real recording file and keep
    # group-level line references explicitly unpaired unless the map or r02
    # correction proves that exact frame shows that source line.
    np_map = load_json(path_from_rel(PINNED_INPUTS["NP_route_map_r12"][0]))
    np_recordings = {}
    for clip in np_map.get("recordings", []):
        np_recordings[clip["id"]] = register_recording(
            "NP", clip["id"], clip["path"], clip.get("sha256"), clip.get("bytes"),
            clip.get("container_duration_s"), clip.get("session_relation"),
            identity_note="fixed NP v1.01 route-map recording reference",
        )
    np_sample_by_time = {}
    np_sample_group_count = len(np_map.get("timeline", []))
    np_sample_count = 0
    np_sampled_scenes = set()
    for group in np_map.get("timeline", []):
        rec_id = group.get("recording_id")
        recording_id = np_recordings.get(rec_id)
        refs = group.get("visible_anchors") or ([group["visible_anchor"]] if group.get("visible_anchor") else [])
        scene_candidates = set(clean_scene(s) for s in (group.get("scene_path") or []) if s)
        for ref in refs:
            if isinstance(ref, str) and ":" in ref:
                scene_candidates.add(clean_scene(ref.split(":", 1)[0]))
        scene_candidates = sorted(x for x in scene_candidates if x)
        if len(scene_candidates) == 1:
            np_sampled_scenes.add(scene_candidates[0])
        else:
            np_sampled_scenes.update(scene_candidates)
        for sample_no, second in enumerate(group.get("samples_s", [])):
            np_sample_count += 1
            item = add_record(
                source="NP", route_id=np_map.get("route_id"),
                scene_id=scene_candidates[0] if len(scene_candidates) == 1 else None,
                scene_candidates=scene_candidates if len(scene_candidates) != 1 else [],
                anchor_kind="route-map-sample", source_anchor={
                    "timeline_entry_id": group.get("id"),
                    "anchor_refs_group_only": refs,
                    "scene_path": group.get("scene_path"),
                }, point_kind="scene-or-route-sample", recording_id=recording_id,
                video_time_s=float(second), status="fixed_route_map_sample_not_per_line_paired",
                evidence_relation="a route/scene sample; the map explicitly does not pair every sample with every listed line anchor",
                time_basis="independent media offset within this recording; never concatenate recording clocks",
                provenance=[source_ref("NP_route_map_r12", f"timeline:{group.get('id')}:samples_s[{sample_no}]")],
                search_keys=[group.get("id"), *scene_candidates, *refs],
                notes=group.get("observed"),
            )
            np_sample_by_time[(recording_id, round(float(second), 3))] = item

    # These scene-boundary samples have an explicit visible-by-sample statement
    # in the fixed map; they remain sample bounds, not exact first-glyph times.
    np_map_line_samples = [
        ("N03-route", 56.5, "a04_a4", 2, "visible by this sample; previous 56.25s sample is blank"),
        ("N03-route", 488.5, "a05_d0", 2, "visible by this sample after menu absent at 488.0s"),
        ("N03-route", 901.25, "a05_b0", 2, "visible by this sample after menu absent at 901.0s"),
    ]
    np_direct_keys = set()
    for recording_alias, second, scene, seq, relation in np_map_line_samples:
        recording_id = np_recordings[recording_alias]
        key = (scene, seq)
        source_anchor = next((x for x in np_map["source_anchors"].get(scene, []) if x.get("body_seq") == seq), {})
        existing = np_sample_by_time.get((recording_id, round(second, 3)))
        if existing:
            existing["source_anchor"] = {**existing["source_anchor"], "visible_anchor": f"{scene}:{seq}",
                                          "CODE": source_anchor.get("CODE"), "FILE": source_anchor.get("FILE")}
            existing["evidence_relation"] = relation
            existing["evidence_status"] = "route_map_visible_by_sample"
            merged_keys = existing["search_keys"] + [f"{scene}:{seq}", f"seq:{seq}", source_anchor.get("CODE"), source_anchor.get("FILE")]
            existing["search_keys"] = sorted({str(value) for value in merged_keys if value is not None}, key=lambda value: value.casefold())
            existing["provenance"].append(source_ref("NP_route_map_r12", f"timeline-sample:{scene}:{seq}@{second}"))
            np_direct_keys.add(key)

    np_correction = load_json(path_from_rel(PINNED_INPUTS["NP_tail_correction_r02"][0]))
    np_tail_clip = np_recordings[np_correction["recording"]["id"]]
    for frame in np_correction["corrected_frames"]:
        second = float(frame["media_offset_s"])
        scene = frame.get("scene")
        seq = frame.get("original_seq")
        existing = np_sample_by_time.get((np_tail_clip, round(second, 3)))
        if existing is None:
            existing = add_record(
                source="NP", route_id=np_map.get("route_id"), scene_id=scene or "a06_b4",
                anchor_kind="scene-or-line-sample", source_anchor={}, point_kind="video-sample",
                recording_id=np_tail_clip, video_time_s=second,
                status="independently_reviewed_exact_frame_sample_r02",
                evidence_relation="frame PTS and visible content independently verified",
                time_basis="media PTS 1/1000; source frames decoded at the stated PTS",
                provenance=[source_ref("NP_tail_correction_r02", f"corrected_frames:{second:.3f}")],
                search_keys=["a06_b4", f"PTS:{second:.3f}"], notes=frame.get("visible"),
            )
            np_sample_by_time[(np_tail_clip, round(second, 3))] = existing
        else:
            existing["evidence_status"] = "independently_reviewed_exact_frame_sample_r02"
            existing["evidence_relation"] = frame.get("visible")
            existing["provenance"].append(source_ref("NP_tail_correction_r02", f"corrected_frames:{second:.3f}"))
            existing["notes"] = frame.get("visible")
        if seq is not None:
            anchor = next((x for x in np_map["source_anchors"].get(scene.lower(), []) if x.get("body_seq") == seq), {})
            # A frame may reuse a timestamp already catalogued as a grouped
            # scene sample. Keep that group on its own sample row, but do not
            # carry the group's other line aliases onto this one visible line.
            group_aliases = {
                str(value).strip().casefold()
                for value in existing.get("source_anchor", {}).get("anchor_refs_group_only", [])
            }
            exact = {
                "kind": "body-line-visible-at-sample",
                "scene": scene.lower(),
                "body_seq": seq,
                "CODE": anchor.get("CODE", frame.get("CODE")),
                "FILE": anchor.get("FILE", frame.get("FILE")),
                "use_id": frame.get("use_id"),
                "dynamic_face_use_ids": frame.get("dynamic_face_use_ids"),
            }
            existing["scene_id"] = scene.lower()
            existing["scene_candidates"] = []
            existing["anchor_kind"] = "body-line-visible-at-sample"
            existing["source_anchor"] = exact
            existing["point_kind"] = "line-visible-sample"
            existing["evidence_relation"] = "source line is visible at this exact sampled PTS; not the line's first rendered frame"
            merged_keys = [key for key in existing["search_keys"]
                           if str(key).strip().casefold() not in group_aliases]
            merged_keys += [scene, scene.lower(), f"{scene.lower()}:{seq}", f"seq:{seq}", exact.get("CODE"), exact.get("FILE"), exact.get("use_id")]
            existing["search_keys"] = sorted({str(value) for value in merged_keys if value is not None}, key=lambda value: value.casefold())
            np_direct_keys.add((scene.lower(), seq))
        else:
            existing["scene_id"] = "a06_b4"
            existing["scene_candidates"] = []
            existing["anchor_kind"] = "scene-sample-no-line-association"
            existing["point_kind"] = "empty-dialogue-scene-sample"
            existing["evidence_relation"] = "gift CG with blank nameplate/dialogue box; no original line association"
            existing["search_keys"] = sorted(set(existing["search_keys"] + ["a06_b4", "blank-dialogue-frame", "gift-cg"]), key=lambda value: value.casefold())
            existing["notes"] = frame.get("visible")

    # Preserve all NP static line anchors as queryable but not falsely timed
    # references. A scene's sampled footage is not a per-line timestamp.
    np_anchor_catalog_count = 0
    for scene, anchors in np_map.get("source_anchors", {}).items():
        if not isinstance(anchors, list):
            continue
        for anchor in anchors:
            seq = anchor.get("body_seq")
            if seq is None:
                continue
            if (scene.lower(), seq) in np_direct_keys:
                continue
            np_anchor_catalog_count += 1
            add_record(
                source="NP", route_id=np_map.get("route_id"), scene_id=scene,
                anchor_kind="source-body-line-anchor", source_anchor={
                    "kind": "body-sequence-anchor", "body_seq": seq,
                    "CODE": anchor.get("CODE"), "FILE": anchor.get("FILE"),
                }, point_kind="unpaired-source-anchor", status="source-anchor-without-line-specific-video-PTS",
                evidence_relation="original line address is indexed; route film has scene samples but no reviewed one-to-one PTS for this line",
                provenance=[source_ref("NP_route_map_r12", f"source_anchors:{scene}:{seq}")],
                search_keys=[scene, f"{scene}:{seq}", f"seq:{seq}", anchor.get("CODE"), anchor.get("FILE")],
                jumpable=False,
                notes="Scene sampling remains available through query(scene=...), but no time is assigned to this source line.",
            )

    # These two NP _DrawBS insertion samples passed their independent review;
    # retain their measured PTS as settled-image samples, not call onsets.
    np_sword = load_json(path_from_rel(PINNED_INPUTS["NP_sword_insert_r01"][0]))
    np_sword_review = reviews["NP_sword_insert_r01"]
    n02_2_identity = next(x for x in np_map["recordings"] if x["id"] == "N02-2")
    if np_sword["original_movie"].get("sha256", "").lower() != n02_2_identity["sha256"].lower():
        raise ValueError("NP sword-insert candidate points at a different recording than NP r12 N02-2")
    if norm_media_path(np_sword["original_movie"]["path"]) != norm_media_path(n02_2_identity["path"]):
        raise ValueError("NP sword-insert candidate path differs from the fixed N02-2 path")
    for row in np_sword.get("rows", []):
        sample = row.get("settled_picture") or {}
        second = float(sample["pts_ms"]) / 1000.0
        call = row.get("source_call") or {}
        request = row.get("original_request") or {}
        call_site = (row.get("call_id") or "").split(":")[-1]
        add_record(
            source="NP", route_id=np_map.get("route_id"), scene_id="a03_b0",
            anchor_kind="original-operation-drawbs", source_anchor={
                "kind": "_DrawBS call", "call_id": row.get("call_id"),
                "CODE": row.get("site", {}).get("CODE"), "FILE": row.get("site", {}).get("FILE"),
                "export_name": call.get("export_name"),
                "member": request.get("member"), "resource_name": request.get("name"),
                "use_id": request.get("use_id"),
                "source_call_sha256": call.get("source_sha256"),
                "settled_frame_rgb_sha256": sample.get("frame_rgb_sha256"),
            }, point_kind="settled-image-sample", recording_id=np_recordings["N02-2"],
            video_time_s=second, status="independently_reviewed_drawbs_settled_picture_r01",
            evidence_relation="original _DrawBS operation and first settled-picture PTS independently reviewed; this is not the call onset",
            time_basis="recorded media PTS milliseconds from NP sword insert r01",
            provenance=[source_ref("NP_sword_insert_r01", f"rows:{row.get('call_id')}:settled_picture"),
                        {"review_id": "NP_sword_insert_r01", "review_path": np_sword_review["path"],
                         "review_sha256": np_sword_review["sha256"]}],
            search_keys=["a03_b0", f"CODE:{row.get('site', {}).get('CODE')}",
                         f"FILE:{row.get('site', {}).get('FILE')}", row.get("call_id"),
                         request.get("name"), request.get("use_id"), call.get("export_name")],
            notes=f"独审通过的录后首张稳定画面样本；该PTS不等同于调用时刻。原调用位点 {call_site}。",
        )
    np_reviewed_points = len(np_sword.get("rows", []))

    # OTV: actual capture verifies boot/title, not a Misaki body route. Create
    # explicit no-record rows for the 28 source scenes without inventing PTS.
    otv_index = load_jsonl(path_from_rel(PINNED_INPUTS["OTV_scene_index"][0]))
    otv_first = load_json(path_from_rel(PINNED_INPUTS["OTV_firstboot_r01"][0]))
    otv_rec_info = otv_first["recording"]
    otv_media = "临时/FIVE-SEM-20261128-godot-cues/ot-original-capture-r01/otv-firstboot/" + otv_rec_info["path"]
    otv_clip = register_recording(
        "OTV", "firstboot", otv_media, otv_rec_info.get("sha256"), otv_rec_info.get("bytes"),
        otv_rec_info.get("duration_seconds"), "fixed first boot/title only",
        identity_note="firstboot-fixed-r01 recording",
    )
    title_item = add_record(
        source="OTV", route_id="OTV-firstboot-misaki-title", scene_id="title.sob",
        anchor_kind="title-screen-sample", source_anchor={"kind": "title sample", "title_sample_seconds": 145,
                                                           "story_verified": False},
        point_kind="title-screen", recording_id=otv_clip, video_time_s=145.0,
        status="fixed_firstboot_title_sample", evidence_relation="title screen directly observed; no Misaki story entered",
        time_basis="fixed firstboot capture media offset",
        provenance=[source_ref("OTV_firstboot_r01", "recording.title_sample_seconds"),
                    source_ref("OTV_scene_index", "28 scene-index rows; no capture timepoints")],
        search_keys=["title.sob", "OTV-firstboot", "title", "misaki-title"],
        notes="the story and Misaki branch remain unverified in this recording",
    )
    otv_unrecorded = 0
    for i, scene in enumerate(otv_index):
        otv_unrecorded += 1
        add_record(
            source="OTV", route_id="OTV-misaki-body-not-recorded", scene_id=scene["scene"],
            anchor_kind="source-scene-without-video-jump", source_anchor={
                "kind": "source-scene-index-entry", "source_path": scene.get("path"),
                "source_scene_sha256": scene.get("sha256"), "use_policy": scene.get("use_policy"),
            }, point_kind="unrecorded-body-scene", status="no-story-scene-in-fixed-OTV-capture",
            evidence_relation="source scene exists in the OTV director index; current original film reaches only title/menu",
            provenance=[source_ref("OTV_scene_index", f"row:{i+1}")],
            search_keys=[scene["scene"], scene.get("path")], jumpable=False,
            notes="No original recording PTS is assigned.",
        )

    # Add the missing OTA hidden ending as an explicit gap, not as a playable
    # point. Its condition is present in the source control only; it was not run.
    add_record(
        source="OTA", route_id="13-school-hidden-ending", scene_id="53_1",
        anchor_kind="conditional-original-scene-not-recorded",
        source_anchor={"kind": "conditional edge", "condition": "not G0[252] and G0[289]",
                       "status": "not recorded"},
        point_kind="unrecorded-conditional-scene", status="not-present-in-fixed-OTA-reels",
        evidence_relation="static original route condition only; no observed route state or captured scene",
        provenance=[source_ref("OTA_jump_r01", "13_5b.conditional_edges")],
        search_keys=["53_1", "hidden-ending", "G0[252]", "G0[289]"], jumpable=False,
        notes="不把脚本条件或录后存档状态说成这两卷中的实录。",
    )

    # Existing OTV master row points to the same 145 s title sample. Attach it
    # to the fixed firstboot record without a duplicate evidence row.
    for clip in master_rows:
        if clip.get("id") == "OTV-clip-160305":
            for i, point in enumerate(clip.get("timepoints", [])):
                if point.get("video_s") == 145.0 and point.get("original_scene") == "title.sob":
                    title_item["provenance"].append(source_ref("OT_master_r05", f"{clip['id']}:timepoints[{i}]"))

    # Include review file identities; records without a fixed independent
    # review hash stay visibly source-package evidence, not upgraded claims.
    for key, entry in REVIEW_REFERENCES.items():
        if entry.get("sha256") is None:
            path = path_from_rel(entry["path"])
            if path.is_file():
                entry["sha256"] = sha256_bytes(path.read_bytes())
                reviews[key] = {**entry, "available": True}

    # All media stays external. Only the table rows and source-reference hashes
    # are emitted under this new candidate directory.
    records.sort(key=lambda x: (x["source"], x["route_id"], x.get("scene_id") or "",
                               x["video_time_s"] if x["video_time_s"] is not None else float("inf"),
                               x["record_id"]))
    with OUT_INDEX.open("w", encoding="utf-8", newline="\n") as handle:
        for item in records:
            handle.write(json.dumps(item, ensure_ascii=False, separators=(",", ":")) + "\n")

    normalized_recordings = sorted(recordings.values(), key=lambda x: (x["source"], x["recording_id"]))
    for item in normalized_recordings:
        item["aliases"] = sorted(item["aliases"], key=lambda x: (x["source"], x["id"]))
        if item.get("identity_notes"):
            item["identity_notes"] = sorted(set(item["identity_notes"]))
        if item.get("duration_observations_s"):
            item["duration_observations_s"] = sorted(set(item["duration_observations_s"]))

    by_source = defaultdict(list)
    for item in records:
        by_source[item["source"]].append(item)
    coverage = {
        "schema": "five-source-original-capture-coverage/1",
        "candidate": "r01",
        "generated_from_same_fixed_inputs_as_index": True,
        "counts": {},
        "source_coverage": {},
        "limitations": [
            "原片录像、原版、存档只读；此包不复制任何录像或抽帧图片。",
            "检索结果里的 scene sample 不等于该场第一渲染帧；首帧未定保持未定。",
            "没有此包 PTS 只表示当前已固定证据未提供可跳点，不代表原作没有该场或该句。",
        ],
    }
    for source, items in by_source.items():
        actual = [x for x in items if x["jumpable"]]
        scenes_with_pts = {coverage_scene_key(x["scene_id"]) for x in actual if x.get("scene_id")}
        scenes_with_candidate_pts = set(scenes_with_pts)
        for item in actual:
            scenes_with_candidate_pts.update(coverage_scene_key(scene) for scene in item.get("scene_candidates", []) if coverage_scene_key(scene))
        coverage["counts"][source] = {
            "rows": len(items), "jumpable_points": len(actual),
            "unmapped_or_unrecorded_rows": sum(not x["jumpable"] for x in items),
            "scenes_with_direct_points": len(scenes_with_pts),
            "scene_ids_with_direct_points": sorted(scenes_with_pts),
            "scene_ids_in_candidate_sample_groups": sorted(scenes_with_candidate_pts),
            "scenes_in_candidate_sample_groups": len(scenes_with_candidate_pts),
        }
    coverage["source_coverage"] = {
        "OT": {
            "reviewed_reader_line_anchors": ot_line_count,
            "reviewed_reader_line_scene_count": len({clean_scene(x["scene"]) for x in r09_seek["rows"].values()}),
            "reader_line_timepoint_rows": ot_point_count,
            "additional_native_operation_or_state_samples": ot_master_events,
            "scope_note": "复用 r09 seek[rows] 的首章52句、02A 364句、02B 192句、02C 101句、02D1 18句；加上r05显式操作样本。未覆盖未对齐录像或全篇。",
        },
        "OTA": {
            "fixed_director_index_points": ota_fixed_jump_count,
            "new_unique_boundary_voice_points": ota_boundary_added,
            "fixed_unique_plot_scenes": len(ota_plot_scene_ids),
            "plot_scenes_with_at_least_one_direct_point": len(ota_plot_scene_ids),
            "first_rendered_frames_located": int(ota_boundary["coverage"]["full_scene_first_rendered_frame_resolved"]),
            "first_rendered_frames_unlocated": int(ota_boundary["coverage"]["full_scene_first_rendered_frame_unresolved"]),
            "unique_scene_edge_voice_confirmed": int(ota_boundary["coverage"]["scene_edge_requests_two_nonoverlap_windows_confirmed"]),
            "unique_scene_edge_voice_denominator": 38,
            "transition_intervals_with_voice_bounds": 7,
            "transition_intervals_denominator": 18,
            "unrecorded_scene_ids": ["53_1"],
            "scope_note": "主卷是完整学校线到标题；周末卷只是13_3c0选项后的分支片段并在13_3d合流，不拼接两卷时钟。",
        },
        "OTR": {
            "reviewed_route_index_anchors": len(otr_r03),
            "reviewed_route_index_prior_r02_anchors": len(c01_keys),
            "reviewed_route_index_r03_increment": otr_r03_added,
            "reviewed_first_scene_voice_anchors": otr_first_added,
            "deduplicated_original_anchor_count": len(otr_seen),
            "unique_scenes_with_points": len({x["source_scene"] for x in otr_r03 + otr_first}),
            "latest_indexed_video_time_s": max(x["video_time_s"] for x in otr_r03 + otr_first),
            "stable_processed_prefix_s": 14432.0,
            "scope_note": "一条自然录制；只将已审索引纳入至处理边界14432秒，不哈希或推断录像尾部。",
        },
        "NP": {
            "recorded_route_combinations": np_map["scope"]["recorded_original_route_combinations"],
            "route_combination_denominator": np_map["scope"]["route_combination_denominator"],
            "other_route_combinations_unrecorded": np_map["scope"]["other_combinations_count"],
            "observed_original_scene_count": np_map["scope"]["observed_original_scene_count"],
            "scene_timeline_groups": np_sample_group_count,
            "scene_or_route_sample_points": np_sample_count,
            "scene_ids_with_any_group_sample": sorted(
                {coverage_scene_key(x) for x in np_sampled_scenes if coverage_scene_key(x)}
                & {coverage_scene_key(x) for x in np_map["scope"]["observed_original_scene_ids"]}
            ),
            "scenes_with_any_group_sample": len(
                {coverage_scene_key(x) for x in np_sampled_scenes if coverage_scene_key(x)}
                & {coverage_scene_key(x) for x in np_map["scope"]["observed_original_scene_ids"]}
            ),
            "source_line_anchors_without_line_specific_pts": np_anchor_catalog_count,
            "direct_line_sample_anchors": len(np_direct_keys),
            "corrected_A06_B4_frame_points": 5,
            "independently_reviewed_drawbs_settled_picture_points": np_reviewed_points,
            "scope_note": "r12样本数组与原句锚点数组不逐项配对；A06_B4的1654秒为空对白框，1655/56为seq5，1665/66为seq11。",
        },
        "OTV": {
            "source_body_scene_denominator": len(otv_index),
            "source_body_scenes_with_video_points": 0,
            "source_body_scenes_without_video_points": otv_unrecorded,
            "title_sample_points": 1,
            "story_entered_in_fixed_capture": bool(otv_first["observation"].get("story") == "observed"),
            "scope_note": "固定录像只证原标题/菜单；28个M篇原场仍未有剧情录像跳点。",
        },
    }
    coverage["counts"]["all"] = {
        "rows": len(records),
        "jumpable_points": sum(x["jumpable"] for x in records),
        "unmapped_or_unrecorded_rows": sum(not x["jumpable"] for x in records),
        "unique_physical_recordings_referenced": len(normalized_recordings),
        "media_files_copied": 0,
        "frame_images_copied": 0,
    }
    OUT_COVERAGE.write_text(json.dumps(coverage, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    manifest = {
        "schema": "five-source-original-capture-evidence-manifest/1",
        "revision": "r01",
        "status": "candidate_pending_independent_review",
        "index_path": "原录证据-r01.jsonl",
        "coverage_path": "coverage-r01.json",
        "consumer_api": "original_evidence_api.py",
        "build_script": "build_original_evidence.py",
        "record_count": len(records),
        "index_sha256": sha256_bytes(OUT_INDEX.read_bytes()),
        "coverage_sha256": sha256_bytes(OUT_COVERAGE.read_bytes()),
        "inputs": pinned,
        "reviews": reviews,
        "recordings": normalized_recordings,
        "media_copy_count": 0,
        "frame_copy_count": 0,
        "dynamic_media_rule": "OTR自然录制仅读14432秒已处理前缀；不全卷哈希、不把处理边界外标为无点。",
    }
    OUT_MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "records": len(records), "index_sha256": manifest["index_sha256"],
        "coverage_sha256": manifest["coverage_sha256"],
        "recordings": len(normalized_recordings),
        "source_counts": coverage["counts"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
