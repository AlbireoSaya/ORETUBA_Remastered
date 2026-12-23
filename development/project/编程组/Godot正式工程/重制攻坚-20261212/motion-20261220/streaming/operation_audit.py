"""OT source-visual program audit. No image, script text or user data is read."""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import report as r

TABLE = r.HERE.parent / "identity/project/motion/identity"
DATA = r.I / "metrics/base01-pair/host/formal_data"
PROGRAMS = ["source-visual", "opening-owner", "whole-owner", "inherited-owner"]
CLEAR = {106396,106844,108336,108632,109552,109848,116144}
READY = {108908,110124,110240,110656,115772}
KINDS = {110124:"strip",110240:"scroll",110656:"filter"}
PINS = {}


def read(path):
    PINS[path.name] = r.sha(path)
    return r.read(path)


def inventory():
    source = read(TABLE / "source-OT.json")
    actors = read(TABLE / "index.json")
    by_actor = {}
    sites = {}
    for scene, rows in source["scenes"].items():
        for pc, use, role, index in rows:
            view = source["views"][index]
            id0 = actors["aliases"].get(view[0], view[0])
            actor = actors["actors"].get(id0)
            if not actor or view[11]:
                continue
            if actor not in by_actor:
                by_actor[actor] = read(TABLE / ("profile-" + actor + ".json"))
            item = by_actor[actor].get(id0)
            if not item or not item.get("eligible") or actor != item.get("actor_id"):
                continue
            assert role in {"portrait_pose","portrait_set"}
            assert (scene,pc) not in sites
            assert all(item.get(k) for k in ("character_id","pose_id","outfit","camera"))
            sites[scene,pc] = {"id":id0, "actor":actor, "site":pc,"use":use,
                               "asset_key":view[1], "size":view[2], "role":role,
                               **{k:item[k] for k in ("character_id","pose_id","outfit","camera")}}
    return sites


def evidence(actor):
    return {k:actor[k] for k in ("site","id","pose_id","use","role","size")}


def matrix():
    issuances = inventory()
    all_sites, sources = {}, defaultdict(list)
    dupe = Counter()
    for program in PROGRAMS:
        doc = read(DATA/f"presentation-ot-{program}-program-v1.json")
        for group in doc["scenes"]:
            scene = group["scene"]
            for activity in group["actions"]:
                key = (scene,activity["origin_site"]["offset"])
                if key in all_sites:
                    assert activity["operations"] == all_sites[key]["operations"]
                    assert activity["id"] == all_sites[key]["id"]
                    dupe[program] += 1
                all_sites[key] = activity
                sources[key].append(program)
    scenes = defaultdict(list)
    for (scene, pc), row in sorted(all_sites.items()):
        scenes[scene].append((pc,row))
    summary = Counter()
    results = []
    for scene, timeline in scenes.items():
        layers = [{},{}]
        backdrop = [None,None]
        sequence = {}
        changed = [set(),set()]
        for idx, (pc, activity) in enumerate(timeline):
            site = activity["origin_site"]
            sequence[pc] = idx
            for op in activity["operations"]:
                method,args = op["method"],op["args"]
                g = args.get("group")
                if method == "copy_front_to_back":
                    layers[1] = dict(layers[0])
                    backdrop[1] = backdrop[0]
                    changed[1] = set()
                elif method == "clear_group":
                    layers[g] = {}
                    changed[g].add("clear")
                elif method == "stage_visual" and args["op"] == "prepare":
                    if args.get("clear"):
                        layers[g] = {}
                        changed[g].add("clear")
                    backdrop[g] = (args.get("asset_key"),args.get("color"))
                    changed[g].add("background")
                elif method == "dynamic_background_prepare":
                    backdrop[1] = None
                    changed[1].add("dynamic")
                elif method == "actor":
                    slot = args["slot"]
                    if args["key"] in ["","0"]:
                        layers[g].pop(slot,None)
                    else:
                        item = issuances.get((scene,pc))
                        if item is None:
                            summary["unknown_actor_sites"] += 1
                        layers[g][slot] = item
                    changed[g].add("actor")
                elif method in ("layer","place","portrait_effect","motion","portrait_zoom") and g in (0,1):
                    changed[g].add(method)
                elif method == "transition":
                    summary["transitions"] += 1
                    spec = args["spec"]
                    helper = spec["helper"]
                    assert helper == site["callee"]
                    assert helper in CLEAR | READY
                    if helper in CLEAR:
                        layers[1] = {}
                        backdrop[1] = backdrop[0] if helper==116144 else None
                    if helper == 115772:
                        summary["single_actor_wrappers"] += 1
                        assert [x["method"] for x in activity["operations"]] in (
                            ["copy_front_to_back","actor","transition"],
                            ["copy_front_to_back","actor","place","transition"])
                    kind = KINDS.get(helper)
                    if not kind and helper in READY:
                        kind = "cross" if spec["raw_stack"][1] == 4294967295 else "rule"
                    prior, incoming = layers
                    changed_slots = {slot for slot in set(prior)|set(incoming)
                                     if (prior.get(slot) or {}).get("id") != (incoming.get(slot) or {}).get("id")}
                    chain = set(activity.get("approx_chain",[])) | {activity["id"]}
                    for slot in sorted(prior.keys() & incoming.keys()):
                        left,right = prior[slot], incoming[slot]
                        if not left or not right or left["id"] == right["id"]:
                            continue
                        if left["actor"] != right["actor"] or left["character_id"] != right["character_id"]:
                            continue
                        if left["pose_id"] == right["pose_id"]:
                            summary["same_pose_different_image"] += 1
                            continue
                        # A shared source address is the only join. Never classify by stem.
                        a,b = sequence[left["site"]],sequence[right["site"]]
                        early = min(a,b)
                        span = timeline[early:idx+1]
                        same_program = set.intersection(*(set(sources[scene,step]) for step,_ in span))
                        together = bool(same_program) and all(row["id"] in chain for _,row in span)
                        shared_gate = together and all(row["args"].get("source_gate") == {"flag":905,"equals":0}
                                                      for _,row in span)
                        bg_known = None not in backdrop
                        bg_changed = bg_known and backdrop[0] != backdrop[1]
                        other = bool(changed_slots - {slot})
                        next_only = helper == 115772
                        if next_only:
                            assert not other and not bg_changed
                        category = ("single_assignment" if next_only else
                                    "backdrop_and_layers" if bg_changed and other else
                                    "backdrop" if bg_changed else "layers" if other else
                                    "other_or_pending")
                        row = {
                            "scene":scene,"site":pc,"slot":slot,"helper":helper,"kind":kind,"actor":left["actor"],
                            "old":evidence(left),"new":evidence(right),"changed_slots":sorted(changed_slots),
                            "other_slots":sorted((set(prior)|set(incoming)) - {slot}),
                            "backdrop_known":bg_known, "category":category,"same_outfit":left["outfit"]==right["outfit"],
                            "same_camera":left["camera"]==right["camera"],"new_page_ops":sorted(changed[1]),
                            "programs":sorted(same_program),"span":len(span),
                            "one_chain":together,"shared_905_zero":shared_gate, "guarded":any(row.get("approx_guard_skip") for _,row in span),
                            "forward_old_to_new":a<b,
                            "new_bound_here":timeline[b][1]["id"] in chain,
                        }
                        results.append(row)
                    layers.reverse()
                    backdrop.reverse()
                    changed = [set(),set()]
    mixed = [x for x in results if x["category"] in ("backdrop","layers","backdrop_and_layers")]
    by_scene=defaultdict(list)
    for row in mixed:
        by_scene[row["scene"]].append([row["site"],row["slot"],row["actor"],row["category"],row["kind"],row["shared_905_zero"]])
    summary.update({"total_program_uses":sum(map(len,sources.values())),"unique_program_sites":len(all_sites),
                    "mixed_candidates":len(mixed),"mixed_scenes":len(by_scene),"mixed_sites":len({(x["scene"],x["site"]) for x in mixed}),
                    "program_scenes":len(scenes),"identity_sites":len(issuances),"pose_pairs":len(results)})
    return {"sha256":PINS,"summary":dict(summary),"overlap":dict(dupe),
            "categories":dict(Counter(x["category"] for x in results)),
            "mixed_by_scene":dict(by_scene),"rows":results}


def main():
    cli = argparse.ArgumentParser()
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--save")
    mode.add_argument("--verify")
    opt = cli.parse_args()
    data = matrix()
    content = (json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode("utf8")
    print(data["summary"])
    for label,n in data["categories"].items():
        rows = [x for x in data["rows"] if x["category"]==label]
        print(label,n,len(set(x["scene"]for x in rows)),dict(Counter(x["kind"]for x in rows)),
              "chain",sum(x["one_chain"]for x in rows),"same_gate",sum(x["shared_905_zero"] and x["forward_old_to_new"] for x in rows))
    print(len(content), hashlib.sha256(content).hexdigest())
    if name := opt.save or opt.verify:
        assert re.fullmatch(r"ot-ops-r\d+\.json",name)
        dest = r.TMP/name
        assert dest.resolve().parent == r.TMP
        if opt.save:
            with dest.open("xb") as f:
                f.write(content)
        assert dest.read_bytes()==content


if __name__ == "__main__":
    main()
