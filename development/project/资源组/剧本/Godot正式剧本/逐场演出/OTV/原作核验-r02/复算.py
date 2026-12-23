"""Cross-check and render OTV evidence against the fixed r01 inputs."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re

from 原语义 import REFERENCES, observation_at, target_index

HERE = Path(__file__).resolve().parent
OTV = HERE.parent
REPO = next(path for path in OTV.parents if (path / "AGENTS.md").is_file())
PREVIOUS = OTV / "原作核验-r01"
RELEASE = "OTV-original-audit-r02"
OLD_RECEIPT_SHA = "8d5db1988f5decfe8608023ca8a2b84f7ba34cb8172530f988d48e633735e38e"


def data(path):
    return json.loads(path.read_text(encoding="utf-8"))


def rows(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def compact(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def path_of(reference):
    return REPO / REFERENCES[reference]


def output(name, text, write):
    path = HERE / name
    encoded = text.encode("utf-8")
    if write and not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(encoded)
    else:
        assert path.read_bytes() == encoded, ("frozen output differs", name)
    return sha256(encoded).hexdigest()


def validate_published_inputs():
    assert digest(PREVIOUS / "回执.json") == OLD_RECEIPT_SHA
    previous = data(PREVIOUS / "回执.json")
    for name, expected in previous["outputs"].items():
        assert digest(PREVIOUS / name) == expected, name
    for name, expected in previous["inputs"].items():
        assert digest(REPO / name) == expected, name
    sites = rows(PREVIOUS / "原位核验.jsonl")
    index = {(entry["scene"], entry["byte"][0]): entry for entry in sites}
    assert len(index) == len(sites) == previous["summary"]["checked"]["root_coordinates"]
    return previous, index


def raw_task(raw, task, offset):
    assert re.match(rb"[ \t]*\[" + re.escape(task.encode("ascii")) + rb"\][ \t]*\r?\n",
                    raw[offset:]), (task, offset)
    return {"scene": "S01_14J2", "task": task, "offset": offset,
            "line": raw.count(b"\n", 0, offset) + 1}


def seam_contexts(scene, raw, native_prompt, targets):
    assert native_prompt["read_index"] == 106 and native_prompt["byte_start"] == 1440
    prompt = raw_task(raw, "Task100", 1440)
    normal_start = raw_task(raw, "Task180", 3317)
    revisit_start = raw_task(raw, "Task110", 1990)
    last_body = raw_task(raw, "Task940", 16960)
    before = scene["original_control_links"]
    gate = before["gate"]["otv"]
    assert gate["task"] == "Task2280" and gate["start"] == 47125
    assert gate["attributes"]["FlagName"] == "asu_pts"
    assert gate["attributes"]["Operator"] == "<" and gate["attributes"]["Param"] == "4"
    positives = before["gate"]["positive_and_negative_original_flow"]
    assert [(x["source_score"], x["original_result"]) for x in positives] == [
        (3, "S01_14J2"), (4, "S01_14J1")
    ]
    donor = before["j2_body_fence"]
    assert donor["last_ot_visible_dispatch"]["fence"] == 6644
    assert donor["takeover"]["first_otv_task"]["start"] == 17142
    assert native_prompt["labels"] == {"NextTag": "NoJump", "UnreadTag": "UNJump",
                                       "JumpNextTag": "Jump"}
    assert [native_prompt["bound_targets"][tag]["task"] for tag in native_prompt["labels"]] == [
        "Task110", "Task180", "Task980",
    ]
    source_branch = {"scene": "S01_14I", "task": "Task2280", "offset": 47125,
                     "flag": "asu_pts", "relation": "signed_lt", "threshold": 4,
                     "sample_outcomes": {"3": "S01_14J2", "4": "S01_14J1"}}
    approach = {"original_prior_gate": source_branch, "read_index": native_prompt["read_index"],
                "prompt_site": prompt}
    raw_tag = [targets[anchor] for anchor in (17142, 17565)]
    after = {"source": "OTV", "scene": "M01_01", "task": "Task100", "offset": 1397}
    common = {"original_exit_site": targets[18919], "after_successful_load": after}
    return [
        {"id": "PSV_UNJump", "evidence_grade": "native_static_and_same_command_samples", **approach,
         "selection": "unread_or_config_off_or_prompt_unavailable", "branch_site": normal_start,
         "normal_body_completion": last_body, "first_admitted_site": raw_tag[0], **common,
         "evidence": ["revisit", "revisit_sites", "handoff"],
         "note_zh": "原 PSV 由 S01_14I Task2280 检查 asu_pts＜4，受控分数 3 入 J2、4 入 J1。"
                    "J2 的 Task100 明写未读标签 UNJump。初见、禁用或提示不可用时走 Task180@3317，"
                    "沿原正文到 Task940，完成后进入限定的 Task950。"},
        {"id": "PSV_NoJump", "evidence_grade": "native_static_and_same_command_samples", **approach,
         "selection": "read_equals_one_and_enabled_prompt_confirm_continue", "branch_site": revisit_start,
         "normal_body_completion": last_body, "first_admitted_site": raw_tag[0], **common,
         "evidence": ["revisit", "revisit_sites", "handoff"],
         "note_zh": "原 PSV 已读字节恰为 1，设置及提示可用时，确认默认继续走 "
                    "NoJump Task110@1990，沿原正文完成后进入 Task950。"},
        {"id": "PSV_Jump", "evidence_grade": "native_static_and_same_command_samples", **approach,
         "selection": "read_equals_one_and_enabled_prompt_confirm_skip",
         "branch_site": raw_tag[1], "first_admitted_site": raw_tag[1],
         "bypassed_admitted_tasks": ["Task950", "Task960", "Task970"], **common,
         "evidence": ["revisit", "revisit_sites", "handoff"],
         "note_zh": "原 PSV 重访选择跳过再确认，直接进 Jump Task980@17565。"
                    "该路径绕过关窗、眼幕和本次 SE600 的提交。Task1050 成功加载仍到 M01_01。"},
        {"id": "OT_same_epoch_bridge", "evidence_grade": "cross_source_candidate",
         "prior_gate": {"source": "OT", "scene": "s01_14i.sob", "offset": 144, "relation": "signed_lt",
                        "threshold": 4, "same_epoch": True, "required_result": "J2"},
         "fence": {"source": "OT", "scene": "s01_14j2.sob", "offset": 6644,
                   "requires": ["normal_visible_completion", "pending_input_clear", "before_native_terminal",
                                "old_owners_retired", "producer_and_receiver_receipts",
                                "fresh_token_and_same_generation"]},
         "reject_or_hold": before["handoff_protocol"]["reject_or_hold"],
         "first_admitted_site": raw_tag[0], **common, "evidence": ["j2_bridge"],
         "note_zh": "OT 重制接棒候选以 OT +144 的同世代分数门和实际 J2 目标为起点。"
                    "在 OT J2 原正文正常完成、无待输入、仍处 6644 栅栏且尚未进入原退场时，"
                    "核前一所有者退休、单次令牌和双方回执，再验证接入 Task950。"
                    "分数 4 的 J1、跨世代或挂起正文等条件拒绝或等待。该候选组合仍待专项验证。"},
    ]


def scene_records(entry, scene, previous_sites, read_sites):
    name = entry["scene"]
    original = (REPO / scene["original_scene_reference"]["source_path"]).read_bytes()
    assert sha256(original).hexdigest() == scene["source_manifest"]["sha256"]
    targets = {call["coordinate"]["start"]: target_index(name, call) for call in scene["calls"]}
    variants = []
    if name == "S01_14J2":
        variants = seam_contexts(scene, original, read_sites[(name, "Task100")], targets)
    records = []
    for call in scene["calls"]:
        native = call["operation"]["native"]
        coord = call["coordinate"]
        left, right = coord["start"], coord["end"]
        task = coord["task"]
        prev = previous_sites.pop((name, left))
        assert (prev["byte"], prev["task"], prev["source_line"], prev["site"], prev["sha256"]) == (
            [left, right], task, coord["line"], coord["site"], sha256(original[left:right]).hexdigest()
        ), (name, task)
        assert prev["use_ids"] == [r["use_id"] for r in call["resources"]], (name, task)
        read_site = read_sites.get((name, task)) if native == "SceneJumpDialog" else None
        if read_site:
            assert read_site["byte_start"] == left and read_site["source_sha256"] == scene["source_manifest"]["sha256"]
        state = observation_at(name, call, targets, read_site)
        if variants and task in {"Task970", "Task990", "Task1050"}:
            handoff = {
                "Task970": "NoJump／UNJump 正常完成后会执行此处。原 Jump 路径绕过本次播放请求。",
                "Task990": "此处淡退原 BGM；经 Task970 启动的 SE600 有独立持有者。",
                "Task1050": "同版受控成功换场保留 SE600 槽6对象和令牌，未另播或定位。"
                            "播放中和自然结束样本的身份一致，实机需测仍可听多久。"
                            "受控空栈失败会清令牌及停止槽。",
            }[task]
            state["note_zh"] += handoff
            state["evidence"].append("handoff")
            if task == "Task1050":
                state["controlled_handoff"] = {
                    "source_task": "Task970", "cue": 600, "slot": 6,
                    "successful_native_load_retains": ["player", "token", "cue"],
                    "sample_states_with_same_identity": ["active", "natural_end"],
                    "successful_native_load_no_calls": ["replay", "seek"],
                    "empty_stack_load_failure": ["stop", "clear_token"],
                }
        line_ref = call["line_ref"]
        body = None
        if line_ref is not None:
            assert prev["body_anchor_hash"] == line_ref["jp_sha256"]
            body = {key: line_ref[key] for key in ("seq", "jp_sha256", "cn_sha256", "match")}
        else:
            assert prev["body_anchor_hash"] is None
        resource_refs = [{"use_id": r["use_id"], "site": r["site"], "asset_key": r["asset_key"],
                          "use_class": r["binding"]["use_class"], "condition": r["condition"]}
                         for r in call["resources"]]
        if call["next"]["file_order_in_scope"] is not None:
            successor = targets[call["next"]["file_order_in_scope"]["offset"]]
        else:
            successor = None
        records.append({
            "site": {"byte": prev["byte"], "task": task, "line": coord["line"], "original_site": coord["site"],
                     "sha256": coord["sha256"], "native": native, "parent": coord["parent"]},
            "observation": state, "body_reference": body,
            "source_wait_fields": prev["source_wait_fields"], "uses": resource_refs,
            "document_order_reference": successor,
            "entry_contexts": [c["id"] for c in variants
                               if c["first_admitted_site"]["offset"] <= left],
        })
    return {"release": RELEASE, "source": "OTV", "scene": name,
            "scope": entry["use_policy"], "source_sha256": scene["source_manifest"]["sha256"],
            "entry_contexts": variants, "records": records}


def render(scene):
    name = scene["scene"]
    lines = [f"# OTV {name} 原演出核对导演稿", "",
             f"[同源原位数据]({name}.json) · [原正文锚与冻结场表](../../场景/{name}.md)", "",
             "逐行沿用原 CP932 字节和原任务。正文锚回查已通过对位的同场中文表。"
             "原位相邻用于复查，实际推进看该行的原机制和当前输入。"]
    if scene["entry_contexts"]:
        lines.extend(["", "## 进入此段的条件"])
        for entry in scene["entry_contexts"]:
            lines.extend(["", f"- **{entry['id']}** {entry['note_zh']}"])
    lines.extend(["", "## 逐位观察", "",
                  "| Task 与字节起点 | 正文锚 | 原演出、输入和等待 | 带原键的用点 |",
                  "| --- | ---: | --- | --- |"])
    evidence = set()
    for row in scene["records"]:
        site = row["site"]
        state = row["observation"]
        evidence.update(state["evidence"])
        body = row["body_reference"]
        ref = body["seq"] if body else "—"
        unique_keys = {r["asset_key"]: None for r in row["uses"] if r["asset_key"] is not None}
        keys = "、".join(f"`{k}`" for k in unique_keys) or "—"
        note = state["note_zh"].replace("|", r"\|").replace("\n", " ")
        lines.append(f"| {site['task']}@{site['byte'][0]} · {site['native']} | {ref} | {note} | {keys} |")
    for entry in scene["entry_contexts"]:
        evidence.update(entry["evidence"])
    lines.extend(["", "## 原作证据", ""])
    for key in sorted(evidence):
        lines.append(f"- [{key}](<{path_of(key).as_posix()}>)")
    return "\n".join(lines) + "\n"


def verify_changed_boundaries(scenes):
    def at(name, anchor):
        return next(r for r in scenes[name]["records"] if r["site"]["byte"][0] == anchor)

    prompt = at("M01_01", 1397)["observation"]
    assert prompt["required_read_byte"] == 1 and prompt["read_bank_index"] >= 0
    assert prompt["paths"]["UnreadTag"] == prompt["paths"]["NextTag"]
    assert prompt["paths"]["UnreadTag"]["offset"] == 1751
    assert prompt["paths"]["JumpNextTag"]["offset"] == 14169
    transition = data(path_of("ready_trace"))
    assert [x["input"] for x in transition["gates"]] == [[0, 0], [0, 1], [1, 0], [1, 2]]
    assert all(x["rows"] == transition["before"] and x["setup"] == 0 for x in transition["gates"])
    assert transition["setupEvents"] and transition["after"] == [transition["after"][0]]
    assert transition["after"][0]["id"] == 910 and transition["progress"][-1]["advanced"] is True
    assert transition["progress"][-1]["component"] == 60
    gate = at("M01_01", 2871)["observation"]
    assert gate["ready_bytes_equal"] == [1, 1] and gate["original_successor"]["offset"] == 2954
    assert gate["controlled_sample"]["first_advance_update"] == transition["progress"][-1]["component"]
    particle = at("M06_03", 72156)["observation"]
    sample = particle["active_zero_fade_sample"]
    assert (particle["effect_slot"], particle["source_fade"]) == (52, 0)
    assert sample["first_task_check"] == "hold" and sample["manager_updates_from_first_check"] == 1
    proof = data(path_of("effect_trace"))
    assert sample["sample_successor"]["task"] == proof["native"]["effect52_next"]
    assert at("M06_03", 72238)["site"]["task"] == sample["sample_successor"]["task"]
    first_voice = at("M01_01", 3044)["observation"]
    assert first_voice["cue"] == 16862 and first_voice["key_wait"] == 1
    assert first_voice["confirm_edges"]["held_after_reveal"] == "no_new_edge"
    first_music = at("M01_01", 3216)["observation"]["audio"]
    assert first_music["play_cue"] == 13 and first_music["original_physical_slots"] == [4, 5]
    next_voice = at("M01_01", 3316)["observation"]
    assert next_voice["cue"] is None and not next_voice["auto"]["prior_voice_blocks_if_omitted"]
    j2 = scenes["S01_14J2"]["entry_contexts"]
    assert [item["first_admitted_site"]["offset"] for item in j2] == [17142, 17142, 17565, 17142]
    assert at("S01_14J2", 17384)["entry_contexts"] == ["PSV_UNJump", "PSV_NoJump", "OT_same_epoch_bridge"]
    assert at("S01_14J2", 18919)["observation"]["controlled_handoff"]["slot"] == 6
    return ["double_ready_gate_and_advance", "active_particle_close_and_successor", "revisit_three_labels",
            "voice_edge_and_holder", "j2_four_source_contexts"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Create fixed outputs")
    args = parser.parse_args()
    previous, previous_sites = validate_published_inputs()
    read_sites = {(r["scene"], r["task"]): r for r in data(path_of("revisit_sites"))["dialog_sites"]}
    scenes = {}
    kinds = Counter()
    for entry in rows(OTV / "逐场索引.jsonl"):
        source_path = OTV / entry["path"]
        assert digest(source_path) == entry["sha256"], entry["scene"]
        scene = scene_records(entry, data(source_path), previous_sites, read_sites)
        scenes[entry["scene"]] = scene
        kinds.update(r["observation"]["family"] for r in scene["records"]
                     if r["observation"]["level"] != "original_static")
    assert not previous_sites
    assert sum(len(s["records"]) for s in scenes.values()) == 7248
    assert sum(r["body_reference"] is not None for s in scenes.values() for r in s["records"]) == 4323
    assert sum(len(r["uses"]) for s in scenes.values() for r in s["records"]) == 35407
    expected_families = {"scene_revisit_prompt": 27, "scene_revisit_close": 28, "two_capture_faces": 92,
                         "effect_holder_end": 16, "message_input_and_voice": 4323,
                         "independent_audio_holders": 447, "prepare_staged_visual": 92,
                         "movie_holder": 2, "scene_change": 27}
    assert kinds == expected_families, kinds
    cases = verify_changed_boundaries(scenes)
    artifacts = {}
    for name, scene in scenes.items():
        artifacts[f"场景/{name}.json"] = output(f"场景/{name}.json", compact(scene) + "\n", args.write)
        artifacts[f"场景/{name}.md"] = output(f"场景/{name}.md", render(scene), args.write)
    evidence = {key: digest(path_of(key)) for key in REFERENCES}
    receipt = {
        "release": RELEASE, "r01_receipt_sha256": OLD_RECEIPT_SHA,
        "r01_verified_counts": previous["summary"]["checked"], "r01_media": previous["media"],
        "scenes": len(scenes), "observations_by_family": kinds, "tested_evidence_boundaries": cases,
        "inputs_sha256": evidence, "outputs_sha256": artifacts,
        "tools_sha256": {name: digest(HERE / name) for name in ("原语义.py", "复算.py")},
        "actual_retail_coverage": "pending", "final_asset_coverage": "separate_checkout",
    }
    receipt_hash = output("回执.json", compact(receipt) + "\n", args.write)
    print(compact({"release": RELEASE, "receipt_sha256": receipt_hash, "scenes": len(scenes),
                   "annotated_families": kinds, "checked_cases": cases}))


if __name__ == "__main__":
    main()
