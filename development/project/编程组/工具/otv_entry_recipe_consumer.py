#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Consume the OTV legal-entry catalog/recipes (public thin helper).

This tool is offline. It does not start the game, the runner, TVP, RNI or a GUI.
It emits:
  * a machine-readable entry recipe for one scene;
  * an `otv-story-route-checkpoint/1` state candidate;
  * a ready-to-paste public-runner command (selection list + stop scene);
  * static verification of the catalog, recipe state and checkpoint shape.

The public runner and frontend remain owned by thread 120; this consumer only
reads the catalog/recipes and the public runner path.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

H = Path(r"E:\ZCode Workspace\Galgame\子代理工作区\ISSUE-20261011-02\dispatch-20261103-thread120-entrywave\entry")
DEFAULT_CATALOG = H / "entry-catalog.json"
DEFAULT_RECIPES = H / "entry-recipes.json"
RUNNER = Path(r"E:\ZCode Workspace\Galgame\工程\我们没有翅膀——格雷塔迦露德与柳木原\编程组\工具\run_otv_continuous_scene.py")
SAVE_COUNT = 33


def load(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def find_entry(catalog, scene):
    for e in catalog.get("entries", []):
        if e.get("scene_id") == scene:
            return e
    return None


def validate_checkpoint(ckpt, recipe):
    errors = []
    if not isinstance(ckpt, dict):
        return ["checkpoint_not_object"]
    if ckpt.get("schema") != "otv-story-route-checkpoint/1":
        errors.append("schema")
    if ckpt.get("boundary") != "scene_entry":
        errors.append("boundary")
    if ckpt.get("task_index") != 0:
        errors.append("task_index")
    scene = ckpt.get("scene")
    if not scene or scene != recipe.get("scene_id"):
        errors.append("scene")
    mode = ckpt.get("mode")
    if mode not in ("natural", "alternate", "seam", "explicit", "resume"):
        errors.append("mode")
    comp = ckpt.get("component")
    if not isinstance(comp, int) or comp < 0:
        errors.append("component")
    start = ckpt.get("start_index")
    proof = ckpt.get("proof")
    if not isinstance(start, int) or start < -1 or start > 4:
        errors.append("start_index")
    if proof not in (1, 2, 3, 4):
        errors.append("proof")
    for key in ("reset_save", "reset_global", "carry"):
        if ckpt.get(key) not in (0, 1):
            errors.append(key)
    save = ckpt.get("save")
    if not isinstance(save, list) or len(save) != SAVE_COUNT or not all(isinstance(v, int) for v in save):
        errors.append("save")
    story = ckpt.get("story") or {}
    if story.get("schema") != "otv-global-story-state/1":
        errors.append("story_schema")
    seen = set()
    for row in story.get("flags") or []:
        name = row.get("name")
        if not name or name in seen or not isinstance(row.get("value"), int):
            errors.append("story_flag")
            break
        seen.add(name)
    ach = story.get("achievements")
    if not isinstance(ach, list) or not all(isinstance(x, int) and x >= 0 for x in ach):
        errors.append("story_achievements")
    backlog = ckpt.get("backlog") or {}
    if backlog.get("schema") != "otv-backlog-state/1":
        errors.append("backlog_schema")
    entries = backlog.get("entries")
    if not isinstance(entries, list):
        errors.append("backlog_entries")
    else:
        for row in entries:
            if not all(isinstance(row.get(k), int) and row.get(k) >= 0 for k in ("task", "line", "len")):
                errors.append("backlog_row")
                break
    done = ckpt.get("message_done")
    if not isinstance(done, list):
        errors.append("message_done")
    else:
        keys = set()
        for row in done:
            key = row.get("key")
            target = row.get("target")
            if not key or not target or key in keys:
                errors.append("message_done_row")
                break
            keys.add(key)
    if recipe.get("checkpoint_compatible") is False:
        errors.append("validator_compatibility:" + str(recipe.get("checkpoint_blocker") or "unknown"))
    return errors


def runner_command(recipe, candidate, output):
    sel = recipe["runner"].get("selection") or []
    parts = [
        "python -X utf8 -B \"%s\"" % RUNNER,
        "--candidate \"%s\"" % candidate,
        "--output \"%s\"" % output,
        "--stop-scene \"%s\"" % recipe["runner"]["stop_scene"],
        "--audio on",
    ]
    start_index = (recipe.get("start") or {}).get("start_index", 0)
    if start_index:
        parts.append("--start-index %d" % int(start_index))
    for item in sel:
        parts.append("--selection %s" % item)
    return " ".join(parts)


def print_json(value):
    print(json.dumps(value, ensure_ascii=False, indent=2))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--catalog", default=str(DEFAULT_CATALOG))
    ap.add_argument("--recipes", default=str(DEFAULT_RECIPES))
    ap.add_argument("--scene", default="")
    ap.add_argument("--format", choices=("recipe", "checkpoint", "runner", "summary"),
                    default="summary")
    ap.add_argument("--candidate", default="<120 prepared OTV candidate>")
    ap.add_argument("--output", default="<new empty run directory>")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--list-status", action="store_true")
    args = ap.parse_args(argv)
    catalog = load(Path(args.catalog))
    recipes = load(Path(args.recipes))
    if args.list_status:
        print_json(catalog.get("classification"))
        return 0
    if args.verify:
        errors = []
        for name, path in (("catalog", Path(args.catalog)), ("recipes", Path(args.recipes))):
            if not path.is_file():
                errors.append(name + "_missing")
        counts = catalog.get("classification") or {}
        if counts.get("scenes_total") != 463:
            errors.append("scenes_total")
        if counts.get("state_proven", -1) + counts.get("path_proven_conditional", -1) \
                + counts.get("blocked", -1) != counts.get("entry_module_scenes", -2):
            errors.append("entry_module_class_sum")
        if counts.get("module_recipes") != counts.get("state_proven", -1) + counts.get("path_proven_conditional", -1):
            errors.append("module_recipes")
        if counts.get("recipes") != counts.get("module_recipes", -1) + counts.get("observed_reference_recipes", -1):
            errors.append("recipe_sum")
        bad = []
        known = []
        for sid, recipe in recipes.get("entries", {}).items():
            if recipe.get("status") == "observed_reference":
                continue
            if not recipe.get("path_scenes"):
                bad.append(sid + ":empty_route")
                continue
            if not recipe.get("state", {}).get("save") or len(recipe["state"]["save"]) != SAVE_COUNT:
                bad.append(sid + ":save_shape")
            if "checkpoint" not in recipe:
                bad.append(sid + ":checkpoint_missing")
                continue
            errs = validate_checkpoint(recipe["checkpoint"], recipe)
            hard = [e for e in errs if not e.startswith("validator_compatibility:")]
            soft = [e for e in errs if e.startswith("validator_compatibility:")]
            if hard:
                bad.append(sid + ":" + ",".join(hard))
            if soft:
                known.append({"scene": sid, "reason": soft[0],
                              "checkpoint_compatible": recipe.get("checkpoint_compatible"),
                              "checkpoint_blocker": recipe.get("checkpoint_blocker")})
        print_json({
            "schema": "otv-entry-consumer-verify/1",
            "ok": not errors and not bad,
            "errors": errors,
            "bad_recipes": bad[:50],
            "bad_count": len(bad),
            "known_checkpoint_limitations": known,
            "classification": counts,
        })
        return 0 if not errors and not bad else 1
    if not args.scene:
        print_json({
            "schema": "otv-entry-consumer-index/1",
            "classification": catalog.get("classification"),
            "scenes": len(catalog.get("entries", [])),
            "recipes": len(recipes.get("entries", {})),
            "usage": "use --scene <id> --format recipe|checkpoint|runner|summary",
        })
        return 0
    entry = find_entry(catalog, args.scene)
    recipe = (recipes.get("entries") or {}).get(args.scene)
    if entry is None:
        print_json({"ok": False, "error": "scene_not_in_catalog", "scene": args.scene})
        return 2
    if recipe is None:
        print_json({"ok": False, "error": "no_recipe", "scene": args.scene,
                    "entry": entry.get("entry"), "blocked": entry.get("blocked"),
                    "observed": entry.get("observed")})
        return 3
    if args.format == "recipe":
        print_json(recipe)
    elif args.format == "checkpoint":
        print_json(recipe["checkpoint"])
    elif args.format == "runner":
        print(runner_command(recipe, args.candidate, args.output))
    else:
        print_json({
            "scene_id": args.scene,
            "in_entry_module": entry.get("in_entry_module"),
            "status": recipe.get("status"),
            "entry_class": recipe.get("entry_class"),
            "execution": recipe.get("execution"),
            "state_source": recipe.get("state_source"),
            "preconditions": recipe.get("preconditions"),
            "path_edges": recipe.get("path_edges"),
            "choices": recipe.get("choices"),
            "state": recipe.get("state"),
            "checkpoint_compatible": recipe.get("checkpoint_compatible"),
            "checkpoint_blocker": recipe.get("checkpoint_blocker"),
            "body_completion": recipe.get("body_completion"),
            "body_choices": recipe.get("body_choices"),
            "runner": recipe.get("runner"),
            "evidence": recipe.get("evidence"),
            "observed": entry.get("observed"),
        })
    return 0


if __name__ == "__main__":
    sys.exit(main())
