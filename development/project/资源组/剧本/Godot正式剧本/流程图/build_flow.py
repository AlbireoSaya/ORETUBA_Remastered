"""Build the engineering flow catalog from evidence and the existing project."""
import argparse
import csv
import hashlib
import html
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
ROOT = PROJECT.parents[1]
ARCHIVE = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
SCOPE = PROJECT / "资源组/游戏资源库/收录范围/场景.jsonl"
DB = ROOT / "工具/五源素材索引/asset-index.sqlite3"
OLD = ROOT / "成品/我们没有翅膀——格雷塔迦露德与柳木原/game/story/选择支配对说明.tsv"
PINS = {
    "OT1": ("sol-3113-ot-coverage/r02/report.json", "538015365c52b3660680de0e7c81a55591b4c5d1b922742a655687df3d9ba843"),
    "OTChoice": ("sol-3157-ot-choice-eligibility/menu-eligibility-r01.json", "0e4eeaa26617ed36be8126ba0b39507663b07981f32db987e12768520efa9ebd"),
    "OTGuards": ("sol-3138-ot-choice-semantics/choice-semantics.json", "9471acea24818b29f79208c0a72fe2f2ecdf42155175fde120e8f6b1ce820060"),
    "ChoiceAlignment": ("network-20261121/original-choice-ot-otv-r01.json", "ac8a5f526fd3bb4b51214b5053dc6f6fca8e2ba1a26b80dec7c1a279088b131a"),
    "OTClose": ("sol-3201-ot-original-three-route-return/release-r01-fixed/original-r02.json", "98459a1ef1c9bebbc77fa2fb4e090b5e52cb68083c01e34cfb587c9bf606f785"),
    "OTFinal": ("sol-3206-ot-original-final-title/release-r01-fixed/original-r02.json", "805a1ce987e9f426636c55070fbabbc15e7a98cc3d808b26702d6730bdb8e1f5"),
    "OTCredits": ("sol-3195-ot-original-credits/source-credits-r01.json", "920fb3a8b28aef038629af69da106b3c303318d2c8ffcb6836132bf1d72703fc"),
    "OTMovie": ("sol-3124-ot-startup/source-movie-r01.json", "e5a48b943c93238eb3e187f818000e02a607ed7b7ebfa4d4126de4f1415d169e"),
    "OTA": ("ota-3221-routes/route-graph-r01.json", "ef79b88847da93aecab8f331acf420bd381267b3c867b779f920565c5ee567a6"),
    "OTAActual": ("ota-3221-routes/original-r03/original-switch-r01.json", "72ed2729f4acab46106f1e86032e8f0c9e603a11476f2a5d0bfba511fce71832"),
    "OTAChoices": ("ota-3224-choice-routing/r03-functions.json", "db49be2f244105b05ab18afe69d12725b8109bf39664ccea76115a6928d824fb"),
    "RRoute": ("otr-20261121/route/r01/route-scope.json", "89a871f667f0748b4e135de84278494c6f03cbc206b7ae945ee0e3daf8906ef5"),
    "RCases": ("otr-20261121/route/r01/source-replay.json", "ebbb1118a6440411e2f95716e38a936449daee681f0452dab68bd4e17567575c"),
    "VRoute": ("otv-20261121/route-coverage-r01/data/route-scope.json", "04b063cb0a051e7ae43cb1d7f7245dae3f9e26d312821ed20e8c98a6c326b3f8"),
    "VSeam": ("otv-20261121/public-content-coverage-r02/seam-contract.json", "ceab2d6c23a1c6d70e8851359d8198c239f32dbe98343561be002a553dad8a8e"),
    "NP": ("np-asuka-product-2922/control-contract-r01.json", "d51e1a2ab9526c2fc83149d3f65cf7bc4d1962123e191fea444a45b1feba6b88"),
    "NPScenes": ("np-asuka-product-2922/scene-decisions-r01.json", "70089f0efcb77995890309796d100cab52eab645bc924f4133aee29977a24c3c"),
}
VIEW_NAMES = {
    "asuka": "渡来明日香", "hiyoko": "玉泉日和子", "naru": "凤鸣",
    "truth": "大路线（真相）", "ai": "香田亚衣", "misaki": "林田美咲",
    "kobato": "后日谈·对决羽田小鹰志", "extra": "After Story 番外",
}
SCOPE_SHA256 = "ba5287e1a6e1de957c238128a1ab349c9601f5ba89fe2d7e935458d1b3c8b953"


def require(condition, why):
    if not condition:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def jsonl(data):
    return [json.loads(line) for line in data.splitlines() if line.strip()]


def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def encoded_lines(rows):
    return "".join(compact(row) + "\n" for row in rows).encode("utf-8")


def key(source, scene):
    return f"{source}:{scene}"


def np(name, archive="data01100.arc"):
    return key("NP", f"np-v101-bgi1539:{archive}:{name}")


def pin_inputs():
    result, pins = {}, {}
    for name, (relative, expected) in PINS.items():
        path = ARCHIVE / relative
        data = path.read_bytes()
        digest = sha(data)
        require(expected is None or expected == digest, f"Drifted evidence {path}")
        result[name] = json.loads(data)
        pins[name] = {"path": path.as_posix(), "sha256": digest}
    return result, pins


def node_type(scope, original):
    source = scope["source"]
    if scope["status"] != "selected":
        return "reference"
    if source == "OT":
        return "story" if original["role"] == "plot" else "service"
    if source == "OTA":
        if original["script_kind"] != "TOB":
            return "service"
        return "replay" if original["role"] == "optional_replay_only" else "story"
    if source == "OTR":
        return "story" if scope["role"] == "exclusive" or scope["scene"] == "s03c_01d2.tob" else "bridge"
    if source == "OTV":
        return "story" if scope["role"] == "exclusive" else "bridge"
    return "story" if scope["role"] == "exclusive" else "service"


def load_nodes():
    payload = SCOPE.read_bytes()
    require(sha(payload) == SCOPE_SHA256, "Scope r02 scene baseline changed")
    scope_rows = jsonl(payload)
    with sqlite3.connect(f"{DB.resolve().as_uri()}?mode=ro&immutable=1", uri=True) as connection:
        original = {(s, k): json.loads(j) for s, k, j in connection.execute("SELECT source,scene,record_json FROM scene")}
    keys = {(row["source"], row["scene"]) for row in scope_rows}
    require(keys == set(original) and len(keys) == len(scope_rows), "Scope and catalog scene identities differ")
    nodes = {}
    for row in scope_rows:
        source, scene = row["source"], row["scene"]
        node_id = key(source, scene)
        record = original[(source, scene)]
        nodes[node_id] = {
            "node_id": node_id, "source": source, "scene": scene,
            "kind": node_type(row, record), "scope": row["status"], "scope_role": row["role"],
            "use_policy": row["use_policy"],
            "source_sha256": next((record[name] for name in ("source_sha256", "script_sha256", "content_sha256", "sha256") if name in record), None),
        }
    return nodes


def edge(rows, nodes, parent, target, kind, coordinate, offset, evidence, grade, condition=None, **extra):
    require(parent in nodes and (target is None or target in nodes), f"Unregistered endpoint {parent} -> {target}")
    edge_id = f"{parent}@{coordinate}:{offset}:{kind}:{target or 'return'}"
    rows.append({
        "edge_id": edge_id, "from": parent, "to": target, "kind": kind,
        "source_anchor": {"coordinate": coordinate, "offset": offset},
        "evidence": evidence, "grade": grade, "condition": condition or {},
        **extra,
    })


def ot_edges(edges, nodes, evidence):
    sys.path.insert(0, str(PROJECT / "编程组/原作语义"))
    from source_ir import parse_container
    index = evidence["OT1"]
    script = ROOT / "工程/我们没有翅膀/解包/SCRIPT"
    known = {("s00_00.sob", 932): "s01_01a.sob", ("s01_01a.sob", 6144): "s01_02a.sob"}
    cache = {}
    unresolved = []
    proof = {}
    for row in evidence["OTGuards"]["local_guards"]:
        for case in row["cases"]:
            ending = case["named_tail"]
            if ending is None or ending["H1"] is None or ending["target"] is None:
                continue
            proof.setdefault((row["module"], ending["H1"]), []).append({
                "state": case["state"], "before_dispatch": case["guard_trace"]["G913"], "writes": ending["writes"],
                "origin_guard": row["guard_start"], "target": ending["target"],
            })
    for row in index["request_sites"]["route_controller"].values():
        if row["role"] != "plot" or row["name"] is not None:
            continue
        _, scene, offset_text, _ = row["site"].split(":")
        offset = int(offset_text)
        if scene not in cache:
            raw = (script / scene).read_bytes()
            require(sha(raw) == index["corpus"][scene]["sha256"] == nodes[key("OT", scene)]["source_sha256"], f"OT bytes {scene}")
            cache[scene] = parse_container(raw, scene)
        source = cache[scene]
        at = offset - row["preceding_H57_pc_delta"]
        maps, cells = source["maps"], source["cells"]
        address = maps[4].get(at - 4)
        destination = None
        if address is not None and cells[(at - 8) // 4] == 8 and maps[0].get(at - 24) == 805:
            require(maps[1].get(at + 4) == 57 and maps[1].get(offset + 4) == 1, f"OT route primitive changed {scene}")
            start = source["header"] + address
            raw = source["data"][start:source["data"].index(b"\0", start)]
            name = raw.decode("ascii", errors="replace").lower() + ".sob"
            if key("OT", name) in nodes and nodes[key("OT", name)]["kind"] == "story":
                destination = name
        if destination is None:
            unresolved.append({"from": key("OT", scene), "coordinate": "SOB_CODE", "offset": offset})
            continue
        observed = (scene, offset) in known
        if observed:
            require(known[(scene, offset)] == destination, f"OT runtime comparison {scene}")
        cases = proof.get((scene, offset), [])
        require(all(case["target"].lower() + ".sob" == destination for case in cases), f"OT local guard target {scene}")
        grade = "target_sample" if observed else ("source_case" if cases else "source_candidate")
        refs = ["OT1"]
        if observed:
            refs.append("OTPostMovie" if scene == "s00_00.sob" else "OTDefault")
        if cases:
            refs.append("OTGuards")
        edge(edges, nodes, key("OT", scene), key("OT", destination), "jump", "SOB_CODE", offset,
             refs, grade, {"source_cases": cases} if cases else ({} if observed else
             {"boundary": "最近 H57 原字节提供候选，分支、G805 生存和 H1 实际选择由运行决定"}),
             name_write_offset=at)
    old = OLD.read_bytes()
    mapped = set()
    counterpart = {(row["scene"].lower(), row["ordinal"]): row for row in evidence["ChoiceAlignment"]["rows"] if row.get("ot_first")}
    for menu in evidence["OTChoice"]["menus"]:
        scene = menu["module"]
        require(nodes[key("OT", scene)]["source_sha256"] == menu["source_sha256"], f"OT menu identity {scene}")
        for row in menu["rows"]:
            slot = row["zero_based_row"]
            compare = counterpart[(scene.removesuffix(".sob"), slot)]
            targets = {}
            for path in row["result_paths"]:
                targets.setdefault(path["next_SOB"], []).append({
                    "guards": path["state_conditions"], "writes": path["scene_writes"],
                    "h57": path["H57_pc"], "h1": path["H1_pc"], "ret": path["root_RET_pc"],
                })
            require(set(targets) == set(compare["ot_first"]), f"OT choice target differs {scene}:{slot}")
            for target, paths in targets.items():
                edge(edges, nodes, key("OT", scene), key("OT", target.lower() + ".sob"), f"choice_{slot}", "SOB_CODE",
                     menu["H491_pc"], ["OTChoice", "ChoiceAlignment"], "source_case",
                     {"accepted_row": slot, "native_action": row["normal_action_if_enabled"],
                      "record_mask_byte": row["record_mask_byte"], "disabled_by_scene": row["disabled_by_scene"],
                      "script_row_gate": menu["script_row_gate"], "G913_after_accept": row["G913_after_accept"],
                      "G807_history_value": row["G807_history_value"], "path_conditions": paths})
            mapped.add((scene, slot))
    require(len(mapped) == 54, f"OT expected 54 real choice rows, obtained {len(mapped)}")
    old_pairs = 0
    for index, row in enumerate(csv.DictReader(old.decode("utf-8-sig").splitlines(), delimiter="\t"), start=2):
        src, dst = row["scene_id"], row["目标"]
        if not src.startswith("ot_") or not dst.startswith("ot_"):
            continue
        parent, target = src[3:] + ".sob", dst[3:] + ".sob"
        if key("OT", parent) not in nodes or key("OT", target) not in nodes:
            continue
        slot = int(row["项序"])
        if (parent, slot) in mapped:
            continue
        edge(edges, nodes, key("OT", parent), key("OT", target), f"choice_{slot}", "PREVIOUS_TSV_LINE", index,
             ["PreviousChoices"], "previous_build",
             {"accepted_row": slot, "previous_method": row["依据"], "boundary": "成品项目分支配对，原位仅验证选择表位置"},
             previous_export_line=index)
        old_pairs += 1
    return unresolved, old_pairs, sha(old)


def ota_edges(edges, nodes, evidence):
    graph, actual = evidence["OTA"], evidence["OTAActual"]
    exact = {tuple(row["from_site"]): tuple(row["destination"])
             for row in actual["cached_or_local"] if row["from_site"][0] != row["destination"][0]}
    for source, record in graph["nodes"].items():
        for item in record["control"]:
            target, kind = item.get("target"), item["kind"]
            if kind not in {"named_jump", "call"} or not isinstance(target, str) or target == source:
                continue
            if key("OTA", target) not in nodes:
                continue
            proved = exact.get((source, item["pc"])) == (target, item.get("target_pc"))
            edge(edges, nodes, key("OTA", source), key("OTA", target), kind, "TOB", item["pc"],
                 ["OTA", "OTAActual"] if proved else ["OTA"], "source_case" if proved else "source_static",
                 item["condition"], target_offset=item.get("target_pc"))
    for call in actual["nested"].values():
        source, offset = call["from_site"]
        target, destination = call["destination"]
        kind = "call" if call["managed_frame_bytes"] else "return"
        match = any(item["from"] == key("OTA", source) and item["to"] == key("OTA", target)
                    and item["source_anchor"]["offset"] == offset for item in edges)
        if not match:
            edge(edges, nodes, key("OTA", source), key("OTA", target), kind, "TOB", offset, ["OTAActual"],
                 "source_case", {"boundary": "原客体的受控父帧"}, target_offset=destination)
    for item in graph["route_entries"]:
        selector = dict(item["selector"])
        if item["kind"] == "main_story" and selector["menu_action"] != 3:
            selector.pop("availability", None)
        if item.get("menu_gate"):
            selector["menu_gate"] = item["menu_gate"]
        if item["kind"] == "additional_epilogue":
            selector["gate_summary"] = "G24 低位非零且 G253=0；按 Extra 的原局部门"
        offset = item["dispatch_pc"]
        edge(edges, nodes, key("OTA", item["module"]), key("OTA", item["target"]), item["kind"],
             "SOB_CODE", offset, ["OTA", "OTAActual"], "source_case",
             selector, main_dispatch_offset=3020, data_operand=item.get("data_pc", item.get("operand_pc")))
    for item in actual["terminals"].values():
        source, offset = item["from_site"]
        if item["return_code"] is not None and key("OTA", source) in nodes:
            edge(edges, nodes, key("OTA", source), None, "terminal", "TOB", offset,
                 ["OTAActual"], "source_case", {"return_code": item["return_code"]})
    model = evidence["OTAChoices"]["evidence"]
    by_option = {}
    for row in model["passed"]:
        k = (row["origin"], row["index"])
        state = {name: value for name, value in row.items() if name != "provider"}
        require(by_option.get(k, state) == state, f"OTA producer disagreement: {k}")
        by_option[k] = state
    require(len(by_option) == 5, "OTA choice sample set changed")
    for (origin, row_number), state in by_option.items():
        edge(edges, nodes, key("OTA", origin), key("OTA", state["destination"]), f"choice_{row_number}",
             "TOB_AFTER_ACCEPT", state["frames"][0]["from"], ["OTAChoices"], "existing_project_model",
             {"accepted_row": row_number, "condition_reads": state["condition_reads"]},
             target_offset=state["entry"], first_page_result=state["source_first_page"])


def r_edges(edges, nodes, evidence):
    cases = {}
    for case in evidence["RCases"]["cases"]:
        for item in case["trace"]:
            if item.get("opcode") == 8 and item.get("next_source"):
                cases.setdefault((item["scene"], item["pc"], item["next_source"]), set()).add(case["id"])
    for item in evidence["RRoute"]["old_target_edge_link"]["rows"]:
        source, offset, target = item["scene"], item["pc"], item["target"]
        parent, child = key("OTR", source + ".tob"), key("OTR", target + ".tob")
        require(nodes[parent]["source_sha256"] == item["source_sha256"], f"R scene identity changed {parent}")
        condition = {"record_condition": item["condition"], "witness_cases": sorted(cases.get((source, offset, target), []))}
        authored = {
            ("s03c_01d", "s03c_01d1"): {"accepted_row": 0, "V766": "write_1"},
            ("s03c_01d", "s03c_01d2"): {"accepted_row": 1, "V766": "retain"},
            ("s04_06j1", "s03c_06a"): {"V763": "nonzero", "V757_or_V758": 0, "V766": "nonzero", "original_cache_G718": 3},
            ("s03_23a", "s03_24"): {"boundary": "23A 原表达式按自身旗位决定"},
        }.get((source, target), {})
        condition.update(authored)
        edge(edges, nodes, parent, child, "jump", "TOB", offset, ["RRoute", "RCases"], "source_case",
             condition, target_offset=item["target_body"], old_target_loader=bool(item["old_target_loader_receipts"]))
    edge(edges, nodes, key("OT", "s03c_01d.sob"), key("OTR", "s03c_01d.tob"), "splice",
         "SOB_CODE", 12480, ["RCross"], "splice_candidate",
         {"requires": ["同次运行的 OT 正文原等待返回", "正常继续分支", "R 选择历史拥有者已接线"],
          "boundary": "公共正文优先 OT，原 R 新选择与后继条件保持同代"}, target_offset=14494)
    edge(edges, nodes, key("OTR", "s03_24.tob"), None, "terminal", "TOB", 6997,
         ["RReturn"], "source_case", {"G734": "use_original_gate", "branch": "原回想短尾，可恢复已有调用帧"})
    edge(edges, nodes, key("OTR", "s03_24.tob"), None, "terminal", "TOB", 7063,
         ["RReturn"], "source_case", {"branch": "普通尾先于 7011 写 G609 后返回"})


def v_edges(edges, nodes, evidence):
    data, contract = evidence["VRoute"], evidence["VSeam"]
    seam = contract["j2_body_fence"]
    require(seam["all_42_psv_message_slots_aligned_in_order"] and seam["voice_stems_equal"] == 8, "J2 body proof changed")
    edge(edges, nodes, key("OT", "s01_14j2.sob"), key("OTV", "S01_14J2"), "splice",
         "SOB_CODE", seam["former_ot_terminal_interval"][0], ["VSeam"], "splice_candidate",
         {"requires": seam["requires"], "score": {"source": "OT:s01_14i.sob", "signed_lt": 4,
                 "read_offset": contract["gate"]["ot"]["score_load"]}},
         target_task=seam["takeover"]["first_otv_task"]["task"])
    for row in data["M"]["raw_inbound"]:
        edge(edges, nodes, key("OTV", row["scene"]), key("OTV", row["target"]), "jump", "PSV_BYTE",
             row["byte_start"], ["VRoute", "VSeam"], "source_static",
             {"via": "J2 部分捐赠，原场由已验分数、正常正文结束与同世代接棒打开"}, task=row["task"])
    for route in data["M"]["routes"]:
        require(not route["normal"]["unresolved"], f"OTV unresolved normal terminal in {route['scene']}")
        for row in route["normal"]["terminal"]:
            target = key("OTV", row["target"]) if row["target"] else None
            edge(edges, nodes, key("OTV", row["scene"]), target, "jump" if target else "terminal",
                 "PSV_BYTE", row["byte_start"], ["VRoute"], "source_static",
                 {"path": "NoJump", "branch": row["kind"]}, task=row["task"])


def np_edges(edges, nodes, evidence):
    graph, scenes = evidence["NP"], evidence["NPScenes"]
    ctl = np("start_oretuba")
    for row in scenes["scenes"]:
        edge(edges, nodes, ctl, np(row["name"]), "controller_call", "BCS_CODE", row["call_code_offset"],
             ["NP", "NPScenes"], "source_static", {"branch": row["single_run"]}, file_offset=row["call_file_offset"])
    menu = graph["menu_dispatch"]
    edge(edges, nodes, np("title._bp", "sysprg.arc"), ctl, "menu_entry", "BP_FILE",
         menu["indexed_dispatch_file_offset"], ["NP"], "source_static", {"accepted_work_index": 1, "cancel": "negative_return"})
    edge(edges, nodes, np("a01_a0"), np("fadess"), "call", "BCS_CODE", 108,
         ["NPScenes"], "source_static", {"boundary": "原过场，返回开篇"})
    edge(edges, nodes, np("a06_c0"), np("end_oretuba"), "call", "BCS_CODE", 1640,
         ["NP", "NPScenes"], "source_static", {"boundary": "换装尾声四种分支共用闭幕"})
    stage = ["a04_a0", "a05_a0", "a05_d0", "a05_e0"]
    options = [["a04_a1", "a04_a3", "a04_a2", "a04_a4"],
               ["a05_b0", "a05_c0", "a05_d0", "a05_e0"], ["a05_b0", "a05_c0"], ["a05_b0", "a05_c0"]]
    for ordinal, row in enumerate(graph["choice_sites"]):
        require(len(options[ordinal]) == len(row["targets"]), "NP choice width changed")
        for slot, target in enumerate(options[ordinal]):
            edge(edges, nodes, np(stage[ordinal]), np(target), f"choice_{slot}",
                 "CONTROLLER_BCS_CODE", row["code_offset"], ["NP"], "source_static",
                 {"accepted_row": slot, "returns_to_existing_choice_branch": ordinal >= 2},
                 owning_node=ctl)
    calls = {row["name"]: row["call_code_offset"] for row in scenes["scenes"]}
    sequences = [graph["ordered_prefix"], ["a04_b0", "a05_a0"],
                 ["a05_b0", "a05_b1", "a06_a0"], ["a05_c0", "a05_c1", "a06_a0"]]
    for branch in options[0]:
        sequences.append([branch, "a04_b0"])
    for sequence in sequences:
        for parent, child in zip(sequence, sequence[1:]):
            edge(edges, nodes, np(parent), np(child), "controller_sequence", "CONTROLLER_BCS_CODE", calls[child],
                 ["NP", "NPScenes"], "source_static", {"requires": "原前段返回到同一控制器调用帧"}, owning_node=ctl)
    for ordinal in range(4):
        child = f"a06_b{ordinal + 1}"
        edge(edges, nodes, np("a06_a0"), np(child), "controller_sequence", "CONTROLLER_BCS_CODE", calls[child],
             ["NP", "NPScenes"], "source_static", {"saved_dress_variable_1": ordinal}, owning_node=ctl)
        edge(edges, nodes, np(child), np("a06_c0"), "controller_sequence", "CONTROLLER_BCS_CODE", calls["a06_c0"],
             ["NP", "NPScenes"], "source_static", {"requires": "换装尾声正常返回"}, owning_node=ctl)
    edge(edges, nodes, np("end_oretuba"), ctl, "return", "CONTRACT_RETURN", "ending",
         ["NP"], "source_static", {"boundary": "经 A06_C0 返回 start，保留结末 E2、E6 及父调用栈"})


def views(nodes, ota, np_scenes):
    positions = {name: {} for name in VIEW_NAMES}
    np_order = {np(row["name"]): row["call_code_offset"] for row in np_scenes["scenes"]}
    ota_roots = {"11_1a": "asuka", "12_1a": "hiyoko", "13_1a": "naru", "14_1a": "kobato",
                 "21_1a": "misaki", "24_1a": "truth"}
    for node_id, row in nodes.items():
        if row["kind"] != "story":
            continue
        scene, source = row["scene"], row["source"]
        if source == "OT":
            view = {"s02": "hiyoko", "s03": "naru", "s04": "truth"}.get(scene[:3], "asuka")
            positions[view][node_id] = (0, scene)
            if scene.startswith("s03c_"):
                positions["ai"][node_id] = (0, scene)
        elif source in {"OTR", "OTV", "NP"}:
            view = {"OTR": "ai", "OTV": "misaki", "NP": "asuka"}[source]
            rank = {"OTR": 1, "OTV": 0, "NP": 2}[source]
            positions[view][node_id] = (rank, np_order[node_id] if source == "NP" else scene)
    for route in ota["routes"]:
        view = ota_roots.get(route["root"], "extra")
        group = 1 if view != "extra" else 0
        for scene in route["module_distances_ignoring_state"]:
            node_id = key("OTA", scene)
            if node_id in nodes and nodes[node_id]["kind"] == "story":
                order = route["module_distances_ignoring_state"][scene]
                item = (group, route["root"], order, scene)
                previous = positions[view].get(node_id)
                if previous is None or item < previous:
                    positions[view][node_id] = item
    placed = {item for position in positions.values() for item in position}
    for node_id, row in nodes.items():
        if row["kind"] == "story" and node_id not in placed:
            positions["extra"][node_id] = (0, row["scene"])
    return {"schema": "g01-flow-views/1", "views": [
        {"id": name, "label": VIEW_NAMES[name], "nodes": [
            {"node_id": node_id, "column": ordinal % 8, "row": ordinal // 8}
            for ordinal, (node_id, _) in enumerate(sorted(position.items(), key=lambda item: item[1]))
        ]} for name, position in positions.items()
    ]}


def engineering_index(nodes, edges):
    outgoing = {}
    for item in edges:
        outgoing.setdefault(item["from"], []).append(item)
    lines = ["""<!doctype html><meta charset="utf-8"><title>正式流程图工程索引</title>
<style>body{font:16px system-ui,sans-serif;margin:2rem;max-width:1020px}details{margin:.3em 0;border-bottom:1px solid #ddd;padding:.25em}summary{cursor:pointer}input{padding:.55em;width:min(36em,94%)}li{margin:.35em 0}details:target{outline:2px solid #526cae}</style>
<h1>正式流程图工程索引</h1><p>场景键与连接证据。此页供工程查阅。</p>
<input id="search" type="search" placeholder="筛选场景键" aria-label="筛选场景键">"""]
    for node_id, row in sorted(nodes.items()):
        name = html.escape(node_id, quote=True)
        reader = "../演出读本/索引.html#" + quote(node_id, safe="")
        lines.append(f'<details id="{name}" data-node="{name}"><summary>{name} <small>{row["scope"]} / {row["kind"]}</small></summary>')
        if row["scope"] == "selected":
            lines.append(f'<a href="{reader}">打开演出读本</a>')
        if node_id in outgoing:
            lines.append("<ul>")
            for item in outgoing[node_id]:
                dest = item["to"]
                dest_link = f'<a href="#{quote(dest, safe="")}">{html.escape(dest)}</a>' if dest else "原返回"
                anchor = html.escape(compact(item["source_anchor"]))
                lines.append(f'<li>{dest_link} · {item["kind"]} · {item["grade"]} · {anchor}</li>')
            lines.append("</ul>")
        lines.append("</details>")
    lines.append("""<script>
const all=[...document.querySelectorAll('[data-node]')];
document.getElementById('search').addEventListener('input', event => {
  const query=event.target.value.toLowerCase().trim();
  for(const card of all) card.hidden=!card.dataset.node.toLowerCase().includes(query);
});
function focusNode(){
  try {const item=document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if(item && item.matches('details')){item.hidden=false;item.open=true;item.scrollIntoView();}}
  catch(error) {if(!(error instanceof URIError)) throw error;}
}
addEventListener('hashchange',focusNode);focusNode();
</script>""")
    return ("\n".join(lines) + "\n").encode("utf-8")


def startup_entries(edges):
    result = [
        {"id": "new_game", "node_id": "OT:s00_00.sob", "parent_node": "OT:main.sob",
         "grade": "reviewed_post_title_sample", "evidence": ["OTPostMovie"],
         "anchors": {"after_title": 1812, "name_write": 1852, "advinit_call": 1896,
                     "parent_call": 1956, "parent_saved_return": 1984, "first_story_wait_H462": 912},
         "first_story_node": "OT:s01_01a.sob",
         "boundary": "原 AdvInit 与开篇由正常入口负责，证据为标题确认后受控近点，并含两处显式切点"},
    ]
    ota_entries = {"main_story", "additional_story", "opening", "additional_epilogue"}
    for item in edges:
        if item["from"].startswith("OTA:") and item["kind"] in ota_entries:
            result.append({"id": item["edge_id"], "node_id": item["to"], "parent_node": item["from"],
                           "grade": item["grade"], "evidence": item["evidence"],
                           "source_anchor": item["source_anchor"], "condition": item["condition"]})
        if item["from"].startswith("NP:") and item["kind"] == "menu_entry":
            result.append({"id": item["edge_id"], "node_id": item["to"], "parent_node": item["from"],
                           "grade": item["grade"], "evidence": item["evidence"],
                           "source_anchor": item["source_anchor"], "condition": item["condition"]})
    return {"schema": "g01-flow-entries/1", "entries": result}


def original_ot_controls(edges, nodes, evidence):
    merged = []
    for filename in ("入口和已证场尾.jsonl", "OT原收口控制.jsonl", "OT原片尾控制.jsonl"):
        merged.extend(jsonl((HERE / filename).read_bytes()))
    require(len({(row["source"], row["scene"]) for row in merged}) == len(merged), "Overlapping formal exits")
    for record in merged:
        outgoing = record["exit"]
        if outgoing["kind"] == "jump":
            continue
        scene = key("OT", record["scene"])
        args = outgoing["args"]
        authority = next((name for name, pin in PINS.items() if outgoing["origin"]["locator"] == pin[0]), None)
        require(authority is not None and authority in evidence, "Missing origin pin for OT exit")
        grade = "source_static" if outgoing["origin"].get("grade") == "source_bytecode_static" else "source_case"
        source_hash = outgoing["origin"].get("source_sha256")
        if source_hash:
            verify_raw_tail(record["scene"], source_hash, outgoing, nodes)
        if outgoing["kind"] == "return":
            for variant in args["variants"]:
                parent = variant["parent"]
                edge(edges, nodes, scene, key("OT", parent["scene"]), "return", "SOB_CODE", variant["ret"],
                     [authority], grade, variant["when"], target_offset=parent["offset"], flag_writes=variant["writes"])
        elif outgoing["resolver"] == "ot.credits_then_jump":
            child = args["child"]
            original = next(item for item in evidence["OTCredits"]["routes"] if item["parent"]["parent"] == record["scene"])
            require((child["scene"], child["h0"], args["parent_resume"]["h1"]) == (
                original["credits_module"], original["parent"]["call_pc"], original["parent"]["h1_pc"]), f"OT credits PC {scene}")
            edge(edges, nodes, scene, key("OT", child["scene"]), "credits_call", "SOB_CODE", child["h0"],
                 [authority], "source_case", {"original_gate": args["original_gate"], "continued_after": "same_parent_return"})
        elif outgoing["resolver"] == "ot.three_route_close":
            parent = args["otherwise_return"]
            edge(edges, nodes, scene, key("OT", parent["scene"]), "parent_return", "SOB_CODE", "tail_no_h1",
                 [authority], "source_case", {"requires": "由受控原入口判定 G913=1"}, target_offset=parent["offset"])
        elif outgoing["resolver"] == "ot.opening_movie":
            for phase in ("animated_op", "movie"):
                action = args[phase]
                edge(edges, nodes, scene, action["module"], phase, "SOB_CODE", action["call_offset"],
                     [authority], "source_case", args["normal_new_game"], return_offset=action["parent_resume_offset"])
    return {(row["source"], row["scene"]) for row in merged}


def verify_raw_tail(scene, source_hash, outgoing, nodes):
    sys.path.insert(0, str(PROJECT / "编程组/原作语义"))
    from source_ir import decode, parse_container
    source = ROOT / "工程/我们没有翅膀/解包/SCRIPT" / scene
    raw = source.read_bytes()
    require(sha(raw) == source_hash == nodes[key("OT", scene)]["source_sha256"], f"OT source tail bytes differ {scene}")
    code = parse_container(raw, scene)
    instructions = {item["codeoffset"]: item for item in decode(code)}
    outer = outgoing["args"]
    cases = outer.get("variants", [outer.get("original_unspliced_return", outer)])
    stop = outer.get("original_sound_stop")
    for case in cases:
        require(instructions[case["ret"]]["op"] == 1, f"Missing original RET {scene}")
        for row in case.get("writes", []):
            instruction = instructions[row["offset"]]
            value, target = instruction["operands"]
            if row["index"] == 912:
                require(instruction["op"] == 31 and target["raw"] == 0 and row["value"] == value["raw"], f"G912 reference {scene}")
                continue
            relocation = target["relocations"]
            require(instruction["op"] == 31 and value["raw"] == row["value"] and len(relocation) == 1
                    and relocation[0]["table"] == 0 and relocation[0]["value"] == row["index"], f"OT write at {scene}:{row['offset']}")
        if case.get("h1"):
            require(code["maps"][1].get(case["h1"] + 4) == 1 and code["maps"][1].get(case["h57"] + 4) == 57, f"OT named exit {scene}")
        stop = case.get("original_sound_stop", stop)
        if stop:
            at = stop["offset"]
            require(code["maps"][1].get(at + 4) == stop["handler"] and instructions[at - 8]["op"] == 8 and
                    instructions[at - 8]["operands"][0]["raw"] == stop["channel"], f"OT sound stop {scene}:{at}")


def ot_guard_controls(data, nodes, exclusions):
    sys.path.insert(0, str(PROJECT / "编程组/原作语义"))
    from source_ir import decode, parse_container
    script = ROOT / "工程/我们没有翅膀/解包/SCRIPT"
    result = []
    for group in data["OTGuards"]["local_guards"]:
        scene = group["module"]
        cases = [case for case in group["cases"] if case["named_tail"] is not None]
        if not cases or ("OT", scene) in exclusions:
            continue
        raw = (script / scene).read_bytes()
        require(sha(raw) == group["source_sha256"], f"OT guard source {scene}")
        code = list(decode(parse_container(raw, scene)))
        left = group["guard_start"]
        stop = group["guard_stop"]
        tail = group["dispatch_start"]
        end = max(case["named_tail"]["RET"] for case in cases)
        program = []
        pointers = {}
        for state in cases:
            for item in state["named_tail"]["native"]:
                if item["H"] == 57:
                    pointers[str(item["string_pc"])] = key("OT", item["target"].lower() + ".sob")
        for item in code:
            pc = item["codeoffset"]
            if not (left <= pc < stop or tail <= pc <= end):
                continue
            args = []
            for value in item["operands"]:
                require(len(value["relocations"]) <= 1, f"Mixed relocation {scene}:{pc}")
                ref = value["relocations"][0] if value["relocations"] else None
                args.append({"at": value["codeoffset"], "ref": [ref["table"], ref["value"]] if ref else None,
                             "word": value["raw"] if ref is None else None})
            program.append({"pc": pc, "next": item["end_codeoffset"], "op": item["op"], "args": args})
        targets = sorted(set(pointers.values()))
        require(targets and all(target in nodes for target in targets), f"Invalid guard target {scene}")
        result.append({
            "source": "OT", "scene": scene, "exit": {
                "id": f"OT:{scene}@SOB_CODE:{tail}:dispatch",
                "kind": "dispatch", "resolver": "ot.original_guard_slice",
                "origin": {"system": "original_evidence", "locator": PINS["OTGuards"][0], "site": tail,
                           "coordinate": "SOB_CODE", "source_sha256": group["source_sha256"]},
                "candidates": [{"source": "OT", "scene": nodes[target]["scene"]} for target in targets],
                "args": {"guard_start": left, "guard_stop": stop, "dispatch_start": tail, "program": program,
                         "target_by_pointer": pointers, "witness_cases": [
                    {"input_globals": case["state"], "guard_writes": case["guard_trace"]["writes"],
                     "guard_latch": case["guard_trace"]["G913"],
                     "target": key("OT", case["named_tail"]["target"].lower() + ".sob"),
                     "tail_writes": case["named_tail"]["writes"], "h1": case["named_tail"]["H1"], "ret": case["named_tail"]["RET"]}
                    for case in cases]},
            }
        })
    return result


def previous_confirmed_singles(edges, nodes, exclusions):
    outgoing = {}
    for row in edges:
        if row["kind"] == "jump" and row["from"].startswith("OT:"):
            outgoing.setdefault(row["from"], []).append(row)
    rows = []
    for start, interpretations in outgoing.items():
        if len(interpretations) != 1:
            continue
        edge_row = interpretations[0]
        destination = edge_row["to"]
        if nodes[destination]["kind"] != "story":
            continue
        source = nodes[start]["scene"]
        if ("OT", source) in exclusions:
            continue
        old_name = "ot_" + source.removesuffix(".sob")
        path = OLD.parent / f"scene_{old_name}.tjs"
        if not path.is_file():
            continue
        raw = path.read_bytes()
        old = re.search(r"(?m)^\s*next:\s*(\[[^\r\n]+\]),\s*$", raw.decode("utf-8-sig"))
        if not old:
            continue
        try:
            targets = json.loads(old.group(1))
        except ValueError:
            continue
        if targets != ["ot_" + nodes[destination]["scene"].removesuffix(".sob")]:
            continue
        rows.append({
            "source": "OT", "scene": source, "exit": {
                "id": edge_row["edge_id"], "kind": "jump",
                "origin": {"system": "previous_build", "locator": path.relative_to(ROOT).as_posix(),
                           "site": "next", "sha256": sha(raw), "corroborating_source_anchor": edge_row["source_anchor"],
                           "source_grade": edge_row["grade"]},
                "target": {"source": "OT", "scene": nodes[destination]["scene"]},
                "reason": "旧工程明确单后继与原 H57/H1 静态名字一致；供制作版迁移编排",
            },
        })
    return sorted(rows, key=lambda item: item["scene"])


def build():
    data, pins = pin_inputs()
    nodes = load_nodes()
    edges = []
    unresolved, old_count, old_hash = ot_edges(edges, nodes, data)
    ota_edges(edges, nodes, data)
    r_edges(edges, nodes, data)
    v_edges(edges, nodes, data)
    np_edges(edges, nodes, data)
    formal_exits = original_ot_controls(edges, nodes, data)
    guards = ot_guard_controls(data, nodes, formal_exits)
    formal_exits.update((row["source"], row["scene"]) for row in guards)
    grouped = views(nodes, data["OTA"], data["NPScenes"])
    require(len({item["edge_id"] for item in edges}) == len(edges), "Repeated stable edge ID")
    ordered_nodes = sorted(nodes.values(), key=lambda item: item["node_id"])
    edges.sort(key=lambda item: item["edge_id"])
    outputs = {
        "节点.jsonl": encoded_lines(ordered_nodes),
        "连接证据.jsonl": encoded_lines(edges),
        "视图.json": (compact(grouped) + "\n").encode("utf-8"),
        "入口.json": (json.dumps(startup_entries(edges), ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
        "制作版单后继.jsonl": encoded_lines(previous_confirmed_singles(edges, nodes, formal_exits)),
        "OT状态分支.jsonl": encoded_lines(guards),
        "索引.html": engineering_index(nodes, edges),
    }
    outputs["构建回执.json"] = (json.dumps({
        "schema": "g01-flow-build/1", "scope_scene_sha256": SCOPE_SHA256, "pinned_inputs": pins,
        "owned_appendix_sha256": {name: sha((HERE / name).read_bytes()) for name in
                                  ("产品入口.json", "入口和已证场尾.jsonl", "OT原收口控制.jsonl", "OT原片尾控制.jsonl")},
        "previous_choices_sha256": old_hash, "previous_choice_edges": old_count,
        "nodes": dict(Counter(row["kind"] for row in ordered_nodes)),
        "edges": dict(Counter(row["grade"] for row in edges)),
        "unresolved_ot_transition_sites": unresolved,
        "outputs": {name: {"sha256": sha(payload), "bytes": len(payload)} for name, payload in outputs.items()},
    }, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    outputs = build()
    for name, data in outputs.items():
        path = HERE / name
        if args.verify:
            require(path.read_bytes() == data, f"Published output differs {name}")
        else:
            path.write_bytes(data)
        print(name, len(data), sha(data))


if __name__ == "__main__":
    main()
