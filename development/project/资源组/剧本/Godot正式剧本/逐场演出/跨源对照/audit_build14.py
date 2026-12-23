"""FIVE-SEM-20261128/COVERAGE · Reproduce the installed build-14 scene audit."""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import gzip
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import sqlite3
import sys


HERE = Path(__file__).resolve().parent
ROOT = next(parent for parent in HERE.parents if (parent / "Galgame.md").is_file())
SCRIPT = HERE.parents[1]
LIBRARY = SCRIPT.parents[1] / "游戏资源库"
ORIGINAL = ROOT / "工具/五源素材索引/asset-index.sqlite3"
HANDOFF = ROOT / "子代理工作区/ISSUE-20261011-02/unified-semantics-20261114"
BUILD = ROOT / "临时/Godot-r07-program-release-hotfix-r04"
INSTALL = ROOT / "成品/我们没有翅膀_Godot试玩"
LEDGERS = ROOT.drive + "/E盘暂存/codex借用/临时/unified-semantics-20261114"
TREE = "33e1cf6fdb00ec4828614aa635315916ecc76a43721e04d3a7936a723786f355"
MANIFEST = "7471d9d09bde0336a5f4d36472a1c8caad5728f05de3de4a237e951b1fd98f69"
PCK = "7c230abf775ad7b652e043877b4985ff7b4add51d6d04bdfc578180a3041ff0f"
AXIS = {"OT": "SOB_CODE", "OTA": "TOB_FILE", "OTR": "TOB_FILE", "OTV": "PSV_BYTE", "NP": "BCS_CODE"}
CONTROL = {"branch", "dispatch", "return", "jump", "call", "choice", "end", "blocked"}
CUES = ("presentation-visual-chapter01.json", "presentation-audio-chapter01.json")


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    opener = gzip.open if path.suffix == ".gz" else Path.open
    with opener(path, "rt", encoding="utf-8-sig") as stream:
        yield from map(json.loads, stream)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def pinned(path, expected):
    value = digest(path)
    if value != expected:
        raise ValueError(f"SHA-256 mismatch {path}: {value} != {expected}")
    return value


def key(row):
    return row["source"], row["scene"]


def location(source, site, default=None):
    """Return a coordinate and integer only when the original schema supplies one."""
    if isinstance(site, dict):
        if "source_address" in site:
            return AXIS[source], site["source_address"]
        if source == "NP" and "CODE" in site and site.get("coordinate") not in {"FILE", "BP_FILE"}:
            return "BCS_CODE", site["CODE"]
        if "offset" in site:
            axis = site.get("coordinate", default or AXIS[source])
            return {"CODE": "BCS_CODE", "PSV_CP932_BYTE": "PSV_BYTE"}.get(axis, axis), site["offset"]
        if "start" in site:
            # G05 start is TOB FILE, PSV CP932 byte or NP BCS CODE. BP steps carry FILE.
            native = site.get("site")
            if source == "NP" and isinstance(native, dict) and native.get("coordinate") in {"FILE", "BP_FILE"}:
                return "BP_FILE", site["start"]
            return AXIS[source], site["start"]
    if isinstance(site, int):
        return default or AXIS[source], site
    if isinstance(site, str) and source in {"OTA", "OTR"}:
        simple = re.fullmatch(r"(?:tob:|[^:@]+@)(\d+)", site, re.I)
        if simple:
            return "TOB_FILE", int(simple[1])
    return None


def step_position(source, step):
    original = step.get("origin", {})
    if original.get("system") in {"legacy_production", "scope"}:
        return None
    return location(source, original.get("site"), original.get("coordinate"))


def commands(path, function, selector):
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(f"func {function}("))
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("func ")), len(lines))
    label = f"\tmatch {selector}:"
    match = next(i for i in range(start, end) if lines[i] == label)
    return {
        alias: i + 1
        for i in range(match + 1, end)
        if re.fullmatch(r'\t\t"[^"]+"(?:, "[^"]+")*:', lines[i])
        for alias in re.findall(r'"([^"]+)"', lines[i])
    }


def original_records(ledgers, formal, summary, paths):
    lock = read(ledgers / "sol-3113-ot-coverage/r02/inputs.lock.json")
    ot_args = HANDOFF / "ot-call-arguments/releases/callargs-r03/calls.jsonl.gz"
    paths["ot_callargs"] = pinned(ot_args, lock["args"]["sha256"])
    for number, row in enumerate(rows(ot_args), 1):
        scene = ("OT", row["module"])
        if scene not in summary:
            continue
        if row["kind"] == "CALL":
            target = row.get("target") or {}
            family = f"CALL:{target.get('module')}+{target.get('codeoffset')}"
        else:
            family = f"CALLNATIVE:H{row['call'].get('native_index')}"
        yield scene, family, ("SOB_CODE", row["pc"]), row["site_id"], "ot_callargs", number, None, None

    ota_root = ledgers / "ota-3226-coverage"
    ota_manifest = read(ota_root / "original-manual-r06a/manifest.json")
    ota_ledger = ota_root / "original-manual-r06/原TOB用点.jsonl.gz"
    ota_expr = ota_root / "original-manual-r06a/独立式.json"
    paths["ota_records"] = pinned(ota_ledger, ota_manifest["retained"][-1]["sha256"])
    paths["ota_expressions"] = pinned(ota_expr, ota_manifest["artifacts"][-1]["sha256"])
    for number, row in enumerate(rows(ota_ledger), 1):
        scene = "OTA", row["scene"]
        yield scene, f"op{row['op']}", ("TOB_FILE", row["offset"]), row["site"], "ota_records", number, row.get("condition"), None
    for number, row in enumerate(read(ota_expr)["rows"]):
        scene = "OTA", row["scene"]
        yield scene, f"expr:{row['family']}", ("TOB_FILE", row["start"]), row["site"], "ota_expressions", number, None, None

    native = formal / "原作演出/OTV和OTR和NP"
    paths["g05_original_index"] = digest(native / "逐场索引.jsonl")
    for meta in rows(native / "逐场索引.jsonl"):
        path = native / meta["path"]
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != meta["sha256"]:
            raise ValueError(f"G05 original scene changed: {path}")
        original = json.loads(raw)["original"]
        if len(original) != meta["native_records"]:
            raise ValueError(f"G05 original record count changed: {path}")
        for number, row in enumerate(original):
            scene = key(meta)
            position = location(scene[0], {"start": row["start"], "site": row["site"]})
            yield (scene, row["command"], position, row["site"], f"g05:{meta['path']}", number,
                   row.get("condition") or row.get("control"), row.get("line_ref"))


def register_runtime_step(source, step, track, data, hooks, where):
    step_id, kind = step["id"], step["kind"]
    command = step.get("command", kind)
    resolver = step.get("resolver")
    position = step_position(source, step)
    row = {"id": step_id, "track": track, "command": command}
    if resolver:
        row["resolver"] = resolver
    if position is not None:
        row["position"] = position
    if track in {"old_track", "suppressed_old_track"}:
        row["fallback_domain"] = step.get("fallback_domain")
        row["product_asset"] = (step.get("media") or {}).get("product_asset")
    if kind == "action" and command in where:
        row["direct_handler"] = where[command]
    if track == "suppressed_old_track":
        row["dispatch"] = "session_skip"
    elif track == "native_inventory":
        row["dispatch"] = "needs_explicit_host_hook"
    elif track == "source_candidate":
        row["dispatch"] = "source_only"
    elif kind == "action":
        if command in where:
            row["dispatch"] = "action_handler"
            row["handler"] = where[command]
        else:
            row["dispatch"] = "unsupported_action_without_host_override"
        if command == "ot.chapter01_visual":
            row["operation"] = step["args"]["op"]
        if command == "audio.ot_source_bgm":
            row["operation"] = step["args"]["operation"]
        if step.get("when"):
            row["when"] = step["when"]
            row["predicate"] = "native_dispatch_or_validated_condition_required"
        if step.get("args", {}).get("source_gate") is not None:
            row["source_gate"] = step["args"]["source_gate"]
    elif kind in CONTROL:
        row["dispatch"] = (
            "explicit_stop" if kind == "blocked" else
            "named_host_hook" if resolver in hooks else
            "host_resolution_required" if kind in {"branch", "dispatch", "return"} else
            "session_control"
        )
        if resolver in hooks:
            row["handler"] = hooks[resolver]
        if step.get("target"):
            row["target"] = step["target"]
        if step.get("reason"):
            row["reason"] = step["reason"]
    else:
        row["dispatch"] = "session_" + kind
    origin = step.get("origin")
    if origin and track != "old_track":
        row["origin"] = origin
    data["steps"][step_id][track] = row
    if track == "body_line" and isinstance(origin.get("site"), dict):
        site = origin["site"]
        if "legacy_scene_id" in site and "seq" in site:
            data["body_ref"][site["legacy_scene_id"], site["seq"]] = row
    if position is not None:
        data["by_position"][position].append(row)
    mediations = [step.get("media"), step.get("voice")]
    args = step.get("args", {})
    mediations.extend(args.get("resources", []))
    for name, value in args.items():
        if name == "asset_key" or name.endswith("_asset_key"):
            mediations.append({"asset_key": value})
    for entry in mediations:
        if not isinstance(entry, dict):
            continue
        use_id = entry.get("use_id")
        asset_key = entry.get("asset_key")
        if (use_id is not None or asset_key) and entry.get("source", source) == source:
            association = {**row, "reference_asset_key": asset_key}
            if use_id is not None:
                data["by_use"][use_id].append(association)
            elif position is not None and asset_key:
                data["by_asset_position"][position, asset_key].append(association)


def unique(rs):
    return list({(r["track"], r["id"]): r for r in rs}.values())


def counting(store, subject, state, family=None):
    store[subject][state] += 1
    if family is not None:
        store["families"][subject][family][state] += 1


def joined_state(joins):
    tracks = {row["track"] for row in joins}
    if tracks & {"source_overlay", "source_track"}:
        return "source_track_same_position"
    if "specialized_service" in tracks:
        return "bounded_service_link"
    if "film_contract" in tracks:
        return "film_contract_link"
    if "body_line" in tracks:
        return "manuscript_projection"
    if "native_inventory" in tracks:
        return "native_inventory_only"
    if "source_candidate" in tracks:
        return "candidate_only"
    return "no_source_track_match"


def released_evidence(runtime, paths):
    active = runtime.parent / "build-14-fast"
    receipt = read(active / "private.json")
    if receipt["pck_sha256"] != PCK or not receipt["cleanup_ok"] or receipt["returncode"] != 0:
        raise ValueError("Run receipt does not identify a clean build-14 run")
    result = read(active / "result.json")
    if result["status"] != "passed" or not all(check["ok"] for check in result["checks"]):
        raise ValueError("Build-14 run receipt did not pass")
    paths["build14_fast_receipt"] = digest(active / "private.json")
    paths["build14_fast_result"] = digest(active / "result.json")
    observed = defaultdict(lambda: defaultdict(list))
    for i, item in enumerate(result["source_bgm_requests"]):
        observed["OT", item["scene"]][item["step"]].append({"pointer": f"/source_bgm_requests/{i}", "scope": "BGM command request"})
    for step, item in result["ot_feedback_samples"].items():
        loc = item["reference"]
        screenshot = {"line-91": "hotfix-school-month.png", "line-935": "hotfix-kazuma-asuka.png"}[step]
        paths[screenshot] = digest(active / screenshot)
        observed[key(loc)][step].append({"pointer": f"/ot_feedback_samples/{step}", "scope": "rendered line state",
                                        "expected_track": item["expected_track"], "screenshot": screenshot})
    opening = result["op1_during"]["reference"]
    observed[key(opening)][opening["step"]].append({"pointer": "/op1_during", "scope": "OP1 displayed before right release"})
    observed["OT", "s01_01a.sob"]["line-13"].append({"pointer": "/opening_source_bgm", "scope": "fresh/re-entry/old-save first line and BGM"})
    return observed


def service_links(formal, source_dir, details, paths):
    path = formal / "presentation-services.json"
    paths["presentation_services"] = digest(path)
    for service, value in read(path)["services"].items():
        programs = [value] if "source" in value else value.values()
        for program in programs:
            scene = key(program)
            if scene not in details:
                continue
            store = details[scene]
            # Bind only explicitly named original points. A program-level match
            # does not attest to each resource or to all service instructions.
            sites = []
            for index, action in enumerate(program.get("steps", [])):
                if isinstance(action.get("site"), int):
                    sites.append((f"steps/{index}", action["site"], action.get("asset_key")))
                for kind in ("background", "bgm"):
                    if isinstance(action.get(kind + "_site"), int):
                        sites.append((f"steps/{index}/{kind}", action[kind + "_site"], action.get(kind + "_asset_key")))
            for section in ("background", "bgm"):
                action = program.get(section, {})
                if isinstance(action, dict) and isinstance(action.get("site"), int):
                    sites.append((section, action["site"], action.get("asset_key")))
            if isinstance(program.get("wait_site"), int):
                sites.append(("wait_site", program["wait_site"], None))
            for anchor, offset, asset in sites:
                position = AXIS[scene[0]], offset
                row = {"id": f"{service}/{anchor}", "track": "specialized_service", "command": service,
                       "position": position, "dispatch": "bounded_service_program",
                       "handler": "presentation.gd:_play_service"}
                store["by_position"][position].append(row)
                if asset:
                    store["by_asset_position"][position, asset].append(row)

    # The PSV donor's exact allowlist is in the runtime rather than the JSON.
    donor = ("OTV", "S01_14J2")
    donor_lines = (source_dir / "presentation.gd").read_text(encoding="utf-8-sig").split(
        "func _play_donor_tail(", 1)[1].split("func _fade_sound(", 1)[0]
    store = details[donor]
    for step_id in re.findall(r'"(native-\d+)"', donor_lines):
        row = store["steps"][step_id]["native_inventory"]
        specialized = {**row, "track": "specialized_service", "dispatch": "bounded_donor_handler",
                       "handler": "presentation.gd:_play_donor_tail"}
        store["by_position"][row["position"]].append(specialized)
        for associations in store["by_use"].values():
            associations.extend({**specialized, "reference_asset_key": old["reference_asset_key"]}
                                for old in associations[:] if old["id"] == step_id)


def prepare(requested):
    manifest = read(SCRIPT / "执行稿/r07/manifest.json")
    formal = INSTALL / "formal_data"
    tree = formal / "执行稿/r07"
    tree_records = sorted(manifest["scenes"], key=lambda row: row["file"])
    tree_bytes = "".join(f"{row['file']}\t{row['sha256']}\n" for row in tree_records).encode()
    if manifest["scene_tree_sha256"] != TREE or sha256(tree_bytes).hexdigest() != TREE:
        raise ValueError("The installed execution manifest differs from frozen r07")
    runtime = BUILD / "build-14"
    paths = {
        "installed_pck": pinned(INSTALL / "Wingless.pck", PCK),
        "installed_exe": pinned(INSTALL / "Wingless.exe", read(BUILD / "build-14-fast/private.json")["exe_sha256"]),
        "execution_manifest": pinned(tree / "manifest.json", MANIFEST),
        "execution_coverage": digest(SCRIPT / "执行稿/r07/coverage.json"),
    }
    pinned(SCRIPT / "执行稿/r07/manifest.json", MANIFEST)
    where, hooks = {}, {}
    source_dir = runtime / "project/formal"
    frozen_sources = {row["File"].replace("\\", "/"): row["SHA256"] for row in read(runtime / "formal-source-sha256.json")}
    names = ("presentation", "player", "presentation_stage", "session", "session_cues",
             "controls", "controls_ot", "side_host", "side_ota", "side_misaki", "side_np",
             "chapter01_visual", "presentation_audio_ot")
    for name in names:
        path = source_dir / (name + ".gd")
        paths[name] = pinned(path, frozen_sources[f"formal/{name}.gd"])
        # Index only literal host matches. Runtime-generated and prefix resolvers need a scene probe.
        for i, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            if name in {"controls", "controls_ot", "side_ota", "side_misaki", "side_np"}:
                if re.fullmatch(r'\t\t"[^"]+"(?:, "[^"]+")*:', line):
                    for resolver in re.findall(r'"((?:ot|ota|otv|otr|np)\.[^"]+)"', line):
                        hooks[resolver] = f"{name}.gd:{i}"
    for filename, function, selector in [("presentation.gd", "_execute", "command"),
                                         ("player.gd", "_play_action", 'action.get("command")')]:
        where.update({command: f"{filename}:{line}" for command, line in
                      commands(source_dir / filename, function, selector).items()})

    def scene_data():
        return {k: defaultdict(list) for k in ("by_position", "by_asset_position", "by_use")} | {
            "steps": defaultdict(dict), "fallback": Counter(), "counts": Counter(), "body_ref": {},
        }

    selected = {key(row): row for row in rows(LIBRARY / "收录范围/场景.jsonl") if row["status"] == "selected"}
    coverage = {key(row): row for row in read(SCRIPT / "执行稿/r07/coverage.json")["scenes"]}
    paths["scope_scene"] = digest(LIBRARY / "收录范围/场景.jsonl")
    paths["scope_site"] = digest(LIBRARY / "收录范围/用点.jsonl")
    installed = {key(row): row for row in manifest["scenes"]}
    if set(selected) != set(installed) or set(coverage) != set(installed):
        raise ValueError("Scope, frozen r07 and installed r07 contain different scene keys")
    output = {}
    details = {}
    patches = defaultdict(list)
    approved = {item["target"]: item["new_sha256"] for item in read(BUILD / "hotfix-overlay.json")}
    for leaf in CUES:
        path = formal / leaf
        paths[leaf] = pinned(path, approved[f"formal_data/{leaf}"])
        overlay = read(path)
        if overlay["scene_tree_sha256"] != TREE or overlay["schema"] != "wingless-cue-overlay/1":
            raise ValueError(f"Wrong overlay revision: {path}")
        for row in overlay["scenes"]:
            if row["scene_sha256"] != installed[key(row)]["sha256"]:
                raise ValueError(f"Overlay scene hash does not match: {key(row)}")
            patches[key(row)].append(row)
    for scene, record in sorted(installed.items()):
        store = scene_data()
        data = (tree / record["file"]).read_bytes()
        if sha256(data).hexdigest() != record["sha256"]:
            raise ValueError(f"Installed scene differs from r07: {scene}")
        script = json.loads(data)
        scene_ids = {step["id"] for step in script["steps"]}
        omitted = {step for patch in patches[scene] for step in patch["suppress"]}
        for ordinal, step in enumerate(script["steps"]):
            if step["kind"] == "line":
                track = "body_line"
            elif step["id"] in omitted:
                if step.get("priority") != "production_fallback":
                    raise ValueError(f"Trying to suppress a native action: {scene} {step['id']}")
                track = "suppressed_old_track"
            elif step.get("origin", {}).get("system") == "legacy_production":
                track = "old_track"
            else:
                track = "source_track"
            store["counts"][f"{track}:{step['kind']}"] += 1
            if track in {"old_track", "suppressed_old_track"}:
                if step["kind"] in {"action", "parallel"}:
                    store["fallback"][f"{track}:{step.get('command', step['kind'])}"] += 1
                if scene != requested and step["kind"] not in CONTROL:
                    continue
            # Keep only lines with a position or exact media except in a scene detail query.
            if track == "body_line" and scene != requested and scene[0] in {"OT", "OTA"} and not (
                    step_position(scene[0], step) is not None or (step.get("voice") or {}).get("use_id") is not None):
                continue
            register_runtime_step(scene[0], step, track, store, hooks, where)
            if scene == requested:
                store["steps"][step["id"]][track]["r07_ordinal"] = ordinal
        for patch in patches[scene]:
            if not set(patch["suppress"]).issubset(scene_ids):
                raise ValueError(f"Overlay suppression not found: {scene}")
            for slot in patch["before"]:
                if slot["anchor"] not in scene_ids:
                    raise ValueError(f"Overlay anchor not found: {scene} {slot['anchor']}")
                for action in slot["actions"]:
                    store["counts"]["source_overlay:action"] += 1
                    register_runtime_step(scene[0], action, "source_overlay", store, hooks, where)
                    store["steps"][action["id"]]["source_overlay"]["anchor"] = slot["anchor"]
        for inventory in ("native_controls", "native_prompts", "native_menus", "native_lines"):
            store["counts"][inventory] += len(script[inventory])
            for row in script[inventory]:
                if inventory == "native_controls":
                    register_runtime_step(scene[0], row["step"], "native_inventory", store, hooks, where)
        output[scene] = {
            "source": scene[0], "scene": scene[1], "class": coverage[scene]["scene_class"],
            "role": selected[scene]["role"], "use_policy": selected[scene]["use_policy"],
            "execution_sha256": record["sha256"],
            "execution": dict(store["counts"]), "legacy_actions": dict(store["fallback"]),
            "unplaced_events": dict(Counter(entry["reason"] for entry in coverage[scene]["unplaced_events"])),
            "commands": Counter(), "media": Counter(), "media_catalog": Counter(),
            "families": {"commands": defaultdict(Counter), "media": defaultdict(Counter)},
            "verification": "open",
        }
        details[scene] = store

    additions = [
        ("候选_OT", SCRIPT / "原作演出/OT和OTA/OT-锚定动作.jsonl"),
        ("候选_OTA", SCRIPT / "原作演出/OT和OTA/OTA-锚定动作.jsonl"),
        ("候选_G05", SCRIPT / "原作演出/OTV和OTR和NP/演出动作候选锚.jsonl"),
        ("原指令_G05", SCRIPT / "原作演出/OTV和OTR和NP/宿主指令.jsonl"),
    ]
    for label, path in additions:
        paths[label] = digest(path)
        for row in rows(path):
            if key(row) in details:
                step = row["step"]
                if step["id"] not in details[key(row)]["steps"] or row.get("status") == "candidate":
                    register_runtime_step(row["source"], step, "source_candidate", details[key(row)], hooks, where)

    films = formal / "影片合同-r01.json"
    paths["film_contract"] = digest(films)
    for name, row in read(films)["entries"].items():
        at = row["trigger"]
        scene = key(at)
        if scene in details:
            media = row.get("media") or {}
            event = {"id": name, "kind": "dispatch", "command": "movie_contract", "media": media,
                     "resolver": row.get("matched_resolver"), "origin": {"system": "film_contract",
                     "site": at["site"], "coordinate": at["coordinate"]}}
            register_runtime_step(scene[0], event, "film_contract", details[scene], hooks, where)

    service_links(formal, source_dir, details, paths)
    observed = released_evidence(runtime, paths)
    for scene, matches in observed.items():
        output[scene]["build14_observed"] = {step: cases for step, cases in sorted(matches.items())}
    return output, details, observed, paths, formal


def media_catalog(formal, paths):
    path = formal / "media-resources.json"
    paths["media_catalog"] = digest(path)
    use_states = defaultdict(set)
    for row in read(path)["assets"]:
        ref = row["reference"]
        index = ref.get("source"), ref.get("scene"), ref.get("use_id"), ref.get("asset_key")
        if index[2] is not None and index[0]:
            use_states[index].add((row["status"], row["reason"]))
    return use_states


def audit(args):
    requested = tuple(args.scene) if args.scene else None
    scene_report, details, observed, paths, formal = prepare(requested)
    if requested and requested not in scene_report:
        raise ValueError(f"Scene outside the selected product scope: {requested}")
    paths["original_asset_index"] = pinned(ORIGINAL, "5534f9f2dee2c6c6edf7a3285f5942d179163eb9edd9086febb127bebd4e593c")
    use_states = media_catalog(formal, paths)
    paths["scope_catalog"] = digest(LIBRARY / "catalog-r02.sqlite3")
    scoped_sites = defaultdict(set)
    with closing(sqlite3.connect((LIBRARY / "catalog-r02.sqlite3").as_uri() + "?mode=ro", uri=True)) as database:
        for use_id, scope in database.execute("select use_id, record_json from scope_use"):
            scoped_sites[key(json.loads(scope))].add(use_id)

    query_results = []
    def query(row):
        position = row["position"]
        if (requested or args.family) and (not requested or key(row) == requested) and (
                not args.family or args.family.casefold() in row["family"].casefold()) and (
                args.offset is None or position is not None and position[1] == args.offset):
            query_results.append(row)

    original_sites = defaultdict(dict)
    for scene, family, position, site, ledger, index, condition, line_ref in original_records(
            args.ledgers, SCRIPT, scene_report, paths):
        if scene not in scene_report:
            raise ValueError(f"Unexpected source scene {scene}")
        local = details[scene]
        joins = list(local["by_position"].get(position, []))
        if line_ref and (line := local["body_ref"].get((line_ref["scene"], line_ref["seq"]))):
            joins.append(line)
        disposition = joined_state(joins)
        if ledger.startswith("g05:") and scene[0] in {"OTV", "NP"}:
            original_sites[scene][json.dumps(site, sort_keys=True)] = position
        counting(scene_report[scene], "commands", disposition, family)
        if requested or args.family:
            query({"source": scene[0], "scene": scene[1], "family": family, "position": position, "site": site,
                   "original_input": ledger, "record_index": index, "condition": condition,
                   "state": disposition, "dispatch_matches": unique(joins),
                   "runtime": {r["id"]: observed[scene][r["id"]] for r in joins if r["id"] in observed[scene]}})

    with closing(sqlite3.connect(ORIGINAL.as_uri() + "?mode=ro", uri=True)) as database:
        for scene, item in scene_report.items():
            source, name = scene
            local = details[scene]
            uses = database.execute(
                "select use_id, site_json, kind, asset_key, status, record_json from asset_use where source=? and scene=? order by use_id",
                scene,
            )
            for use_id, site_json, kind, asset_key, source_status, raw in uses:
                if item["use_policy"] == "site_only" and use_id not in scoped_sites[scene]:
                    continue
                site = json.loads(site_json)
                position = location(source, site) or original_sites[scene].get(json.dumps(site, sort_keys=True))
                joins = [row for row in local["by_use"].get(use_id, []) if row["reference_asset_key"] == asset_key]
                if position and asset_key:
                    joins.extend(local["by_asset_position"].get((position, asset_key), []))
                disposition = joined_state(joins)
                catalog = use_states.get((source, name, use_id, asset_key), set())
                status = "+".join(sorted({label for label, _ in catalog})) if catalog else "no_exact_catalog_row"
                item["media_catalog"][status] += 1
                counting(item, "media", disposition, kind)
                if requested or args.family:
                    record = json.loads(raw)
                    query({"source": source, "scene": name, "family": f"media:{kind}", "position": position, "site": site,
                           "use_id": use_id, "asset_key": asset_key, "role": record.get("role"),
                           "condition": record.get("condition"), "original_status": source_status,
                           "catalog": sorted(catalog), "state": disposition, "dispatch_matches": unique(joins),
                           "runtime": {r["id"]: observed[scene][r["id"]] for r in joins if r["id"] in observed[scene]}})

    totals = {source: {"scenes": Counter(), "execution": Counter(), "commands": Counter(), "media": Counter(),
                       "media_catalog": Counter(), "legacy_actions": Counter(), "unplaced_events": Counter(),
                       "family_commands": defaultdict(Counter), "media_by_kind": defaultdict(Counter)}
              for source in AXIS}
    for scene, row in scene_report.items():
        total = totals[scene[0]]
        total["scenes"][row["class"]] += 1
        for field in ("execution", "commands", "media", "media_catalog", "legacy_actions", "unplaced_events"):
            total[field].update(row[field])
        for family, counts in row["families"]["commands"].items():
            total["family_commands"][family].update(counts)
        for kind, counts in row["families"]["media"].items():
            total["media_by_kind"][kind].update(counts)
        # Keep the per-scene file small. Precise family/position joins are reproducible on request.
        del row["families"]
    result = {"artifact": "build14-coverage-r01", "pck_sha256": PCK, "tree_sha256": TREE,
              "inputs_sha256": paths, "totals": totals}
    if requested or args.family:
        if requested:
            result["scene"] = scene_report[requested]
            result["track"] = [row for item in details[requested]["steps"].values() for row in item.values()
                               if row["track"] not in {"body_line", "native_inventory", "source_candidate"} or
                               row["id"] in observed[requested]]
            if args.offset is not None:
                result["track"] = [row for row in result["track"] if row.get("position", (None, None))[1] == args.offset]
        result["records"] = query_results
    return result, scene_report


def encode(value, pretty=False):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2 if pretty else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledgers", type=Path, default=Path(LEDGERS))
    parser.add_argument("--scene", nargs=2, metavar=("SOURCE", "EXACT_SCENE"))
    parser.add_argument("--offset", type=lambda raw: int(raw, 0), help="Filter by an exact original offset with --scene")
    parser.add_argument("--family", help="Case-insensitive substring of an original family, e.g. CALLNATIVE:H625")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    if (args.scene or args.family) and (args.write or args.verify):
        parser.error("--scene/--family print detail and cannot be combined with --write/--verify")
    if args.offset is not None and not args.scene:
        parser.error("--offset requires --scene")
    result, scenes = audit(args)
    payloads = {"摘要-r01.json": encode(result, pretty=True) + "\n",
                "逐场-r01.jsonl": "".join(encode(scene) + "\n" for scene in scenes.values())}
    if args.write:
        for name, body in payloads.items():
            (HERE / name).write_bytes(body.encode("utf-8"))
    elif args.verify:
        for name, body in payloads.items():
            if (HERE / name).read_bytes() != body.encode("utf-8"):
                raise ValueError(f"Audit output differs: {name}")
        print(f"verified {len(scenes)} scenes on {PCK}")
    else:
        print(encode(result, pretty=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
