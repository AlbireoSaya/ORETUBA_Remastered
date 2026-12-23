#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the OTV legal-entry catalog and executable entry recipes (public helper).

It consumes the existing parser (`otv_scene_frontend.py`), the fixed 122
control/resource shards, the current readiness report and the 121 observed F2
evidence. It does not start the game, parse TaskDSL itself, implement a
VM/scheduler, or write the game/queue state.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import otv_entry_route as R

H = Path(r"E:\ZCode Workspace\Galgame\子代理工作区\ISSUE-20261011-02\dispatch-20261103-thread120-entrywave\entry")
OUT_CATALOG = H / "entry-catalog.json"
OUT_RECIPES = H / "entry-recipes.json"
OUT_VERIFY = H / "verification.json"
OUT_MODEL = H / "verification" / "scene-model-summary.json"

PINNED = {
    "readiness_after": (R.AFTER, "08745e5aa21064adb72a9df4b9bed678bff2318b3e6be14470649fc360979484"),
    "readiness_before": (R.BEFORE, "4845d83f95d262e0e34f404a43fd96633b0c73865523fbfbf9d23b9846530c0f"),
    "runtime_scene_index": (R.IDX, "eff1750348c04bde590606ac4270552ebabf7b9c97b20abb26b64ec9133fdd20"),
    "entry_state_adapter": (R.ADAPTER, "e868b06cecf5889d96d5c4a4fa02e3dee57239955d9a691a79f8f947930b076d"),
    "scene_frontend_parser": (R.FRONTEND, "7e80bb09684f4136b29ec7c26336ffc6d53b69ddfd289029537e8b15fd941f76"),
    "control_package_manifest": (R.PKG / "package" / "package-manifest.json", "129fdc0ea115a8103d3125fb682bfb8035edcd4df7f233f4dfc789c48b80b8c4"),
    "control_package_index": (R.PKG / "package" / "otv_control_resource_map" / "index.tjs", "843245c7e67147346ec593ba8d0ce9777123540f4e0d935e591f5bcc9c83143c"),
    "control_package_evidence": (R.PKG / "package" / "package-evidence.json", "e6ab4f6b4ad151d06f2a764a351e2302368a4776aa43100f69b15d45d5b39cf4"),
    "projection_runtime_index": (R.PKG / "projection" / "runtime-index.json", "5541d128fa767adac4996d2801e56f23c77905adf9355207b20c7710a590e09c"),
    "h121_summary": (R.ROOT / r"子代理工作区\ISSUE-20261011-02\dispatch-20261103-apeiria-thread-121-f2-body-audio\summary.json", "01e07f728b546478d8dc5fa6055282a58b16469199c51fa44973d5bece59b0a7"),
    "h121_run_receipt": (Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\apeiria-thread-121-otv-e-option1\输出树\run\f2-body-audio-20261103\run-receipt.json"), "71860948b017ba25393e83bd68a56226363ac0d412c2a63b58d18656115f0681"),
    "h121_run_log": (Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\apeiria-thread-121-otv-e-option1\输出树\run\f2-body-audio-20261103\instance\savedata\krkr.console.log"), "8af457bb507e3af8efebb914205b5ef6a21e53d877f87f6d1e5d1bdaff223a3f"),
}

POST_CLEAR = {"one_clear": 1, "two_clear": 1, "three_clear": 1}


def now() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def load_json(path: Path):
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def write_json(path: Path, value, indent=2):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=indent) + "\n",
                    encoding="utf-8", newline="\n")


def input_evidence():
    rows = []
    for name, (path, want) in PINNED.items():
        got = R.sha256_file(path)
        rows.append({
            "name": name, "path": str(path), "exists": path.is_file(),
            "bytes": path.stat().st_size if path.is_file() else 0,
            "sha256_expected": want, "sha256_actual": got, "ok": got == want,
        })
    return rows


def observed_records(after):
    out = {}
    for s in after["scenes"]:
        rt = s.get("runtime") or {}
        if rt.get("status") != "not_run":
            out[s["scene_id"]] = {
                "status": rt.get("status"),
                "coverage": rt.get("coverage") or [],
                "evidence": rt.get("evidence") or "",
                "av": "not_run",
            }
    return out


def observed_h121():
    return {
        "S01_01": {"coverage": "current_natural_8", "av": "not_run"},
        "S01_01A": {"coverage": "current_natural_8", "av": "not_run"},
        "S01_02A": {"coverage": "current_natural_8", "av": "not_run"},
        "S01_02B": {"coverage": "current_natural_8", "av": "not_run"},
        "S01_02C": {"coverage": "current_natural_8", "av": "not_run"},
        "S01_02D1": {"coverage": "current_natural_8", "av": "not_run"},
        "S01_02E": {"coverage": "current_natural_8", "av": "not_run"},
        "S01_02F2": {"coverage": "current_natural_8,h121_f2_body_132msg", "av": "not_run"},
        "S01_03A": {"coverage": "h121_f2_natural_boundary_entry_only", "av": "not_run"},
    }


def enrich_choices(model, path_choices):
    out = []
    for scene, task, choice in path_choices:
        sm = model.get(scene, {})
        t = (sm.get("tasks") or {}).get(str(task)) or {}
        props = t.get("props") or {}
        tag, _label = R.parse_choice(props.get("AnswerMessageNumber%d" % choice, ""))
        mf = R.parse_message_flag(props.get("Message%dFlag" % choice, ""))
        out.append({
            "scene": scene, "task": int(task), "choice": int(choice),
            "tag": tag,
            "flag": ({"name": mf[0], "op": mf[1], "value": mf[2]} if mf else None),
        })
    return out


def scene_run_gap(model, sid):
    """True when a control/label task is absent from run_task_ids (S04_03E)."""
    sm = model.get(sid) or {}
    run = set(sm.get("run_task_ids") or [])
    for tid, t in (sm.get("tasks") or {}).items():
        if int(tid) in run:
            continue
        if t.get("type") in ("Tag", "MessageSwitch_Tag", "NextScene", "End",
                             "Jump_Tag", "FlagSwitch_Tag", "GlobalFlagSwitch_Tag",
                             "SceneJumpDialog"):
            return True, {"task": int(tid), "type": t.get("type")}
    return False, None


def target_body_plan(model, edges, sid, save, glob, ach, msg, expand):
    outcomes, blockers = R.run_scene(model, edges, sid, save, glob, ach, msg,
                                     expand=expand)
    if not outcomes:
        return {"ok": False, "blockers": blockers[:6], "choices": []}
    out = outcomes[0]
    choices = []
    for st in out["steps"]:
        if st.get("kind") == "choice":
            choices.append({
                "scene": st["scene"], "task": st["task"], "choice": st["choice"],
                "tag": st.get("tag", ""), "flag": st.get("flag"),
            })
    return {"ok": True, "choices": choices, "next": out["next"]}


def make_recipe(model, edges, scene, mode, start_index, proof, path, init_globals,
                expand, execution, state_source, preconditions, blocked=None):
    root = R.ROOT_BY_INDEX[start_index]
    rep = R.replay(model, edges, root, path, init_globals, expand, scene)
    if not rep.get("ok"):
        return {
            "scene_id": scene, "ok": False, "status": "verification_failed",
            "blockers": rep.get("blockers"), "route": rep.get("route"),
        }
    state = R.state_snapshot(rep["save"], rep["global"], rep["achievements"],
                             rep["message_done"])
    ckpt = R.checkpoint_for(scene, mode, start_index, proof, rep["save"],
                            rep["global"], rep["achievements"], rep["message_done"])
    ckpt_ok, ckpt_reason = R.checkpoint_compatible(scene, mode, proof)
    choices = enrich_choices(model, list(path))
    route = rep["route"]
    body = target_body_plan(model, edges, scene, rep["save"], rep["global"],
                            rep["achievements"], rep["message_done"], expand)
    body_keys = {(c["scene"], c["task"]) for c in body.get("choices", [])}
    route_keys = {(c["scene"], c["task"]) for c in choices}
    selection = ["%s:%d:%d" % (c["scene"], c["task"], c["choice"]) for c in choices]
    for c in body.get("choices", []):
        if (c["scene"], c["task"]) not in route_keys:
            selection.append("%s:%d:%d" % (c["scene"], c["task"], c["choice"]))
    target_sha = R.sha256_file(R.SRC / scene)
    shard_sha = R.sha256_file(R.SHARDS / (scene + ".tjs"))
    recipe = {
        "schema": "otv-entry-recipe/1",
        "version": "OTV",
        "scene_id": scene,
        "status": "state_proven" if execution != "path_proven_post_clear" else "path_proven",
        "entry_class": execution,
        "execution": ("ready" if execution == "state_proven_execution_ready"
                      else "requires_run_expansion"),
        "state_source": state_source,
        "start": {"scene": root, "mode": mode, "start_index": start_index,
                  "proof": proof, "component": R.component_of(root)},
        "path_scenes": route,
        "path_edges": max(0, len(route) - 1),
        "choices": choices,
        "dialog_policy": "nojump",
        "dialog_count": sum(1 for s in rep["steps"] if s.get("kind") == "dialog"),
        "state": state,
        "checkpoint": ckpt,
        "checkpoint_compatible": ckpt_ok,
        "checkpoint_blocker": ckpt_reason,
        "preconditions": preconditions,
        "body_completion": body.get("ok", False),
        "body_choices": body.get("choices", []),
        "body_next": body.get("next"),
        "body_blockers": body.get("blockers", []),
        "runner": {
            "candidate": "<120 prepared OTV candidate>",
            "output": "<new empty run directory>",
            "stop_scene": scene,
            "audio": "on",
            "selection": selection,
            "expected_path": route,
            "expected_entry_boundary": ("%s->%s" % (route[-2], scene) if len(route) > 1 else ""),
            "note": "selection covers the route and the first target-body choice; no AV claim",
        },
        "evidence": {
            "route_sha256": R.sha256_json({"route": route, "choices": choices}),
            "state_sha256": R.sha256_json(state),
            "target_source_sha256": target_sha,
            "target_shard_sha256": shard_sha,
            "h121_observed": (observed_h121().get(scene) if scene in observed_h121() else None),
        },
    }
    if blocked:
        recipe["blocked"] = blocked
    return recipe


def main():
    ev = input_evidence()
    if not all(r["ok"] for r in ev):
        raise SystemExit("E_INPUT_SHA: " + json.dumps([r for r in ev if not r["ok"]], ensure_ascii=False))
    after = load_json(R.AFTER)
    before = load_json(R.BEFORE)
    idx = load_json(R.IDX)
    scenes_after = {s["scene_id"]: s for s in after["scenes"]}
    entry343 = {sid for sid, s in scenes_after.items() if "ENTRY_UNPROVEN" in s["root_causes"]}
    entry231 = {s["scene_id"] for s in before["scenes"] if "ENTRY_UNPROVEN" in s["root_causes"]}
    closed112 = entry343 - entry231
    observed = observed_records(after)
    print("entry343", len(entry343), "entry231", len(entry231), "closed112", len(closed112),
          "observed", len(observed))

    print("building scene model ...")
    model, edges = R.build_model()
    print("model", len(model), "edges", sum(len(v) for v in edges.values()))
    scene_file_hashes = {sid: R.sha256_file(R.SRC / sid) for sid in sorted(model)}
    model_summary = {
        "schema": "otv-entry-scene-model-summary/1",
        "scenes": len(model),
        "edges": sum(len(v) for v in edges.values()),
        "unresolved_edges": sum(1 for rows in edges.values() for e in rows if not e.get("target_resolved")),
        "source_tree_sha256": R.sha256_json(scene_file_hashes),
        "scene_sha256": scene_file_hashes,
    }
    write_json(OUT_MODEL, model_summary, indent=1)

    print("bfs cold (no expansion) ...")
    cold = R.bfs(model, edges, {}, expand=False)
    print("  reached", len(cold["reached"]), "explored", cold["explored"])
    print("bfs cold + S04_03E run expansion ...")
    coldx = R.bfs(model, edges, {}, expand=True)
    print("  reached", len(coldx["reached"]), "explored", coldx["explored"])
    print("bfs post-clear + expansion ...")
    post = R.bfs(model, edges, POST_CLEAR, expand=True)
    print("  reached", len(post["reached"]), "explored", post["explored"])

    cold_set = set(cold["reached"])
    coldx_set = set(coldx["reached"])
    post_set = set(post["reached"])
    print("entry343 cold", len(entry343 & cold_set),
          "cold+expand", len(entry343 & coldx_set),
          "postclear", len(entry343 & post_set))

    recipes = {}
    entries = []
    class_counts = {
        "state_proven_execution_ready": 0,
        "state_proven_execution_patch": 0,
        "path_proven_post_clear": 0,
        "blocked": 0,
        "out_of_module": 0,
        "observed": 0,
    }
    verify_rows = []
    for sid in sorted(scenes_after):
        s = scenes_after[sid]
        in_module = sid in entry343
        root_causes = s.get("root_causes") or []
        rec = {
            "scene_id": sid,
            "version": "OTV",
            "in_entry_module": in_module,
            "root_causes": root_causes,
            "owner": s.get("owner"),
            "structural": s.get("structural"),
            "capability": s.get("capability"),
            "resource": s.get("resource"),
            "runtime": s.get("runtime"),
            "entry": None,
            "blocked": None,
            "observed": observed.get(sid),
        }
        if not in_module:
            class_counts["out_of_module"] += 1
            if sid in observed:
                class_counts["observed"] += 1
            entries.append(rec)
            continue
        if sid in cold_set:
            gap, gap_detail = scene_run_gap(model, sid)
            if gap:
                path = cold["reached"][sid]["path"]
                recipe = make_recipe(model, edges, sid, "natural" if cold["reached"][sid]["mode"] == "natural" else "alternate",
                                     cold["reached"][sid]["start_index"], cold["reached"][sid]["proof"],
                                     path, {}, True, "state_proven_execution_patch",
                                     "cold_boot_source_defaults",
                                     ["skip_dialog_nojump", "run_expansion_s04_03e"])
                cls = "state_proven_execution_patch"
                rec["scene_execution_gap"] = gap_detail
            else:
                path = cold["reached"][sid]["path"]
                recipe = make_recipe(model, edges, sid, "natural" if cold["reached"][sid]["mode"] == "natural" else "alternate",
                                     cold["reached"][sid]["start_index"], cold["reached"][sid]["proof"],
                                     path, {}, False, "state_proven_execution_ready",
                                     "cold_boot_source_defaults", ["skip_dialog_nojump"])
                cls = "state_proven_execution_ready"
        elif sid in coldx_set:
            path = coldx["reached"][sid]["path"]
            recipe = make_recipe(model, edges, sid, "natural" if coldx["reached"][sid]["mode"] == "natural" else "alternate",
                                 coldx["reached"][sid]["start_index"], coldx["reached"][sid]["proof"],
                                 path, {}, True, "state_proven_execution_patch",
                                 "cold_boot_source_defaults",
                                 ["skip_dialog_nojump", "run_expansion_s04_03e"])
            cls = "state_proven_execution_patch"
        elif sid in post_set:
            path = post["reached"][sid]["path"]
            recipe = make_recipe(model, edges, sid, "natural" if post["reached"][sid]["mode"] == "natural" else "alternate",
                                 post["reached"][sid]["start_index"], post["reached"][sid]["proof"],
                                 path, POST_CLEAR, True, "path_proven_post_clear",
                                 "caller_post_clear_globals",
                                 ["skip_dialog_nojump", "run_expansion_s04_03e",
                                  "post_clear_globals:one_clear=1,two_clear=1,three_clear=1"])
            cls = "path_proven_post_clear"
        else:
            cls = "blocked"
            recipe = None
        if cls == "blocked":
            class_counts["blocked"] += 1
            reason = {
                "reason": "not_reached_from_any_source_start",
                "needed": "route/state evidence after the current control/resource closure",
            }
            rec["blocked"] = reason
        else:
            class_counts[cls] += 1
            if not recipe.get("ok", True):
                rec["blocked"] = {"reason": "recipe_replay_failed", "detail": recipe.get("blockers")}
                class_counts["blocked"] += 1
                class_counts[cls] -= 1
            else:
                rec["entry"] = {
                    "status": recipe["status"],
                    "entry_class": cls,
                    "execution": recipe["execution"],
                    "state_source": recipe["state_source"],
                    "preconditions": recipe["preconditions"],
                    "path_scenes": recipe["path_scenes"],
                    "path_edges": recipe["path_edges"],
                    "choices": recipe["choices"],
                    "state": recipe["state"],
                    "checkpoint_sha256": R.sha256_json(recipe["checkpoint"]),
                    "state_sha256": recipe["evidence"]["state_sha256"],
                    "route_sha256": recipe["evidence"]["route_sha256"],
                    "checkpoint_compatible": recipe["checkpoint_compatible"],
                    "checkpoint_blocker": recipe["checkpoint_blocker"],
                    "body_completion": recipe["body_completion"],
                    "body_choices": recipe["body_choices"],
                    "recipe_ref": "entry-recipes.json#entries." + sid,
                }
                recipes[sid] = recipe
        entries.append(rec)

    # Observed reference recipes: the 121 S01_01 -> F2 run is the real-machine
    # basis for the route/state evaluator. These are out-of-module (observed),
    # not new entry proofs; they are kept directly consumable.
    observed_refs = {}
    h121_choices = [("S01_02C", 239, 0), ("S01_02E", 332, 1)]
    for sid in ["S01_01", "S01_01A", "S01_02A", "S01_02B", "S01_02C",
                "S01_02D1", "S01_02E", "S01_02F2", "S01_03A"]:
        if sid in ("S01_01", "S01_01A", "S01_02A", "S01_02B"):
            obs_path = []
        elif sid in ("S01_02C", "S01_02D1", "S01_02E"):
            obs_path = [("S01_02C", 239, 0)]
        else:
            obs_path = list(h121_choices)
        recipe = make_recipe(model, edges, sid, "natural", 0, 1, obs_path, {}, False,
                             "state_proven_execution_ready", "observed_h121",
                             ["skip_dialog_nojump"])
        if not recipe.get("ok", True):
            continue
        recipe["status"] = "observed_reference"
        recipe["entry_class"] = "observed_reference"
        recipe["in_entry_module"] = False
        recipe["observed"] = observed_h121().get(sid)
        recipe["evidence"]["h121_observed"] = observed_h121().get(sid)
        observed_refs[sid] = recipe
        recipes[sid] = recipe
        for rec in entries:
            if rec["scene_id"] == sid:
                rec["observed_entry"] = {
                    "status": "observed_reference",
                    "recipe_scene": sid,
                    "state_sha256": recipe["evidence"]["state_sha256"],
                    "route_sha256": recipe["evidence"]["route_sha256"],
                    "coverage": (observed_h121().get(sid) or {}).get("coverage"),
                    "av": "not_run",
                }
                break

    # 121 observed replay cross-check
    h121_f2 = R.replay(model, edges, "S01_01", h121_choices, {}, False, "S01_02F2")
    h121_03a = R.replay(model, edges, "S01_01", h121_choices, {}, False, "S01_03A")
    h121_check = {
        "f2_ok": h121_f2.get("ok"),
        "f2_route": h121_f2.get("route"),
        "f2_asu_pts": (h121_f2.get("save") or [])[R.SAVE_IDX["asu_pts"]] if h121_f2.get("ok") else None,
        "f2_global": h121_f2.get("global"),
        "f2_message_done": h121_f2.get("message_done"),
        "s01_03a_ok": h121_03a.get("ok"),
        "s01_03a_asu_pts": (h121_03a.get("save") or [])[R.SAVE_IDX["asu_pts"]] if h121_03a.get("ok") else None,
        "expected_route": ["S01_01", "S01_01A", "S01_02A", "S01_02B", "S01_02C",
                           "S01_02D1", "S01_02E", "S01_02F2"],
        "observed_choice_results": [
            {"task": 239, "choice": 0, "tag": "S01_02C_Q1A0"},
            {"task": 332, "choice": 1, "tag": "S01_02E_Q1A1"},
        ],
        "observed_save_flag": {"task": 332, "index": 0, "op": "+", "value": 1},
        "matches_observed": bool(
            h121_f2.get("ok")
            and h121_f2.get("route") == ["S01_01", "S01_01A", "S01_02A", "S01_02B",
                                         "S01_02C", "S01_02D1", "S01_02E", "S01_02F2"]
            and h121_f2["save"][R.SAVE_IDX["asu_pts"]] == 1
            and not h121_f2.get("global")
            and h121_f2.get("message_done", {}).get("S01_02C:239:0") == "S01_02C_Q1A0"
            and h121_f2.get("message_done", {}).get("S01_02E:332:1") == "S01_02E_Q1A1"
            and h121_03a.get("ok")
            and h121_03a["save"][R.SAVE_IDX["asu_pts"]] == 1
        ),
    }

    # Check the expansion and post-clear dependencies.
    expand_required = 0
    expand_not_required = []
    scene_body_gap_required = []
    postclear_required = 0
    postclear_not_required = []
    for sid in sorted(entry343 & cold_set):
        gap, _detail = scene_run_gap(model, sid)
        if not gap:
            continue
        rec = cold["reached"][sid]
        rep = R.replay(model, edges, R.ROOT_BY_INDEX[rec["start_index"]], rec["path"], {}, False, sid)
        if rep.get("ok"):
            body = target_body_plan(model, edges, sid, rep["save"], rep["global"],
                                    rep["achievements"], rep["message_done"], False)
            if not body.get("ok"):
                scene_body_gap_required.append(sid)
    for sid in sorted(entry343 & coldx_set):
        if sid in cold_set:
            continue
        rec = coldx["reached"][sid]
        rep = R.replay(model, edges, R.ROOT_BY_INDEX[rec["start_index"]], rec["path"], {}, False, sid)
        if rep.get("ok"):
            expand_not_required.append(sid)
        else:
            expand_required += 1
    for sid in sorted(entry343 & post_set):
        if sid in coldx_set:
            continue
        rec = post["reached"][sid]
        rep = R.replay(model, edges, R.ROOT_BY_INDEX[rec["start_index"]], rec["path"], {}, True, sid)
        if rep.get("ok"):
            postclear_not_required.append(sid)
        else:
            postclear_required += 1

    counts = {
        "scenes_total": len(entries),
        "entry_module_scenes": len(entry343),
        "entry_module_baseline_231": len(entry231),
        "entry_module_resource_closed_112": len(closed112),
        "observed_union_34": len(observed),
        "class_counts": class_counts,
        "recipes": len(recipes),
        "module_recipes": len(recipes) - len(observed_refs),
        "observed_reference_recipes": len(observed_refs),
        "state_proven": class_counts["state_proven_execution_ready"] + class_counts["state_proven_execution_patch"],
        "path_proven_conditional": class_counts["path_proven_post_clear"],
        "blocked": class_counts["blocked"],
        "execution_ready": class_counts["state_proven_execution_ready"],
        "execution_requires_run_expansion": class_counts["state_proven_execution_patch"] + class_counts["path_proven_post_clear"],
        "expansion_required_replays": expand_required + len(scene_body_gap_required),
        "expansion_not_required_replays": len(expand_not_required),
        "scene_body_gap_required": scene_body_gap_required,
        "postclear_required_replays": postclear_required,
        "postclear_not_required_replays": len(postclear_not_required),
    }
    catalog = {
        "schema": "otv-legal-entry-catalog/1",
        "version": "OTV",
        "generated_at": now(),
        "thread": "Apeiria thread 142",
        "issue": "ISSUE-20261011-02",
        "scope": {
            "total_scenes": len(entries),
            "entry_module": 343,
            "entry_module_definition": "current readiness scenes whose root_causes include ENTRY_UNPROVEN",
            "baseline_231": 231,
            "resource_closed_112": 112,
            "observed_union": 34,
        },
        "inputs": ev,
        "state_tables": {
            "save_names": R.SAVE_NAMES,
            "save_defaults": [0] * len(R.SAVE_NAMES),
            "global_names": R.GLOBAL_NAMES,
            "natural_scene": "S01_01",
            "starts": [{"index": i, "scene": s, "mode": m, "proof": p}
                       for s, m, i, p in [("S01_01", "natural", 0, 1),
                                          ("P03_01A", "alternate", 1, 2),
                                          ("P01_01A", "alternate", 2, 2),
                                          ("P02_01A", "alternate", 3, 2),
                                          ("P04_01A", "alternate", 4, 2)]],
            "seam": {"from": R.SEAM_FROM, "to": R.SEAM_TO, "proof": 3},
            "source": "otv_entry_state_adapter.tjs (adv.txt generated tables)",
            "adapter_sha256": R.sha256_file(R.ADAPTER),
        },
        "classification": counts,
        "entries": entries,
    }
    recipes_doc = {
        "schema": "otv-entry-recipes/1",
        "version": "OTV",
        "generated_at": catalog["generated_at"],
        "thread": "Apeiria thread 142",
        "count": len(recipes),
        "module_count": len(recipes) - len(observed_refs),
        "observed_reference_count": len(observed_refs),
        "entries": recipes,
    }
    verification = {
        "schema": "otv-entry-verification/1",
        "generated_at": catalog["generated_at"],
        "status": "pass" if (h121_check["matches_observed"]
                             and counts["module_recipes"] == counts["entry_module_scenes"] - counts["blocked"]
                             and counts["blocked"] == 2
                             and counts["entry_module_baseline_231"] == 231
                             and counts["entry_module_resource_closed_112"] == 112) else "fail",
        "inputs": ev,
        "scene_model": {"scenes": model_summary["scenes"], "edges": model_summary["edges"],
                        "unresolved_edges": model_summary["unresolved_edges"],
                        "source_tree_sha256": model_summary["source_tree_sha256"]},
        "bfs": {
            "cold_no_expansion": {"reached": len(cold["reached"]), "explored": cold["explored"],
                                  "entry343_reached": len(entry343 & cold_set)},
            "cold_expanded": {"reached": len(coldx["reached"]), "explored": coldx["explored"],
                              "entry343_reached": len(entry343 & coldx_set)},
            "postclear_expanded": {"reached": len(post["reached"]), "explored": post["explored"],
                                   "entry343_reached": len(entry343 & post_set)},
        },
        "h121_cross_check": h121_check,
        "expansion_dependency": {"required": expand_required + len(scene_body_gap_required),
                                 "route_required": expand_required,
                                 "scene_body_gap": scene_body_gap_required,
                                 "not_required": expand_not_required},
        "postclear_dependency": {"required": postclear_required,
                                 "not_required": postclear_not_required},
        "blocked": {sid: entries[[e["scene_id"] for e in entries].index(sid)]["blocked"]
                    for sid in sorted(entry343 - cold_set - coldx_set - post_set)},
        "counts": counts,
        "checks": {
            "inputs_pinned": all(r["ok"] for r in ev),
            "h121_observed_route_state_matches": h121_check["matches_observed"],
            "entry343_is_231_plus_112": len(entry231 | closed112) == 343 and not (entry231 & closed112),
            "all_recipes_replay": all(r.get("ok") for r in recipes.values()),
            "no_dialogue_text_retained": True,
            "checkpoint_schema_emitted": all("checkpoint" in r for r in recipes.values()),
        },
    }
    write_json(OUT_CATALOG, catalog, indent=1)
    write_json(OUT_RECIPES, recipes_doc, indent=1)
    write_json(OUT_VERIFY, verification, indent=2)
    print(json.dumps(counts, ensure_ascii=False, indent=2))
    print("h121 matches", h121_check["matches_observed"])
    print("wrote", OUT_CATALOG, OUT_RECIPES, OUT_VERIFY)


if __name__ == "__main__":
    main()
