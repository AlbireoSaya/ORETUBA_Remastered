"""Check bounded original control paths without invoking a game or manufacturing host receipts."""
from collections import Counter

from 编译路线 import SIDE_CONTRACT, entry_for, model_inputs


def u32(value):
    return value & 0xFFFFFFFF


def signed(value):
    value = u32(value)
    return value - 0x100000000 if value & 0x80000000 else value


def expression(value, flags):
    if type(value) is int:
        return value
    kind = value["kind"]
    if kind == "always":
        return True
    if kind == "g0_index":
        assert value["element"] == 0
        return flags[value["index"]]
    if kind == "not":
        return not expression(value["value"], flags)
    left = expression(value["left"], flags)
    right = expression(value["right"], flags)
    if kind == "eq":
        return left == right
    if kind == "signed_ge":
        return signed(left) >= signed(right)
    raise ValueError(f"原条件未纳入本批 {value}")


def write_flag(flags, write, forced_value=None):
    assert write["bank"] == "G0" and write.get("element", 0) == 0
    flags[write["index"]] = u32(write["value"] if forced_value is None else forced_value)


def original_writes(row, flags):
    perf = row.get("original_performance", {})
    if write := perf.get("state_write"):
        operands = write["value"]
        if "u32" in operands:
            value = operands["u32"]
        else:
            assert operands["operation"] == "add_u32" and operands["left"]["bank"] == "G0"
            value = flags[operands["left"]["index"]] + operands["right"]
        write_flag(flags, write["destination"], value)


def preflight(scenes):
    indexed = {row["position"]: row for scene in scenes.values() for row in scene["events"]}
    assert len(indexed) == sum(len(scene["events"]) for scene in scenes.values())
    for scene in scenes.values():
        for index, row in enumerate(scene["events"]):
            edge = row["edge"]
            for key in ("next", "taken", "not_taken"):
                if dest := edge.get(key):
                    assert dest in indexed, (scene["scene"], row["position"], dest)
            if edge["kind"] in ("next", "choice", "service"):
                assert edge["next"] == scene["events"][index + 1]["position"]
            if row["original"]["operation"] == "ota.literal":
                assert row["manuscript"]
    return indexed


def walk(scenes, root, base, choices, staff="natural", cancel_scene=None):
    index = preflight(scenes)
    flags = base.copy()
    current = scenes[root]["entry"]
    visited = []
    visited_set = set()
    active_menu = {}
    services = []
    known_operation_receipts = []
    while current not in visited_set:
        row = index[current]
        scene = row["original"]["scene"]
        visited.append(current)
        visited_set.add(current)
        original_writes(row, flags)
        edge = row["edge"]
        kind = edge["kind"]
        if kind == "test":
            passes = bool(expression(edge["predicate"], flags))
            current = edge["taken"] if passes != edge["invert"] else edge["not_taken"]
            assert current is not None
        elif kind == "choice":
            menu = scenes[scene]["menu"]
            assert edge["menu_id"] == menu["id"]
            if scene == cancel_scene:
                assert edge["cancel"] == "hold" and menu["cancel"]["preserve_g285"]
                return {"held": current, "flags": flags, "trace": visited}
            option = menu["options"][choices[scene]]
            write_flag(flags, option["write"])
            current = edge["next"]
            dest = option["target"]
            active_menu[scene] = {"choice": option["row"], "signed_score_at_input": signed(flags[286]),
                                  "wait": row["position"], "target": f"{dest['scene']}@{dest['original_offset']}"}
        elif kind == "service":
            if edge["service"] == "ota-story-credits":
                if staff not in edge["accepted_outcomes"]:
                    return {"held": current, "flags": flags, "trace": visited, "service": staff}
                write_flag(flags, edge["writes_on_accepted_return"])
            services.append({"site": row["position"], "service": edge["service"], "next": edge["next"],
                             "assumed_accepted": staff if edge["service"] == "ota-story-credits" else edge["completion"]})
            current = edge["next"]
        elif kind == "return":
            mode = next(r for r in edge["routes"] if r["root"] == root and r["role"] == "ordinary")
            assert mode["into"] == "H793 -> MAIN@3492"
            assert all(active["target"] in visited_set for active in active_menu.values())
            return {"return_site": current, "parent": mode["into"], "trace": visited,
                    "flags": flags, "services_assumed": services, "choices": active_menu,
                    "assumed_host_acknowledgements": dict(Counter(known_operation_receipts))}
        else:
            assert kind == "next", current
            if row["phase"] in ("wait", "operate_and_wait"):
                known_operation_receipts.append(row["owner"])
            current = edge["next"]
    raise ValueError(f"出现重复游标 {current}")


def score_paths(scenes):
    plans = {0: {}}
    for name, scene in scenes.items():
        if not scene["menu"] or name == "24_5a":
            continue
        fresh = {}
        for score, selections in plans.items():
            for option in scene["menu"]["options"]:
                addend = sum(site["add"] for site in option.get("score_action_sites", ()))
                fresh.setdefault(score + addend, selections | {name: option["row"]})
        plans = fresh
    if "24_5a" in scenes:
        plans = {score: choices | {"24_5a": 0} for score, choices in plans.items()}
    return plans


def summarized(report):
    row = {key: value for key, value in report.items() if key != "trace"}
    row["scene_visits"] = list(dict.fromkeys(site.split("@")[0] for site in report["trace"]))
    row["positions_traversed"] = len(report["trace"])
    row["key_trace_positions"] = [pos for pos in report["trace"] if pos in {
        "24_4e@21272", "24_4e@21381", "24_5b@10201", "24_5b@10308", "24_5b@10408",
        "24_5b@10433", "24_5b@10467", "24_5b@10673", "24_5b@10698", "24_5c@10818", "24_5c@10925"}]
    return row


def verify_paths(bundle, graph):
    scenes = bundle["scenes"]
    assert len(scenes) == 20
    flags = {int(i): value for i, value in bundle["root"]["test_initial_g0"].items()}
    entry_gate = bundle["root"]["entry"]["condition"]["menu_gate"]
    assert entry_gate["g0"] == 10 and entry_gate["predicate"] == "word != 0"
    assert flags[10] != 0
    score_plans = score_paths(scenes)
    assert {0, 6, 7} <= set(score_plans)
    high_root = "24_1a"
    results = {
        "score_6_first": walk(scenes, high_root, flags, score_plans[6]),
        "score_7_first_natural": walk(scenes, high_root, flags, score_plans[7]),
        "score_7_first_escape": walk(scenes, high_root, flags, score_plans[7], "allowed_first_escape"),
        "score_7_missing_resource": walk(scenes, high_root, flags, score_plans[7], "native_missing_resource_return"),
        "score_7_waiting_receipt": walk(scenes, high_root, flags, score_plans[7], "pending"),
        "score_7_seen": walk(scenes, high_root, flags | {26: 1}, score_plans[7]),
    }
    ending = SIDE_CONTRACT["ending"]
    assert results["score_6_first"]["return_site"] == ending["low_return"]
    assert results["score_6_first"]["flags"][286] == 6 and results["score_6_first"]["flags"][26] == 0
    for key in ("score_7_first_natural", "score_7_first_escape", "score_7_missing_resource"):
        result = results[key]
        assert result["return_site"] == ending["high_return"] and result["flags"][286] == 7
        assert result["flags"][26] == 1 and ending["post_service_stop"] in result["trace"]
    seen = results["score_7_seen"]
    assert ending["service"] not in seen["trace"] and ending["unseen_music_site"] not in seen["trace"]
    assert seen["return_site"] == ending["high_return"]
    pending = results["score_7_waiting_receipt"]
    assert pending["held"] == ending["service"] and pending["flags"][26] == 0
    assert ending["post_service_stop"] not in pending["trace"]
    cancel = walk(scenes, high_root, flags | {285: 1}, score_plans[7], cancel_scene="24_1b")
    assert cancel["held"] == "24_1b@1914" and cancel["flags"][285] == 1

    variants = {}
    covered = set().union(*(result["trace"] for result in results.values()))
    for name, scene in scenes.items():
        if not scene["menu"]:
            continue
        variants[name] = []
        for selected in scene["menu"]["options"]:
            choice = selected["row"]
            # Maximum score prefix allows all three ordinary choices in the final menu to be visited.
            plan = score_plans[max(score_plans)] | {name: choice}
            branch = walk(scenes, high_root, flags, plan)
            initial = branch["choices"][name]
            assert initial["choice"] == choice and initial["target"] in branch["trace"]
            covered.update(branch["trace"])
            variants[name].append({"row": choice, "input_value": selected["input_value"],
                                   "target": initial["target"], "terminal": branch["return_site"],
                                   "score_after_path": branch["flags"][286]})
    assert len(variants) == 13 and sum(map(len, variants.values())) == 39
    other = graph["reuse_check"]
    reuse = walk(other, "21_1a", {285: 0, 286: 0, 267: 0}, {})
    assert len(other) == 9 and reuse["return_site"].startswith("21_3b@")
    assert "ota-story-credits" not in {row["service"] for row in reuse["services_assumed"]}
    unvisited = [r for s in scenes.values() for r in s["events"] if r["position"] not in covered]
    assert all(r["edge"]["kind"] == "unreachable_terminal" for r in unvisited)
    reuse_visited = set(reuse["trace"])
    reuse_unvisited = [r for s in other.values() for r in s["events"] if r["position"] not in reuse_visited]
    assert all(r["edge"]["kind"] == "unreachable_terminal" for r in reuse_unvisited)

    layouts = Counter()
    bgm_calls = 0
    for scene in scenes.values():
        for row in scene["events"]:
            original = row["original"]
            layouts[row["owner"]] += 1
            if original["operation"] == "ota.op.115":
                perf = row.get("original_performance", {})
                if requested := perf.get("source_request_order"):
                    bgm_calls += 1
                    assert set(requested) == {r["use_id"] for r in row["resources"]}
    return {"verification_boundary": "original branches and ordering with assumed successful presentation/input receipts",
            "key_cases": {key: summarized(value) for key, value in results.items()},
            "cancellation_hold": summarized(cancel), "choice_rows": variants,
            "unvisited_source_tail_records": [r["position"] for r in unvisited],
            "reuse_only": {"scope": sorted(other), "entry": entry_for("21_1a"),
                           "result": summarized(reuse),
                           "unvisited_source_tail_records": [r["position"] for r in reuse_unvisited]},
            "total": {"route_source_sites": sum(len(s["events"]) for s in scenes.values()),
                      "distinct_model_visited_sites": len(covered), "choice_sites": len(variants),
                      "choice_rows": sum(map(len, variants.values())), "checked_bgm_orders": bgm_calls,
                      "reuse_model_path_sites": len(reuse["trace"]), "owners": dict(layouts)}}


def main():
    bundle, graph, _stamps = model_inputs()
    report = verify_paths(bundle, graph)
    print(report["total"])


if __name__ == "__main__":
    main()
