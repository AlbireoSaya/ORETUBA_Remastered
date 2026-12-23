"""Audit original OTV route exposure and replay evidence against immutable r03 references."""
import argparse
from collections import Counter
import json
import struct

from 复算 import HERE, OTV, PROOF, WORKSPACE, compact, digest, emit, unpack

R03_RECEIPT = "8f02ab50126103686cb53d8dc081e48b745cc42cec8e1733b4b716afe617abb7"
RELEASE = "OTV-original-dynamic-evidence-r01"
ROLES = HERE / "动态原证规则-r01.json"
ROUTE = PROOF / "route-coverage-r01/data/task-sites.jsonl"
RULES = PROOF / "source-rule-transitions-full-r01/actions.json"
PHASES = PROOF / "source-active-graphics-full-r01/action-phase-and-bindings.json"
TYPE6 = PROOF / "spritebs-inoutact-r03/type6-domain.json"
OVERLAPS = PROOF / "source-transition-effect-relations-r02/review-delta.json"
LOCAL_BOOT = WORKSPACE / "工程记录/2026-11-28_对于OTV原版标题操作与本篇入口阻塞的修改.md"
COMPATIBILITY = "https://github.com/Vita3K/compatibility/issues/307"
TYPE_NAMES = {1: "两面变形混合", 2: "两面格点混合", 6: "横向补样"}


def jsonl(path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def bucket(route):
    if route["scope"] == "J2_donor_suffix":
        return "J2_tail_with_distinct_entries"
    if route["eligibility"] == "not_reached":
        return "not_reached_in_fixed_route_ledger"
    assert route["scope"] == "M" and route["eligibility"] == "normal_body", route
    return "also_indexed_for_scene_jump" if route["reachable_with_scene_jump"] else "normal_body_only"


def input_observations(rules):
    results = []
    cases = [*rules["uniqueType8OriginalQuakeAndControls"], rules["uniqueType8EarlyReleaseControl"]]
    assert len(cases) == 6
    for case in cases:
        inputs = [{"component_update": row["update"], **row["input"]}
                  for row in case["trace"] if row.get("input") is not None]
        results.append({"site": case["site"], "type": case["authored"]["Type"],
                        "phase_history": inputs, "adoption_observed_updates": case["adoption"],
                        "release_observed_update": case["completionUpdate"]})
    assert all(x["type"] == 8 and x["adoption_observed_updates"] == [4] for x in results)
    assert Counter(x["release_observed_update"] for x in results) == {6: 2, 8: 4}
    return results


def compiled_shapes(rules):
    return {compact(shape["props"]): shape["native"] for shape in rules["compiledShapes"]}


def site_ref(scene, call):
    c = call["coordinate"]
    return {"scene": scene, "task": c["task"], "start": c["start"], "end": c["end"],
            "line": c["line"], "sha256": c["sha256"], "native": call["operation"]["native"],
            "reader": f"场景/{scene}.html#task-{c['start']}"}


def action_evidence(scene, before, call, row, route, factory_shapes, type6_factories, same_site_gxm, overlaps):
    values = call["parameters"]["values"]
    authored = {k: values[k] for k in ("Param", "Time", "Type")}
    type_ = authored["Type"]
    source = site_ref(scene, call)
    factory = factory_shapes[compact(authored)]
    assert factory["type"] == type_ and factory["internalTime"] == authored["Time"] / 4
    assert struct.pack("<10f", *factory["args"]) == struct.pack(
        "<10f", *authored["Param"], *([0] * (10 - len(authored["Param"])))
    )
    source_pair = scene, source["task"]
    nearby = site_ref(scene, before) if before else None
    site_factory = type6_factories.get(source_pair)
    if site_factory:
        assert site_factory["authored"] == dict(Param=authored["Param"], Time=authored["Time"])
        assert site_factory["factory"]["timeSlot"] == factory["internalTime"]
        assert site_factory["immediateProducer"] == nearby["native"]
    flags = row["observation"]["stage_evidence"]
    assert flags["actual_original_queue_advance"] == "pending"
    assert bucket(route) == "normal_body_only"
    return {
        "source": source, "type": type_, "authored": authored, "native_factory": factory,
        "factory_scope": "this_site_original_factory" if site_factory else "matching_original_factory_shape",
        "route": {"eligibility": route["eligibility"],
                  "reachable_with_scene_jump": route["reachable_with_scene_jump"],
                  "trigger": "ordinary_body_or_revisit_continue_reaches_task",
                  "not_trigger": "confirmed_scene_jump_bypasses_ordinary_body"},
        "adjacent_authored_task": nearby, "next_source_reference": row["document_order_reference"],
        "possible_prior_effects": overlaps.get(source_pair, []),
        "capture_gate": {"ready": [1, 1], "held_examples": [[0, 0], [1, 0], [0, 1], [1, 2], [2, 1]],
                         "evidence_scope": "same_command_family"},
        "registration_request": {"this_site": source_pair == same_site_gxm,
                                 "type_witness": flags["slot_25_construction_and_first_gxm_registration"]},
        "phase_readback": {"scope": "controlled_cpu_field_probe",
                           "internal_time": factory["internalTime"],
                           "unit_delta_half_phase_step": [8, authored["Time"]],
                           "observed_uniform_t": [0, 0.25, 0.5, 0.75, 1]},
        "remaining": ["actual_registration_result", "renderer_draw_output", "adoption",
                      "slot_release", "actual_original_queue_advance", "device_clock_and_input_sampling"],
    }


def dynamic_use(site, ref, baseline, route, row):
    use = ref["binding"]
    assert (ref["site"], ref["status"], ref["condition"]) == (
        baseline["site"], "dynamic", baseline["condition"]
    ), ref["use_id"]
    details = {k: use[k] for k in ("candidate_key", "selector", "owner", "cue", "params",
                                   "color", "operation") if k in use}
    return {"site": site, "use_id": ref["use_id"], "use_site": ref["site"],
            "role": ref["role"], "use_class": use["use_class"], "source_condition": ref["condition"],
            "source_scope": route["scope"], "eligibility": route["eligibility"],
            "reachable_with_scene_jump": route["reachable_with_scene_jump"],
            "route_observation_category": bucket(route), "j2_entry_contexts": row["entry_contexts"],
            "evidence_boundary": "rule_and_source_condition;runtime_presence_requires_original_trace",
            "original_selectors": details}


def reader(roles, role_counts, dynamic_counts, action_group_counts, actions, inputs):
    lines = ["# OTV 原作转场与动态条件补证 r01", "",
             "[返回 28 场读本](索引.html) · [动态逐位记录](动态用点-r01.jsonl) · "
             "[30 个转场原位](动作转场原证-r01.json) · [固定回执](动态原证回执-r01.json)", "",
             "沿用 r03 已审原位和既有读本。本页给出已见的原状态、其反例以及证据停点，"
             "逐位记录继续用场、Task、字节和原用点关联。", "",
             "## 30 处动作转场", "",
             "30 处都在原普通正文段，原控制台账的场头 Jump 不访问这些位置。"
             "初见走正文或重访确认继续，实际推进到相应任务后才会进入转场判断。", "",
             "| 类型 | Time | Param | 原位置 | 证据 |",
             "| --- | ---: | --- | ---: | --- |"]
    for (kind, time, params), count in sorted(action_group_counts.items()):
        lines.append(f"| {kind} {TYPE_NAMES[kind]} | {time} | `{params}` | {count} | 原工厂同字段组合 |")
    lines.extend(["", "原双面状态为 [1,1] 才进入采纳路径。[0,0]、[1,0]、[0,1]、[1,2]、"
                  "[2,1] 的受控同族样本保持舞台。受控原 CPU 读取到分段进度，"
                  "着色输入的 0、0.25、0.5、0.75、1 是探针提供状态后得到的各点输出。"
                  "实际注册返回、采纳、上屏、退槽和放行仍各需现场证据。", "",
                  "11 个 Type6 都有精确原工厂对照。其中 M08_01 Task3170 用原捕获 producer 取得 [1,1]，"
                  "再到原 GXM 注册请求，当前同址动态证据止在服务返回前。类1和2沿用同型代表原样本。"
                  "Type1 的本批 Param 第一项为3，代表着色讲解中另有 mode0 的理想对照，"
                  "两者不能共用最终画面。Type2 本批参数 [0,128] 与代表采样 [0,200] 各留来源。", "",
                  "| 原位 | 同源条件 | 原相邻任务 |",
                  "| --- | --- | --- |"])
    for row in actions:
        s = row["source"]
        prior = row["adjacent_authored_task"]
        anchor = f"{s['scene']} {s['task']}@{s['start']}"
        special = " · 本址原双面和注册请求" if row["registration_request"]["this_site"] else ""
        lines.append(f"| [{anchor}]({s['reader']}) | Type{row['type']}{special} "
                     f"| {prior['task']} {prior['native']} |")
    lines.extend(["", "## 原输入历史", "",
                  "以下来自同版另一处 Type8。自然结束为第8次，原第4次对照均已采纳。"
                  "输入时机能改变完成条件，次数只覆盖该 Type8 原位。", "",
                  "| 给入原输入 reducer 的记录 | 放行更新 |",
                  "| --- | ---: |"])
    for row in inputs:
        history = " → ".join(
            f"更新{x['component_update']} {x['mode']} 掩码{x['mask']} 许可{x['allowed']} 状态{x['flag']}"
            for x in row["phase_history"]) or "自然推进"
        lines.append(f"| {history} | {row['release_observed_update']} |")
    lines.extend(["", "完整复验采集须留原场标签、本次选项、两个 ready 值、"
                  "R 的保持与松开、SELECT 的独立边沿与许可、采纳前后旧/新面、"
                  "当时效果、下一个原任务以及同步画音。当前三型的输入响应只记录同族原证和待测条件。", "",
                  "## 23,012 个动态用点", "",
                  f"原控制投影为正常正文专有 {dynamic_counts['normal_body_only']:,}、"
                  f"另有跳场路径可达标记 {dynamic_counts['also_indexed_for_scene_jump']:,}、"
                  f"按独立入口比较的 J2 限定尾段 {dynamic_counts['J2_tail_with_distinct_entries']:,}、"
                  f"固定路线台账未到达 {dynamic_counts['not_reached_in_fixed_route_ledger']:,}。"
                  "这些数是候选曝露位置，触发还要核该行字形、持有者、按键和状态。", "",
                  "| 角色 | 数量 | 触发或采用条件 | 未触发或保持条件 | 证据范围 |",
                  "| --- | ---: | --- | --- | --- |"])
    for role, count in sorted(role_counts.items(), key=lambda pair: (-pair[1], pair[0])):
        rule = roles[role]
        lines.append(f"| {rule['title']} | {count:,} | {rule['trigger']} | {rule['negative']} | {rule['evidence']} |")
    lines.extend(["", "## 原作正文取证环境", "",
                  "现有隔离运行到达本篇选择后退出，另一图形后端在标题前退出。"
                  "公开兼容工单标为 Playable，公开正文记录的 v0.1 build1316 试验报告绿屏，"
                  "评论未给出可复用的成功配置。 [Vita3K PCSG00299 兼容工单](" + COMPATIBILITY + ")", "",
                  "同版零售 PSV 的自然存点和同步画音能核对视觉、听感及输入。"
                  "如另有可复现的同版正常正文模拟环境，可先取得每类真实 GXM 注册返回、"
                  "两面绑定、采纳与队列放行日志，同时留录像。模拟器画音只在本配置范围内结论。"
                  "单独的原 CPU、着色数学样本和 KiriKiri Type5 目标回执仍保持各自证据作用。", ""])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    write = parser.parse_args().write
    assert digest(HERE / "回执.json") == R03_RECEIPT
    frozen = unpack(HERE / "回执.json")
    roles = unpack(ROLES)
    routes = {(r["scene"], r["byte_start"]): r for r in jsonl(ROUTE)}
    rules = unpack(RULES)
    factory_shapes = compiled_shapes(rules)
    inputs = input_observations(rules)
    phase = unpack(PHASES)
    assert all(len(phase["cases"][kind]["field_probe"]["observations"]) == 5 for kind in ("1", "2", "6"))
    type6 = unpack(TYPE6)
    exact6 = {(r["scene"], r["task"]): r for r in type6["allElevenType6Factories"]}
    witness6 = type6["representativeM08RegistrationBoundary"]
    assert witness6["fixture"]["readyFromOriginalProducer"] == [1, 1] and type6["noOriginalGraphicsReturn"]
    same_site_gxm = witness6["scene"], witness6["transitionTask"]
    overlaps = {(r["scene"], r["task"]): r["possible_starts"] for r in unpack(OVERLAPS)["possible_candidates"]}
    actions, uses = [], []
    role_counts, dynamic_counts, dynamic_by_class, action_group_counts = Counter(), Counter(), Counter(), Counter()
    for scene_index in jsonl(OTV / "逐场索引.jsonl"):
        scene = scene_index["scene"]
        r03_path = f"场景/{scene}.json"
        assert digest(HERE / r03_path) == frozen["outputs_sha256"][r03_path]
        assert digest(OTV / scene_index["path"]) == scene_index["sha256"]
        data = unpack(HERE / r03_path)["records"]
        original = unpack(OTV / scene_index["path"])
        before = None
        for row, call in zip(data, original["calls"], strict=True):
            site = site_ref(scene, call)
            start = site["start"]
            assert row["site"]["byte"][0] == start and row["site"]["sha256"] == site["sha256"]
            is_action = call["operation"]["native"] == "InOut_Act"
            dynamic = {u["use_id"]: u for u in row["uses"] if u["asset_key"] is None}
            if not dynamic and not is_action:
                before = call
                continue
            route = routes[scene, start]
            assert route["task"] == site["task"] and route["source_sha256"] == original["source_manifest"]["sha256"]
            for ref in call["resources"]:
                if ref["asset_key"] is not None:
                    continue
                use = dynamic_use(site, ref, dynamic.pop(ref["use_id"]), route, row)
                role_counts[use["role"]] += 1
                dynamic_counts[use["route_observation_category"]] += 1
                dynamic_by_class[use["use_class"]] += 1
                uses.append(use)
            assert not dynamic, (scene, start)
            args = call["parameters"]["values"]
            if is_action and args["Type"] in TYPE_NAMES:
                actions.append(action_evidence(scene, before, call, row, route, factory_shapes, exact6,
                                               same_site_gxm, overlaps))
                action_group_counts[args["Type"], args["Time"], compact(args["Param"])] += 1
            before = call
    assert len({x["use_id"] for x in uses}) == len(uses) == 23012
    assert set(role_counts) == set(roles)
    assert dynamic_by_class == {"candidate": 19342, "related_state": 32,
                                "runtime_control": 3392, "runtime_generated": 246}
    assert dynamic_counts == {"normal_body_only": 22922, "also_indexed_for_scene_jump": 59,
                              "not_reached_in_fixed_route_ledger": 26, "J2_tail_with_distinct_entries": 5}
    assert Counter(x["type"] for x in actions) == {1: 6, 2: 13, 6: 11}
    assert { (x["source"]["scene"], x["source"]["task"]) for x in actions if x["type"] == 6 } == exact6.keys()
    assert sum(x["registration_request"]["this_site"] for x in actions) == 1
    role_refs = {PROOF / rel for rule in roles.values() for rel in rule["refs"]}
    definitions = {**roles}
    for rule in definitions.values():
        rule["local_evidence"] = [(PROOF / rel).as_posix() for rel in rule["refs"]]
    result = {"release": RELEASE, "baseline_r03_sha256": R03_RECEIPT,
              "evidence_ceiling": "static_routes_with_readonly_original_controlled_receipts",
              "type8_input_controls": inputs, "dynamic_role_definitions": definitions,
              "original_registration_same_site": list(same_site_gxm),
              "actions": actions}
    outputs = {
        "动作转场原证-r01.json": emit("动作转场原证-r01.json", compact(result) + "\n", write),
        "动态用点-r01.jsonl": emit("动态用点-r01.jsonl", "".join(compact(use) + "\n" for use in uses), write),
        "动态原证-r01.md": emit("动态原证-r01.md", reader(roles, role_counts, dynamic_counts,
                                                        action_group_counts, actions, inputs), write),
    }
    evidence_paths = {ROLES, ROUTE, RULES, PHASES, TYPE6, OVERLAPS, LOCAL_BOOT, *role_refs}
    receipt = {"release": RELEASE, "input_r03_receipt_sha256": R03_RECEIPT, "outputs_sha256": outputs,
               "evidence_sha256": {str(path): digest(path) for path in sorted(evidence_paths)},
               "dynamic_roles": role_counts, "route_counts": dynamic_counts, "classes": dynamic_by_class,
               "actions": Counter(x["type"] for x in actions), "exact_in_scope_registration_witnesses": 1,
               "observed_terminal_transitions_this_scope": 0,
               "public_compatibility_report": COMPATIBILITY, "local_original_installation_retried": False}
    checksum = emit("动态原证回执-r01.json", compact(receipt) + "\n", write)
    print(compact({"release": RELEASE, "receipt_sha256": checksum, "actions": len(actions),
                   "action_shapes": len(action_group_counts), "dynamic_uses": len(uses),
                   "dynamic_roles": len(role_counts), "route_counts": dynamic_counts}))


if __name__ == "__main__":
    main()
