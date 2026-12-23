"""Read fixed local catalogue metadata, build the independent oracle and optionally stage a probe.

This program never launches an engine, patches a project, opens an image or reads a save.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import struct

HERE = Path(__file__).resolve().parent
Q, W, ROOT = HERE.parents[0], HERE.parents[3], HERE.parents[5]
F = ROOT / "成品/我们没有翅膀 重制版"
U = W / "编程组/Godot正式工程/重制攻坚-20261212/ui-r40/project"
TMP = ROOT / "临时/Wingless-Assets-20261219/adapter"
CAT = "77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059"
RATING = "550d61a1c743da42509667893687a393e270c3f4b994c6d8942c223d32ca6bcf"
PACK = "bd3931450894688f8fdb2d2ac0e537cfa96db8c0e788df930cca94e0706d6827"
SCHEMA = "wingless-gallery-display/1"
ROUTES = ["asuka", "kyo", "misaki", "hiyoko", "naru", "ai", "kobato"]
FILTERS = ["all"] + ROUTES + ["background", "cutin", "other"]
SUFFIX = re.compile(r"^([A-Z]+_?[0-9]+)([A-Z]{1,2})?$")
NAMES = dict(zip(ROUTES, ("明日香", "京", "美咲", "日和子", "鸣", "亚衣", "小鸠")))
DISPLAY = HERE / "gallery_display.gd"
UI, G, C = "formal/ui/gallery.gd", "gallery/gallery.gd", "formal/gallery_catalog.gd"


def digest(data):
    return sha256(data).hexdigest()


def compact(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def doc(data):
    return (compact(data) + "\n").encode()


def require(condition, note):
    if not condition:
        raise ValueError(note)


def pin(file, value):
    data = file.read_bytes()
    require(digest(data) == value, f"wrong version: {file}")
    return data


def host_sources():
    """Compare only the relevant uncompressed script members, using ui-r40/release/pck40.py's layout."""
    names = [UI, G, C, "gallery/viewer.gd", "formal/ui/ending/paper.gd", "formal/ot_gallery_replay_table.gd"]
    pack = pin(F / "Wingless.pck", PACK)
    base, table = struct.unpack_from("<QQ", pack, 24)
    count, = struct.unpack_from("<I", pack, table)
    pos = table + 4
    out = {}
    for _ in range(count):
        length, = struct.unpack_from("<I", pack, pos)
        name = pack[pos+4:pos+4+length].rstrip(b"\0").decode()
        pos += length + 4
        offset, size, _, flags = struct.unpack_from("<QQ16sI", pack, pos)
        pos += 36
        if name not in names:
            continue
        file = (U if name != names[-1] else U.parents[2] / "六源统合/project") / name
        require(flags == 0 and file.read_bytes() == pack[base+offset:base+offset+size], name)
        out[name] = file.read_text("utf8")
    require(set(out) == set(names), "incomplete host")
    require(compact(ROUTES) in out[G] and json.loads(line(out[names[-2]], "const SHORT=").split("=", 1)[1]) == NAMES,
            "host names")
    require("selected.emit(_group,_variant)\n\t_redraw()" in out["gallery/viewer.gd"], "viewer caption order")
    require(CAT in out[C] and "or _sha(bytes) != SHA:" in out[C], "host catalogue")
    return out


def line(text, part):
    return next(s for s in text.splitlines() if part in s)


def method(text, name):
    return re.search(r"(?ms)^(?:static )?func " + name + r"\(.*?(?=^(?:static )?func |\Z)", text)[0].rstrip()


def wire_in_memory(raw, file):
    """Match every context line. Neither input source nor any source tree is written."""
    diff = (HERE / "consumer.diff").read_text("utf8")
    section = diff.split("--- a/" + file + "\n+++ b/" + file + "\n")[1].split("--- a/")[0]
    src, out, at = raw.splitlines(True), [], 0
    for part in re.split(r"(?m)^@@ ", section)[1:]:
        head, *changes = part.splitlines(True)
        start, old, new, added = map(int, re.findall(r"\d+", head))
        out += src[at:start-1]
        at = start-1
        require(len(out) == new-1, "hunk coordinates")
        for delta in changes:
            require(delta[0] in " -+", "hunk line")
            if delta[0] != "+":
                require(src[at] == delta[1:], f"consumer source mismatch at {file}:{at+1}")
                at += 1
            if delta[0] != "-":
                out.append(delta[1:])
        require(at == start-1+old and len(out) == new-1+added, "hunk length")
    return "".join(out + src[at:])


def probe_source(scripts, slot):
    g, ui, c = wire_in_memory(scripts[G], G), wire_in_memory(scripts[UI], UI), scripts[C]
    for text, original, methods in [
        (g, scripts[G], ("_index_groups", "_picture_family", "_fit_filter", "_favorite", "_toggle", "_favorite_history")),
        (ui, scripts[UI], ("_visible_rows", "_allowed_card", "_allowed_by_rating", "recall_entry")),
    ]:
        for name in methods:
            require(method(text, name) == method(original, name), "changed host rule " + name)
    require(g.count("_display.slot(item,_highlights)") == 2, "shared tile and viewer slot")
    require("_display.configure(" in ui and "_display.reset()" in ui, "overlay lifecycle")
    attrs = [line(g, "var _display:="), line(g, "const PAGE_SIZE="), line(c, "const CODA :="),
             "const D = " + compact({"SHORT": NAMES}), "const OTReplay = " + compact({"TABLE": [slot]})]
    for text, methods in [
        (g, ("_view", "_fit_filter", "_picture_family", "_index_groups", "_collection", "_on_picture")),
        (ui, ("_allowed_card", "_allowed_by_rating", "_visible_rows")),
        (c, ("_shared_interlude", "entitled", "_flag")),
    ]:
        attrs.extend(method(text, name) for name in methods)
    return ((HERE / "probe.gd.in").read_text("utf8").replace("@@HOST@@", "\n\n".join(attrs))
            .replace("@@SUFFIX@@", line(g, "_suffix.compile(").strip())).encode()


def inputs(scripts):
    cat = json.loads(pin(F / "formal_data/gallery-catalog/index.json", CAT))
    age = json.loads(pin(F / "formal_data/age-rating-r01.json", RATING))
    require(age["gallery_catalog_sha256"] == CAT and age["all_ages_recall_entries"] == [], "rating matrix")
    rows = cat["pictures"] + cat["recalls"]
    for i, row in enumerate(rows):
        # The probe needs dimensions for grouping and a unique reference for BG70. No file locations.
        row["image"] = {"size": row["image"]["size"], "sha256": row["image"]["sha256"]}
        if row["kind"] == "recall":
            row["label"] = f"R{i}"
            for key in ("title_gate", "start", "return_site", "first_line"):
                row.pop(key, None)
    table = json.loads(line(scripts["formal/ot_gallery_replay_table.gd"], "const TABLE := ").split(" := ")[1])
    entry = next(x for x in table if x["scene"] == "s03_24.sob" and x["admitted"])
    slot = {k: entry[k] for k in ("scene", "admitted", "G_flag", "page", "index", "H699_action")}
    slot["entry"] = {k: entry["entry"][k] for k in ("entry_pc", "first_line")}
    slot["return"] = {"ret_pc": entry["return"]["ret_pc"]}
    bgs = [r for r in rows if r["kind"] == "background" and r["label"] == "BG70" and "OT:s03_24.sob" in r["visits"]]
    require(len(bgs) == 1 and entry["G_flag"] == 681, "special BG70 slot")
    coda = {"id": "recall:OT:s03_24.sob", "kind": "recall", "source": "OT", "scene": "s03_24.sob",
            "label": "奈落往事", "routes": ["common"], "image": bgs[0]["image"], "visits": [],
            "gates": [["ot_flags", 681]], "title_gate": [entry["page"], entry["index"], entry["H699_action"]],
            "start": entry["entry"]["entry_pc"], "first_line": entry["entry"]["first_line"],
            "return_site": entry["return"]["ret_pc"]}
    safe = {"picture": dict.fromkeys(age["all_ages_gallery_entries"], True), "recall": {}}
    blocked = {"picture": dict.fromkeys(age["gallery_entries"], True),
               "recall": dict.fromkeys(age["recall_entries"], True)}
    require(len(cat["pictures"]) == 1159 and len(cat["recalls"]) == 26, "catalogue size")
    require(not safe["picture"].keys() & blocked["picture"].keys(), "overlap")
    return {"rows": rows, "coda": coda, "safe": safe, "blocked": blocked}, slot


def check_map(payload, pictures):
    data = json.loads(payload)
    require(doc(data) == payload and len(payload) <= 262144, "compact UTF-8 JSON + LF required")
    require(set(data) == {"schema", "catalog_sha256", "pictures"} and data["schema"] == SCHEMA
            and data["catalog_sha256"] == CAT and isinstance(data["pictures"], dict), "wrong display file")
    for pid, tag in data["pictures"].items():
        require(pid in pictures and set(tag) == {"kind", "routes"}, "unknown picture or field")
        kind, routes = tag["kind"], tag["routes"]
        require(isinstance(routes, list) and (kind in ("background", "cutin") and not routes or
                kind == "cg" and routes and (routes == ["other"] or routes == [k for k in ROUTES if k in routes])),
                "bad display tag")
        require(any(pictures[pid][k] != tag[k] for k in tag), "unchanged entry")
    return data["pictures"]


def synthetic(pictures, blocked):
    # Artificial changes exercise all directions. These are never catalogue judgements.
    changes, sweep = {}, {}
    for i, (pid, row) in enumerate(pictures.items()):
        label = row["label"]
        if label in {"ORE05A", "ASU10", "CIN074A"}:
            changes[pid] = {"kind": "background", "routes": []}
        if label in {"ORE05B", "ASU10A", "CIN074B"}:
            changes[pid] = {"kind": "cg", "routes": ["asuka", "misaki"]}
        if label in {"ORE05C", "ASU10B"}:
            changes[pid] = {"kind": "cutin", "routes": []}
        if label in {"ORE05D", "ASU10C", "BG70"}:
            changes[pid] = {"kind": "cg", "routes": ["kyo"]}
        sweep[pid] = ({"kind": ("background" if i % 2 else "cutin"), "routes": []}
                      if row["kind"] == "cg" else {"kind": "cg", "routes": ROUTES if i % 2 else ["other"]})
    changes[next(pid for pid in blocked if pictures[pid]["kind"] == "cg")] = {"kind": "background", "routes": []}
    require(len(changes) == 13, "synthetic coverage")
    return {"mixed": changes, "sweep": sweep}


def key_for(r):
    match = SUFFIX.fullmatch(r["label"].upper())
    if match is None or r["kind"] == "recall":
        return r["id"]
    # Equality classes only. The production _index_groups constructs the actual string key.
    return (r["kind"], match[1], tuple(r["sources"]), tuple(r["image"]["size"]), tuple(r["routes"]))


def scenarios(rows):
    flags, history = defaultdict(dict), {}
    for row in rows:
        for bank, flag in row["gates"]:
            if flag % 3 == 1:
                flags[bank][str(flag)] = 1
        for scene in row["visits"]:
            if sum(scene.encode()) % 7 == 0:
                history[scene] = True
    flags["ot_flags"].update({"28": 1, "29": 0, "30": 1, "31": 0, "681": 1})
    flags["side_ota"]["249"] = 1
    flags["np_r10_completed_chapters"] = [next(r["scene"].split(":")[-1] for r in rows if r.get("source") == "NP")]
    for key, mode, safe, profile, seen in [
        ("full", "cleared", False, {"side_ota": {"249": 1}}, {}),
        ("safe", "cleared", True, {}, {}),
        ("locked", "personal", False, {}, {}),
        ("partial", "personal", False, flags, history),
        ("partial_safe", "personal", True, flags, history),
        ("coda_only", "personal", False, {"ot_flags": {"681": 1}}, {}),
        ("all_visits", "personal", False, {}, dict.fromkeys((s for r in rows for s in r["visits"]), True)),
        ("missing_ota", "cleared", False, {}, {}),
        ("missing_rating", "cleared", True, {}, {}),
    ]:
        yield dict(key=key, mode=mode, all_ages=safe, rules=key != "missing_rating", profile=profile, history=seen)


def admitted(r, case):
    profile = case["profile"]

    def flag(bank, index):
        return profile.get(bank, {}).get(str(index), 0) > 0

    if r.get("source") == "OTA" and not flag("side_ota", 249):
        return False
    if case["mode"] == "cleared":
        return True
    if r.get("source") == "NP":
        return r["scene"].split(":")[-1] in profile.get("np_r10_completed_chapters", [])
    if r["gates"]:
        return any(flag(*g) for g in r["gates"])
    return any(s in case["history"] for s in r["visits"])


def family(r):
    if r["kind"] == "background":
        return "背景"
    if r["kind"] == "cutin":
        return "切入图"
    return "·".join(NAMES[k] for k in r["routes"] if k in NAMES) or "其他"


def matches(r, key):
    if key == "all":
        return True
    if r["kind"] in ("background", "cutin"):
        return key == r["kind"]
    return key in r["routes"] or key == "other" and (not r["routes"] or "common" in r["routes"])


def expected(data, case, tags):
    rows = data["rows"] + [data["coda"]]
    order = list(range(len(rows)))
    if case["all_ages"]:
        order = [i for i in order if case["rules"] and rows[i]["id"] in data["safe"]["picture"]]
    spots = [n for n, i in enumerate(order) if rows[i]["kind"] == "cg"]
    cg = sorted((order[n] for n in spots), key=lambda i: rows[i]["id"] in data["blocked"]["picture"])
    for n, value in zip(spots, cg):
        order[n] = value
    groups = {"cg": defaultdict(list), "recall": defaultdict(list)}
    for i in order:
        r = rows[i]
        groups["recall" if r["kind"] == "recall" else "cg"][key_for(r)].append(i)
    allowed = {i for i in order if admitted(rows[i], case)}
    views, stats = [], {}
    for tab, buckets in groups.items():
        names, titles = Counter(), {}
        for key, indices in buckets.items():
            first = rows[indices[0]]
            base = family(first)
            names[base] += 1
            titles[key] = first["label"] if tab == "recall" else f"{base}-{names[base]}"
        for selected in FILTERS:
            if tab == "recall" and selected in ("background", "cutin"):
                continue
            cards = []
            for number, (key, indices) in enumerate(buckets.items(), 1):
                opened = [i for i in indices if i in allowed]
                keep = [i for i in opened if matches(tags.get(rows[i]["id"], rows[i]), selected)]
                if not keep and (opened or not matches(rows[indices[0]], selected)):
                    continue
                cover, title = -1, ""
                if keep:
                    cover = opened[-1] if opened[-1] in keep else keep[0]
                    tag = tags.get(rows[cover]["id"])
                    title = titles[key] if tag is None else ("多人" if len(tag["routes"]) > 1 else family(tag)) + f"·{number}"
                cards.append([len(cards)+1, indices[0], keep, cover, title])
            for only in [False, True]:
                result = [x for x in cards if not only or (x[2] and x[1] % 3 == 0)]
                visible = [i for x in result for i in x[2]]
                require(len(visible) == len(set(visible)) and set(visible) <= allowed, "admission failure")
                if selected == "all" and not only:
                    require(set(visible) == {i for i in allowed if (rows[i]["kind"] == "recall") == (tab == "recall")},
                            "lost variant")
                views.append([tab, selected, only, digest(compact(result).encode())])
                if not only:
                    stats[f"{tab}/{selected}"] = [len(result), sum(bool(x[2]) for x in result), len(visible)]
    return views, stats


def build(real=None):
    scripts = host_sources()
    data, slot = inputs(scripts)
    pictures = {row["id"]: row for row in data["rows"] if row["kind"] != "recall"}
    files = {"project.godot": b'config_version=5\n[application]\nconfig/name="WinglessGalleryMetadata"\n',
             "gallery/gallery_display.gd": DISPLAY.read_bytes(), "probe.gd": probe_source(scripts, slot)}
    maps = {"baseline": {}, **synthetic(pictures, data["blocked"]["picture"])}
    if real:
        maps["library"] = check_map(real, pictures)
    report = {"catalog_sha256": CAT, "rating_sha256": RATING, "pack_sha256": PACK, "runs": {}}
    data.update(runs={}, expected=0)
    baseline = {}
    for name, tags in maps.items():
        if name != "baseline":
            overlay = real if name == "library" else doc(dict(schema=SCHEMA, catalog_sha256=CAT, pictures=tags))
            require(check_map(overlay, pictures) == tags, name)
            files[name + ".json"] = overlay
        run = {"changes": len(tags), "cases": {}}
        if name != "baseline":
            run["display_sha256"] = digest(overlay)
        report["runs"][name] = run
        data["runs"][name] = []
        for case in scenarios(data["rows"]):
            key = case["key"]
            views, stats = expected(data, case, tags)
            if name == "baseline":
                baseline[key] = views, stats
            else:
                original, before = baseline[key]
                require(stats["cg/all"] == before["cg/all"], "changed all count")
                require([v for v in views if v[0] == "recall"] == [v for v in original if v[0] == "recall"],
                        "changed recall")
                if key in ("locked", "missing_rating"):
                    require(original == views, "hidden metadata leak")
            if key == "full":
                require(stats["cg/all"] == [750, 750, 1159] and stats["recall/all"] == [27, 27, 27], key)
            if key == "safe":
                require(stats["cg/all"][2] == 940 and stats["recall/all"] == [0, 0, 0], key)
            if key == "coda_only":
                require(stats["recall/all"][1:] == [1, 1], key)
            if key == "missing_ota":
                require(stats["recall/all"][1:] == [17, 17], key)
            run["cases"][key] = {"views": len(views), "digest": digest(doc(views)),
                                "counts": stats if key in ("full", "safe") else {k:stats[k] for k in ("cg/all","recall/all")}}
            data["runs"][name].append(dict(case, views=views))
            data["expected"] += len(views)
    files["fixture.json"] = doc(data)
    report["views"] = data["expected"]
    report["probe"] = {name: {"sha256": digest(value), "bytes": len(value)} for name, value in files.items()}
    return report, files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library", action="store_true", help="also validate Q/library/display.json")
    parser.add_argument("--stage", metavar="NAME", help="write a new isolated fixture set under T/adapter/NAME")
    args = parser.parse_args()
    real = (Q / "library/display.json").read_bytes() if args.library else None
    report, files = build(real)
    if args.stage:
        require(re.fullmatch("[a-z][a-z0-9_-]{0,30}", args.stage), "use a short subdirectory name")
        out = TMP / args.stage
        require(out.resolve().parent == TMP and TMP.resolve() == TMP, "unexpected stage root")
        out.mkdir(parents=True, exist_ok=False)
        for key, data in files.items():
            file = out / key
            file.parent.mkdir(parents=True, exist_ok=True)
            with file.open("xb") as stream:
                stream.write(data)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
