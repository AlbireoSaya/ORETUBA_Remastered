"""Join the frozen source readers and verify the links a reader can follow."""

import argparse
import hashlib
import html
import re
import runpy
from collections import Counter, defaultdict
from functools import cache
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

from reader_server import HERE, SCENES, heading_id, ota_point, render_markdown
from 素材迁移 import R05_SHA, lookup, migration


BASE = HERE.with_name("路线与读本-r03")
HELPERS = HERE.with_name("路线与读本-r01")
R03_SHA = "d5b0cdb36df9fe7a0f6902ac96e892073ed0d47e874adc999e487212b362cd24"
OT_SHA = "c70546cff5e12e82e250882372287ccdacaf786011f6159fb0f1570ad1eb06c8"
OTA_SHA = "5df0f0abaacf4b8ad12593f9f3cd4ddfb071c93fd62ab4e1aa5d811cb7b68ab9"
NP_SHA = "5b5c3711561908b05b3aacf8a5bfd3a1a9d34e7a1e4ccabbdaf01df7e4f286c0"


class Markup(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.ids = Counter()
        self.links = []
        self.embeds = []
        self.feed(text)

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if attrs.get("id"):
            self.ids[attrs["id"]] += 1
        if tag == "a" and attrs.get("href"):
            self.links.append(attrs)
        if tag == "iframe" and attrs.get("src"):
            self.embeds.append(attrs)


@cache
def available_ids(path):
    text = render_markdown(path) if path.suffix == ".md" else path.read_text(encoding="utf-8-sig")
    return Markup(text).ids


@cache
def resolved_relative(directory, path):
    return (directory / unquote(path)).resolve()


def destination(page, href):
    url = urlsplit(href)
    return resolved_relative(page.parent, url.path) if url.path else page, unquote(url.fragment)


def file_links(page, links):
    return {target for item in links if not urlsplit(item["href"]).scheme
            for target, _ in [destination(page, item["href"])]}


def populate(audit, records):
    base_sources = {"OT": "OT/全篇-r05/导演稿.html", "OTA": "OTA/ota-reading-r07/索引.md",
                    "OTR": "OTR/r04/README.md", "OTV": "OTV/原作核验-r03/索引.html", "NP": "NP/np-r02/索引.md"}
    source_refs = {source: audit["file_ref"](SCENES / path) for source, path in base_sources.items()}
    ot = SCENES / "OT/全篇-r05"
    ota = SCENES / "OTA/ota-reading-r07"
    np_release = SCENES / "NP/np-r07-封口实录与勘误"
    manifest = ot / "版本.json"
    ot_release = audit["load"](manifest)
    ot_manifest = audit["file_ref"](manifest, OT_SHA)
    ot_index = ot / ot_release["effective_index"]
    ot_index_ref = audit["file_ref"](ot_index, ot_release["files"][ot_index.name])
    ota_receipt = audit["file_ref"](ota / "复核.json", OTA_SHA)
    ota_release = audit["load"](ota / "复核.json")
    audit["check"](ota_release["asset_catalog_sha256"] == R05_SHA, "OTA active edition does not use r05")
    for name, digest in ota_release["indexes"].items():
        audit["file_ref"](ota / name, digest)
    np_manifest = audit["file_ref"](np_release / "交付文件.sha256.txt", NP_SHA)
    np_files = {}
    for pin in (np_release / "交付文件.sha256.txt").read_text(encoding="utf-8").splitlines():
        digest, filename = pin.split("  ", 1)
        np_files[filename] = audit["file_ref"](np_release / filename, digest)
    np_headers = {heading_id(title) for title in re.findall(r"^## (.+)$", (np_release / "README.md").read_text(encoding="utf-8"), re.M)}
    audit["check"]({"a01_b0", "a01_c0", "a02_b0", "a03_a0", "a03_b0"} <= np_headers, "Missing NP r07 heading")
    np_body = defaultdict(dict)
    for item in audit["lines"](SCENES / "NP/np-r02/原正文核对.jsonl"):
        np_body[item["scene"]][f'code-{item["site"]["CODE"]}'] = item["body_seq"]
    ot_rows = audit["keyed"](audit["lines"](ot_index), lambda row: row["scene"])
    ota_rows = audit["keyed"](audit["lines"](ota / "逐场索引.jsonl"), lambda row: row["scene"])
    source_targets = {}
    for source, file in source_refs.items():
        path = (HERE / file["path"]).resolve()
        text = path.read_text(encoding="utf-8") if path.suffix == ".html" else render_markdown(path)
        source_targets[source] = file_links(path, Markup(text).links)
    counts = Counter()
    for row in records:
        source, scene = row["source"], row["scene"]
        row["source_entry"] = source_refs[source]
        if source == "OT":
            current = ot_rows.pop(scene)
            row["source_reader"] = audit["file_ref"](ot / current["director"], ot_release["files"][current["director"]])
            row["machine"] = audit["file_ref"](ot / current["machine"])
            row["version"] = current["director_version"]
            row["machine_version"] = current["machine_version"]
        elif source == "OTA":
            current = ota_rows.pop(scene)
            row["source_reader"] = audit["file_ref"](ota / current["reader"], current["reader_sha256"])
            row["machine"] = audit["file_ref"](ota / current["machine"], current["machine_sha256"])
            row["version"] = ota_release["release"]
        elif source == "NP":
            short = scene.rsplit(":", 1)[1]
            row["np_body_links"] = np_body[scene]
            if short in {"a01_b0", "a01_c0", "a02_b0", "a03_a0", "a03_b0"}:
                row["reader_notes"] = [{"path": np_files["README.md"]["path"], "anchor": short,
                                        "label": "NP r07 本场实录勘误"},
                                       {"path": np_files["画面阶段及原位.json"]["path"], "label": "NP r07 原位勘误机读"}]
                row["version"] = "np-r02 · r07 实录勘误"
        elif source == "OTR":
            row["reader_notes"] = [{"path": part["file"]["path"], "label": part["name"].split("/")[1] + " 原位稿"}
                                   for part in row["supplements"]]
        for kind in ("source_reader", "machine", "earlier_reader"):
            path = HERE / row[kind]["path"]
            audit["file_ref"](path.resolve(), row[kind]["sha256"])
        inspect_path(audit, row, source_targets[source], counts)
    audit["check"](not ot_rows and not ota_rows, "OT or OTA owner index differs from the selected domain")
    audit["check"](counts["OT 已有台词原锚"] == 57770 and counts["OT 补充台词原锚"] == 95 and
                   counts["OTV 台词原锚"] == 4323 and counts["NP 台词原锚"] == 1877,
                   f"Body anchor count differs: {counts}")
    return source_refs, {"OT": [ot_manifest, ot_index_ref], "OTA": [ota_receipt], "NP": [np_manifest]}, counts


def inspect_path(audit, row, source_targets, counts):
    source = row["source"]
    page = (HERE / row["source_reader"]["path"]).resolve()
    machine = (HERE / row["machine"]["path"]).resolve()
    source_entry = (HERE / row["source_entry"]["path"]).resolve()
    text = page.read_text(encoding="utf-8")
    markup = Markup(text if page.suffix == ".html" else render_markdown(page))
    navigable = file_links(page, markup.links)
    if source in ("OT", "OTA", "OTV", "NP"):
        audit["check"](machine in navigable, f"Director link does not open effective machine {row['key']}")
    if source in ("OT", "OTA", "OTV"):
        audit["check"](page in source_targets and source_entry in navigable,
                       f"Source roundtrip differs {row['key']}")
    linked = []
    if source == "OT":
        linked = [destination(page, item["href"]) for item in markup.links if "data-body-line" in item]
    elif source == "OTV":
        linked = [destination(page, item["href"]) for item in markup.links
                  if re.search(r"#line-\d+$", unquote(item["href"]))]
    for target, fragment in linked:
        audit["check"](available_ids(target)[fragment] == 1, f"Chinese anchor missing {target}#{fragment}")
    if source == "OT":
        anchors = [anchor for anchor in markup.ids if anchor.startswith("h462-")]
        position = "scene-" + Path(row["scene"]).stem
        audit["check"](available_ids(source_entry)[position] == 1 and
                       (source_entry, position) in {destination(page, item["href"]) for item in markup.links
                                                    if "#scene-" in item["href"]},
                       f"OT source return does not reach the same scene {row['key']}")
        chinese_page = (HERE / row["earlier_reader"]["path"]).resolve()
        if linked:
            audit["check"](all(target == chinese_page for target, _ in linked) and
                           chinese_page in {destination(page, item["src"])[0] for item in markup.embeds},
                           f"OT source scene's inline Chinese reader differs {row['key']}")
        audit["check"](all(markup.ids[anchor] == 1 for anchor in anchors), f"Duplicated OT body anchor {row['key']}")
        supplemental = [anchor for anchor, snippet in re.findall(
            r'<tr id="(h462-\d+)">(.+?)</tr>', text, re.S) if "data-body-line" not in snippet]
        audit["check"](len(anchors) == len(linked) + len(supplemental), f"Unclassified OT body {row['key']}")
        row["supplemental_body_anchors"] = supplemental
        row["body_anchor"] = anchors[0] if anchors else None
        counts["OT 已有台词原锚"] += len(linked)
        counts["OT 补充台词原锚"] += len(supplemental)
    elif source == "OTV":
        parts = re.findall(r'<tr id="(task-\d+)">[^\n]*#line-\d+', text)
        row["body_anchor"] = parts[0] if parts else None
        counts["OTV 台词原锚"] += len(linked)
    elif source == "OTA":
        positions = [ota_point(coordinate, offset) for coordinate, offset in
                     re.findall(r"^\| (TOB_FILE|SOB_CODE|PE_VA) (\d+) \| 原正文载荷 \|", text, re.M)]
        audit["check"](all(markup.ids[key] == 1 for key in positions), f"OTA Markdown body point missing {row['key']}")
        row["body_anchor"] = positions[0] if positions else None
        counts["OTA 导演页正文原位"] += len(positions)
    elif source == "OTR":
        body = re.findall(r'^(?:\| .*?)id="(tob-\d+)".*?\| 〔台词 \d+〕', text, re.M)
        audit["check"](all(markup.ids[key] == 1 for key in body), f"OTR body anchor missing {row['key']}")
        row["body_anchor"] = body[0] if body else None
        counts["OTR 导演页正文原位"] += len(body)
    elif source == "NP":
        body = row["np_body_links"]
        chinese = available_ids((HERE / row["earlier_reader"]["path"]).resolve())
        for anchor, seq in body.items():
            audit["check"](markup.ids[anchor] == 1 and chinese[f"line-{seq}"] == 1,
                           f"NP Chinese/original anchor does not match {row['key']} {anchor}")
        row["body_anchor"] = next(iter(body), None)
        if body:
            row["first_chinese_anchor"] = "line-" + str(next(iter(body.values())))
        counts["NP 台词原锚"] += len(body)
    if row.get("body_anchor"):
        audit["check"](markup.ids[row["body_anchor"]] == 1, f"Primary body link missing {row['key']}")
    counts["场页"] += 1


def render(audit, records, source_refs):
    def anchor(path, label, fragment=None):
        return f'<a href="{audit["link"](path, fragment)}">{html.escape(label)}</a>'

    base = audit["make_html"](records).decode()
    source_nav = " · ".join(anchor(ref["path"], source + " 本源") for source, ref in source_refs.items())
    functions = {
        "../路线与读本-r03/路线核对.md": "跨源接缝与原入口",
        "../路线与读本-r03/路线对账.json": "跨源原位机读",
        "../返场状态-r02/README.md": "存档、日志与流程图返场",
        "../../../流程图/索引.html": "正式流程图",
        "统一素材差量.json": "统一素材 r05 差量",
        "逐场.jsonl": "五源机器索引",
    }
    for path in (path for path in functions if path.startswith("../")):
        audit["file_ref"]((HERE / path).resolve())
    functional_nav = " · ".join(anchor(path, label) for path, label in functions.items())
    base = re.sub(r'<p><a href="路线核对.md">.*?</p>', f"<p>{functional_nav}</p><p>{source_nav}</p>", base)
    updates = []
    for row, rendered in zip(records, re.findall(r"<tr id=.*?</tr>", base)):
        reader = row["source_reader"]["path"]
        if row.get("body_anchor"):
            item = anchor(reader, "定位首句", row["body_anchor"])
            if row.get("first_chinese_anchor"):
                item += " · " + anchor(row["earlier_reader"]["path"], "首句中文", row["first_chinese_anchor"])
            rendered = rendered.replace("原作导演稿</a>", "原作导演稿</a> · " + item, 1)
        additions = row.get("supplemental_body_anchors")
        if additions:
            group = " · ".join(anchor(reader, point.replace("h462-", "@"), point) for point in additions)
            rendered = rendered.replace("</td><td><a href=", f'<details><summary>补充正文 {len(additions)} 句</summary>{group}</details></td><td><a href=', 1)
        for part in row.get("reader_notes", []) if row["source"] != "OTR" else []:
            item = " · " + anchor(part["path"], part["label"], part.get("anchor"))
            rendered = rendered.replace("既有读本与锚</a>", "既有读本与锚</a>" + item, 1)
        for folder in ("第一章-r03", "鹰志与小鸠-r01"):
            rendered = rendered.replace(f">{folder} 原位", f">{folder} 专项导演稿")
        updates.append(rendered)
    audit["check"](len(updates) == len(records), "Reader table and scenes differ")
    updates = iter(updates)
    base = re.sub(r"<tr id=.*?</tr>", lambda match: next(updates), base)
    base = base.replace("source.addEventListener('change', filter);",
                        "source.addEventListener('change', filter);\n"
                        "source.value = new URLSearchParams(location.search).get('source') || '';\nfilter();")
    return base.encode()


def verify_index(audit, raw):
    page = HERE / "索引.html"
    markup = Markup(raw.decode())
    generated = {HERE / filename for filename in ("索引.html", "统一素材差量.json", "逐场.jsonl")}
    for item in markup.links:
        target, fragment = destination(page, item["href"])
        audit["check"](target in generated or target.is_file(), f"Index destination missing: {target}")
        if fragment:
            ids = markup.ids if target == page else available_ids(target)
            audit["check"](ids[fragment] == 1, f"Index fragment missing or duplicated: {target}#{fragment}")
    return len(markup.links)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    flags = parser.add_mutually_exclusive_group()
    flags.add_argument("--generate", action="store_true")
    flags.add_argument("--use-id", type=int)
    flags.add_argument("--call-id")
    args = parser.parse_args()
    audit = runpy.run_path(str(HELPERS / "复算.py"))
    if args.use_id is not None or args.call_id:
        query = lookup(audit, "use_id", args.use_id) if args.use_id is not None else lookup(audit, "call_id", args.call_id)
        print(audit["output_json"](query).decode(), end="")
        return
    receipt_path = BASE / "固定回执.json"
    audit["file_ref"](receipt_path, R03_SHA)
    base = audit["load"](receipt_path)
    for name, digest in base["outputs_sha256"].items():
        audit["file_ref"](BASE / name, digest)
    records = audit["lines"](BASE / "逐场.jsonl")
    sources, pins, counts = populate(audit, records)
    files = {"逐场.jsonl": audit["output_lines"](records), "索引.html": render(audit, records, sources),
             "统一素材差量.json": audit["output_json"](migration(audit))}
    counts["总目录可点链接"] = verify_index(audit, files["索引.html"])
    files["固定回执.json"] = audit["output_json"]({
        "routes_r03_sha256": R03_SHA, "source_releases": pins, "route_counts": counts,
        "entry_files_sha256": {name: audit["sha"](HERE / name) for name in
                               ("打开五源读本.vbs", "reader_server.py", "复算.py", "素材迁移.py", "README.md")},
        "outputs_sha256": {name: hashlib.sha256(data).hexdigest() for name, data in files.items()},
    })
    for name, data in files.items():
        path = HERE / name
        if args.generate:
            path.write_bytes(data)
        else:
            audit["check"](path.read_bytes() == data, f"Frozen output changed: {path}")
        print(name, len(data), audit["sha"](path))


if __name__ == "__main__":
    main()
