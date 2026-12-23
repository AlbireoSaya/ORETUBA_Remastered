"""Build the local review gallery from the latest production receipts."""

from collections import Counter
from html import escape
from pathlib import Path
from urllib.parse import quote
import os
import argparse
import json

from PIL import Image

from production_index import HERE, TRIAL, aggregate, atomic

CATEGORIES = {
    "portrait": "立绘",
    "background": "背景",
    "cg": "CG",
    "cutin": "切入",
    "component": "补块",
}
STATES = {"ready": "就绪", "review": "待审", "retry": "待重试", "skip": "跳过"}

PAGE = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>1080p 批量成果</title>
<style>
:root { color-scheme:light; --ink:#29272e; --muted:#645f67; --paper:#f4f0e9;
  --surface:#fffcf7; --line:#ded7cc; --accent:#9d382d;
  font:16px/1.55 "Segoe UI","Microsoft YaHei UI","Microsoft YaHei",system-ui,sans-serif }
* { box-sizing:border-box }
body { margin:0; color:var(--ink); background:var(--paper) }
[hidden] { display:none !important }
:focus-visible { outline:3px solid var(--accent); outline-offset:3px }
.wrap { width:min(1480px,calc(100% - 48px)); margin-inline:auto }
header { background:var(--surface); border-bottom:1px solid var(--line); padding:25px 0 22px }
h1,h2,p { margin:0 }
h1 { font:700 clamp(28px,5vw,46px)/1.14 "Noto Serif SC","SimSun",serif; letter-spacing:-.03em }
h2 { font-size:1.45rem; margin-bottom:9px }
.summary,.result { color:var(--muted); font-size:.89rem }
.summary { margin-top:7px }
main { padding:18px 0 40px }
.filters { display:grid; grid-template-columns:minmax(230px,2fr) repeat(2,minmax(115px,1fr)); gap:9px }
label { display:grid; gap:4px; font-size:.83rem; color:var(--muted) }
input,select { min-width:0; width:100%; height:40px; border:1px solid var(--line);
  border-radius:7px; padding:6px 10px; background:var(--surface); color:var(--ink); font:inherit }
.result { margin:9px 0 18px }
.category { margin:0 0 28px }
.grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(min(100%,219px),1fr)); gap:12px }
.card { min-width:0; overflow:hidden; border:1px solid var(--line); border-radius:11px; background:var(--surface) }
.preview { display:grid; place-items:center; aspect-ratio:16/10; color:var(--muted); text-decoration:none;
  background:#eee8e0 conic-gradient(#e4dcd3 25%,transparent 0 50%,#e4dcd3 0 75%,transparent 0)/18px 18px }
a.preview:hover { box-shadow:inset 0 0 0 2px var(--accent) }
.preview img { width:100%; height:100%; min-height:0; object-fit:contain }
.copy { padding:8px 11px 11px }
.name { display:flex; align-items:baseline; justify-content:space-between; gap:6px; margin:0 0 4px }
.name strong { min-width:0; overflow-wrap:anywhere }
.badge { flex-shrink:0; font-size:.72rem; border-radius:5px; padding:1px 5px; color:#5d5661; background:#eee8ec }
.ready .badge { color:#285a42; background:#e7f0e8 }
.review .badge,.retry .badge { color:#825016; background:#faedd6 }
.meta { color:var(--muted); font-size:.77rem; overflow-wrap:anywhere }
.reason { margin-top:5px; font-size:.84rem; overflow-wrap:anywhere }
@media(max-width:560px) {
  .wrap { width:calc(100% - 24px) }
  .filters { grid-template-columns:repeat(2,minmax(0,1fr)) }
  .filters label:first-child { grid-column:1/-1 }
}
@@COMPARE_STYLE@@
</style>
</head>
<body>
<header><div class="wrap"><h1>1080p 批量成果</h1><p class="summary">@@SUMMARY@@ <a href="本地超分交接/全角色事件CG盘点/全角色H及未处理CG核对.html">查看全角色 H 与未处理 CG 统计</a></p></div></header>
<main class="wrap">
<div class="filters" role="search">
  <label>名称或原始 ID<input id="query" type="search" placeholder="例如 cin046、bg06、OTR"></label>
  <label>用途<select id="category"><option value="">全部用途</option>@@CATEGORIES@@</select></label>
  <label>状态<select id="status"><option value="">全部状态</option>@@STATES@@</select></label>
</div>
<p id="result" class="result" aria-live="polite"></p>
@@GALLERY@@
</main>
@@COMPARE_DIALOG@@
<script>
const query = document.querySelector('#query');
const category = document.querySelector('#category');
const status = document.querySelector('#status');
const groups = [...document.querySelectorAll('.category')].map(section => ({
  section, cards:[...section.querySelectorAll('.card')]
}));
function filter() {
  const terms = query.value.trim().toLowerCase().split(/\\s+/).filter(Boolean);
  const visible = new Set();
  for (const {section,cards} of groups) {
    const inCategory = !category.value || category.value === section.dataset.category;
    let any = false;
    for (const card of cards) {
      const show = inCategory && (!status.value || status.value === card.dataset.status)
        && terms.every(term => card.dataset.search.includes(term));
      card.hidden = !show;
      if (show) {
        any = true;
        visible.add(card.dataset.id);
      }
    }
    section.hidden = !any;
  }
  const result = document.querySelector('#result');
  result.textContent = visible.size ? '显示 ' + visible.size + ' 项' : '没有符合筛选条件的成果';
}
for (const input of [query,category,status]) input.addEventListener('input', filter);
filter();
@@COMPARE_SCRIPT@@
</script>
</body>
</html>
"""


def image_link(output):
    if not output:
        return "", ""
    path = Path(output).resolve()
    try:
        with Image.open(path) as image:
            width, height = image.size
    except (OSError, ValueError):
        return "", ""
    try:
        url = quote(Path(os.path.relpath(path, HERE)).as_posix())
    except ValueError:
        url = path.as_uri()
    return url, f"{width} × {height}"


COMPARE_STYLE = """
button.preview { width:100%; border:0; padding:0; cursor:zoom-in }
button.preview:hover { box-shadow:inset 0 0 0 2px var(--accent) }
#compare { color:var(--ink); background:var(--surface); border:1px solid var(--line); border-radius:12px;
 width:min(1120px,95vw); max-height:92dvh; padding:clamp(10px,2vw,20px); overflow:auto }
#compare::backdrop { background:rgb(23 20 18 / 68%) }
#compare header { display:flex; align-items:center; justify-content:space-between; gap:12px; padding:0 0 10px }
#compare header strong { overflow-wrap:anywhere }
#compare button { background:var(--surface); color:var(--ink); border:1px solid var(--line); padding:5px 12px;
 border-radius:6px; cursor:pointer; flex:none }
.compare-pair { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:12px }
.compare-pair figure { margin:6px 0 0 }
.compare-pane { display:grid; place-items:center; height:clamp(120px,49vh,460px); border:1px solid var(--line);
 background:#eee8e0 conic-gradient(#e4dcd3 25%,transparent 0 50%,#e4dcd3 0 75%,transparent 0)/18px 18px }
.compare-pane img { width:100%; height:100%; min-height:0; object-fit:contain }
.compare-pane span { font-size:.8rem; padding:8px }
"""
COMPARE_DIALOG = """
<dialog id="compare" aria-labelledby="compare-title">
<header><div><strong id="compare-title"></strong><p class="meta" id="compare-id"></p></div>
<button id="compare-close" type="button" autofocus>关闭</button></header>
<div class="compare-pair">
<figure><figcaption>超分成果</figcaption><div class="compare-pane"><img alt="超分成果"><span hidden>成果图暂不可用</span></div></figure>
<figure><figcaption>原图</figcaption><div class="compare-pane"><img alt="对应的原图"><span hidden>原图暂不可用</span></div></figure>
</div></dialog>
"""
COMPARE_SCRIPT = """
const modal = document.querySelector('#compare');
const panes = [...modal.querySelectorAll('.compare-pane')];
let opener;
for (const pane of panes) {
  const img = pane.querySelector('img');
  img.addEventListener('error', () => {
    img.hidden = true;
    pane.querySelector('span').hidden = false;
  });
}
document.addEventListener('click', event => {
  const button = event.target.closest('button.preview');
  if (!button) return;
  const card = button.closest('.card');
  opener = button;
  document.querySelector('#compare-title').textContent = card.querySelector('.name strong').textContent;
  document.querySelector('#compare-id').textContent = card.dataset.id;
  [button.dataset.result, button.dataset.original].forEach((url, i) => {
    const img = panes[i].querySelector('img');
    img.hidden = !url;
    panes[i].querySelector('span').hidden = !!url;
    if (url) img.src = url;
    else img.removeAttribute('src');
  });
  modal.showModal();
});
document.querySelector('#compare-close').addEventListener('click', () => modal.close());
modal.addEventListener('click', event => {
  if (event.target !== modal) return;
  const r = modal.getBoundingClientRect();
  if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) modal.close();
});
modal.addEventListener('close', () => {
  for (const pane of panes) pane.querySelector('img').removeAttribute('src');
  if (opener) opener.focus({preventScroll:true});
});
"""


def source_previews():
    catalog = next(p for p in HERE.parents if p.name == "Galgame") / "工具/五源素材索引/图片总目录"
    originals = {}
    for filename in ("原画排单.jsonl", "组件排单.jsonl"):
        with (TRIAL / filename).open(encoding="utf-8-sig") as file:
            for line in file:
                row = json.loads(line)
                rel = row.get("preview") if filename == "原画排单.jsonl" else row["source_patch"]["relative_path"]
                if rel:
                    originals[row["job_id"]] = catalog / rel
    return originals


def result_card(job, originals=None):
    receipt = job.get("receipt") or {}
    state = job["status"]
    if receipt.get("generation_attempted") is False:
        state = "skip"
    source = job["source"]
    name = source["name"]
    job_id = job["job_id"]
    source_id = source["key"]
    search = " ".join(str(value or "") for value in (
        name, source_id, source["source"], job_id, job.get("formal_card_id"), job["batch_id"],
    )).lower()
    media, dimensions = image_link(receipt.get("output") if receipt.get("actual_output") is not False else None)
    reason = job.get("reason") or receipt.get("reason")
    if media and originals is not None:
        url = escape(media, quote=True)
        original_url, _ = image_link(originals.get(job_id))
        visual = (
            f'<button class="preview" type="button" data-result="{url}" data-original="{escape(original_url, quote=True)}" '
            f'aria-haspopup="dialog" aria-label="对比 {escape(name)}">'
            f'<img src="{url}" alt="" loading="lazy" decoding="async"></button>'
        )
    elif media:
        url = escape(media, quote=True)
        visual = (
            f'<a class="preview" href="{url}" target="_blank" rel="noopener" '
            f'aria-label="打开原尺寸 {escape(name)}">'
            f'<img src="{url}" alt="" loading="lazy" decoding="async"></a>'
        )
    else:
        label = "回执未生成图像" if state == "skip" else "无可预览文件"
        visual = f'<div class="preview">{label}</div>'
    metadata = " · ".join(value for value in (source_id, dimensions) if value)
    notes = f'<p class="reason">{escape(str(reason))}</p>' if reason else ""
    card = (
        f'<article class="card {state}" data-id="{escape(job_id)}" data-status="{state}" '
        f'data-search="{escape(search)}">{visual}<div class="copy">'
        f'<h3 class="name"><strong>{escape(name)}</strong><span class="badge">{STATES[state]}</span></h3>'
        f'<p class="meta">{escape(metadata)}</p><p class="meta">{escape(job_id)}</p>'
        f'{notes}</div></article>'
    )
    return state, card


def build(preview=False, publish=False):
    _, jobs, errors = aggregate(HERE, TRIAL, [])
    target = HERE / ("批量成果_对比预览.html" if preview else "批量成果.html")
    # Ordinary in-progress refreshes keep the published interface. Once released it stays enabled.
    comparison = preview or publish or all(j["status"] != "missing" for j in jobs.values())
    if not comparison and target.exists():
        with target.open(encoding="utf-8") as existing:
            comparison = any('<dialog id="compare"' in line for line in existing)
    originals = source_previews() if comparison else None
    counts = Counter()
    cards = {key: [] for key in CATEGORIES}
    for job in jobs.values():
        if job["status"] == "missing":
            continue
        state, card = result_card(job, originals)
        counts[state] += 1
        roles = ("component",) if job["kind"] == "component" else job["art_roles"]
        for role in roles:
            cards[role].append(card)
    gallery = []
    for key, title in CATEGORIES.items():
        entries = cards[key]
        if entries:
            gallery.append(
                f'<section class="category" data-category="{key}"><h2>{title}</h2>'
                f'<div class="grid">{"".join(entries)}</div></section>'
            )
    summary = " · ".join(f"{label} {counts[key]}" for key, label in STATES.items())
    if errors:
        summary += f" · 回执异常 {len(errors)}"
    replacements = {
        "COMPARE_STYLE": COMPARE_STYLE if comparison else "",
        "COMPARE_DIALOG": COMPARE_DIALOG if comparison else "",
        "COMPARE_SCRIPT": COMPARE_SCRIPT if comparison else "",
        "SUMMARY": summary,
        "CATEGORIES": "".join(f'<option value="{key}">{label}</option>' for key, label in CATEGORIES.items()),
        "STATES": "".join(f'<option value="{key}">{label}</option>' for key, label in STATES.items()),
        "GALLERY": "\n".join(gallery),
    }
    page = PAGE
    for key, value in replacements.items():
        page = page.replace(f"@@{key}@@", value)
    atomic(target, page)
    print(f"{target}  {sum(counts.values())} 项 · {summary}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preview-comparison", action="store_true", help="生成独立对比预览页")
    mode.add_argument("--publish-comparison", action="store_true", help="批次收尾发布同页对比")
    args = parser.parse_args()
    build(args.preview_comparison, args.publish_comparison)

