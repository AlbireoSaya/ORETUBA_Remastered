"""回读并校正 OT 开场 cross 的共用调用路径。"""
from argparse import ArgumentParser
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "第一章-r02"
PREVIOUS_SHA = "0b9424db4a8002a1b7ff5ca997566e3bd4d780d9ae20dfdb20f4a75a8f069eaf"
CHAPTER = "s01_01a.sob"
CHAIN = {
    "parent_pc": 772,
    "parent_helper": 108908,
    "g905_early_return_pc": 108932,
    "forward_call": 108996,
    "forward_helper": 107292,
    "cross_factory_call": 107692,
    "after_cross_jump": 107716,
    "mark_present_call": 108308,
    "present_helper": 105280,
    "script_swap_call": 105300,
    "script_swap_helper": 163864,
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def load_renderer():
    spec = spec_from_file_location("ot_chapter_frozen_r02", PREVIOUS / "生成核验.py")
    previous = module_from_spec(spec)
    spec.loader.exec_module(previous)
    renderer = previous.load_renderer()
    renderer.HERE = HERE
    renderer.PARAM_LABELS["rule_edge_width_word"] = "原遮罩边缘字"
    return renderer


def verify_forward_chain(renderer, manifest):
    origin = renderer.ROOT / manifest["inputs"]["original_func_lib"]["file"]
    raw = origin.read_bytes()
    check(sha256(raw).hexdigest() == manifest["inputs"]["original_func_lib"]["sha256"], "Original function buffer changed")
    decoder = renderer.runpy.run_path(str(renderer.ROOT / manifest["inputs"]["sober"]["file"]))
    lib = decoder["parse_container"](raw, origin.name)
    by_pc = {row["codeoffset"]: row for row in decoder["decode"](lib)}
    expected = {
        108932: (1, None), 108996: (4, 107292), 109020: (1, None),
        107692: (5, 251), 107716: (6, 108308), 108308: (4, 105280), 105300: (4, 163864)
    }
    for pc, (opcode, value) in expected.items():
        op = by_pc[pc]
        words = [r["value"] for w in op["operands"] for r in w["relocations"]]
        check(op["op"] == opcode and (value is None or words[0] == value), f"Original chain differs at +{pc}")
    evidence = renderer.EXISTING / "sol-3126-ot-shared-call-108908/callers-r01.json"
    report = renderer.EXISTING / "sol-3126-ot-shared-call-108908/INTEGRATE.md"
    return ({
        "transition_callers_3126": {"file": renderer.relative(evidence), "sha256": renderer.digest(evidence)},
        "transition_helper_3126": {"file": renderer.relative(report), "sha256": renderer.digest(report)},
    }, [renderer.original_instruction(by_pc[pc]) for pc in expected])


def correction_note():
    return {
        "label": "开场整图 cross 的原库调用链",
        "positions": [772],
        "evidence": "transition_helper_3126",
        "text": (
            "正常动画的 +772 进入 +108908，由 +108996 转发 +107292。"
            "选择字 0xFFFFFFFF 时在 +107692 发 H251，+107716 再跳到 +108308，"
            "经 +105280 和其内 +105300 发 +163864。"
            "这里保存动画 cross 建立、脚本槽交换和末拍物理换面的各自原位。"
            "G905 后台寻档在 +108932 早返。"
        ),
    }


def generate():
    renderer = load_renderer()
    old = PREVIOUS / "版本.json"
    check(renderer.digest(old) == PREVIOUS_SHA, "Expected frozen chapter r02")
    manifest = renderer.read_json(old)
    pins, source = verify_forward_chain(renderer, manifest)
    manifest["inputs"].update(pins)
    manifest["inputs"]["chapter_r02_manifest"] = {"file": renderer.relative(old), "sha256": PREVIOUS_SHA}
    manifest["version"] = "ot-chapter01-r03"
    manifest["revision_evidence"].extend(["transition_helper_3126", "transition_callers_3126"])
    rules = renderer.read_json(renderer.ROOT / manifest["inputs"]["rules"]["file"])["rules"]
    callers = renderer.read_json(renderer.ROOT / pins["transition_callers_3126"]["file"])
    original = {(site["module"], site["pc"]): site for site in callers["sites"]}
    renamed = 0
    output = {}
    for r in manifest["scenes"]:
        reader_input = PREVIOUS / r["machine"]
        check(renderer.digest(reader_input) == manifest["files"][r["machine"]], f"Frozen r02 scene differs: {r['scene']}")
        scene = renderer.read_json(reader_input)
        for call in scene["source_calls"]:
            if call["function"] != "FUNC_LIB+108908":
                continue
            width, selector, duration = call["stack_top_first"]
            site = original[(scene["scene"], call["pc"])]
            check(site["sha256"] == scene["source_sha256"] and site["raw_literals"] == [duration, selector, width],
                  f"3126 raw push order differs: {scene['scene']} +{call['pc']}")
            call["performance"]["args"] = {"rule_edge_width_word": width, "rule": selector, "duration_word": duration}
            renamed += 1
        if scene["scene"] == CHAPTER:
            fog = scene["first_chapter_actions"]["fog"]
            fog["script_context_exchanges"][0].update(CHAIN)
            fog["opening_forward_original_instruction_slice"] = source
            fog["evidence"].append("transition_helper_3126")
            scene["notes"].insert(3, correction_note())
        output[r["machine"]] = renderer.jstr(scene) + "\n"
        page = r["page"]
        html = renderer.scene_page(scene, scene["notes"], HERE / page, rules, manifest["inputs"])
        if scene["scene"] == CHAPTER:
            difference = manifest["known_product_difference"]
            comparison = renderer.ROOT / manifest["inputs"][difference["evidence"]]["file"]
            link = renderer.format_link("专项对照原报告", renderer.path_link(HERE / page, comparison))
            html = html.replace("</main>", f'<h2>本章 build16 对照</h2><p>{renderer.escape(difference["summary"])} {link}</p></main>')
        output[page] = html
    manifest["parameter_label_changes"] = {
        "helper": 108908, "value_changed": False, "count": renamed,
        "old_label": "mode", "new_label": "rule_edge_width_word", "original_evidence": "transition_callers_3126"
    }
    output["导演稿.html"] = renderer.index_page(manifest).replace(
        "</main>", '<p>r03 校正正篇开场 cross 的原库调用链，保留 r02 定稿素材联结。'
        '<a href="各场/s01_01a.html">回查看第一章</a>。</p></main>'
    )
    manifest["checked_navigation_links"] = renderer.verify_navigation(output)
    manifest["files"] = {name: sha256(text.encode("utf-8")).hexdigest() for name, text in output.items()}
    output["版本.json"] = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    return manifest, output


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    manifest, output = generate()
    for name, text in output.items():
        path = HERE / name
        data = text.encode("utf-8")
        if args.write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        else:
            check(path.is_file() and path.read_bytes() == data, f"Frozen r03 artefact differs: {name}")
    print(json.dumps({key: manifest[key] for key in ("version", "checked_navigation_links",
                                                   "parameter_label_changes", "asset_relationships")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
