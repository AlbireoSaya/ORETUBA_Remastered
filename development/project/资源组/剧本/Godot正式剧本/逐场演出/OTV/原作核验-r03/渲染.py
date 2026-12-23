"""Render a read-only director's reference without republishing dialogue."""
from html import escape
from os.path import relpath
from urllib.parse import quote

STYLE = """
:root{color-scheme:light dark;--rule:light-dark(#ccd5db,#4a5b65);--tile:light-dark(#f2f5f7,#203039);
      --link:light-dark(#125c87,#8dcaed);font:16px/1.55 "Microsoft YaHei UI","PingFang SC",system-ui,sans-serif}
body{margin:0}main{max-width:84rem;margin:auto;padding:2rem 1.2rem 5rem}
a{color:var(--link);text-underline-offset:.18em}a:focus-visible{outline:2px solid var(--link)}
h1{line-height:1.15}nav,ol{display:flex;flex-wrap:wrap;gap:.75rem 1.4rem}
ol{padding-left:1.4rem}ol li{min-width:9rem}.table{overflow:auto}
table{width:100%;border-collapse:collapse;min-width:50rem}
th,td{border-bottom:1px solid var(--rule);padding:.6rem .65rem;text-align:left;vertical-align:top}
th{background:var(--tile)}th:nth-child(1){width:13%}th:nth-child(2){width:18%}th:nth-child(4){width:22%}
td:nth-child(1),td:nth-child(4){overflow-wrap:anywhere}
tr:target{outline:2px solid var(--link);outline-offset:-2px;background:var(--tile)}
span.detail{display:block;font-size:.86rem}
"""
MEDIA_LABELS = {
    "selected_hd": "高清",
    "selected_user_movie": "用户字幕成片",
    "selected_original": "核定原材",
    "selected_source_data": "原表资源",
}


def page(title, content):
    return (f'<!doctype html>\n<html lang="zh-CN"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{escape(title)}</title><style>{STYLE}</style></head>'
            f'<body><main>{content}</main></body></html>\n')


def link(label, href):
    return f'<a href="{escape(href, quote=True)}">{escape(label)}</a>'


def relative_link(document, destination):
    return quote(relpath(destination, document.parent).replace("\\", "/"), safe="/")


def media_cell(uses):
    entries = {}
    for item in uses:
        if item["asset_key"] is None:
            continue
        selection = item["final_catalog_selection"]
        status = MEDIA_LABELS.get(selection["status"], selection["status"])
        group = (item["asset_key"], status)
        entries.setdefault(group, []).append(item["use_id"])
    if not entries:
        return "—"
    return "<br>".join(
        f'<code>{escape(key)}</code><span class="detail">{escape(status)} · 用点 '
        f'{", ".join(map(str, ids))}</span>' for (key, status), ids in entries.items()
    )


def body_cell(body, reader_url):
    if body is None:
        return "—"
    label = body["speaker_cn"] or body["speaker_jp"] or "旁白"
    if body["speaker_jp"] and body["speaker_jp"] != label:
        label += f"（{body['speaker_jp']}）"
    target = reader_url + "#" + body["reader_fragment"]
    source = body["original_name_selector"]
    name = f" · 原 Name {source}" if source is not None else ""
    return (f"{link(label + ' · 读中文', target)}"
            f'<span class="detail">第 {body["seq"]} 句{escape(name)}</span>')


def scene_page(document, workspace, scene, previous, successor):
    name = scene["scene"]
    title = f"OTV {name} 原演出读本"
    navigation = [link("28 场索引", "../%E7%B4%A2%E5%BC%95.html"), link("本场机器稿", f"{name}.json")]
    if previous:
        navigation.append(link(f"前一场 {previous}", f"{previous}.html"))
    if successor:
        navigation.append(link(f"后一场 {successor}", f"{successor}.html"))
    fragments = ["<h1>" + escape(title) + "</h1>", "<nav>" + "".join(navigation) + "</nav>"]
    body_source = scene["existing_body_reader"]
    if body_source:
        body_url = relative_link(document, workspace / body_source["reader"])
        fragments.append("<p>点姓名或旁白可直接打开已有定稿中文的对应句。此页依原任务排列演出与条件。</p>")
    else:
        body_url = None
        fragments.append("<p>收录内容为 J2 的限定位点尾段。原正文与接棒条件按各自来源核对。</p>")
    if scene["entry_contexts"]:
        fragments.append("<h2>入口条件</h2><ul>")
        fragments.extend("<li>" + escape(c["note_zh"]) + "</li>" for c in scene["entry_contexts"])
        fragments.append("</ul>")
    fragments.append('<div class="table"><table><thead><tr><th scope="col">原任务</th>'
                     '<th scope="col">姓名与中文正文</th><th scope="col">演出与条件</th>'
                     '<th scope="col">原素材与定稿选择</th></tr></thead><tbody>')
    for row in scene["records"]:
        pointer = row["site"]
        start = pointer["byte"][0]
        heading = link(f"{pointer['task']}@{start}", f"#task-{start}")
        note = escape(row["observation"]["note_zh"])
        fragments.append(f'<tr id="task-{start}"><td>{heading}<span class="detail">'
                         f'{escape(pointer["native"])}</span></td><td>'
                         f'{body_cell(row["body_reference"], body_url)}</td><td>{note}</td>'
                         f'<td>{media_cell(row["uses"])}</td></tr>')
    fragments.append("</tbody></table></div>")
    return page(title, "\n".join(fragments))


def index_page(order):
    title = "OTV 美咲线逐场读本"
    items = "".join("<li>" + link(name, f"%E5%9C%BA%E6%99%AF/{name}.html") + "</li>" for name in order)
    return page(title, f"<h1>{title}</h1><p>J2 尾段和 27 个美咲场。"
                       f"各页提供原任务、现有中文句锚、原条件与素材选择。</p><ol>{items}</ol>")
