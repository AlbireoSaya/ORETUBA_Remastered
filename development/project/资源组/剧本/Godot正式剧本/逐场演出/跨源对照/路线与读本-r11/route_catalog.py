"""Adapters for the r11 route doorway; source facts stay in their accepted indexes."""

from __future__ import annotations

import hashlib
import html
import json
import re
from pathlib import Path


HERE = Path(__file__).resolve().parent
REPO_ROOT = next(parent for parent in HERE.parents if (parent / "Galgame.md").is_file())
INPUTS_FILE = HERE / "发行输入.json"
INPUTS = json.loads(INPUTS_FILE.read_bytes())


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def input_path(name: str) -> Path:
    entry = INPUTS["inputs"][name]
    path = (REPO_ROOT / entry["path"]).resolve()
    if not path.is_relative_to(REPO_ROOT.resolve()):
        raise ValueError(f"Input escaped project root: {name}")
    if not path.is_file():
        raise FileNotFoundError(f"Fixed route input is missing: {name}")
    if sha256(path) != entry["sha256"]:
        raise ValueError(f"Fixed route input changed: {name}")
    return path


def read_json(name: str) -> dict:
    return json.loads(input_path(name).read_bytes())


def read_jsonl(name: str) -> list[dict]:
    return [json.loads(line) for line in input_path(name).read_text(encoding="utf-8-sig").splitlines()
            if line.strip()]


def repo_path(value: str | Path) -> Path:
    path = Path(value)
    if not path.is_absolute():
        path = REPO_ROOT / path
    path = path.resolve()
    if not path.is_relative_to(REPO_ROOT.resolve()):
        raise ValueError(f"Document escaped project root: {value}")
    return path


def _read_title(path: Path | None, fallback: str, source: str) -> str:
    if path is None or not path.is_file() or path.suffix.lower() != ".md":
        return fallback
    text = path.read_text(encoding="utf-8-sig")
    if source == "OTA":
        match = re.search(r"题名</strong>\s*[　 ]*([^<\r\n]+)", text)
        if match:
            value = html.unescape(match.group(1)).strip()
            if value:
                return value
    for line in text.splitlines():
        candidate = line.strip()
        if candidate.startswith("# "):
            heading = candidate[2:].strip()
            if " · " in heading:
                heading = heading.split(" · ", 1)[1]
            if heading:
                return heading
    return fallback


def _new_catalog() -> dict:
    return {"works": {}, "routes": {}, "scenes": {}, "points": {}, "media": {},
            "documents": {}, "asset_keys": {}}


def _add_document(catalog: dict, doc_id: str, path: str | Path, label: str) -> str:
    file = repo_path(path)
    if file.suffix.lower() not in {".md", ".html"}:
        raise ValueError(f"Unsupported manuscript type: {file}")
    if not file.is_file():
        raise FileNotFoundError(f"Manuscript is missing: {file}")
    catalog["documents"][doc_id] = {"id": doc_id, "path": file, "label": label}
    return doc_id


def _add_media(
    catalog: dict,
    media_id: str,
    path: str | Path,
    *,
    root: str | Path | None = None,
    bytes_exact: int | None = None,
    bytes_floor: int | None = None,
    digest: str | None = None,
    duration_s: float | None = None,
    max_time_s: float | None = None,
    dynamic_prefix: bool = False,
    description: str,
) -> dict:
    allowed_root = repo_path(root) if root is not None else REPO_ROOT.resolve()
    file = Path(path)
    if not file.is_absolute():
        file = allowed_root / file if root is not None else REPO_ROOT / file
    file = file.resolve()
    if not file.is_relative_to(allowed_root):
        raise ValueError(f"Recording escaped its fixed source root: {media_id}")
    if not file.is_file():
        raise FileNotFoundError(f"Fixed original recording is missing: {media_id}")
    size = file.stat().st_size
    if dynamic_prefix:
        minimum = bytes_floor or 0
        if size < minimum:
            raise ValueError(f"Dynamic recording is shorter than the accepted prefix: {media_id}")
        if digest:
            raise ValueError("A growing recording must not be pinned to a whole-file hash")
    else:
        if bytes_exact is not None and size != bytes_exact:
            raise ValueError(f"Sealed recording size differs from fixed source index: {media_id}")
    value = {
        "id": media_id,
        "path": file,
        "basename": file.name,
        "bytes_exact": bytes_exact,
        "bytes_floor": bytes_floor,
        "sha256": digest,
        "duration_s": duration_s,
        "max_time_s": max_time_s if max_time_s is not None else duration_s,
        "dynamic_prefix": dynamic_prefix,
        "description": description,
    }
    catalog["media"][media_id] = value
    return value


def _add_route(catalog: dict, work_id: str, route_id: str, title: str, scope: str,
               media_ids: list[str] | None = None, *, status: str = "recorded") -> dict:
    route = {
        "id": route_id,
        "work_id": work_id,
        "title": title,
        "scope": scope,
        "status": status,
        "media_ids": media_ids or [],
        "scene_ids": [],
        "point_ids": [],
        "transitions": [],
        "notes": [],
    }
    catalog["routes"][route_id] = route
    catalog["works"][work_id]["route_ids"].append(route_id)
    return route


def _add_scene(catalog: dict, route: dict, scene_key: str, title: str, *, doc_id: str | None = None,
               status: str = "scene_sample", note: str = "") -> dict:
    scene_id = f"{route['id']}::{scene_key}"
    scene = {
        "id": scene_id,
        "route_id": route["id"],
        "work_id": route["work_id"],
        "key": scene_key,
        "title": title,
        "doc_id": doc_id,
        "status": status,
        "note": note,
        "point_ids": [],
        "line_rows": [],
        "boundary": {},
    }
    catalog["scenes"][scene_id] = scene
    route["scene_ids"].append(scene_id)
    return scene


def _add_point(catalog: dict, route: dict, scene: dict | None, media_id: str, time_s: float,
               *, label: str, kind: str, status: str, evidence: str = "",
               source_ref: dict | None = None, link: str | None = None,
               frame_pts: int | None = None) -> dict:
    media = catalog["media"][media_id]
    second = float(time_s)
    max_time = media["max_time_s"]
    if second < 0 or (max_time is not None and second > float(max_time) + 0.001):
        raise ValueError(f"Point lies outside fixed recording interval: {route['id']} {second}")
    point_id = f"{route['id']}::p{len(catalog['points']) + 1:04d}"
    point = {
        "id": point_id,
        "route_id": route["id"],
        "work_id": route["work_id"],
        "scene_id": scene["id"] if scene else None,
        "scene_key": scene["key"] if scene else None,
        "media_id": media_id,
        "time_s": second,
        "label": label,
        "kind": kind,
        "status": status,
        "evidence": evidence,
        "source_ref": source_ref or {},
        "link": link,
        "frame_pts": frame_pts,
        "alternate_observations": [],
        "group_ids": [],
    }
    catalog["points"][point_id] = point
    route["point_ids"].append(point_id)
    if scene:
        scene["point_ids"].append(point_id)
    return point


def _scene_by_key(catalog: dict, route: dict, key: str) -> dict | None:
    for scene_id in route["scene_ids"]:
        scene = catalog["scenes"][scene_id]
        if scene["key"] == key:
            return scene
    return None


def _add_work(catalog: dict, work_id: str, title: str, description: str, index_doc: str,
              index_label: str, *, limitations: list[str] | None = None) -> None:
    catalog["works"][work_id] = {
        "id": work_id,
        "title": title,
        "description": description,
        "index_doc_id": index_doc,
        "index_label": index_label,
        "route_ids": [],
        "limitations": limitations or [],
        "model": {},
    }


def _route_scene_doc_id(prefix: str, route_id: str, scene: str, path: str | Path,
                        catalog: dict, label: str) -> str:
    doc_id = f"{prefix}-{route_id}-{scene}"
    return _add_document(catalog, doc_id, path, label)


def _attach_product_model(catalog: dict, route_model: dict) -> None:
    entries = {entry["id"]: entry for entry in route_model["product_entries"]}
    product_ids = {"OT": "main", "OTA": "after-story", "NP": "np-asuka"}
    for work_id, entry_id in product_ids.items():
        entry = entries.get(entry_id)
        if entry:
            catalog["works"][work_id]["model"] = {"entry": entry, "source": "r10"}
    otr = route_model.get("OTR", {})
    catalog["works"]["OTR"]["model"] = {
        "source": "r10",
        "route": otr.get("new_chapter_route", []),
        "rejoins": otr.get("rejoins", []),
        "label": "静态原路线合同；不是本次实录。",
    }
    otv = route_model.get("OTV", {})
    catalog["works"]["OTV"]["model"] = {
        "source": "r10",
        "route": otv.get("no_jump_route", []),
        "terminal": otv.get("original_end"),
        "label": "静态 NoJump 路线；本批实录未进入 M 正文。",
    }


def _attach_r05_asset_keys(catalog: dict, source_rows: dict) -> None:
    """Keep the existing same-scene r05 asset page reachable without copying its catalog."""
    rows = list(source_rows.values()) if isinstance(source_rows, dict) else list(source_rows)
    needed = {(scene["work_id"], scene["key"]) for scene in catalog["scenes"].values()
              if scene["work_id"] != "OT"}
    for node in catalog["works"]["OTV"].get("model", {}).get("route", []):
        needed.add(("OTV", str(node).split(":", 1)[-1]))
    for source, key in needed:
        wanted = key.lower().removesuffix(".tob").removesuffix(".sob")
        candidates = []
        for row in rows:
            if row.get("source") != source:
                continue
            value = str(row.get("scene", "")).lower()
            normalized = value.removesuffix(".tob").removesuffix(".sob")
            if normalized == wanted or normalized.endswith(":" + wanted) or normalized.endswith("/" + wanted):
                candidates.append(row)
        if len(candidates) == 1:
            catalog["asset_keys"][(source, key)] = candidates[0]["key"]
        elif len(candidates) > 1:
            exact = [row for row in candidates if str(row.get("scene", "")).lower() == key.lower()]
            if len(exact) == 1:
                catalog["asset_keys"][(source, key)] = exact[0]["key"]
            else:
                catalog["asset_keys"][(source, key)] = None
    for scene in catalog["scenes"].values():
        scene["asset_key"] = catalog["asset_keys"].get((scene["work_id"], scene["key"]))
        scene["asset_source"] = scene["work_id"]
        scene["asset_scene"] = scene["key"]


def build(seek: dict, source_rows: dict | None = None) -> dict:
    """Load only the fixed source route indexes and connect them to the r09 line reader."""
    catalog = _new_catalog()
    r10 = read_json("r10_route_ledger")
    capture_index = read_jsonl("common_capture_r05")
    ota_rows = read_jsonl("ota_jump_index")
    ota_boundaries = read_json("ota_scene_boundaries")
    np_map = read_json("np_route_map")
    np_pixel = read_json("np_r12a_pixel_review")
    np_frame_correction = read_json("np_r02_frame_correction")
    otr_first = read_jsonl("otr_voice_r01")
    otr_scene_voice = read_jsonl("otr_scene_voice_r01")
    otr_visual = read_json("otr_visual_branch_r01")
    otr_prefix = read_json("otr_recording_prefix")
    otv = read_json("otv_firstboot")

    _add_document(catalog, "OT-index", "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/OT/索引.html", "OT 全篇索引")
    _add_document(catalog, "OTA-index", "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/OTA/索引.md", "OTA 全篇索引")
    _add_document(catalog, "NP-index", "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/NP/索引.md", "NP 全篇索引")
    _add_document(catalog, "OTR-index", "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/OTR/r02/路线与实录.md", "OTR 路线与实录稿")
    _add_document(catalog, "OTV-index", "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/OTV/README.md", "OTV 逐场索引")

    _add_work(catalog, "OT", "OT · 我们没有翅膀正篇", "公共剧情原位读本与本批原录路线。", "OT-index", "打开 OT 全篇索引",
              limitations=["当前原位实录索引接入五场、727 句；全篇索引仍可从此进入。"])
    _add_work(catalog, "OTA", "OTA · After Story 隼人篇", "主线学校分支与独立周末支线分开浏览。", "OTA-index", "打开 OTA 全篇索引",
              limitations=["19 场首帧均未定位。22/38 个首末声请求可证；7/18 个场间声窗可证。", "隐藏 53_1 未出现在当前主卷。"])
    _add_work(catalog, "NP", "NP · 涅布＊普拉斯明日香篇", "按现有路线实录连接 18 场导演稿和原片采样。", "NP-index", "打开 NP 全篇索引",
              limitations=["当前只实录 24 个 A04×A05 组合中的一个到结尾；其余 23 个未由本批原片覆盖。", "录像采样、可见原位锚与逐句画音匹配分开呈现。"])
    _add_work(catalog, "OTR", "OTR · R 版亚衣路线", "R 原录连续前缀、公共 OT 交叉锚及本次可见分支。", "OTR-index", "打开 OTR 路线稿",
              limitations=["只开放原片 0–5090 秒的固定前缀；5090 秒是后续菜单，选项后果未定位。", "未采用续扫器或已退役的未确认尾项；更晚录段仍待固定审查。"])
    _add_work(catalog, "OTV", "OTV · PSV 美咲篇", "独立首启录像只覆盖启动、开场与标题。", "OTV-index", "打开 OTV 逐场索引",
              limitations=["标题取样在 145 秒；M 正文和美咲线未录。静态 NoJump 路线不代表本次实录。"])

    _attach_product_model(catalog, r10)
    catalog["asset_query"] = INPUTS["asset_query"]

    # OT is consumed from r09 at runtime, never duplicated in the r11 source catalog.
    ot_route = _add_route(catalog, "OT", "OT-shared-opening", "OT 公共篇首原位实录索引",
                          "r09 已审原位读本中的 5 场、727 句；点击句锚进入原录字幕、首字或声起。",
                          status="accepted_line_reader")
    ot_work_scenes = {
        key: value for key, value in seek["scenes"].items()
        if key in {"OT:s01_01a.sob", "OT:s01_02a.sob", "OT:s01_02b.sob", "OT:s01_02c.sob", "OT:s01_02d1.sob"}
    }
    for key, value in ot_work_scenes.items():
        scene_key = key.split(":", 1)[1]
        scene = _add_scene(catalog, ot_route, scene_key, value["title"], status="727_line_index",
                           note="原场名和逐句记录来自固定 r09；视频位置按各句不同声画锚展示。")
        scene["director_href"] = value["director"]
        scene["chinese_href"] = value.get("chinese")
        scene["line_count"] = sum(1 for row in seek["rows"].values() if row["scene"] == key)
        scene["line_rows"] = [
            {"line": row["line"], "h462": row["h462"], "operand": row["operand"],
             "director_anchor": row["director_anchor"], "points": row["points"]}
            for row in seek["rows"].values() if row["scene"] == key
        ]
    ot_route["line_count"] = sum(len(catalog["scenes"][scene_id]["line_rows"]) for scene_id in ot_route["scene_ids"])

    # OTA media, scenes and old location jumps.
    ota_clips = {row["clip_id"]: row for row in ota_rows if row.get("record_type") == "clip"}
    ota_scene_rows = {row["scene"]: row for row in ota_rows if row.get("record_type") == "scene"}
    ota_media = {}
    for clip_id, row in ota_clips.items():
        media_id = f"OTA-{clip_id}"
        _add_media(catalog, media_id, row["clip_path"], root=row["capture_root"],
                   bytes_exact=int(row["media_bytes"]), digest=row["sha256"],
                   duration_s=float(row["duration_s"]),
                   description=f"OTA original capture {clip_id}")
        ota_media[clip_id] = media_id

    route_order = ota_boundaries["route_scene_order"]
    ota_routes = {
        "main-school": _add_route(catalog, "OTA", "OTA-main-school", "学校主线（连续主卷）",
                                  "连续主卷中的学校线；主卷尾的标题声单列为转场证据。",
                                  [ota_media["main-school"]]),
        "weekend-side": _add_route(catalog, "OTA", "OTA-weekend-side", "休日支线片段",
                                   "独立短卷，只覆盖 13_3c0 选择、13_3c2 与 13_3d 汇合；时间轴不与主卷拼接。",
                                   [ota_media["weekend-side"]]),
    }
    ota_scene_by_id = {}
    boundary_scene_map = {row["scene"]: row for row in ota_boundaries["scenes"]}
    for clip_id, route in ota_routes.items():
        ordered_scenes = route_order[clip_id]
        for key in ordered_scenes:
            edge = boundary_scene_map.get(key, {})
            jump = ota_scene_rows.get(key, {})
            r07_path = edge.get("r07_source", {}).get("path")
            md_path = Path(r07_path).with_suffix(".md") if r07_path else (
                Path("工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/OTA/ota-reading-r07/各场") / f"{key}.md")
            doc_id = _route_scene_doc_id("OTA", route["id"], key, md_path, catalog, f"OTA {key} 导演稿")
            title = _read_title(repo_path(md_path), jump.get("title", key), "OTA")
            scene = _add_scene(catalog, route, key, title, doc_id=doc_id, status="original_scene",
                               note="原片声锚只定位到请求声起；完整首帧未定位。")
            scene["jump_count"] = len(jump.get("anchors", []))
            scene["boundary"] = edge
            ota_scene_by_id[(clip_id, key)] = scene

    # Merge edge confirmations into existing request anchors by route + scene + UseID.
    ota_point_by_use = {}
    for row in ota_rows:
        if row.get("record_type") == "scene":
            scene_key = row["scene"]
            for ordinal, anchor in enumerate(row.get("anchors", []), 1):
                clip_id = anchor.get("clip_id")
                route = ota_routes.get(clip_id)
                if not route or (clip_id, scene_key) not in ota_scene_by_id:
                    continue
                scene = ota_scene_by_id[(clip_id, scene_key)]
                time_s = anchor.get("video_time_s")
                if time_s is None:
                    continue
                kind = anchor.get("kind", "sample")
                labels = {
                    "voice_match": "原片语音请求锚",
                    "visual_text_match": "画面/原文定位锚",
                    "bgm_match": "原片 BGM 锚",
                }
                use_id = anchor.get("use_id")
                point = _add_point(catalog, route, scene, ota_media[clip_id], time_s,
                                   label=f'{anchor.get("voice") or anchor.get("asset") or scene_key} · {ordinal}',
                                   kind=kind, status=str(anchor.get("status", "")),
                                   evidence=labels.get(kind, kind),
                                   source_ref={"index": "ota_jump_index", "scene": scene_key, "use_id": use_id,
                                               "voice": anchor.get("voice"), "tob_file": anchor.get("tob_file"),
                                               "original_text_byte": anchor.get("original_text_byte"),
                                               "scores": anchor.get("scores")})
                if use_id is not None:
                    ota_point_by_use[(clip_id, scene_key, int(use_id))] = point
        elif row.get("record_type") == "branch_visual_evidence":
            scene_key = row.get("scene")
            clip_id = row.get("clip_id")
            route = ota_routes.get(clip_id)
            scene = ota_scene_by_id.get((clip_id, scene_key))
            time_s = row.get("video_time_s")
            if route and time_s is not None:
                _add_point(catalog, route, scene, ota_media[clip_id], time_s,
                           label="分支画面观察", kind="branch_visual",
                           status=str(row.get("status", "observed")),
                           evidence=str(row.get("observation", "原片分支画面；不作为语音锚。")),
                           source_ref={"index": "ota_jump_index", "record_type": "branch_visual_evidence",
                                       "scene": scene_key, "row": row})

    confirmed_edge_requests = set()
    for scene_row in ota_boundaries["scenes"]:
        clip_id, scene_key = scene_row["route_clip_id"], scene_row["scene"]
        route = ota_routes.get(clip_id)
        scene = ota_scene_by_id.get((clip_id, scene_key))
        if not route or not scene:
            continue
        edge_statuses = {}
        for edge_name in ("first_audible_request_edge", "last_audible_request_edge"):
            edge = scene_row.get(edge_name, {})
            confirmed = edge.get("confirmed_boundary_call")
            requested = edge.get("requested_boundary_call", {})
            edge_key = edge.get("edge", "first" if edge_name.startswith("first") else "last")
            edge_statuses[edge_key] = {
                "requested_voice": requested.get("voice"),
                "requested_use_id": requested.get("use_id"),
                "confirmed_voice": confirmed.get("voice") if confirmed else None,
                "confirmed_use_id": confirmed.get("use_id") if confirmed else None,
                "time_s": confirmed.get("matched_audio_onset_s") if confirmed else None,
                "status": edge.get("status", "unconfirmed"),
            }
            if not confirmed:
                continue
            time_s = confirmed.get("matched_audio_onset_s")
            if time_s is None:
                continue
            use_id = int(confirmed["use_id"])
            confirmed_edge_requests.add((scene_key, edge_key, use_id))
            key = (clip_id, scene_key, use_id)
            prior = ota_point_by_use.get(key)
            edge_observation = {
                "time_s": float(time_s),
                "voice": confirmed.get("voice"),
                "use_id": use_id,
                "edge": edge_key,
                "status": edge.get("status", ""),
                "scores": confirmed.get("window_scores", []),
            }
            if prior:
                prior["alternate_observations"].append(edge_observation)
                prior["source_ref"]["boundary_confirmed"] = True
            else:
                point = _add_point(catalog, route, scene, ota_media[clip_id], time_s,
                                   label=f'{edge_key} 声请求 · {confirmed.get("voice")}',
                                   kind="scene_edge_voice", status=edge.get("status", ""),
                                   evidence="场边界双窗声起；不是首帧或画面切点。",
                                   source_ref={"index": "ota_scene_boundaries", "scene": scene_key,
                                               "edge": edge_key, "voice": confirmed.get("voice"),
                                               "use_id": use_id, "scores": confirmed.get("window_scores", [])})
                ota_point_by_use[key] = point
        scene["boundary"]["edge_statuses"] = edge_statuses
        scene["boundary"]["first_frame_resolved"] = bool(
            ota_boundaries.get("coverage", {}).get("full_scene_first_rendered_frame_resolved", 0))

    for transition in ota_boundaries.get("transitions", []):
        route = ota_routes.get(transition.get("clip_id"))
        if route:
            route["transitions"].append(transition)
    main_route = ota_routes["main-school"]
    title_scene = _add_scene(catalog, main_route, "title.sob", "片尾标题与 BGM",
                             status="title_audio_sample",
                             note="BGM89A/B 锚；标题声位置不代表本篇最后一个可见画面。")
    for index, anchor in enumerate(ota_scene_rows.get("title.sob", {}).get("anchors", []), 1):
        time_s = anchor.get("video_time_s")
        if time_s is not None:
            _add_point(catalog, main_route, title_scene, ota_media["main-school"], time_s,
                       label=f'{anchor.get("asset", "title BGM")} · {index}',
                       kind="bgm_match", status=str(anchor.get("status", "")),
                       evidence="原片标题处 BGM 匹配；保留该点的来源证据等级。",
                       source_ref={"index": "ota_jump_index", "scene": "title.sob",
                                   "use_id": anchor.get("use_id"), "asset": anchor.get("asset"),
                                   "source_site": anchor.get("source_site"), "scores": anchor.get("scores")})
    main_route["notes"].append(
        "53_1 隐藏终幕未在当前主卷实录；详见总交接中的私档续录入口。")
    handoff = _add_document(
        catalog, "OTA-hidden-ending-handoff",
        "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/跨源对照/五源制作与验收交接-20261128.md",
        "隼人隐藏终幕私档续录交接")
    catalog["works"]["OTA"]["supplement_doc_ids"] = [handoff]
    main_route["legacy_jump_count"] = sum(
        len(row.get("anchors", [])) for row in ota_rows if row.get("record_type") == "scene"
    ) + sum(1 for row in ota_rows if row.get("record_type") == "branch_visual_evidence")
    main_route["coverage"] = ota_boundaries["coverage"]
    main_route["confirmed_edge_count"] = len(confirmed_edge_requests)

    # NP uses the authored route order plus its separately classified video samples.
    np_media = {}
    for recording in np_map["recordings"]:
        media_id = f'NP-{recording["id"]}'
        _add_media(catalog, media_id, recording["path"], bytes_exact=int(recording["bytes"]),
                   digest=recording["sha256"], duration_s=float(recording["container_duration_s"]),
                   description=f'NP v1.01 original capture {recording["id"]}')
        np_media[recording["id"]] = media_id
    np_route = _add_route(catalog, "NP", "NP-asuka-observed-route", "明日香短篇 · 已录一条路线",
                          "沿 r12 实录路线；21 组采样分开于 18 个导演稿场次。1654 秒为无字幕礼物 CG，1665 秒行锚待勘误复审。",
                          list(np_media.values()))
    np_scene_by_key = {}
    map_file = input_path("np_route_map")
    map_base = map_file.parent
    for scene_key, paths in np_map["director_scene_map"].items():
        doc_rel = (map_base / paths["read"]).resolve()
        if not doc_rel.is_relative_to(REPO_ROOT.resolve()):
            raise ValueError(f"NP manuscript escaped project root: {scene_key}")
        doc_id = _route_scene_doc_id("NP", np_route["id"], scene_key, doc_rel, catalog,
                                     f"NP {scene_key} 导演稿")
        title = _read_title(doc_rel, f"明日香篇 · {scene_key}", "NP")
        scene = _add_scene(catalog, np_route, scene_key, title, doc_id=doc_id,
                           status="director_scene", note="本场稿可查；实录样本另列，不把采样绑定为逐句画音。")
        scene["source_anchors"] = np_map.get("source_anchors", {}).get(scene_key, [])
        np_scene_by_key[scene_key] = scene

    comparison_by_time = {
        round(float(row["video_time_s"]), 3): row
        for row in np_pixel.get("comparisons", [])
    }
    np_points_by_recording_time = {}
    for group in np_map["timeline"]:
        recording_id = group["recording_id"]
        media_id = np_media[recording_id]
        scene_keys = set()
        for item in group.get("scene_path", []) or []:
            key = item.lower() if item.lower() in np_scene_by_key else item
            if key in np_scene_by_key:
                scene_keys.add(key)
        for anchor in group.get("visible_anchors", []) or ([group["visible_anchor"]] if group.get("visible_anchor") else []):
            match = re.match(r"([^:]+):", anchor)
            if match and match.group(1) in np_scene_by_key:
                scene_keys.add(match.group(1))
        for time_s in group.get("samples_s", []):
            second = float(time_s)
            key = (recording_id, round(second, 3))
            existing = np_points_by_recording_time.get(key)
            summary = str(group.get("observed") or group["id"])
            if existing:
                if group["id"] not in existing["group_ids"]:
                    existing["group_ids"].append(group["id"])
                    existing["evidence"] += f"；{summary}"
                for scene_key in scene_keys:
                    target_scene = np_scene_by_key.get(scene_key)
                    if target_scene and existing["scene_id"] is None:
                        existing["scene_id"] = target_scene["id"]
                        target_scene["point_ids"].append(existing["id"])
                continue
            special_note = ""
            status = "in_scene_sample"
            kind = "video_sample"
            label = f'{group["id"]} · {second:g}s'
            if abs(second - 1654.0) < 0.001:
                special_note = "礼物 CG 画面抽样；此帧无字幕，不配对任何原句。"
                status = "visual_sample_no_subtitle"
                kind = "visual_sample"
                label = "礼物 CG · 无字幕"
            elif abs(second - 1665.0) < 0.001:
                special_note = "存在原文字样抽样；与具体原位的配对待勘误复审，当前不链接台词。"
                status = "text_sample_line_match_pending_erratum"
                kind = "text_sample_pending"
                label = "原文字样抽样 · 行锚待复审"
            pixel = comparison_by_time.get(round(second, 3))
            if pixel:
                special_note = (special_note + " " if special_note else "") + pixel["interpretation"]
                status = "r12a_pixel_sample"
            # A group-level sample has no exact dialogue line even when the source map lists nearby visible anchors.
            scene = np_scene_by_key.get(next(iter(sorted(scene_keys)), ""))
            point = _add_point(catalog, np_route, scene, media_id, second,
                               label=label, kind=kind, status=status,
                               evidence=(special_note or summary) +
                                        "（原片场内采样；不是该场首帧，也不是逐句声画匹配。）",
                               source_ref={"index": "np_route_map", "group_id": group["id"],
                                           "visible_anchors": group.get("visible_anchors") or
                                           ([group.get("visible_anchor")] if group.get("visible_anchor") else []),
                                           "scene_path": group.get("scene_path", []),
                                           "recording_id": recording_id,
                                           "r12a_comparison": pixel})
            point["group_ids"] = [group["id"]]
            np_points_by_recording_time[key] = point
    corrected_np_times = []
    for frame in np_frame_correction["corrected_frames"]:
        second = float(frame["media_offset_s"])
        key = (np_frame_correction["recording"]["id"], round(second, 3))
        scene_key = str(frame.get("scene", "a06_b4")).lower()
        scene = np_scene_by_key.get(scene_key)
        point = np_points_by_recording_time.get(key)
        exact_label = (f'A06_B4 seq{frame["original_seq"]} · {second:g}s'
                       if frame.get("original_seq") is not None else
                       f'A06_B4 礼物 CG 空对白框 · {second:g}s')
        if point is None:
            point = _add_point(catalog, np_route, scene, np_media[key[0]], second,
                               label=exact_label,
                               kind="reviewed_exact_pts", status="reviewed_exact_pts",
                               evidence=str(frame["visible"]),
                               source_ref={"index": "np_r02_frame_correction"},
                               frame_pts=int(frame["stream_pts"]))
            np_points_by_recording_time[key] = point
        else:
            point["label"] = exact_label
            point["kind"] = "reviewed_exact_pts"
            point["status"] = "reviewed_exact_pts"
            point["evidence"] = str(frame["visible"])
            point["scene_id"] = scene["id"] if scene else point["scene_id"]
            point["scene_key"] = scene_key if scene else point["scene_key"]
            point["frame_pts"] = int(frame["stream_pts"])
            if scene and point["id"] not in scene["point_ids"]:
                scene["point_ids"].append(point["id"])
        point["source_ref"]["r02_frame_correction"] = {
            "stream_pts": frame["stream_pts"],
            "original_seq": frame.get("original_seq"),
            "code": frame.get("CODE"),
            "file": frame.get("FILE"),
            "use_id": frame.get("use_id"),
            "dynamic_face_use_ids": frame.get("dynamic_face_use_ids"),
            "original_line_association": frame.get("original_line_association"),
            "frame_sha256": frame.get("frame_sha256"),
        }
        point["frame_pts"] = int(frame["stream_pts"])
        if frame.get("original_seq") == 5:
            point["evidence"] += " UseID 718280 只证明该原位登记了动态脸请求，不证明此帧实际选中了哪张脸。"
        elif frame.get("original_seq") == 11:
            point["evidence"] += " 此原位没有动态脸用点；这不表示该句没有语音。"
        corrected_np_times.append(second)
    np_route["timeline_group_count"] = len(np_map["timeline"])
    np_route["source_choice_boundaries"] = np_map.get("choice_boundaries", [])
    np_route["r12a_pixel_review"] = {
        "path": INPUTS["inputs"]["np_r12a_pixel_review"]["path"],
        "scope": "只核该组尾图像素样本；其他时间点维持原证据等级。",
    }
    np_route["r02_frame_correction"] = {
        "path": INPUTS["inputs"]["np_r02_frame_correction"]["path"],
        "review": INPUTS["inputs"]["np_r02_frame_correction"]["review"],
        "times_s": corrected_np_times,
        "scope": "只确认 A06_B4 的五个 PTS 与画面/seq 关联；不把样本数组与 r12 锚点数组逐项配对。",
    }

    # OTR covers two reviewed batches on one still-growing reel, but only its accepted 5090-second prefix.
    otr_recording = read_json("otr_recording_prefix")["recording"]
    otr_path = repo_path(INPUTS["inputs"]["otr_recording_prefix"]["recording_path"])
    otr_media = "OTR-fixed-prefix"
    _add_media(catalog, otr_media, otr_path, root=REPO_ROOT / "临时/FIVE-SEM-20261128-godot-cues/ot-original-capture-r01",
               bytes_floor=int(INPUTS["inputs"]["otr_recording_prefix"]["minimum_prefix_bytes"]),
               duration_s=float(otr_recording["stable_prefix_after_s"]),
               max_time_s=float(INPUTS["inputs"]["otr_recording_prefix"]["fixed_visible_through_s"]),
               dynamic_prefix=True,
               description="OTR continuously growing original recording; r11 exposes only the fixed reviewed interval.")
    otr_route = _add_route(catalog, "OTR", "OTR-ai-fixed-prefix", "亚衣路线 · 已审连续录像前缀",
                           "同一 R 原录按源内时间顺序；当前可见上限 5090 秒，5090 秒处只确认到菜单。",
                           [otr_media], status="accepted_fixed_prefix")
    otr_doc = "OTR-index"
    otr_scene_rows = {}
    otr_scene_order = []
    for row in otr_first + otr_scene_voice:
        scene_key = row["source_scene"]
        if scene_key not in otr_scene_rows:
            otr_scene_order.append(scene_key)
            otr_scene_rows[scene_key] = []
        otr_scene_rows[scene_key].append(row)
    for visual_scene in ("S01_02D1",):
        if visual_scene not in otr_scene_rows:
            otr_scene_order.append(visual_scene)
            otr_scene_rows[visual_scene] = []
    otr_scenes = {}
    for scene_key in otr_scene_order:
        note = ("本段在所选原录中以无声画面出现；独立审查确认 D1 为实际选中分支。"
                if scene_key == "S01_02D1" else
                "仅含下列原录声锚；不代表该场全部台词或第一渲染帧。")
        scene = _add_scene(catalog, otr_route, scene_key, f"亚衣路线 · {scene_key}",
                           doc_id=otr_doc, status="accepted_voice_or_visual_sample", note=note)
        otr_scenes[scene_key] = scene
    for row in otr_first + otr_scene_voice:
        scene_key = row["source_scene"]
        scene = otr_scenes[scene_key]
        point = _add_point(catalog, otr_route, scene, otr_media, row["video_time_s"],
                           label=f'{row["voice"]} · {row["shared_ot_line_id"]}',
                           kind="voice_onset", status="two_window_confirmed",
                           evidence=str(row.get("evidence", "OTR 原录双窗声起确认。")),
                           source_ref={"index": "otr_voice_r01" if row in otr_first else "otr_scene_voice_r01",
                                       "source_scene": scene_key, "voice": row["voice"],
                                       "r_call_site_byte": row["r_original_call_site"],
                                       "r_body_byte_range": row["r_body_byte_range_half_open"],
                                       "text_ja": row["r_body_text_jp"],
                                       "shared_ot_scene": row["shared_ot_scene"],
                                       "shared_ot_line_id": row["shared_ot_line_id"],
                                       "shared_ot_use_id": row.get("shared_ot_use_id"),
                                       "scores": row.get("two_window_scores")})
        point["shared_ot_scene"] = row["shared_ot_scene"]
        point["shared_ot_line_id"] = row["shared_ot_line_id"]
    for frame in otr_visual.get("frames", []):
        time_s = float(frame["video_time_s"])
        if time_s > float(INPUTS["inputs"]["otr_recording_prefix"]["fixed_visible_through_s"]):
            continue
        if 3000.0 <= time_s < 3100.0:
            scene_key = "S01_02C"
        elif 3100.0 <= time_s < 4000.0:
            scene_key = "S01_02D1"
        else:
            scene_key = None
        scene = otr_scenes.get(scene_key) if scene_key else None
        status = "menu_outcome_unresolved" if abs(time_s - 5090.0) < 0.001 else "reviewed_visual_branch_evidence"
        _add_point(catalog, otr_route, scene, otr_media, time_s,
                   label=f'{frame["observation"]} · {time_s:g}s',
                   kind="visual_branch_frame", status=status,
                   evidence=str(frame["observation"]) +
                            ("；后续选择结果未定位。" if status == "menu_outcome_unresolved" else
                             "；该画面证据不表示有台词或声音。"),
                   source_ref={"index": "otr_visual_branch_r01", "frame": frame})
    otr_route["branch_findings"] = otr_visual.get("branch_findings", [])
    otr_route["notes"].extend([
        "D1 独有画面已审；两个未选备选路线不由本卷覆盖。",
        "后续路线入口仍可从 OTR 路线稿与完整源索引查询；本页面不导入待审续扫结果。",
    ])

    # OTV first boot is a short fixed recording; the route model stays in a separate static section.
    otv_record = otv["recording"]
    otv_root = REPO_ROOT / "临时/FIVE-SEM-20261128-godot-cues/ot-original-capture-r01/otv-firstboot"
    otv_media = "OTV-firstboot"
    _add_media(catalog, otv_media, otv_root / otv_record["path"], root=otv_root,
               bytes_exact=int(otv_record["bytes"]), digest=otv_record["sha256"],
               duration_s=float(otv_record["duration_seconds"]),
               description="OTV firstboot title/opening original capture")
    otv_route = _add_route(catalog, "OTV", "OTV-firstboot-title", "初次启动与开篇标题",
                           "已观察启动、空存档提示、系统存档、开场影片和标题；标题抽样位于 145 秒。",
                           [otv_media], status="partial_firstboot")
    opening_doc = _add_document(catalog, "OTV-opening-index",
                                "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/OTV/README.md",
                                "OTV 开篇索引")
    opening_scene = _add_scene(catalog, otv_route, "boot-and-opening",
                               "开机、空存档提示、开场影片", doc_id=opening_doc,
                               status="observed_without_edge_timepoints",
                               note="本片观察到这些阶段，但未为各阶段判定独立的第一帧时间。")
    title_doc = _add_document(catalog, "OTV-title-index",
                              "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/OTV/README.md",
                              "OTV 标题页参照")
    title_scene = _add_scene(catalog, otv_route, "title", "原标题画面（145 秒样本）",
                             doc_id=title_doc, status="title_frame_sample",
                             note="只证明此时的原标题画面，不表示故事正文已进入。")
    _add_point(catalog, otv_route, title_scene, otv_media, otv_record["verification"]["title_sample_seconds"],
               label="原标题 · 145s", kind="title_frame", status="reviewed_title_sample",
               evidence="首启固定录像中原标题取样；正文及美咲路线在本轮未录。",
               source_ref={"index": "otv_firstboot", "title_sample_seconds": otv_record["verification"]["title_sample_seconds"]})
    otv_route["notes"].append("本批实录没有 M 正文或美咲线内容；之后章节可由 r10 静态路由与 OTV 逐场稿查询。")
    otv_route["static_route_model"] = catalog["works"]["OTV"]["model"]

    # Bind source documents and static-route entry context for all work pages.
    _attach_product_model(catalog, r10)
    if source_rows is not None:
        _attach_r05_asset_keys(catalog, source_rows)
        catalog["works"]["OTV"]["model"]["scene_asset_keys"] = {
            str(node).split(":", 1)[-1]: catalog["asset_keys"].get(
                ("OTV", str(node).split(":", 1)[-1]))
            for node in catalog["works"]["OTV"]["model"].get("route", [])
        }
    catalog["capture_index_rows"] = len(capture_index)
    catalog["np_r12a_recording"] = np_pixel["recording"]["path_from_project_root"]
    catalog["ota_boundary_confirmed"] = len(confirmed_edge_requests)
    catalog["otv_scope"] = otv["observation"]
    catalog["input_hashes"] = {
        name: entry["sha256"] for name, entry in INPUTS["inputs"].items()
    }
    catalog["evidence_review_refs"] = {
        name: entry.get("review") for name, entry in INPUTS["inputs"].items() if entry.get("review")
    }
    return catalog
