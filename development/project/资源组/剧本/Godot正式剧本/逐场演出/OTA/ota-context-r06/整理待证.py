"""Bind known OTA optional input and resource providers to the frozen scene positions."""

from argparse import ArgumentParser
from collections import Counter, defaultdict
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys

from 履历媒体 import INSTALL, SEM, build as backlog


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[7]
SCENES = HERE.parent / "ota-source-r05"
PRIOR = HERE.parent / "ota-source-r04"
FROZEN_SHA256 = "8ec46573eb96f28273e80c9e604bc67ef4ebb5d7272577a05c56a7f62cafb9e5"
SYSTEM_GUIDE = SEM / "ota-3237-service-guide"
CATALOG = HERE.parents[4] / "游戏资源库/五源定稿候选/r03/catalog.sqlite3"
sys.path.insert(0, str(SYSTEM_GUIDE / "r05"))
import parent_candidates


STATIC_SOUND = {
    83488: ("func_lib", 13088, {"slot": {"frame_plus": 16}, "loop": {"frame_plus": 12}}),
    83489: ("func_lib", 13616, {"slot": {"frame_plus": 20}, "loop": {"constant": 0}}),
    83490: ("func_lib", 14236, {"slot": {"frame_plus": 16}, "loop": {"constant": 0}}),
    83491: ("func_lib", 16752, {"slot": {"constant": 6}, "loop": {"frame_plus": 12}}),
    83492: ("func_lib", 17248, {"slot": {"constant": 6}, "loop": {"constant": 0}}),
    83805: ("logo", 1668, {"slot": {"constant": 6}, "loop": {"constant": 0}}),
}


def digest(raw):
    return sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    return map(json.loads, path.read_bytes().splitlines())


def bytes_json(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def bytes_lines(values):
    return "".join(json.dumps(v, ensure_ascii=False, separators=(",", ":")) + "\n" for v in values).encode("utf-8")


def pin(path):
    return {"path": path.relative_to(PROJECT).as_posix() if path.is_relative_to(PROJECT) else path.as_posix(),
            "sha256": digest(path.read_bytes())}


def location(event):
    site = event["site"]
    data = {"source": "OTA", "scene": event["scene"], "coordinate": site["coordinate"], "offset": site["offset"]}
    if identity := event.get("linear_fact", {}).get("record_sha256"):
        data["record_sha256"] = identity
    return data


def current_docs(receipt):
    index = SCENES / "逐场索引.jsonl"
    assert digest(index.read_bytes()) == receipt["index_sha256"]
    for meta in rows(index):
        if meta["kind"] != "SOB":
            continue
        raw = (SCENES / meta["machine"]).read_bytes()
        assert digest(raw) == meta["machine_sha256"]
        doc = json.loads(raw)
        assert doc["scene"] == meta["scene"] and doc["original_scene"]["source_sha256"] == meta["original_sha256"]
        yield doc["scene"], doc


def events_by_site(docs):
    return {(name, event["site"]["coordinate"], event["site"]["offset"]): event
            for name, doc in docs.items() for event in doc["events"]}


def graph_boundaries(source_proof):
    expected = read(source_proof)["origins"]
    assert expected["sobs"] == 14 and expected["system_edges"] == 56 and len(expected["entries"]) == 13
    source = parent_candidates.original_code()
    ordinary = {name: parent_candidates.paths(source, name, 0, stay_in=name)
                for name in ("config1", "config2", "gallery")}
    shared = {pc: parent_candidates.paths(source, "func_lib", pc, stay_in="func_lib")
              for pc in expected["entries"]}
    return ordinary, shared


def gallery_navigation(focus, current_events):
    replay = focus["replay"]
    original_neighbors = {int(line["site"].split(":")[1]): line for line in focus["neighbors"]}
    target_by_action = {item["action"]: item for item in replay["targets"]}
    assert set(target_by_action) == {19, 20, 21, 22, 23}
    assert [target_by_action[i]["name"] for i in (20, 21, 22)] == ["51_1", "52_1", "53_1"]
    for offset, neighbor in sorted(original_neighbors.items()):
        source = current_events["gallery", "SOB_CODE", offset]
        assert source["operation"] == "ota.system.H725"
        assert source["original"]["handler_va"] == int(focus["resolved_bank"]["address"], 16)
        yield {
            **location(source), "state": "resolved_original_optional_navigation",
            "scene_entry": "optional_gallery", "action": neighbor["action"],
            "writes_navigation": dict(zip(("up", "down", "left", "right"), neighbor["neighbor_actions"])),
            "use_condition": ["target_registered", "target_enabled", "target_visible"],
            "success": {"updates": ["focus", "state=4"], "no_replay_until_confirm": True},
            "failed_validation": {"focus_not_transferred_to_neighbor": True, "fallback_va": focus["native"]["fallback"]},
            "category_1_replay_route": {"category": replay["gallery_type"],
                                        "name_table": replay["source_name_table"],
                                        "action_read_site": replay["menu_action_read"],
                                        "global_write_site": replay["g283_write"],
                                        "parent_ingress": {"scene": "main", "offset": replay["main_named_load"]},
                                        "slot": target_by_action.get(neighbor["action"])},
            "evidence": ["gallery_focus"],
        }


def source_classification(pending, graph, events, focus):
    optional, shared = graph
    revised = {(row["scene"], row["coordinate"], row["offset"]): row for row in gallery_navigation(focus, events)}
    by_position = defaultdict(list)
    for row in rows(pending):
        site = row["site"]
        by_position[(row["scene"], site["coordinate"], site["offset"])].append(row)
    assert len(by_position) == 171 and len(revised) == 12
    for key, claims in sorted(by_position.items()):
        scene, _coord, offset = key
        source = events[key]
        if key in revised:
            yield revised[key]
            continue
        if scene == "gameinit":
            yield {
                **location(source), "state": "asset_owner_open", "scene_entry": "startup_or_display_provider",
                "prior_observations": claims, "evidence": ["baseline_pending"],
            }
        elif scene == "func_lib":
            assert all((scene, offset) not in nodes for nodes in shared.values())
            yield {
                **location(source), "state": "no_known_explicit_ingress", "scene_entry": "shared_definition",
                "explicit_entry_count": len(shared), "indirect_entry": "not_established", "evidence": ["parent_roots"],
            }
        else:
            assert scene in optional
            family = [r for r in claims if r["kind"] == "service_guide"]
            assert len(family) == 1
            yield {
                **location(source), "state": "optional_service_path_open",
                "scene_entry": "optional_gallery" if scene == "gallery" else "optional_config",
                "structural_from_module_entry": (scene, offset) in optional[scene],
                "effect_group": family[0]["family"],
                "boundary": family[0]["boundary"],
                "evidence": ["service_guide", "parent_roots"],
            }


def assert_sound_frame(use, frames, key, expected):
    scene, offset, desc = expected
    source = frames[scene, "SOB_CODE", offset]
    assert (key["scene"], key["site"]) == (scene, f"sob:{offset}")
    assert source["operation"] == "ota.system.H675"
    preceding = [frames[scene, "SOB_CODE", pos] for pos in range(offset - 32, offset, 4)
                 if (scene, "SOB_CODE", pos) in frames
                 and frames[scene, "SOB_CODE", pos]["operation"] == "ota.sob.op.8"]
    assert len(preceding) == 2, (scene, offset)
    pushes = dict(zip(("slot", "loop"), preceding))
    for tag, push in pushes.items():
        assert push["operation"] == "ota.sob.op.8"
        spec = desc[tag]
        operands = push["linear_fact"]["operands"]
        assert len(operands) == 1
        word = operands[0]
        if "constant" in spec:
            assert word["word_on_disk"] == spec["constant"] and "relocation" not in word
        else:
            writer = frames[scene, "SOB_CODE", push["site"]["offset"] - 12]
            x, y = writer["linear_fact"]["operands"]
            assert writer["operation"] == "ota.sob.op.35" and x["word_on_disk"] == spec["frame_plus"]
            assert y["relocation"]["value"] == word["code_offset"] and y["relocation"]["group"] == 4
    visible = "optional_custom_logo_voice" if use == 83805 else "shared_definition"
    return {"source_hook": location(source), "request_kind": "play_already_loaded_slot",
            "source_arguments": desc, "context": visible,
            "positive": "槽已装且对应类别开，原器可发声",
            "negative": "槽空不发声，类静音不消耗播放；原父正常继续",
            "binding": "runtime_slot_previous_load_required", "evidence": ["system_sound", "parent_roots"]}


def choose_bgm(event, capture, store, lib):
    frame = event["service_frame"]
    assert event["site"]["offset"] == 122540 and frame["selector"] == 0
    assert capture["site"]["offset"] == 114252 and capture["service_frame"]["selector"] == 1
    assert capture["linear_fact"]["operands"][2]["relocation"]["value"] == 114280
    assert store["site"]["offset"] == 114276
    assert store["linear_fact"]["operands"][1]["relocation"]["value"] == 270
    arg = frame["arguments"][1]
    assert arg["frame_writers"][0]["pc"] == 122504 and arg["frame_writers"][0]["source"][0]["relocation"] == [0, 270]
    assert [x["raw"] for x in frame["arguments"][2:]] == [0, 1]
    names = ["ota:bgm.lpk:bgm89b.ogg", "ota:bgm.lpk:bgm89a.ogg"]
    canonical = []
    for key in names:
        ids = lib.execute("SELECT DISTINCT canonical_id FROM asset_call WHERE source='OTA' AND asset_key=?",
                          (key,)).fetchall()
        assert len(ids) == 1 and ids[0][0]
        canonical.append({"asset_key": key, "canonical_id": ids[0][0]})
    return {
        "source_hook": location(event), "request_kind": "restore_captured_bgm",
        "context": "gallery_return_after_replay", "capture": location(capture), "store": location(store),
        "source_arguments": [0, {"bank": "G0", "index": 270}, 0, 1],
        "cases": [
            {"when": {"captured_track": 0}, "request": "stop_now", "opens_new_media": False},
            {"when": "captured_track_nonzero_equals_currently_selected", "request": "keep_existing_progress",
             "opens_new_media": False},
            {"when": {"captured_track": 89, "selection_changed": True},
             "request": "open_original_pair", "player_argument_order": canonical},
        ],
        "remaining": "loaded track chosen by the original encounter and current playback state",
        "evidence": ["gallery_original", "original_bgm"],
    }


def catalog_dynamic(path):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as lib:
        for use_id, scene, site, role, original in lib.execute(
            "SELECT use_id,scene,site_json,role,original_ref_json FROM asset_call "
            "WHERE source='OTA' AND selection_status='dynamic_unresolved' ORDER BY use_id"
        ):
            yield lib, use_id, {"source": "OTA", "scene": scene, "use_id": use_id,
                                "site": json.loads(site), "role": role}, json.loads(original)


def resolve_dynamic(catalog, events, source_graph, portraits, startup):
    original_ports = [args for at, call, args in startup["cases"][0]["calls"]
                      if at == ["navel04", 1388] and call == "archive_registration_port"]
    assert all(args[1:] == [-1, 1, 1, 0] for args in original_ports)
    archive_calls = [args[0] for args in original_ports]
    assert archive_calls == ["sys.lpk", "chr.lpk", "pic.lpk", "bgm.lpk", "se.lpk", "voice.lpk", "data.lpk"]
    for lib, use, key, ref in catalog_dynamic(catalog):
        role = key["role"]
        details = {}
        if use == 83807:
            entries = {v["asset_key"] for v in portraits["asset_identities"]}
            assert len(entries) == 32
            available = {row[0] for row in lib.execute(
                "SELECT asset_key FROM asset_alias WHERE source='OTA' AND asset_key LIKE 'ota:sys.lpk:th%'"
            )}
            assert entries & available == {"ota:sys.lpk:th_x.elg"}
            details = {
                "context": "visible_dialogue_history_widget",
                "request_kind": "voice_prefix_index_to_thumbnail", "provider": "履历头像原证.json",
                "source_hook": location(events["main", "PE_VA", 0x43BEE4]),
                "request_conditions": ["history_row_has_voice_name", "original_mode_minus_one_lookup_nonnegative"],
                "positive_alias_count": 56, "unique_media": 32, "catalog_bound": sorted(entries & available),
                "catalog_needs_new_bindings": sorted(entries - available), "no_request_cases": portraits["negative_paths"],
                "evidence": ["portrait_runner"],
            }
        elif use == 83683:
            details = choose_bgm(events["gallery", "SOB_CODE", 122540], events["gallery", "SOB_CODE", 114252],
                                 events["gallery", "SOB_CODE", 114276], lib)
        elif use in STATIC_SOUND:
            details = assert_sound_frame(use, events, key, STATIC_SOUND[use])
            if key["scene"] == "func_lib":
                assert all(("func_lib", STATIC_SOUND[use][1]) not in nodes for nodes in source_graph.values())
                details["explicit_shared_entry_count"] = len(source_graph)
                details["known_explicit_path"] = False
        elif role == "system.registered_archive":
            name = ref["name"].lower()
            assert name in archive_calls
            details = {
                "context": "cold_initialization_archive_registry", "request_kind": "source_container_registration",
                "source_hook": location(events["navel04", "SOB_CODE", 1388]),
                "archive_name": name, "loop_ordinal": archive_calls.index(name), "source_arguments": [-1, 1, 1],
                "parent": ["main@1128", "gameinit@1528", "navel04@1388", "gameinit@1556"],
                "evidence": ["startup"],
            }
        elif role == "system.selected_restore_tob_load":
            offset = int(key["site"].split(":")[1])
            h793 = events["main", "SOB_CODE", offset]
            assert h793["operation"] == "ota.system.H793"
            details = {
                "context": "ordinary_selected_restore" if offset == 656 else "gallery_selected_restore",
                "request_kind": "restore_source_script_by_player_state", "source_hook": location(h793),
                "selector": "stored_scene_name_and_message_index",
                "positive": "合法读取从本场消息恢复表选择正文、选择或首位",
                "negative": "空快照走 MAIN@3512，或无可恢复原位则原恢复失败",
                "evidence": ["state_lifecycle", "story_returns"],
            }
        elif role == "system.os_font_provider":
            details = {"context": "installed_font_and_config", "request_kind": "host_font_substitution",
                       "binding": "os_font_service_with_runtime_family", "evidence": ["native_assets"]}
        elif role == "system.optional_archive_overlay":
            details = {"context": "installed_optional_patch_overlay", "request_kind": "optional_source_container",
                       "name_template": "PATCH%d.LPK", "binding": "name_resolved_by_original_discovery",
                       "negative": "无匹配归档时，此入口未提供补充成员", "evidence": ["native_assets"]}
        elif role in {"system.read_history_load", "system.runtime_state_file",
                      "system.global_state_read", "system.global_state_write"}:
            details = {
                "context": "host_user_state", "request_kind": "runtime_state_file",
                "file_or_selector": ref["name"], "binding": "player_state_not_media_entity",
                "evidence": ["state_lifecycle", "application_lifecycle"],
            }
            if use == 83797:
                details["source_hook"] = location(events["gameinit", "SOB_CODE", 1576])
                details["state_phase"] = "H34_register_file_name_then_H36_read_at_1612"
            if use == 83829:
                details["source_hook"] = location(events["main", "SOB_CODE", 64])
                details["state_phase"] = "save_original_global_domain_under_registered_name"
        elif role == "system.logo_optional_audio":
            details = {
                "context": "optional_custom_logo_voice", "request_kind": "optional_configured_voice_load",
                "source_hook": location(events["logo", "SOB_CODE", 796]),
                "when": ["H9(3,4) permits original row enumeration", "matched _LOGO row with configured external name"],
                "negative": "输入设置允许但找不到合适项，仍可用同一 LAG 画面",
                "follows": {"play_site": 1668, "slot": 6}, "binding": "external_name_requires_actual_config",
                "evidence": ["startup"],
            }
        elif role == "system.script_archive":
            details = {"context": "original_bootstrap", "request_kind": "source_container_bootstrap",
                       "archive_name": "SCRIPT.LPK", "source_hook": location(events["main", "SOB_CODE", 1128]),
                       "evidence": ["startup", "story_returns"]}
        else:
            raise AssertionError((use, role))
        yield {**key, **details}


def build():
    receipt_path = SCENES / "复核.json"
    assert digest(receipt_path.read_bytes()) == FROZEN_SHA256
    catalog = CATALOG
    receipt = read(receipt_path)
    assert digest(catalog.read_bytes()) == receipt["asset_catalog"]["sha256"]
    docs = dict(current_docs(receipt))
    events = events_by_site(docs)
    paths = {
        "r05": receipt_path,
        "baseline_pending": PRIOR / "原边界待证.jsonl",
        "asset_catalog": catalog,
        "parent_roots": SYSTEM_GUIDE / "r05/parent-candidates-r05.json",
        "service_guide": SYSTEM_GUIDE / "r06/service-index-delta-r06.json",
        "gallery_focus": SYSTEM_GUIDE / "r06/gallery-focus/gallery-focus-r06b.json",
        "gallery_original": SEM / "ota-3220-gallery/original-gallery-routes-r01.json",
        "startup": SEM / "ota-3236-original-startup/evidence.json",
        "state_lifecycle": SEM / "ota-3238-state-lifecycle/r01/HANDOFF.md",
        "application_lifecycle": SEM / "ota-3243-application-lifecycle/HANDOFF.md",
        "story_returns": SEM / "ota-3246-story-returns/r02/HANDOFF.md",
        "original_bgm": SEM / "ota-3217-audio/original-bgm-switch-r01.json",
        "system_sound": SEM / "ota-3242-system-sound/HANDOFF.md",
        "native_assets": Path("X:/E盘暂存/codex借用/临时/five-source-used-assets-20261122/OTA/work/system/native_assets.py"),
        "portrait_runner": HERE / "履历媒体.py",
        "portrait_script_archive": INSTALL / "SCRIPT.LPK",
        "portrait_image_archive": INSTALL / "SYS.LPK",
        "builder": HERE / "整理待证.py",
    }
    assert digest(paths["baseline_pending"].read_bytes()) == read(PRIOR / "复核.json")["pending_sha256"]
    graph = graph_boundaries(paths["parent_roots"])
    gallery = read(paths["gallery_focus"])
    states = list(source_classification(paths["baseline_pending"], graph, events, gallery))
    portraits = backlog()
    dynamic = list(resolve_dynamic(catalog, events, graph[1], portraits, read(paths["startup"])))
    assert len(dynamic) == 31
    counts = Counter(item["state"] for item in states)
    assert counts == {"resolved_original_optional_navigation": 12, "optional_service_path_open": 138,
                      "no_known_explicit_ingress": 15, "asset_owner_open": 6}
    outputs = {
        "原位置差量.jsonl": bytes_lines(states), "动态用点差量.jsonl": bytes_lines(dynamic),
        "履历头像原证.json": bytes_json(portraits),
    }
    yield from outputs.items()
    yield "复核.json", bytes_json({
        "version": "ota-context-r06", "baseline": "ota-source-r05", "asset_catalog_version": "r03",
        "source_site_states": counts,
        "active_module_upper_bound_counts": dict(Counter(
            item["scene"] for item in states if item.get("structural_from_module_entry")
        )),
        "dynamic_providers": dict(Counter(item["request_kind"] for item in dynamic)),
        "input_pins": {k: pin(p) for k, p in paths.items()},
        "output_hashes": {k: digest(v) for k, v in outputs.items()},
    })


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    options = cli.parse_args()
    if options.write and (HERE / "复核.json").exists():
        cli.error("版本已固定")
    for name, material in build():
        path = HERE / name
        if options.write:
            path.write_bytes(material)
        elif not path.exists() or path.read_bytes() != material:
            raise SystemExit(f"差异 {path}")
    print("OTA original context delta verified")


if __name__ == "__main__":
    main()
