"""r13 isolated reader wrapper: r08 assets and the fixed original-evidence API."""

from __future__ import annotations

import hashlib
import html
import importlib.util
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit


HERE = Path(__file__).resolve().parent
REPO_ROOT = next(parent for parent in HERE.parents if (parent / "Galgame.md").is_file())
INPUTS = json.loads((HERE / "发行输入.json").read_text(encoding="utf-8-sig"))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _verify_file(path: Path, expected: str, label: str) -> None:
    observed = _sha(path)
    if observed != expected.lower():
        raise ValueError(f"Pinned {label} changed: {observed} != {expected}")


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load pinned module: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


R12_DIR = REPO_ROOT / INPUTS["r12"]["directory"]
R12_RECEIPT = R12_DIR / "固定回执.json"
_verify_file(R12_RECEIPT, INPUTS["r12"]["fixed_receipt_sha256"], "r12 receipt")
_r12_receipt = json.loads(R12_RECEIPT.read_text(encoding="utf-8-sig"))
for _name, _expected in _r12_receipt["outputs_sha256"].items():
    _verify_file(R12_DIR / _name, _expected, f"r12 output {_name}")

R08_DIR = REPO_ROOT / INPUTS["r08"]["directory"]
R08_MANIFEST_PATH = R08_DIR / "manifest.json"
R08_MANIFEST = json.loads(R08_MANIFEST_PATH.read_text(encoding="utf-8-sig"))
for _path, _expected, _label in (
    (R08_DIR / "catalog.sqlite3", INPUTS["r08"]["catalog_sha256"], "r08 catalog"),
    (R08_MANIFEST_PATH, INPUTS["r08"]["manifest_sha256"], "r08 manifest"),
    (R08_DIR / "service-catalog.sqlite3", INPUTS["r08"]["service_catalog_sha256"], "r08 service catalog"),
    (R08_DIR / "service_library.py", INPUTS["r08"]["service_library_sha256"], "r08 service library"),
    (R08_DIR / "verification.json", INPUTS["r08"]["verification_sha256"], "r08 verification"),
):
    _verify_file(_path, _expected, _label)
if R08_MANIFEST.get("catalog_sha256") != INPUTS["r08"]["catalog_sha256"]:
    raise ValueError("r08 manifest does not name the pinned catalog")
if R08_MANIFEST.get("service_catalog_sha256") != INPUTS["r08"]["service_catalog_sha256"]:
    raise ValueError("r08 manifest does not name the pinned service catalog")
if R08_MANIFEST.get("reader_sha256") != INPUTS["r08"]["service_library_sha256"]:
    raise ValueError("r08 manifest does not name the pinned reader")

R08_LIBRARY_MODULE = _load_module("r13_r08_service_library", R08_DIR / "service_library.py")
R08Library = R08_LIBRARY_MODULE.Library

_R08_REVIEW_PATH = REPO_ROOT / INPUTS["r08"]["independent_review"]
_verify_file(_R08_REVIEW_PATH, INPUTS["r08"]["independent_review_sha256"], "r08 independent review")

EVIDENCE_DIR = REPO_ROOT / INPUTS["original_evidence"]["directory"]
_verify_file(EVIDENCE_DIR / "original_evidence_api.py",
             INPUTS["original_evidence"]["api_sha256"], "original evidence API")
_verify_file(EVIDENCE_DIR / "原录证据-r01.jsonl",
             INPUTS["original_evidence"]["index_sha256"], "original evidence index")
_verify_file(EVIDENCE_DIR / "manifest-r01.json",
             INPUTS["original_evidence"]["manifest_sha256"], "original evidence manifest")
_verify_file(EVIDENCE_DIR / "coverage-r01.json",
             INPUTS["original_evidence"]["coverage_sha256"], "original evidence coverage")
_EVIDENCE_REVIEW_PATH = REPO_ROOT / INPUTS["original_evidence"]["independent_review"]
_verify_file(_EVIDENCE_REVIEW_PATH,
             INPUTS["original_evidence"]["independent_review_sha256"], "original evidence independent review")
_evidence_module = _load_module("r13_original_evidence_api", EVIDENCE_DIR / "original_evidence_api.py")
OriginalEvidenceIndex = _evidence_module.OriginalEvidenceIndex
EVIDENCE_INDEX = OriginalEvidenceIndex(EVIDENCE_DIR, verify_hashes=True)
if EVIDENCE_INDEX.manifest.get("status") != INPUTS["original_evidence"]["upstream_status"]:
    raise ValueError("Original evidence upstream review state changed")
if INPUTS["original_evidence"]["review_result"] != \
        "conditional_pass_with_scene_candidate_and_recording_count_constraints":
    raise ValueError("Original evidence review constraints changed")
EVIDENCE_INVENTORY_REFERENCES = len(EVIDENCE_INDEX.recordings)
EVIDENCE_USED_RECORDINGS = len({
    row["recording_id"] for row in EVIDENCE_INDEX.rows
    if row.get("jumpable") and row.get("recording_id")
})

R12 = _load_module("r13_fixed_r12_reader", R12_DIR / "reader_server.py")
R11 = R12.r11
R06 = R12._R06

# R12 remains the frozen route/film/page implementation. Its active media
# resolver is redirected in memory to r08; no origin overlay is applied.
R11.R07_DIR = R08_DIR
R11.R07_INFO = {
    "directory": INPUTS["r08"]["directory"],
    "manifest_sha256": INPUTS["r08"]["manifest_sha256"],
    "catalog_sha256": INPUTS["r08"]["catalog_sha256"],
    "service_catalog_sha256": INPUTS["r08"]["service_catalog_sha256"],
}
R11.R07Library = R08Library
R11.ASSET_QUERY_VERSION = "r08"
R11.ASSET_QUERY = {**R11.ASSET_QUERY, "active_version": "r08"}
R11._R07_SCENE_NAMES = {}

_NATIVE_PAGE = R11._page
_NATIVE_ASSETS_VIEW = R11.assets_view
_NATIVE_SERVICES_VIEW = R11.services_view
_NATIVE_ASSET_CALL_CARD = R12._NATIVE_ASSET_CALL_CARD
_FLOW_URL_PATH = R12._FLOW_URL_PATH
_FLOW_NODE_SUMMARY = R12._FLOW_NODE_SUMMARY
_ASSET_ANCHOR = R12._ASSET_ANCHOR


def _esc(value) -> str:
    return html.escape(str(value), quote=True)


def _readbook_evidence_url(source: str = "", scene: str = "", **extra) -> str:
    fields = {}
    if source:
        fields["source"] = source
    if scene:
        fields["scene"] = scene
    fields.update({key: value for key, value in extra.items() if value not in (None, "")})
    return R11.href("/original-evidence", **fields)


def _nav_link(url: str, label: str, role: str) -> str:
    return f'<a data-nav="{_esc(role)}" href="{_esc(url)}">{_esc(label)}</a>'


def _r08_page(title: str, body: str, navigation: str = "") -> str:
    evidence = R11._link(_readbook_evidence_url(), "五源原作实录查询", "original-evidence-index")
    suffix = ((" · " + evidence) if navigation else evidence)
    return _NATIVE_PAGE(title, body, navigation + suffix).replace("r07", "r08")


def _route_nav(markup: str) -> str:
    links = (
        R11._link(R11.href("/routes"), "五源原片路线 r11", "original-route-index")
        + " · " + R11._link(R11.href("/asset-checks"), "r08 素材入口核验", "asset-checks")
        + " · " + R11._link(R11.href("/services"), "r08 服务库查询", "asset-services")
        + " · " + R11._link(_readbook_evidence_url(), "五源原作实录查询", "original-evidence-index")
    )
    if "</nav>" in markup:
        return markup.replace("</nav>", links + "</nav>", 1)
    return markup + "<p>" + links + "</p>"


def _work_scene(row: dict) -> tuple[str, str]:
    key = str(row.get("key", ""))
    work, separator, scene = key.partition(":")
    if not separator or work not in {"OT", "OTA", "OTR", "OTV", "NP"}:
        return "", ""
    return work, scene


def _rewritten_asset_links(markup: str, row: dict | None) -> tuple[str, int]:
    if not row:
        return markup, 0
    work, scene = _work_scene(row)
    if not work:
        return markup, 0

    def replace(match: re.Match) -> str:
        old_url = html.unescape(match.group("href"))
        old_fragment = urlsplit(old_url).fragment
        call = quote(old_fragment.removeprefix("call-"), safe="") if old_fragment.startswith("call-") else ""
        fields = {"work": work, "key": scene, "version": "r08"}
        if call:
            fields["use"] = old_fragment.removeprefix("call-")
        active = _nav_link(R11.href("/assets", **fields), "本场素材库 r08", "assets")
        historical = (f'<a data-nav="legacy-r05-assets" href="{_esc(old_url)}">'
                      'r05 历史素材页</a>')
        evidence = _nav_link(_readbook_evidence_url(work, scene),
                             "原作实录查询", "original-evidence")
        return active + " · " + historical + " · " + evidence

    return _ASSET_ANCHOR.subn(replace, markup)


def nav_for_source(index, row=None, source=None):
    markup = R12._NATIVE_R11_NAV(index, row, source)
    if row:
        markup, replaced = _rewritten_asset_links(markup, row)
        if replaced != 1:
            raise ValueError(f"Expected one existing r05 asset anchor for {row.get('key')}; found {replaced}")
    return markup


def _patched_r06_nav(index, row=None, source=None):
    markup = R12._NATIVE_R06_NAV(index, row, source)
    markup, replaced = _rewritten_asset_links(markup, row)
    if row and replaced != 1:
        raise ValueError(f"Expected one existing r05 asset anchor for {row.get('key')}; found {replaced}")
    return markup


def _directory_asset_links(rows) -> str:
    items = rows.values() if isinstance(rows, dict) else rows
    ordered = sorted(items, key=lambda row: (str(row.get("key", "")).split(":", 1)[0],
                                              str(row.get("key", ""))))
    output = []
    for row in ordered:
        work, scene = _work_scene(row)
        if not work:
            continue
        active = R11.href("/assets", work=work, key=scene, version="r08")
        historical = "/_r05_assets?scene=" + quote(str(row["key"]), safe="")
        evidence = _readbook_evidence_url(work, scene)
        label = f'{work} · {row.get("title", row["key"])} · {row["key"]}'
        output.append(
            f'<li>{_esc(label)} · '
            f'<a data-nav="assets" href="{_esc(active)}">本场素材库 r08</a> · '
            f'<a data-nav="legacy-r05-assets" href="{_esc(historical)}">r05 历史素材页</a> · '
            f'<a data-nav="original-evidence" href="{_esc(evidence)}">原作实录查询</a></li>'
        )
    return (
        '<details id="r13-scene-assets"><summary>722 场同场素材与原录入口（r08 为当前素材入口，r05 为历史查询）</summary>'
        '<ul>' + "".join(output) + '</ul></details>'
    )


def _append_directory_assets(markup: str, rows, query) -> str:
    if not query and 'id="r13-scene-assets"' not in markup:
        section = _directory_asset_links(rows)
        if "</main>" in markup:
            markup = markup.replace("</main>", section + "</main>", 1)
        else:
            markup += section
    return markup


def _flowchart_markup(rows) -> bytes:
    items = rows.values() if isinstance(rows, dict) else rows
    by_key = {str(row.get("key", "")): row for row in items}
    markup = R12._FLOW_FILE.read_text(encoding="utf-8")
    injected = 0

    def add_links(match: re.Match) -> str:
        nonlocal injected
        key = html.unescape(match.group("key"))
        node = html.unescape(match.group("node"))
        row = by_key.get(key)
        if row is None or node != key:
            return match.group(0)
        work, scene = _work_scene(row)
        if not work:
            return match.group(0)
        active = R11.href("/assets", work=work, key=scene, version="r08")
        historical = "/_r05_assets?scene=" + quote(key, safe="")
        evidence = _readbook_evidence_url(work, scene)
        links = (
            '<div class="r13-scene-assets">同场入口：'
            + _nav_link(active, "本场素材库 r08", "assets")
            + ' · <a data-nav="legacy-r05-assets" href="' + _esc(historical) + '">r05 历史素材页</a>'
            + ' · ' + _nav_link(evidence, "原作实录查询", "original-evidence")
            + '</div>'
        )
        injected += 1
        return match.group(0) + links

    output = _FLOW_NODE_SUMMARY.sub(add_links, markup)
    if injected != len(by_key):
        raise ValueError(f"Expected r08/evidence flowchart links for {len(by_key)} scenes; found {injected}")
    return output.encode("utf-8")


def _patched_asset_call_card(library, raw) -> str:
    markup = _NATIVE_ASSET_CALL_CARD(library, raw).replace("r07", "r08")
    marker = '<p>原资源名：'
    note = ('<p>原资源名是原调用别名证据；实际取件以 r08 规范实体和下方 Library.resolve 文件路径为准。</p>')
    if marker in markup and note not in markup:
        markup = markup.replace(marker, note + marker, 1)
    return markup


def _assets_view(work: str, scene_key: str, *, call_id: str = "", use_filter: str = "", offset: int = 0) -> str:
    return _NATIVE_ASSETS_VIEW(work, scene_key, call_id=call_id,
                               use_filter=use_filter, offset=offset).replace("r07", "r08")


def _services_view(binding: str = "", service: str = "", locator_json: str = "") -> str:
    return _NATIVE_SERVICES_VIEW(binding, service, locator_json).replace("r07", "r08")


def _asset_checks_view() -> str:
    body = (
        '<h1>r08 统一素材库入口</h1>'
        '<p>本读本候选固定读取统一取件-r08 的 catalog.sqlite3、service-catalog.sqlite3 与 objects/。'
        '普通调用、服务字段、动态条件、影片调用和打包 API 共用此 Library；OTA 原点直接来自 r08 调用几何，'
        '页面不再叠加 r12 的原点覆盖层。</p>'
        f'<dl><dt>catalog SHA-256</dt><dd><code>{INPUTS["r08"]["catalog_sha256"]}</code></dd>'
        f'<dt>manifest SHA-256</dt><dd><code>{INPUTS["r08"]["manifest_sha256"]}</code></dd>'
        f'<dt>服务库 SHA-256</dt><dd><code>{INPUTS["r08"]["service_catalog_sha256"]}</code></dd>'
        f'<dt>读取器 SHA-256</dt><dd><code>{INPUTS["r08"]["service_library_sha256"]}</code></dd>'
        f'<dt>当前物理根目录</dt><dd><code>{_esc(R08_DIR)}</code></dd>'
        f'<dt>清单媒体对象数</dt><dd>{_esc(R08_MANIFEST["counts"]["r08_total_media_objects"])}</dd></dl>'
        '<p>r08 固定包的独立审查结论为通过，可接入下一版普通读本；此页仍是 r13 隔离候选。'
        '原资源别名用于追溯，不作为旧文件路径读取。原场画面实播、原游戏资源加载和安装切换仍须另行验收。</p>'
        f'<p><a href="{_esc(R11.r09.base.to_url(_R08_REVIEW_PATH))}">查看 r08 独立审查记录</a></p>'
        '<h2>实际影片调用入口</h2><ul>'
        f'<li><a href="{_esc(R11.href("/assets", call="index:1112", version="r08"))}">OT OP1 UseID 1112</a></li>'
        f'<li><a href="{_esc(R11.href("/assets", call="index:82041", version="r08"))}">OTA OP UseID 82041</a></li>'
        f'<li><a href="{_esc(R11.href("/assets", call="index:556880", version="r08"))}">OTV ED 美咲 UseID 556880</a></li>'
        '</ul>'
    )
    return _r08_page("r08 统一素材库核验", body)


def _scene_for_evidence(source: str, scene: str) -> str:
    value = str(scene or "").strip().replace("\\", "/")
    if source == "NP" and ":" in value:
        value = value.rsplit(":", 1)[-1]
    if source == "OTR" and value.casefold().endswith(".tob"):
        value = value[:-4]
    return value


def _evidence_detail(row: dict) -> str:
    status = row.get("evidence_status") or "unlabeled"
    relation = row.get("evidence_relation") or "no relation statement"
    point_kind = row.get("point_kind") or ""
    anchor = json.dumps(row.get("source_anchor") or {}, ensure_ascii=False, indent=2)
    candidates = row.get("scene_candidates") or []
    provenance = row.get("provenance") or []
    provenance_html = "<ul>" + "".join(
        f'<li>{_esc(ref.get("input_id", ""))} · {_esc(ref.get("record_id", ""))} · '
        f'<code>{_esc(ref.get("path") or ref.get("review_path") or "")}</code> · '
        f'{_esc(ref.get("sha256") or ref.get("review_sha256") or "")}</li>'
        for ref in provenance
    ) + "</ul>" if provenance else '<p class="muted">该记录没有单独 provenance 行。</p>'
    if row.get("jumpable"):
        jump = EVIDENCE_INDEX.jump_spec(row)
        pts = float(jump["video_time_s"])
        time_text = f'{pts:.6f} s'
        args_url = R11.href("/original-evidence-args", record=row["record_id"])
        media = (
            f'<p>分卷录像：<code>{_esc(jump["recording_id"])}</code> · '
            f'本文件 PTS <code>{time_text}</code> · 时基：{_esc(jump.get("time_basis") or "未登记")}</p>'
            f'<p>原录像：<code>{_esc(jump["recording_path"])}</code></p>'
            f'<p><a data-role="evidence-args" href="{_esc(args_url)}">查看固定逐卷 ffplay 跳点参数（只读，不启动播放器）</a></p>'
        )
    else:
        time_text = "此索引行没有录像 PTS"
        media = '<p class="muted">该证据行没有可跳录像位置；页面保留其状态，不会用静音、相邻场或其他来源补造时间点。</p>'
    return (
        '<article class="original-evidence-record">'
        f'<h3>{_esc(row.get("record_id"))} · {_esc(row.get("point_kind"))}</h3>'
        f'<p>源/路线/原场：{_esc(row.get("source"))} / {_esc(row.get("route_id"))} / '
        f'<code>{_esc(row.get("scene_id"))}</code></p>'
        f'<p>路线候选原场：{_esc(", ".join(candidates) if candidates else "无")}</p>'
        f'<p>证据状态：<code>{_esc(status)}</code> · {_esc(relation)}</p>'
        f'<p>时间点：{_esc(time_text)}</p>{media}'
        f'<details><summary>原位锚与索引键</summary><pre>{_esc(anchor)}</pre>'
        f'<p>{_esc(", ".join(str(x) for x in row.get("search_keys", [])[:18]))}</p></details>'
        f'<details><summary>来源路径与 SHA-256</summary>{provenance_html}</details>'
        '</article>'
    )


def _evidence_index_view(query: dict[str, list[str]]) -> str:
    record_id = query.get("record", [""])[0]
    if record_id:
        row = next((item for item in EVIDENCE_INDEX.rows if item.get("record_id") == record_id), None)
        if row is None:
            return _r08_page("原作实录证据", '<h1>固定索引中没有该 record_id</h1>')
        source = str(row.get("source") or "")
        scene = str(row.get("scene_id") or "")
        body = (
            '<h1>原作实录证据单条记录</h1>'
            '<p>本页只读固定原录索引。独立审查有条件通过；manifest 保留其原 candidate 状态。'
            '本读本把精确 scene_id 与 scene_candidates 路线候选分开展示。'
            '时间点按录像文件分别计，不把不同卷首尾拼成共同时间线。</p>'
            + _evidence_detail(row)
            + f'<p><a href="{_esc(R11.r09.base.to_url(_EVIDENCE_REVIEW_PATH))}">查看原录索引独立审查记录</a></p>'
            + f'<p><a href="{_esc(_readbook_evidence_url(source, scene))}">回到此来源与原场的证据查询</a></p>'
        )
        return _r08_page("原作实录单条证据", body)

    source = query.get("source", [""])[0].upper()
    if source and source not in {"OT", "OTA", "OTR", "OTV", "NP"}:
        source = ""
    route = query.get("route", [""])[0]
    scene = query.get("scene", [""])[0]
    anchor = query.get("anchor", [""])[0]
    point_kind = query.get("kind", [""])[0]
    jumpable_only = query.get("jumpable", [""])[0] == "1"
    exact_anchor_only = query.get("exact", [""])[0] == "1"
    try:
        offset = max(0, int(query.get("offset", ["0"])[0]))
    except ValueError:
        offset = 0

    normalized_scene = _scene_for_evidence(source, scene) if source else scene
    api_rows = EVIDENCE_INDEX.query(
        source=source or None, route=route or None, scene=normalized_scene or None,
        anchor=anchor or None, point_kind=point_kind or None,
        jumpable_only=jumpable_only, exact_anchor_only=exact_anchor_only,
    )
    page_size = 40
    scene_query_key = normalized_scene.casefold() if normalized_scene else ""
    if scene_query_key:
        direct_rows = [row for row in api_rows
                       if str(row.get("scene_id") or "").casefold() == scene_query_key]
        candidate_rows = [row for row in api_rows
                          if scene_query_key in {str(value).casefold()
                                                 for value in row.get("scene_candidates", [])}]
    else:
        direct_rows = [row for row in api_rows if row.get("scene_id")]
        candidate_rows = [row for row in api_rows
                          if not row.get("scene_id") and row.get("scene_candidates")]
    other_rows = [row for row in api_rows if row not in direct_rows and row not in candidate_rows]
    visible_direct = direct_rows[offset:offset + page_size]
    visible_candidates = candidate_rows[:page_size] if not scene_query_key else candidate_rows
    visible_other = other_rows[:page_size]
    exact_match = bool(direct_rows)
    body = [
        '<h1>五源原作实录查询</h1>',
        '<p>来源固定索引：五源原录证据接入-r01。manifest 保留 candidate_pending_independent_review；'
        '独立审查结论为有条件通过，本页面遵守其场景候选和库存计数约束。'
        '查询结果保留各自 evidence_status、evidence_relation 与逐卷 PTS；API 按各录像文件内 PTS 排列。'
        '目录命中、时间点解析和原片播放是不同证据层级。</p>',
        f'<p><a href="{_esc(R11.r09.base.to_url(_EVIDENCE_REVIEW_PATH))}">查看原录索引独立审查记录</a></p>',
        f'<p>录像库存登记 {EVIDENCE_INVENTORY_REFERENCES} 项；被可跳索引行实际引用 {EVIDENCE_USED_RECORDINGS} 项。'
        '两者是不同计数，本页不把库存件当成已引用证据。</p>',
        '<form method="get" action="/_original/original-evidence">',
        '<label>源 <select name="source"><option value="">全部</option>'
    ]
    for item in ("OT", "OTA", "OTR", "OTV", "NP"):
        selected = ' selected' if source == item else ""
        body.append(f'<option value="{item}"{selected}>{item}</option>')
    body.extend([
        '</select></label>',
        f'<label>原场键 <input name="scene" value="{_esc(scene)}"></label>',
        f'<label>路线 ID <input name="route" value="{_esc(route)}"></label>',
        f'<label>锚点 <input name="anchor" value="{_esc(anchor)}"></label>',
        f'<label>点类型 <input name="kind" value="{_esc(point_kind)}"></label>',
        f'<label><input type="checkbox" name="jumpable" value="1"{" checked" if jumpable_only else ""}>仅可跳录像</label>',
        f'<label><input type="checkbox" name="exact" value="1"{" checked" if exact_anchor_only else ""}>精确锚点</label>',
        '<button type="submit">查询固定索引</button></form>',
    ])

    if not direct_rows and (source or scene or route or anchor or point_kind):
        body.append(
            '<p class="muted">固定索引没有命中这组精确条件。'
            '这只表示本批固定表没有相符行，不推断原作不存在该场或该路线录像。'
            '可以移除场名/锚点过滤，浏览该来源已收录的行。</p>'
        )
    if scene_query_key and candidate_rows:
        body.append(
            f'<h2>scene_candidates 路线候选（{len(candidate_rows)} 项，不计入精确原场）</h2>'
            '<p>这些行的 scene_id 不等于查询键；它们只把查询键列在 scene_candidates 中，'
            '关系和时间点仍按弱样本性质展示。</p>'
        )
    if not exact_match and scene:
        body.append(
            f'<p>查询场键 <code>{_esc(scene)}</code> 没有精确 scene_id 行；'
            '下方只在单独标题内展示包含该键的 scene_candidates 路线组。</p>'
        )

    def append_rows(title: str, rows: list[dict], visible: list[dict]) -> None:
        body.append(f'<h2>{_esc(title)}（{len(rows)} 项）</h2>')
        for row in visible:
            row_url = R11.href("/original-evidence", record=row["record_id"])
            pts = f'{float(row["video_time_s"]):.6f} s' if row.get("video_time_s") is not None else "无 PTS"
            scene_label = row.get("scene_id") or "scene_id 未分配"
            candidates_label = ", ".join(row.get("scene_candidates") or []) or "无"
            body.append(
                '<article class="original-evidence-summary">'
                f'<h3><a href="{_esc(row_url)}">{_esc(row.get("record_id"))}</a> · {_esc(row.get("point_kind"))}</h3>'
                f'<p>{_esc(row.get("source"))} / {_esc(row.get("route_id"))} / '
                f'scene_id <code>{_esc(scene_label)}</code> · scene_candidates <code>{_esc(candidates_label)}</code></p>'
                f'<p>{pts} · <code>{_esc(row.get("evidence_status"))}</code> · '
                f'{_esc(row.get("evidence_relation"))}</p>'
                '</article>'
            )
    append_rows("scene_id 精确结果", direct_rows, visible_direct)
    if candidate_rows and not scene_query_key:
        append_rows("scene_candidates 路线候选", candidate_rows, visible_candidates)
    if other_rows:
        append_rows("未归入精确场或候选场的记录", other_rows, visible_other)
    if offset > 0:
        body.append(f'<a href="{_esc(_readbook_evidence_url(source, scene, route=route, anchor=anchor, kind=point_kind, offset=max(0, offset-page_size)))}">精确结果上一页</a>')
    if offset + page_size < len(direct_rows):
        body.append(f'<a href="{_esc(_readbook_evidence_url(source, scene, route=route, anchor=anchor, kind=point_kind, offset=offset+page_size))}">精确结果下一页</a>')
    return _r08_page("五源原作实录查询", "".join(body))


def _evidence_args_view(query: dict[str, list[str]]) -> bytes:
    record_id = query.get("record", [""])[0]
    row = next((item for item in EVIDENCE_INDEX.rows if item.get("record_id") == record_id), None)
    if row is None:
        raise KeyError(record_id)
    output = {"launch": False, "record": row, "jump": None, "argv": None}
    if row.get("jumpable"):
        output["jump"] = EVIDENCE_INDEX.jump_spec(row)
        output["argv"] = EVIDENCE_INDEX.ffplay_argv(row, ffplay=R11.FFPLAY)
    return json.dumps(output, ensure_ascii=False, indent=2).encode("utf-8")


def _patched_r06_resume(markup, rows, query):
    return _append_directory_assets(R12._NATIVE_R06_RESUME(markup, rows, query), rows, query)


def resume_index(markup, rows, query):
    return _append_directory_assets(R12._NATIVE_R11_RESUME(markup, rows, query), rows, query)


def _send_html(handler, markup: str, status: int = 200) -> None:
    content = markup.encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "text/html;charset=utf-8")
    handler.send_header("Content-Length", str(len(content)))
    handler.end_headers()
    handler.wfile.write(content)


class RouteHandler(R12.RouteHandler):
    """Add read-only original evidence routes to the frozen r12 route handler."""

    def do_GET(self) -> None:
        parsed = urlsplit(self.path)
        if parsed.path == R11.href("/original-evidence"):
            self.server.last_read = time.monotonic()
            _send_html(self, _evidence_index_view(parse_qs(parsed.query)))
            return
        if parsed.path == R11.href("/original-evidence-args"):
            try:
                payload = _evidence_args_view(parse_qs(parsed.query))
            except (KeyError, OSError, ValueError) as exc:
                self.send_error(404 if isinstance(exc, KeyError) else 502, str(exc))
                return
            self.server.last_read = time.monotonic()
            self.send_response(200)
            self.send_header("Content-Type", "application/json;charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        super().do_GET()


def install_runtime_hooks() -> None:
    """Install only in-memory r13 overrides before the existing r09 server starts."""
    R12._flowchart_markup = _flowchart_markup
    R11._route_nav = _route_nav
    R11._page = _r08_page
    R11._asset_call_card = _patched_asset_call_card
    R11.assets_view = _assets_view
    R11.services_view = _services_view
    R11.asset_checks_view = _asset_checks_view
    R06.nav_for_source = _patched_r06_nav
    R06.resume_index = _patched_r06_resume
    R11.nav_for_source = nav_for_source
    R11.resume_index = resume_index
    R11.RouteHandler = RouteHandler


def initialize_route_catalog(candidate: bool = False, check_media: bool = False):
    """Build the existing route catalog in memory, without launching the server."""
    seek = R11.NATIVE_BUILD(candidate=candidate, check_media=check_media)
    R11.r09.seek = seek
    R11.r09.by_scene, R11.r09.by_operand = {}, {}
    for item in seek["rows"].values():
        R11.r09.by_scene.setdefault(item["scene"], []).append(item)
        R11.r09.by_operand[(item["scene"], str(item["operand"]))] = item
    rows = R11.r09.previous.load_current()
    R11.CATALOG = R11.route_catalog.build(seek, rows)
    R11.r09.base.page_navigation = _patched_r06_nav
    if hasattr(R11.r09, "r08"):
        R11.r09.r08.manifest = {"attachments": {}, "reports": {}, "local_entries": {}}
    return seek, rows


def main() -> None:
    install_runtime_hooks()
    R11.main()


if __name__ == "__main__":
    main()
