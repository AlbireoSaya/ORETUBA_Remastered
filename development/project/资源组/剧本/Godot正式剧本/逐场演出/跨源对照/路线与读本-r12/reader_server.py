"""r12 follow-up: make r07 the default on all 722 ordinary director-page navs."""

from __future__ import annotations

import hashlib
import html
import importlib.util
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit


HERE = Path(__file__).resolve().parent
REPO_ROOT = next(parent for parent in HERE.parents if (parent / "Galgame.md").is_file())
INPUTS = json.loads((HERE / "发行输入.json").read_bytes())
R11_DIR = REPO_ROOT / INPUTS["r11"]["directory"]
R11_RECEIPT = R11_DIR / "固定回执.json"
R11_RECEIPT_SHA256 = INPUTS["r11"]["fixed_receipt_sha256"]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


if _sha(R11_RECEIPT) != R11_RECEIPT_SHA256:
    raise ValueError("Frozen r11 receipt changed")
_r11_receipt = json.loads(R11_RECEIPT.read_bytes())
for _filename, _expected in _r11_receipt["outputs_sha256"].items():
    if _sha(R11_DIR / _filename) != _expected:
        raise ValueError(f"Frozen r11 output changed: {_filename}")

_spec = importlib.util.spec_from_file_location("fixed_r11_reader", R11_DIR / "reader_server.py")
if _spec is None or _spec.loader is None:
    raise RuntimeError("Cannot load frozen r11 reader")
r11 = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = r11
_spec.loader.exec_module(r11)

_ORIGIN_INPUT = INPUTS["ota_origin_overlay"]
_ORIGIN_DIR = REPO_ROOT / _ORIGIN_INPUT["directory"]
_ORIGIN_MODULE_PATH = _ORIGIN_DIR / "origin_overlay.py"
_ORIGIN_MAP_PATH = _ORIGIN_DIR / "origin-overlay.json"
_ORIGIN_REVIEW_PATH = REPO_ROOT / _ORIGIN_INPUT["independent_review"]
if _sha(_ORIGIN_MODULE_PATH) != _ORIGIN_INPUT["module_sha256"]:
    raise ValueError("Reviewed OTA origin-overlay module changed")
if _sha(_ORIGIN_MAP_PATH) != _ORIGIN_INPUT["map_sha256"]:
    raise ValueError("Reviewed OTA origin-overlay map changed")
if _sha(_ORIGIN_REVIEW_PATH) != _ORIGIN_INPUT["independent_review_sha256"]:
    raise ValueError("Reviewed OTA origin-overlay independent review changed")
_origin_spec = importlib.util.spec_from_file_location("ota_origin_overlay_r01", _ORIGIN_MODULE_PATH)
if _origin_spec is None or _origin_spec.loader is None:
    raise RuntimeError("Cannot load reviewed OTA origin-overlay composer")
_origin_overlay = importlib.util.module_from_spec(_origin_spec)
sys.modules[_origin_spec.name] = _origin_overlay
_origin_spec.loader.exec_module(_origin_overlay)
if _origin_overlay.R07_CATALOG_SHA256.upper() != _ORIGIN_INPUT["catalog_sha256"]:
    raise ValueError("OTA origin-overlay module targets a different r07 catalog")

_NATIVE_R11_NAV = r11.nav_for_source
_NATIVE_R11_RESUME = r11.resume_index
_NATIVE_ASSET_CALL_CARD = r11._asset_call_card
_R06 = r11.r09.r08.r07.older
_NATIVE_R06_NAV = _R06.nav_for_source
_NATIVE_R06_RESUME = _R06.resume_index
_FLOW_FILE = _R06.previous.FLOW.resolve()
_FLOW_URL_PATH = urlsplit(_R06.previous.base.to_url(_FLOW_FILE)).path
_FLOW_NODE_SUMMARY = re.compile(
    r'<details\b(?=[^>]*\bid="(?P<key>[^"]+)")'
    r'(?=[^>]*\bdata-node="(?P<node>[^"]+)")[^>]*><summary>.*?</summary>', re.DOTALL
)
_ASSET_ANCHOR = re.compile(
    r'<a(?P<before>[^>]*?)href="(?P<href>[^"]+)"(?P<after>[^>]*)>本场素材库\s*r05</a>'
)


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
        call = unquote(old_fragment.removeprefix("call-")) if old_fragment.startswith("call-") else ""
        fields = {"work": work, "key": scene, "version": "r07"}
        if call:
            fields["use"] = call
        active_url = r11.href("/assets", **fields)
        active = r11._link(active_url, "本场素材库 r07", "assets")
        historical = (f'<a data-nav="legacy-r05-assets" href="{html.escape(old_url, quote=True)}">'
                      'r05 历史素材页</a>')
        return active + " · " + historical

    return _ASSET_ANCHOR.subn(replace, markup)


def nav_for_source(index, row=None, source=None):
    markup = _NATIVE_R11_NAV(index, row, source)
    if row and "本场素材库 r07" not in markup:
        markup, replaced = _rewritten_asset_links(markup, row)
        if replaced != 1:
            raise ValueError(f"Expected one existing r05 asset anchor for {row.get('key')}; found {replaced}")
    elif row and "r05 历史素材页" not in markup:
        raise ValueError(f"The r07 nav lost its r05 history link for {row.get('key')}")
    return markup


def _patched_r06_nav(index, row=None, source=None):
    markup = _NATIVE_R06_NAV(index, row, source)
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
        active = r11.href("/assets", work=work, key=scene, version="r07")
        historical = "/_r05_assets?scene=" + quote(str(row["key"]), safe="")
        label = f'{work} · {row.get("title", row["key"])} · {row["key"]}'
        output.append(
            f'<li>{html.escape(label)} · '
            f'<a data-nav="assets" href="{html.escape(active, quote=True)}">本场素材库 r07</a> · '
            f'<a data-nav="legacy-r05-assets" href="{html.escape(historical, quote=True)}">r05 历史素材页</a></li>'
        )
    return (
        '<details id="r12-scene-assets"><summary>722 场同场素材入口（r07 为默认，r05 为历史查询）</summary>'
        '<ul>' + "".join(output) + '</ul></details>'
    )


def _append_directory_assets(markup: str, rows, query) -> str:
    if not query:
        if 'id="r12-scene-assets"' not in markup:
            section = _directory_asset_links(rows)
            if "</main>" in markup:
                markup = markup.replace("</main>", section + "</main>", 1)
            else:
                markup += section
    return markup


def _flowchart_markup(rows) -> bytes:
    """Add same-scene r07 and labeled r05 links at source-node landing points."""
    items = rows.values() if isinstance(rows, dict) else rows
    by_key = {str(row.get("key", "")): row for row in items}
    markup = _FLOW_FILE.read_text(encoding="utf-8")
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
        active = r11.href("/assets", work=work, key=scene, version="r07")
        historical = "/_r05_assets?scene=" + quote(key, safe="")
        links = (
            '<div class="r12-scene-assets">同场素材入口：'
            + r11._link(active, "本场素材库 r07", "assets")
            + ' · <a data-nav="legacy-r05-assets" href="'
            + html.escape(historical, quote=True)
            + '">r05 历史素材页</a></div>'
        )
        injected += 1
        return match.group(0) + links

    output = _FLOW_NODE_SUMMARY.sub(add_links, markup)
    if injected != len(by_key):
        raise ValueError(f"Expected r07 flowchart landing links for {len(by_key)} scenes; found {injected}")
    return output.encode("utf-8")


def _patched_r06_resume(markup, rows, query):
    return _append_directory_assets(_NATIVE_R06_RESUME(markup, rows, query), rows, query)


def _patched_asset_call_card(library, raw) -> str:
    row = dict(raw)
    markup = _NATIVE_ASSET_CALL_CARD(library, row)
    if row.get("source") != "OTA" or row.get("geometry_json") is None:
        return markup
    composed = _origin_overlay.compose_call_geometry(row)
    resolved = library.resolve(row["call_id"])
    original = resolved.get("geometry") or json.loads(row["geometry_json"])
    if composed == original:
        return markup
    original_json = json.dumps(original, ensure_ascii=False, sort_keys=True)
    composed_json = json.dumps(composed, ensure_ascii=False, sort_keys=True)
    old_pre = f'<pre>{r11._esc(original_json)}</pre>'
    new_pre = f'<pre>{r11._esc(composed_json)}</pre>'
    if markup.count(old_pre) != 1:
        raise ValueError(f"Could not isolate one geometry block for {row['call_id']}")
    origin_text = json.dumps(composed["native_origin"], ensure_ascii=False)
    notice = (
        '<p data-origin-overlay="ota-r01">OTA 原始 ELG native_origin：'
        f'<code>{r11._esc(origin_text)}</code>（高清栅格、原尺寸和锚点沿用 r07）</p>'
    )
    first_details = markup.find("<details>")
    if first_details < 0:
        raise ValueError(f"No geometry details block for {row['call_id']}")
    markup = markup[:first_details] + notice + markup[first_details:]
    return markup.replace(old_pre, new_pre, 1)


# r11 remains frozen on disk; this wrapper only enriches its in-memory r07 card renderer.
r11._asset_call_card = _patched_asset_call_card


def resume_index(markup, rows, query):
    return _append_directory_assets(_NATIVE_R11_RESUME(markup, rows, query), rows, query)


class RouteHandler(r11.RouteHandler):
    """Serve the frozen flowchart file through the exact URL used by its nav link."""

    def do_GET(self) -> None:
        if urlsplit(self.path).path == _FLOW_URL_PATH:
            self.server.last_read = time.monotonic()
            content = _flowchart_markup(self.server.rows)
            self.send_response(200)
            self.send_header("Content-Type", "text/html;charset=utf-8")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)
            return
        super().do_GET()


def main() -> None:
    _R06.nav_for_source = _patched_r06_nav
    _R06.resume_index = _patched_r06_resume
    r11.nav_for_source = nav_for_source
    r11.resume_index = resume_index
    r11.RouteHandler = RouteHandler
    r11.main()


if __name__ == "__main__":
    main()
