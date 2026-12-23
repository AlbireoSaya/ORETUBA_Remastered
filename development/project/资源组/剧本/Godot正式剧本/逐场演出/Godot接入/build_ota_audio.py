"""Project unconditional original OTA BGM requests into r07 dialogue gaps."""

import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from build_ot_audio import BOUNDARIES, FORMAL, MANIFEST_SHA, OLD_BGM, WORKSPACE, dump, read_pinned


def line_pc(step, source_lines):
    if step["kind"] == "line":
        origin = step["origin"].get("site", {})
        row = source_lines.get((origin.get("seq"), origin.get("lineno")))
        if row and row.get("original_literal_prefix_matches") is True and row["kind"] in ("dialogue", "narration"):
            return row.get("source_address")
    else:
        site = step["origin"].get("site", {})
        if isinstance(site, dict) and site.get("coordinate") == "TOB_FILE":
            return site.get("offset")
    return None


def lookup_usepoints(path):
    usepoints = defaultdict(dict)
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True) as db:
        rows = db.execute("""SELECT u.use_id, u.scene, u.site_json, u.asset_key, u.record_json, a.raw_sha256
                              FROM asset_use u JOIN asset a ON a.source=u.source AND a.asset_key=u.asset_key
                             WHERE u.source='OTA' AND u.kind='audio' AND u.asset_key LIKE 'ota:bgm.lpk:%'""")
        for use_id, scene, site_json, key, record_json, digest in rows:
            record = json.loads(record_json)
            if record.get("opcode") != 115 or not digest or not key.endswith(".ogg"):
                continue
            role = {"intro": "intro", "loop_body": "loop", "single": "intro"}.get(record.get("subslot"))
            if role is None:
                continue
            site = json.loads(site_json)
            pc = record["file_pc"]
            if site != f"tob:{pc}":
                raise ValueError(f"Invalid original BGM use site {scene}:{use_id}")
            if role in usepoints[scene, pc]:
                raise ValueError(f"Duplicate original BGM part {scene}@{pc}:{role}")
            usepoints[scene, pc][role] = {
                "original_use": {"source": "OTA", "scene": scene, "asset_key": key, "use_id": use_id, "site": site},
                "path": f"res://media/{digest[:2]}/{digest}.ogg", "sha256": digest,
                "selector": record["selector"], "mode": record["mode"], "milliseconds": record["milliseconds"],
            }
    return usepoints


def original_parameters(event, raw, digest):
    pc = event["site"]["offset"]
    record = event["original"]
    opcode = record["op"]
    if (record["source_sha256"] != digest or raw[pc:pc + 3] != bytes([0x5B, 0x20, opcode])
            or sha256(raw[pc:record["end"]]).hexdigest() != record["record_sha256"]):
        raise ValueError(f"Original TOB bytes differ {event['scene']}@{pc}")
    if event["condition"].get("kind") != "always":
        return None
    params = []
    for parameter in event["parameters"]:
        if parameter["kind"] == "empty":
            params.append(0)
        elif parameter["kind"] == "integer" and parameter["tag"] == 1:
            params.append(parameter["signed"])
        else:
            return None
    return params


def build_action(event, raw, digest, usepoints):
    pc = event["site"]["offset"]
    opcode = event["original"]["op"]
    params = original_parameters(event, raw, digest)
    if opcode == 116:
        return "native_wait_requires_distinct_ota_input_cancel_and_clear", None, {}
    if params is None or len(params) != 3:
        return "conditional_or_nonliteral_music_request", None, {}
    track, milliseconds, mode = params
    if not 0 <= track or not 0 <= milliseconds <= 3000 or mode not in (0, 1):
        return "unproved_music_parameter_tuple", None, {}
    bindings = usepoints.get((event["scene"], pc), {})
    args = {"operation": "play" if track else "stop", "track": track, "fade_ms": milliseconds,
            "loop_enabled": bool(mode), "restart_same": False, "next_tob_pc": event["original"]["end"]}
    manifest = {}
    if track:
        if "intro" not in bindings or any((v["selector"], v["milliseconds"], v["mode"]) != tuple(params)
                                           for v in bindings.values()):
            return "uncorroborated_original_music_segments", None, {}
        args["loop"] = ""
        for role, binding in bindings.items():
            key = binding["original_use"]["asset_key"]
            args[role] = binding["path"]
            args[role + "_asset_key"] = key
            args[role + "_use_id"] = binding["original_use"]["use_id"]
            manifest[key] = {item: binding[item] for item in ("original_use", "path", "sha256")}
    elif bindings:
        raise ValueError(f"Stop music has an original asset mapping {event['scene']}@{pc}")
    action = {"id": f"original-ota-bgm-{pc}", "kind": "action", "command": "audio.ota_source_bgm", "args": args,
              "wait": "none", "origin": {"system": "OTA", "locator": event["scene"], "source_sha256": digest,
                                         "site": {"coordinate": "TOB_FILE", "offset": pc, "opcode": opcode}}}
    return "", action, manifest


def scan_scene(doc, source, raw, usepoints):
    # Source positions refer to the dialogue start within the same TOB. Only
    # verified text or existing original control steps can bound an interval.
    events = {e["site"]["offset"]: e for e in source["events"]}
    keys = sorted(events)
    source_lines = {(row["seq"], row["lineno"]): row for e in events.values() for row in e.get("body_refs", [])}
    same_scene_entries = set()
    for event in events.values():
        control = event["next"].get("control", {})
        target = control.get("if_taken", {}) if isinstance(control, dict) else {}
        if isinstance(target, dict):
            name, separator, location = str(target.get("position", "")).rpartition("@")
            if separator and name == source["scene"] and location.isdecimal():
                same_scene_entries.add(int(location))
    music = {pc for pc, e in events.items() if e["operation"] in ("ota.op.115", "ota.op.116")}
    source_sha = sha256(raw).hexdigest()
    initial = source["scene"] == "11_1a" and keys[0] == 96
    projected, gaps, before, assets, suppress = set(), {}, defaultdict(list), {}, []
    anchor_positions = {step["id"]: pc for step in doc["steps"] if step["kind"] == "line"
                        and (pc := line_pc(step, source_lines)) is not None}

    def skip(pc, reason):
        gaps[pc] = {"source": "OTA", "scene": source["scene"], "site": events[pc]["site"],
                    "reason": reason, "opcode": events[pc]["original"]["op"]}

    left = keys[0] if initial else None
    prior = None
    old_start = 0
    for index, step in enumerate(doc["steps"]):
        if step["kind"] not in BOUNDARIES:
            continue
        right = line_pc(step, source_lines)
        bounds = [left, right]
        if all(pc in events for pc in bounds) and left < right and (prior is not None or initial):
            segment = keys[bisect_left(keys, left):bisect_left(keys, right)]
            pc_list = [pc for pc in segment if pc in music]
            candidates = {}
            if pc_list and step["kind"] == "line":
                for pc in pc_list:
                    error, action, media = build_action(events[pc], raw, source_sha, usepoints)
                    if error:
                        skip(pc, error)
                    else:
                        candidates[pc] = action, media
                interior = [events[pc] for pc in segment if pc != left]
                straight = (not any(e["next"].get("control") or e["operation"] in
                                    {"ota.op.4", "ota.op.8", "ota.op.9", "ota.op.13", "ota.op.14",
                                     "ota.op.15", "ota.op.17", "ota.literal", "ota.terminator"}
                                    for e in interior)
                            and not any(left < pc <= right for pc in same_scene_entries)
                            and (prior is None or events[left]["operation"] == "ota.literal"))
                if straight and not any(events[pc]["original"]["op"] == 116 for pc in pc_list):
                    for pc, (action, media) in candidates.items():
                        target = next((candidate for candidate in doc["steps"][old_start:index]
                                       if candidate["kind"] == "action" and line_pc(candidate, source_lines) is not None
                                       and line_pc(candidate, source_lines) > pc), step)
                        before[target["id"]].append(action)
                        assets.update(media)
                        projected.add(pc)
                    if len(candidates) == len(pc_list):
                        suppress.extend(old["id"] for old in doc["steps"][old_start:index]
                                        if old.get("priority") == "production_fallback"
                                        and old.get("command") in OLD_BGM
                                        and old["origin"].get("system") == "legacy_production")
                else:
                    for pc in candidates:
                        skip(pc, "no_straight_native_path_between_existing_line_attachments")
        old_start = index + 1
        left = right if step["kind"] == "line" else None
        prior = step
    for pc in music - projected - gaps.keys():
        original_parameters(events[pc], raw, source_sha)
        skip(pc, "native_wait_requires_distinct_ota_input_cancel_and_clear" if events[pc]["original"]["op"] == 116
             else "no_certified_dialogue_attachment_or_native_tail")
    if projected & gaps.keys() or projected | gaps.keys() != music:
        raise ValueError(f"Original OTA music accounting differs {source['scene']}")
    return ({"source": "OTA", "scene": source["scene"], "suppress": suppress, "anchor_positions": anchor_positions,
             "before": [{"anchor": id_, "actions": actions} for id_, actions in before.items()]},
            [gaps[pc] for pc in sorted(gaps)], assets)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Select a fresh output directory")
    ota = FORMAL / "逐场演出/OTA"
    scripts = WORKSPACE / "工程/我们没有翅膀 After Story/语料/原文"
    manifest_file = FORMAL / "执行稿/r07/manifest.json"
    manifest = read_pinned(manifest_file, MANIFEST_SHA)
    r07 = {r["scene"]: r for r in manifest["scenes"] if r["source"] == "OTA"}
    lines = [json.loads(line) for line in (ota / "逐场索引.jsonl").read_bytes().splitlines()]
    assets = lookup_usepoints(WORKSPACE / "工具/五源素材索引/asset-index.sqlite3")
    patches, gaps, audio = [], [], {}
    tob_scenes = {path.stem.casefold(): path for path in scripts.glob("*.tob")}
    audited = set()
    for row in lines:
        scene = row["scene"]
        if scene not in r07 or scene.casefold() not in tob_scenes:
            continue
        entry = r07[scene]
        source = read_pinned(ota / row["machine"], row["sha256"])
        original = tob_scenes[scene.casefold()].read_bytes()
        doc = read_pinned(manifest_file.parent / entry["file"], entry["sha256"])
        if source["scene"] != scene or doc["scene"] != scene or source["scope"]["use_policy"] != "scene_uses":
            raise ValueError(f"Scope violation {scene}")
        patch, remainder, media = scan_scene(doc, source, original, assets)
        audited.add(scene.casefold())
        gaps.extend(remainder)
        if patch["before"]:
            patches.append({**patch, "scene_sha256": entry["sha256"]})
            audio.update(media)
    if audited != tob_scenes.keys():
        raise ValueError(f"Original OTA TOB coverage differs: {sorted(tob_scenes.keys() - audited)}")
    args.out.mkdir(parents=True)
    overlay = args.out / "presentation-original-bgm-ota.json"
    dump(overlay, {"schema": "wingless-cue-overlay/1", "scene_tree_sha256": manifest["scene_tree_sha256"],
                   "scenes": patches})
    dump(args.out / "media.json", dict(sorted(audio.items())))
    with (args.out / "unprojected-ota.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
        for row in gaps:
            stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    counts = Counter(a["args"]["operation"] for patch in patches for slot in patch["before"] for a in slot["actions"])
    summary = {"original_tob_scenes": len(audited), "scenes": len(patches), "selected": dict(counts),
               "unprojected": dict(Counter(r["reason"] for r in gaps)),
               "legacy_suppressed": sum(len(p["suppress"]) for p in patches), "assets": len(audio),
               "sha256": sha256(overlay.read_bytes()).hexdigest()}
    dump(args.out / "verification-ota.json", summary)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
