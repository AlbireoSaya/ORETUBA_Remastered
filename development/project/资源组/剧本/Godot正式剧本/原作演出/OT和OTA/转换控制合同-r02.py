"""Publish G02 route contracts from the adjudicated project tables and retained menu labels."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
RESOURCE = HERE.parents[3]
ROOT = RESOURCE.parents[2]
EVIDENCE = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
GRAPH = EVIDENCE / "ota-3221-routes/route-graph-r01.json"
PATHS = EVIDENCE / "ota-3221-routes/original-r03/explicit-paths-r02.json"
RULES = EVIDENCE / "ota-3246-story-returns/source-returns-r01.json"
NATIVE = EVIDENCE / "ota-3221-routes/native-tob-r02.json"
MENUS = EVIDENCE / "ota-reviews-3210/3214-native-r01/independent-sites.json"
CHOICE = EVIDENCE / "ota-3214-choices/original-native-parent-choice-r01.json"
CHOICE_HOST = EVIDENCE / "ota-3224-choice-routing/r05-functions.json"
SCORE = EVIDENCE / "ota-3231-extra-branch/branch-evidence-r01.json"
COMPLETION = EVIDENCE / "ota-3229-title-entry/title-completion-r01.json"
TITLE_FLAGS = COMPLETION.with_name("title-flags-r01.json")
TITLE_PATHS = COMPLETION.with_name("title-routes-r01.json")
TITLE_CLICKS = COMPLETION.with_name("title-click-r01.json")
TOB_SITES = EVIDENCE / "ota-3212-coverage/r01/sites.jsonl.gz"
FLAGS = EVIDENCE / "ota-3221-routes/native-end-flags-r01.json"
OPEN = EVIDENCE / "ota-3218-ending/original-boundaries-r03/evidence.json"
HIDDEN = EVIDENCE / "ota-3221-routes/original-r03/original-extra54-r02.json"
TOB = ROOT / "临时/ISSUE-20261011-02/four-source-preservation-20261025-01/OTA-roundtrip"
STORY = RESOURCE / "剧本/scene_ota.jsonl"
SCOPE = RESOURCE / "游戏资源库/收录范围/场景.jsonl"
CUES = (HERE / "OT-锚定动作.jsonl", HERE / "OTA-锚定动作.jsonl")
LABEL_OFFSET = re.compile(r"\boff=(\d+)\b")


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    return (json.loads(line) for line in path.read_bytes().splitlines() if line.strip())


def sha(data):
    return sha256(data).hexdigest()


def shown(path):
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.as_posix()


def jlines(stream):
    return "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in stream).encode()


def origin(path, site, coordinate="TOB_FILE"):
    return {"system": "original_evidence", "locator": shown(path),
            "site": {"coordinate": coordinate, "offset": site}}


def target(scene, offset=None):
    place = {"source": "OTA", "scene": scene}
    if offset is not None:
        place["original_offset"] = offset
    return place


def site_target(record):
    scene, offset = record["position"].rsplit("@", 1)
    return target(scene, int(offset))


def row_data(source):
    result = {}
    with source.open("rb") as stream:
        while raw := stream.readline():
            doc = json.loads(raw)
            result[doc["script"]] = doc, stream.tell() - len(raw), len(raw), sha(raw)
    return result


def choice_contracts(graph):
    known = read(MENUS)["retained_sites"]
    actual = read(CHOICE)["scenes"]
    host = read(CHOICE_HOST)["evidence"]["passed"]
    score = read(SCORE)["scoring_options"]
    manuscript = row_data(STORY)
    result = {}
    for scene, menu in known.items():
        doc, file_offset, length, digest = manuscript[scene]
        raw = (TOB / f"{scene}.tob").read_bytes()
        if sha(raw) != graph["nodes"][scene]["source_sha256"]:
            raise ValueError(f"Choice raw source identity changed: {scene}")
        labels = []
        for index, option in enumerate(doc["choices"]):
            off = LABEL_OFFSET.search(option["evidence"])
            if off and menu["op13"] < int(off[1]) < menu["op12"]:
                labels.append((int(off[1]), index, option))
        labels.sort(key=lambda item: item[0])
        cases = actual[scene]
        if len(labels) != len(cases) or len(cases) != menu["options"]:
            raise ValueError(f"Cannot establish every indexed menu label: {scene}")
        options = []
        for (label_site, index, option), case, independent in zip(labels, cases, menu["results"], strict=True):
            label = option["text_jp"].encode("cp932")
            if not option["text_cn"] or raw[label_site:label_site + len(label)] != label:
                raise ValueError(f"Manuscript label drifted from original label: {scene}@{label_site}")
            value, destination, position = independent
            if (case["result"], case["target"], case["offset"], case["source_event"]) != (
                    value, destination, position, 20 + value):
                raise ValueError(f"Contradictory original choice answers: {scene}")
            mapping = [r for r in host if r.get("origin") == scene and r.get("index") == value]
            if any((r["destination"], r["entry"]) != (destination, position) for r in mapping):
                raise ValueError(f"K09 candidate contradicts native choice: {scene}")
            projected = {
                "id": f"row-{value}", "row": value, "input_value": 20 + value,
                "label_ref": {"file": shown(STORY), "file_offset": file_offset, "length": length, "sha256": digest,
                              "scene_id": doc["scene_id"], "path": ["choices", index, "text_cn"],
                              "original_file_offset": label_site, "original_bytes_sha256": sha(label)},
                "write": {"bank": "G0", "index": 285, "element": 0, "value": value},
                "after_wait": case["first_after_wait"], "branch_attempts": case["branch_attempts"],
                "target": target(destination, position), "target_opcode": case["landing_opcode"],
            }
            downstream = next((r for r in score.get(scene, []) if r["g285"] == value), None)
            if downstream:
                if downstream["landing"] != position:
                    raise ValueError(f"Scoring entry differs from original choice: {scene}")
                projected["score_action_sites"] = [{"offset": off, "bank": "G0", "index": 286, "add": 1}
                                                  for off in downstream["scores"]]
            if mapping:
                projected["source_first_visible_page"] = mapping[0].get("source_first_page")
                projected["target_handler_evidence"] = "bounded K09 model; Godot handler pending"
            options.append(projected)
        result[scene] = {
            **target(scene), "id": f"ota-menu-{menu['op13']}", "kind": "dispatch", "resolver": "ota.choice_at",
            "origin": origin(MENUS, menu["op13"]),
            "prepare_offset": menu["op13"], "mark_offset": menu["op12"], "wait_offset": menu["op17"],
            "source_sha256": sha(raw), "options": options,
            "cancel": {"preserve_g285": True, "do_not_dispatch_choice": True},
            "preconditions": ["same active OTA source cursor", "original choice acceptance at op17"],
        }
    if (len(result), sum(len(r["options"]) for r in result.values())) != (20, 55):
        raise ValueError("Incomplete confirmed menu inventory")
    return result


def site_contracts(graph, boundaries):
    grouped = defaultdict(list)
    native = read(NATIVE)
    direct_sites = {tuple(row["from_site"]) for row in native["rows"] if "from_site" in row}
    for record in boundaries["explicit_sites"].values():
        where = site_target(record["source"])
        scene, pc = where["scene"], where["original_offset"]
        kind = record["native_rule"]
        source = {"origin": origin(RULES, pc), "offset": pc, "source_record": record["source"],
                  "rule": kind, "predicate": record["predicate"], "invert_gate": record["invert_gate"],
                  "same_site_native_sample": (scene, pc) in direct_sites}
        if "if_not_taken" in record:
            source["fallthrough"] = site_target(record["if_not_taken"])
        if kind == "caller_pop":
            source["kind"] = "return"
            source["return_modes"] = record.get("structural_return_modes", [])
            source["args"] = {"status_if_empty": 0, "clear_cursor_if_empty": True}
        else:
            source["target"] = site_target(record["if_taken"])
            if kind == "call":
                source.update(kind="call", resume=site_target(record["saved_parent_successor"]),
                              args={"frame_bytes": 8})
            elif record["predicate"]["kind"] == "always" and not record["invert_gate"]:
                source["kind"] = "jump"
            else:
                source["kind"] = "branch"
        grouped[scene].append(source)
    for record in boundaries["physical_nuls"].values():
        if not record["reachable_root_contexts"]:
            continue
        where = site_target(record["source"])
        pc = where["original_offset"]
        grouped[where["scene"]].append({
            "kind": "return", "rule": "physical_nul", "offset": pc, "origin": origin(RULES, pc),
            "source_record": record["source"], "return_modes": record["reachable_root_contexts"],
            "args": {"status": 0, "clear_cursor": False},
        })
    for sites in grouped.values():
        sites.sort(key=lambda site: site["offset"])
    return grouped


def ending_events():
    # Only verified expression sites carry persistent state changes. Coincident media finishes
    # remain explicit host callbacks, with separate normal/replay ownership.
    routes = {
        "11_6a": [(8774, {"set": {"0": 1, "11": 1}})],
        "12_5a": [(14892, {"set": {"1": 1, "12": 1}})],
        "13_5b": [(17264, {"set": {"2": 1, "13": 1}})],
        "14_8a": [(12399, {"set": {"4": 1, "14": 1}})],
        "51_1": [(15462, {"set": {"250": 1}, "low_bit_if": {"read": 287, "set": 7}})],
        "52_1": [(15868, {"set": {"251": 1}, "low_bit_if": {"read": 288, "set": 8}})],
        "53_1": [(14465, {"set": {"252": 1}, "low_bit_if": {"read": 289, "set": 9}})],
        "50_1": [(31315, {"stop_shared_voice": 6, "set": {"249": 1}, "next": 31442}),
                 (31482, {"module": "movieplay", "resource": "DATA/OP.MPG", "mode": 1, "aux": 0,
                          "origin_native_call": 31508, "return_boundary": 31611,
                          "completion_slot": "V25", "resume_when": ["natural", "allowed_cancel", "disabled", "device_error"],
                          "gate": "two_original_playback_queries"})],
        "54_1": [(6018, {"stop_shared_voice": 6, "set": {"253": 1}, "next": 6145})],
        "24_5b": [(10201, {"stop_shared_voice": 6, "preserve": [26]}),
                  (10467, {"resource": "SYS/SR.DAT", "func_lib": [22444, 19772],
                           "set_after_return": {"26": 1}, "next": 10673})],
        "sr": [(79, {"resource": "SYS/SR.DAT", "func_lib": [22444, 19772], "preserve": [26], "next": 265})],
    }
    for case in read(FLAGS)["rows"]:
        action = dict(routes[case["scene"]])[case["physical_script_offset"]]
        changed = dict(action["set"])
        if gate := action.get("low_bit_if"):
            if case["before"][str(gate["read"])] & 1:
                changed[str(gate["set"])] = 1
        original = case["before"] | changed
        if any(original.get(k) != v for k, v in case["after"].items()):
            raise ValueError("Taken ending flag action differs from accepted original receipt")
    return routes


def opening_entries(graph, scope):
    grouped = defaultdict(list)
    for row in graph["route_entries"]:
        module = row["module"]
        op = {"origin": origin(GRAPH, row["dispatch_pc"], "SOB_CODE"),
              "kind": row["kind"], "selector": row["selector"],
              "target": target(row["target"], scope[row["target"]]["entry"])}
        if "menu_gate" in row:
            op["menu_gate"] = row["menu_gate"]
        if row["kind"] == "additional_epilogue":
            op["gate"] = {"all": [{"g0_index": 24, "low_bit": 1}, {"g0_index": 253, "eq": 0}]}
            op["writes"] = {"255": 1, "282": 1, "283_name": "54_1"}
            op["main_resume"] = {"pass": 2744, "reject": 1416}
            op["supplemental_proof"] = shown(HIDDEN)
        if row["kind"] == "main_story" and row["selector"]["menu_action"] == 3:
            op["gate"] = {"g3_recompute_if_zero": [0, 1, 2], "g3_nonzero_after_recompute": True}
        grouped[module].append(op)
    return grouped


def route_contracts(graph, reach, menus, boundaries, selected):
    groups = site_contracts(graph, boundaries)
    endings = ending_events()
    compiled = []
    for scene, node in reach.items():
        sites = groups[scene]
        menu = menus.get(scene)
        if not sites and not menu:
            raise ValueError(f"Original scene without any control site: {scene}")
        args = {
            "original_scene_entry": node["entry"], "original_sha256": node["source_sha256"],
            "exact_original_cursor_required": True, "sites": sites,
            "tracked_ending_effects": [{"offset": ofs, "args": a} for ofs, a in endings.get(scene, [])],
        }
        if menu:
            args["native_menu"] = menu
        # A G02 scene-end jump can be lowered only if the source has a single, unconditional
        # named boundary at the physical tail. Mid-scene calls and choice branches keep their PCs.
        if (len(sites) == 1 and not menu and not args["tracked_ending_effects"]
                and sites[0]["kind"] == "jump" and sites[0]["rule"] == "named_jump"
                and sites[0]["source_record"]["end"] == graph["nodes"][scene]["terminals"][-1]["pc"]):
            k, params = "jump", {"target": sites[0]["target"]}
        elif len(sites) == 1 and sites[0]["kind"] == "return" and not menu:
            k, params = "return", {"resolver": "ota.return_at", "args": args}
        else:
            k, params = "dispatch", {"resolver": "ota.control_at", "args": args,
                                     "candidates": [target(dest) for dest in sorted({
                                         e["target"]["scene"] for e in sites
                                         if "target" in e and e["target"]["scene"] != scene})]}
        compiled.append({**target(scene), "exit": {"id": f"ota-control-{scene}", "kind": k,
                          "origin": sites[0]["origin"] if len(sites) == 1 else origin(PATHS, node["entry"]),
                          **params}})
    entry = opening_entries(graph, reach)
    for scene, rules in entry.items():
        args = {"entries": rules, "return_state": "retTgsExp", "program_space": "SOB_CODE"}
        if scene == "main":
            args["returns"] = {"ordinary": {"0": 3492, "negative": 3300},
                               "gallery": {"0": 1904, "3": 2260, "negative": 3300}}
            args["hidden_completion"] = {"flag": 24, "preserve_nonzero": True,
                                         "read_bit_threshold": read(COMPLETION)["hidden_threshold"]}
        compiled.append({**target(scene), "text_policy": "control_only",
                         "exit": {"id": f"ota-entry-{scene}", "kind": "dispatch",
                          "origin": origin(GRAPH, rules[0]["origin"]["site"]["offset"], "SOB_CODE"),
                          "resolver": "ota.open_entry", "args": args,
                          "candidates": [target(rule["target"]["scene"]) for rule in rules]}})
    if any(row["scene"] not in selected for row in compiled):
        raise ValueError("A compiled control scene is outside product scope")
    return compiled


def pending_cues():
    for file in CUES:
        for row in rows(file):
            if row["status"] == "candidate":
                # Retain the original request as a native cue, while the host must register its
                # proved command and bind to the real source cursor before consuming the cue.
                result = deepcopy(row)
                result["status"] = "selected"
                result["registration"] = "godot_handler_pending"
                result["trigger"] = {"mode": "exact_original_cursor", "site": row["step"]["origin"]["site"]}
                yield result


def state_contract(cues):
    def g0(index):
        return {"kind": "g0_index", "index": index, "element": 0}

    def unset(index):
        return {"kind": "eq", "left": g0(index), "right": 0}

    def guarded(exprs, writes):
        return {"when_all": exprs, "writes": writes}

    flags = {("41_5", 17286): ({"5": 1}, [guarded([unset(10), {"kind": "bit_and", "left": g0(6), "right": 1}], {"10": 1})]),
             ("42_5", 11264): ({"6": 1}, [guarded([unset(10), {"kind": "bit_and", "left": g0(5), "right": 1}], {"10": 1})]),
             ("34_1", 21026): ({"15": 1}, [guarded([unset(15)], {"16": 1})])}
    for scene, pc, index in (("31_1", 20554, 17), ("61_1c", 14544, 18), ("32_1", 19489, 19), ("33_1", 18629, 20),
                             ("14_6a1", 455, 21), ("14_6a2", 551, 22), ("14_6a3", 582, 23)):
        flags[scene, pc] = ({str(index): 1}, [])
    samples = defaultdict(list)
    for row in read(TITLE_FLAGS)["new_guest_cases"]:
        samples[row["scene"], row["physical_script_offset"]].append(row)
    if set(flags) != set(samples):
        raise ValueError("Flag writer coverage differs from original receipt")
    writers = [{**target(scene), "offset": pc, "origin": origin(TITLE_FLAGS, pc),
                "source_sha256": samples[scene, pc][0]["source_sha"], "writes": writes,
                "conditional": guards, "source_samples": len(samples[scene, pc])}
               for (scene, pc), (writes, guards) in sorted(flags.items())]

    title_waits = read(TITLE_PATHS)["first_wait_anchors"]
    limits = {"50_1": 999, **{scene: row["first_wait"] for scene, row in title_waits.items()}}
    positions = defaultdict(list)
    commands = {(row["scene"], row["step"]["origin"]["site"]["offset"]): row
                for row in cues if row["source"] == "OTA"}
    with gzip.open(TOB_SITES, "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            scene = row.get("scene")
            if scene not in limits or not row["id"].endswith(":tob_record") or row["offset"] > limits[scene]:
                continue
            pc = row["offset"]
            result = {"origin": origin(TOB_SITES, pc), "offset": pc, "opcode": row["op"], "next": row["end"],
                      "raw_sha256": row["raw_sha256"]}
            if cue := commands.get((scene, pc)):
                result.update(host_command=cue["step"]["id"], launch_status=cue["registration"])
            positions[scene].append(result)

    first_play = {}
    for scene, records in positions.items():
        records.sort(key=lambda item: item["offset"])
        end = limits[scene]
        reveal = next(row["offset"] for row in records if row["opcode"] == 12)
        if records[-1]["offset"] != end or records[-1]["opcode"] != 16:
            raise ValueError(f"Original first text wait changed: {scene}")
        if scene in title_waits and (records[0]["offset"], reveal) != (title_waits[scene]["file_head"], title_waits[scene]["first_reveal"]):
            raise ValueError(f"Independent opening anchors disagree: {scene}")
        first_play[scene] = {"entry": records[0]["offset"], "first_reveal": reveal, "first_wait": end,
                             "existing_zh": {"script": scene, "legacy_seq": 2}, "original_records": records}
    return {"version": "G04-pc-routing-r02", "story_flags": writers, "openings": first_play,
            "entry_write_evidence": {"title_selection": shown(TITLE_CLICKS), "parent_calls": shown(TITLE_PATHS)},
            "read_history_gate": {"bank": "G0", "index": 24, "preserve_nonzero": True, "skip_if_unregistered": True,
                                  "read_bits_at_least": read(COMPLETION)["hidden_threshold"],
                                  "origin": origin(COMPLETION, 18108, "SOB_CODE")}}


def build():
    graph = read(GRAPH)
    reach = read(PATHS)["modules"]
    selected = {r["scene"] for r in rows(SCOPE) if r["source"] == "OTA" and r["status"] == "selected"}
    menus = choice_contracts(graph)
    controls = route_contracts(graph, reach, menus, read(RULES), selected)
    cues = list(pending_cues())
    files = {
        "控制合同-r02.jsonl": jlines(controls),
        "原位菜单-r02.jsonl": jlines(menus.values()),
        "宿主原指令-r02.jsonl": jlines(cues),
    }
    state = state_contract(cues)
    files["路由状态-r02.json"] = (json.dumps(state, ensure_ascii=False, indent=2) + "\n").encode()
    source_files = (GRAPH, PATHS, RULES, NATIVE, MENUS, CHOICE, CHOICE_HOST, SCORE, COMPLETION, FLAGS, OPEN,
                    HIDDEN, TITLE_FLAGS, TITLE_PATHS, TITLE_CLICKS, TOB_SITES, STORY, SCOPE, *CUES)
    counts = {"control_kinds": dict(sorted(Counter(row["exit"]["kind"] for row in controls).items())),
              "menu_count": len(menus), "menu_results": sum(len(m["options"]) for m in menus.values()),
              "pending_cues": len(cues), "additional_flag_writers": len(state["story_flags"]),
              "opening_source_chains": len(state["openings"])}
    if len(controls) != 175 or len(cues) != 4870:
        raise ValueError("Input scene or action coverage has changed")
    release = {"version": "G04-pc-routing-r02", **counts,
               "inputs_sha256": {shown(p): sha(p.read_bytes()) for p in source_files},
               "outputs_sha256": {name: sha(data) for name, data in files.items()}}
    files["控制覆盖-r02.json"] = (json.dumps(release, ensure_ascii=False, indent=2) + "\n").encode()
    return files, counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    files, counts = build()
    for name, data in files.items():
        out = HERE / name
        if args.write:
            out.write_bytes(data)
        elif out.read_bytes() != data:
            raise ValueError(f"Output changed: {name}")
        print(name, len(data), sha(data))
    print(json.dumps(counts, ensure_ascii=False))


if __name__ == "__main__":
    main()
