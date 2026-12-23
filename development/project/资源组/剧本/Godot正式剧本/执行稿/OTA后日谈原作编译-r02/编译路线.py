"""Make the OTA final-episode input graph from the fixed original-coordinate handoff."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.with_name("OTA后日谈原作编译-r01")
sys.path.insert(0, str(PREVIOUS))
from 编译交接 import (  # noqa: E402
    DATA, EXECUTION, INSTALL, PINS, RUNTIME, SOURCE, WORKSPACE,
    asset_refs, encoded, event_opcode, family, index_steps, jsonl, pin, read,
    source_identity,
)

SOURCE_PROOF = "5df0f0abaacf4b8ad12593f9f3cd4ddfb071c93fd62ab4e1aa5d811cb7b68ab9"
SUPPORT_MODULES = ("main", "extra", "func_lib", "eyecatch", "saveload", "sr")
R01 = {
    "固定回执.json": "f9fcc51cc6935afc134180161d37ec382ab991ebe77fbe73f342bfaeafca1a01",
    "原任务边.json": "1881e72336fc1d02ff1ffebdc7682604a9c7a80731147288aa740719141e28cb",
    "复核原任务边.py": "d46dd156086fb0115bb22b31abf415733861ce151ed854b12c551cdd7cf36daa",
    "编译交接.py": "fcfff63b708b141ee7d651b92ceb509dd17b16cd011798d8c18fcd5c6d34cc56",
}
R01_REVIEW = WORKSPACE / "工程记录/2026-11-28_对于OTA后日谈原作编译r01与现装消费的独立差审.md"
PROJECT = HERE.parents[4]
FORMAL = HERE.parents[1]
RESOURCE = PROJECT / "资源组/游戏资源库/五源定稿候选/r05"
ORIGINAL = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
SERVICE_PROOFS = (
    ORIGINAL / "ota-3220-gallery/HANDOFF-original-r01.md",
    ORIGINAL / "ota-3220-gallery/presentation-r03/HANDOFF.md",
    ORIGINAL / "ota-3238-state-lifecycle/r01/HANDOFF.md",
)
SCOPE = {
    "final_episode": "24_",
    "reuse_check": "21_",
}
ACTIONS = {
    "dialogue_wait": {12: ("write", "message_index"), 16: ("wait", "dialogue_input")},
    "choice": {13: ("register", "choice_input"), 14: ("prepare", "choice_input"),
               17: ("wait", "choice_input")},
    "voice_candidate": {24: ("prepare", "dialogue_voice_slot_6")},
    "message_window": {113: ("operate_and_wait", "message_layers"), 114: ("write", "message_layers")},
    "clock_wait": {20: ("wait", "original_clock")},
    "background_task": {
        56: ("wait", "page_descriptor_plus_150"), 57: ("cancel", "page_descriptor_plus_150"),
        63: ("cancel", "page_attachment"), 64: ("wait", "page_attachment"),
    },
    "foreground_row": {
        81: ("register", "selected_character_row"), 85: ("wait", "front_character_row"),
        86: ("cancel", "front_character_row"),
    },
    "display_task": {
        91: ("wait", "display_host"), 92: ("settle", "display_host"),
        93: ("register", "display_host"), 94: ("register", "display_host"),
        95: ("register", "display_host"), 96: ("register", "display_host"),
        97: ("register", "display_host"), 99: ("prepare_register", "display_host"),
        100: ("prepare_register", "display_host"), 101: ("prepare_register", "display_host"),
        102: ("prepare_register", "display_host"), 104: ("prepare_register", "display_host"),
        105: ("register", "display_host"), 106: ("register", "display_host"),
        107: ("register", "selected_shake_target"), 108: ("register", "selected_shake_target"),
        109: ("settle", "selected_shake_target"), 110: ("cancel", "selected_shake_target"),
        111: ("operate_and_wait", "display_host"),
    },
    "bgm_manager": {115: ("request", "bgm_manager"), 116: ("wait", "bgm_manager")},
    "se_slot": {118: ("request", "se_slot"), 119: ("request", "se_slot"),
                120: ("request", "se_slot"), 121: ("cancel", "se_slot"), 124: ("wait", "se_slot")},
    "independent_voice": {125: ("request", "independent_voice_slot")},
}
SIDE_CONTRACT = {
    "character_flags": {"bank": "G0", "new_route_score": 286, "choice_word": 285},
    "score_gate": {"site": "24_4e@21272", "takes_at_or_above": 7, "high": "24_5a@204", "low_via": "24_4e@21381"},
    "ending": {"branch": "24_5b@10308", "service": "24_5b@10467", "service_id": "ota-story-credits",
               "unseen_music_site": "24_5b@10408", "seen_flag": 26, "staff_music_mode": 0,
               "post_service_stop": "24_5b@10673", "high_return": "24_5b@10698",
               "low_return": "24_5c@10925", "ordinary_parent": "main@3492",
               "verified_return_receipts": ["natural", "allowed_first_escape", "native_missing_resource_return"]},
    "resume": {"ordinary_main_site": "main@656", "gallery_main_site": "main@2472",
               "empty_main_site": "main@3512", "disk_selection": "SAVELOAD:H42",
               "disk_load": "MAIN:H44", "one_shot_memory": "MAIN:H51"},
}


def actual_stamp(path):
    if path.is_relative_to(WORKSPACE):
        return pin(path)
    from hashlib import file_digest
    with path.open("rb") as file:
        return {"path": path.as_posix(), "sha256": file_digest(file, "sha256").hexdigest()}


def expected(path, hash_value):
    stamp = actual_stamp(path)
    if stamp["sha256"] != hash_value:
        raise ValueError(f"固定输入指纹不符 {path}")
    return stamp


def get_position(scene, offset):
    return f"{scene}@{offset}"


def target(ref):
    return ref["position"]


def edge_for(event, escape):
    nxt = event["next"]
    if control := nxt.get("control"):
        taken = target(control["if_taken"])
        not_taken = control.get("if_not_taken")
        return {"kind": "test", "predicate": control["predicate"], "invert": control["invert_gate"],
                "taken": taken, "not_taken": target(not_taken) if not_taken else None,
                "source_rule": control["native_rule"]}
    if tail := nxt.get("physical_tail"):
        routes = tail.get("reachable_root_contexts", [])
        return {"kind": "return" if routes else "unreachable_terminal", "routes": routes}
    lexical = nxt.get("lexical")
    if not lexical:
        raise ValueError(f"缺原位置后继 {source_identity(event)}")
    following = get_position(event["scene"], lexical["offset"])
    if service := nxt.get("reviewed_return"):
        name = service["family"]
        names = {
            "眼幕": ("eyecatch_mode_2", "same_parent_cleanup"),
            "停剧情共享语音": ("stop_shared_voice_slot_6", "submitted"),
            "剧情职员表": ("ota-story-credits", "original_service_return"),
        }
        service_id, wait = names[name]
        row = {"kind": "service", "service": service_id, "completion": wait,
               "next": following, "original_return": service}
        if name == "剧情职员表":
            assert get_position(event["scene"], event["site"]["offset"]) == SIDE_CONTRACT["ending"]["service"]
            row["accepted_outcomes"] = SIDE_CONTRACT["ending"]["verified_return_receipts"]
            row["writes_on_accepted_return"] = {"bank": "G0", "index": 26, "value": 1}
        return row
    if event_opcode(event) == 17:
        assert escape and escape["wait_offset"] == event["site"]["offset"]
        return {"kind": "choice", "next": following, "menu_id": escape["id"], "cancel": "hold"}
    return {"kind": "next", "next": following}


def payloads(event):
    operands = event.get("parameters")
    if not operands or event_opcode(event) not in (13, 18):
        return operands
    return [{key: value for key, value in param.items() if key != "decoded"} for param in operands]


def text_reference(event, lines, native_prompts):
    values = event.get("body_refs", ())
    if values:
        base = {"source_refs": values}
        refs = []
        for ref in values:
            if step := lines.get(ref.get("index")):
                supplied = step["line_ref"]
                assert (supplied.get("seq"), supplied.get("lineno")) == (ref.get("seq"), ref.get("lineno"))
                refs.append(step["id"])
        if refs:
            base["installed_anchors"] = refs
        if event_opcode(event) == 18:
            base["kind"] = "title"
        return base
    if event.get("choice_anchor", {}).get("role") == "prompt":
        raw = event["chinese"]["source_ref"]
        opts = [p["id"] for p in native_prompts if p.get("trigger", {}).get("menu_site", {}).get("offset") is not None]
        return {"kind": "choice_prompt", "source_ref": raw, "installed_native_prompts": opts,
                "original_wait": event["choice_anchor"]["original_wait"]}
    return None


def convert_scene(doc, installed, prefix):
    name = doc["scene"]
    menu = doc["control"]["choice"]
    direct, appendices, lines, _ = index_steps(installed, name)
    work = []
    for event in doc["events"]:
        original = source_identity(event)
        if original["coordinate"] != "TOB_FILE" or not original["record_sha256"]:
            raise ValueError(f"非固定 TOB 原位置 {original}")
        coordinate, offset = original["coordinate"], original["offset"]
        opcode = event_opcode(event)
        group = family(event, name) or "text_or_physical_boundary"
        action, owner = ACTIONS.get(group, {}).get(opcode, ("apply_original_rule", group))
        edges = edge_for(event, menu)
        row = {"position": get_position(name, offset), "original": original,
               "family": group, "phase": action, "owner": owner, "edge": edges}
        if gate := event.get("condition"):
            row["raw_condition"] = gate
        if args := payloads(event):
            row["operands"] = args
        if reference := text_reference(event, lines, installed.get("native_prompts", ())):
            row["manuscript"] = reference
        if rule := event.get("rule"):
            row["rule"] = rule
        if performance := event.get("performance"):
            row["original_performance"] = performance
        if resources := asset_refs(event, {}, {}):
            row["resources"] = resources
        if direct[(coordinate, offset)] or appendices[(coordinate, offset)]:
            row["installed_locations"] = {"default": direct[(coordinate, offset)], "appendix": appendices[(coordinate, offset)]}
        if limits := event.get("verification_limits"):
            row["verification_limits"] = limits
        work.append(row)
    assert len({r["position"] for r in work}) == len(work)
    return {
        "scope": prefix, "scene": name, "entry": work[0]["position"], "menu": menu,
        "original_sha256": doc["original_scene"]["source_sha256"],
        "existing_scene_entry": installed["entry"], "text_source": installed["text_source"],
        "original_rules": doc["rules"], "events": work,
    }


def scopes(only=None):
    proof = read(SOURCE / "复核.json", SOURCE_PROOF)
    source_index = jsonl(SOURCE / "逐场索引.jsonl", proof["indexes"]["逐场索引.jsonl"])
    manifest = read(EXECUTION / "manifest.json")
    assert manifest["scene_tree_sha256"] == PINS["tree"]
    install = {r["scene"]: r for r in manifest["scenes"] if r["source"] == "OTA"}
    graph = {}
    stamps = {}
    for scope_name, prefix in (only or SCOPE).items():
        scenes = {}
        for row in source_index:
            name = row["scene"]
            if not name.startswith(prefix) or row["kind"] != "TOB":
                continue
            doc = read(SOURCE / row["machine"], row["machine_sha256"])
            assert doc["canonical_catalog"]["sha256"] == PINS["r05"]
            live = read(EXECUTION / install[name]["file"], install[name]["sha256"])
            assert (doc["source"], doc["scene"]) == (live["source"], live["scene"]) == ("OTA", name)
            scenes[name] = convert_scene(doc, live, scope_name)
            stamps[name] = {"source": row["machine_sha256"], "install": install[name]["sha256"],
                            "reader": row["reader_sha256"], "install_file": install[name]["file"]}
        graph[scope_name] = scenes
    return graph, stamps


def entry_for(scene):
    entries = read(FORMAL / "流程图/入口.json")["entries"]
    return next(row for row in entries if row["id"].endswith(f":OTA:{scene}"))


def make_asset_records(scenes):
    assets = {}
    for name, scene in scenes.items():
        doc = read(SOURCE / f"各场/{name}.json")
        for row in scene["events"]:
            for ref in row.get("resources", ()):
                r05 = ref["r05"]
                identity = r05["canonical_id"]
                if identity is None:
                    assert r05["status"] == "source_program_reference", (name, ref)
                    continue
                record = doc["canonical_assets"][identity]
                if identity in assets:
                    assert assets[identity] == record
                    continue
                for part in record["parts"].values():
                    assert (RESOURCE / part["relative_path"]).is_file()
                assets[identity] = record
    return assets


def output(path, payload, verify):
    content = encoded(payload)
    if verify:
        if path.read_bytes() != content:
            raise ValueError(f"固定件不一致 {path}")
    else:
        with path.open("xb") as file:
            file.write(content)
    return pin(path)


def dependencies(stamps):
    assert len(stamps) == 29
    prior = [expected(PREVIOUS / f, digest) for f, digest in R01.items()]
    prior.append(expected(R01_REVIEW, "6ff69844fd7d5009e8c048a3b986d2dfcef6f195bd5dd8ac9db2b0953b543e9a"))
    r05_manifest = read(RESOURCE / "verification.json")
    assert r05_manifest["catalog_sha256"] == PINS["r05"]
    r05_catalog = expected(RESOURCE / "catalog.sqlite3", PINS["r05"])
    pck = expected(INSTALL / "Wingless.pck", PINS["pck"])
    text_relative = next((DATA / "text").rglob("scene_ota.jsonl"))
    files = [
        SOURCE / "复核.json", SOURCE / "逐场索引.jsonl",
        FORMAL / "流程图/入口.json", RESOURCE / "verification.json",
        FORMAL / "正文对位/OTA选择补齐.jsonl",
        EXECUTION / "manifest.json", text_relative,
        DATA / "流程图/原位菜单-r02.jsonl", DATA / "presentation-services.json",
        DATA / "presentation-media-index-visual-v2.json", DATA / "presentation-visual-chapter01-v2.json",
        DATA / "presentation-audio-chapter01.json", RUNTIME / "session.gd", RUNTIME / "side_ota.gd",
        RUNTIME / "presentation.gd", RUNTIME / "presentation_stage.gd",
    ]
    scene_proof = read(SOURCE / "复核.json", SOURCE_PROOF)
    rows = jsonl(SOURCE / "逐场索引.jsonl", scene_proof["indexes"]["逐场索引.jsonl"])
    modules = [expected(SOURCE / r["machine"], r["machine_sha256"])
               for r in rows if r["scene"] in SUPPORT_MODULES]
    assert len(modules) == len(SUPPORT_MODULES)
    installed_media = read(DATA / "presentation-media-index-visual-v2.json")
    shards = [actual_stamp(DATA / r["file"]) for r in installed_media["scenes"]
              if r["source"] == "OTA" and r["scene"] in stamps]
    assert len(shards) == len(stamps)
    return {"asset_catalog": r05_catalog, "pck": pck, "r01": prior, "scene_pins": stamps,
            "runtime_and_source_files": [actual_stamp(p) for p in files],
            "installed_media_shards": shards, "supporting_original_service_modules": modules,
            "supporting_original_service_evidence": [actual_stamp(p) for p in SERVICE_PROOFS]}


def model_inputs():
    graph, stamps = scopes()
    main = graph["final_episode"]
    assert (len(main), len(graph["reuse_check"])) == (20, 9)
    root = {"entry": entry_for("24_1a"), "source_cursor": main["24_1a"]["entry"],
            "ordinary_root": "24_1a", "require_parent": "main@3020",
            "test_initial_g0": {"10": 1, "26": 0, "267": 0, "285": 0, "286": 0}}
    assert root["entry"]["condition"]["menu_gate"]["g0"] == 10
    catalog = {"root": RESOURCE.relative_to(WORKSPACE).as_posix(), "sha256": PINS["r05"]}
    return {"schema": "ota-coordinate-route-input/2", "source": "OTA", "root": root,
            "source_control": SIDE_CONTRACT, "scenes": main, "asset_catalog": catalog,
            "assets_r05": make_asset_records(main)}, graph, stamps


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    bundle, graph, stamps = model_inputs()
    from 复核路线 import verify_paths
    report = verify_paths(bundle, graph)
    stamp = dependencies(stamps)
    primary = output(HERE / "路线原位输入.json", bundle, args.verify)
    traces = output(HERE / "遍历复核.json", report, args.verify)
    stamp.update({"version": "ota-native-route-r02", "outputs": [primary, traces],
                  "verifiers": [pin(HERE / "编译路线.py"), pin(HERE / "复核路线.py")]})
    output(HERE / "固定回执.json", stamp, args.verify)
    print(json.dumps({"main_scenes": len(bundle["scenes"]), "reports": report["total"],
                      "fixed": pin(HERE / "固定回执.json")["sha256"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
