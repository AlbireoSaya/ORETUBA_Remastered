"""从同一场景索引发布 OT 当前读本，保留已审机读数据与历史证据。"""

from argparse import ArgumentParser
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
from html import escape, unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import runpy
from urllib.parse import quote, unquote, urlsplit


HERE = Path(__file__).resolve().parent
OT = HERE.parent
PRIOR = OT / "全篇-r04"
VERSION = "ot-whole-source-r05"
R04_HASH = "568ed212bb8367c397f5651ff0dbb7b53a106ee3cadcff48d411fe37e94117ef"
ANCHOR = re.compile(r'<a href="(?P<href>[^"]*)"(?P<attrs>[^>]*)>(?P<label>.*?)</a>', re.S)


def digest(data):
    return sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def original(path, expected):
    data = path.read_bytes()
    require(digest(data) == expected, f"Frozen reader input differs: {path}")
    return data


def find_parent_manifests(start, sha):
    result = {}
    path = start
    while True:
        data = json.loads(original(path, sha))
        result[path.parent] = data
        if "parent" not in data:
            return result
        parent = data["parent"]
        path = (path.parent / parent["version"]).resolve()
        sha = parent["sha256"]


def rel_from_prior(path):
    return path if Path(path).parts[0] == ".." else f"../{PRIOR.name}/{path}"


def row_anchor(scene):
    return "scene-" + Path(scene).stem


@lru_cache(maxsize=None)
def resolve_link_directory(directory, location):
    return (directory / unquote(location)).resolve()


def path_for(page, link):
    bits = urlsplit(unescape(link))
    require(not bits.scheme and not bits.netloc, f"Expected local link: {page}: {link}")
    return resolve_link_directory(page.parent, bits.path) if bits.path else page, bits.fragment


def current_scenes(manifests, rows):
    pages, live, page_owners, scene_destinations = {}, {}, {}, {}
    for row in rows:
        scene = row["scene"]
        donor = (PRIOR / row["director"]).resolve()
        machine = rel_from_prior(row["machine"])
        data = manifests[donor.parent.parent]
        asset_key = donor.relative_to(donor.parent.parent).as_posix()
        pages[scene] = original(donor, data["files"][asset_key]).decode("utf-8")
        page_owners[scene] = donor
        live[scene] = {**row, "director": "各场/" + donor.name, "director_version": VERSION, "machine": machine}
        for parent in manifests:
            scene_destinations[parent / "各场" / donor.name] = scene
    return pages, live, page_owners, scene_destinations


def current_graph(contents, owners, targets):
    edges, incoming = defaultdict(set), defaultdict(set)
    for scene, text in contents.items():
        former = owners[scene]
        for match in ANCHOR.finditer(text):
            path, _ = path_for(former, match["href"])
            target = targets.get(path)
            if target and target != scene:
                edges[scene].add(target)
                incoming[target].add(scene)
    return edges, incoming


def anchor(href, content, extra=""):
    return f'<a href="{escape(href, quote=True)}"{extra}>{content}</a>'


def current_page(base, row, prior_page, text, targets, rows, inbound):
    scene = row["scene"]
    here = HERE / row["director"]
    live_machine = base.path_link(here, HERE / row["machine"])
    current_index = "../导演稿.html#" + row_anchor(scene)
    body_link = next(m["href"] for m in ANCHOR.finditer(text) if m["label"] == "现有中文正文")
    body_page, _ = path_for(prior_page, body_link)
    require(body_page.is_file() and body_page.is_relative_to(base.READBOOK),
            f"Original translated reader page differs: {scene}")
    book_href = base.path_link(here, body_page)
    blanks = ' target="_blank" rel="noopener"'

    def replace(match):
        label, href = match["label"], match["href"]
        destination, fragment = path_for(prior_page, href)
        suffix = "#" + fragment if fragment else ""
        if label == "全篇目录":
            return anchor(current_index, label)
        if label == "机读的本场引用":
            return anchor(live_machine, label, blanks)
        if label == "现有中文正文":
            return anchor("#scene-zh", "同场中文正文")
        if destination == body_page and fragment:
            return anchor(book_href + suffix, label, ' target="scene-zh-reader" data-body-line')
        if destination in targets:
            target = HERE / rows[targets[destination]]["director"]
            return anchor(base.path_link(here, target) + suffix, label)
        if destination == prior_page and not urlsplit(href).path:
            return match[0]
        return anchor(base.path_link(here, destination) + suffix, label, blanks)

    require(sum(m["label"] == "全篇目录" for m in ANCHOR.finditer(text)) == 1
            and sum(m["label"] == "机读的本场引用" for m in ANCHOR.finditer(text)) == 1, f"Old scene navigation differs: {scene}")
    text = ANCHOR.sub(replace, text)
    if row["inlined_rule_source"]:
        rule_note = anchor("../导演稿.html#ordinary-mouse", "本场共用的普通选择确认规则")
        text = text.replace("<h2>原选择 ", f"<p>{rule_note}</p><h2>原选择 ", 1)
        require(rule_note in text, f"Menu director header differs: {scene}")
    if inbound:
        prior_links = [anchor(base.path_link(here, HERE / rows[s]["director"]), base.escape(s)) for s in inbound]
        body = "<details><summary>具名原前场</summary><p>" + " · ".join(prior_links) + "</p></details>"
        text = text.replace("<h2>定稿素材</h2>", body + "<h2>定稿素材</h2>", 1)
    style = "iframe.reader{width:100%;height:68vh;border:1px solid #b6c0bd;background:white}section.reader{margin-top:2rem}"
    text = text.replace("</style>", style + "</style>", 1)
    foot = (
        '<section id="scene-zh" class="reader"><h2>同场中文正文</h2>'
        f'<p>{anchor(current_index, "全篇目录")} · {anchor("#scene-machine", "本场机读稿与导航")}'
        f' · {anchor(book_href, "中文原锚读本", blanks)}</p>'
        f'<iframe class="reader" title="同场中文原锚读本" id="scene-zh-reader" name="scene-zh-reader" loading="lazy" src="{escape(book_href)}"></iframe>'
        '</section><section id="scene-machine" class="reader"><h2>本场生效机读稿</h2>'
        f'<p>{anchor(current_index, "全篇目录")} · {anchor("#scene-zh", "回同场中文正文")}'
        f' · {anchor(live_machine, "直接打开生效 JSON", blanks)}</p>'
        f'<iframe class="reader" title="本场生效机读稿" loading="lazy" src="{escape(live_machine)}"></iframe></section>'
        "<script>document.addEventListener('click',event=>{"
        "const link=event.target.closest('a[data-body-line]');"
        "if(link)document.getElementById('scene-zh').scrollIntoView();"
        "});</script>"
    )
    require(text.count("</main>") == 1, f"Old scene main structure differs: {scene}")
    return text.replace("</main>", foot + "</main>"), body_page


def current_index(base, rows, rule, rule_source, catalogue):
    groups = defaultdict(list)
    for row in rows.values():
        scene = row["scene"]
        title = row["title"] + " · " + scene
        assigned = quote(row["director"])
        page = anchor(assigned, base.escape(title))
        body = anchor(assigned + "#scene-zh", "中文正文")
        machine = anchor(quote(row["machine"]), "机读稿", ' target="_blank" rel="noopener"')
        if row["inlined_rule_source"]:
            page += " · " + anchor("#ordinary-mouse", "普通选择确认规则")
        groups[row["group"]].append(base.tr([page, body, machine, str(row["lines"]), str(row["assets"])], row_anchor(scene)))
    parts = [
        "<h1>OT 全篇原作演出</h1>",
        "<p>各场导演页可进入同场中文正文、实际生效机读稿及有原证的前后场，再返回这份目录。</p>",
        f'<p>共享定稿素材库 {base.escape(catalogue)}。输入与演出证据的状态见各场。</p>',
        f'<h2 id="ordinary-mouse">普通选择的鼠标确认</h2><p>{base.escape(rule["director"])} '
        + anchor(quote(rule_source), "原规则依据", ' target="_blank" rel="noopener"') + "</p>",
        "<p>" + " · ".join(anchor("#" + quote(group), base.escape(group)) for group in groups) + "</p>",
    ]
    for group, items in groups.items():
        parts.append(f'<h2 id="{base.escape(group)}">{base.escape(group)}</h2>'
                     + base.table(("原场", "正文", "完整机稿", "正文锚", "素材调用"), items))
    parts.append("<p>" + anchor("场景索引.jsonl", "场景路径表") + " · " + anchor("版本.json", "固定版本") + "</p>")
    return base.layout("OT 全篇原作演出", "".join(parts))


class SceneHrefs(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.links, self.frames, self.ids = [], [], set()
        self.feed(text)

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag == "iframe":
            self.frames.append(attrs["src"])
        if tag == "a" and "href" in attrs:
            self.links.append(attrs)


def audit(live, contents, body_pages, outgoing, incoming, director):
    home = HERE / "导演稿.html"
    roots = SceneHrefs(director)
    counts = defaultdict(int)
    require(len(live) == 413, "Incomplete OT reader scope")
    for scene, row in live.items():
        path = HERE / row["director"]
        machine = (HERE / row["machine"]).resolve()
        original_body = body_pages[scene]
        page = SceneHrefs(contents[row["director"]])
        dest = {(target, fragment) for link in page.links for target, fragment in [path_for(path, link["href"])]}
        require((path, "scene-zh") in dest and (path, "scene-machine") in dest
                and (home, row_anchor(scene)) in dest and (machine, "") in dest,
                f"Current scene navigation or return edge differs: {scene}")
        require(set(path_for(path, target)[0] for target in page.frames) == {machine, original_body},
                f"Current scene view data differs: {scene}")
        require(row_anchor(scene) in roots.ids and {"scene-zh", "scene-machine"} <= page.ids
                and machine.is_file(), f"Current scene or machine anchor missing: {scene}")
        for related in outgoing[scene] | incoming[scene]:
            require((HERE / live[related]["director"], "") in dest, f"Current named scene link missing: {scene} -> {related}")
            counts["named_navigation_edges"] += 1
        for link in page.links:
            target, fragment = path_for(path, link["href"])
            if target == original_body and fragment:
                require(link.get("target") == "scene-zh-reader" and "data-body-line" in link,
                        f"Chinese line anchor escaped the current scene reader: {scene}")
                counts["chinese_links_in_current_view"] += 1
        if row["inlined_rule_source"]:
            require((home, "ordinary-mouse") in dest, f"Current menu rule link missing: {scene}")
            counts["menu_scene_rule_routes"] += 1
        counts["scene_round_trips"] += 1
    require(counts["menu_scene_rule_routes"] == 24 and counts["chinese_links_in_current_view"] == 57770,
            "Scene-menu or established Chinese anchor scope differs")
    return dict(counts)


def build():
    legacy = runpy.run_path(str(OT / "全篇-r01/生成核验.py"))
    base = legacy["load_base"]()
    manifests = find_parent_manifests(PRIOR / "版本.json", R04_HASH)
    prior = manifests[PRIOR]
    source_rows = list(map(json.loads, original(PRIOR / "场景索引.jsonl", prior["files"]["场景索引.jsonl"]).splitlines()))
    contents, live, owners, targets = current_scenes(manifests, source_rows)
    outgoing, incoming = current_graph(contents, owners, targets)
    menu_source = prior["inlined_rule_source"]
    rule_path = rel_from_prior(menu_source["file"])
    rules = json.loads(original(HERE / rule_path, menu_source["sha256"]))
    output, chinese = {}, {}
    for scene, row in live.items():
        page, chinese[scene] = current_page(base, row, owners[scene], contents[scene], targets, live, sorted(incoming[scene]))
        output[row["director"]] = page
    director = current_index(base, live, rules["ordinary_choice_mouse"], rule_path, prior["catalog_version"])
    path_checks = audit(live, output, chinese, outgoing, incoming, director)
    output["导演稿.html"] = director
    output["场景索引.jsonl"] = "".join(base.jstr(row) + "\n" for row in live.values())
    output["版本.json"] = ""
    checks = legacy["check_links"](base, HERE, output)
    manifest = {
        "schema": "vn-ot-whole-source-director-overlay/3", "version": VERSION,
        "parent": {"version": "../全篇-r04/版本.json", "sha256": R04_HASH},
        "catalog_version": prior["catalog_version"], "scene_roles": prior["scene_roles"], "counts": prior["counts"],
        "effective_index": "场景索引.jsonl", "inlined_rule_source": menu_source,
        "reuse_policy": "当前导演页统一从场景索引渲染，直接打开既有生效机稿与中文原锚。原路线分支、素材和机读数据复用。",
        "files": {name: digest(text.encode("utf-8")) for name, text in output.items() if name != "版本.json"},
        "checked_navigation_links": checks, "reader_navigation": path_checks, "acceptance": prior["acceptance"],
    }
    output["版本.json"] = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    return manifest, output


def main():
    parser = ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preview", action="store_true")
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--scene", help="read the effective JSON for a scene")
    args = parser.parse_args()
    if args.scene:
        print(json.dumps(runpy.run_path(str(PRIOR / "生成核验.py"))["effective_machine"](args.scene.lower()), ensure_ascii=False))
        return
    manifest, output = build()
    if args.write:
        require(not (HERE / "版本.json").is_file(), "This version is frozen")
    if not args.preview:
        for name, text in output.items():
            path, data = HERE / name, text.encode("utf-8")
            if args.write:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            else:
                original(path, digest(data))
    print(json.dumps({"version": VERSION, "sha256": digest(output["版本.json"].encode("utf-8")),
                      "links": manifest["checked_navigation_links"], **manifest["reader_navigation"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
