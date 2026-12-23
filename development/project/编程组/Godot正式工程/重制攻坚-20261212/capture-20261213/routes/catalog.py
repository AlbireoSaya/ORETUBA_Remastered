"""Compile stable display names and routes from the installed release. No player or save access."""
from collections import Counter, defaultdict, deque
from hashlib import file_digest
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[6]
GAME = ROOT / "成品/我们没有翅膀 重制版"
DATA = GAME / "formal_data"
FLOW = DATA / "流程图"
PIN = "d672a5c286a76c03b1ed06f9b0f2664348140b9da8bd6283218303b84a0c8814"
LABELS = dict(zip("common asuka kyo hiyoko naru ai kobato misaki prelude ota np".split(),
                  "共通 渡来明日香 山科京 玉泉日和子 凤鸣 香田亚衣 羽田小鸠 林田美咲 前奏诗 后日谈 涅布＊普拉斯·渡来明日香".split(), strict=True))
FILMS = {
    "ot.op1":"本篇 OP1", "ot.op2":"本篇 OP2", "ota.op":"后日谈 OP", "np.logo":"涅布＊普拉斯 厂牌动画",
    "np.op":"涅布＊普拉斯 OP", "otv.misaki.ed":"林田美咲 ED", "ot.credits.sr_00":"渡来明日香 ED",
    "ot.credits.sr_01":"山科京 ED", "ot.credits.sr_02":"玉泉日和子 ED", "ot.credits.sr_03":"凤鸣 ED",
    "ot.credits.sr_04":"羽田小鸠 ED", "otr.credits.sr_05":"香田亚衣 ED",
    "ota.credits.24_5b":"后日谈 五人五色 G-END ED", "np.credits.end_oretuba":"涅布＊普拉斯 渡来明日香 ED",
}


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8", newline="\n")


def age_info(rule):
    ranges = rule.get("ranges", [])
    if rule.get("full"):
        return "replacement_only" if ranges else "excluded"
    return "partial" if ranges else "normal"


def scenes(numbers, directory, atlas):
    programs = {}
    for base in (DATA / "执行稿/r07", DATA / "ota-compiled-r01"):
        for x in read(base / "manifest.json")["scenes"]:
            programs[x["source"] + ":" + x["scene"]] = (base / x["file"], x["sha256"])
    cards = defaultdict(list)
    for view in atlas["views"]:
        for group in view["sections"]:
            for item in group["nodes"]:
                cards[item["node_id"]].append(item["slot_id"])
    ratings = read(DATA / "age-rating-r01.json")["scenes"]
    assert set(numbers) == set(directory["chapters"]) and set(ratings) <= set(numbers)
    assert len(numbers) == len(set(numbers.values())) == 699
    out = {}
    for node, ident in numbers.items():
        route, number = ident.split("-")
        source, scene = node.split(":", 1)
        if source == "Prelude":
            path = GAME / "prelude-source/integration/full-pack/scenes" / (scene + ".json")
            sha = digest(path)
        else:
            path, sha = programs[node]
            assert sha == digest(path), node
        doc = read(path)
        assert (doc["source"], doc["scene"]) == (source, scene), node
        steps = doc["steps"]
        ids = [x["id"] for x in steps]
        raw = ratings.get(node, {})
        blocked = {s for r in raw.get("ranges", []) for s in [r["start"], *r["steps"]]}
        lines = [x["id"] for x in steps if x["kind"] == "line" and x["id"] not in blocked]
        mode = age_info(raw)
        if mode in ("replacement_only", "excluded"):
            lines = []
        panels = []
        for r in raw.get("ranges", []):
            panel = dict(source_step=r["start"], resume_step=r["resume"])
            if mode == "partial" and (r["resume"] in ids or r.get("carry_source_predecessor") in ids):
                start = ids.index(r["resume"]) if r["resume"] in ids else ids.index(r["carry_source_predecessor"])+1
                first = next((s for s in ids[start:] if s in lines), None)
                if first:
                    panel["first_safe_line"] = first
            panels.append(panel)
        card = directory["chapters"][node]
        name = card.get("title") or directory["prelude_native_frames"].get(node, {}).get("source_title")
        title = f"{LABELS[route]}{int(number)} " + (name or ("职员表" if scene == "staff.sob" else scene))
        kind = "ed" if node == "Prelude:staff.sob" else "story"
        out[node] = dict(id=ident, title=title, route=route, kind=kind, capture_mbps=4 if kind=="story" else 6,
                         node=node, cards=cards[node], age=mode, replacements=panels,
                         program=path.relative_to(GAME).as_posix(), sha256=sha, static_safe_lines=len(lines),
                         last=lines[-1] if lines else None)
        if ident == "common-126":
            out[node]["before_otr_choice"] = lines[101]
    return out


def media():
    movies = {m["asset_key"]: m.get("file_relative_path") or m.get("path","").removeprefix("res://") for m in read(DATA / "presentation-movies.json")["movies"]}
    result = []
    for key, f in read(DATA / "影片合同-r01.json")["entries"].items():
        if f["scope"] == "out_of_product_reference":
            continue
        trigger = f["trigger"]
        asset = (f.get("media") or {}).get("asset_key")
        ident = "main-op-01" if key == "ot.op1" else "media-" + key.replace(".", "-").replace("_", "-")
        result.append(dict(id=ident, native_identity=key, title=FILMS[key], capture_mbps=6,
                           kind="ed" if FILMS[key].endswith("ED") else "op", scope=f["scope"],
                           trigger=trigger, mode=f["mode"], path=movies.get(asset)))
    result.append(dict(id="media-prelude-op",native_identity="prelude.main_movieplay",title="前奏诗 OP",
                       kind="op",scope="native_progress",capture_mbps=6,
                       trigger=dict(source="Prelude",scene="main.sob",site=2880,before="Prelude:buru03.sob")))
    assert len(result)==15
    return result


def main_graph(atlas, guide, nodes):
    graph = atlas["main_reachability"]
    names, menus, states = (graph[k] for k in ("chapters", "menus", "states"))
    def node(s):
        return names[states[s][0]] if s is not None else None
    def tag(s):
        return nodes[node(s)]["id"] if s is not None else None
    # Each new arc is reached by a shortest forward walk from any already retained
    # checkpoint. The original state graph keeps deferred decisions across joins.
    start = guide["root_states"]["0000"]
    tree = {start:None}
    chosen = []
    seen = set()
    while True:
        queue = deque((s, []) for s in tree)
        visited = set(tree)
        new = []
        while queue and not new:
            s, path = queue.popleft()
            if not tag(s).startswith("common-"):
                continue
            for dest, m, row in states[s][2] or [[None,-1,-1]]:
                goal = (tag(s), tag(dest), m, row)
                arc = (s, dest, m, row, goal)
                if goal not in seen:
                    new = [*path, arc]
                    break
                if dest is not None and dest not in visited:
                    visited.add(dest)
                    queue.append((dest, [*path, arc]))
        if not new:
            break
        for s, dest, m, row, goal in new:
            seen.add(goal)
            index = len(chosen)
            if dest is not None and tag(dest).startswith("common-"):
                tree.setdefault(dest,index)
            chosen.append(dict(state=s, target_state=dest, node=node(s), to=node(dest), parent=tree[s],
                               menu=menus[m] if m>=0 else None, row=row))
    branches = sorted({(menus[m],row, node(t)) for _,_,arcs in states for t,m,row in arcs if m>=0})
    assert len(branches)==56 and len({e["node"] for e in chosen})==229
    return chosen, branches


def build():
    assert digest(GAME / "Wingless.pck") == PIN
    directory = read(FLOW / "chapter-directory-r01.json")
    atlas = read(FLOW / "route-atlas-r01.json")
    guide = read(FLOW / "flow-guide-context-r01.json")
    assert guide["atlas_sha256"] == digest(FLOW / "route-atlas-r01.json")
    nodes = scenes(read(HERE / "numbering.json"),directory,atlas)
    chosen, branches = main_graph(atlas,guide,nodes)
    inputs = {p.relative_to(DATA).as_posix():digest(p) for p in (
        FLOW / "chapter-directory-r01.json", FLOW / "route-atlas-r01.json", FLOW / "flow-guide-context-r01.json",
        DATA / "age-rating-r01.json",DATA / "影片合同-r01.json", DATA / "presentation-movies.json",
        DATA / "执行稿/r07/manifest.json", DATA / "ot-opening-zh-cn-r01.json",
        DATA / "chapter-entry/chapter-entry-r01.bin")}
    data = dict(release_pck_sha256=PIN, inputs=inputs, nodes=nodes, media=media(),
                root_states=guide["root_states"], branches=branches,
                prelude_links=[x for x in directory["layout_edges"] if x["from"].startswith("Prelude:")],
                common=chosen)
    write(HERE / "catalog.json", data)
    with (HERE / "章节清单.tsv").open("w", encoding="utf-8-sig", newline="\n") as f:
        print("编号","章节或影片名","码率Mbps","全年龄处理","正式节点或影片合同","章卡数",sep="\t",file=f)
        for a in list(nodes.values()) + data["media"]:
            mode = dict(normal="正常", excluded="整场排除", partial="原位替代", replacement_only="仅保护图",
                        product="原位播放", conditional_system_entry="条件触发", native_progress="累计触发")
            print(a["id"],a["title"],a["capture_mbps"],mode[a.get("age",a.get("scope"))],
                  a.get("node",a.get("native_identity")),len(a.get("cards",[])),sep="\t",file=f)
    print(Counter(v["age"] for v in nodes.values()),len(chosen),len(branches))


if __name__ == "__main__":
    build()

