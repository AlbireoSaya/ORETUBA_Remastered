"""Compile the reviewed OT first chapter onto build16's data interfaces."""

import argparse
from collections import defaultdict
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory


HERE = Path(__file__).resolve().parent
EXECUTION = HERE.parent
FORMAL = EXECUTION.parent
LIBRARY = FORMAL.parents[1] / "游戏资源库/五源定稿候选/r04"
ROOT = next(p for p in HERE.parents if (p / "Galgame.md").is_file())
REVIEWED = FORMAL / "逐场演出/OT/第一章-r03"
BASE = ROOT / "临时/Godot-r07-program-release-hotfix-r06"
STAGED = BASE / "formal_data"
R07 = EXECUTION / "r07"
PROGRAM = BASE / "build-16/project/formal"
SOURCE = "OT"
SCENE = "s01_01a.sob"
TREE = "33e1cf6fdb00ec4828614aa635315916ecc76a43721e04d3a7936a723786f355"
CATALOG_SHA = "8b78923712f650aa6df56aaed03f6ce6dfb355d6b9e049b415c1e96b539e8c94"
SOURCE_SHA = "0ec10b5613417275d4459dacbd04c741c2eb4e09fdfe9e1f9f226a100931ad61"
SCENE_SHA = "6892cb6c83f84ab30f26c811258c6e3c5088ac2d43032079de5fe2a6bd887832"
PCK_SHA = "a2f672477a0937ead298b40185714135eb43a4a17c6c39566b41f2690aea0845"
VISUAL = "presentation-visual-chapter01-v2.json"
AUDIO = "presentation-audio-chapter01.json"
VISUAL_MEDIA = "presentation-visual-chapter01-media-v2.json"
MEDIA_INDEX = "presentation-media-index-visual-v2.json"
BODY_GATE = {"flag": 905, "equals": 0}

sys.path.insert(0, str(EXECUTION))
from build_execution import file_digest, require, validate_action, write_json


def read_json(path):
    return json.loads(path.read_bytes())


def only(rows, description):
    rows = list(rows)
    require(len(rows) == 1, f"{description}: expected exactly one result, got {len(rows)}")
    return rows[0]


def chapter_row(rows):
    return only((r for r in rows if (r.get("source"), r.get("scene")) == (SOURCE, SCENE)), SCENE)


def pin(path, expected=None):
    value = file_digest(path)
    require(expected is None or value == expected, f"Input digest changed: {path}")
    return {"file": path.relative_to(ROOT).as_posix(), "sha256": value}


def bind_assets(machine):
    """All direct and conditional use identities from the reviewed machine稿."""
    catalog = LIBRARY / "catalog.sqlite3"
    pin(catalog, CATALOG_SHA)
    bindings = {}
    objects = {}
    with closing(sqlite3.connect(catalog.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        db.row_factory = sqlite3.Row
        for request in machine["assets"]:
            use = request["use_id"]
            row = db.execute("SELECT * FROM asset_call WHERE use_id = ?", (use,)).fetchone()
            require(row is not None and use not in bindings, f"Missing or duplicate r04 use {use}")
            require((row["source"], row["scene"], row["pc"], row["asset_key"]) ==
                    (SOURCE, SCENE, request["site"], request["key"]), f"r04 use identity drift {use}")
            canonical = row["canonical_id"]
            asset = db.execute("SELECT kind, operation, composition_json FROM canonical_asset "
                               "WHERE canonical_id = ?", (canonical,)).fetchone()
            require(asset is not None and row["selection_status"].startswith("selected_"),
                    f"r04 selection unresolved {use}")
            parts = {}
            for part in db.execute(
                "SELECT part, media_object.* FROM asset_part JOIN media_object USING(object_id) "
                "WHERE canonical_id = ? ORDER BY part", (canonical,)
            ):
                object_id = part["object_id"]
                rel = Path(part["relative_path"])
                require(rel.parts[0] == "objects" and ".." not in rel.parts and not rel.is_absolute(),
                        f"Object outside r04 {object_id}")
                if object_id not in objects:
                    path = LIBRARY / rel
                    require(path.stat().st_size == part["bytes"] and file_digest(path) == part["byte_sha256"],
                            f"r04 object digest mismatch {object_id}")
                    # The build16 reader confines physical assets to res://media/.
                    runtime_path = "res://media/" + Path(*rel.parts[1:]).as_posix()
                    objects[object_id] = {"r04_path": rel.as_posix(), "runtime_path": runtime_path,
                                          "sha256": part["byte_sha256"], "bytes": part["bytes"]}
                parts[part["part"]] = object_id
            require(parts, f"r04 canonical asset without entity {canonical}")
            original_ref = json.loads(row["original_ref_json"])
            require(original_ref.get("condition") == request.get("condition"),
                    f"r04 source condition drift {use}")
            bindings[use] = {
                "call_id": row["call_id"], "source": SOURCE, "scene": SCENE, "site": row["pc"],
                "asset_key": row["asset_key"], "condition": original_ref.get("condition"),
                "selection": row["selection_status"], "kind": asset["kind"],
                "canonical_id": canonical, "operation": asset["operation"],
                "geometry": json.loads(row["geometry_json"] or "null"),
                "parts": parts,
            }
    return bindings, objects


def runtime_files(binding, objects):
    return {part: objects[object_id]["runtime_path"] for part, object_id in binding["parts"].items()}


def make_lines(machine, base, calls, bindings):
    text_source = base["text_source"]
    source_path = ROOT / text_source["file"]
    with source_path.open("rb") as stream:
        stream.seek(text_source["offset"])
        raw = stream.read(text_source["length"])
    require(hashlib.sha256(raw).hexdigest() == text_source["sha256"], "Chinese manuscript window drift")
    require(raw == read_frozen_text_window(text_source), "Build16 Chinese manuscript window differs")
    manuscript = json.loads(raw)
    require(manuscript["scene_id"] == text_source["legacy_scene_id"], "Text scene ID mismatch")
    steps = {s["id"]: s for s in base["steps"] if s["kind"] == "line"}
    rows = {}
    for call_key, line in sorted(machine["h462_lines"].items(), key=lambda i: int(i[0])):
        pc = int(call_key)
        step = steps[line["line_id"]]
        call = calls[pc]
        locator = step["line_ref"]
        text = manuscript["lines"][locator["seq"] - 1]
        wait = calls[pc + 32]
        require(call["function"] == "H462" and call["dialogue_operand_matches"] == [step["id"]],
                f"H462 association changed at {pc}")
        require(step["origin"]["site"]["source_address"] == line["operand_pc"],
                f"Text operand drift at {pc}")
        require(all(text[k] == locator[k] for k in ("seq", "lineno", "index")) and text["cn"],
                f"Chinese manuscript line drift at {pc}")
        require(wait["performance"] == {"operation": "dialogue.wait", "args": {"text_wait_flag": 0}} and
                wait["previous_line_by_address"] == line["line_id"], f"Original dialogue wait drift at {pc}")
        uses = call.get("use_ids", [])
        voice = bindings[uses[0]] if uses else None
        if voice:
            require(len(uses) == 1 and voice["site"] == pc and voice["asset_key"].split("/")[-1] ==
                    f"{text['voice'].lower()}.ogg" and step["voice_request"] == text["voice"],
                    f"Voice token drift at {pc}")
            require(set(step["voice"]) == {"product_asset"}, f"Old voice alias drift at {pc}")
        else:
            require(not text["voice"] and "voice" not in step and "voice_request" not in step,
                    f"Unexpected voice on silent original line at {pc}")
        rows[pc] = {"id": step["id"], "line_ref": locator, "text_operand_pc": line["operand_pc"],
                    "readbook": line["readbook"], "wait_pc": wait["pc"],
                    "voice_use_id": uses[0] if voice else None,
                    "build16_voice_alias": step.get("voice")}
    voiced = [r for r in rows.values() if r["voice_use_id"] is not None]
    require(len(rows) == len(steps) == 52 and len(voiced) == 50 and
            [r["id"] for r in rows.values() if r["voice_use_id"] is None] == ["line-85", "line-115"],
            "First chapter line or voice denominator changed")
    return rows


def read_frozen_text_window(ref):
    with (STAGED / "text" / ref["file"]).open("rb") as stream:
        stream.seek(ref["offset"])
        return stream.read(ref["length"])


def make_media(catalogue, objects, base, lines):
    index = read_json(STAGED / MEDIA_INDEX)
    chapter = chapter_row(index["scenes"])
    media_relative = Path(chapter["file"])
    baseline = read_json(STAGED / media_relative)
    rows = baseline["assets"] if isinstance(baseline, dict) else baseline
    step628 = only((s for s in base["steps"] if s["id"] == "ot:s01_01a.sob:628"), "base +628")
    require(step628["media"]["use_id"] == 4966, "Base +628 asset changed")
    requested = [(4966, step628["id"], step628["media"])]
    requested.extend((r["voice_use_id"], r["id"], r["build16_voice_alias"])
                     for r in lines.values() if r["voice_use_id"] is not None)
    projected = []
    comparison = []
    for use, step_id, old_lookup in requested:
        binding = catalogue[use]
        old = only((r for r in rows if r["reference"].get("step_id") == step_id and
                    r["reference"].get("use_id") == use and
                    r["reference"].get("asset_key") == binding["asset_key"]), f"Build16 media {step_id}")
        require(all(old["reference"].get(k) == v for k, v in old_lookup.items()),
                f"Build16 lookup alias changed for {step_id}")
        files = runtime_files(binding, objects)
        projected.append({
            "status": "staged", "reason": "r04_selected_source_call",
            "reference": {**old["reference"], "site": binding["site"]},
            "scope_status": "selected", "geometry": binding["geometry"],
            "kind": binding["kind"], "operation": binding["operation"],
            "runtime_binding": None, "files": files,
            "canonical_id": binding["canonical_id"],
        })
        comparison.append({"asset_site": binding["site"], "step": step_id, "use_id": use,
                           "installed_files": old["files"], "r04_files": files,
                           "same_file_ref": old["files"] == files})
    # Replace the chapter rows. The historical fallback records are not carried forward.
    chapter["assets"] = len(projected)
    index["assets"] = sum(r["assets"] for r in index["scenes"])
    visual = read_json(STAGED / VISUAL_MEDIA)
    bg = catalogue[4966]
    visual["assets"][bg["asset_key"]] = {
        "asset_key": bg["asset_key"], "files": runtime_files(bg, objects), "geometry": bg["geometry"],
        "operation": bg["operation"], "canonical_id": bg["canonical_id"],
    }
    return index, visual, media_relative, projected, comparison


def new_action(call, machine, template, args):
    site = call["pc"]
    callee = int(call["function"].split("+")[1])
    prior_origin = template["origin"]["site"]
    require((prior_origin["offset"], prior_origin["callee"]) == (site, callee),
            f"Installed cue ID no longer identifies original call {site}")
    step = {
        "id": template["id"], "kind": "action", "command": template["command"],
        "args": args, "wait": template["wait"], "status": "selected",
        "origin": {"system": SOURCE, "locator": SCENE, "source_sha256": machine["source_sha256"],
                   "site": {"coordinate": "SOB_CODE", "offset": site, "callee": callee}},
    }
    validate_action(step)
    return step


def conditional_black_data(calls, machine, baseline):
    return {
        "parent_guard": {"pc": 504, "global": 864, "operator": "nonzero",
                         "zero_target": 612, "first_call": 536},
        "helper_guard": {"global": 905, "equals": 0},
        "same_visit_actions": [
            new_action(calls[pc], machine, baseline[pc], args) for pc, args in (
                (536, {"op": "shot", "source_gate": BODY_GATE,
                       "duration_ms": calls[536]["performance"]["args"]["duration_word"],
                       "clear": True, "color": 0}),
                (576, {"op": "wait", "source_gate": BODY_GATE, "include_quake": False}),
            )
        ],
        "parent_write": {"pc": 600, "global": 864, "value": 0,
                         "on_nonzero_parent_path_even_if_helper_early_returns": True},
        "continue_pc": 612, "evidence": "original-g864-receipt.json",
    }


def make_overlays(machine, calls, bindings, objects):
    visual, audio = (read_json(STAGED / name) for name in (VISUAL, AUDIO))
    patches = {VISUAL: chapter_row(visual["scenes"]), AUDIO: chapter_row(audio["scenes"])}
    baseline = {}
    for overlay in (visual, audio):
        require(overlay["scene_tree_sha256"] == TREE, "Build16 overlay belongs to another tree")
        patch = chapter_row(overlay["scenes"])
        require(patch["scene_sha256"] == SCENE_SHA, "Build16 overlay belongs to another chapter")
        for item in patch["before"]:
            for step in item["actions"]:
                site = step["origin"]["site"]["offset"]
                require(site not in baseline, f"Duplicate installed cue at {site}")
                baseline[site] = {**step, "base_anchor": item["anchor"]}

    # Conjunction G864 != 0 and G905 == 0 is outside build16's simple flag gate.
    # Do not substitute a G905-only fade in the reviewed fresh-entry projection.
    openings = calls[772]["performance"]["args"]
    require((openings["rule"], openings["rule_edge_width_word"]) == (0xFFFFFFFF, 0),
            "Opening is no longer the certified ordinary cross")
    visual_args = {
        772: {"op": "shot", "source_gate": BODY_GATE, "duration_ms": openings["duration_word"],
              "asset_key": bindings[calls[628]["use_ids"][0]]["asset_key"]},
        5828: {"op": "shot", "source_gate": BODY_GATE, "clear": True, "color": 0xFFFFFF,
               "duration_ms": calls[5828]["performance"]["args"]["duration_word"]},
        5868: {"op": "wait", "source_gate": BODY_GATE, "include_quake": False},
    }
    audio_args = {}
    for pc in (868, 5796):
        call = calls[pc]
        args = call["performance"]["args"]
        gate = call["exact_guard"]
        audio_args[pc] = {
            "operation": args["request"], "track": args["track"], "fade_ms": args["fade_ms"],
            "loop_enabled": bool(args["loop_flag"]), "restart_same": False,
            "source_gate": {**BODY_GATE, "at": gate["gate"], "skip_to": gate["resume"],
                            "remembered_number": gate["remembered_number"], "shape": gate["body"]},
            "call_return_pc": call["call_return_pc"], "after_cleanup_pc": call["after_cleanup_pc"],
        }
    bgm = machine["first_chapter_actions"]["bgm"]
    require(calls[868]["use_ids"] == [bgm["intro_use"], bgm["loop_use"]], "BGM A/B use order drift")
    for part in ("intro", "loop"):
        binding = bindings[bgm[part + "_use"]]
        audio_args[868][part] = runtime_files(binding, objects)["main"]
        audio_args[868][part + "_asset_key"] = binding["asset_key"]
    wait = bgm["source_wait"]
    audio_args[5900] = {
        "operation": "wait", "call_return_pc": wait["raw_return_pc"],
        "after_cleanup_pc": wait["post_cleanup_pc"],
        "source_gate": {**BODY_GATE, "at": wait["helper_reads_G905_at"], "skip_to": wait["raw_return_pc"],
                        "shape": "wait_helper_restore_returns_early", "scope": "func_lib.sob"},
        "helper_restore_gate": {**BODY_GATE, "helper": wait["helper_reads_G905_at"],
                                "early_return_pc": wait["helper_returns_without_wait_when_G905_nonzero_at"]},
    }
    emitted = {}
    for leaf, args_by_pc in ((VISUAL, visual_args), (AUDIO, audio_args)):
        by_anchor = defaultdict(list)
        for pc, args in args_by_pc.items():
            step = new_action(calls[pc], machine, baseline[pc], args)
            by_anchor[baseline[pc]["base_anchor"]].append(step)
            emitted[pc] = step
        patches[leaf]["before"] = [{"anchor": anchor, "actions": steps} for anchor, steps in by_anchor.items()]
    require(list(sorted(emitted)) == [772, 868, 5796, 5828, 5868, 5900], "Unexpected emitted cue coverage")
    return visual, audio, emitted, baseline


def host_requirements(machine, calls, baseline):
    source = machine["first_chapter_actions"]
    fog = source["fog"]
    tail = only(machine["named_exits"], "original named exit")
    return {
        "entry_state": {
            "positions": [8, 32, 56, 68, 80, 92, 104, 156, 196, 224, 236, 296, 308, 336, 368,
                          392, 396, 420, 424, 476, 492],
            "entry_native_functions": {pc: calls[pc]["function"] for pc in (8, 32, 156, 368)},
            "windows": [{"from": 104, "through": 296,
                         "condition": "(((G905 == 0) & H9(0,13)) & G369) | (G905 & (G786 != 0))",
                         "operator_kind": "u32 bitwise for & and |; predicates produce 0 or 1",
                         "H9_call": 156, "nonzero_target": 308, "zero_target": 492},
                        {"from": 308, "through": 392, "request": "ScSkip", "save_departure_in": "G912[1]",
                         "write_pc": 336, "write_source": "G370", "yield_pc": 392, "resume_pc": 396},
                        {"from": 396, "through": 492, "after_ScSkip": {"G910_nonzero": 420,
                         "G910_zero_and_G912_0_nonzero": 6008, "otherwise": 492}}],
            "program_hook": "controls_ot.gd::enter/before_step; establish real original state and nested returns",
            "bounded_current_hook": "fresh entry writes G806/G808; no chapter-specific ScSkip/state dispatch",
        },
        "black_scene_branch": conditional_black_data(calls, machine, baseline),
        "prepare_ef05a": {
            "pc": 628, "actual_use": calls[628]["use_ids"][0],
            "args": calls[628]["performance"]["args"], "helper_gate": BODY_GATE,
            "preserve_other_slots": True, "prepare_without_present": True,
            "program_hook": "background.prepare and ot.chapter01_visual must share the same pending group",
            "bounded_current_hook": "base action uses the generic stage's pending dictionary without the G905 gate",
        },
        "fog_factory_724": {
            "parent_pc": 724, "helper": fog["helper"], "restore_gate": BODY_GATE,
            "target": fog["target"], "task_slot": fog["task_slot"],
            "factory": {"name": "bg_haze", "type": 14000, "register_va": "0x43DBD0",
                        "update_va": "0x43DCE0", "native_call_pc": 74820,
                        "source_surface_field": "DrawContext+0x44", "derived_surface_field": "DrawContext+0x58"},
            "effect_gate": {"native_pc": 73736, "handler": "H9", "args": [0, 6],
                            "empty_after_same_slot_cleanup_when_disabled": True},
            "setup": dict(zip(fog["parameter_order_from_wave"], fog["parameter_values"])),
            "native_cases": [fog["normal_source_case"], fog["same_slot_cleanup_case"]],
            "requires": [
                "subsequent accepted H9(0,6) only creates the task after same-slot cleanup",
                "own task and displaced surface by original DrawContext; keep the original 800x600 sample space",
                "save actual phase and ownership across a bookmark; reset superseded visit callbacks",
            ],
            "build16": "chapter01_visual.gd handles noise but has no bg_haze factory or G820/G781 owner",
        },
        "cross_772_5828": {
            "parent_pcs": [772, 5828], "script_slot_updates": fog["script_context_exchanges"],
            "requires": [
                "retain the two physical DrawContexts and their derived surfaces until each last frame",
                "exchange the G820 script slots at registration, avoiding loss of outgoing fog",
                "honor the original immediate path and release the old draw owner",
            ],
            "build16": "_present installs destination and blends a former picture; no dedicated G820/DrawContext exchange",
        },
        "dialogue": {
            "advance_operation": "FUNC_LIB+11324", "wait_word": 0,
            "requires": [
                "follow H462/H762 then confirm at the paired original wait PC",
                "input before first glyph is not buffered; accepted reveal completes only to next native wait",
                "accepted confirmation before timer deadline still waits for native EOF; timer expiry alone never confirms",
                "voice and auto/skip gate use actual saved settings and original input filters",
            ],
            "build16": "player.gd::_advance reveals then advances; it does not implement native input/timing state or H762/H676 lifecycle",
        },
        "message_fade_5700": {
            **source["message_window"], "callee": 30496, "restore_gate": BODY_GATE,
            "wait": "complete", "after_cleanup_pc": calls[5700]["after_cleanup_pc"],
            "alpha_targets": ["G810 dialogue body", "G811 name"],
            "visibility_dependencies": ["name for the currently named line",
                                        "G817 shortcuts with G819 and H9(0,9)",
                                        "associated G812 visible-state request when flagged"],
            "requires": "wait until hide commit after alpha reaches zero, reset stored alpha, then permit +5724",
            "build16": "player.gd::_present immediately hides the OT dialogue on the next action; the R23A close handler is source-specific",
        },
        "audio_state": {
            "numbered_requests": [calls[site]["exact_guard"] for site in (868, 5796)],
            "state_writes": [832, 5760], "remembered_track_global": 783,
            "wait_site": source["bgm"]["source_wait"], "immediate_wait_setting": {
                "call": "H9", "args": [0, 0], "equals": 1, "native_immediate_stop": 130012,
                "parent_returns_at": 5908,
            },
            "requires": "preserve cut/replay owner, actual setting, live H659 and G783 data separately from audible track",
            "build16": "A→B, resend retain and separate tween completion exist; no G783 write or original H9(0,0) branch",
        },
        "fog_release_5940_5972": {
            **fog["cleanup"],
            "requires": "run both original callers with live slots and clear the derived pixels at the H208 boundary",
            "build16": "no matching operations",
        },
        "tail": {
            **tail, "completion_write": {"pc": 5996, "global": 369, "value": 1},
            "buffer_global": 805, "same_frame_status_global": 912,
            "after_H57": {"pc": 6100, "write": "G912[0]=0", "before_H1": True},
            "G864_handoff": "preserved by H1+RET; see original-g864-receipt.json",
            "ordered_original_sites": [5996, 6008, 6020, 6048, 6072, 6084, 6100, 6124, 6144, 6168],
            "requires": "write named target, request H1, then commit at RET with the same live parent and avoid duplicate dispatch",
            "build16": "plain jump covers observed normal target only; no H57 buffer, H1 request/RET commit or staged source writes",
        },
        "restore_legacy": {
            "keep_line_ids": True, "restore_must_not_replay_skipped_av": True,
            "requires": "map an old snapshot by exact line / operand and reconstruct actual original state, fog phase and cross ownership from that visit",
            "build16": "chapter_av_restore.gd can reconcile 53A/B and an EF05A candidate frame for selected anchors. It cannot recover omitted fog or original seek state.",
        },
    }


def comparison_rows(machine, lines, calls, emitted, baseline, jump_id):
    by_wait = {line["wait_pc"]: line for line in lines.values()}
    groups = {
        8: ("partial", "entry_state"), 32: ("required", "entry_state"),
        156: ("required", "entry_state"), 368: ("required", "entry_state"),
        536: ("guard_mismatch", "black_scene_branch"), 576: ("guard_mismatch", "black_scene_branch"),
        628: ("partial", "prepare_ef05a"), 724: ("missing", "fog_factory_724"),
        772: ("partial", "cross_772_5828"), 868: ("partial", "audio_state"),
        5700: ("missing", "message_fade_5700"), 5796: ("partial", "audio_state"),
        5828: ("partial", "cross_772_5828"), 5868: ("present", "cross_772_5828"),
        5900: ("partial", "audio_state"), 5940: ("missing", "fog_release_5940_5972"),
        5972: ("missing", "fog_release_5940_5972"), 6048: ("missing", "tail"),
        6144: ("partial", "tail"),
    }
    rows = {}
    for pc, call in sorted(calls.items()):
        if pc in lines:
            status, contract = "anchor_and_text_present", "dialogue"
            step = lines[pc]["id"]
        elif pc in by_wait:
            status, contract = "player_wait_partial", "dialogue"
            step = by_wait[pc]["id"]
        else:
            status, contract = groups[pc]
            step = baseline.get(pc, {}).get("id")
            if pc == 628:
                step = "ot:s01_01a.sob:628"
            if pc == 6144:
                step = jump_id
        rows[pc] = {"pc": pc, "callee": call["function"], "original_return_pc": call["call_return_pc"],
                    "installed_status": status, "installed_step": step, "host_requirement": contract,
                    "candidate_step": emitted.get(pc, {}).get("id", step if pc not in (536, 576) else None)}
    direct_writes = {56: "entry_state", 68: "entry_state", 80: "entry_state", 92: "entry_state",
                     492: "entry_state", 600: "black_scene_branch", 832: "audio_state",
                     5760: "audio_state", 5996: "tail"}
    for pc, index, value in machine["direct_global_writes"]:
        rows[pc] = {"pc": pc, "global": index, "operation": "write", "value": value,
                    "installed_status": "required", "host_requirement": direct_writes[pc]}
    for pc, contract in {
        104: "entry_state", 196: "entry_state", 224: "entry_state", 236: "entry_state",
        296: "entry_state", 308: "entry_state", 336: "entry_state", 392: "entry_state",
        396: "entry_state", 420: "entry_state", 424: "entry_state", 476: "entry_state",
        504: "black_scene_branch", 516: "black_scene_branch", 796: "audio_state",
        820: "audio_state", 5724: "audio_state", 6008: "tail", 6020: "tail", 6072: "tail",
        6084: "tail", 6100: "tail", 6124: "tail", 6168: "tail",
    }.items():
        rows[pc] = {"pc": pc, "installed_status": "required", "host_requirement": contract}
    require(len(calls) == 123 and len(machine["original_instructions"]) == 665, "Original chapter denominator changed")
    return list(row for _, row in sorted(rows.items()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="Fresh output directory inside this work package.")
    parser.add_argument("--verify-current-installation", action="store_true",
                        help="Also require the current Windows installation to be the frozen build16.")
    args = parser.parse_args()
    out = args.out.resolve()
    require(out.is_relative_to(HERE) and not out.exists(), "Output must be new and inside the work package")
    original_machine = REVIEWED / "机器/s01_01a.json"
    installed = ROOT / "成品/我们没有翅膀_Godot试玩"
    pins = {
        "source_machine": pin(original_machine, SOURCE_SHA),
        "source_package": pin(REVIEWED / "版本.json",
                              "769f538e0f7e9d7d765e4688860bff0d5eeca763c24fb0dd6189e4b4a393acf8"),
        "source_director": pin(REVIEWED / "各场/s01_01a.html"),
        "source_review": pin(ROOT / "工程记录/2026-11-28_对于OT第一章与序章原作演出底稿r03的差量独立审查.md"),
        "r04": pin(LIBRARY / "catalog.sqlite3", CATALOG_SHA),
        "compiler": pin(Path(__file__).resolve()),
        "g864_vm_receipt": pin(HERE / "original-g864-receipt.json"),
        "g864_vm_verifier": pin(HERE / "verify_original_g864.py"),
        "godot_consumer_check": pin(HERE / "consume_chapter.gd"),
        "godot_verifier": pin(HERE / "verify_consumption.py"),
        "build16_pck": pin(BASE / "Wingless.pck", PCK_SHA),
    }
    for name in (VISUAL, AUDIO, VISUAL_MEDIA, MEDIA_INDEX):
        pins[name] = pin(STAGED / name)
    for script in ("session.gd", "session_cues.gd", "controls_ot.gd", "presentation.gd",
                   "presentation_audio_ot.gd", "chapter01_visual.gd", "presentation_stage.gd",
                   "player.gd", "chapter_av_restore.gd", "presentation_catalog.gd", "vendor/execution_store.gd"):
        pins[script] = pin(PROGRAM / script)
    manifest = read_json(R07 / "manifest.json")
    scene_ref = chapter_row(manifest["scenes"])
    pins["build16_manifest"] = pin(R07 / "manifest.json",
                                   "7471d9d09bde0336a5f4d36472a1c8caad5728f05de3de4a237e951b1fd98f69")
    require(manifest["scene_tree_sha256"] == TREE and scene_ref["sha256"] == SCENE_SHA, "Execution manifest drift")
    require(file_digest(STAGED / "执行稿/r07/manifest.json") == pins["build16_manifest"]["sha256"],
            "R07 manifest is not the build16 one")
    pins["build16_scene"] = pin(R07 / scene_ref["file"], SCENE_SHA)
    require(file_digest(STAGED / "执行稿/r07" / scene_ref["file"]) == SCENE_SHA,
            "Chapter is not the staged build16 one")
    base = read_json(R07 / scene_ref["file"])
    original = read_json(original_machine)
    calls = {call["pc"]: call for call in original["source_calls"]}
    bindings, objects = bind_assets(original)
    lines = make_lines(original, base, calls, bindings)
    index, visual_media, media_relative, media_rows, media_diff = make_media(bindings, objects, base, lines)
    pins["build16_chapter_media"] = pin(STAGED / media_relative)
    if args.verify_current_installation:
        expected = {
            "Wingless.pck": PCK_SHA,
            **{f"formal_data/{name}": pins[name]["sha256"] for name in (VISUAL, AUDIO, VISUAL_MEDIA, MEDIA_INDEX)},
            f"formal_data/{media_relative.as_posix()}": pins["build16_chapter_media"]["sha256"],
            f"formal_data/执行稿/r07/{scene_ref['file']}": SCENE_SHA,
        }
        for relative, sha256 in expected.items():
            pin(installed / relative, sha256)
        print("Current installation matches the build16 PCK, scene, and five data inputs.")
    visual, audio, emitted, baseline = make_overlays(original, calls, bindings, objects)
    for part in ("intro", "loop"):
        use = original["first_chapter_actions"]["bgm"][part + "_use"]
        old, new = baseline[868]["args"][part], emitted[868]["args"][part]
        media_diff.append({"asset_site": 868, "step": emitted[868]["id"], "use_id": use,
                           "installed_files": {"main": old}, "r04_files": {"main": new},
                           "same_file_ref": old == new})
    jump = only((s for s in base["steps"] if s["kind"] == "jump"), "existing normal jump")
    require(jump["origin"]["site"] == 6144 and jump["target"]["scene"] == original["named_exits"][0]["target"],
            "Old normal jump does not match original tail")
    projection = {
        "schema": "ot-chapter01-compile/1", "source": SOURCE, "scene": SCENE,
        "source_tree": TREE, "blocking_host_contracts": True,
        "scope": "r03 s01_01a.sob +0 through +6168 and direct target entry. Current-reader projection for review.",
        "ordinary_existing_target": jump["target"],
        "first_line_of_next_scene": {"id": "line-10", "h462_pc": 1012, "operand_pc": 1008},
        "chinese_source": base["text_source"],
        "original_pc_count": len(original["original_instructions"]),
        "positions": comparison_rows(original, lines, calls, emitted, baseline, jump["id"]),
        "lines": lines, "assets": bindings, "objects": objects, "media_comparison": media_diff,
        "host_requirements": host_requirements(original, calls, baseline),
    }
    known_data = {
        VISUAL: visual, AUDIO: audio, VISUAL_MEDIA: visual_media, MEDIA_INDEX: index,
        media_relative.as_posix(): media_rows, "chapter-contract.json": projection,
    }
    with TemporaryDirectory(prefix=".compiling-", dir=HERE) as temp:
        stage = Path(temp) / "data"
        stage.mkdir()
        for relative, value in known_data.items():
            target = stage / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            write_json(target, value)
        outputs = {rel: file_digest(stage / rel) for rel in known_data}
        write_json(stage / "version.json", {
            "version": "ot-chapter01-compile-r01", "pins": pins, "outputs": outputs,
            "requires_host_review_before_integration": True,
        })
        stage.rename(out)
    print(f"{SCENE}: {len(lines)} lines, 50 voices, {len(bindings)} source asset calls, "
          f"{len(objects)} r04 entities, {len(emitted)} projected cues, {len(projection['positions'])} compared PCs")


if __name__ == "__main__":
    main()
