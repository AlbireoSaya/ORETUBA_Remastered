"""从同一批 OT 原位记录生成机器语义稿和中文导演稿。默认只读复核。"""

from argparse import ArgumentParser
from collections import Counter, defaultdict
from contextlib import closing
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import runpy
import sqlite3
from urllib.parse import quote, unquote, urlsplit


HERE = Path(__file__).resolve().parent
OT = HERE.parent
FORMAL = OT.parent.parent
PROJECT = FORMAL.parents[2]
ROOT = PROJECT.parent.parent
LIBRARY = PROJECT / "资源组/游戏资源库"
FINAL_CATALOG = LIBRARY / "五源定稿候选/r01/catalog.sqlite3"
ORIGINALS = LIBRARY / "原始媒体/manifest-OT.jsonl"
ASSET_INDEX = ROOT / "工具/五源素材索引/asset-index.sqlite3"
READBOOK = FORMAL / "演出读本"
EXISTING = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
BGM = FORMAL / "原作演出/OT和OTA/OT第一章BGM勘误/原证-r01.json"
PRESENTATION = ROOT / "临时/Godot-r07-program-release-hotfix-r06"
STAGE_FILES = {
    "source": OT / "版本-r01.json",
    "startup": EXISTING / "sol-3124-ot-startup/source-movie-r01.json",
    "startup_static": EXISTING / "sol-3124-ot-startup/ORIGINAL-STARTUP-BEHAVIOR-r01.md",
    "startup_index": EXISTING / "sol-3124-ot-startup/original-startup-behavior-index-r01.json",
    "startup_op_entry": EXISTING / "sol-3124-ot-startup/source-s00-animated-entry-r01.json",
    "startup_review": EXISTING / "review-ot-original-opening-dialogue-r01/review.md",
    "opening_dialogue": EXISTING / "review-ot-original-opening-dialogue-r01/review.md",
    "opening_bgm": BGM,
    "fog": EXISTING / "sol-3153-ot-persistent-background-effects/source-effect-calls-r02.json",
    "fog_wrappers": EXISTING / "sol-3153-ot-persistent-background-effects/original-effect-wrapper-paths-r03.json",
    "fog_exchange": EXISTING / "sol-3116-ot-layer-binding/h214-r02-context-exchange/original-only-r01/SOURCE.md",
    "fog_exchange_samples": EXISTING / "sol-3116-ot-layer-binding/h214-r02-context-exchange/source-exchange-r01.json",
    "message_window": EXISTING / "sol-3146-ot-message-window-semantics/original-message-window-r01.json",
    "priority": OT / "重点演出-r01.json",
    "choice": EXISTING / "sol-3138-ot-choice-semantics/choice-semantics.json",
    "choice_review": EXISTING / "review-ot-choice-semantics-r01/review.md",
    "choice_input": EXISTING / "sol-3157-ot-choice-eligibility/original-choice-r01.json",
    "input_review": EXISTING / "review-ot-original-input-and-scene-change-r01/review-OT3147-r01.md",
    "native_scene_replace": EXISTING / "sol-3114-ot-scene-change/original-r01.json",
    "archive_line_sound": OT / "对白音效原档-r01.json",
    "native_service_boundary": HERE / "服务原位补证.json",
    "product_deployment": PRESENTATION / "deployment-receipt.json",
    "product_visual_samples": PRESENTATION / "build-16-fast/result.json",
}
OP_LABELS = {
    "dialogue.wait": "按当前正文状态等待", "portrait.pose_and_present": "换姿并提交画面",
    "portrait.place": "调整角色位置", "portrait.set_or_clear": "放入或清除原槽",
    "portrait.motion": "开始角色移动", "portrait.motion_wait": "等待本槽动作",
    "portrait.clear_group": "清退角色组", "portrait.effect": "改角色图层效果",
    "picture.prepare_from_current": "从当前画面准备待呈现组", "picture.wait": "等待画面",
    "picture.present": "提交原组图面", "picture.named_strips": "加载图名并切条转场",
    "picture.numbered_strips": "加载编号图并切条转场", "picture.staged_strips": "待呈现图切条转场",
    "background.prepare_named": "按原图名准备背景", "background.prepare_numbered": "按原编号准备背景",
    "background.prepare_color": "准备纯色图面", "picture.fade_to_black": "画面淡黑",
    "picture.fade_to_white": "画面淡白", "picture.flash": "闪画面", "picture.quake": "震动画面",
    "bgm.request": "请求音乐起曲或停止", "bgm.transition_wait": "等待音乐过渡",
    "se.one_shot_request": "向音效槽发声", "se.one_shot_stop": "停止指定音效槽",
    "se.loop_request": "启动循环音效", "se.loop_fade_in_request": "淡入循环音效",
    "se.loop_fade_out": "淡出循环音效", "se.loop_stop": "停止循环音效"
}
PARAM_LABELS = {
    "track": "曲号", "request": "请求", "fade_ms": "淡变毫秒", "loop_flag": "原循环字",
    "duration_word": "原时间字", "duration_ms": "毫秒", "path": "原路径", "rule": "原规则字",
    "slot": "槽", "slot_index": "槽", "audio_slot": "音轨槽", "group": "组",
    "group_word": "原组字", "mode": "模式", "wait_flag": "等待标志", "yield_flag": "让出标志",
    "wait_behavior_word": "原等待字", "text_wait_flag": "原正文等待字", "pending_group": "待呈现组",
    "swap_at": "换图时点", "new_picture_enters": "新图进入方向", "appearance_word": "显示字",
    "swap_flag": "换图字", "short_name": "短名", "placement": "原位置字",
    "placement_mode": "对应布局", "number": "图号", "variant": "差分", "motion_string": "动作串",
    "amplitude_x": "横幅度", "amplitude_y": "纵幅度", "segment_default_ms": "各段默认毫秒",
}
VALUE_LABELS = {
    "play": "起曲", "stop": "停曲", "start": "开始时", "end": "结束时", "center": "中央",
    "top_and_bottom": "上下缘", "keep": "沿用", "left": "靠左", "right": "靠右",
}
SITE_GRADES = {
    "selected": "已关联定稿", "original_available": "有可查原实体，定稿待回接",
    "archive_member": "原归档成员有证，定稿待回接", "pending": "身份或实体未定",
    "non_media": "原配置资料"
}


def check(condition, problem):
    if not condition:
        raise ValueError(problem)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_rows(path):
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def digest(path):
    with path.open("rb") as handle:
        return sha256_file(handle)


def sha256_file(handle):
    result = sha256()
    for block in iter(lambda: handle.read(1024 * 1024), b""):
        result.update(block)
    return result.hexdigest()


def relative(path):
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.as_posix()


def jstr(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def collect_inputs(cover, use_final):
    builder_path = OT / "生成逐场.py"
    reader_rows = READBOOK / "场景对照.jsonl"
    builder = runpy.run_path(str(builder_path))
    codec = runpy.run_path(str(builder["CODEC"]))
    rule_path = OT / "规则说明-r01.json"
    version = read_json(STAGE_FILES["source"])
    source_stages = dict(STAGE_FILES)
    source_stages.update({
        "editorial": HERE / "导演依据.json",
        "rules": rule_path,
        "reader_scenes": reader_rows,
        "sober": builder["CODEC"],
        "ot_r01_generator": builder_path,
        "asset_index": ASSET_INDEX,
        "originals": ORIGINALS,
    })
    if use_final:
        source_stages["final_catalog"] = FINAL_CATALOG
    readbook = {r["scene"]: r for r in read_rows(reader_rows) if r["source"] == "OT"}
    baselines, decoded = {}, {}
    for scene in cover:
        machine_file = f"各场/{Path(scene).stem}.json"
        baseline = OT / machine_file
        baseline_hash = digest(baseline)
        check(baseline_hash == version["fingerprints"][machine_file], f"OT r01 has changed: {scene}")
        baselines[scene] = read_json(baseline)
        source_stages[f"ot_r01:{scene}"] = baseline
        raw = builder["SOURCE"] / scene
        data = raw.read_bytes()
        check(sha256(data).hexdigest() == baselines[scene]["source_sha256"], f"Original SOB changed: {scene}")
        source_stages[f"original_sob:{scene}"] = raw
        module = codec["parse_container"](data, scene)
        instructions = codec["decode"](module)
        check(all(row["decode_status"] == "decoded" for row in instructions), f"Undecoded source instruction: {scene}")
        decoded[scene] = (module, instructions)
    input_refs = {tag: {"file": relative(path), "sha256": digest(path)} for tag, path in source_stages.items()}
    return builder, baselines, decoded, readbook, read_json(rule_path)["rules"], input_refs


def read_database(path):
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    return db


def assets_for_scene(db, scene, formal):
    lookup = {r["use_id"]: r for r in db.execute("""
        SELECT u.use_id, u.site_json, u.asset_key, u.record_json, a.entity_id,
               a.raw_sha256, a.decoded_evidence, a.presence
        FROM asset_use u LEFT JOIN asset a ON (u.source=a.source AND u.asset_key=a.asset_key)
        WHERE u.source='OT' AND u.scene=?
    """, (scene,))}
    check(len(lookup) == len(formal), f"Formal asset scope changed: {scene}")
    return lookup


def formal_match(index, original):
    check(index["asset_key"] == original.get("key")
          and json.loads(index["site_json"]) == original["site"], f"Formal index mismatch: {original['use_id']}")
    return {
        "source_entity_id": index["entity_id"], "raw_sha256": index["raw_sha256"],
        "decoded_evidence": json.loads(index["decoded_evidence"]) if index["decoded_evidence"] else None,
        "indexed_presence": index["presence"]
    }


def final_calls(db, scene, formal, indirect):
    if db is None:
        return {}, {}
    formal = {r["use_id"]: r for r in formal}
    indirect = {(r["pc"], r["asset_key"]): r for r in indirect}
    found_formal, found_indirect = {}, {}
    for indexed in db.execute("SELECT * FROM asset_call WHERE source='OT' AND scene=?", (scene,)):
        call = dict(indexed)
        use_id = call["use_id"]
        if use_id is not None:
            if use_id not in formal:
                continue
            origin = formal[use_id]
            check(json.loads(call["site_json"]) == origin["site"] and call["asset_key"] == origin.get("key"),
                  f"Final catalog original key mismatch: {scene} use {use_id}")
            check(use_id not in found_formal, f"Ambiguous final call: {scene} use {use_id}")
            found_formal[use_id] = call
        else:
            key = (call["pc"], call["asset_key"])
            if key not in indirect:
                continue
            check(key not in found_indirect, f"Ambiguous G850 final call: {scene} {key}")
            found_indirect[key] = call
        if call["canonical_id"]:
            check(call["selection_status"].startswith("selected_"), f"Non-selected call has final identity: {call['call_id']}")
            parts = db.execute("""
                SELECT p.part, o.object_id, o.relative_path, o.byte_sha256, o.format
                FROM asset_part p JOIN media_object o USING(object_id)
                WHERE p.canonical_id = ? ORDER BY p.part
            """, (call["canonical_id"],))
            call["parts"] = [dict(row) for row in parts]
            check(bool(call["parts"]), f"Selected call has no materialized final part: {call['call_id']}")
    return found_formal, found_indirect


def attach_asset(row, role, original, final, indexed=None):
    result = dict(row)
    if indexed is not None:
        result["source_identity"] = indexed
    if original is not None:
        result["original_media"] = original
    if final is not None:
        result["final_catalog"] = {
            "call_id": final["call_id"],
            "canonical_id": final["canonical_id"],
            "selection_status": final["selection_status"],
            "scope_status": final["scope_status"],
            "reason": final["reason"],
            "geometry": json.loads(final["geometry_json"]) if final["geometry_json"] else None,
            "original_ref": json.loads(final["original_ref_json"]) if final["original_ref_json"] else None,
            "parts": final.get("parts", []),
        }
    if final and final["canonical_id"]:
        state = "selected"
    elif role == "other":
        state = "non_media"
    elif original and original["status"] == "available":
        state = "original_available"
    elif row.get("state") == "confirmed_archive_member":
        state = "archive_member"
    else:
        state = "pending"
    result["binding_evidence"] = state
    return result


def original_instruction(row):
    return [
        row["codeoffset"], row["fileoffset"], row["end_codeoffset"], row["op"],
        [
            [word["raw"], [
                [rel["table"], rel["space"], rel["value"]] for rel in word["relocations"]
            ]]
            for word in row["operands"]
        ]
    ]


def source_exit(calls, original, scene):
    instructions = {row["codeoffset"]: row for row in original}
    name, edges = None, []
    for call in calls:
        if call["function"] == "H57":
            name = call
        elif call["function"] == "H1":
            check(name is not None, f"H1 lacks earlier H57: {scene} @{call['pc']}")
            literal = name["stack_top_first"][0]["literal"]
            ret = instructions[call["after_cleanup_pc"]]
            check(ret["op"] == 1, f"Unverified RET: {scene} @{ret['codeoffset']}")
            edges.append({
                "name_pc": name["pc"], "h1_pc": call["pc"], "ret_pc": ret["codeoffset"],
                "target": literal.casefold() + ".sob",
                "basis": "same_module_named_tail",
            })
            name = None
    check(bool(edges), f"No named route edge: {scene}")
    return edges


def choice_at_scene(scene, name, choice_payload, raw, exits, baselines):
    if choice_payload is None:
        return None
    check(choice_payload["source_sha256"] == raw["source_sha256"], f"Choice source hash mismatch: {scene}")
    event = next(x for x in raw["execution_controls"] if x.get("resolver") == "ot.plan_choice")
    labels = {r["row"]: r["label"] for r in event["args"]["options"]}
    raw_calls = {row["pc"]: row for row in raw["calls"]}
    check(raw_calls[choice_payload["H491"]]["function"] == "H491", f"Choice first call mismatch: {scene}")
    options = []
    for row in choice_payload["options"]:
        cases = row["traces"]
        for case in cases:
            target = case["target"].casefold() + ".sob"
            check(row["target_sha256"] == baselines[target]["source_sha256"], f"Choice target source mismatch: {scene}")
            check(any((e["target"], e["h1_pc"], e["ret_pc"]) == (target, case["H1"], case["RET"]) for e in exits),
                  f"Choice original edge mismatch: {scene} row {row['index']}")
        options.append({
            "index": row["index"], "label": labels[row["index"]], "record_pc": row["opt_record"],
            "source_option_sha256": row["option_sha256"], "native_release_code": row["H699_raw"],
            "read_record_slot": row["H501_record_slot"], "semantics": cases
        })
    return {
        "title": name, "h491_pc": choice_payload["H491"], "entry": choice_payload["entry"],
        "wrapper_pc": choice_payload["wrapper"], "nonzero_wrapper_return": choice_payload["nonzero_wrapper_return"],
        "options": options, "evidence": ["choice", "choice_review", "choice_input"]
    }


def scene_record(scene, role, inputs, notes, menus, focus, supplemental, native, originals,
                 member_facts, assets, final_db):
    builder, baselines, decoded, readbook, rules, _ = inputs
    base = baselines[scene]
    module, instructions = decoded[scene]
    calls, branches, writes = builder["source_calls"](
        instructions, module, base["dialogue_anchors"], base["asset_uses"], rules,
        {c["pc"]: c["exact_guard"] for c in base["calls"] if "exact_guard" in c},
    )
    check((calls, branches, writes) == (base["calls"], base["local_branch_sites_pc_op_target"],
                                        base["global_writes_pc_var_value"]), f"r01 redecoding differs: {scene}")
    pc_table = {r["codeoffset"] for r in instructions}
    operand_sites = {w["codeoffset"] for r in instructions for w in r["operands"]}
    for note in notes:
        missing = set(note["positions"]) - pc_table - operand_sites
        check(not missing, f"Editorial text has unbound source positions: {scene} {note['label']} {sorted(missing)}")
    relevant_rules = sorted({r["function"] for r in calls if r["grade"] == "bounded_rule_reference"})
    service_sites = {
        row["pc"]: {"effect": supplemental[row["function"]], "evidence": "startup_index",
                    "scope": "bounded_original_script_path"}
        for row in calls if row["function"] in supplemental and row["grade"] == "source_site_only"
    }
    check({row["function"] for row in calls if row["pc"] in service_sites} == set(supplemental),
          f"Unbound supplemental service entry: {scene}")
    for row in calls:
        if row["pc"] in native:
            check(row["function"] == native[row["pc"]]["function"] and row["grade"] == "source_site_only",
                  f"Original native supplement site differs: {scene} +{row['pc']}")
    check(set(native) <= {row["pc"] for row in calls}, f"Original native supplement inherited a nonexistent site: {scene}")
    readbook_doc = readbook[scene]
    asset_ref = assets_for_scene(assets, scene, base["asset_uses"])
    in_final, indirect_final = final_calls(final_db, scene, base["asset_uses"], base["indirect_line_sound_requests"])
    uses = [attach_asset(row, row["kind"], originals.get(row.get("key")), in_final.get(row["use_id"]),
                         formal_match(asset_ref[row["use_id"]], row)) for row in base["asset_uses"]]
    indirect = []
    for row in base["indirect_line_sound_requests"]:
        key = row["asset_key"]
        indirect.append(attach_asset(
            row, "audio", originals.get(key), indirect_final.get((row["pc"], key)),
            {"archive_member": member_facts.get(key)},
        ))
    choices = None
    exits = []
    if role not in {"序言调用的动画 OP", "序言调用的电影服务"}:
        exits = source_exit(calls, instructions, scene)
        choices = choice_at_scene(scene, readbook_doc["title"], menus.get(scene), base, exits, baselines)
    line_links = {}
    expected_line = dict(base["dialogue_anchors"])
    for call in calls:
        for line_id in call.get("dialogue_operand_matches", []):
            operand_pc = call["pc"] - 4
            check(expected_line[operand_pc] == line_id, f"Dialogue operand mismatch: {scene} {line_id}")
            line_links[call["pc"]] = {
                "line_id": line_id, "operand_pc": operand_pc,
                "readbook": readbook_doc["page"] + "#" + quote(line_id)
            }
    check(len(line_links) == len(expected_line), f"Dialogue anchor count mismatch: {scene}")
    used = {row["use_id"] for row in uses}
    for note in notes:
        check(set(note.get("uses", [])) <= used, f"Editorial text has unbound use id: {scene} {note['label']}")
    if focus:
        for group in focus:
            check(all(event["pc"] in pc_table for event in group["events"]), f"Focused original addresses moved: {scene}")
    return {
        "schema": "vn-ot-source-director-scene/1", "source": "OT", "scene": scene,
        "title": readbook_doc["title"], "role": role, "source_sha256": base["source_sha256"],
        "coordinate": "SOB_CODE", "instruction_fields": ["pc", "file_offset", "next_pc", "opcode", "operands"],
        "operand_fields": ["raw_u32", "relocations(table,space,value)"],
        "readbook": readbook_doc["page"], "notes": notes, "focused_sequences": focus,
        "original_instructions": [original_instruction(row) for row in instructions],
        "source_calls": calls, "reference_rules": relevant_rules, "branch_instructions": branches,
        "supplemental_original_service_sites": service_sites,
        "native_service_partial_boundaries": native,
        "direct_global_writes": writes, "h462_lines": line_links, "assets": uses, "g850_line_sound": indirect,
        "named_exits": exits, "choice": choices, "continuous_original_av": "pending",
    }


def entrance_record(scene, inputs):
    _, baselines, decoded, readbook, _, _ = inputs
    baseline = baselines[scene]
    _, instructions = decoded[scene]
    h462 = next(row for row in baseline["calls"] if row.get("dialogue_operand_matches"))
    wait = next(row for row in baseline["calls"] if row["pc"] > h462["pc"])
    check(wait["function"] == "FUNC_LIB+11324", f"Entrance wait differs: {scene}")
    return {
        "source": "OT", "scene": scene, "title": readbook[scene]["title"], "source_sha256": baseline["source_sha256"],
        "end_of_scope": {"line": h462["dialogue_operand_matches"][0], "text_operand_pc": h462["pc"] - 4,
                         "h462_pc": h462["pc"], "input_wait_pc": wait["pc"]},
        "readbook": readbook[scene]["page"], "entry_instructions": [original_instruction(r) for r in instructions
                                                                  if r["codeoffset"] <= wait["pc"]]
    }


def prior_product_observations():
    deployment = read_json(STAGE_FILES["product_deployment"])
    observed = read_json(STAGE_FILES["product_visual_samples"])
    background = [s for s in observed["source_bgm_requests"] if s.get("scene") == "s01_01a.sob"]
    check(
        {(s["operation"], s["step"]) for s in background} ==
        {("play", "native-bgm-868"), ("stop", "native-bgm-5796"), ("wait", "native-bgm-5900")},
        "Existing product smoke result differs from the three core source sites",
    )
    return {
        "pck_sha256": deployment["pck_sha256"], "result": observed["status"],
        "visual_checks": len(observed["checks"]), "screens": len(observed["screens"]),
        "opening_bgm_checks": background,
        "linked_s01_02a_sample_ids": sorted(
            sample for sample in observed["visual_samples"] if any(word in sample for word in ("title", "machine", "kazuma"))
        ),
        "limits": "既有成品一侧样本，包含新开、流程图、旧档的原位回查。画面截图和请求回执不能替代连续原作画音或两边同步对照。",
        "evidence": ["product_deployment", "product_visual_samples"],
    }


def startup_context(index, originals):
    op1 = originals["OT:DATA.LPK/op1.mpg"]
    official = ORIGINALS.parent / op1["path"]
    earlier = LIBRARY.parent / "krkr素材库/ot/movie/ot_op1.mpg"
    older_hash, official_hash = sha256(), sha256()
    with official.open("rb") as primary, earlier.open("rb") as legacy:
        for block in iter(lambda: primary.read(1024 * 1024), b""):
            check(legacy.read(len(block)) == block, "Earlier OP1 evidence has a different playable payload")
            older_hash.update(block)
            official_hash.update(block)
        suffix = legacy.read(32)
        older_hash.update(suffix)
        check(not legacy.read(1), "Unexpected non-media data after earlier OP1 payload")
        check(block[-4:] == bytes.fromhex("000001b9"), "OP1 lacks the original MPEG end code")
    check(official_hash.hexdigest() == op1["sha256"], "Official OP1 derivative does not match the original media index")
    check(suffix == bytes.fromhex("42980aaeaec17579b5"), "Earlier OP1 evidence extra bytes differ")
    return {
        "original_outer_parent": {"scene": "main.sob", "resume_pc": 1984},
        "named_movie_calls": index["named_movie_calls"], "movie_table": index["movie_table"],
        "op_subtitle_and_voice_calls": index["op_animation_subtitle_and_voice_calls"],
        "op1_byte_comparison": {
            "reference": relative(earlier), "reference_sha256": older_hash.hexdigest(),
            "matched_primary_asset": op1["asset_key"], "matched_primary_bytes": op1["bytes"],
            "matched_primary_sha256": op1["sha256"], "program_end_code": "000001b9", "trailing_hex": suffix.hex(),
        },
    }


def native_boundaries(path, decoder):
    evidence = read_json(path)
    exe = Path(evidence["source_exe"])
    code = exe.read_bytes()
    registration = runpy.run_path(str(decoder))["registration"](exe)
    check(registration["exe_sha256"] == evidence["source_exe_sha256"], "Native service supplement EXE differs")
    sites = defaultdict(dict)
    for row in evidence["rows"]:
        vector = registration["vector"][row["vector_slot"]]
        start, end = (int(row[k], 16) for k in ("handler_va", "end_va"))
        check(vector["handler_va"] == start, f"Native boundary slot moved: {row['function']}")
        file_start = vector["call_fileoffset"] + start - vector["call_va"]
        check(sha256(code[file_start:file_start + end - start]).hexdigest() == row["block_sha256"],
              f"Native boundary block hash differs: {row['function']}")
        for pc in row["source_pcs"]:
            sites[row["scene"]][pc] = {**row, "scope": "partial_native_path", "evidence": "native_service_boundary"}
    return sites


def ordinary_routes(scenes, boundary):
    by_scene = {r["scene"]: r for r in scenes}

    def follow(scene, path, choices):
        check(scene not in path, f"Unexpected route cycle: {scene}")
        path = [*path, scene]
        if scene == boundary:
            yield {
                "scenes": path, "picked_options": choices,
                "source_support": "静态分段和受控原条件证据",
                "continuous_original_av": "pending",
            }
            return
        current = by_scene[scene]
        menu = current["choice"]
        if menu is None:
            edges = current["named_exits"]
            check(len(edges) == 1, f"Expected one ordinary successor: {scene}")
            yield from follow(edges[0]["target"], path, choices)
            return
        for option in menu["options"]:
            for case in option["semantics"]:
                check(not case["guards"], f"Add original guard to route review before enumerating: {scene}")
                chosen = {
                    "scene": scene, "pc": menu["h491_pc"], "index": option["index"], "label": option["label"],
                    "g791_delta": sum(w["value"].get("add_mod_u32", 0) for w in case["writes"]
                                      if isinstance(w["value"], dict) and w["target"]["index"] == 791),
                }
                yield from follow(case["target"].casefold() + ".sob", path, [*choices, chosen])

    options = list(follow("s00_00.sob", [], []))
    check(len(options) == 4, "The ordinary opening extension should have two independent two-row choices")
    return options


def first_chapter_actions(scene):
    rows = {r["pc"]: r for r in scene["source_calls"]}
    fog = read_json(STAGE_FILES["fog_wrappers"])["cases"]
    chosen = fog["haze"]
    place = next(r for r in chosen["native_calls"] if r["handler"] == 214)
    stages = read_json(STAGE_FILES["message_window"])["observations"]
    fade = stages["ordinary_350_fade_out"]
    samples = []
    for row in fade["steps"]:
        frame = row["sample"]
        samples.append({
            "elapsed_ms": frame["t"] - fade["before"]["t"],
            "body": frame["components"]["G810"],
            "name": frame["components"]["G811"],
            "parent_returned": row["endpoint"]["returned"],
        })
    check(rows[chosen["source_site"]]["function"] == "FUNC_LIB+73376" and place["pc"] == 74820,
          "Opening haze no longer matches the native trace")
    check(rows[5700]["stack_top_first"] == [1, 350, 0] and
          [r["body"]["alpha"] for r in samples] == [255, 128, 1, 0, 255] and
          [r["parent_returned"] for r in samples] == [False, False, False, False, True],
          "Opening source fade points changed")
    music = read_json(STAGE_FILES["opening_bgm"])
    wait = music["wait_return"]
    check(rows[wait["parent_call"]]["call_return_pc"] == wait["raw_return_pc"] and
          rows[wait["parent_call"]]["after_cleanup_pc"] == wait["post_cleanup_pc"], "Original fade wait mismatch")
    return {
        "start_and_stop_order": [
            536, 576, 628, 724, 772, 868, 912, 5636, 5700, 5796, 5828, 5868, 5900, 5940, 5972, 6144, 6168
        ],
        "fog": {
            "parent_pc": 724, "helper": 73376, "target": "G896[1]", "task_slot": "G820[1]",
            "parameter_order_from_wave": [
                "wave", "span", "period", "hold", "rise", "fall", "fill_edge", "priority"
            ],
            "parameter_values": ["(1,0,10)", *place["args"][3:]],
            "normal_source_case": chosen, "same_slot_cleanup_case": fog["haze_restore_shaped"],
            "before_destruction_method_case": fog["property_state4"],
            "explicit_stop_case": fog["cancel_slot0_present"],
            "lifecycle": "派生像素随 DrawContext 交换。周期和保持为两个字段，保持字0时仍按原任务阶段推进。H208 当步清槽及派生面，管理器下一轮摘除。",
            "evidence": ["fog", "fog_wrappers", "fog_exchange", "fog_exchange_samples"],
        },
        "message_window": {
            "parent_pc": 5700, "push_order": [0, 350, 1], "body_and_name_alpha_samples": samples,
            "effect_gate": "当前 E43 快进对照即时隐藏。后台寻档门下跳过演出。",
            "evidence": ["message_window"],
        },
        "bgm": {
            "start_pc": 868, "track": 53, "intro_use": 4967, "loop_use": 4968, "stop_pc": 5796,
            "stop_fade_ms": 1200, "source_wait": wait, "evidence": ["opening_bgm"],
        },
    }


def format_link(label, value):
    return f'<a href="{escape(value, quote=True)}">{escape(str(label))}</a>'


def path_link(page, target):
    try:
        rel = Path(os.path.relpath(target, page.parent)).as_posix()
    except ValueError:
        return target.as_uri()
    return quote(rel, safe="/")


def pc_link(pc):
    return format_link(f"@{pc}", f"#pc-{pc}")


def layout(title, body):
    return (
        '<!doctype html>\n<html lang="zh-Hans"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
        f"<title>{escape(title)}</title><style>"
        'body{font:16px/1.65 "Microsoft YaHei",sans-serif;max-width:94rem;margin:2rem auto;padding:0 1rem;'
        'background:#f6f5f2;color:#23272a}a{color:#075d76}h1,h2,h3{line-height:1.35}table{border-collapse:collapse;'
        'width:100%;margin:.9rem 0 1.4rem;overflow-wrap:anywhere}th,td{padding:.48rem .65rem;text-align:left;'
        'vertical-align:top;border-bottom:1px solid #d7ddda}th{background:#eaece8}tr:target{background:#f7edc8}'
        'details{margin:.9rem 0}summary{cursor:pointer}td:first-child{font-variant-numeric:tabular-nums}'
        '</style><main>'
        + body + "</main></html>\n"
    )


def table(headers, rows):
    if not rows:
        return ""
    head = "".join(f"<th>{escape(cell)}</th>" for cell in headers)
    return f"<table><thead><tr>{head}</tr></thead><tbody>" + "".join(rows) + "</tbody></table>"


def tr(cells, identity=""):
    element_id = f' id="{identity}"' if identity else ""
    return f"<tr{element_id}>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>"


def fmt_val(value):
    if isinstance(value, str):
        return escape(VALUE_LABELS.get(value, value))
    if isinstance(value, (list, dict)):
        return escape(jstr(value))
    return escape(str(value))


def render_rule(call, rules, line, page, on_site=None, service=None):
    function = call.get("function")
    semantic = call.get("performance")
    if line:
        target, fragment = line["readbook"].split("#", 1)
        text = format_link(f"提交正文 {line['line_id']}", path_link(page, READBOOK / target) + "#" + fragment)
    elif semantic:
        text = OP_LABELS[semantic["operation"]]
    elif function in rules:
        text = escape(rules[function]["rule"])
    elif service:
        text = escape(service["effect"]) + "［原脚本已有界复核］"
    else:
        text = "该原调用的动作仍待取证"
    if on_site:
        text += "<br>" + "<br>".join(escape(note) for note in on_site)
    if "exact_guard" in call:
        guard = call["exact_guard"]
        text += f'<br>G905 门读于 @{guard["gate"]}。起曲或停曲请求依本场原条件，续址 @{guard["resume"]}。'
    return text


def render_operation_rows(scene, page, rules):
    calls = {row["pc"]: row for row in scene["source_calls"]}
    lines = scene["h462_lines"]
    focus = defaultdict(list)
    for group in scene["focused_sequences"]:
        for event in group["events"]:
            focus[event["pc"]].append(event["effect"])
    branches = {p: (op, target) for p, op, target in scene["branch_instructions"]}
    writes = {p: (var, value) for p, var, value in scene["direct_global_writes"]}
    indirect = {r["pc"]: r for r in scene["g850_line_sound"]}
    indexed = defaultdict(list)
    for use in scene["assets"]:
        if isinstance(use["site"], int):
            indexed[use["site"]].append(use["use_id"])
    noted = {p for note in scene["notes"] for p in note["positions"]}
    menu_sites = defaultdict(list)
    if scene["choice"]:
        for option in scene["choice"]["options"]:
            for case in option["semantics"]:
                for write in case["writes"]:
                    name = f'G{write["target"]["index"]}'
                    message = f'选「{option["label"]}」时写入 {name}'
                    menu_sites[write["pc"]].append(message)
    table_pcs = set(calls) | set(focus) | set(branches) | set(writes) | set(indirect) | set(indexed) | noted
    table_pcs |= set(menu_sites)
    raw = {row[0]: row for row in scene["original_instructions"]}
    operands = {row[0] + 4 * (i + 1) for row in raw.values() for i in range(len(row[-1]))}
    result = []
    supplementary = scene["supplemental_original_service_sites"] | scene["native_service_partial_boundaries"]
    for pc in sorted(table_pcs):
        sources, arguments = [], []
        if pc in calls:
            call = calls[pc]
            semantic = call.get("performance")
            sources.append(render_rule(call, rules, lines.get(pc), page, focus.get(pc), supplementary.get(pc)))
            if semantic:
                arguments.append("，".join(f"{escape(PARAM_LABELS.get(k, k))} {fmt_val(v)}"
                                          for k, v in semantic["args"].items()))
            elif call["stack_top_first"]:
                arguments.append("栈顶在前 " + fmt_val(call["stack_top_first"]))
            arguments.append(f"原返回 @{call['call_return_pc']}")
            if "after_cleanup_pc" in call:
                arguments.append(f"清参后 @{call['after_cleanup_pc']}")
            kind = call["function"] or "目标未识别"
        else:
            kind = f"VM {raw[pc][3]}" if pc in raw else "原操作数字地址" if pc in operands else "独立原用点"
            sources.extend(escape(note) for note in focus.get(pc, []))
        if pc in branches:
            op, target = branches[pc]
            sources.append("原 RET（按调用关系返还或提交换场）" if op == 1
                           else "原无条件转移" if op == 6 else "原条件转移（满足分支条件时取右列原址）")
            if target in table_pcs:
                arguments.append("目标 " + pc_link(target))
            elif target is not None:
                arguments.append(f"目标 @{target}")
        if pc in writes:
            var, value = writes[pc]
            sources.append(f"直接写原全局 G{var}")
            arguments.append(fmt_val(value))
        if pc in menu_sites:
            sources.extend(escape(row) for row in menu_sites[pc])
        if pc in indirect:
            row = indirect[pc]
            sources.append("登记正文音效请求，正文播放器按原门处理槽 7")
            arguments.append(escape(row["asset_key"]))
        if pc in indexed:
            arguments.append("用点 " + " / ".join(format_link(x, f"#use-{x}") for x in indexed[pc]))
        if not sources:
            sources.append("本段说明引用的原指令位置")
        result.append(tr([f"@{pc}", escape(kind), "<br>".join(sources), "<br>".join(arguments)], f"pc-{pc}"))
    return result


def scene_page(scene, notes, page, rules, input_refs):
    heading = f'{scene["title"]} · {scene["scene"]}'
    back = format_link("本批目录", "../导演稿.html")
    readbook_url = path_link(page, READBOOK / scene["readbook"])
    for note in notes:
        check(note["evidence"] in input_refs, f"Unknown editorial evidence: {note['evidence']}")
    reported = []
    for note in notes:
        evidence = path_link(page, ROOT / input_refs[note["evidence"]]["file"])
        use_links = " ".join(format_link(f"用点 {u}", f"#use-{u}") for u in note.get("uses", []))
        positions = " ".join(pc_link(p) for p in note["positions"])
        reported.append(tr([escape(note["label"]), escape(note["text"]), positions + " " + use_links,
                            format_link("原证", evidence)]))
    focused_rows = []
    for group in scene["focused_sequences"]:
        for event in group["events"]:
            focused_rows.append(tr([pc_link(event["pc"]), escape(event["effect"]),
                                    escape("、".join(event["proof"]))]))
    routes = []
    for edge in scene["named_exits"]:
        routes.append(tr([escape(edge["target"]), " → ".join(pc_link(edge[k]) for k in ("name_pc", "h1_pc", "ret_pc"))]))
    menus = scene["choice"]
    choice_rows = []
    if menus is not None:
        for option in menus["options"]:
            for case in option["semantics"]:
                changes = []
                for row in case["writes"]:
                    target = row["target"]
                    if isinstance(row["value"], dict) and row["value"].get("old_global") == target["index"]:
                        value = f'累加 {row["value"]["add_mod_u32"]} 并保留原字宽'
                    else:
                        value = f'置 {row["value"]}'
                    changes.append(f'G{target["index"]} {value}（{pc_link(row["pc"])}）')
                choice_rows.append(tr([escape(option["label"]), str(option["native_release_code"]), "<br>".join(changes),
                                       escape(case["target"].casefold() + ".sob"), pc_link(case["RET"])]))
    asset_rows = []
    for row in scene["assets"] + scene["g850_line_sound"]:
        use_id = row.get("use_id")
        site = row.get("site", row.get("pc"))
        original_media = row.get("original_media", {})
        binding = row.get("final_catalog", {})
        final = binding.get("canonical_id")
        linked_parts = [
            format_link(f'{part["part"]} · {part["format"]}',
                        path_link(page, FINAL_CATALOG.parent / part["relative_path"]))
            for part in binding.get("parts", [])
        ]
        media = escape(final or SITE_GRADES[row["binding_evidence"]])
        if linked_parts:
            media += "<br>" + " · ".join(linked_parts)
        if binding and not final:
            media += "<br>" + escape(binding["reason"])
        geometry = original_media.get("bindings", {})
        origin = (
            f'{original_media["width"]}×{original_media["height"]}，'
            f'原容器偏移 ({geometry.get("elg_offset_x", "待核")}, {geometry.get("elg_offset_y", "待核")})'
            if original_media.get("width") and original_media.get("height") else ""
        )
        asset_rows.append(tr([
            str(use_id) if use_id is not None else "G850", pc_link(site) if type(site) is int else fmt_val(site),
            escape(row.get("key") or row.get("asset_key") or row.get("name") or "原身份待核"),
            escape(row.get("role", "正文音效槽 7")), escape(row.get("condition") or row.get("status", "随正文")),
            escape(origin), media],
            f"use-{use_id}" if use_id is not None else f"g850-{site}"))
    body = (
        f"<h1>{escape(heading)}</h1><p>{back} · {format_link('现有中文正文', readbook_url)} · "
        f"{format_link('同源机器记录', quote('../机器/' + Path(scene['scene']).stem + '.json'))}</p>"
        f"<p>{escape(scene['role'])}。以人能核的原址编排。地址相邻只说明脚本布局，实际经过路径受输入、状态与调用返回控制。</p>"
        + ("<h2>排演要点</h2>" + table(("段落", "导演提示", "原址和用点", "依据"), reported) if reported else "")
        + ("<h2>重点原动作</h2>" + table(("原位", "动作", "证据项"), focused_rows) if focused_rows else "")
        + ("<h2>选择</h2>" + table(("可选行", "松开确认码", "本场写入", "后继", "提交位"), choice_rows)
           if choice_rows else "")
        + ("<h2>场尾</h2>" + table(("后继", "写原名 → H1 请求 → RET 提交"), routes) if routes else "")
        + "<h2>原位演出与控制</h2>" + table(("SOB_CODE", "原入口", "语义", "实参、续址和用点"),
                                                        render_operation_rows(scene, page, rules))
        + "<h2>素材调用</h2>" + table(("用点", "原址", "原素材键", "原用途", "原条件", "原图", "定稿或现状"), asset_rows)
    )
    return layout(heading, body)


def index_page(package):
    central = package["boundary"]
    boundary = central["end_of_scope"]
    routes = []
    for r in package["scenes"]:
        exits = " / ".join(edge["target"] for edge in r["named_exits"])
        routes.append(tr([format_link(f'{r["title"]} · {r["scene"]}', quote(r["page"])), escape(r["role"]),
                          str(r["calls"]), str(r["lines"]), escape(exits or "回父场")]))
    sampling = [tr([escape(r[k]) for k in ("scene", "entry", "range", "check")]) for r in package["sample_requirements"]]
    observation = package["prior_product_observations"]
    sample = package["inputs"]["product_visual_samples"]
    result_link = format_link("成品侧原位样本", path_link(HERE / "导演稿.html", ROOT / sample["file"]))
    arms = []
    for route in package["ordinary_routes"]:
        decisions = route["picked_options"]
        labels = " → ".join(escape(r["label"]) for r in decisions)
        forks = " → ".join(escape(r) for r in route["scenes"] if r.startswith(("s01_02d", "s01_02e", "s01_02f")))
        delta = sum(x["g791_delta"] for x in decisions)
        arms.append(tr([labels, forks, f"累计 +{delta}", "静态走向有证，原作整段画音待核"]))
    body = (
        "<h1>OT 第一章与前后场 · 中文导演稿</h1><p>" + escape(package["editorial_opening"]) + "</p>"
        "<p>普通菜单的两条臂先各过一场再汇合。两次独立选项的第二行分别给 G791 加分，"
        "按原槽累计。后台寻档可经 G807 及 G907/G808 重用已记录行，仍需按各场的原选择路径返回。</p>"
        "<p>到达末界时，首次正文操作数 @" + str(boundary["text_operand_pc"])
        + "、H462 @" + str(boundary["h462_pc"]) + "、正文等待 @" + str(boundary["input_wait_pc"]) + "。"
        + format_link("查看下场首句", path_link(HERE / "导演稿.html", READBOOK / central["readbook"])
                      + "#" + quote(boundary["line"])) + "</p>"
        "<h2>场次与回查</h2>" + table(("稿页", "角色", "调用", "正文锚", "后继"), routes)
        + "<h2>普通菜单的四条组合</h2>" + table(("依次选择", "所经分支", "G791", "证据"), arms)
        + "<h2>实地复核</h2><p>覆盖等级与原位另见机器总表。本批保留源脚本、局部原执行与整场同步原画音的证据边界。</p>"
        + table(("原场", "起始条件", "录像范围", "看听和输入点"), sampling)
        + f'<p>{escape(observation["limits"])} {result_link}</p>'
        + f"<p>{format_link('核验与证据清单', quote('版本.json'))}</p>"
    )
    return layout("OT 第一章与前后场 · 中文导演稿", body)


class Navigation(HTMLParser):
    def __init__(self, document):
        super().__init__()
        self.ids = set()
        self.links = []
        self.feed(document)

    def handle_starttag(self, tag, attributes):
        values = dict(attributes)
        if "id" in values:
            anchor = values["id"]
            check(anchor not in self.ids, f"Duplicate HTML anchor: {anchor}")
            self.ids.add(anchor)
        if tag == "a" and "href" in values:
            self.links.append(values["href"])


def verify_navigation(strings):
    html = {name: Navigation(value) for name, value in strings.items() if name.endswith(".html")}
    navigation = {HERE / name: parsed.ids for name, parsed in html.items()}
    artifacts = {HERE / name for name in strings} | {HERE / "版本.json"}
    total = 0
    for page, parsed in html.items():
        home = HERE / page
        for link in parsed.links:
            parts = urlsplit(link)
            check(not parts.scheme, f"Non-local director link: {home} {link}")
            dest = (home.parent / unquote(parts.path)).resolve() if parts.path else home
            check(dest in artifacts or dest.is_file(), f"Missing director link target: {page} {link}")
            if parts.fragment:
                if dest not in navigation:
                    check(dest.suffix == ".html", f"Anchor target not HTML: {page} {link}")
                    navigation[dest] = Navigation(dest.read_text(encoding="utf-8")).ids
                check(unquote(parts.fragment) in navigation[dest], f"Missing director link anchor: {page} {link}")
            total += 1
    return total


def analyze(use_final=False):
    schedule = read_json(HERE / "导演依据.json")
    with_final = use_final
    scope = dict(schedule["scope"])
    boundary = schedule["boundary"]
    inputs = collect_inputs([*scope, boundary], with_final)
    _, baselines, _, _, rules, input_refs = inputs
    menus_file = read_json(STAGE_FILES["choice"])
    menus = {row["module"]: row for row in menus_file["menus"]}
    startup_index = read_json(STAGE_FILES["startup_index"])
    service_rules = schedule["service_rules"]
    native = native_boundaries(STAGE_FILES["native_service_boundary"], inputs[0]["CODEC"])
    for name in ("s00_00", "op", "movieplay"):
        check(startup_index["source_script_sha256"][name] == baselines[name + ".sob"]["source_sha256"],
              f"Earlier original startup evidence differs: {name}")
    focus = read_json(STAGE_FILES["priority"])
    check(focus["scene"]["source_sha256"] == baselines[focus["scene"]["scene"]]["source_sha256"],
          "Focus evidence mismatches the original source")
    originals = {r["asset_key"]: r for r in read_rows(ORIGINALS)}
    archive_members = read_json(STAGE_FILES["archive_line_sound"])["members"]
    results = []
    with closing(read_database(ASSET_INDEX)) as indexed:
        final = read_database(FINAL_CATALOG) if with_final else None
        try:
            for scene, role in scope.items():
                focused = focus["sequences"] if scene == focus["scene"]["scene"] else []
                supplement = service_rules.get(scene, {})
                results.append(scene_record(scene, role, inputs, schedule["notes"][scene], menus, focused, supplement,
                                            native.get(scene, {}), originals, archive_members, indexed, final))
        finally:
            if final:
                final.close()
    for scene in results:
        check(all(r["target"] in baselines for r in scene["named_exits"]), f'Unexpected successor: {scene["scene"]}')
        if scene["scene"] == "s01_01a.sob":
            scene["first_chapter_actions"] = first_chapter_actions(scene)
    boundary_record = entrance_record(boundary, inputs)
    context = startup_context(startup_index, originals)
    op = next(r for r in results if r["scene"] == "op.sob")
    check(
        {r["source_call"] for r in context["op_subtitle_and_voice_calls"]} ==
        {c["pc"] for c in op["source_calls"] if c["function"] == "LOCAL+8"},
        "Original OP subtitle and voice call census differs",
    )
    index = []
    groups = defaultdict(Counter)
    binding_counts = Counter()
    for scene in results:
        stem = Path(scene["scene"]).stem
        c = scene["source_calls"]
        supplemental_sites = scene["supplemental_original_service_sites"]
        unknown = [r for r in c if r["grade"] == "source_site_only" and r["pc"] not in supplemental_sites]
        stats = Counter(
            instructions=len(scene["original_instructions"]), calls=len(c),
            source_site_only_calls=len(unknown), supplemental_service_sites=len(supplemental_sites),
            partial_native_boundaries=len(scene["native_service_partial_boundaries"]),
            named_parameters=sum("performance" in r for r in c), lines=len(scene["h462_lines"]),
            formal_use_ids=len(scene["assets"]), g850_uses=len(scene["g850_line_sound"]),
            direct_global_writes=len(scene["direct_global_writes"]), local_branches_and_returns=len(scene["branch_instructions"]),
        )
        assets = Counter(r["binding_evidence"] for r in scene["assets"] + scene["g850_line_sound"])
        binding_counts.update(assets)
        groups["total"].update(stats)
        groups[scene["role"]].update(stats)
        index.append({
            "scene": scene["scene"], "title": scene["title"], "role": scene["role"], **stats,
            "page": f"各场/{stem}.html", "machine": f"机器/{stem}.json", "asset_binding": assets,
            "named_exits": scene["named_exits"], "continuous_original_av": scene["continuous_original_av"],
            "position_only_breakdown": Counter(r["function"] or "unresolved_target" for r in unknown)
        })
    package = {
        "schema": "vn-ot-source-director-pack/1", "version": "ot-chapter01-r01",
        "scope": schedule["opening"], "editorial_opening": schedule["opening"], "inputs": input_refs,
        "counts_by_role": dict(groups), "scenes": index, "boundary": boundary_record,
        "asset_binding_counts": binding_counts,
        "startup_context": context,
        "ordinary_routes": ordinary_routes(results, boundary),
        "choice_common": menus_file["history"]["func_lib"], "sample_requirements": schedule["sample_requirements"],
        "prior_product_observations": prior_product_observations(),
        "remaining_limitations": [
            "原地址登记与局部可参考规则覆盖不表示整场达成。保留原画音、物理输入与前史通播待证。",
            "OP/S01 选择支含动态执行条件，不能从所有指令位置推导各次实到顺序。",
            "G850、分支用点和视频均独立按原键回接。合并实体后仍各自保留调用、几何和音轨条件。",
        ],
    }
    strings = {}
    for result in results:
        stem = Path(result["scene"]).stem
        machine = f"机器/{stem}.json"
        page = f"各场/{stem}.html"
        strings[machine] = jstr(result) + "\n"
        strings[page] = scene_page(result, result["notes"], HERE / page, rules, input_refs)
    strings["导演稿.html"] = index_page(package)
    package["checked_navigation_links"] = verify_navigation(strings)
    package["files"] = {name: sha256(data.encode("utf-8")).hexdigest() for name, data in strings.items()}
    strings["版本.json"] = json.dumps(package, ensure_ascii=False, indent=2) + "\n"
    return package, strings


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="生成本版本的机器和导演稿")
    parser.add_argument("--check-input", action="store_true", help="复算和检查输入，但不写文件")
    parser.add_argument("--check-final-catalog", action="store_true", help="另行检查定稿回接输入")
    args = parser.parse_args()
    check(not (args.write and args.check_final_catalog), "Frozen r01 excludes the later final asset overlay")
    package, strings = analyze(use_final=args.check_final_catalog)
    for name, string in strings.items():
        path = HERE / name
        data = string.encode("utf-8")
        if args.write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        elif not (args.check_input or args.check_final_catalog):
            check(path.is_file() and path.read_bytes() == data, f"Frozen output differs: {name}")
    print(jstr({"version": package["version"], "counts": package["counts_by_role"],
                "asset_binding_counts": package["asset_binding_counts"],
                "final_catalog": package["inputs"].get("final_catalog"), "outputs": len(strings),
                "checked_navigation_links": package["checked_navigation_links"]}))


if __name__ == "__main__":
    main()
