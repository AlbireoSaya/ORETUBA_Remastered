"""Chapter and presentation consistency checks adapted from the audit04/05 traversals."""
from __future__ import annotations

from wingcheck import Check, child, digest
from story import Catalog, MAIN, OTA

ATLAS = "流程图/route-atlas-r01.json"
DIRECTORY = "流程图/chapter-directory-r01.json"
GUIDE = "流程图/flow-guide-context-r01.json"
RATING = "age-rating-r01.json"


def number(value: int, data: list) -> bool:
    return type(value) is int and 0 <= value < len(data)


def graph(c: Check, g: dict, guide: dict, groups: dict, chapters: dict):
    states = g["states"]
    c.require(len(states) == guide["state_count"] == len(guide["scores"])
              and len(g["chapters"]) == guide["chapter_count"], "route.shape", GUIDE)
    c.require(bool(g["roots"]) and set(g["roots"]) == set(guide["root_states"].values()), "route.roots", GUIDE)
    c.require(set(g["chapters"]) <= chapters.keys(), "route.chapters", ATLAS)
    c.require(set(g["menus"]) <= groups.keys(), "route.menus", ATLAS)
    edges = 0
    for i, (chapter, _, exits) in enumerate(states):
        c.require(number(chapter, g["chapters"]), "route.chapter", str(i))
        for dest, menu, row in exits:
            edges += 1
            c.require(number(dest, states), "route.destination", str(i))
            if (menu, row) == (-1, -1) and type(menu) is type(row) is int:
                continue
            if not number(menu, g["menus"]):
                c.require(False, "route.menu", str(i))
                continue
            group = groups.get(g["menus"][menu], {})
            c.require(number(row, group.get("options", {})), "route.option", str(i))
    reachable = set()
    for root in g["roots"]:
        seen = set()
        todo = [root]
        terminal = False
        while todo:
            position = todo.pop()
            if not number(position, states) or position in seen:
                continue
            seen.add(position)
            exits = states[position][2]
            terminal |= not exits
            todo.extend(edge[0] for edge in exits)
        c.require(terminal, "route.no_end", str(root))
        reachable.update(seen)
    c.require(len(reachable) == len(states), "route.unreachable", ATLAS)
    c.counts.update(states=len(states), reachable=len(reachable), edges=edges, roots=len(g["roots"]))


def age(c: Check, rating: dict, gallery: dict):
    for field, key in (("pictures", "gallery_entries"), ("recalls", "recall_entries")):
        items = {row["id"] for row in gallery[field]}
        restricted, allowed = set(rating[key]), set(rating["all_ages_" + key])
        c.require(len(items) == len(gallery[field]) and restricted.isdisjoint(allowed)
                  and restricted | allowed == items, "age.partition", field)
        c.counts[field] = len(items)


def routes(c: Check, cat: Catalog):
    directory = c.index(DIRECTORY)
    chapters = directory["chapters"]
    assigned = set()
    for view in directory["views"]:
        for slot in view["nodes"]:
            key = slot["node_id"]
            c.require(key not in assigned and chapters.get(key, {}).get("page") == view["id"], "chapter.page", key)
            assigned.add(key)
    nested = set(directory["ordinary_ota_children"]) | set(directory["prelude_native_frames"])
    c.require(chapters.keys() - assigned == nested, "chapter.nested", DIRECTORY)
    for key, row in chapters.items():
        if key.startswith("Prelude:"):
            child(c.data, "prelude-chapters/source/" + key.split(":", 1)[1])
            continue
        entry = row.get("entry_step")
        c.require(key in cat.scripts and (entry in cat.scripts[key].steps or
                  (key.startswith("OTA:") and entry == cat.original[key])), "chapter.entry", key)
    roots = c.index("prelude-chapters/prelude-six-main-entries-r02.json")
    for r in roots["chapters"]:
        key = "Prelude:" + r["scene"]
        c.require(chapters[key]["entry_step"] == r["entry"] and r["source_sha256"] ==
                  digest(child(c.data, "prelude-chapters/source/" + r["scene"])), "chapter.prelude", key)
    entries = c.index("流程图/产品入口.json")["entries"]
    c.require(len({e["id"] for e in entries}) == len(entries), "chapter.products", "产品入口")
    atlas, guide = c.index(ATLAS), c.index(GUIDE)
    c.require(guide["atlas_sha256"] == digest(child(c.data, ATLAS)), "route.atlas", GUIDE)
    c.require(atlas["source_execution_tree_sha256"] == cat.trees[MAIN] and
              atlas["source_ota_execution_tree_sha256"] == cat.trees[OTA], "route.tree", ATLAS)
    slots = set()
    for view in atlas["views"]:
        for section in view["sections"]:
            for slot in section["nodes"]:
                c.require(slot["slot_id"] not in slots and slot["node_id"] in chapters,
                          "route.slot", slot["slot_id"])
                slots.add(slot["slot_id"])
            for edge in section["edges"]:
                c.require(edge["from"] in chapters and edge["to"] in chapters, "route.edge", section["id"])
    graph(c, atlas["main_reachability"], guide, cat.choices, chapters)
    rating = c.index(RATING)
    gallery = c.document("gallery-catalog", "index.json", rating["gallery_catalog_sha256"])
    age(c, rating, gallery)
    c.counts.update(chapters=len(chapters), pages=len(directory["views"]), placements=len(slots))


def program(c: Check, cat: Catalog, obj: dict, role: str) -> dict[str, set[str]]:
    c.require(obj["scene_tree_sha256"] == cat.trees[MAIN], "stage.tree", role)
    result = {}
    for rec in obj["scenes"]:
        key = rec["scene"]
        script = cat.scripts["OT:" + key]
        c.require(key not in result and rec["scene_sha256"] == script.digest, "stage.scene", key)
        actions = rec["actions"]
        ids = {r["id"] for r in actions}
        c.require(len(ids) == len(actions), "stage.duplicate", key)
        for row in actions:
            c.require(row["anchor"] in script.steps, "stage.anchor", key + "@" + row["id"])
        result[key] = ids
    return result


def stage(c: Check, cat: Catalog):
    default = "presentation-ot-source-visual-program-v1.json"
    base = program(c, cat, c.index(default), "source-visual")
    cues = c.index("presentation-ot-approx-cues-v1.json")
    c.require(cues["scene_tree_sha256"] == cat.trees[MAIN], "stage.cue_tree", MAIN)
    for scene in cues["scenes"]:
        for rec in scene["before"]:
            for action in rec["actions"]:
                if action["command"] == "ot.stage_approx":
                    c.require(action["args"]["program_id"] in base[scene["scene"]], "stage.cue", scene["scene"])
    owners = set()
    count = sum(map(len, base.values()))
    for role in ("whole-owner", "inherited-owner", "opening-owner"):
        name = "presentation-ot-" + role + "-program-v1.json"
        alt = program(c, cat, c.index(name), role)
        plan = c.index("presentation-ot-" + role + "-upgrades-v1.json")
        c.require(plan["alternate_program_file"] == name and plan["scene_tree_sha256"] == cat.trees[MAIN]
                  and plan["alternate_program_file_sha256"] == digest(child(c.data, name))
                  and plan["default_r14_program_sha256"] == digest(child(c.data, default)), "stage.plan", role)
        c.require(set(alt) == {r["scene"] for r in plan["rows"]}, "stage.planned", role)
        for row in plan["rows"]:
            key = row["scene"]
            c.require(key not in owners and cat.scripts["OT:" + key].entry == row["entry_step"] and
                      alt[key] == set(row["alternate_program_all_action_ids"]), "stage.coverage", key)
            owners.add(key)
        count += sum(map(len, alt.values()))
    c.counts.update(programs=len(base), alternate_programs=len(owners), actions=count)
