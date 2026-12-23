"""Verify the offline scene and step links against the fixed execution and scope tables."""

from argparse import ArgumentParser
from collections import Counter, defaultdict
from html.parser import HTMLParser
import json
from pathlib import Path
from urllib.parse import unquote, urlsplit
from urllib.request import url2pathname

from 生成读本 import (EDGE_GRADES, EXEC, FLOW, HERE, SCOPE, child_steps, content, cursor_bookmark,
                 digest, jsonl, native_anchor, native_entries, native_target, step_targets, target_id)


class Navigation(HTMLParser):
    def __init__(self, path):
        super().__init__(convert_charrefs=False)
        self.path = path
        self.anchors = set()
        self.links = set()
        self.kind_counts = Counter()
        self.flow_grades = {}
        self.current_grade = None
        self.cursor_positions = {}
        self.relevant_article_links = defaultdict(set)
        self.current_article = None
        self.feed(path.read_text(encoding="utf-8-sig"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            key = attrs["id"]
            if key in self.anchors:
                raise ValueError(f"重复书签 {self.path} #{key}")
            self.anchors.add(key)
        if tag == "a" and "href" in attrs:
            self.links.add(attrs["href"])
            if self.current_article:
                self.relevant_article_links[self.current_article].add(attrs["href"])
        if tag == "article" and "data-kind" in attrs:
            self.kind_counts[attrs["data-kind"]] += 1
        if tag == "article" and "data-cursor-coordinate" in attrs:
            self.current_article = attrs["id"]
            self.cursor_positions[self.current_article] = (attrs["data-cursor-coordinate"], int(attrs["data-cursor-site"]))
        elif tag == "article" and attrs.get("data-has-native-target") == "yes":
            self.current_article = attrs["id"]
        if tag == "strong" and "data-edge-id" in attrs:
            self.current_grade = attrs["data-edge-id"]
            if self.current_grade in self.flow_grades:
                raise ValueError(f"重复流程边 {self.path} #{self.current_grade}")
            self.flow_grades[self.current_grade] = [attrs["data-edge-grade"], ""]

    def handle_data(self, text):
        if self.current_grade:
            self.flow_grades[self.current_grade][1] += text

    def handle_endtag(self, tag):
        if tag == "strong":
            self.current_grade = None
        if tag == "article":
            self.current_article = None


def local_target(page, href):
    url = urlsplit(href)
    if url.netloc or url.query or url.scheme not in ("", "file"):
        raise ValueError(f"非本地审阅链接 {page} → {href}")
    if url.scheme == "file":
        path = Path(url2pathname(url.path))
    elif url.path:
        path = page.parent / unquote(url.path)
    else:
        return page, unquote(url.fragment)
    return path.resolve(), unquote(url.fragment)


def verify(readbook, manifest, partial):
    result = content(readbook / "核验摘要.json")
    execution = content(manifest)
    assert digest(manifest) == result["manifest_sha256"]
    assert digest(SCOPE / "场景.jsonl") == result["scope_sha256"]
    for name, expected in result.get("flow_sha256", {}).items():
        assert digest(FLOW / name) == expected, name
    scene_rows = [row for _, row in jsonl(readbook / "场景对照.jsonl")]
    pages = {row["node_id"]: (readbook / row["page"]).resolve() for row in scene_rows}
    assert len(scene_rows) == len(pages) == result["published_pages"]
    scope = {target_id(row): row for _, row in jsonl(SCOPE / "场景.jsonl") if row["status"] == "selected"}
    by_key = {target_id(row): (manifest.parent / row["file"]).resolve() for row in execution["scenes"]}
    expected = set(scope) | set(by_key)
    if not partial:
        assert set(by_key) == set(scope)
        assert set(pages) == expected
    index = readbook / "索引.html"
    html = {index: Navigation(index)}
    html.update({path: Navigation(path) for path in pages.values()})
    assert set(pages) <= html[index].anchors
    assert set(html) - {index} == set(readbook.glob("各场/*.html"))
    flow = (FLOW / "索引.html").resolve()
    if flow.is_file():
        html[flow] = Navigation(flow)
        assert set(pages) & set(scope) <= html[flow].anchors
        if readbook == HERE and not partial:
            backlinks = {key for href in html[flow].links
                         for target, key in [local_target(flow, href)] if target == index}
            assert backlinks == set(pages) & set(scope)
    flow_grade_rows = defaultdict(dict)
    for _, edge in jsonl(FLOW / "连接证据.jsonl"):
        if edge["from"] not in scope or edge["from"] not in pages:
            continue
        raw = edge.get("grade")
        label = EDGE_GRADES.get(raw, "证据级别未登记")
        if raw in ("source_candidate", "splice_candidate"):
            assert "候选" in label and "须核" in label
        flow_grade_rows[edge["from"]][edge["edge_id"]] = [raw or "", label]
    for key, path in pages.items():
        assert html[path].flow_grades == flow_grade_rows[key], key
    links = 0
    targets = {}
    exists = {}
    for path in [index, *pages.values()]:
        for href in html[path].links:
            pair = (path if href.startswith("#") else path.parent), href
            if pair not in targets:
                targets[pair] = local_target(path, href)
            target, anchor = targets[pair]
            if target not in exists:
                exists[target] = target.is_file()
            if not exists[target]:
                raise ValueError(f"失效路径 {path} → {href}")
            if anchor and target in html and anchor not in html[target].anchors:
                raise ValueError(f"失效书签 {path} → {href}")
            links += 1

    actual = {}
    for _, row in jsonl(readbook / "逐条对照.jsonl"):
        key = target_id(row), row["step"], row.get("child"), row.get("section")
        assert key not in actual
        actual[key] = row
    expected_entries = set()
    counts = Counter()
    native_count = 0
    cursor_sources = defaultdict(set)
    native_links = 0

    def check_reference(key, step, child, section, bookmark, scene_page, execution_path):
        identity = key, step["id"], child, section
        expected_entries.add(identity)
        record = actual[identity]
        path, anchor = local_target(index, record["readbook"])
        assert path == scene_page and anchor == bookmark and anchor in html[path].anchors
        source_path, _ = local_target(index, record["execution_file"])
        assert source_path == execution_path

    for key, execution_path in by_key.items():
        node = content(execution_path)
        for step in node["steps"]:
            destinations = list(step_targets(step))
            native_destinations = {target_id(target) for target in destinations if native_target(target)}
            if not native_destinations:
                continue
            expected_links = defaultdict(set)
            for target in destinations:
                destination = target_id(target)
                if destination not in pages or destination not in native_destinations:
                    continue
                coordinate = native_target(target)
                if coordinate:
                    bookmark = cursor_bookmark(*coordinate)
                    cursor_sources[(destination, *coordinate)].add((key, step["id"]))
                    assert html[pages[destination]].cursor_positions.get(bookmark) == coordinate
                else:
                    bookmark = target["step"]
                expected_links[pages[destination]].add(bookmark)
            if key in pages:
                source = pages[key]
                parsed = [local_target(source, href) for href in html[source].relevant_article_links[step["id"]]]
                for destination, bookmarks in expected_links.items():
                    assert {anchor for path, anchor in parsed if path == destination} == bookmarks, (key, step["id"], destination)
                    native_links += len([anchor for anchor in bookmarks if anchor.startswith("native-target/")])
        if key not in pages:
            continue
        assert digest(execution_path) == result["input_scene_sha256"][key]
        local_page = pages[key]
        scoped = scope.get(key, {})
        if scoped.get("use_policy") == "site_only":
            assert all(step.get("presentation_class") == "admitted_site_only" and step.get("when")
                       for step in [*node["steps"], *node.get("native_lines", [])] if step["kind"] == "line")
        kind_counts = Counter(step["kind"] for step in node["steps"])
        counts.update(kind_counts)
        assert kind_counts == html[local_page].kind_counts
        for step in node["steps"]:
            references = [(None, step["id"]), *((x["id"], step["id"] + "/" + x["id"]) for x in child_steps(step))]
            for child, bookmark in references:
                check_reference(key, step, child, None, bookmark, local_page, execution_path)
        for section, step in native_entries(node):
            parent = native_anchor(node, section, step["id"])
            check_reference(key, step, None, section, parent, local_page, execution_path)
            for child in child_steps(step):
                check_reference(key, step, child["id"], section, f"{parent}/{child['id']}", local_page, execution_path)
            native_count += 1
    assert set(actual) == expected_entries
    assert sum(counts.values()) == result["published_step_count"]
    assert native_count == result.get("published_original_control_count", 0)
    cursor_targets = {}
    for row in result.get("native_cursor_targets", []):
        key = target_id(row)
        coordinate, site = native_target(row)
        bookmark = cursor_bookmark(coordinate, site)
        page_path, anchor = local_target(index, row["readbook"])
        assert (page_path, anchor) == (pages[key], bookmark)
        assert html[page_path].cursor_positions[bookmark] == (coordinate, site)
        cursor_targets[(key, coordinate, site)] = {(origin["node_id"], origin["step"]) for origin in row["sources"]}
        backlinks = {local_target(page_path, href) for href in html[page_path].relevant_article_links[bookmark]}
        assert all((pages[src], step) in backlinks for src, step in cursor_targets[(key, coordinate, site)] if src in pages)
    assert cursor_targets == cursor_sources
    assert sum(len(html[path].cursor_positions) for path in pages.values()) == len(cursor_targets)
    print(json.dumps({"pages": len(pages), "links": links, "step_kinds": counts,
                      "verified_flow_grades": sum(map(len, flow_grade_rows.values())),
                      "native_cursor_targets": len(cursor_targets), "native_cursor_links": native_links,
                      "step_cross_references": len(actual), "index_sha256": digest(index),
                      "summary_sha256": digest(readbook / "核验摘要.json")}, ensure_ascii=False))


def main():
    parser = ArgumentParser()
    parser.add_argument("--output", type=Path, default=HERE)
    parser.add_argument("--manifest", type=Path, default=EXEC / "r07/manifest.json")
    parser.add_argument("--partial", action="store_true")
    args = parser.parse_args()
    verify(args.output.resolve(), args.manifest.resolve(), args.partial)


if __name__ == "__main__":
    main()
