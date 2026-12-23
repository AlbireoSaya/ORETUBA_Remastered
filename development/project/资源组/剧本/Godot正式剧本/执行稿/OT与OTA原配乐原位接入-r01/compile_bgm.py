"""Compile source-site music requests and audit their presence in fixed Godot candidates."""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "Galgame.md").is_file())
FORMAL = HERE.parents[1]
OT = FORMAL / "逐场演出/OT"
OTA = FORMAL / "逐场演出/OTA/ota-reading-r07"
PROJECTION = FORMAL / "逐场演出/Godot接入"
LIB = FORMAL.parents[1] / "游戏资源库/五源定稿候选/r05"
CANDIDATE = ROOT / "临时/Godot-build16-五源r05-整批候选-r01"
RELEASE = CANDIDATE / "windows-portable-r03/formal_data"
STAGED = CANDIDATE / "assembly/data-portable-dedup-r01/formal_data"
SOURCE = CANDIDATE / "formal_data"
STUDY = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
MANIFEST = RELEASE / "执行稿/r07/manifest.json"
GATES = STUDY / "network-20261121/ot-story-bgm-restore-guards-r01.json"
OT_R05 = OT / "全篇-r05"
SHARD_INDEX = "presentation-media-index-visual-v2.json"
PARTS = ("intro", "loop")
PINNED = {
    PROJECTION / "r03/presentation-original-bgm-ot.json": "391da17d75f84889803c9048f2d3b2f80e951312a6aaaa3f4d76cb58f6d7695b",
    PROJECTION / "r03/unprojected-ot.jsonl": "15d69752f9a8c329e1e742e0e511ef36bbe1b8093415c0fa691e426e6b22e30b",
    PROJECTION / "r03/retained-ot-legacy.json": "ca744126cc905a1bcacd4082d468df82709a63d2de156f419fd5762f728e9d06",
    PROJECTION / "r03/media.json": "cc237e1115289734184b7bb4a2cb9d6d79ccef077bceB15480c2e4230c619fb0".lower(),
    PROJECTION / "ota-r02/presentation-original-bgm-ota.json": "8164e831740cad8c504a663b220c254c579bb3f9fdb656d703e10358e52a509e",
    PROJECTION / "ota-r02/unprojected-ota.jsonl": "70830f99c8dba94a3ab747652cb0aee9ba112c1944c79e3d062f40f3fc05e843",
    PROJECTION / "ota-r02/media.json": "d32fae6ddab97484a517bf9990de82aaa3c5b7b406d2c3e1a44b75dd5ac2b833",
    RELEASE / "presentation-audio-chapter01.json": "0ff30ff3d8c24c862605594da38701c24c01388ea73a464b0741f7d99841002e",
    RELEASE / "ota-source-11_1a-11_1b.json": "90ff0ea8f387756ebc5b9adf0f2d02e2cf5dcb0c71656526e9a54e71d8145e8f",
    STAGED / "presentation-media-aliases-r01.json": "ea6c3df72bf03e854e8a301c118d39ea70356c8c8e9d055c10ed1f0d04beb73c",
    LIB / "catalog.sqlite3": "42ff4111be163ff405ac681f357e6800e953048e90f96c2c33812961622aaf93",
    MANIFEST: "7471d9d09bde0336a5f4d36472a1c8caad5728f05de3de4a237e951b1fd98f69",
    OT_R05 / "场景索引.jsonl": "d013ce21175e831a8e9982bc543dcbab13daF99a2e9f025a8bc0f78e6fd32fc4".lower(),
    GATES: "e0311e85b40f2a55ce01faf11a34f79a7550f80a44e8599f5072ed8b1de5c56b",
}


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def hash_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def pinned(path):
    if path in PINNED:
        check(hash_file(path) == PINNED[path], f"Fixed evidence changed: {path}")
    return path.read_bytes()


def read(path):
    return json.loads(pinned(path))


def lines(path):
    return [json.loads(raw) for raw in pinned(path).splitlines()]


def route_key(source, scene, pc):
    return f"{source}:{scene}:{'SOB_CODE' if source == 'OT' else 'TOB_FILE'}:{pc}"


def index_patches(path, expected_tree):
    result = {}
    holds = {}
    root = read(path)
    check(root["scene_tree_sha256"] == expected_tree, f"Source patch tree mismatch: {path}")
    for sc in root["scenes"]:
        key = sc["source"], sc["scene"]
        holds[key] = sc["suppress"]
        for slot in sc["before"]:
            for action in slot["actions"]:
                pc = action["origin"]["site"]["offset"]
                site = (*key, pc)
                check(site not in result, site)
                result[site] = {"anchor": slot["anchor"], "scene_sha256": sc["scene_sha256"], "action": action}
    return result, holds


def candidate_owners(tree):
    owned, ot_suppress = index_patches(RELEASE / "presentation-audio-chapter01.json", tree)
    rows = {key: {"subsystem": "OT existing chapter BGM", "owner_action": v["action"]["id"],
                 "anchor": v["anchor"]} for key, v in owned.items()}
    ota_set = read(RELEASE / "ota-source-11_1a-11_1b.json")
    ota_fallbacks = {}
    source_rows = {}
    for scene in ota_set["scene_order"]:
        ss = scene["scene"]
        ota_fallbacks["OTA", ss] = scene["installed_fallbacks"]
        for r in scene["sequence"]:
            if r["family"] != "bgm_manager":
                continue
            site = "OTA", ss, r["site"]["offset"]
            rows[site] = {"subsystem": "OTA existing chapter source cursor",
                          "owner_action": f"ota:{ss}:{r['site']['offset']}",
                          "record_sha256": r["site"]["record_sha256"]}
            source_rows[site] = r
    return rows, owned, source_rows, ot_suppress, ota_fallbacks


def library_rows(wanted):
    uri = (LIB / "catalog.sqlite3").resolve().as_uri() + "?mode=ro&immutable=1"
    check(hash_file(LIB / "catalog.sqlite3") == PINNED[LIB / "catalog.sqlite3"], "r05 catalog changed")
    sql = """SELECT c.use_id,c.source,c.scene,c.pc,c.site_json,c.asset_key,c.role,c.canonical_id,
                    c.original_ref_json,c.original_status,c.selection_status,c.scope_status,
                    m.relative_path,m.byte_sha256,m.bytes,a.raw_sha256
               FROM asset_call c
               JOIN asset_alias a ON c.source=a.source AND c.asset_key=a.asset_key
               LEFT JOIN asset_part p ON c.canonical_id=p.canonical_id AND p.part='main'
               LEFT JOIN media_object m ON p.object_id=m.object_id
              WHERE c.source IN ('OT','OTA') AND (c.role LIKE 'bgm%' OR c.asset_key LIKE '%bgm.lpk%')"""
    result = defaultdict(dict)
    with closing(sqlite3.connect(uri, uri=True)) as c:
        c.row_factory = sqlite3.Row
        for r in c.execute(sql):
            row = dict(r)
            row["raw"] = json.loads(row.pop("original_ref_json"))
            row["site"] = json.loads(row.pop("site_json"))
            if row["source"] == "OTA":
                role = {"intro": "intro", "single": "intro", "loop_body": "loop"}.get(row["raw"].get("subslot"))
                if row["raw"].get("opcode") != 115 or not role:
                    continue
            else:
                role = {"bgm_intro": "intro", "bgm_single": "intro", "bgm_loop": "loop"}.get(row["role"])
                if not role or row["raw"].get("call") != "FUNC_LIB+128512":
                    continue
            key = row["source"], row["scene"], row["pc"]
            if key not in wanted:
                continue
            check(role not in result[key], (key, role, "duplicate source music role"))
            result[key][role] = row
    return result


def original_ot(names):
    index = {r["scene"]: r for r in lines(OT_R05 / "场景索引.jsonl")}
    base = read(OT / "版本-r01.json")["fingerprints"]
    guards = defaultdict(dict)
    for r in read(GATES)["requests"]:
        guards[r["scene"]][r["request"]] = r
    rows, scene_info = {}, {}
    for name in sorted(names):
        source = OT / "各场" / (Path(name).stem + ".json")
        check(hash_file(source) == base[source.relative_to(OT).as_posix()], source)
        src = read(source)
        flags = guards[name]
        prefixes = [g for g in flags.values() if g["body"] == "request_and_scene_tail"]
        director = OT_R05 / index[name]["director"]
        scene_info[name] = {"source_file": str(source.relative_to(ROOT)), "director": str(director.relative_to(ROOT)),
                            "source_sha256": src["source_sha256"], "raw_call_table_sha256": hash_file(source)}
        for r in src["calls"]:
            helper = r["function"]
            if helper not in ("FUNC_LIB+128512", "FUNC_LIB+129748"):
                continue
            pc = r["pc"]
            signature = {"callee": int(helper.split("+")[1]), "stack_top_first": r["stack_top_first"],
                         "call_return_pc": r["call_return_pc"], "after_cleanup_pc": r["after_cleanup_pc"]}
            if helper.endswith("128512"):
                gate = flags[pc]
                check(r["stack_top_first"] == list(reversed(gate["parameters"])), (name, pc, gate))
                track, fade, loop_flag = gate["parameters"]
                signature.update({"operation": "play" if track else "stop", "track": track, "fade_ms": fade,
                                  "loop_enabled": bool(loop_flag), "mode": loop_flag})
                signature["gate"] = {"flag": 905, "equals": 0, "at": gate["gate"], "skip_to": gate["resume"],
                                     "remembered_number": gate["remembered_number"], "shape": gate["body"]}
            else:
                signature.update({"operation": "wait", "busy_owner": "H659 transition", "skip_on_original_skip": True,
                                  "gate": {"flag": 905, "equals": 0, "at": 129748, "scope": "func_lib.sob",
                                           "skip_to": r["call_return_pc"], "shape": "wait_helper_restore_returns_early"}})
                if owner := next((g for g in prefixes if g["gate"] < pc < g["resume"]), None):
                    signature["enclosing_gate"] = {"at": owner["gate"], "skip_to": owner["resume"]}
            rows["OT", name, pc] = signature
    return rows, scene_info


def original_ota(names):
    rows, scene_info = {}, {}
    for name in sorted(names):
        path = OTA / "各场" / f"{name}.json"
        src = read(path)
        scene_hashes = {r["original"]["source_sha256"] for r in src["events"] if r.get("original", {}).get("source_sha256")}
        check(len(scene_hashes) == 1, (name, scene_hashes))
        scene_info[name] = {"source_file": str(path.relative_to(ROOT)), "director": str(path.with_suffix(".md").relative_to(ROOT)),
                            "source_sha256": next(iter(scene_hashes)), "machine_sha256": hash_file(path)}
        for r in src["events"]:
            op = r["operation"]
            if op not in ("ota.op.115", "ota.op.116"):
                continue
            rr, pc = r["original"], r["site"]["offset"]
            performance = r.get("performance", {})
            params = [v.get("signed") if v.get("kind") == "integer" else 0 if v.get("kind") == "empty" else None
                      for v in r["parameters"]]
            sig = {"opcode": rr["op"], "params": params, "record_sha256": rr["record_sha256"],
                   "lexical_next_pc": rr["end"], "condition": r["condition"], "wire_shape": rr["wire_shape"]}
            if rr["op"] == 115:
                sig.update(operation="play" if params[0] else "stop", track=params[0], fade_ms=params[1],
                           mode=params[2], loop_enabled=bool(params[2]),
                           source_request_order=performance.get("source_request_order", []))
            else:
                sig.update(operation="wait", busy_owner="music manager +0x204",
                           cancellation={"required_setting_and_input": True, "clear_outgoing_if_selected_track": 0,
                                         "retain_task_if_selected_nonzero": True, "wrapper_nonnegative_return": 0,
                                         "wrapper_pump_exit_return": -1})
            rows["OTA", name, pc] = sig
    return rows, scene_info


def old_state(manifest, holds, live_ot, live_ota):
    staged = {}
    base_steps = {}
    for item in manifest["scenes"]:
        key = item["source"], item["scene"]
        if key[0] not in ("OT", "OTA"):
            continue
        path = MANIFEST.parent / item["file"]
        check(hash_file(path) == item["sha256"], path)
        scene = read(path)
        steps = {s["id"]: s for s in scene["steps"]}
        base_steps[key] = steps, item["sha256"]
        bgm = [s for s in steps.values() if s.get("priority") == "production_fallback"
               and s.get("command") in ("audio.bgm_play", "audio.bgm_stop") and s["origin"].get("system") == "legacy_production"]
        for s in bgm:
            id_ = s["id"]
            ota_owned = key in live_ota and any(r.get("id") == id_ for r in live_ota[key] if isinstance(r, dict))
            # The two scoped OTA source-cursor scenes take the existing host branch.
            mode = "existing_native_owner" if id_ in live_ot.get(key, ()) or ota_owned else "retained_default_only"
            if id_ in holds.get(key, ()):
                mode = "existing_native_owner" if key in live_ota else "proved_replace_on_owner_binding"
            staged.setdefault(key, []).append({"step": id_, "mode": mode, "reference": s.get("media"),
                                               "args": s["args"], "command": s["command"]})
    return base_steps, staged


def check_legacy_projection(key, projection, source, parts, old_media):
    action = projection["action"]
    args = action["args"]
    check(action["origin"]["system"] == key[0] and action["origin"]["locator"] == key[1], key)
    check(all(args.get(f) == source[f] for f in ("operation", "track", "fade_ms", "loop_enabled") if f in source), key)
    check(action["wait"] == ("complete" if source["operation"] == "wait" else "none"), key)
    if source["operation"] == "wait":
        check(args["skip_on_original_skip"] == source["skip_on_original_skip"], key)
    if key[0] == "OT":
        check(args["source_gate"] == source["gate"] and args["call_return_pc"] == source["call_return_pc"]
              and args["after_cleanup_pc"] == source["after_cleanup_pc"], key)
    else:
        check(args["next_tob_pc"] == source["lexical_next_pc"] and source["opcode"] == 115, key)
    check(set(parts) == {p for p in PARTS if args.get(p + "_use_id")}, (key, parts))
    for role, asset in parts.items():
        file_key = args[role + "_asset_key"]
        old = old_media[key[0]][file_key]
        check(asset["canonical_id"] and asset["selection_status"] == "selected_original"
              and asset["scope_status"] == "selected" and asset["use_id"] == args[role + "_use_id"]
              and asset["site"] == (key[2] if key[0] == "OT" else f"tob:{key[2]}")
              and asset["asset_key"] == file_key and asset["byte_sha256"] == old["sha256"] == asset["raw_sha256"]
              and args[role] == old["path"], (key, role, asset))
        if key[0] == "OTA":
            raw = asset["raw"]
            check((raw["selector"], raw["milliseconds"], raw["mode"]) == tuple(source["params"]), key)
    if key[0] == "OTA":
        order = [parts[r]["use_id"] for r in ("loop", "intro") if r in parts]
        check(source["source_request_order"] == order, (key, "original B→A vs projection order", order))


def checks_for_installed(key, source, parts, a, r):
    if a:
        expected = a["action"]["args"]
        check(all(expected.get(f) == source[f] for f in ("operation", "track", "fade_ms", "loop_enabled") if f in source), key)
        for role, asset in parts.items():
            check(expected[role] == "res://media/r05/" + asset["relative_path"]
                  and expected[role + "_asset_key"] == asset["asset_key"], key)
    if r:
        check(r["site"]["record_sha256"] == source["record_sha256"], key)
        expected_order = r.get("performance", {}).get("source_request_order", [])
        check(expected_order == source.get("source_request_order", []), key)
        check({v["use_id"] for v in r.get("resources", [])} == {a["use_id"] for a in parts.values()}, key)


def physical_paths(data, aliases, path, old_uris):
    out = {}
    canonical_uri = "res://media/r05/" + path
    physical = data / canonical_uri.removeprefix("res://")
    for uri in sorted(old_uris | {canonical_uri}):
        leaf = data / uri.removeprefix("res://")
        result = {"physical_sha256": hash_file(leaf) if leaf.is_file() else None}
        target = aliases.get(uri)
        if target:
            check(target["source_uri"] == uri, (data, uri))
            dst = data / target["target_uri"].removeprefix("res://")
            result["runtime_alias"] = {"target": target["target_uri"], "target_sha256": target["target_sha256"],
                                       "actual_target_sha256": hash_file(dst) if dst.is_file() else None}
        out[uri] = result
    return physical, out


def audit_candidates(all_assets, use_refs, legacy, data_dirs):
    unique_native = {r["use_id"] for r in use_refs}
    native_paths = {r["use_id"]: r["canonical_uri"] for r in use_refs}
    candidates = {}
    for name, data in data_dirs.items():
        file = data / SHARD_INDEX
        index = read(file)
        aliases = read(data / "presentation-media-aliases-r01.json")["entries"] if (data / "presentation-media-aliases-r01.json").exists() else {}
        saves = read(data / "build16-save-compat.json")["entries"]
        indexed = defaultdict(set)
        fallback_rows = defaultdict(list)
        old_paths = defaultdict(set)
        all_legacy = {(so, sc, p["step"]) for (so, sc), items in legacy.items() for p in items}
        for scene in index["scenes"]:
            if scene["source"] not in ("OT", "OTA"):
                continue
            for item in read(data / scene["file"]):
                ref = item["reference"]
                uid = ref.get("use_id")
                step = ref["source"], ref["scene"], ref["step_id"]
                main = item.get("files", {}).get("main")
                if uid in unique_native and item["status"] == "staged":
                    indexed[uid].add((main, ref.get("step_id", ""), bool(item.get("native_dependency"))))
                if step in all_legacy and main:
                    fallback_rows[step].append(main)
                    old_paths[Path(main).stem].add(main)
        object_states = {}
        for identity, asset in all_assets.items():
            binary = asset["sha256"]
            aliases_for_object = set(asset["old_projection_uris"]) | old_paths.get(binary, set())
            physical, state = physical_paths(data, aliases, asset["relative_path"], aliases_for_object)
            check(all(r["physical_sha256"] in (None, binary) for r in state.values()), (name, identity, state))
            check(all(r["runtime_alias"]["target_sha256"] == r["runtime_alias"]["actual_target_sha256"] == binary
                      for r in state.values() if r.get("runtime_alias")), (name, identity, state))
            old_save_paths = {
                uri: {"path": row["path"], "sha256": row["sha256"],
                      "target_actual_sha256": hash_file(data / row["path"].removeprefix("res://"))
                      if (data / row["path"].removeprefix("res://")).is_file() else None}
                for uri, row in saves.items() if uri in aliases_for_object
            }
            check(all(r["sha256"] == r["target_actual_sha256"] == binary for r in old_save_paths.values()),
                  (name, identity, old_save_paths))
            object_states[identity] = {"canonical_physical": physical.is_file(),
                                       "path_state": state, "old_save_compat": old_save_paths}
        absent_fallbacks = set(all_legacy) - fallback_rows.keys()
        if absent_fallbacks:
            modes = {(so, sc, t["step"]): t["mode"] for (so, sc), old in legacy.items() for t in old}
            check(all(modes[k] == "existing_native_owner" for k in absent_fallbacks),
                  (name, absent_fallbacks, "lost retained fallback"))
        fallback_entities = {}
        for uri in sorted({p for paths in fallback_rows.values() for p in paths}):
            target = aliases.get(uri, {}).get("target_uri", uri)
            candidate = data / target.removeprefix("res://")
            check(candidate.is_file() and hash_file(candidate) == Path(uri).stem, (name, "fallback bytes", uri, target))
            fallback_entities[uri] = {"stored_at": target, "sha256": Path(uri).stem}
        exact_ids = {uid for uid, rows in indexed.items() if any(path == native_paths[uid] for path, _, _ in rows)}
        physically_ready_ids = {r["use_id"] for r in use_refs if object_states[r["canonical_id"]]["canonical_physical"]}
        candidates[name] = {
            "root": str(data.relative_to(ROOT)),
            "media_index_sha256": hash_file(file), "media_scene_count": len(index["scenes"]),
            "exe_sha256": hash_file(data.parent / "Wingless.exe") if (data.parent / "Wingless.exe").is_file() else None,
            "pck_sha256": hash_file(data.parent / "Wingless.pck") if (data.parent / "Wingless.pck").is_file() else None,
            "general_projection_files_present": [f for f in ("presentation-original-bgm-ot.json",
                                                             "presentation-original-bgm-ota.json") if (data / f).exists()],
            "exact_native_refs_in_media_shards": sorted(exact_ids),
            "same_use_different_path_shard_rows": {str(uid): sorted(rows) for uid, rows in indexed.items() if uid not in exact_ids},
            "legacy_fallback_paths": {":".join(k): sorted(set(v)) for k, v in fallback_rows.items()},
            "legacy_fallback_physical_files": fallback_entities,
            "retired_fallbacks_without_live_binding": [":".join(k) for k in sorted(absent_fallbacks)],
            "objects": object_states,
            "counts": {"physical_projected_refs": len(physically_ready_ids), "shard_projected_refs": len(exact_ids),
                       "current_fallback_steps_bound": len(fallback_rows),
                       "fallback_audio_file_count": len(fallback_entities),
                       "canonical_objects_present": sum(x["canonical_physical"] for x in object_states.values())},
        }
    return candidates


def compile_rows():
    manifest = read(MANIFEST)
    tree = manifest["scene_tree_sha256"]
    old, blocked, legacy_gate = {}, {}, {}
    old_media = {}
    for src, sub in (("OT", "r03"), ("OTA", "ota-r02")):
        d = PROJECTION / sub
        p, holds = index_patches(d / f"presentation-original-bgm-{src.lower()}.json", tree)
        old.update(p)
        legacy_gate.update(holds)
        old_media[src] = read(d / "media.json")
        for gap in lines(d / f"unprojected-{src.lower()}.jsonl"):
            blocked[gap["source"], gap["scene"], gap["site"]["offset"]] = gap
    check(not old.keys() & blocked.keys(), "Projected and unprojected origin overlap")

    pinned_live, live_ot, live_ota, live_ot_suppress, live_ota_fallbacks = candidate_owners(tree)
    base_steps, legacy = old_state(manifest, legacy_gate, live_ot_suppress, live_ota_fallbacks)
    retained = read(PROJECTION / "r03/retained-ot-legacy.json")
    check(sum(len(r["steps"]) for r in retained) == 367, retained[:1])
    check(all({x["step"] for x in legacy["OT", r["scene"]]} == set(r["steps"]) for r in retained), "OT legacy track retention changed")
    for data in (SOURCE, STAGED):
        for leaf in ("presentation-audio-chapter01.json", "ota-source-11_1a-11_1b.json"):
            if not (data / leaf).is_file():
                continue
            # A drift here is a different owner version; never infer matching dispatch from file presence.
            check(hash_file(data / leaf) == PINNED[RELEASE / leaf], (data, leaf, "owner change"))

    seen_keys = old.keys() | blocked.keys()
    call_ot, scenes_ot = original_ot({s for src, s, _ in seen_keys if src == "OT"})
    call_ota, scenes_ota = original_ota({s for src, s, _ in seen_keys if src == "OTA"})
    actions = {**call_ot, **call_ota}
    check(actions.keys() == seen_keys, (list(actions.keys() - seen_keys)[:6], list(seen_keys - actions.keys())[:6]))
    lib = library_rows(seen_keys)
    emitted = []
    projected_refs = []
    objects = {}
    gaps = Counter()
    per_scene = defaultdict(Counter)
    mode = Counter()
    for key, origin in sorted(actions.items()):
        src, scene, pc = key
        parts = lib[key]
        owned = pinned_live.get(key)
        projection = old.get(key)
        if projection:
            check(projection["scene_sha256"] == base_steps[src, scene][1]
                  and projection["anchor"] in base_steps[src, scene][0], key)
            check_legacy_projection(key, projection, origin, parts, old_media)
        if owned:
            checks_for_installed(key, origin, parts, live_ot.get(key), live_ota.get(key))
        condition = ("owned_by_current_native_program" if owned else "candidate_at_certified_anchor"
                     if projection else "source_site_only")
        row = {"id": route_key(*key), "source": src, "scene": scene, "coordinate": "SOB_CODE" if src == "OT" else "TOB_FILE",
               "pc": pc, "signature": origin, "schedule_state": condition}
        mode[src, condition] += 1
        per_scene[src, scene][condition] += 1
        if owned:
            row["current_owner"] = owned
        if projection:
            row["prior_projection"] = {f: projection[f] for f in ("anchor", "scene_sha256")}
            row["prior_projection"]["step_id"] = projection["action"]["id"]
            row["prior_projection"]["wait"] = projection["action"]["wait"]
        if gap := blocked.get(key):
            row["prior_projection_gap"] = gap
            gaps[src, gap["reason"], bool(owned)] += 1
        row["resources"] = []
        for role in PARTS:
            if role not in parts:
                continue
            part = parts[role]
            item = {k: part[k] for k in ("use_id", "site", "asset_key", "canonical_id", "original_status", "selection_status", "scope_status")}
            item.update(role=role, producer_role=part["role"],
                        subslot=part["raw"].get("subslot"), physical_playback_arg=part["raw"].get("via", {}).get("playback_argument"))
            if part["relative_path"]:
                uri = "res://media/r05/" + part["relative_path"]
                item["canonical_uri"] = uri
                if projection:
                    projected_refs.append(dict(item))
                obj = objects.setdefault(part["canonical_id"], {"sha256": part["byte_sha256"], "relative_path": part["relative_path"],
                                                                  "bytes": part["bytes"], "old_projection_uris": set()})
                if projection:
                    obj["old_projection_uris"].add(projection["action"]["args"][role])
            row["resources"].append(item)
        emitted.append(row)
    for k, asset in objects.items():
        physical = LIB / asset["relative_path"]
        check(physical.is_file() and hash_file(physical) == asset["sha256"] and physical.stat().st_size == asset["bytes"], k)
        asset["old_projection_uris"] = sorted(asset["old_projection_uris"])

    counts = Counter(r["source"] for r in emitted)
    check(len(old) == 1929 and len(blocked) == 1537 and counts == {"OT": 2430, "OTA": 1036}, (len(old), len(blocked), counts))
    check(len(projected_refs) == len({r["use_id"] for r in projected_refs}) == 2446, len(projected_refs))
    check(pinned_live.keys() <= actions.keys(), (pinned_live.keys() - actions.keys()))
    data_dirs = {"windows-portable-r03": RELEASE, "current_source_data": SOURCE, "dedup_data": STAGED}
    evidence = audit_candidates(objects, projected_refs, legacy, data_dirs)
    return emitted, {
        "schema": "ot-ota-original-music/1",
        "counts": {"original_calls": dict(counts), "prior_projection_actions": len(old),
                   "prior_projection_media_refs": len(projected_refs), "prior_projection_gaps": len(blocked),
                   "library_canonical_objects": len(objects), "runtime_owners": len(pinned_live),
                   "ot_scope_scenes": len(scenes_ot), "ota_scope_scenes": len(scenes_ota)},
        "by_program_admission": {f"{src}/{k}": v for (src, k), v in sorted(mode.items())},
        "gap_reasons": [{"source": s, "reason": r, "current_owner": had, "count": n}
                        for (s, r, had), n in sorted(gaps.items())],
        "pinned": {p.as_posix(): h for p, h in PINNED.items()},
        "original_scene_indices": {"OT": scenes_ot, "OTA": scenes_ota},
        "scene_call_counts": {f"{s}:{scene}": dict(c) for (s, scene), c in sorted(per_scene.items())},
        "library_canonical_objects": objects,
        "legacy_fallback_policies": {f"{s}:{scene}": r for (s, scene), r in sorted(legacy.items())},
        "candidates": evidence,
    }


def project_file_plan(rows, report):
    objects = report["library_canonical_objects"]
    use_map = defaultdict(list)
    for action in rows:
        if action["schedule_state"] != "candidate_at_certified_anchor":
            continue
        for piece in action["resources"]:
            check(piece["canonical_id"] in objects, (action["id"], piece, "missing exact asset"))
            use_map[piece["canonical_id"]].append({"site_id": action["id"], "use_id": piece["use_id"], "role": piece["role"]})
    stages = {}
    for identity, uses in sorted(use_map.items()):
        obj = objects[identity]
        stages[identity] = {"source_library_file": (LIB / obj["relative_path"]).relative_to(ROOT).as_posix(),
                            "target_uri": "res://media/r05/" + obj["relative_path"],
                            "sha256": obj["sha256"], "bytes": obj["bytes"], "use_id_count": len(uses),
                            "availability": {name: c["objects"][identity]["canonical_physical"]
                                             for name, c in report["candidates"].items()}}
    return {"schema": "ot-ota-original-music-file-plan/1", "canonical_objects": stages,
            "requires_projection_admission": True,
            "distinct_use_ids": sum(len(uses) for uses in use_map.values()),
            "source_site_sheet_sha256": report["music_sites_sha256"],
            "declared_media_roles": ["intro", "loop"],
            "candidate_objects_missing": {name: sum(not item["availability"][name] for item in stages.values())
                                           for name in report["candidates"]}}


def write_or_verify(filename, data, verify):
    dest = HERE / filename
    if verify:
        check(dest.read_bytes() == data, f"Output differs: {dest}")
    else:
        with dest.open("xb") as stream:
            stream.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    rows, report = compile_rows()
    items = "".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in rows).encode("utf-8")
    write_or_verify("原位配乐.jsonl", items, args.verify)
    report["music_sites_sha256"] = hashlib.sha256(items).hexdigest()
    write_or_verify("原位配乐回执.json", (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode("utf-8"), args.verify)
    plan = project_file_plan(rows, report)
    write_or_verify("配乐文件装配.json", (json.dumps(plan, ensure_ascii=False, indent=2) + "\n").encode("utf-8"), args.verify)
    print(report["counts"])
    print({"ready_ref_plan": plan["distinct_use_ids"], "objects": len(plan["canonical_objects"]),
           "objects_missing": plan["candidate_objects_missing"]})
    print({name: version["counts"] for name, version in report["candidates"].items()})


if __name__ == "__main__":
    main()

