"""合并第一章独审差量及固定 r02 素材目录。默认只读对照。"""

from argparse import ArgumentParser
from collections import Counter
from contextlib import closing
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sqlite3


HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "第一章-r01"
BASE_HASH = "aaaae5c825f77d88711ec6d5a1224bb80dc13a61832282b7ae65f1e1a4b311d2"
CATALOG_HASH = "91a57e207a99a6120898760f54ff6edb4db0094a037d9f5ea02d7a34928e007b"
FOG_EXCHANGE_RANGE = (167388, 167548)


def load_renderer():
    spec = spec_from_file_location("ot_chapter_r01_renderer", PREVIOUS / "生成核验.py")
    renderer = module_from_spec(spec)
    spec.loader.exec_module(renderer)
    # r01 and r02 share the layout. Rebase generated links to the new directory.
    renderer.HERE = HERE
    renderer.FINAL_CATALOG = renderer.LIBRARY / "五源定稿候选/r02/catalog.sqlite3"
    return renderer


def check(condition, failure):
    if not condition:
        raise ValueError(failure)


def verify_baseline(renderer):
    manifest = PREVIOUS / "版本.json"
    check(renderer.digest(manifest) == BASE_HASH, "Frozen first chapter r01 differs")
    base = renderer.read_json(manifest)
    check(base["version"] == "ot-chapter01-r01", "Unexpected predecessor chapter version")
    return base


def verified_asset_db(renderer):
    catalog = renderer.FINAL_CATALOG
    receipt_path = catalog.with_name("verification.json")
    receipt = renderer.read_json(receipt_path)
    check(receipt["catalog_sha256"] == CATALOG_HASH and renderer.digest(catalog) == CATALOG_HASH,
          "Released r02 asset catalog does not match its published digest")
    for suffix in ("-journal", "-wal"):
        check(not catalog.with_name(catalog.name + suffix).exists(), "Final asset DB has an in-flight SQLite sidecar")
    db = sqlite3.connect(catalog.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    db.row_factory = sqlite3.Row
    return db, receipt_path


def pin(renderer, path):
    return {"file": renderer.relative(path), "sha256": renderer.digest(path)}


def verified_original_paths(renderer, manifest, fix):
    staging = renderer.EXISTING / "sol-3148-ot-multistage-scene-change"
    record = renderer.ROOT / "工程记录/2026-11-28_对于OT第一章与序章原作演出底稿r01的独立审查.md"
    comparison = renderer.ROOT / "临时/Godot-build16-OT-s01_01a-对照/验证报告.md"
    paths = {
        "chapter_r01_review": record,
        "build16_chapter_compare": comparison,
        "transition_original_source": staging / "SOURCE.md",
        "transition_original_receipt": staging / "original-composed-r02.json",
        "transition_original_fixture": staging / "probe_scene.py",
    }
    results = {name: pin(renderer, path) for name, path in paths.items()}
    check(results["chapter_r01_review"]["sha256"].startswith("b3e08c95"), "Different r01 independent review")
    report = comparison.read_text(encoding="utf-8")
    check(fix["product_comparison"]["pck_sha256"] in report and
          all(f"+{pc}" in report for pc in fix["product_comparison"]["missing_source_positions"]),
          "Build16 fixed source-position comparison differs")
    wrappers = renderer.read_json(renderer.ROOT / manifest["inputs"]["fog_wrappers"]["file"])["cases"]
    expected = {
        "property_state2": [(72196, 208)], "cancel": [],
        "property_state3": [(72088, 215)], "property_state4": [(72088, 215)],
        "cancel_slot0_present": [(71740, 208)],
    }
    for name, sequence in expected.items():
        calls = wrappers[name]["native_calls"]
        check([(c["pc"], c["handler"]) for c in calls] == sequence, f"Original haze fixture differs: {name}")
    return results, {name: wrappers[name] for name in expected}


def source_instructions(renderer, fix):
    builder = renderer.runpy.run_path(str(renderer.OT / "生成逐场.py"))
    decoder = renderer.runpy.run_path(str(builder["CODEC"]))
    lib = builder["SOURCE"] / "func_lib.sob"
    raw = lib.read_bytes()
    frozen_index = renderer.read_json(renderer.OT / "版本-r01.json")
    ref = renderer.OT / "各场/func_lib.json"
    check(renderer.digest(ref) == frozen_index["fingerprints"]["各场/func_lib.json"], "OT func_lib source index changed")
    last = renderer.read_json(ref)
    check(sha256(raw).hexdigest() == last["source_sha256"], "Original func_lib changed")
    instructions = decoder["decode"](decoder["parse_container"](raw, lib.name))
    by_pc = {r["codeoffset"]: r for r in instructions}
    calls = {r["pc"]: r for r in last["calls"]}
    expected_calls = {
        105300: "FUNC_LIB+163864", 106888: "FUNC_LIB+39816", 107248: "H251",
        107272: "FUNC_LIB+105280", 109508: "H251", 109532: "FUNC_LIB+105280",
        71740: "H208", 72088: "H215", 72196: "H208",
    }
    for pc, name in expected_calls.items():
        check(calls[pc]["function"] == name, f"Original helper relation differs at +{pc}")
    check(calls[105300]["stack_top_first"] == [1], "Task-slot exchange helper no longer takes original argument 1")
    for pc in (71556, 71776):
        check(by_pc[pc]["operands"][0]["relocations"][0]["value"] == 905, f"G905 early return anchor differs at +{pc}")
    check(any(rel["value"] == 781 for word in by_pc[71812]["operands"] for rel in word["relocations"])
          and by_pc[71824]["operands"][0]["raw"] == 0, "G781 read/clear anchors differ")
    swap_slice = [renderer.original_instruction(row) for row in instructions
                  if FOG_EXCHANGE_RANGE[0] <= row["codeoffset"] <= FOG_EXCHANGE_RANGE[1]]
    check([r[0] for r in swap_slice if any(rel[2] == 820 for word in r[-1] for rel in word[1])]
          == [167388, 167440, 167468, 167520], "G820 four reads/address selections differ")
    for change in fix["script_context_exchanges"]:
        check(tuple(change["g820_exchange_instruction_range"]) == FOG_EXCHANGE_RANGE,
              "Editorial exchange range disagrees with source anchors")
        relation = {
            change["cross_factory_call"]: "H251",
            change["mark_present_call"]: f'FUNC_LIB+{change["present_helper"]}',
            change["script_swap_call"]: f'FUNC_LIB+{change["script_swap_helper"]}',
        }
        check(all(expected_calls[pc] == target for pc, target in relation.items()), "Editorial helper anchors differ")
    return pin(renderer, lib), swap_slice


def final_media(renderer, db, scene, cache):
    formal, indirect = renderer.final_calls(db, scene["scene"], scene["assets"], scene["g850_line_sound"])
    check(len(formal) == len(scene["assets"]), f'Final catalog omits some formal requests of {scene["scene"]}')
    check(len(indirect) == len(scene["g850_line_sound"]), f'Final catalog omits some G850 requests of {scene["scene"]}')

    def connect(row, call):
        result = renderer.attach_asset(row, row.get("kind", "audio"), None, call)
        selected = result["final_catalog"]
        canonical = selected["canonical_id"]
        selected["selection_evidence"] = json.loads(call["selection_evidence_json"]) if call["selection_evidence_json"] else None
        if canonical is None:
            return result
        if canonical not in cache:
            item = db.execute("SELECT operation,composition_json FROM canonical_asset WHERE canonical_id=?",
                              (canonical,)).fetchone()
            check(item is not None, f"Missing canonical asset {canonical}")
            cache[canonical] = {"operation": item["operation"], "composition": json.loads(item["composition_json"])}
        selected.update(cache[canonical])
        return result

    scene["assets"] = [connect(row, formal[row["use_id"]]) for row in scene["assets"]]
    scene["g850_line_sound"] = [connect(row, indirect[(row["pc"], row["asset_key"])]) for row in scene["g850_line_sound"]]


def enrich_chapter(scene, fix, source, wrappers):
    calls = {r["pc"]: r for r in scene["source_calls"]}
    for change in fix["script_context_exchanges"]:
        parent = calls[change["parent_pc"]]
        action = parent["performance"]
        check(parent["function"] == f'FUNC_LIB+{change["parent_helper"]}'
              and action["args"]["duration_word"] == change["duration_ms"], "First-chapter parent duration differs")
    replacement = fix["fog_replacement"]
    positions = {r[0] for r in scene["original_instructions"]}
    check(all(set(note["positions"]) <= positions for note in [replacement, *fix["additional_notes"]]),
          "r02 editorial note is not fully tied to a chapter address")
    old_index = next(i for i, s in enumerate(scene["notes"]) if s["label"] == replacement["label"])
    scene["notes"][old_index:old_index + 1] = [replacement, *fix["additional_notes"]]
    fog = scene["first_chapter_actions"]["fog"]
    fog["script_context_exchanges"] = fix["script_context_exchanges"]
    fog["g820_exchange_original_instruction_slice"] = source
    fog["cleanup"] = fix["fog_cleanup"]
    fog["cleanup"]["original_wrappers"] = wrappers
    fog["lifecycle"] = "原脚本 G820 槽在各 cross 发起时交换。物理 DrawContext 与派生像素在各自末拍才交换。H208 当步清所持槽及派生面，并由管理器下一轮摘除任务。"
    fog["evidence"].extend(["chapter_r01_review", "original_func_lib", "transition_original_receipt"])
    scene["known_product_difference"] = fix["product_comparison"]


def exact_media_crosscheck(scenes):
    by_use = {row["use_id"]: row for s in scenes for row in s["assets"]}
    op = [by_use[n]["final_catalog"] for n in (4751, 4946)]
    check(op[0]["canonical_id"] == op[1]["canonical_id"] and op[0]["selection_status"] == "selected_user_movie"
          and op[0]["parts"][0]["byte_sha256"] ==
          "caaec10bbfa7877aa8a0bbccd651f5ee1a1d916f7bf8d6bb1fa5df39169d0e76",
          "The same approved subtitle MP4 should serve the two gated OP1 positions")
    keys = [by_use[n]["key"] for n in (4967, 4968)]
    check(keys == ["OT:BGM.LPK/bgm53a.ogg", "OT:BGM.LPK/bgm53b.ogg"] and
          by_use[4967]["final_catalog"]["canonical_id"] != by_use[4968]["final_catalog"]["canonical_id"],
          "First chapter intro and loop use separate original files")
    effect = by_use[4966]["final_catalog"]
    check(effect["geometry"]["native_size"] == [800, 600] and effect["geometry"]["raster_size"] == [1920, 1440],
          "Full-frame EF05A geometry differs")
    occurrences = [by_use[n] for n in (5091, 5098)]
    check(occurrences[0]["site"] != occurrences[1]["site"] and
          occurrences[0]["final_catalog"]["canonical_id"] == occurrences[1]["final_catalog"]["canonical_id"],
          "Vending positions must share the material and preserve independent uses")
    source = next(s for s in scenes if s["scene"] == "s01_02a.sob")
    sounds = [r for r in source["g850_line_sound"] if r["asset_key"] == "OT:SE.LPK/se623.ogg"]
    check([r["pc"] for r in sounds] == [14012, 16196, 17128, 17784] and
          len({r["final_catalog"]["canonical_id"] for r in sounds}) == 1 and
          sounds[0]["final_catalog"]["canonical_id"] is not None, "Four SE623 source requests must join one entity")


def generate():
    renderer = load_renderer()
    manifest = verify_baseline(renderer)
    delta = HERE / "导演差量.json"
    fix = renderer.read_json(delta)
    refs, wrappers = verified_original_paths(renderer, manifest, fix)
    refs["original_func_lib"], original_swap = source_instructions(renderer, fix)
    refs["chapter_r02_delta"] = pin(renderer, delta)
    refs["chapter_r01_manifest"] = {"file": renderer.relative(PREVIOUS / "版本.json"), "sha256": BASE_HASH}
    refs["chapter_r01_renderer"] = pin(renderer, PREVIOUS / "生成核验.py")
    db, receipt = verified_asset_db(renderer)
    refs["final_catalog"] = {"file": renderer.relative(renderer.FINAL_CATALOG), "sha256": CATALOG_HASH}
    refs["final_catalog_receipt"] = pin(renderer, receipt)
    manifest["inputs"].update(refs)
    rules = renderer.read_json(renderer.ROOT / manifest["inputs"]["rules"]["file"])["rules"]
    media_stats = Counter()
    variants = {}
    output = {}
    compiled = []
    chapter_page = "各场/s01_01a.html"
    with closing(db):
        for index in manifest["scenes"]:
            name = index["machine"]
            baseline = PREVIOUS / name
            check(renderer.digest(baseline) == manifest["files"][name], f"Frozen predecessor scene differs: {name}")
            scene = renderer.read_json(baseline)
            final_media(renderer, db, scene, variants)
            if scene["scene"] == "s01_01a.sob":
                enrich_chapter(scene, fix, original_swap, wrappers)
            media_rows = scene["assets"] + scene["g850_line_sound"]
            index["asset_binding"] = dict(Counter(r["final_catalog"]["selection_status"] for r in media_rows))
            media_stats.update(index["asset_binding"])
            compiled.append(scene)
            output[name] = renderer.jstr(scene) + "\n"
            page = index["page"]
            output[page] = renderer.scene_page(scene, scene["notes"], HERE / page, rules, manifest["inputs"])
    exact_media_crosscheck(compiled)
    manifest["version"] = "ot-chapter01-r02"
    manifest["asset_binding_counts"] = dict(media_stats)
    manifests = {
        "source_call_rows": sum(media_stats.values()),
        "bound_canonical_assets": len(variants),
        "bound_objects": len({part["object_id"] for s in compiled for row in s["assets"] + s["g850_line_sound"]
                              for part in row["final_catalog"]["parts"]}),
    }
    manifest["asset_relationships"] = manifests
    manifest["known_product_difference"] = fix["product_comparison"]
    manifest["revision_evidence"] = ["chapter_r01_review", "build16_chapter_compare",
                                     "transition_original_receipt", "final_catalog_receipt"]
    check(manifests["source_call_rows"] == 1273, "Source use denominator differs")
    disclaimer = '<h2>本章 build16 对照</h2><p>' + renderer.escape(fix["product_comparison"]["summary"])
    contrast = renderer.path_link(HERE / chapter_page, renderer.ROOT / refs["build16_chapter_compare"]["file"])
    output[chapter_page] = output[chapter_page].replace(
        "</main>", disclaimer + " " + renderer.format_link("专项对照原报告", contrast) + "</p></main>"
    )
    output["导演稿.html"] = renderer.index_page(manifest)
    render = output["导演稿.html"]
    hidden = renderer.format_link("查看第一章实际差异", "各场/s01_01a.html")
    statement = "r02 已按原调用关联共享定稿素材库，并补足两次雾任务交换和两路清理。"
    output["导演稿.html"] = render.replace("</main>", f"<p>{statement} {hidden}</p></main>")
    manifest["checked_navigation_links"] = renderer.verify_navigation(output)
    manifest["files"] = {name: sha256(text.encode("utf-8")).hexdigest() for name, text in output.items()}
    output["版本.json"] = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    return manifest, output


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="生成 r02 文件")
    args = parser.parse_args()
    manifest, output = generate()
    for name, text in output.items():
        path = HERE / name
        data = text.encode("utf-8")
        if args.write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        else:
            check(path.is_file() and path.read_bytes() == data, f"Frozen r02 output differs: {name}")
    print(json.dumps({k: manifest[k] for k in ("version", "checked_navigation_links", "asset_binding_counts",
                                             "asset_relationships")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
