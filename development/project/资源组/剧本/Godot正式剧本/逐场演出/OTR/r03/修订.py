"""将已确认的 OTR r02 独审差量复算为 r03 原位及导演页。"""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
R02 = HERE.parent / "r02"
sys.path.insert(0, str(R02))
from 构建 import BASE, RESOURCES, ROOT, SOURCE_TOB, evidence_path, file_sha, lines, md, rows, sha, stable

RELEASE = "FIVE-SEM-20261128/otr-groundwork-r03"
R02_PIN = "be9b25578741223636e887304703a3561c77dff28a4770f6fcbad5e167001a48"
REF_24 = RESOURCES / "剧本/Godot正式剧本/原作演出/OTV和OTR和NP/R终章宿主终点.jsonl"
FORMAL_REVIEW = ROOT / "工程记录/2026-11-28_对于OTR亚衣线地基逐位语义与导演稿r02的独立审查.md"
SR_REPLAY = evidence_path("source-title-r01").with_name("replay.json")
R_VIEWPORT = evidence_path("source-media-r01").with_name("review-evidence.json")


def preview(rule, record, initial, summary):
    i = record["parameters"]["wire_record"][4]
    assert (i["kind"], i["bank_index"], i["element_index"]) == ("array_ref", 720, 0)
    assert initial["consumer"] == record["coordinate"]["start"]
    assert initial["write"]["G720"] == 3
    assert summary["coordinate"] == record["coordinate"] and summary["cn"] is None
    return {
        "rule": "preview_modal",
        "evidence": "preview-source-r02",
        "mouse_representative_evidence": "source-06a-revisit-r02",
        "lookup_selector": rule["selector"],
        "ordinary_modal_preparation": {"ctx+4BC": 1, "original_fast_path_can_bypass_write": True},
        "entry_assignment": {
            "source_operand_1_based": 5, "source": {"bank": 0, "index": 720, "element": 0},
            "destination": rule["result_flag"], "observed_original_initializer": 3,
            "initializer_coordinate": initial["coordinate"],
        },
        "device_mailbox_events": {
            "address": "530EB8+1C4", "idle": -1, "yes": 0, "no": 1,
            "clear_after_consumption": -1, "mouse_acceptance": "new_press_and_release_inside",
        },
        "source_state_after_modal_input": {
            "yes": {"G716": "retain_modal_entry_value",
                    "modal_mode": {"selector_at_least_0": "clear", "selector_-1": "retain"}},
            "no": {"G716": "write_0", "modal_mode": "clear"},
        },
        "successful_continuation": {
            "original_next_test": rule["result_branch"],
            "if_G716_nonzero": rule["may_skip"]["source"],
            "if_G716_zero": rule["may_continue"]["source"],
        },
        "stop_before_acceptance": {"pending_event": -1,
                                   "window_pump_abort": {"next_source_record": None}},
        "revisit_summary": {
            "source_parameter_1_based": 7, "original_wire_sha256": summary["raw_text_sha256"],
            "cn_status": summary["translation_status"],
        },
        "zh": "打开原回访预览时，先把第五实参 G720 写入 G716，本场原场头给 G720 写 3。"
              "有效释放 YES 的设备事件为 0，保留 G716；NO 事件为 1，清 G716 与模式。"
              f"原 @{rule['result_branch']} 另判 G716 非零走跳转支，零值回本场；停泵无正文续位。"
              "该条回访简介沿原字串，中文待精确对位。",
    }


def choice(rule, mapped):
    assert [r["row_0_based"] for r in mapped] == [0, 1]
    assert all(r["translation_status"] == "pinned_existing_cn" for r in mapped)
    assert [r["cn"] for r in mapped] == ["沉默", "拒绝"]
    return {
        **rule,
        "row_text": [
            {"row": r["row_0_based"], "zh": r["cn"], "original_text": r["original_text"],
             "original_wire_sha256": r["raw_text_sha256"]}
            for r in mapped
        ],
        "zh": "显示原两项「沉默」「拒绝」。后面的原选择等待接纳第 0 行时写 G752=0，接纳第 1 行写 1。"
              "两组原图依赖可从准入差额表追溯。",
    }


def chapter_title(record, title):
    i = record["parameters"]["wire_record"][0]
    raw = bytes.fromhex(i["data_hex"])
    text, terminator, padding = raw.partition(b"\0")
    assert terminator and padding.strip(b"\0") == b""
    assert sha(raw) == title["raw_text_sha256"]
    assert text.decode("cp932") == title["original_text"] == i["text"]
    return {
        "rule": "stage_original_chapter_title",
        "evidence": "text verified by original CP932 record and fixed manuscript title table",
        "chapter_title_cn": title["cn"], "chapter_title_cn_origin": title["cn_origin"],
        "title_cp932_bytes": len(text), "encoded_string_bytes_with_terminator": len(raw),
        "original_wire_sha256": title["raw_text_sha256"],
        "original_state_field": "ctx+64A8", "display_consumer": "original_revisit_ui_on_its_condition",
        "zh": f"登记本场章题「{title['cn']}」，原 CP932 字串 {len(text)} 字节。回访界面按原条件显示。",
    }


def credits(rule, original_cases):
    assert rule["parent_normal_resume"] == 24833 and rule["next_after_parent_expression"] == 24928
    return {
        "rule": "sr05_child_credits",
        "evidence": "source-media-r01",
        "title_state_evidence": "source-title-r01",
        "effects_in_order": rule["effects_in_order"],
        "child": rule["child"], "selector_G751": rule["selector_G751"],
        "child_completion": {
            "original_field": "G0[10]+20",
            "natural_end": {"sob": "sr_05.sob", "pc": 7024, "write": 1},
            "skipped": {"keep_previous": True, "tested_ret": 7572},
        },
        "cancel_epilogue": {"stop_music_fade_ms": 1100, "fade_to_black_ms": 1200,
                            "active_transition_uses_snapshot": True},
        "parent_after_child_successful_return": {
            "resume_inline_TOB": 24833, "resume_scene_TOB": 24928,
            "independent_flag_write": {"G712": 1},
        },
        "original_case_references": original_cases,
        "zh": "先停语音槽 6，再由子模块 SR_05 播亚衣片尾。"
              "自然播完在子 @7024 写片尾字 G0[10]+20=1，取消则保留原值；取消收束含 1100 毫秒停曲与 1200 毫秒淡黑。"
              "子模块正常返回后恢复父内嵌 @24833，再到父 @24928 独立写 G712=1。",
    }


def verified_credit_cases():
    release = json.loads(SR_REPLAY.read_bytes())
    finger = release["ending"]["service_normal_completion_write"]
    assert finger == {"slot": 10, "byte_offset": 20, "body_offset": 7024, "value": 1}
    cases = {}
    for row in release["joined_parent_boundaries"]:
        service = row["controlled_child_return_boundary"]
        assert service["value"] == 0
        parent = row["parent_original_path"][0]
        assert (parent["scene"], parent["pc"], parent["return_offset"]) == ("s03c_19a", 24928, 24980)
        cases[row["sample"]] = {"child_cancelled": row["cancelled"], "child_seen_after_return": service["seen"]}
    assert cases == {
        "member_eof": {"child_cancelled": False, "child_seen_after_return": 1},
        "first_pulse_1500": {"child_cancelled": True, "child_seen_after_return": 0},
        "first_pulse_3150_flag1_cfg0": {"child_cancelled": True, "child_seen_after_return": 1},
    }
    cut = json.loads(R_VIEWPORT.read_bytes())["SR05_cancel_preserves_seen"]
    vals = [e["args"] for e in cut["events"] if isinstance(e.get("args"), list)]
    assert [0, 0, 1100, 0] in vals
    assert any(len(a) == 7 and a[4] == 1200 for a in vals)
    return cases


def original_24(doc):
    file = SOURCE_TOB / "s03_24.tob"
    data = file.read_bytes()
    assert sha(data) == doc["source_manifest"]["sha256"]
    ending = next(r for r in rows(REF_24) if r["scene"] == doc["scene"])["exit"]["args"]
    assert ending["source_gate"]["global"] == 734
    assert ending["return_contract"] == "restore_native_frame_or_return_zero_if_empty"
    known = [
        ending["source_gate"]["entry_gate"], ending["source_gate"]["tail_gate"],
        ending["when_nonzero"]["entry_shortcut"], ending["when_nonzero"]["ret"],
        ending["when_zero"]["flag_write"], ending["when_zero"]["ret"],
    ]
    for r in known:
        assert sha(data[r["start"]:r["end"]]) == r["record_sha256"]
    assert ending["when_nonzero"]["g609_write"] is None
    assert ending["when_zero"]["flag_write"]["write_g"] == {"609": 1}
    grade = "original_terminal_boundary"
    shared = {"source": "OTR", "scene": doc["scene"], "record_type": grade,
              "scope": "existing_source_control_projection",
              "evidence": ["route-r01", "returns-r01", "returns-r02"]}
    return [
        {**shared, "coordinate": ending["when_nonzero"]["ret"], "original_source_gate": ending["source_gate"],
         "condition": "G734!=0", "original_inner_entry": 1044, "flag_write_before_return": None,
         "return_mode": ending["return_contract"],
         "zh": "G734 非零走原回想短尾，从原 @6997 返回。有合法帧则恢复该帧，空栈原返回 0。"},
        {**shared, "coordinate": ending["when_zero"]["ret"], "original_source_gate": ending["source_gate"],
         "condition": "G734==0", "flag_write_before_return": ending["when_zero"]["flag_write"],
         "return_mode": ending["return_contract"],
         "zh": "G734 为零走普通尾，先在原 @7011 写 G609=1，再由原 @7063 返回。有合法帧则恢复，空栈原返回 0。"},
    ]


def revision_page(raw, before, after, boundary):
    # Keep existing anchors and all unaffected lines exactly as fixed.
    raw = raw.replace("../路线与实录.md", "../../r02/路线与实录.md")
    for old, new in zip(before, after, strict=True):
        old_zh, new_zh = md(old["zh"]), md(new["zh"])
        assert raw.count(old_zh) == 1, old["rule"]
        raw = raw.replace(old_zh, new_zh, 1)
    if boundary:
        for edge in boundary:
            pos = edge["coordinate"]["start"]
            marker = f"- 既有边证 · `OTR:s03_24.tob` → `None`，原锚 `{pos}`。"
            assert raw.count(marker) == 1
            raw = raw.replace(marker, f"- 原返回 @{pos}。{edge['zh']}", 1)
    return raw


def build(verify):
    assert file_sha(R02 / "固定回执.json") == R02_PIN
    r02_receipt = json.loads((R02 / "固定回执.json").read_bytes())
    changes = defaultdict(dict)
    originals = {}
    patched_rules = {"preview_modal", "queue_original_choice_rows", "sr05_child_credits"}
    for r in rows(R02 / "逐位语义.jsonl"):
        modified = [s for s in r["original_rule_details"] if s["rule"] in patched_rules]
        key = r["coordinate"]["start"]
        if modified:
            one, = modified
            changes[r["scene"]][key] = one
            originals[(r["scene"], key)] = r
        if r["native"] == "op18":
            assert not modified
            changes[r["scene"]][key] = {"rule": "stage_original_chapter_title"}
            originals[(r["scene"], key)] = r
    text = list(rows(R02 / "控件文字原位.jsonl"))
    choices = [r for r in text if r["role"] == "choice_text"]
    titles = {r["scene"]: r for r in text if r["role"] == "chapter_title"}
    summaries = {r["scene"]: r for r in text if r["role"] == "revisit_summary"}
    credit_cases = verified_credit_cases()
    init = {r["scene"]: r for r in rows(R02 / "章节与结局状态.jsonl") if r["rule"] == "initialize_original_preview"}
    output = {}
    diffs = []
    scene_index = []
    boundary_rows = []
    for index in rows(R02 / "逐场索引.jsonl"):
        scene = index["scene"]
        edits = changes.get(scene, {})
        special = scene == "s03_24.tob"
        prior = index["r02_director"]
        if not edits and not special:
            scene_index.append({"source": "OTR", "scene": scene,
                                "director": "../r02/" + prior, "director_sha256": index["r02_director_sha256"]})
            continue
        data = (BASE / index["r01_source"]).read_bytes()
        assert sha(data) == index["r01_sha256"]
        doc = json.loads(data)
        toc = {r["coordinate"]["start"]: r for r in doc["calls"]}
        old, new = [], []
        for pc, original_rule in edits.items():
            previous = originals[(scene, pc)]
            action = "replace_rule"
            if original_rule["rule"] == "preview_modal":
                replacement = preview(original_rule, toc[pc], init[scene], summaries[scene])
            elif original_rule["rule"] == "queue_original_choice_rows":
                assert all(r["coordinate"] == previous["coordinate"] for r in choices)
                replacement = choice(original_rule, choices)
            elif original_rule["rule"] == "stage_original_chapter_title":
                title = titles[scene]
                assert previous["coordinate"] == title["coordinate"]
                record = toc[pc]
                original_rule = {**original_rule, "zh": record["operation"]["summary"]
                                 + f"〔{title['original_text']}〕"}
                replacement = chapter_title(record, title)
                action = "append_rule"
            else:
                replacement = credits(original_rule, credit_cases)
            old.append(original_rule)
            new.append(replacement)
            diffs.append({
                "source": "OTR", "scene": scene, "coordinate": previous["coordinate"],
                "base_record_sha256": sha(stable(previous).encode("utf-8")),
                "action": action, "affected_rule": original_rule["rule"], "original_rule_detail": replacement,
            })
        boundary = original_24(doc) if special else []
        boundary_rows.extend(boundary)
        target = f"导演稿/{scene}.md"
        before = (R02 / prior).read_bytes()
        assert sha(before) == r02_receipt["outputs_sha256"][prior]
        output[target] = revision_page(before.decode("utf-8"), old, new, boundary)
        scene_index.append({"source": "OTR", "scene": scene, "director": target,
                            "director_sha256": sha(output[target].encode("utf-8"))})
    assert Counter(r["affected_rule"] for r in diffs) == {
        "preview_modal": 31, "queue_original_choice_rows": 1, "sr05_child_credits": 1,
        "stage_original_chapter_title": 31}
    assert len(output) == 33 and len(scene_index) == 62 and len(boundary_rows) == 2
    output["逐位修订.jsonl"] = lines(diffs)
    output["终局边界.jsonl"] = lines(boundary_rows)
    output["逐场索引.jsonl"] = lines(scene_index)
    evidence = ["preview-source-r02", "source-06a-revisit-r02", "choice-origin-accept-r02",
                "source-media-r01", "source-title-r01", "route-r01", "returns-r01", "returns-r02"]
    evidence_hash = {evidence_path(e).as_posix(): file_sha(evidence_path(e)) for e in evidence}
    base_files = [R02 / n for n in ("固定回执.json", "控件文字原位.jsonl", "章节与结局状态.jsonl",
                                    "逐场索引.jsonl", "逐位语义.jsonl")]
    receipt = {
        "release": RELEASE, "base_release": r02_receipt["release"],
        "counts": {"revised_original_positions": len(diffs), "revised_director_pages": 33,
                   "original_conditionals_in_boundary_index": 2, "all_director_pages": len(scene_index)},
        "inputs_sha256": {p.as_posix(): file_sha(p) for p in [*base_files, REF_24, FORMAL_REVIEW, SR_REPLAY, R_VIEWPORT]},
        "original_evidence_sha256": evidence_hash,
        "outputs_sha256": {k: sha(v.encode("utf-8")) for k, v in output.items()},
    }
    output["固定回执.json"] = stable(receipt) + "\n"
    for path, content in output.items():
        dest = HERE / path
        raw = content.encode("utf-8")
        if verify:
            assert dest.read_bytes() == raw, dest
        else:
            dest.parent.mkdir(exist_ok=True)
            with dest.open("xb") as stream:
                stream.write(raw)
    print(stable(receipt["counts"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    build(parser.parse_args().verify)
