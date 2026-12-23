"""由原 H462、菜单及复合恢复门重新生成 OT 全篇机读稿和同场导演页。"""

from argparse import ArgumentParser
from bisect import bisect_left
from collections import Counter, defaultdict
from gzip import open as open_gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy


HERE = Path(__file__).resolve().parent
OT = HERE.parent
PREVIOUS = OT / "全篇-r01"
EVIDENCE = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
FIRST_CHAPTER = OT.parent.parent / "执行稿/OT首章原作编译-r01"
SOURCES = {
    "previous": (PREVIOUS / "版本.json", "883486bf3a49cb8185fc57d8d7cdab619d43c4d755cf4fa5d5bd45fd325e68e0"),
    "h462_index": ("sol-3159-ot-dialogue-voice-selection/voice-lines-r01.jsonl.gz", "858d1c22f11174c1f94da4afa83f578dcfce67533e17de6eb02c6e9887a2931b"),
    "h462_census": ("sol-3159-ot-dialogue-voice-selection/source-census-r01.json", "70e922dc7b787aef2650c939f9f23ed5ccae59c44a62c8025048850ac4e47e0c"),
    "control_reader": ("sol-3145-ot-text-control-language/scan_controls.py", "12db75d290c5fb3e38aed2792d41186ae4e1140d5a4beaf24236e8e35564589a"),
    "h462_replacements": ("sol-3207-ot-original-unwaited-pair/original-unwaited-pair-r01.json", "80ccb93dc1db1ff4549a940abb30480d3fd5275a494eaf617a0f8375f5058c31"),
    "h462_original_records": ("sol-3202-ot-original-unwaited-dialogue/source-records-r01.json", "c132750dce8d0aceb356e7fa2fb570f21f511852c8ef700f5fe3479a22add8a3"),
    "menu_options": ("sol-3157-ot-choice-eligibility/menu-eligibility-r01.json", "0e4eeaa26617ed36be8126ba0b39507663b07981f32db987e12768520efa9ebd"),
    "menu_paths": ("sol-3138-ot-choice-semantics/choice-semantics.json", "9471acea24818b29f79208c0a72fe2f2ecdf42155175fde120e8f6b1ce820060"),
    "menu_visibility": ("sol-3205-ot-original-extra-text-producers/original-index-r01.json", "c89fe5e4a44db90baa53dc25dbd048eac9c54ecb763bc5d3c4a7017dafae4784"),
    "bgm_gates": ("network-20261121/ot-story-bgm-restore-guards-r01.json", "e0311e85b40f2a55ce01faf11a34f79a7550f80a44e8599f5072ed8b1de5c56b"),
    "bgm_recovery": ("review-ot-original-restored-stage-r01/source-replay.json", "8af17d5e1f9c70c56e9dfd009e67e91e543be902327bbe1332258118af9cc3de"),
    "first_chapter_g864": (FIRST_CHAPTER / "original-g864-receipt.json", "2369ec89526e91a04c92a3c1265d5e3e4428dda7fab290bbc02ed2a684280a13"),
}
NORMAL = "immediate_FUNC_LIB11324_flag0"
CONDITIONAL = "conditional_G786_FUNC_LIB11324_flag1"
REPLACED = "replaced_by_next_H462_without_wait"
OTHER = "alternate_public_consumer"
SUBMISSION_RULE = {
    "submit": {
        "native": "H462", "check": "H463 original receive bit",
        "when_receiving": {"append_to_history_before_return": True, "set_pending_record": True},
        "closed_receive_control": {"history_unchanged": True, "pending_unchanged": True,
                                   "observed_at": "s04_26c.sob+16716/+16760/+16804/+17016"},
        "clears_box": False, "draws": False, "sets_read": False, "starts_voice": False, "waits": False,
    },
    "consume": {
        "wrapper": 11324, "box_init": {"pc": 20904, "native": "H762"},
        "read_bit_pc": 24244, "regular_path": "clear_box_then_incremental_display_then_read_completion",
        "advance_control": "original input, auto/skip, G905 save replay and wrapper return",
        "nonzero_return": "take caller original RET/parent path",
        "voice": "original body state, E90 and the VOICEINF property gate control H676 and any H668 Play",
        "no_voice_token": "no new voice load; already active slot 5 can continue",
    },
}
MENU_SHARED = {
    "scene_then_wrapper": "enter original H491 path; G786=0 enters ordinary wrapper",
    "ordinary_restore_bypass": {"func_lib_entry": 26816, "when": {"bitwise_and": ["G905", {"not_equal": ["G907", "G808"]}]},
                                "read": "G913 = G807[G907]", "increment": "G907++", "return": 0, "opens_G812": False},
    "ordinary_show": {"object": "G812", "count": "G813", "count_call_pc": 500, "store_count_pc": 516,
                      "row_submit_pc": 1348, "show_H721_pc": 1792, "module": "func_lib.sob"},
    "ordinary_close": {"hide_H721_pc": 29144, "clear_count_pc": 29168, "clear_rows_pc": 29212,
                       "clear_masks_pc": 29348, "module": "func_lib.sob"},
    "ordinary_mouse": {"confirmation": "mouse release on enabled row", "read_bank_first": True, "action": "20 + row",
                       "normal": "#FFFFFF", "seen": "#8FDFDF", "hover": "#FFF000", "disabled": "#909090"},
    "skip_entry": {"when": {"G_nonzero": 786}, "child": "ssskip.sob", "uses_own_local_widget": True,
                   "parent_result": "G910 nonzero -> parent RET; else H501 with G913 from child and join result path"},
}
RESTORE = {
    "sequence": [
        ["main.sob", 1604, "call replay setup +140132"],
        ["func_lib.sob", 140232, "G905=1"],
        ["func_lib.sob", 140244, "G906 from saved G806"],
        ["main.sob", 1956, "H0 enter saved scenario"],
        ["func_lib.sob", 11496, "decrement G906 during replay"],
        ["func_lib.sob", 11832, "clear G905 after reaching saved text"],
        ["func_lib.sob", 12004, "restore stage snapshot including G783"],
        ["func_lib.sob", 19988, "read G783"],
        ["func_lib.sob", 20052, "request rebuilt BGM via +128512"],
    ],
    "scope": "separate B1 restore sample, not a local action at the G905 join",
    "original_bounded_device_examples": [53, 24],
}
BG_MODULES = [128512, 106396, 105816, 129748, 105064]
EXCEPTION_DETAILS = {
    ("s01_13e.sob", 12964): {"replacement_pc": 13008, "later_draw_wrapper_pc": 13040, "silent_voice_token": "KUR1259"},
    ("s02_03e.sob", 25516): {"replacement_pc": 25632, "later_draw_wrapper_pc": 25664, "later_voice_before_first_glyph": "TEN0497",
                           "intervening_action": {"pc": 25588, "asset": "CHR/TEN01A.ELG", "cross_ms": 300, "blocks_next_h462": False}},
    ("s04_26c.sob", 16716): {"replacement_pc": 16760, "last_replacement_pc": 17016, "later_draw_wrapper_pc": 17048},
    ("s04_26c.sob", 16760): {"replacement_pc": 16804, "last_replacement_pc": 17016, "later_draw_wrapper_pc": 17048},
    ("s04_26c.sob", 16804): {"replacement_pc": 17016, "later_draw_wrapper_pc": 17048, "keeps_visible_read_id": 125,
                           "intervening_action": {"load_pc": 16844, "prepare_pc": 16884, "cross_pc": 16932,
                                                  "wait_pc": 16972, "asset": "PIC/CIN086.ELG", "cross_ms": 500,
                                                  "blocks_next_h462": True, "consumes_body": False}},
    ("s03_02b.sob", 64548): {"replacement_pc": 64592, "later_draw_wrapper_pc": 64624},
    ("s04_09a.sob", 20328): {"replacement_pc": 20372, "later_draw_wrapper_pc": 20404},
}


def load_json(path):
    return json.loads(path.read_bytes())


def digest(data):
    return sha256(data).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def checked_bytes(path, expected):
    data = path.read_bytes()
    require(digest(data) == expected, f"Frozen input differs: {path}")
    return data


def by_scene(rows, key):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row[key]].append(row)
    return grouped


def label_from_record(parts, byte_spans):
    if parts["name_end"] is None:
        return None, None
    field = parts["data"][1:parts["name_end"]]
    separator = next((pos for pos, chunk in byte_spans(field) if chunk == bytes([92])), len(field))
    return field[:separator].decode("cp932"), field[separator + 1:].decode("cp932") or None


def original_body(module, row, raw_call, parse_controls):
    pc, payload = row["h462"], row["payload"]
    raw_source = module["data"]
    start = module["header"] + payload
    raw = raw_source[start:raw_source.index(b"\0", start + 3)]
    require(module["maps"][4].get(pc - 4) == payload and raw_call["stack_top_first"][0]["value"] == payload
            and int.from_bytes(raw[1:3], "little") == row["read_id"] and raw[0] == 0,
            f"Original H462 pointer or header differs: {row['module']} {pc}")
    parts = parse_controls["record_parts"](raw)
    require(label_from_record(parts, parse_controls["byte_spans"]) == (row["display"], row["voice"]),
            f"Original name/voice token differs: {row['module']} {pc}")
    return raw, parts


def supplemental_line(builder, scene, operand, raw, parts, variants, source_slots):
    fingerprint = digest(raw[3:])
    zh, _ = variants[fingerprint]
    original_glyphs = b"".join(chunk for _, chunk in parts["glyphs"]).decode("cp932")
    corpus_file = builder["ROOT"] / "工程/我们没有翅膀/语料/原文" / f"{scene}.jsonl"
    if scene not in source_slots:
        with corpus_file.open(encoding="utf-8") as corpus:
            source_slots[scene] = {r["addr"]: r for r in map(json.loads, corpus)}
    original_slot = source_slots[scene][operand]
    require(original_slot["body"].encode("cp932") == raw[3:]
            and original_glyphs.count("…") == zh.count("…") and "　" not in zh,
            f"Supplement does not match source slot/ellipsis: {scene} {operand}")
    zh.encode("gbk")
    return {"zh": zh, "original_slot": f"{scene}#{original_slot['seq']}", "original_body_sha256": fingerprint,
            "wide_space_payload_byte_offsets": [pos for pos, chunk in parts["glyphs"] if chunk == b"\x81\x40"]}


def annotate_text(builder, local, stage, module, rows, variants, controls, exceptional, counts):
    scene = local["scene"]
    original_calls = {r["pc"]: r for r in stage["calls"]}
    old = {pc: line for _, pc, line in local["lines"]}
    original_positions = {r["pc"] for r in stage["calls"] if r["function"] == "H462"}
    require({r["h462"] for r in rows} == original_positions and set(old) <= original_positions,
            f"Original H462 inventory differs: {scene}")
    if not rows:
        return
    require({pc - 4 for pc, native in module["maps"][1].items() if native == 462} == original_positions,
            f"Original native H462 relocation inventory differs: {scene}")
    media = {r[0]: r for r in local["formal_media_links"]}
    voice_assets = {r["use_id"] for r in stage["asset_uses"] if r["role"] == "dialogue_voice"}
    by_pc = {r["h462"]: r for r in rows}
    submissions = []
    source_slots = {}
    branch_by_pc = {pc: (op, target) for pc, op, target in stage["local_branch_sites_pc_op_target"]}
    for row in rows:
        pc = row["h462"]
        operand, raw_call = pc - 4, original_calls[pc]
        raw, parts = original_body(module, row, raw_call, controls)
        successor = row["successor"].copy()
        kind = successor["kind"]
        counts[kind] += 1
        counts[row["category"]] += 1
        line = old.get(pc)
        record = {
            "h462_pc": pc, "operand_pc": operand, "record_pc": row["payload"], "read_id": row["read_id"],
            "raw_record_sha256_excluding_NUL": digest(raw), "display_name_original": row["display"],
            "name_voice_category": row["category"], "voice_token": row["voice"], "line_id": line,
            "director_anchor": f"h462-{pc}", "continuation": successor,
        }
        number = parts["numeric"]
        content_controls = {"terminal": {"token": "$", "payload_byte": len(parts["data"]) - 1}}
        if parts["name_sep"] is not None:
            content_controls["name_prefix"] = {"token": "#", "payload_byte": 0}
            content_controls["name_separator"] = {"token": parts["name_sep"], "payload_byte": parts["name_end"]}
        if number:
            content_controls["body_prefix"] = {"token": number[0].decode("ascii"), "payload_byte": number.start()}
        record["source_controls"] = content_controls
        if row["voice"]:
            indexed_voices = [media[use] for use in raw_call.get("use_ids", []) if use in voice_assets]
            record["voice_asset_candidate"] = {
                "archive_member": row["archive_member"], "VOICEINF_property": row["property_index"],
            }
            if EXCEPTION_DETAILS.get((scene, pc), {}).get("silent_voice_token") == row["voice"]:
                require(not indexed_voices, f"Suppressed voice should have no final-library playback call: {scene} {pc}")
                record["voice_asset_candidate"]["original_use_state"] = "token_replaced_before_voice_load"
            else:
                require(len(indexed_voices) == 1 and indexed_voices[0][1] == "OT:VOICE.LPK/" + row["archive_member"],
                        f"Voice candidate does not match final catalog use key: {scene} {pc}")
                use, _, asset_call, canonical, state = indexed_voices[0]
                record["voice_asset_candidate"].update(use_id=use, catalog_call_id=asset_call,
                                                        canonical_id=canonical, selection_status=state)
        if kind in (NORMAL, CONDITIONAL):
            trigger = original_calls[successor["call_pc"]]
            require(trigger["function"] == "FUNC_LIB+11324" and trigger["stack_top_first"] == [successor["flag"]],
                    f"Original body wrapper differs: {scene} {pc}")
            successor["body_init"] = "under original +11324 gates; see original_dialogue_rules.consume"
            if kind == CONDITIONAL:
                branch_pc, resume = pc + 48, successor["call_pc"] + 40
                wrapper_ret_branch, wrapper_ret = successor["call_pc"] + 24, successor["call_pc"] + 36
                require(branch_by_pc[branch_pc] == (30, resume) and module["maps"][0].get(pc + 28) == 786
                        and branch_by_pc[wrapper_ret_branch] == (30, resume) and branch_by_pc[wrapper_ret] == (1, None),
                        f"Original G786 split differs: {scene} {pc}")
                successor["on_zero_G786"] = {"call_pc": trigger["pc"], "flag": 1}
                successor["on_nonzero_G786"] = {"original_resume_pc": resume, "consumes_in_wrapper": False}
                successor["wrapper_normal_resume_pc"] = resume
                successor["wrapper_nonzero_RET_pc"] = wrapper_ret
                successor["G786_branch_pc"] = branch_pc
        else:
            proof = exceptional[(scene, pc)]
            require((proof["id"], proof["kind"]) == (row["read_id"], kind),
                    f"Controlled replacement evidence differs: {scene} {pc}")
            detail = EXCEPTION_DETAILS[(scene, pc)]
            require(by_pc[detail["replacement_pc"]]["h462"] == successor["next_h462"]
                    and original_calls[detail["later_draw_wrapper_pc"]]["function"] == "FUNC_LIB+11324",
                    f"Controlled replacement no longer matches original: {scene} {pc}")
            successor.update(detail, evidence=proof["proof_work_package"], body_draw=False, clear_box=False,
                             set_read=False, starts_voice=False, body_wait=False,
                             history="appended when H463 reception is open", pending="replaced by the stated H462")
        if not line:
            require(kind == NORMAL and row["display"] is None and row["voice"] is None,
                    f"Untranslated input has uncovered form: {scene} {pc}")
            supplement = supplemental_line(builder, scene, operand, raw, parts, variants, source_slots)
            counts["supplement_" + supplement["original_body_sha256"]] += 1
            record["supplement"] = supplement
        submissions.append(record)
    local["original_dialogue_rules"] = SUBMISSION_RULE
    local["original_dialogue_submissions"] = submissions
    local["lines"] = [[r["operand_pc"], r["h462_pc"], r["line_id"]] for r in submissions]
    local["original_extra_body_wrapper"] = extra_body_wrapper(scene, original_calls)


def extra_body_wrapper(scene, calls):
    expected = {10828, 10920, 10968}
    if scene != "s04_24a.sob":
        return None
    require(all(calls[pc]["function"] == "FUNC_LIB+11324" for pc in expected)
            and not any(10888 < pc < 10968 and item["function"] == "H462" for pc, item in calls.items()),
            "S04_24A extra wrapper no longer matches original")
    return {"pc": 10968, "function": "FUNC_LIB+11324", "args": [0], "retained_h462_pc": 10888,
            "previous_wrapper_pc": 10920, "retained_voice_token": None, "already_playing_as_observed": "ASU2862",
            "voice_h462_pc": 10796, "evidence": "OT3159"}


def instrument_gates(local, stage, original, source):
    if not source:
        return {}
    decoder, sob = original
    instructions = decoder(sob)
    positions = [a["codeoffset"] for a in instructions]
    calls = {r["pc"]: r for r in stage["calls"]}
    jumps = {pc: (op, target) for pc, op, target in stage["local_branch_sites_pc_op_target"]}
    groups, members = [], {}
    for item in source:
        gate, join = item["gate"], item["resume"]
        begin, stop = bisect_left(positions, gate + 36), bisect_left(positions, join)
        require(jumps[gate + 24] == (30, join) and positions[begin] == gate + 36 and positions[stop] == join
                and sob["maps"][0].get(gate + 4) == 905, f"Original BGM G905 split differs: {stage['scene']} {gate}")
        group = {
            **item, "predicate": {"G_is_zero": 905}, "branch_pc": gate + 24,
            "on_zero_pc": positions[begin], "on_nonzero_pc": join, "interval": "[on_zero_pc, on_nonzero_pc)",
            "all_instruction_pcs": positions[begin:stop], "ordered_effects": [],
        }
        writes = {pc: (glob, val) for pc, glob, val in stage["global_writes_pc_var_value"] if gate < pc < join}
        body_calls = [calls[pc] for pc in group["all_instruction_pcs"] if pc in calls]
        expected = BG_MODULES if item["body"] == "request_and_scene_tail" else BG_MODULES[:1]
        require([x["function"] for x in body_calls] == [f"FUNC_LIB+{i}" for i in expected]
                and body_calls[0]["pc"] == item["request"] and len(writes) == 1
                and next(iter(writes.values())) == (783, item["remembered_number"]),
                f"Original BGM group members differ: {stage['scene']} {gate}")
        group["ordered_effects"] = [
            {"pc": r["pc"], "operation": r["performance"]["operation"], "args": r["performance"]["args"],
             "function": r["function"], "exact_conditional_guard": gate} for r in body_calls
        ] + [
            {"pc": pc, "operation": "global.set", "global": index, "value": value, "exact_conditional_guard": gate}
            for pc, (index, value) in writes.items()
        ]
        group["ordered_effects"].sort(key=lambda r: r["pc"])
        groups.append(group)
        for pc in group["all_instruction_pcs"]:
            require(pc not in members, f"Overlapping source BGM guards: {stage['scene']} {pc}")
            members[pc] = group
    local["original_G905_numbered_bgm_groups"] = groups
    local["original_G905_bgm_restore_target_path"] = RESTORE
    for phase in ("before_first_line", "after_last_line"):
        for event in local[phase]:
            group = members.get(event[0])
            if group is not None:
                event[4] = {k: group[k] for k in ("gate", "resume", "body", "predicate", "on_zero_pc", "on_nonzero_pc")}
    return members


def annotate_menu(local, evidence, bypass):
    menu = local["menu"]
    if menu is None:
        require(evidence is None, f"Missing native menu in director: {local['scene']}")
        return
    require(evidence["source_sha256"] == local["source_sha256"] and evidence["H491_pc"] == menu["h491_pc"]
            and evidence["ordinary_wrapper_call_pc"] == menu["wrapper_pc"]
            and len(evidence["rows"]) == len(menu["options"]), f"Menu source fingerprint differs: {local['scene']}")
    menu["ordinary_visibility"] = MENU_SHARED
    menu["SsSkip_original"] = {"call_pc": evidence["SsSkip_call_pc"], "parent_H501_pc": evidence["SsSkip_parent_H501_pc"],
                             "fork_pc": menu["entry"]["G786_branch"], "abort_RET_pc": menu["entry"]["G910_nonzero_RET"]}
    if bypass:
        require(bypass["source_sha256"] == local["source_sha256"] and bypass["ordinary_menu_H491"] == menu["h491_pc"],
                f"Original pre-menu bypass differs: {local['scene']}")
        menu["pre_H491_routing"] = {
            "G913_preload": {"from_G798_nonzero": 0, "from_G798_zero": 1},
            "guard_start": bypass["guard_start"], "local_split": bypass["local_split"],
            "ScSkip_parent_resume_condition": {"G910_is_zero": True, "G912_slot_0_nonzero": True},
            "ScSkip_joins": bypass["ScSkip_joins"],
            "G913_zero_to_menu_prelude": bypass["enter_menu_prelude"]["stop_before"],
            "G913_nonzero_no_H491": bypass["bypass_menu"],
        }
    row_gate = evidence["script_row_gate"]
    for option, native in zip(menu["options"], evidence["rows"]):
        require((native["zero_based_row"], native["normal_action_if_enabled"]) ==
                (option["row"], option["native_confirmation_code"]), f"Original menu option differs: {local['scene']}")
        gate = row_gate if native["disabled_by_scene"] else None
        option["original_row_state"] = {
            "render_when": "G812 visible and row sourced by H491, regardless of disabled state",
            "native_disables_if": {"G854_index_nonzero": native["H777_G854_index"]},
            "scene_sets_disabled": gate,
            "accept_if": {"G854_index_is_zero": native["H777_G854_index"]},
            "original_record_mask_byte": native["record_mask_byte"],
            "original_cp932_sha256_with_NUL": native["original_cp932_sha256_with_NUL"],
            "read_bank_on_accept": native["read_bank_bit_index"],
            "G913_on_accept": native["G913_after_accept"], "G807_recorded_value": native["G807_history_value"],
        }


def annotate_special(local, stage, module, receipt):
    scene = local["scene"]
    if scene == "s04_05e.sob":
        calls = {r["pc"]: r for r in stage["calls"]}
        sites = [52808, 60076]
        require(not any(r["function"] == "H491" for r in calls.values())
                and all(calls[pc]["function"] == "FUNC_LIB+32968" and calls[pc]["stack_top_first"] == [0, 0] for pc in sites),
                "Original S04_05E choice hide differs")
        local["original_window_calls"] = [
            {"pc": pc, "entry": 32968, "when": {"G_is_zero": 905}, "hide": {"G810": "always", "G812": {"G_nonzero": 813}},
             "leaves_G813_count_unchanged": True, "yield": False} for pc in sites
        ]
    if scene in ("advinit.sob", "s00_00.sob", "s01_01a.sob", "s01_02a.sob", "scskip.sob", "ssskip.sob"):
        direct = receipt["direct_references"].get(scene)
        producers = receipt["original_sob_producers"]["static_nonzero_direct_writes"]
        require(direct is None or direct["sha256"] == local["source_sha256"], f"G864 native receipt differs: {scene}")
        flow = local["original_G864_state_flow"] = {
            "local_refs": direct["direct_relocations"] if direct else None,
            "handoffs": [r for r in receipt["h1_ret_preservation"] if scene in (r["entry"][0] + ".sob", r["destination"][0] + ".sob")],
            "static_nonzero_writes_whole_OT": producers,
        }
        require(all(p["sha256"] == local["source_sha256"] and [p["pc"], 864, p["value"]] in stage["global_writes_pc_var_value"]
                    for p in producers if p["module"] == scene), f"G864 producer differs: {scene}")
        if scene == "s01_01a.sob":
            branch = {pc: (op, target) for pc, op, target in stage["local_branch_sites_pc_op_target"]}
            require(branch[516] == (30, 612) and module["maps"][0].get(508) == 864
                    and module["maps"][0].get(312) == 912 and module["maps"][0].get(340) == 370
                    and module["cells"][328 // 4] == 4
                    and [600, 864, 0] in stage["global_writes_pc_var_value"],
                    "Original first chapter G864/G912 state-flow differs")
            flow["entry_G912"] = {"pc": 336, "read": "G370", "write": "G912[1]", "predicate": None,
                                 "address_setup_pc": [308, 320]}
            flow["chapter_entry"] = {
                "read_G864_pc": 504, "branch_pc": 516, "zero_G864_to": 612, "nonzero_G864_local_calls": [
                    {"pc": 536, "callee": 106396, "args": [800], "visible_when": {"G_is_zero": 905}},
                    {"pc": 576, "callee": 105816, "args": [0, 1], "wait_when": {"G_is_zero": 905}},
                ],
                "after_calls_clear_G864": {"pc": 600, "value": 0}, "normal_resume_pc": 612,
                "bounded_original_cases": receipt["cases"],
            }
            for event in local["before_first_line"]:
                if event[0] in (536, 576):
                    event[4] = {"gate": 504, "predicate": {"G_nonzero": 864}, "callee_own_gate": {"G_is_zero": 905},
                                "on_zero_G864_pc": 612}


def describe_submission(row):
    continuation = row["continuation"]
    kind = continuation["kind"]
    if kind == NORMAL:
        return f'@{continuation["call_pc"]} 调用 +11324(0)，按原正文条件启动和推进。'
    if kind == CONDITIONAL:
        off = continuation["on_nonzero_G786"]["original_resume_pc"]
        return (f'@{continuation["G786_branch_pc"]} 检查 G786。零值走 @{continuation["call_pc"]} 的 +11324(1)。'
                f'非零跳 @{off}，这一支不启动该句。若包装器返回非零，走 @{continuation["wrapper_nonzero_RET_pc"]} 的原 RET。')
    text = (f'接收开启时先写履历并成为待处理记录，随后 @{continuation["replacement_pc"]} 的 H462 替换。'
            f'本句未清框、出字、置已读、起声或等待。@{continuation["later_draw_wrapper_pc"]} 才启动后续正文。')
    if "last_replacement_pc" in continuation:
        text += f'这一串由 @{continuation["last_replacement_pc"]} 提交最终显示的记录。'
    part = continuation.get("intervening_action")
    if part and part["blocks_next_h462"]:
        text += (f'@{part["cross_pc"]} 对 {part["asset"]} 换景 {part["cross_ms"]} ms，'
                 f'@{part["wait_pc"]} 等画面。换景期间原正文仍是第 {continuation["keeps_visible_read_id"]} 条。')
    elif part:
        text += (f'@{part["pc"]} 换入 {part["asset"]}，{part["cross_ms"]} ms 淡变与后续并行，'
                 f'{continuation["later_voice_before_first_glyph"]} 在后一句首字前起播。')
    if "silent_voice_token" in continuation:
        text += f'原记录带音名 {continuation["silent_voice_token"]}，本次覆盖走法不加载该音。'
    return text


def render_dialogue(base, local, page):
    items = local.get("original_dialogue_submissions")
    if not items:
        return ""
    path = base.path_link(page, base.READBOOK / local["readbook"])
    cells = []
    for row in items:
        pc = row["h462_pc"]
        name = row["display_name_original"]
        name_field = "无姓名头" if name is None else ("原姓名留空" if name == "" else name)
        name_voice = base.escape((name_field + f' · {row["voice_token"]}') if row["voice_token"] else name_field)
        supplement = row.get("supplement")
        if supplement:
            controls = row["source_controls"]
            tokens = [q["token"] for q in (controls.get("body_prefix"), controls["terminal"]) if q is not None]
            line = (f'<strong>{base.escape(supplement["zh"])}</strong><br><small>补译 · 槽 {base.escape(supplement["original_slot"])} · '
                    + " · ".join(f"<code>{base.escape(token)}</code>" for token in tokens) + "</small>")
        else:
            line_id = row["line_id"]
            line = base.format_link(line_id, path + "#" + line_id)
        cells.append(base.tr([f'@{row["operand_pc"]} / @{pc}', line, name_voice,
                              base.escape(describe_submission(row))], row["director_anchor"]))
    extra = local["original_extra_body_wrapper"]
    note = ""
    if extra:
        note = (f'<p>@{extra["pc"]} 再调用 +11324(0)，沿用 @{extra["retained_h462_pc"]} 的无音名记录。'
                f'两次消费之间没有新 H462，已播放的 {extra["already_playing_as_observed"]} 在原受控样本中继续。</p>')
    return (
        "<details><summary>同源正文锚、原名与推进</summary>"
        "<p>H462 接收开启时先登记履历和待处理记录。原正文助手代为清框及启动显示，读位由正文任务写入。"
        "实际推进还受原输入、自动、跳读及读档条件影响。姓名与音名各自独立。音名为原请求候选，起播取决于本句是否启动、正文状态和语音开关。</p>"
        + base.table(("原操作数 / H462", "中文正文", "原姓名 / 音名", "原续行"), cells)
        + note + "</details>"
    )


def render_menu(base, local, known, legacy):
    menu = local["menu"]
    if not menu:
        return ""
    rows = []
    for option in menu["options"]:
        state = option["original_row_state"]
        gate = state["scene_sets_disabled"]
        idx = option["row"]
        click = f'显示时，G854[{idx}]=0 可确认；非零显示灰字且不受理。'
        if gate:
            when = gate["when"]
            cond = "G801 非零" if "G_nonzero" in when else "G801 为零，或 G1 & G2 & G3 的按位与为零"
            click += f' 本场在 @{gate["store_pc"]} 因{cond}写 G854[{idx}]=1。'
        for branch in option["branches"]:
            writes = ", ".join(f'G{r["target"]["index"]}={r["value"]}' for r in branch["writes"])
            rows.append(base.tr([base.escape(option["label_zh"]), base.escape(click), str(option["native_confirmation_code"]),
                                 legacy.link_node(base, branch["target"], known), base.escape(writes), f'@{branch["ret_pc"]}']))
    skip = menu["SsSkip_original"]
    intro = (f'<h2>原选择 @{menu["h491_pc"]}</h2>'
             f'<p>抵达此处，G786 为零时在 @{menu["wrapper_pc"]} 进普通选择。'
             '若 G905 &amp; (G907 != G808) 的按位与非零，回放 G807 里已有的选择，普通框不开。'
             '其余普通路径由 FUNC_LIB +516 保存行数，+1348 提交各行，+1792 显示 G812。'
             f'G786 非零走 @{skip["call_pc"]} 的 SsSkip 独立控件。若 G910 非零，从 @{skip["abort_RET_pc"]} 返回父级。</p>'
             "<p>普通控件用鼠标释放确认可选行，先记此行已读，再提交该行的原确认码。禁用行仍在原位置显示灰字。</p>")
    routing = menu.get("pre_H491_routing")
    if routing:
        bypass = routing["G913_nonzero_no_H491"]
        intro += (f'<p>本场前段先用 G798 预设 G913。G798 非零设 0，其余设 1。'
                  f'到原分流 @{routing["local_split"]}，G913 为零进入 @{routing["G913_zero_to_menu_prelude"]} 的菜单前导。'
                  f'非零走 @{bypass["pcs"][4]} 的原场尾，进入 {base.escape(bypass["target"])}。</p>')
    return intro + base.table(("菜单行", "显示与确认条件", "原确认码", "原后继", "原写入", "原 RET"), rows)


def render_gates(base, local):
    groups = local.get("original_G905_numbered_bgm_groups")
    if not groups:
        return ""
    actions = []
    for group in groups:
        effects = []
        for effect in group["ordered_effects"]:
            op = effect["operation"]
            if op == "global.set":
                detail = f'写 G{effect["global"]}={effect["value"]}'
            else:
                detail = base.OP_LABELS[op] + " " + "，".join(f"{base.PARAM_LABELS.get(k, k)} {v}"
                                                               for k, v in effect["args"].items())
            effects.append(f'@{effect["pc"]} {detail}')
        zero, nonzero = group["on_zero_pc"], group["on_nonzero_pc"]
        actions.append(base.tr([f'@{group["gate"]} / @{group["branch_pc"]}', f'@{zero} → @{nonzero}',
                                "<br>".join(base.escape(s) for s in effects), f'直接跳 @{nonzero}'], f'g905-{group["gate"]}'))
    return (
        "<details><summary>编号 BGM 与复合收尾的 G905 原门</summary>"
        "<p>只有 G905 为零才进入表中的整段作用域，每个列出的动作都受同一门。"
        "读档重放跳到原合流点。抵达存档句由 FUNC_LIB +11832 清 G905，+12004 还原快照，"
        "+19988 读 G783，+20052 另发重建曲目请求。</p>"
        + base.table(("门 / 原跳转", "G905=0 原指令范围", "仅 G905=0 的原动作", "G905 非零"), actions)
        + "</details>"
    )


def render_special(local):
    notes = []
    if "original_window_calls" in local:
        notes.append("<p>@52808、@60076 都按 G905 为零时即刻隐藏正文框。若 G813 仍有行，同时隐藏其普通选择框 G812，原行数保留。</p>")
    flow = local.get("original_G864_state_flow")
    if flow and "chapter_entry" in flow:
        notes.append(
            "<h2>首章开场画面条件</h2>"
            "<p>@336 把 G370 当前值写入 G912[1]。@504 读 G864，零值经 @516 直往 @612。"
            "非零才调用 @536 的 800 ms 黑场渐变和 @576 的画面等待。两助手还会查 G905，"
            "G905 非零时不登记这段黑场与等待，父脚本仍在 @600 清 G864 后到 @612。"
            "原受控新开样本带 G864=0。ScSkip +21128 和 SsSkip +20904 是全篇可静态确定的两个非零直写。"
            "序章至首章、首章至次场的 H57/H1/RET 交接分别验证可保留原来的 0 或 2。</p>"
        )
    return "".join(notes)


def render_scene(base, local, known, legacy):
    page = HERE / legacy.relative_scene_path(local["scene"])
    view = {**local, "lines": [r for r in local["lines"] if r[2]], "menu": None}
    view["before_first_line"] = [r for r in local["before_first_line"]
                                 if not r[4] or "callee_own_gate" not in r[4]]
    contents = legacy.render_scene(base, view, known)
    if local["scene"] == "s01_01a.sob":
        contents = contents.replace("经专项核对的本场稿", "较早的本场专项稿，黑场条件以本页为准")
    contents = re.sub(r"<details><summary>同源正文锚</summary>.*?</details>", "", contents, count=1)
    media_heading = "<h2>定稿素材</h2>"
    require(contents.count(media_heading) == 1, f"Original rendering marker differs: {local['scene']}")
    contents = contents.replace(media_heading, render_special(local) + render_menu(base, local, known, legacy) + media_heading)
    details = render_gates(base, local) + render_dialogue(base, local, page)
    return contents.replace("</main>", details + "</main>")


def generate():
    legacy = runpy.run_path(str(PREVIOUS / "生成核验.py"))
    legacy["render_scene"].__globals__["HERE"] = HERE
    legacy = type("OriginalRenderer", (), {k: staticmethod(v) for k, v in legacy.items() if callable(v)})
    base = legacy.load_base()
    base.HERE = HERE
    base.PARAM_LABELS["rule_edge_width_word"] = "原遮罩边缘字"
    inputs, paths = {}, {}
    for k, (path, fingerprint) in SOURCES.items():
        path = EVIDENCE / path if isinstance(path, str) else path
        paths[k] = path
        inputs[k] = legacy.pin(base, path, fingerprint)
    previous = load_json(paths["previous"])
    for key in ("catalogue", "catalogue_release"):
        ref = previous["inputs"][key]
        inputs[key] = legacy.pin(base, base.ROOT / ref["file"], ref["sha256"])
    raw_manifest_ref = previous["inputs"]["ot_baseline"]
    raw_manifest_path = base.ROOT / raw_manifest_ref["file"]
    stage_hashes = json.loads(checked_bytes(raw_manifest_path, raw_manifest_ref["sha256"]))["fingerprints"]
    old_index = previous["files"]["场景索引.jsonl"]
    old_rows = [json.loads(line) for line in checked_bytes(PREVIOUS / "场景索引.jsonl", old_index).splitlines()]
    known = {r["scene"] for r in old_rows}
    builder = runpy.run_path(str(OT / "生成逐场.py"))
    raw_decoder = runpy.run_path(str(builder["CODEC"]))
    control_decoder = runpy.run_path(str(paths["control_reader"]))
    with open_gzip(paths["h462_index"], "rt", encoding="utf-8") as original:
        text_index = by_scene(map(json.loads, original), "module")
    replacements = load_json(paths["h462_replacements"])
    exceptional = {(r["module"], r["h462"]): r for r in replacements["exception_coverage"]}
    require(set(exceptional) == set(EXCEPTION_DETAILS), "Missing seven source-proven replacement anchors")
    menus = {r["module"]: r for r in load_json(paths["menu_options"])["menus"]}
    bypasses = {r["module"]: r for r in load_json(paths["menu_paths"])["history"]["bypass_before_menu"]}
    bgm = load_json(paths["bgm_gates"])
    bgm_anchors = by_scene(bgm["requests"], "scene")
    g864_receipt = load_json(paths["first_chapter_g864"])
    variants_path = HERE / "补译.json"
    inputs["supplementary_translations"] = legacy.pin(base, variants_path)
    variants = load_json(variants_path)["variants"]
    previous_gap_name = "资源未结.jsonl"
    outputs = {previous_gap_name: checked_bytes(PREVIOUS / previous_gap_name, previous["files"][previous_gap_name]).decode("utf-8")}
    scene_index, counts = [], Counter()
    for summary in old_rows:
        scene, stem = summary["scene"], Path(summary["scene"]).stem
        machine = f"机器/{stem}.json"
        local = json.loads(checked_bytes(PREVIOUS / machine, previous["files"][machine]))
        raw_tag = f"各场/{stem}.json"
        stage = json.loads(checked_bytes(OT / raw_tag, stage_hashes[raw_tag]))
        require(stage["source_sha256"] == local["source_sha256"] == summary["source_sha256"],
                f"Source site and whole-work scope differ: {scene}")
        original = checked_bytes(builder["SOURCE"] / scene, stage["source_sha256"])
        module = raw_decoder["parse_container"](original, scene) if scene in (text_index.keys() | bgm_anchors.keys()) else None
        indexed_text = text_index.get(scene, [])
        annotate_text(builder, local, stage, module, indexed_text, variants, control_decoder, exceptional, counts)
        if indexed_text:
            lo, hi = indexed_text[0]["h462"] - 4, indexed_text[-1]["h462"] - 4
            local["before_first_line"] = [r for r in local["before_first_line"] if r[0] < lo]
            local["after_last_line"] = [r for r in local["after_last_line"] if r[0] > hi]
        annotate_menu(local, menus.get(scene), bypasses.get(scene))
        annotate_special(local, stage, module, g864_receipt)
        bgm_sites = bgm_anchors.get(scene, [])
        require(not bgm_sites or bgm["scene_files"][scene] == stage["source_sha256"], f"BGM gate scope differs: {scene}")
        instrument_gates(local, stage, (raw_decoder["decode"], module), bgm_sites)
        counts.update(lines=len(local["lines"]), old_lines=summary["lines"], menus=int(scene in menus),
                      menu_rows=len(menus[scene]["rows"]) if scene in menus else 0,
                      gated_menu_rows=1 if scene in menus and menus[scene]["script_row_gate"] else 0,
                      bgm_groups=len(bgm_sites), bgm_composite_groups=sum(r["body"] == "request_and_scene_tail" for r in bgm_sites),
                      bgm_composite_effects=sum(len(r["ordered_effects"]) for r in local.get("original_G905_numbered_bgm_groups", [])
                                                if r["body"] == "request_and_scene_tail"))
        outputs[machine] = base.jstr(local) + "\n"
        outputs[legacy.relative_scene_path(scene)] = render_scene(base, local, known, legacy)
        scene_index.append({**summary, "lines": len(local["lines"])})
    require({k: counts[k] for k in (NORMAL, CONDITIONAL, REPLACED, OTHER)} == replacements["inventory_counts"],
            "Text successor counts differ from original")
    require(all(counts["supplement_" + key] == expected for key, (_, expected) in variants.items())
            and sum(counts["supplement_" + key] for key in variants) == counts["lines"] - counts["old_lines"] == 95,
            "Supplementary translation anchor coverage differs")
    require((len(scene_index), counts["lines"], counts["menus"], counts["menu_rows"], counts["gated_menu_rows"],
             counts["bgm_groups"], counts["bgm_composite_groups"], counts["bgm_composite_effects"]) ==
            (413, 57865, 24, 54, 2, 2074, 327, 1962), "Original scope or qualified path counts differ")
    outputs["导演稿.html"] = legacy.index_page(base, scene_index, previous["catalog_version"])
    outputs["场景索引.jsonl"] = "".join(base.jstr(row) + "\n" for row in scene_index)
    outputs["版本.json"] = ""
    links = legacy.check_links(base, HERE, outputs)
    counts = {k: v for k, v in counts.items() if not k.startswith("supplement_")}
    final_counts = {**previous["counts"], **counts, "supplemental_lines": 95}
    manifest = {k: v for k, v in previous.items() if k not in ("files", "checked_navigation_links")}
    manifest.update({"schema": "vn-ot-whole-source-director/2", "version": "ot-whole-source-r02",
                     "inputs": {**previous["inputs"], **inputs},
                     "counts": final_counts, "checked_navigation_links": links,
                     "files": {name: digest(value.encode("utf-8")) for name, value in outputs.items() if name != "版本.json"},
                     "acceptance": "原 H462、原选择、原编号 BGM 与复合收尾逐位复算。原画音、全路线自然输入、程序一致性仍待对应证据。"})
    outputs["版本.json"] = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    return manifest, outputs


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write a freshly staged version")
    args = parser.parse_args()
    manifest, output = generate()
    if args.write and (HERE / "版本.json").exists():
        raise SystemExit("This version is frozen. Run without --write to verify.")
    for name, content in output.items():
        path, data = HERE / name, content.encode("utf-8")
        if args.write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        else:
            checked_bytes(path, digest(data))
    print(json.dumps({k: manifest[k] for k in ("version", "counts", "checked_navigation_links")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
