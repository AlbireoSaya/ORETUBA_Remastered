"""在冻结的 OT 全篇 r02 上合并序章和首章的原父分支差量。"""

from argparse import ArgumentParser
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
from urllib.parse import quote


HERE = Path(__file__).resolve().parent
OT = HERE.parent
PRIOR = OT / "全篇-r02"
COMPILATION = OT.parent.parent / "执行稿/OT首章原作编译-r02"
RECEIPT = COMPILATION / "original-scskip-receipt.json"
COMPILED = COMPILATION / "候选数据"
REVIEW = "工程记录/2026-11-28_对于OT全篇正文选择与读档原位r02的独立差审.md"
SOURCE_EVIDENCE = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
CHOICE_PROOF = SOURCE_EVIDENCE / "sol-3157-ot-choice-eligibility/original-choice-r01.json"
PROLOGUE_PROOF = SOURCE_EVIDENCE / "sol-3148-ot-multistage-scene-change/SOURCE.md"
G864_PROOF = COMPILATION.with_name("OT首章原作编译-r01") / "original-g864-receipt.json"
RULE_ADDENDUM = "规则增补.json"
INPUTS = {
    PRIOR / "版本.json": "99801c0a284202d17395752bbf6a5968a280242f4ff05e6df6b955cb93a621c0",
    COMPILED / "version.json": "4a7fb095db29ece00e9eb7fe60c93ee9f2617eb9c1ee7cea5a759873a164cf64",
    COMPILED / "chapter-contract.json": "ad5cc4ea3c9dd85a889899ab9e90d665189d8497bc4fe5b24e3c2a63f06b3455",
    RECEIPT: "7e6fc70543126c1fd15ef5fe506b205d01e592dfc6a134a86e49a33780efa989",
    PROLOGUE_PROOF: "b8fe815b8fa5bb12fba6cee46b5d657be64692af0b126a3f1bbf54f2c4ddcbd0",
    G864_PROOF: "2369ec89526e91a04c92a3c1265d5e3e4428dda7fab290bbc02ed2a684280a13",
    CHOICE_PROOF: "b4af41977d29cb742c35d2ee8d78c9a4c3929dff47df0f5ad9938bdb2b59cab4",
}
CHANGED = {
    "s00_00.sob": {"read_mark": 368, "skip_target_word": 369, "skip_handoff_pc": 796},
    "s01_01a.sob": {"read_mark": 369, "skip_target_word": 370, "skip_handoff_pc": 6008},
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fingerprint(data):
    return sha256(data).hexdigest()


def checked(path, expected):
    data = path.read_bytes()
    require(fingerprint(data) == expected, f"Frozen source changed: {path}")
    return data


def original_dispatch(builder, decoder, scene, expected_sha, refs, compilation_windows, receipt):
    spec = CHANGED[scene]
    mark, skip_word, destination = (spec[k] for k in ("read_mark", "skip_target_word", "skip_handoff_pc"))
    source = builder["SOURCE"] / scene
    module = decoder["parse_container"](checked(source, expected_sha), scene)
    instructions = {row["codeoffset"]: row for row in decoder["decode"](module)}
    expected_opcodes = {
        104: 32, 116: 23, 140: 8, 148: 8, 156: 5, 180: 19, 196: 32, 208: 19, 224: 32, 236: 32,
        248: 46, 264: 19, 280: 20, 296: 30, 308: 31, 320: 13, 336: 32, 368: 5, 392: 0, 396: 32,
        408: 30, 420: 1, 424: 31, 436: 13, 452: 32, 464: 30, 476: 6, 484: 6, 492: 31,
        504: 32, 516: 30, 528: 8, 536: 4, 560: 8, 568: 8, 576: 4, 600: 31,
    }
    require(all(instructions[pc]["op"] == opcode for pc, opcode in expected_opcodes.items()),
            f"Original dispatch instruction changed: {scene}")
    global_uses = {104: 905, 196: mark, 224: 905, 236: 786, 308: 912, 336: skip_word, 396: 910, 424: 912, 504: 864}
    jumps = {296: (2, 492), 408: (2, 424), 464: (2, 484), 476: (1, destination), 484: (1, 504), 516: (2, 612)}
    maps = module["maps"]
    require(all(maps[0].get(pc + 4) == val for pc, val in global_uses.items())
            and all(maps[4].get(pc + 4 * word) == target for pc, (word, target) in jumps.items())
            and maps[0].get(500) == 786 and maps[0].get(608) == 864
            and maps[1].get(160) == 9 and maps[1].get(372) == 0
            and maps[3].get(540) == 106396 and maps[3].get(580) == 105816,
            f"Original dispatch operand changed: {scene}")
    for pc, values in {140: [0], 148: [13], 320: [0, 4], 436: [0, 0], 492: [0], 528: [800],
                       560: [1], 568: [0], 600: [0]}.items():
        require(instructions[pc]["raw_operands"][:len(values)] == values,
                f"Original dispatch value changed: {scene}@{pc}")
    original_h0_name = maps[4][364]
    start = module["header"] + original_h0_name
    require(module["data"][start:module["data"].index(b"\0", start)] == b"ScSkip",
            f"Original child resource changed: {scene}")
    if scene == "s00_00.sob":
        require(maps[0].get(616) == 905 and maps[4].get(644) == 784
                and maps[1].get(672) == maps[1].get(760) == 0
                and all(instructions[pc]["op"] == op for pc, op in ((612, 32), (624, 23), (636, 30))),
                "S00_00 post-black G905 or OP child path differs")
    tested = [case for case in receipt["cases"] if case["sob_sha256"] == expected_sha]
    require(len(tested) == (5 if scene == "s01_01a.sob" else 0), f"Unexpected x86 sample scope: {scene}")
    first_window, request_window, return_window = compilation_windows
    require(first_window["condition"] == "(((G905 == 0) & H9(0,13)) & G369) | (G905 & (G786 != 0))"
            and request_window["save_departure_in"] == "G912[1]"
            and return_window["after_ScSkip"] ==
            {"G910_nonzero": 420, "G910_zero_and_G912_0_nonzero": 6008, "otherwise": 504},
            "Original ScSkip reviewed contract differs")
    return {
        "entry": {
            "start_pc": 104, "branch_pc": 296, "H9_pc": 156, "H9_args": [0, 13],
            "word_result": {"u32_bitwise_or": [
                {"u32_bitwise_and": [{"G_is_zero": 905}, {"native_result_at_pc": 156}, {"G_value": mark}]},
                {"u32_bitwise_and": [{"G_value": 905}, {"G_is_nonzero": 786}]},
            ]},
            "reads_H9_even_if_G905_nonzero": True,
            "on_zero": {"pc": 492, "write": {"G": 786, "value": 0}, "next_pc": 504},
            "on_nonzero": {"pc": 308, "address_setup_pc": [308, 320], "write": {
                "pc": 336, "from_G": skip_word, "to": {"G": 912, "slot": 1}},
                "h0": {"pc": 368, "target": "scskip.sob"}, "yield_pc": 392, "resume_pc": 396},
        },
        "return": {
            "resume_pc": 396,
            "G910_nonzero": {"read_pc": 396, "branch_pc": 408, "RET_pc": 420},
            "G910_zero_then_G912_slot_0": {"address_setup_pc": [424, 436], "read_pc": 452, "branch_pc": 464,
                                          "nonzero": {"jump_pc": 476, "next_pc": destination},
                                          "zero": {"jump_pc": 484, "next_pc": 504}},
            "G786_preserved_through_these_edges": True,
            "G912_preserved_through_these_edges": True,
        },
        "replay_samples": tested,
        "evidence": {k: refs[k] for k in ("compiled_contract", "scskip_x86")},
        "scope": "S01_01A bounded original x86 samples; S00_00 separately checked original branch and operands",
    }


def corrected_machine(scene, old, state, chapter_black, refs):
    old["original_scskip_parent"] = state
    flow = old["original_G864_state_flow"]
    flow["entry_G912"] = {**state["entry"]["on_nonzero"]["write"], "address_setup_pc": [308, 320],
                         "reach_when": {"branch_pc": 296, "word_result_nonzero": True},
                         "predicate_ref": "original_scskip_parent.entry.word_result"}
    black = {k: value for k, value in chapter_black.items() if k != "bounded_original_cases"}
    black["reachable_from_ScSkip_parent"] = [
        {"pc": 492, "case": "entry_word_result_zero", "G786": "set_to_0"},
        {"pc": 484, "case": "ScSkip_return_G910_zero_G912_slot_0_zero", "G786": "preserve"},
    ]
    if scene == "s01_01a.sob":
        black["bounded_original_cases"] = chapter_black["bounded_original_cases"]
        black["resume_action"] = {"pc": 628, "asset": "PIC/EF05A.ELG"}
    else:
        black["evidence"] = {"parent_dispatch": refs["prologue_original"],
                             "startup_case": refs["g864_x86"],
                             "startup_record": "startup_samples.source-s00-animated-entry-r01.json"}
        black["resume_action"] = {"G905_read_pc": 612, "G905_nonzero_jump_pc": 636, "G905_nonzero_target": 784,
                                  "G905_zero_calls": [[668, "op.sob"], [756, "movieplay.sob"]]}
    flow["chapter_entry"] = black
    phases = {row[0]: row for row in old["before_first_line"]}
    for call in black["nonzero_G864_local_calls"]:
        phases[call["pc"]][4] = {
            "gate": 504, "predicate": {"G_nonzero": 864}, "callee_own_gate": {"G_is_zero": 905},
            "on_zero_G864_pc": 612, "parent_entry_ref": "original_scskip_parent",
        }
    return old


def scene_entries(base, text, row, effective):
    state = row["original_scskip_parent"]
    mark = state["entry"]["word_result"]["u32_bitwise_or"][0]["u32_bitwise_and"][-1]["G_value"]
    src = state["entry"]["on_nonzero"]["write"]["from_G"]
    destination = state["return"]["G910_zero_then_G912_slot_0"]["nonzero"]["next_pc"]
    branch = state["entry"]["branch_pc"]
    gate = base.escape(f"((G905=0) & H9(0,13) & G{mark}) | (G905 & (G786≠0))")
    rows = [
        ("入口结果为零", "进入 @492 清 G786，再到 @504，G912[1] 不写入。"),
        ("入口结果非零", f"从 @308 建 G912[1] 地址，由 @336 把 G{src} 写入该槽。@368 进 ScSkip，@392 让出。"),
        ("ScSkip 回到 @396，G910 非零", "@408 后执行 @420 RET，退出原父段。"),
        ("ScSkip 回到 @396，G910 为零，G912[0] 非零", f"经 @464 落到 @476，跳 @{destination} 走原场尾。"),
        ("ScSkip 回到 @396，G910 和 G912[0] 都为零", "@464 转 @484，直达 @504。该回口保留 G786，也保留两个 G912 槽。"),
    ]
    reach = ("@612 先查 G905。零值走 @668 OP，随后 @756 MoviePlay。非零经 @636 跳 @784。"
             if row["scene"] == "s00_00.sob" else "@612 后开始准备 EF05A 雾景。")
    scope = ("序章父分支来自本场原指令。首章的非零实跑样本可核对同一助手的行为。"
             if row["scene"] == "s00_00.sob" else "原 x86 回执覆盖上述五个入口或回口样本，三个回口由受控子场结果进入。")
    block = (
        f'<section id="entry-control"><h2>原场头、跳场与黑场</h2><p>@156 取 H9(0,13)，@{branch} 检查结果 '
        f'<code>{gate}</code>。两个运算都是 32 位按位计算，比较结果为 0 或 1。</p>'
        + base.table(("到达条件", "原路径"), [base.tr([base.escape(a), base.escape(b)]) for a, b in rows])
        + "<p>仅沿表中两条正文入口到 @504。G864 为零时经 @516 直往 @612。非零时才调用 @536 的 800 ms 黑场和"
          " @576 的画面等待。两助手各自查 G905，非零时早返。父脚本在 @600 清 G864，再往 @612。</p>"
        + f"<p>{reach} {scope}</p></section>"
    )
    text = text.replace("经专项核对的本场稿", "较早的本场专项稿，场头条件以本页为准")
    text = text.replace("较早的本场专项稿，黑场条件以本页为准", "较早的本场专项稿，场头条件以本页为准")
    text, replaced = re.subn(r"<h2>首章开场画面条件</h2><p>.*?</p>", "", text, count=1)
    require(replaced == int(row["scene"] == "s01_01a.sob"), "Prior chapter rendering no longer matches")
    text = re.sub(r"<tr><td>@(?:536|576)</td><td>.*?</tr>", "", text)
    media = "<h2>定稿素材</h2>"
    require(text.count(media) == 1, "Prior scene media anchor no longer matches")
    text = text.replace(media, block + media)
    pattern = r'href="([a-z0-9_]+\.html)"'
    return re.sub(pattern, lambda m: f'href="{quote("../" + effective[Path(m[1]).stem + ".sob"]["director"])}"', text)


def mouse_rule(original, ref):
    samples = [sample for case in original["cases"] for sample in case["inputs"]]
    rejected = 0
    for sample in samples:
        mail = sample["mailbox"]
        require(mail["down"] == mail["held"] == 0xFFFFFFFF, "Ordinary mouse proof fires before release")
        if sample["G854_disabled"]:
            require(sample["capture_on_down"] == 0 and mail["up"] == 0xFFFFFFFF,
                    "Ordinary mouse proof captures or accepts a disabled row")
            rejected += 1
        else:
            require(sample["capture_on_down"] != 0 and mail["up"] == 20 + sample["row"],
                    "Ordinary mouse proof lost capture or release confirmation")
            events = sample["trace"]
            first_read = next(i for i, event in enumerate(events) if event["kind"] == "read_bank_write")
            publish = next(i for i, event in enumerate(events) if event.get("pc") == "0x4087a4")
            require(first_read < publish, "Ordinary mouse proof no longer writes read bit before action")
    require((len(samples) - rejected, rejected) == (7, 4), "Ordinary choice capture proof scope differs")
    return {
        "path": ["menu", "ordinary_visibility", "ordinary_mouse", "confirmation"],
        "before": "mouse release on enabled row",
        "after": "Acquire capture by pressing an enabled row. Only release accepted by that captured control commits the row.",
        "sequence": [
            {"input": "press", "enabled_row": True, "result": "capture_only"},
            {"input": "hold", "result": "no_action"},
            {"input": "release_accepted_by_captured_original_control", "result": ["set_row_read_bit", "publish_20_plus_row"]},
        ],
        "director": "普通选择框先在可用行按下时取得捕获。按住阶段没有确认，原控件受理这次松开才确认该行。先记该行已读，再送出 20 加零基行号。灰显行拒绝捕获和确认。",
        "original_bounded": {"accepted": 7, "rejected": 4, "evidence": ref},
    }


def apply_mouse(machine, rule):
    field = machine
    for key in rule["path"][:-1]:
        field = field[key]
    name = rule["path"][-1]
    require(field[name] == rule["before"], f"Prior mouse confirmation differs: {machine['scene']}")
    field[name] = rule["after"]
    field["original_capture_sequence"] = rule["sequence"]
    return machine


def director_index(base, rows, catalogue, rule):
    groups = defaultdict(list)
    for row in rows:
        flags = ' target="_blank" rel="noopener"' if row["version"] == "ot-whole-source-r02" else ""
        link = f'<a href="{quote(row["director"])}"{flags}>{base.escape(row["title"] + " · " + row["scene"])}</a>'
        machine = base.format_link("机读稿", quote(row["machine"]))
        if row["rule_addendum"]:
            link += " · " + base.format_link("普通选择的鼠标确认", "#ordinary-mouse")
            machine += " · " + base.format_link("共用规则增补", quote(RULE_ADDENDUM))
        groups[row["group"]].append(base.tr([link, machine, str(row["lines"]), str(row["assets"])]))
    content = [
        "<h1>OT 全篇原作演出</h1>",
        "<p>序章和首章采用更新后的场头原条件。其余 411 场沿用全篇 r02，点开场页时目录保留在原标签。</p>",
        f"<p>共享定稿素材库 {base.escape(catalogue)}。可沿各场的导演页或机器稿追查同一个原场。</p>",
        f'<h2 id="ordinary-mouse">普通选择的鼠标确认</h2><p>{base.escape(rule["director"])}</p>',
        "<p>" + " · ".join(base.format_link(name, "#" + quote(name)) for name in groups) + "</p>",
    ]
    for group, body in groups.items():
        content.extend([f'<h2 id="{base.escape(group)}">{base.escape(group)}</h2>',
                        base.table(("原章或服务", "机器记录", "正文锚", "素材调用"), body)])
    content.append(base.format_link("全篇场景路径表", "场景索引.jsonl"))
    content.append(" · " + base.format_link("固定版本", "版本.json"))
    return base.layout("OT 全篇原作演出", "".join(content))


def generate():
    legacy = runpy.run_path(str(OT / "全篇-r01/生成核验.py"))
    base = legacy["load_base"]()
    pin = lambda p, value: {"file": base.relative(p), "sha256": value}
    published_inputs = {**INPUTS, base.ROOT / REVIEW: "73d90ace801d027c978650665d428874d8b05861146e51421654d51f86281733"}
    data = {p: checked(p, checksum) for p, checksum in published_inputs.items()}
    prior = json.loads(data[PRIOR / "版本.json"])
    refs = {"compiled_contract": pin(COMPILED / "chapter-contract.json", INPUTS[COMPILED / "chapter-contract.json"]),
            "scskip_x86": pin(RECEIPT, INPUTS[RECEIPT]), "prologue_original": pin(PROLOGUE_PROOF, INPUTS[PROLOGUE_PROOF]),
            "g864_x86": pin(G864_PROOF, INPUTS[G864_PROOF])}
    windows = json.loads(data[COMPILED / "chapter-contract.json"])["host_requirements"]["entry_state"]["windows"]
    files = prior["files"]
    source_index = checked(PRIOR / "场景索引.jsonl", files["场景索引.jsonl"])
    rows = [json.loads(line) for line in source_index.splitlines()]
    menu_ref = prior["inputs"]["original_menus"]
    menus = {r["module"]: r["H491"] for r in json.loads(
        checked(base.ROOT / menu_ref["file"], menu_ref["sha256"]))["menus"]}
    rule = mouse_rule(json.loads(data[CHOICE_PROOF]), pin(CHOICE_PROOF, INPUTS[CHOICE_PROOF]))
    effective = {}
    for row in rows:
        scene, stem = row["scene"], Path(row["scene"]).stem
        prefix = "" if scene in CHANGED else "../全篇-r02/"
        version = "ot-whole-source-r03" if scene in CHANGED else prior["version"]
        if scene in menus:
            path = f"机器/{stem}.json"
            original = json.loads(checked(PRIOR / path, files[path]))
            require(original["menu"]["h491_pc"] == menus[scene], f"Ordinary menu anchor differs: {scene}")
            apply_mouse(original, rule)
        effective[scene] = {**row, "machine": prefix + f"机器/{stem}.json",
                            "director": prefix + f"各场/{stem}.html", "version": version,
                            "rule_addendum": RULE_ADDENDUM if scene in menus else None}
    require(len(effective) == 413 and len(menus) == 24 and (set(CHANGED) | set(menus)) <= set(effective), "Original OT scope changed")
    builder = runpy.run_path(str(OT / "生成逐场.py"))
    decoder = runpy.run_path(str(builder["CODEC"]))
    chapter_path = effective["s01_01a.sob"]["machine"]
    chapter_black = json.loads(checked(PRIOR / chapter_path, files[chapter_path]))["original_G864_state_flow"]["chapter_entry"]
    output = {}
    for scene in CHANGED:
        row = effective[scene]
        machine, page = row["machine"], row["director"]
        old = json.loads(checked(PRIOR / machine, files[machine]))
        state = original_dispatch(builder, decoder, scene, row["source_sha256"], refs, windows, json.loads(data[RECEIPT]))
        corrected = corrected_machine(scene, old, state, chapter_black, refs)
        output[machine] = base.jstr(corrected) + "\n"
        output[page] = scene_entries(base, checked(PRIOR / page, files[page]).decode("utf-8"), corrected, effective)
    output[RULE_ADDENDUM] = base.jstr({"ordinary_choice_mouse": rule, "all_H491_menus": menus}) + "\n"
    output["导演稿.html"] = director_index(base, effective.values(), prior["catalog_version"], rule)
    output["场景索引.jsonl"] = "".join(base.jstr(row) + "\n" for row in effective.values())
    output["版本.json"] = ""
    links = legacy["check_links"](base, HERE, output)
    manifest = {
        "schema": "vn-ot-whole-source-director-overlay/1", "version": "ot-whole-source-r03",
        "catalog_version": prior["catalog_version"], "counts": {**prior["counts"], "amended_source_scenes": 2, "reused_scenes": 411},
        "scene_roles": prior["scene_roles"], "effective_index": "场景索引.jsonl", "media_by_status": prior["media_by_status"],
        "parent": {"version": "../全篇-r02/版本.json", "sha256": INPUTS[PRIOR / "版本.json"]},
        "override_scene_keys": list(CHANGED), "reuse_policy": "场景索引直接打开有效场件，普通菜单另叠 rule_addendum",
        "shared_rule_addendum": RULE_ADDENDUM, "input_confirmation_menu_count": len(menus),
        "inputs": [pin(p, checksum) for p, checksum in published_inputs.items()],
        "files": {name: fingerprint(content.encode("utf-8")) for name, content in output.items() if name != "版本.json"},
        "checked_navigation_links": links,
        "acceptance": "原指令和有界 x86 证据。实际零售画音、真实子菜单输入、程序运行和全路线播放待验。",
    }
    output["版本.json"] = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    return manifest, output


def effective_machine(scene):
    manifest = json.loads((HERE / "版本.json").read_bytes())
    index = checked(HERE / "场景索引.jsonl", manifest["files"]["场景索引.jsonl"])
    selected = next((r for r in map(json.loads, index.splitlines()) if r["scene"] == scene), None)
    require(selected is not None, f"Unknown OT scene: {scene}")
    if scene in manifest["override_scene_keys"]:
        expected = manifest["files"][selected["machine"]]
    else:
        parent = json.loads(checked(HERE / manifest["parent"]["version"], manifest["parent"]["sha256"]))
        expected = parent["files"][selected["machine"].removeprefix("../全篇-r02/")]
    content = json.loads(checked(HERE / selected["machine"], expected))
    if selected["rule_addendum"]:
        rule = checked(HERE / RULE_ADDENDUM, manifest["files"][RULE_ADDENDUM])
        content = apply_mouse(content, json.loads(rule)["ordinary_choice_mouse"])
    return content


def main():
    parser = ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preview", action="store_true", help="generate and check links without publishing files")
    mode.add_argument("--write", action="store_true", help="publish the two corrected scenes and entry index")
    mode.add_argument("--scene", help="print the effective machine record including any shared rule delta")
    args = parser.parse_args()
    if args.scene:
        print(json.dumps(effective_machine(args.scene.lower()), ensure_ascii=False))
        return
    manifest, files = generate()
    if args.write:
        require(not (HERE / "版本.json").exists(), "This version is frozen")
    if not args.preview:
        for name, content in files.items():
            path = HERE / name
            data = content.encode("utf-8")
            if args.write:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            else:
                checked(path, fingerprint(data))
    print(json.dumps({"version": manifest["version"], "sha256": fingerprint(files["版本.json"].encode("utf-8")),
                      "changed": manifest["override_scene_keys"], "links": manifest["checked_navigation_links"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
