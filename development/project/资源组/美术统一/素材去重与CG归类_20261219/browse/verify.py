"""Additional read-only consumer checks. No image decoding or browser required."""
import json
import re
from collections import Counter
from html.parser import HTMLParser

from build import HERE, Q, digest, lines, preview_approved, read, require, unique


def data(name):
    raw = (HERE / f"{name}.js").read_text(encoding="utf-8")
    prefix = f"window.WINGS_{name.upper()}="
    require(raw.startswith(prefix) and raw.endswith(";\n"), ("bad script shell", name))
    return json.loads(raw[len(prefix):-2])


class PageInspector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.assets = []
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        require(tag not in {"img", "iframe", "audio", "video", "source", "embed", "object", "base"},
                ("static media", tag))
        for field, text in attrs:
            require(not field.startswith("on") and field not in {"srcset", "style"}, ("inline", tag))
            if field == "id":
                require(text not in self.ids, ("duplicate element", text))
                self.ids.add(text)
            if field in {"src", "href"}:
                self.assets.append((tag, text))


def inspect_html():
    page = PageInspector()
    page.feed((Q / "素材总览.html").read_text(encoding="utf-8"))
    require(page.assets == [("link", "./browse/style.css"), ("script", "./browse/cards.js"),
                            ("script", "./browse/view.js"), ("a", "#results")], "unexpected static resources")
    js = (HERE / "view.js").read_text(encoding="utf-8")
    require(set(re.findall(r'\$\("(\w+)"\)', js)) <= page.ids, "missing HTML IDs")
    require(not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|new Image|XMLHttpRequest|"
                          r"\bfetch\(|(?:local|session)Storage|(?:^|\s)eval\(", js), "unsafe rendering or storage")
    require("url(" not in (HERE / "style.css").read_text(encoding="utf-8"), "unexpected background image")
    require(len(re.findall(r"(?<!\w)img\.src\s*=", js)) == 1, "multiple image sinks")


def negative_tests(r, v):
    checks = 0
    for field, value in [
            ("preview_ok", 1), ("review", True), ("age_gate", "restricted"), ("gallery_gate", "restricted"),
            ("selected_gate", "restricted"), ("conflicts", ["待核"]), ("pending", ["待核"]), ("rating_hits", [1]),
            ("kind", "uncertain"), ("visual_age_gate", ""), ("age_evidence", {})]:
        require(not preview_approved(r | {field: value}, v), ("accepted invalid entry", field))
        checks += 1
    for field, value in [
            ("key", "x:invalid"), ("path", "_changed.png"), ("sha256", "0" * 64), ("review", True),
            ("age_gate", "unknown"), ("preview_ok", "true"), ("inspection", ""), ("evidence", []),
            ("age_evidence", None), ("kind", "uncertain")]:
        require(not preview_approved(r, v | {field: value}), ("accepted invalid evidence", field))
        checks += 1
    require(not preview_approved(r, None), "missing evidence accepted")
    return checks + 1


def main():
    inspect_html()
    manifest = read(HERE / "manifest.json")
    for name, sha in manifest["inputs"].items():
        require(digest(Q / name) == sha, ("stale inputs", name))
    for name, sha in manifest["outputs"].items():
        require(digest(HERE / name) == sha, ("stale output", name))
    cards, detail = data("cards"), data("detail")
    entries = unique(Q / "library/entries.jsonl")
    visual = unique(Q / "visual/visual.jsonl")
    cast = unique(Q / "cast/cast.jsonl")
    roles = dict(zip(("asuka","kyo","hiyoko","naru","ai","kobato","misaki"),
                     ("渡来明日香","山科京","玉泉日和子","凤鸣","香田亚衣","羽田小鸠","林田美咲")))
    require(manifest["version"] == cards["version"] == detail["version"], "mixed versions")
    require(len(entries) == len(cards["index"]) == len(detail["details"]) == 3542, "record count")
    require(len({r["sha256"] for r in cards["index"]}) == 3509, "object count")
    grants = {k for k, r in entries.items() if r["preview_ok"] is True}
    require(grants == set(cards["allow"]), "permission drift")
    for i, key in enumerate(entries):
        expected = entries[key]
        row = cards["index"][i] | detail["details"][i]
        require(all(row[f] == expected[f] for f in row if f != "source_names"), ("lost identity", key))
        personal = set(row["personal_routes"])
        require(personal <= roles.keys() and (not personal or row["kind"]=="cg"), ("bad personal type",key))
        if personal:
            leaders = cast[key]["primary"]
            if leaders:
                require(personal == {code for code,name in roles.items() if name in leaders},
                        ("companion treated as lead", key))
            else:
                require(personal <= set(row["personal_gallery"] + row["reviewed_gallery"]),
                        ("missing original gallery evidence", key))
        require(set(row["personal_gallery_selected"]) <= set(row["personal_gallery"]) <= set(row["archival_gallery"]),
                ("lost original gallery", key))
        if key not in grants:
            continue
        approved = cards["allow"][key]
        require(approved == [row["path"],row["sha256"],row["width"],row["height"]], ("binding drift", key))
        v = visual[key]
        require(v.get("preview_ok") is True and v["age_gate"] == "all_ages" and
                (v["path"],v["sha256"]) == (row["path"],row["sha256"]) and not v["review"] and
                not row["review"] and not row["conflicts"], ("unverified visual", key))
    rejected = sum(negative_tests(entries[k], visual[k]) for k in grants)
    groups = unique(Q / "editions/groups.jsonl", "group_id")
    require(len(groups) == len(cards["editions"]) == manifest["editions"], "group count")
    keys, files, modes = set(), set(), Counter()
    ready = 0
    for ed in cards["editions"]:
        source = groups[ed["id"]]
        members = [cards["index"][i] for i in ed["slots"]]
        require([r["key"] for r in members] == source["preferred_keys"], "priority drift")
        require(ed["files"] == len({r["sha256"] for r in members}), "version count")
        if ed["partitions"] > 1:
            require(ed["files"] == 1, "cross-partition folding")
        require(keys.isdisjoint(source["keys"]) and files.isdisjoint(source["sha256s"]), "repeated result")
        keys.update(source["keys"])
        files.update(source["sha256s"])
        modes[source["mode"]] += 1
        ready += bool(grants.intersection(source["keys"]))
    require(keys == entries.keys() and len(files) == manifest["objects"], "missing result")
    for part in ("images", "media"):
        bundle = data(part)
        stats = manifest["counts"][part]
        require(bundle["version"] == manifest["version"] and bundle["stats"] == stats, ("stale bundle", part))
        actual = {g[0]:g for g in bundle["groups"]}
        require(len(actual) == stats["object_count"] == len(bundle["groups"]), ("duplicate SHA", part))
        require(sum(len(g[3]) for g in actual.values()) == stats["path_count"], ("path total", part))
        for item in lines(Q / part / "aliases.jsonl"):
            group = actual[item["sha256"]]
            require(group[1] == item["bytes"] and any(bundle["dirs"][p[0]] + "/" + p[1] == item["path"]
                    for p in group[3]), ("address mismatch", part))
        del bundle, actual
    print(json.dumps({"version":manifest["version"], "records":len(entries), "files":len(files),
                      "screens":len(groups), "mode_counts":modes, "approved_keys":len(grants),
                      "personal_source_rows":sum(bool(r["personal_routes"]) for r in entries.values()),
                      "original_page_rows":sum(bool(r["archival_gallery"]) for r in entries.values()),
                      "approved_screens":ready, "negative_gate_cases":rejected,
                      "all_alias_addresses_match":True},ensure_ascii=False))


if __name__ == "__main__":
    main()
