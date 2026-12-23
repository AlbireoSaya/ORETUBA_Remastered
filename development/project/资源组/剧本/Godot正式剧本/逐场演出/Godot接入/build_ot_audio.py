"""Build a pinned, source-positioned OT music overlay for the Godot r07 host."""

import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys


HERE = Path(__file__).resolve().parent
FORMAL = HERE.parents[1]
WORKSPACE = FORMAL.parents[4]
STUDY = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
MANIFEST_SHA = "7471d9d09bde0336a5f4d36472a1c8caad5728f05de3de4a237e951b1fd98f69"
GUARD_SHA = "e0311e85b40f2a55ce01faf11a34f79a7550f80a44e8599f5072ed8b1de5c56b"
INVENTORY_SHA = "fd24d0ab54d90003b0fa513afa6bbd96cd146c0f63f1cd306c1f0bb857a0b8b2"
CHAPTER_SCENES = {"s01_01a.sob", "s01_02a.sob", "s01_02b.sob", "s01_02c.sob", "s01_02d1.sob", "s01_02d2.sob"}
BGM, WAIT = 128512, 129748
OLD_BGM = {"audio.bgm_play", "audio.bgm_stop"}
BOUNDARIES = {"line", "jump", "dispatch", "return", "end", "blocked", "choice", "branch", "call"}


def read_pinned(path, digest):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"Changed input {path}")
    return json.loads(raw)


def ref(item, index):
    entries = item["operands"][index]["relocations"]
    if len(entries) != 1:
        return None, None
    return entries[0]["table"], entries[0]["value"]


def literal_stack(ops, index, count):
    if index < count:
        return []
    pushes = ops[index - count:index]
    if any(p["op"] != 8 or p["operands"][0]["relocations"] for p in pushes):
        return []
    return [p["raw_operands"][0] for p in reversed(pushes)]


def graph(ops, gates, is_terminal_call):
    jumps = defaultdict(list)
    edges = {}
    known_normal = {row["gate"] + 24: row["resume"] for row in gates.values()}
    for item in ops:
        pc, op, next_pc = item["codeoffset"], item["op"], item["end_codeoffset"]
        targets = []
        if op in (6, 7, 30):
            indices = range(1, len(item["operands"]) - 1) if op == 7 else [int(op == 30)]
            for index in indices:
                table, target = ref(item, index)
                if table == 4:
                    jumps[target].append(pc)
                    if known_normal.get(pc) != target:
                        targets.append(target)
                else:
                    targets.append(None)
        if op == 4 and ref(item, 0)[0] == 4:
            jumps[ref(item, 0)[1]].append(pc)
        if op not in (0, 1, 2, 6, 7) and not is_terminal_call(item):
            targets.append(next_pc)
        edges[pc] = targets
    return edges, jumps


def prove_window(edges, jumps, start, finish, sites, confirmation):
    """Every explicit local ordinary path must encounter the same ordered calls."""
    seen = set()
    stack = [(start, 0)]
    while stack:
        pc, index = stack.pop()
        if (pc, index) in seen:
            continue
        seen.add((pc, index))
        if pc == finish:
            if index != len(sites):
                return "conditional_audio_call"
            continue
        if pc not in edges or not start <= pc < finish or not edges[pc]:
            return "unproved_control_within_anchor_interval"
        if pc != start and any(branch < start or branch >= finish for branch in jumps[pc]):
            return "external_entry_into_anchor_interval"
        if index < len(sites) and pc == sites[index]:
            index += 1
        candidates = [confirmation[1]] if confirmation and pc == confirmation[0] else edges[pc]
        for target in candidates:
            if target is None or target <= pc:
                return "unresolved_or_backwards_control"
            stack.append((target, index))
    return ""


def ordinary_page_confirmation(ops, index):
    # The renderer only advances this interval after the player confirms the
    # preceding ordinary page. A helper interruption ends this source stream.
    sequence = ops[index:index + 9]
    if [item["op"] for item in sequence] != [8, 5, 12, 8, 4, 12, 3, 30, 1]:
        return None
    _, page, _, mode, wait, cleanup, copy, branch, interrupted = sequence
    pc = branch["codeoffset"]
    resume = interrupted["end_codeoffset"]
    if (ref(page, 0) == (1, 462) and mode["raw_operands"] == [0] and ref(mode, 0) == (None, None)
            and ref(wait, 0) == (3, 11324) and cleanup["raw_operands"] == [4]
            and ref(copy, 0) == (4, pc + 4) and ref(branch, 1) == (4, resume)):
        return pc, resume
    return None


def ot_pc(step):
    origin = step.get("origin", {})
    site = origin.get("site")
    if isinstance(site, dict):
        if site.get("coordinate") == "SOB_CODE":
            return site.get("offset")
        if step["kind"] == "line" and origin.get("system") == "manuscript":
            return site.get("source_address")
    if origin.get("coordinate") == "SOB_CODE" and type(site) is int:
        return site
    return None


def scene_windows(scene, starts):
    anchors = []
    indexes = {}
    for index, step in enumerate(scene["steps"]):
        indexes[step["id"]] = index
        if step["kind"] not in BOUNDARIES:
            continue
        pc = ot_pc(step)
        if pc is None:
            # r07 may retain a corroborated candidate terminal offset. A
            # candidate neither bounds a new cue nor authorizes suppression.
            anchors.append((None, step))
        elif step["kind"] == "line":
            # r07 stores the text-pointer operand's location. The CFG runs
            # on instruction starts, so prove the enclosing PUSH and native.
            push, text = starts.get(pc - 4), starts.get(pc + 4)
            if (push and push["op"] == 8 and ref(push, 0)[0] == 4
                    and text and text["op"] == 5 and ref(text, 0) == (1, 462)):
                anchors.append((pc - 4, step))
            else:
                anchors.append((None, step))
        elif pc not in starts:
            anchors.append((None, step))
        else:
            anchors.append((pc, step))
    return anchors, indexes


def build_cues(scene, raw, ir, inventories, guards, usepoints, assets, stats):
    name = scene["scene"]
    module = ir["parse_container"](raw, name)
    if module["hash"] != guards["scene_files"][name]:
        raise ValueError(f"Original SOB differs {name}")
    ops = ir["decode"](module)
    starts = module["starts"]
    op_index = {op["codeoffset"]: i for i, op in enumerate(ops)}
    sites = inventories[name]
    gates = {row["request"]: row for row in guards["requests"] if row["scene"] == name}
    exact = {pc: module["maps"][3][pc + 4] for pc in starts if starts[pc]["op"] == 4
             and module["maps"][3].get(pc + 4) in (BGM, WAIT)}
    if set(exact) != set(sites) or set(gates) != {pc for pc, func in exact.items() if func == BGM}:
        raise ValueError(f"Original BGM census differs {name}")
    actions = {}
    gaps = {}
    selections = {}

    def omit(pc, reason, **context):
        gaps[pc] = {"source": "OT", "scene": name, "site": {"coordinate": "SOB_CODE", "offset": pc},
                    "helper": exact[pc], "reason": reason, **context}

    composite = [row for row in gates.values() if row["body"] == "request_and_scene_tail"]
    for pc, helper in exact.items():
        caller = sites[pc]
        index = op_index[pc]
        stack = literal_stack(ops, index, 3 if helper == BGM else 1)
        if caller["source_sha256"] != module["hash"] or caller["contiguous_pushes_top_first"] != stack:
            raise ValueError(f"Original stack differs {name}@{pc}")
        if name in CHAPTER_SCENES:
            omit(pc, "chapter_overlay_owner")
            continue
        if any(row["gate"] < pc < row["resume"] for row in composite):
            omit(pc, "compound_scene_tail_requires_visual_owner")
            continue
        bindings = {}
        if helper == BGM:
            gate = gates[pc]
            if stack != list(reversed(gate["parameters"])) or ref(starts[gate["gate"]], 0) != (0, 905):
                raise ValueError(f"Original restore gate differs {name}@{pc}")
            loop, fade, track = stack
            if loop not in (0, 1) or fade > 3000 or gate["remembered_number"] != track:
                omit(pc, "unhandled_numbered_request_form")
                continue
            args = {"operation": "play" if track else "stop", "track": track, "fade_ms": fade,
                    "loop_enabled": bool(loop), "restart_same": False,
                    "source_gate": {"flag": 905, "equals": 0, "at": gate["gate"], "skip_to": gate["resume"],
                                    "remembered_number": track, "shape": gate["body"]}}
            if track:
                bindings = usepoints.get((name, pc), {})
                if not {"intro"} <= set(bindings) <= {"intro", "loop"} or any(
                    item["key"] not in assets for item in bindings.values()
                ):
                    omit(pc, "source_track_segments_unavailable", available_roles=sorted(bindings))
                    continue
                args["loop"] = ""
                for role, item in bindings.items():
                    args[role] = assets[item["key"]]["path"]
                    args[role + "_asset_key"] = item["key"]
                    args[role + "_use_id"] = item["use_id"]
        else:
            if stack != [1]:
                omit(pc, "unproved_wait_argument", stack=stack)
                continue
            args = {"operation": "wait", "skip_on_original_skip": True,
                    "source_gate": {"flag": 905, "equals": 0, "at": WAIT, "skip_to": pc + 8,
                                    "scope": "func_lib.sob", "shape": "wait_helper_restore_returns_early"}}
        args.update(call_return_pc=pc + 8, after_cleanup_pc=pc + 16)
        actions[pc] = {"id": f"original-bgm-{pc}", "kind": "action", "command": "audio.ot_source_bgm",
                       "args": args, "wait": "complete" if helper == WAIT else "none",
                       "origin": {"system": "OT", "locator": name, "source_sha256": module["hash"],
                                  "site": {"coordinate": "SOB_CODE", "offset": pc, "callee": helper}}}

    def terminal(item):
        table, target = ref(item, 0) if item["op"] in (4, 5) else (None, None)
        return (item["op"] == 4 and table == 4) or (item["op"] == 5 and target in (0, 1))

    # Do not promote intervals with guessed source coordinates. The first raw
    # PC is known only at a full-module scene entry.
    anchors, indexes = scene_windows(scene, starts)
    edges, jumps = graph(ops, gates, terminal)
    pc_list = sorted(exact)
    suppress = []
    before = defaultdict(list)
    old_left = 0
    left, prev = (0, None) if scene.get("coverage", {}).get("role") != "site_only" else (None, None)
    prefix_proven = left == 0
    prefix_replaced = False
    scene_old = {i: s for i, s in enumerate(scene["steps"]) if s.get("priority") == "production_fallback"
                 and s.get("command") in OLD_BGM and s["origin"].get("system") == "legacy_production"}
    for right, step in anchors:
        step_index = indexes[step["id"]]
        if left is not None and right is not None and left < right and (prev is None or prev["kind"] == "line"):
            window = pc_list[bisect_right(pc_list, left):bisect_right(pc_list, right - 1)]
            confirmation = ordinary_page_confirmation(ops, op_index[left]) if prev is not None else None
            complete = all(pc in actions for pc in window)
            stop = prove_window(edges, jumps, left, right, window, confirmation) if complete else ""
            prefix_proven = prefix_proven and complete and not stop
            if window and complete:
                if stop:
                    for pc in window:
                        omit(pc, stop, anchor=step["id"], prior=prev["id"] if prev else None)
                else:
                    intermediate = scene["steps"][old_left:step_index]
                    for pc in window:
                        target = next((s for s in intermediate if s["kind"] == "action" and ot_pc(s) is not None
                                       and ot_pc(s) >= pc), step)
                        if ot_pc(target) == pc:
                            omit(pc, "same_site_existing_execution", anchor=target["id"])
                            continue
                        before[target["id"]].append(actions[pc])
                        selections[pc] = target["id"]
                    if all(pc in selections for pc in window) and any(exact[pc] == BGM for pc in window):
                        suppress.extend(s["id"] for i, s in scene_old.items() if old_left <= i < step_index)
                        if prefix_proven and not prefix_replaced:
                            suppress.extend(s["id"] for i, s in scene_old.items() if i < old_left
                                            and s.get("args", {}).get("basis") == "deployed_scene_default"
                                            and s["id"] not in suppress)
                            prefix_replaced = True
            else:
                for pc in window:
                    if pc in actions:
                        omit(pc, "other_audio_in_interval_unavailable", anchor=step["id"])
        else:
            prefix_proven = False
        old_left = step_index + 1
        left, prev = right, step
    for pc in exact.keys() - selections.keys() - gaps.keys():
        omit(pc, "no_certified_r07_anchor_window")
    if set(selections) | set(gaps) != set(exact) or set(selections) & set(gaps):
        raise ValueError(f"Original audio rows unaccounted {name}")
    stats.update(a["args"]["operation"] for rows in before.values() for a in rows)
    return {"source": "OT", "scene": name, "suppress": suppress,
            "before": [{"anchor": anchor, "actions": cues} for anchor, cues in before.items()]}, gaps.values(), \
        [s["id"] for s in scene_old.values() if s["id"] not in suppress]


def load_usepoints(path, census):
    uses = defaultdict(dict)
    assets = {}
    uri = path.resolve().as_uri() + "?mode=ro&immutable=1"
    with sqlite3.connect(uri, uri=True) as db:
        rows = db.execute("""SELECT u.use_id, u.scene, u.site_json, u.asset_key, u.record_json,
                                    a.raw_sha256, a.raw_evidence
                               FROM asset_use u JOIN asset a ON a.source=u.source AND a.asset_key=u.asset_key
                              WHERE u.source='OT' AND u.kind='audio' AND u.asset_key LIKE 'OT:BGM.LPK/%'""")
        for use_id, scene, location, key, details, digest, evidence in rows:
            record = json.loads(details)
            if record.get("call") != "FUNC_LIB+128512" or not digest or not key.endswith(".ogg"):
                continue
            role = {"bgm_intro": "intro", "bgm_loop": "loop", "bgm_single": "intro"}.get(record.get("role"))
            pc = json.loads(location)
            if not role or type(pc) is not int or pc not in census.get(scene, {}):
                continue
            if role in uses[scene, pc]:
                raise ValueError(f"Duplicate original BGM subslot {scene}@{pc}:{role}")
            uses[scene, pc][role] = {"use_id": use_id, "key": key}
            assets[key] = {"path": f"res://media/{digest[:2]}/{digest}.ogg", "sha256": digest,
                           "raw_evidence": evidence}
    return uses, assets


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--study", default=STUDY, type=Path)
    parser.add_argument("--formal", default=FORMAL, type=Path)
    parser.add_argument("--workspace", default=WORKSPACE, type=Path)
    parser.add_argument("--base-media", default=WORKSPACE / "成品/我们没有翅膀_Godot试玩/formal_data", type=Path)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Select a fresh output directory")
    sys.path.insert(0, str(args.formal.parents[2] / "编程组/原作语义"))
    import source_ir

    manifest_file = args.formal / "执行稿/r07/manifest.json"
    manifest = read_pinned(manifest_file, MANIFEST_SHA)
    guards = read_pinned(args.study / "network-20261121/ot-story-bgm-restore-guards-r01.json", GUARD_SHA)
    inventory_file = args.study / "sol-3139-ot-music-se-semantics/script-inventory-r01.json"
    inventory = read_pinned(inventory_file, INVENTORY_SHA)["helpers"]
    census = defaultdict(dict)
    for kind in ("bgm", "bgm_fade_wait"):
        for row in inventory[kind]["rows"]:
            if row["module"] not in guards["scene_files"]:
                continue
            if row["pc"] in census[row["module"]]:
                raise ValueError("Overlapping original music inventory")
            census[row["module"]][row["pc"]] = row
    uses, assets = load_usepoints(args.workspace / "工具/五源素材索引/asset-index.sqlite3", census)
    script_dir = args.workspace / "工程/我们没有翅膀/解包/SCRIPT"
    stats = Counter()
    patches, gaps, fallback = [], [], []
    old_total = 0
    for row in manifest["scenes"]:
        if row["source"] != "OT":
            continue
        name = row["scene"]
        if name not in guards["scene_files"]:
            continue
        scene = read_pinned(manifest_file.parent / row["file"], row["sha256"])
        patch, skipped, retained = build_cues(scene, (script_dir / name).read_bytes(), vars(source_ir),
                                               census, guards, uses, assets, stats)
        gaps.extend(skipped)
        if retained:
            fallback.append({"source": "OT", "scene": name, "steps": retained})
        old_total += len(retained) + len(patch["suppress"])
        if patch["before"]:
            patches.append({**patch, "scene_sha256": row["sha256"]})
    expected = sum(len(rows) for rows in census.values())
    if len(gaps) + stats.total() != expected:
        raise ValueError(f"Coverage does not account for every original OT music call {expected}")
    used_keys = {cue["args"][key] for patch in patches for slot in patch["before"] for cue in slot["actions"]
                 for key in ("intro_asset_key", "loop_asset_key") if key in cue["args"]}
    media = {}
    for key in sorted(used_keys):
        entry = assets[key].copy()
        destination = args.base_media / entry["path"].removeprefix("res://")
        entry["in_base_media"] = destination.is_file()
        if entry["in_base_media"] and sha256(destination.read_bytes()).hexdigest() != entry["sha256"]:
            raise ValueError(f"Base media content differs {destination}")
        media[key] = entry
    args.out.mkdir(parents=True)
    overlay = args.out / "presentation-original-bgm-ot.json"
    dump(overlay, {"schema": "wingless-cue-overlay/1", "scene_tree_sha256": manifest["scene_tree_sha256"],
                   "scenes": patches})
    dump(args.out / "media.json", media)
    with (args.out / "unprojected-ot.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
        for row in gaps:
            stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    dump(args.out / "retained-ot-legacy.json", fallback)
    summary = {"r07_sha256": MANIFEST_SHA, "source_call_count": expected, "original_scenes": len(guards["scene_files"]),
               "overlay_sha256": sha256(overlay.read_bytes()).hexdigest(), "projected_scenes": len(patches),
               "projected_actions": dict(stats), "unprojected": dict(Counter(row["reason"] for row in gaps)),
               "legacy_total": old_total, "legacy_suppressed": sum(len(p["suppress"]) for p in patches),
               "required_assets": len(media), "present_in_base_media": sum(row["in_base_media"] for row in media.values())}
    dump(args.out / "verification-ot.json", summary)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
