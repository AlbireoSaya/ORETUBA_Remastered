"""Verify the published scope, bindings and media, with an optional Godot decode smoke test."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess

from convert_production import (
    GAME, OUTPUT, PRIORITY, SCOPE, SCRIPTS, SOURCES, VERSION, WORKSPACE,
    LiteralError, SceneLiteral, inspect_media, media_identifier, read_jsonl, sha, write_rows,
)


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def check_grammar():
    good = SceneLiteral(r'// heading' + '\n' +
                        r'UIStoryScene = %[entry:[13,%[v:"quote\" slash\\ newline\n"]]];').parse()
    require(good == {"entry": [13, {"v": 'quote" slash\\ newline\n'}]}, good)
    invalid = (
        "UIStoryScene = %[a:1]; new Window();",
        "UIStoryScene = %[a:fn()];",
        'UIStoryScene = %[a:"x"+"y"];',
        "UIStoryScene = %[a:1,a:2];",
        "Other = %[a:1];",
        "UIStoryScene = %[a:[1,]];",
    )
    for text in invalid:
        try:
            SceneLiteral(text).parse()
        except LiteralError:
            continue
        raise ValueError(f"unexpected accepted expression: {text}")
    for path in ("../game/file.png", "story_assets/../x.png", "story_assets/chr__x.png",
                 "X:/Galgame/story_assets/bg__x.png", "story_assets/bg__x.png/.."):
        try:
            media_identifier(path, "background")
        except ValueError:
            continue
        raise ValueError(f"unexpected accepted product path: {path}")
    return {"rejected_expressions": len(invalid), "rejected_paths": 5}


def load_scope():
    return {(row["source"], row["scene"]): row for row in read_jsonl(SCOPE / "场景.jsonl")}


def check_contract(summary):
    for name, fingerprint in summary["output_sha256"].items():
        require(sha((OUTPUT / name).read_bytes()) == fingerprint, name)
    for name, fingerprint in summary["inputs_sha256"].items():
        require(sha((WORKSPACE / name).read_bytes()) == fingerprint, name)
    rooms = read_jsonl(OUTPUT / "scenes.jsonl")
    scene_index = {(row["source"], row["scene"]): row for row in rooms}
    scope = load_scope()
    require(len(scene_index) == len(rooms)
            and set(scene_index) == {key for key, row in scope.items() if row["status"] == "selected"},
            "coverage differs from selected scope")
    legacy = {}
    for source in SOURCES:
        for row in read_jsonl(SCRIPTS / f"scene_{source.lower()}.jsonl"):
            legacy[row["scene_id"]] = {line["seq"]: line for line in row["lines"]}
    assets = read_jsonl(OUTPUT / "assets.jsonl")
    by_id = {row["product_asset"]: row for row in assets}
    require(len(by_id) == len(assets), "duplicate product asset ID")
    events = read_jsonl(OUTPUT / "events.jsonl")
    voices = read_jsonl(OUTPUT / "line_media.jsonl")
    use_counts = Counter()
    by_scene = Counter()
    by_scene_voice = Counter()
    cursors = Counter()
    step_ids = set()
    voice_ids = set()

    def validate_source(row, origin, seq):
        key = row["source"], row["scene"]
        reference = scene_index[key]
        require(scope[key]["use_policy"] == "scene_uses" and reference["status"] == "projected", key)
        require(origin["system"] == "legacy_production" and origin["locator"] == reference["product_locator"]
                and row["priority"] == PRIORITY and seq in legacy[reference["legacy_scene"]], row)
        return key

    def validate_media(media):
        require(set(media) == {"product_asset"}, media)
        product_asset = media["product_asset"]
        use_counts[product_asset] += 1
        return by_id[product_asset]

    for row in events:
        step = row["step"]
        anchor = row["anchor"]
        key = validate_source(row, step["origin"], anchor["legacy_seq"])
        group = key, anchor["legacy_seq"]
        require(anchor["position"] == "before" and anchor["order"] == cursors[group], row)
        cursors[group] += 1
        require(step["id"] not in step_ids and step["kind"] == "action"
                and step["priority"] == PRIORITY and step["wait"] == "none", row)
        step_ids.add(step["id"])
        if step.get("media"):
            asset = validate_media(step["media"])
            require(asset["role"] == step["fallback_domain"], row)
            if step["command"] == "stage.background":
                require(step["args"]["fit"] == "contain" and step["args"]["asset_size"] == asset["pixel_size"], row)
        by_scene[key] += 1
    for row in voices:
        key = validate_source(row, row["origin"], row["legacy_seq"])
        voice_key = key, row["legacy_seq"]
        require(voice_key not in voice_ids and validate_media(row["voice"])["role"] == "voice", row)
        voice_ids.add(voice_key)
        by_scene_voice[key] += 1
    for key, row in scene_index.items():
        if row["status"] == "projected":
            require(sha((GAME / row["product_locator"]).read_bytes()) == row["product_sha256"], row)
            require(row["events"] == by_scene[key] and row["line_voice"] == by_scene_voice[key], row)
    require(use_counts == {key: row["use_count"] for key, row in by_id.items()}, "asset references are not closed")
    with ThreadPoolExecutor(max_workers=4) as pool:
        for row, actual in zip(assets, pool.map(inspect_media, ((row["path"], row["role"]) for row in assets))):
            require({k: v for k, v in row.items() if k != "use_count"} == actual, row)
    return {"events": len(events), "voices": len(voices), "unique_assets_rehashed": len(assets),
            "selected_scenes": len(rooms), "projected_scenes": sum(r["status"] == "projected" for r in rooms),
            "site_only_scenes_without_fallback": sum(r["use_policy"] == "site_only" for r in rooms)}


def godot_smoke():
    assets = read_jsonl(OUTPUT / "assets.jsonl")
    events = read_jsonl(OUTPUT / "events.jsonl")
    voices = read_jsonl(OUTPUT / "line_media.jsonl")
    lookup = {r["product_asset"]: r for r in assets}
    choices = {}
    args = []
    for row in events:
        step = row["step"]
        if row["source"] != "OT" or not step.get("media"):
            continue
        asset = lookup[step["media"]["product_asset"]]
        role = asset["role"]
        if role in choices or (role == "background" and row["scene"] != "s01_01a.sob"):
            continue
        choices[role] = row["scene"], row["anchor"]["legacy_seq"]
        args.append(asset["path"])
    voice = next(row for row in voices if (row["source"], row["scene"], row["legacy_seq"]) ==
                 ("OT", "s01_01a.sob", 3))
    choices["voice"] = voice["scene"], voice["legacy_seq"]
    args.append(lookup[voice["voice"]["product_asset"]]["path"])
    engine = WORKSPACE / "工具/Godot便携/4.7.2-stable/Godot_v4.7.2-stable_win64_console.exe"
    verify_folder = OUTPUT / "验收"
    cmd = [str(engine), "--headless", "--path", str(verify_folder),
           "--log-file", str(verify_folder / "godot.log"), "--script", "probe.gd",
           "--", str(GAME), *args]
    result = subprocess.run(cmd, timeout=35, capture_output=True, encoding="utf-8", errors="replace",
                            creationflags=subprocess.CREATE_NO_WINDOW)
    records = [json.loads(line.removeprefix("G08 ")) for line in result.stdout.splitlines()
               if line.startswith("G08 ")]
    require(result.returncode == 0 and len(records) == len(choices) == 5,
            (result.returncode, result.stdout, result.stderr))
    return [{"key": role, "scene": scene, "seq": seq, **record}
            for (role, (scene, seq)), record in zip(choices.items(), records)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot", action="store_true")
    args = parser.parse_args()
    summary = json.loads((OUTPUT / "summary.json").read_text(encoding="utf-8"))
    require(summary["release"] == VERSION, summary["release"])
    checks = check_contract(summary)
    report = {"release": VERSION, "grammar": check_grammar(), "structure": checks,
              "godot_media_smoke": godot_smoke() if args.godot else [], "passed": True}
    write_rows("verification.json", [report])
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
