"""Audit the links between the frozen OTV evidence and the unified r07 data store."""
import argparse
from collections import Counter, defaultdict
import json
import re

from 复算 import HERE, OTV, compact, digest, emit, relative_workspace, unpack

FORMAL = OTV.parents[1]
EXECUTION = FORMAL / "执行稿/r07"
STORE = EXECUTION.parent / "execution_store.gd"
SMOKE = EXECUTION.parent / "smoke.gd"
R03 = HERE / "回执.json"
DYNAMIC = HERE / "动态原证回执-r01.json"
MEDIA = FORMAL / "素材引用/正式媒体入口-r07.json"
FILM = FORMAL / "影片演出/影片合同-r01.json"
R03_SHA = "8f02ab50126103686cb53d8dc081e48b745cc42cec8e1733b4b716afe617abb7"
DYNAMIC_SHA = "d5c4bb2dcb6b1030eee574e9d07799c71c4179cc82d56ff3c48222dd7114dd4d"
R07_SHA = "7471d9d09bde0336a5f4d36472a1c8caad5728f05de3de4a237e951b1fd98f69"
LEGACY_VOICE = re.compile(r"legacy_game:story_assets/vo__otv_(\d+)_.+\.ogg")


def check_body(scene, draft, original, runtime):
    anchors = [r for r in draft["records"] if r["body_reference"]]
    source = [c["line_ref"] for c in original["calls"] if c["line_ref"]]
    current = [s for s in runtime["steps"] if s["kind"] == "line"]
    assert len(anchors) == len(source) == len(current), scene
    if current:
        assert runtime["text_source"]["sha256"] == draft["existing_body_reader"]["corpus_region_sha256"], scene
    else:
        assert runtime["text_source"] is None, scene
    counts = Counter()
    for r, lref, step in zip(anchors, source, current, strict=True):
        reference = step["line_ref"]
        assert reference == {k: lref[k] for k in ("seq", "lineno", "index")}
        assert (lref["seq"], lref["cn_sha256"]) == (r["body_reference"]["seq"], r["body_reference"]["cn_sha256"])
        assert step["id"] == f"line-{lref['seq']}"
        cue = r["observation"]["cue"]
        counts["body_lines"] += 1
        assert not step.get("voice_gate"), (scene, step["id"])
        if cue is None:
            assert not step.get("voice") and "voice_request" not in step, (scene, step["id"])
            counts["body_without_new_voice"] += 1
            continue
        assert int(step["voice_request"]) == cue, (scene, step["id"])
        chosen = step["voice"]["product_asset"]
        named = LEGACY_VOICE.fullmatch(chosen)
        assert named and int(named.group(1)) == cue, (scene, step["id"], chosen)
        counts["legacy_voice_identifiers_matching_cue"] += 1
    return counts


def check_scene(entry, frozen, source_entry, commands):
    name = entry["scene"]
    scene_path = EXECUTION / entry["file"]
    original_path = OTV / source_entry["path"]
    draft_path = HERE / "场景" / f"{name}.json"
    assert digest(scene_path) == entry["sha256"]
    assert digest(original_path) == source_entry["sha256"]
    assert digest(draft_path) == frozen["outputs_sha256"][f"场景/{name}.json"]
    draft, original, runtime = unpack(draft_path), unpack(original_path), unpack(scene_path)
    steps = runtime["steps"]
    step_ids = {s["id"] for s in steps}
    controls = {r["order"]: r for r in runtime["native_controls"]}
    assert len(controls) == len(runtime["native_controls"])
    assert all(not runtime[key] for key in ("native_prompts", "native_menus", "native_lines"))
    path_types = Counter(step["kind"] for step in steps)
    action_origins = Counter(step["origin"]["system"] for step in steps if step["kind"] == "action")
    assert all(s["wait"] == "none" for s in steps if s["kind"] == "action"), name
    assert set(action_origins) <= {"legacy_production"}, name
    terminal = steps[-1]
    assert terminal["kind"] in {"jump", "dispatch", "return"}, name
    body_counts = check_body(name, draft, original, runtime)
    missing = Counter()
    native_site_rows = []
    matched_media = Counter()
    before = len(controls)
    for row, call in zip(draft["records"], original["calls"], strict=True):
        position = row["site"]["byte"][0]
        native = row["site"]["native"]
        assert (position, row["site"]["sha256"]) == (call["coordinate"]["start"], call["coordinate"]["sha256"])
        base = {"task": row["site"]["task"], "byte": position, "native": native,
                "original_ref_sha256": row["site"]["sha256"]}
        result = controls.pop(position, None)
        if result is None:
            missing[native] += 1
            matched_media["without_native_cue"] += len(row["uses"])
            native_site_rows.append({**base, "r07_native_control": None})
            continue
        step = result["step"]
        assert step["args"]["native_command"] == native
        this_site = step["origin"]["site"]
        assert this_site["site"] == call["coordinate"]["site"]
        assert [this_site["start"], this_site["end"]] == row["site"]["byte"]
        assert result["status"] == "selected" and result["host_handler"] == "requires_dispatch_registration"
        assert step["id"] not in step_ids
        commands[step["command"]][step["wait"]] += 1
        source_refs = [(u["use_id"], u["asset_key"], u["condition"]) for u in row["uses"]]
        target_refs = [(u["use_id"], u["asset_key"], u["condition"]) for u in step["args"]["resources"]]
        assert source_refs == target_refs, (name, position)
        matched_media["known_key"] += sum(u[1] is not None for u in source_refs)
        matched_media["dynamic"] += sum(u[1] is None for u in source_refs)
        native_site_rows.append({**base,
                                 "r07_native_control": {"id": step["id"], "command": step["command"],
                                                        "wait_hint": step["wait"], "in_steps": False,
                                                        "registration": result["host_handler"]}})
    assert not controls
    unplaced = runtime["coverage"]["unplaced_events"]
    assert all(row["reason"] == "event_not_selected" for row in unplaced)
    return {"scene": name, "r07_file": entry["file"], "r07_sha256": entry["sha256"],
            "r03_file": f"场景/{name}.json", "r03_sha256": digest(draft_path),
            "origin_site_count": len(native_site_rows), "r07_native_control_count": before,
            "no_native_cue_by_type": missing, "refs": matched_media, "body": body_counts,
            "r07_default_steps": path_types, "r07_default_action_origins": action_origins,
            "r07_unselected_events": len(unplaced),
            "entry": runtime["entry"], "exit": {"kind": terminal["kind"], "id": terminal["id"],
                                                 "resolver": terminal.get("resolver"),
                                                 "target": terminal.get("target"),
                                                 "candidates": terminal.get("candidates")},
            "source_sites": native_site_rows}


def summarize(scenes):
    totals = Counter()
    for s in scenes:
        totals["source_positions"] += s["origin_site_count"]
        totals["r07_native_controls_requiring_host"] += s["r07_native_control_count"]
        totals["r07_unselected_candidates"] += s["r07_unselected_events"]
        totals["default_legacy_entries"] += s["entry"].startswith("g08:")
        totals.update(s["body"])
        totals.update({f"r07_media_refs_{key}": value for key, value in s["refs"].items()})
        totals.update({f"default_step_{key}": value for key, value in s["r07_default_steps"].items()})
        totals.update({f"without_native_cue_{key}": value for key, value in s["no_native_cue_by_type"].items()})
    assert len(scenes) == 28
    assert totals["source_positions"] == 7248 and totals["r07_native_controls_requiring_host"] == 7140
    assert totals["body_lines"] == 4323 and totals["legacy_voice_identifiers_matching_cue"] == 1386
    assert totals["r07_media_refs_known_key"] == 12395 and totals["r07_media_refs_dynamic"] == 22985
    assert totals["r07_media_refs_without_native_cue"] == 27
    return totals


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    write = parser.parse_args().write
    assert digest(R03) == R03_SHA and digest(DYNAMIC) == DYNAMIC_SHA
    assert digest(EXECUTION / "manifest.json") == R07_SHA
    execution = unpack(EXECUTION / "manifest.json")
    media = unpack(MEDIA)
    assert media["current_execution"]["manifest_sha256"] == R07_SHA
    assert media["plan"]["bound_at_generation"]["version"] == "r05"
    entries = {entry["scene"]: entry for entry in execution["scenes"] if entry["source"] == "OTV"}
    source_idx = [json.loads(line) for line in (OTV / "逐场索引.jsonl").read_text(encoding="utf-8").splitlines()]
    assert set(entries) == {r["scene"] for r in source_idx}
    frozen = unpack(R03)
    commands = defaultdict(Counter)
    scenes = [check_scene(entries[entry["scene"]], frozen, entry, commands) for entry in source_idx]
    totals = summarize(scenes)
    contract = {"scope": "OTV_source_to_existing_unified_data_comparison",
                "r07_manifest_sha256": R07_SHA, "r03_receipt_sha256": R03_SHA, "dynamic_receipt_sha256": DYNAMIC_SHA,
                "inputs": {relative_workspace(path): digest(path) for path in (STORE, SMOKE, FILM, MEDIA, R03, DYNAMIC)},
                "r07_entry": execution["entry"], "r07_scene_tree_sha256": execution["scene_tree_sha256"],
                "r07_media_plan": media["plan"]["relative_path"], "r03_media_source": "five_source_final_r02",
                "scope_totals": totals, "host_contract_commands": commands, "scenes": scenes}
    checksum = emit("统一编译源合同-r01.json", compact(contract) + "\n", write)
    print(compact({"result_sha256": checksum, "scenes": len(scenes), "host_commands": len(commands),
                   "totals": totals}))


if __name__ == "__main__":
    main()
