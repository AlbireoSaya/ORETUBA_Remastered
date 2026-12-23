"""Read-only checks of the frozen OTA data, reference decisions, and current G02 import."""

from collections import Counter
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from inspect import signature
from pathlib import Path


HERE = Path(__file__).resolve().parent


def load(path):
    spec = spec_from_file_location(path.stem, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def choice_replay(data, contracts, host):
    selected = 0
    for menu in data.rows(HERE / "原位菜单-r02.jsonl"):
        scene = menu["scene"]
        args = contracts["OTA", scene]["exit"]["args"]
        assert args["native_menu"] == menu
        at = menu["wait_offset"]
        assert host.resolve_choice(menu, at, None, cancelled=True) == {"kind": "cancelled", "writes": []}
        for row in menu["options"]:
            assert host.choice_label(data.ROOT, row["label_ref"])
            resolved = host.resolve_choice(menu, at, row["input_value"])
            assert resolved["writes"] == [row["write"]] and resolved["target"] == row["target"]
            expected = resolved["first_after_wait"]
            for check in row["branch_attempts"]:
                assert expected == check["op8"]
                decision = host.resolve_control(args, expected, {285: row["row"]}, "ordinary", [])
                assert (decision["kind"] == "jump") == check["accepted"]
                if check["accepted"]:
                    assert decision["target"] == row["target"]
                else:
                    expected = decision["target"]["original_offset"]
            if not row["branch_attempts"]:
                assert scene == "24_5a" and expected == row["target"]["original_offset"] == 1599
            selected += 1
        for site, value in ((at - 1, 20), (at, 20 + len(menu["options"]))):
            try:
                host.resolve_choice(menu, site, value)
            except host.HostBindingError:
                pass
            else:
                raise AssertionError("Choice accepted at the wrong site or outside the menu")
    assert selected == 55
    return selected


def boundary_replay(data, contracts, host):
    def args(scene):
        return contracts["OTA", scene]["exit"]["args"]

    def choose(scene, gs, **input_):
        return host.resolve_entry(args(scene), gs, **input_)

    cold = choose("main", {249: 0}, intent="opening")
    assert cold["target"] == data.target("50_1", 464) and cold["writes"] == {"255": 0xFFFFFFFF}
    assert choose("main", {249: 1}, intent="opening")["kind"] == "continue_parent"
    for option, scene in enumerate(("11_1a", "12_1a", "13_1a")):
        assert choose("title", {}, intent="main_story", option=option)["target"]["scene"] == scene
    assert choose("title", {3: 0, 0: 1, 1: 1, 2: 0}, intent="main_story", option=3)["kind"] == "unavailable"
    unlocked = choose("title", {3: 0, 0: 3, 1: 1, 2: 1}, intent="main_story", option=3)
    assert unlocked["target"] == data.target("14_1a", 132) and unlocked["writes"]["3"] == 2
    for item in args("extra")["entries"]:
        if item["kind"] == "additional_story":
            for flag in (0, 1):
                outcome = choose("extra", {item["menu_gate"]["g0"]: flag}, intent=item["kind"], option=item["selector"])
                assert outcome["target"] == (item["target"] if flag else None)
    for initial, seen, scene, parent in ((1, 0, "54_1", 2744), (2, 0, None, 1416), (1, 1, None, 1416)):
        entered = choose("extra", {24: initial, 253: seen}, intent="additional_epilogue")
        assert entered["target"] == (data.target(scene, 96) if scene else None) and entered["parent_pc"] == parent
    for scene, pc, flag, values in (("24_4e", 21272, 286, [(6, 21381), (7, 204), (-1, 21381)]),
                                    ("50_1", 31442, 267, [(0, 31482), (1, 31468), (2, 31468)]),
                                    ("24_5b", 10308, 26, [(0, 10408), (1, 10698)])):
        for value, next_pc in values:
            assert host.resolve_control(args(scene), pc, {flag: value}, "ordinary", [])["target"]["original_offset"] == next_pc
    call = host.resolve_control(args("61_2b"), 157, {}, "ordinary", [])
    assert call["kind"] == "call" and call["target"] == data.target("sc_10", 592)
    assert call["frame_bytes"] == 8 and call["push"] == data.target("61_2b", 180)
    popped = host.resolve_control(args("sc_10"), 21649, {}, "ordinary", [call["push"]])
    assert popped == {"kind": "resume_parent", "target": call["push"], "pop": 1}
    for scene, pc, mode, parent in (("sc_10", 21649, "gallery", 1904), ("54_1", 6145, "gallery", 1904),
                                     ("54_1", 6145, "ordinary", 3492), ("50_1", 31611, "ordinary", 3492)):
        plan = host.resolve_control(args(scene), pc, {}, mode, [])
        assert plan["target"]["original_offset"] == parent and plan["result"] == 0
    for mode, result, parent in (("ordinary", 0, 3492), ("gallery", 0, 1904), ("gallery", 3, 2260),
                                ("ordinary", -1, 3300), ("gallery", 0xFFFFFFFF, 3300)):
        assert host.resolve_main_return(args("main"), mode, result)["original_offset"] == parent
    assert host.resolve_ending(args("50_1"), 31482)["return_boundary"] == 31611
    assert host.resolve_ending(args("24_5b"), 10467)["set_after_return"] == {"26": 1}
    assert host.resolve_ending(args("sr"), 79)["preserve"] == [26]
    state = data.read(HERE / "路由状态-r02.json")
    for row in data.read(data.TITLE_FLAGS)["new_guest_cases"]:
        changes = host.state_writes(state, row["scene"], row["physical_script_offset"], row["before"])
        after = row["before"] | changes
        assert all(after.get(key) == value for key, value in row["after"].items())
    assert state["read_history_gate"]["read_bits_at_least"] == 18028
    return state["openings"]


def compile_g02(data, g02, contracts, openings):
    scope = {g02.scene_key(row): row for row in data.rows(data.SCOPE)
             if row["source"] == "OTA" and row["status"] == "selected"}
    manuscript = g02.manuscript_entries(data.RESOURCE / "剧本", data.ROOT)
    cues = g02.keyed_inputs([HERE / "宿主原指令-r02.jsonl"], multiple=True)
    events = g02.keyed_inputs(data.CUES, multiple=True)
    for group in cues.values():
        for row in group:
            g02.validate_action(row["step"])
            assert row["registration"] == "godot_handler_pending"
            assert row["trigger"] == {"mode": "exact_original_cursor", "site": row["step"]["origin"]["site"]}
    actual = dict(scope=scope, bodies=manuscript, controls=contracts, events=events, cues=cues)
    packet = g02.make_scenes(**{name: actual.get(name, {}) for name in signature(g02.make_scenes).parameters})
    assert Counter(scene["steps"][-1]["kind"] for scene in packet.values()) == {
        "jump": 111, "dispatch": 48, "return": 16, "blocked": 12,
    }
    for scene in ("main", "title", "extra"):
        assert packet["OTA", scene]["steps"][0]["resolver"] == "ota.open_entry"
    for scene, evidence in openings.items():
        compiled = packet["OTA", scene]
        row = compiled["steps"][0]
        assert row["kind"] == "line" and row["origin"]["site"]["seq"] == evidence["existing_zh"]["legacy_seq"]
        ids = {row["step"]["id"] for row in compiled["native_controls"]}
        assert all(record["host_command"] in ids for record in evidence["original_records"] if "host_command" in record)
    assert [row["origin"]["site"]["offset"] for row in packet["OTA", "54_1"]["steps"][:3]] == [160, 194, 212]
    for key, row in contracts.items():
        if row["exit"]["kind"] == "jump":
            jumped = row["exit"]["target"]
            assert g02.scene_key(jumped) in packet
    return len(packet), sum(map(len, cues.values()))


def main():
    data = load(HERE / "转换控制合同-r02.py")
    host = load(HERE / "宿主解析-r02.py")
    compiler = HERE.parents[1] / "执行稿/build_execution.py"
    g02 = load(compiler)
    outputs, _ = data.build()
    for name, expected in outputs.items():
        assert (HERE / name).read_bytes() == expected, name
    contracts = g02.control_inputs([HERE / "控制合同-r02.jsonl"])
    choices = choice_replay(data, contracts, host)
    openings = boundary_replay(data, contracts, host)
    scenes, cues = compile_g02(data, g02, contracts, openings)
    print(f"G02 SHA256 {sha256(compiler.read_bytes()).hexdigest()}")
    print(f"PASS {len(contracts)}/{scenes} OTA controllers, {choices} retained options, {cues} cues,"
          f" {len(openings)} first-page chains and 28 original flag cases")


if __name__ == "__main__":
    main()
