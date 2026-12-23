"""Compare the public scene export to the source index and load the exported paths in Godot."""

import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import sqlite3
import struct
import subprocess
import sys


HERE = Path(__file__).resolve().parent
LIBRARY = HERE.parent
WORK = HERE.parents[2]
REPO = HERE.parents[4]
INDEX = REPO / "工具/五源素材索引/asset-index.sqlite3"
CATALOG = LIBRARY / "catalog-r01.sqlite3"
SCRIPT = REPO / "工程/我们没有翅膀/解包/SCRIPT/s04_06j2.sob"
GODOT = REPO / "工具/Godot便携/4.7.2-stable/Godot_v4.7.2-stable_win64_console.exe"
PROTOTYPE = REPO / "子代理工作区/ISSUE-20261126-01/repo" / WORK.relative_to(REPO) / "编程组/Godot试玩"
PROFILES = ("original", "preferred")


def sha256(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def run(args, log):
    args = [str(arg) for arg in args]
    result = subprocess.run(
        args,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=60,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    log.write_text(result.stdout + result.stderr, encoding="utf-8")
    if result.returncode:
        raise RuntimeError(f"Exit code {result.returncode}: {args}. See {log}")
    return result.stdout


def read_source():
    with sqlite3.connect(INDEX.as_uri() + "?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        scene = json.loads(db.execute(
            "SELECT record_json FROM scene WHERE source = 'OT' AND scene = ?", (SCRIPT.name,)
        ).fetchone()[0])
        uses = [dict(row) for row in db.execute(
            """SELECT use_id, site_json, kind, asset_key, status, record_json, resolved
                 FROM asset_use WHERE source = 'OT' AND scene = ? ORDER BY use_id""", (SCRIPT.name,)
        )]
        assets = {
            row[0]: json.loads(row[1])
            for row in db.execute(
                """SELECT DISTINCT a.asset_key, a.record_json FROM asset a JOIN asset_use u
                   ON a.source = u.source AND a.asset_key = u.asset_key
                   WHERE u.source = 'OT' AND u.scene = ?""", (SCRIPT.name,)
            )
        }
    assert scene["role"] == "plot" and scene["uses"] == len(uses) == 39
    assert len(assets) == 37
    for use in uses:
        use["native"] = json.loads(use.pop("record_json"))
        use["site"] = json.loads(use.pop("site_json"))
    return scene, uses, assets


def verify_scene_bytes(scene, uses):
    sys.path.insert(0, str(WORK / "编程组/原作语义"))
    from source_ir import decode, parse_container

    raw = SCRIPT.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == scene["sha256"]
    module = parse_container(raw, SCRIPT.name)
    decode(module)
    by_pc = {row["codeoffset"]: row for row in module["items"]}
    calls = {}
    for use in uses:
        pc = use["site"]
        instruction = by_pc[pc]
        target = instruction["operands"][0]["relocations"][0]
        prefix = {(5, 1): "H", (4, 3): "FUNC_LIB+"}
        call = prefix[(instruction["op"], target["table"])] + str(target["value"])
        assert call == use["native"]["call"], (pc, call, use["native"]["call"])
        calls[str(pc)] = call
    final_record = module["items"][-1]
    assert final_record["end_codeoffset"] == scene["code_bytes"]
    return {
        "source": str(SCRIPT),
        "sha256": scene["sha256"],
        "decoded_records": len(module["items"]),
        "code_end_exclusive": final_record["end_codeoffset"],
        "distinct_use_sites": len(calls),
        "verified_calls": calls,
        "module_links": scene["module_links"],
    }


def verify_export(export, profile, scene, uses, assets):
    assert export["source"] == "OT" and export["scene"] == SCRIPT.name
    assert export["profile"] == profile
    assert export["scene_scope"]["status"] == "selected"
    assert export["scene_native"] == scene
    exported_uses = {row["use_id"]: row for row in export["uses"]}
    assert len(exported_uses) == len(export["uses"]) == len(uses)
    for use in uses:
        row = exported_uses[use["use_id"]]
        for field in ("site", "kind", "asset_key", "status"):
            assert row[field] == use[field], (use["use_id"], field)
        assert row["is_resolved"] == bool(use["resolved"]), use["use_id"]
        assert row["role"] == use["native"]["role"]
        assert row["native"] == use["native"], use["use_id"]
    exported_assets = {asset["asset_key"]: asset for asset in export["assets"]}
    assert sorted(exported_assets) == sorted(assets)
    assert len(exported_assets) == len(export["assets"])
    for key, asset in exported_assets.items():
        assert asset["native"] == assets[key], key
    return exported_uses, exported_assets


def build_plan(asset_maps, indexed_assets):
    files = {}
    for assets in asset_maps.values():
        for key, asset in assets.items():
            variant = asset["resolved"]
            if variant is None:
                continue
            path = Path(variant["path"])
            assert path.is_absolute() and path.is_file(), (key, variant)
            item = {"path": variant["path"], "kind": asset["kind"]}
            if asset["kind"] == "image":
                src = indexed_assets[key]
                original_size = [src["width"], src["height"]]
                assert asset["native"]["width"] == original_size[0]
                assert asset["native"]["height"] == original_size[1]
                bindings = asset["native"]["bindings"]
                item["logical_size"] = original_size
                item["origin"] = [bindings["elg_offset_x"], bindings["elg_offset_y"]]
            if item["path"] in files:
                assert files[item["path"]] == item, key
            files[item["path"]] = item
    return {"files": list(files.values())}


def read_upscaled_files(assets):
    states = {}
    for key, asset in assets.items():
        if asset["kind"] != "image" or not asset["resolved"]:
            continue
        variant = asset["resolved"]
        if not variant.get("texture_scale"):
            continue
        path = Path(variant["path"])
        with path.open("rb") as handle:
            header = handle.read(24)
        assert header[:16] == b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR", key
        pixel_size = list(struct.unpack(">II", header[16:24]))
        assert pixel_size == [variant["width"], variant["height"]], key
        digest = sha256(path)
        assert digest == variant["sha256"], key
        states[key] = {"path": str(path), "pixel_size": pixel_size, "sha256": digest}
    return states


def verify_samples(asset_maps, source_assets, files):
    coverage = {}
    for profile, assets in asset_maps.items():
        replacements = []
        results = Counter()
        for key, asset in assets.items():
            variant = asset["resolved"]
            if variant is None:
                results["library_unavailable"] += 1
                continue
            row = files[variant["path"]]
            src = source_assets[key]
            kind = asset["kind"]
            if variant.get("sha256"):
                assert row["file_sha256"] == variant["sha256"], key
            is_original = asset["original"] is not None and variant["path"] == asset["original"]["path"]
            if profile == "original":
                assert is_original, key
            if kind == "image":
                assert row["result"] == "image_loaded", (key, row)
                assert row["scales_full_texture"], key
                assert row["texture_size"] == row["image_size"]
                assert row["rect_size"] == [src["width"], src["height"]]
                assert row["rect_position"] == [src["bindings"]["elg_offset_x"], src["bindings"]["elg_offset_y"]]
                assert row["image_size"] == [variant["width"], variant["height"]]
                if variant.get("rgba_sha256"):
                    assert row["rgba8_sha256"] == variant["rgba_sha256"], key
                if is_original:
                    assert row["rgba8_sha256"] == src["visual_sha256"], key
                else:
                    assert row["image_size"][0] * src["height"] == row["image_size"][1] * src["width"], key
                    assert row["image_size"][0] > src["width"], key
                    assert variant["texture_scale"] == [row["image_size"][0] / src["width"]] * 2, key
                    replacements.append(key)
            elif kind == "audio":
                assert row["result"] == "audio_loaded" and row["peak"] > 0.0, (key, row)
                if is_original:
                    assert row["file_sha256"] == src["raw_sha256"], key
                    assert abs(row["duration_seconds"] - src["samples"] / src["sample_rate"]) < 0.03, key
            elif kind == "video":
                if is_original:
                    assert row["file_sha256"] == src["raw_sha256"]
                expected = "video_loaded" if Path(row["path"]).suffix.lower() == ".ogv" else "video_rejected"
                assert row["result"] == expected
                if expected == "video_loaded":
                    video = next(stream for stream in src["bindings"]["streams"] if stream["codec_type"] == "video")
                    assert row["video_texture_size"] == [video["width"], video["height"]]
            else:
                assert row["result"] == "raw_only" and row["file_sha256"] == src["raw_sha256"], key
            results[row["result"]] += 1
        coverage[profile] = {"asset_results": dict(results), "upscaled_assets": replacements}
    assert coverage["preferred"]["upscaled_assets"], "Selected scene lacks a preferred upscaled asset"
    assert all("library_unavailable" not in result["asset_results"] for result in coverage.values())
    assert coverage["preferred"]["asset_results"].get("video_loaded") == 1
    return coverage


def write_use_report(path, uses, use_maps, asset_maps, files):
    base_fields = ["use_id", "site", "kind", "status", "role", "name", "asset_key", "condition", "call", "via"]
    selected_fields = [f"{profile}_{field}" for profile in PROFILES for field in ("product_status", "result", "path")]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        report = csv.DictWriter(handle, fieldnames=base_fields + selected_fields, dialect="excel-tab")
        report.writeheader()
        for use in uses:
            source = use["native"]
            row = {field: use.get(field, source.get(field, "")) for field in base_fields}
            row["via"] = json.dumps(source.get("via", []), ensure_ascii=False)
            for profile in PROFILES:
                exported = use_maps[profile][use["use_id"]]
                variant = asset_maps[profile].get(use["asset_key"], {}).get("resolved")
                row[f"{profile}_product_status"] = exported["product_status"]
                row[f"{profile}_path"] = variant["path"] if variant else ""
                row[f"{profile}_result"] = files[variant["path"]]["result"] if variant else "library_unavailable"
            report.writerow(row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--catalog", type=Path, default=CATALOG)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir()

    production_cli = LIBRARY / "asset_library.py"
    watched = [PROTOTYPE / name for name in ("project.godot", "main.gd", "main.tscn", "export_presets.cfg")]
    catalog = args.catalog.resolve()
    inputs = (
        INDEX, catalog, production_cli, GODOT, Path(__file__).resolve(),
        WORK / "编程组/原作语义/source_ir.py", HERE / "godot/probe.gd", HERE / "godot/project.godot", *watched,
    )
    input_digests = {str(path): sha256(path) for path in inputs}
    scene, uses, indexed_assets = read_source()
    source_evidence = verify_scene_bytes(scene, uses)
    use_maps, asset_maps = {}, {}
    for profile in PROFILES:
        export_path = out / f"scene-{profile}.json"
        run([
            sys.executable, "-B", "-X", "utf8", production_cli, "--catalog", catalog,
            "export", "OT", SCRIPT.name, "--out", export_path, "--profile", profile,
        ], out / f"export-{profile}.log")
        use_maps[profile], asset_maps[profile] = verify_export(read_json(export_path), profile, scene, uses, indexed_assets)

    plan = build_plan(asset_maps, indexed_assets)
    plan_path, receipt_path = out / "godot-input.json", out / "godot-receipt.json"
    write_json(plan_path, plan)
    godot_cmd = [
        GODOT, "--headless", "--path", HERE / "godot", "--log-file", out / "godot-engine.log",
        "--script", "res://probe.gd", "--", plan_path, receipt_path,
    ]
    upscaled_before = read_upscaled_files(asset_maps["preferred"])
    run(godot_cmd, out / "godot-console.log")
    upscaled_after = read_upscaled_files(asset_maps["preferred"])
    assert upscaled_before == upscaled_after
    receipt = read_json(receipt_path)
    files = {row["path"]: row for row in receipt["files"]}
    assert len(files) == len(receipt["files"]) == len(plan["files"])
    coverage = verify_samples(asset_maps, indexed_assets, files)
    for profile in PROFILES:
        coverage[profile]["product_use_statuses"] = dict(Counter(
            row["product_status"] for row in use_maps[profile].values()
        ))
    write_use_report(out / "scene-uses.tsv", uses, use_maps, asset_maps, files)

    for profile, expected in (("original", {"mpeg1video", "mp2"}), ("preferred", {"theora", "vorbis"})):
        movie = asset_maps[profile]["OT:DATA.LPK/op2.mpg"]["resolved"]
        moviestr = run([
            "ffprobe", "-v", "error", "-show_entries",
            "stream=codec_name,codec_type,width,height,channels,sample_rate", "-of", "json", movie["path"],
        ], out / f"op2-{profile}-ffprobe.json")
        codecs = {row["codec_name"] for row in json.loads(moviestr)["streams"]}
        assert codecs == expected
    assert all(sha256(path) == input_digests[str(path)] for path in inputs)

    summary = {
        "task": "2026112704",
        "acceptance": "scene-r01",
        "scene": source_evidence,
        "source_use_statuses": dict(Counter(use["status"] for use in uses)),
        "source_unresolved_uses": sum(not use["resolved"] for use in uses),
        "source_asset_count": len(indexed_assets),
        "profiles": coverage,
        "upscaled_files": {"before": upscaled_before, "after": upscaled_after},
        "godot_command": [str(arg) for arg in godot_cmd],
        "input_sha256": input_digests,
        "output_sha256": {path.name: sha256(path) for path in sorted(out.iterdir())},
    }
    write_json(out / "summary.json", summary)
    print(json.dumps(summary["profiles"], ensure_ascii=False))


if __name__ == "__main__":
    main()
