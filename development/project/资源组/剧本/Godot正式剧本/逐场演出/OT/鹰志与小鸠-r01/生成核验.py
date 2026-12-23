"""生成《鹰志与小鸠》及下一处原选择合流的同源稿。"""
from argparse import ArgumentParser
from collections import Counter
from contextlib import closing
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
from urllib.parse import quote


HERE = Path(__file__).resolve().parent
R02_BUILD = HERE.parent / "第一章-r02/生成核验.py"
COMMON = HERE.parent / "共用转场-r01"
PATH_VERSION = "ot-s01-03-r01"


def load_tools():
    spec = spec_from_file_location("ot_first_chapter_r02", R02_BUILD)
    first_chapter = module_from_spec(spec)
    spec.loader.exec_module(first_chapter)
    return first_chapter, first_chapter.load_renderer()


def index_page(renderer, package):
    body = (
        "<h1>OT《鹰志与小鸠》及后一处选择</h1>"
        "<p>从两条已核的序章选择臂汇入《鹰志与小鸠》。此批完整记录正篇与后续两条短分支。"
        "到《别扭的早餐》首句确认等待为止。</p>"
    )
    scene_rows = []
    for row in package["scenes"]:
        link = renderer.format_link(row["title"], quote(row["page"]))
        outgoing = " / ".join(edge["target"] for edge in row["named_exits"])
        scene_rows.append(renderer.tr([link, renderer.escape(row["role"]), renderer.escape(outgoing),
                                       str(row["line_count"]), str(row["asset_count"])]))
    body += renderer.table(("原场", "位置", "后继", "正文锚", "素材调用"), scene_rows)
    end = package["boundary"]
    reader = renderer.READBOOK / end["readbook"]
    anchor = end["end_of_scope"]
    end_link = renderer.format_link(end["title"], renderer.path_link(HERE / "导演稿.html", reader) + "#" + anchor["line"])
    body += (
        f'<p>批次末界 {end_link} 的正文调用 @{anchor["h462_pc"]}，等待 @{anchor["input_wait_pc"]}。'
        '这里的原台词只用于确认跨场边界。</p>'
        '<p>两条普通分支分别保留 G797 赋值与继承路径。原貌中的变量、媒体、角色槽和输入条件在各场稿页可查。'
        '原窗口连续画音与自然选择实证仍待同条件核验。</p>'
        + renderer.format_link("本版证据与机读索引", quote("版本.json"))
    )
    return renderer.layout("OT《鹰志与小鸠》及后一处选择", body)


def build():
    r02, renderer = load_tools()
    editorial = HERE / "导演依据.json"
    schedule = renderer.read_json(editorial)
    scope = dict(schedule["scenes"])
    boundary = schedule["boundary"]
    renderer.HERE = renderer.OT / "第一章-r01"
    inputs = renderer.collect_inputs([*scope, boundary], False)
    _, baselines, _, _, rules, inputs_refs = inputs
    renderer.HERE = HERE
    renderer.PARAM_LABELS["rule_edge_width_word"] = "原遮罩边缘字"
    library, receipt = r02.verified_asset_db(renderer)
    refs = dict(inputs_refs)
    refs.update({
        "editorial": r02.pin(renderer, editorial),
        "catalog_release": r02.pin(renderer, receipt),
        "ot_baseline": refs["source"],
        "first_chapter_compiler": r02.pin(renderer, R02_BUILD),
        "common_transitions": r02.pin(renderer, COMMON / "版本.json"),
        "transition_next_original": r02.pin(
            renderer, renderer.EXISTING / "sol-3148-ot-multistage-scene-change/original-composed-r02.json")
    })
    refs["final_catalog"] = {"file": renderer.relative(renderer.FINAL_CATALOG), "sha256": r02.CATALOG_HASH}
    trans_file = COMMON / "换面用点.jsonl"
    trans_meta = renderer.read_json(COMMON / "版本.json")
    r02.check(renderer.digest(trans_file) == trans_meta["files"][trans_file.name], "Common transition inventory changed")
    trans = {(r["scene"], r["pc"]): r for r in renderer.read_rows(trans_file) if r["scene"] in scope}
    r02.check(trans[("s01_03a.sob", 960)]["animated_ms_with_zero_default"] == 1000, "The incoming white default differs")
    menus = renderer.read_json(renderer.STAGE_FILES["choice"])["menus"]
    menus = {row["module"]: row for row in menus}
    originals = {r["asset_key"]: r for r in renderer.read_rows(renderer.ORIGINALS)}
    members = renderer.read_json(renderer.STAGE_FILES["archive_line_sound"])["members"]
    variants = {}
    output = {}
    index = []
    stats = Counter()
    with closing(library), closing(renderer.read_database(renderer.ASSET_INDEX)) as indexed:
        for scene_name, role in scope.items():
            notes = schedule["notes"][scene_name]
            data = renderer.scene_record(scene_name, role, inputs, notes, menus, [], {}, {}, originals,
                                         members, indexed, None)
            r02.final_media(renderer, library, data, variants)
            data["shared_transition_calls"] = [row for (scene, _), row in trans.items() if scene == scene_name]
            width_schema = {r["pc"]: r for r in data["shared_transition_calls"] if r["fn_lib_entry"] == 108908}
            for call in data["source_calls"]:
                if call["pc"] not in width_schema:
                    continue
                shared = width_schema[call["pc"]]
                raw = call["stack_top_first"]
                r02.check(raw == list(reversed(shared["push_order"])), f"Source arguments changed: {scene_name} +{call['pc']}")
                call["performance"]["args"] = {
                    "rule_edge_width_word": raw[0], "rule": raw[1], "duration_word": raw[2]
                }
            stem = Path(scene_name).stem
            machine = f"机器/{stem}.json"
            html = f"各场/{stem}.html"
            output[machine] = renderer.jstr(data) + "\n"
            output[html] = renderer.scene_page(data, data["notes"], HERE / html, rules, refs)
            assets = data["assets"] + data["g850_line_sound"]
            stats.update(r["final_catalog"]["selection_status"] for r in assets)
            index.append({
                "scene": scene_name, "title": data["title"], "role": role, "page": html, "machine": machine,
                "named_exits": data["named_exits"], "source_sha256": data["source_sha256"],
                "line_count": len(data["h462_lines"]), "asset_count": len(assets),
                "source_instructions": len(data["original_instructions"]), "source_calls": len(data["source_calls"]),
                "original_continuous_av": "pending",
            })
        endpoint = renderer.entrance_record(boundary, inputs)
        edge = endpoint["end_of_scope"]["input_wait_pc"]
        source_assets = [r for r in baselines[boundary]["asset_uses"] if type(r.get("site")) is int and r["site"] <= edge]
        indirect = [r for r in baselines[boundary]["indirect_line_sound_requests"] if r["pc"] <= edge]
        boundary_media = {"scene": boundary, "assets": source_assets, "g850_line_sound": indirect}
        r02.final_media(renderer, library, boundary_media, variants)
        endpoint["entry_media_calls"] = boundary_media["assets"] + boundary_media["g850_line_sound"]
    package = {
        "schema": "vn-ot-source-director-pack/1", "version": PATH_VERSION, "scope": "s01_03a through s01_04a entry",
        "inputs": refs, "scenes": index, "boundary": endpoint, "asset_relationships": dict(stats),
        "original_playthroughs_required": [
            "普通进入 03a，连看白场、SE785、震动、首句和原确认停音，再接后续连续章节",
            "03b 普通菜单两行各走到 04a 首句原等待。优先就地使用已证测试存点",
        ],
    }
    output["导演稿.html"] = index_page(renderer, package)
    package["checked_navigation_links"] = renderer.verify_navigation(output)
    package["files"] = {name: sha256(value.encode("utf-8")).hexdigest() for name, value in output.items()}
    output["版本.json"] = json.dumps(package, ensure_ascii=False, indent=2) + "\n"
    return package, output


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    pack, files = build()
    for name, value in files.items():
        path = HERE / name
        data = value.encode("utf-8")
        if args.write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        elif not path.is_file() or path.read_bytes() != data:
            raise ValueError(f"Frozen file differs: {name}")
    print(json.dumps({**{k: pack[k] for k in ("version", "asset_relationships", "checked_navigation_links")},
                      **{key: sum(row[key] for row in pack["scenes"])
                         for key in ("line_count", "asset_count", "source_instructions", "source_calls")}},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
