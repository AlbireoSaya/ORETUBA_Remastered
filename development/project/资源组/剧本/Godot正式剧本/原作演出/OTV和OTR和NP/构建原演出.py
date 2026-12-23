"""构建三源的逐场原记录、正文定位和 Godot 执行导入数据。"""

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from hashlib import file_digest
import json
from pathlib import Path
import sqlite3

from 原生提取 import HERE, PROJECT, SCRIPT, SHARED, WORKSPACE, NP, OTR, OTV, jsonlines, read, sha


LIBRARY = PROJECT / "资源组/游戏资源库"
SCOPE = LIBRARY / "收录范围"
DB = WORKSPACE / "工具/五源素材索引/asset-index.sqlite3"
EXPECTED = {
    SCOPE / "场景.jsonl": "ba5287e1a6e1de957c238128a1ab349c9601f5ba89fe2d7e935458d1b3c8b953",
    SCOPE / "用点.jsonl": "bf4f5d1f7c71d796fbdfe033c22bc369c8e59f03149aae039e7423ded21f6792",
    DB: "5534f9f2dee2c6c6edf7a3285f5942d179163eb9edd9086febb127bebd4e593c",
}
SEAM = SHARED / "otv-20261121/public-content-coverage-r02/seam-contract.json"
SOURCES = ("OTV", "OTR", "NP")
VISIBLE = {"dialogue", "narration"}


def file_sha(file):
    with file.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def short(scene):
    return Path(scene.rsplit(":", 1)[-1]).stem.casefold()


def key(row):
    return row["source"], row["scene"]


def published_use(row):
    detail = json.loads(row["record_json"])
    return {
        "use_id": row["use_id"], "source": row["source"], "scene": row["scene"],
        "site": json.loads(row["site_json"]), "kind": row["kind"], "name": row["name"],
        "asset_key": row["asset_key"], "status": row["status"], "resolved": bool(row["resolved"]),
        "condition": detail.get("condition"),
        "role": detail.get("role"),
        "binding": detail,
    }


def media_uses(db, selection, sites):
    rows = db.execute(
        "SELECT * FROM asset_use WHERE source=? AND scene=? ORDER BY use_id", key(selection)
    )
    if sites is None:
        return [published_use(row) for row in rows]
    permit = defaultdict(list)
    for item in sites:
        if item["admit_assets"]:
            permit[json.dumps(item["site"], sort_keys=True)].append(item.get("asset_keys"))
    output = []
    for row in rows:
        if any(keys is None or row["asset_key"] in keys
               for keys in permit[json.dumps(json.loads(row["site_json"]), sort_keys=True)]):
            output.append(published_use(row))
    return output


def attach_media(records, uses, source):
    by_site = defaultdict(list)
    by_task = defaultdict(list)
    by_expression = defaultdict(list)
    attached = set()
    for use in uses:
        by_site[json.dumps(use["site"], sort_keys=True)].append(use)
        if source == "OTV" and use["binding"].get("task") is not None:
            by_task[use["binding"]["task"]].append(use)
        if source == "OTR" and type(use["binding"].get("instruction_offset")) is int:
            by_expression[use["binding"]["offset"]].append(use)
    for item in records:
        exact = by_site[json.dumps(item["site"], sort_keys=True)]
        if source == "OTV":
            lo, hi = item["line"], item["closing_line"]
            children = [row for row in by_task[item["task"]]
                        if row not in exact and type(row["binding"].get("line")) is int
                        and lo <= row["binding"]["line"] <= hi]
            exact = exact + children
        if source == "OTR" and item["category"] == "standalone_expression":
            members = []
            size = item["expression"]["code_size"]
            for row in by_expression[item["start"]]:
                op = row["binding"]["instruction_offset"]
                if row["site"] == f'{item["site"]}:vm+{op}' and 0 <= op < size:
                    members.append(row)
            exact = exact + members
        item["use_ids"] = [row["use_id"] for row in exact]
        attached.update(item["use_ids"])
    return [row["use_id"] for row in uses if row["use_id"] not in attached]


def origin(source, scene, item):
    return {
        "system": source, "locator": scene,
        "site": {"site": item["site"], "start": item["start"], "end": item["end"]},
    }


def action_wait(source, item):
    # These waits are explicit reviewed instructions, separate from effects
    # that may still be active as the next command runs.
    if source == "OTV" and item["command"] in {"TimeWait", "CharacterWait"}:
        return "complete"
    if source == "NP" and item["command"] in {"_Wait", "_WaitToFinishVoice"}:
        return "complete"
    return "none"


def executable(source, scene, records, uses):
    by_id = {item["use_id"]: item for item in uses}
    native_by_pc = {row["start"]: row for row in records}
    result = []
    for item in records:
        if source == "NP" and "opcode" in item and not (
            item["opcode"] >= 0x100 or "call" in item or "control" in item or item["use_ids"]
        ):
            continue
        ident = f'native-{item["start"]}'
        loc = origin(source, scene, item)
        step = {"id": ident, "origin": loc, "native_index": item["start"]}
        line = item.get("line_ref")
        display_line = line and line["kind"] in VISIBLE and source in ("OTV", "NP")
        if source == "OTR" and "body_slot" in item:
            line = item["body_slot"]["line_ref"]
            display_line = line["kind"] in VISIBLE
            if voice := item["body_slot"]["voice_literal"]:
                step["voice_request"] = voice
        if source == "OTR" and scene == "s03c_01d2.tob" and item["start"] == 2140:
            literal = native_by_pc[2110]
            line = literal["line_ref"]
            display_line = True
            step["voice_request"] = by_id[native_by_pc[2077]["use_ids"][0]]["asset_key"]
        if display_line:
            step.update(kind="line", line_ref={
                "seq": line["seq"], "lineno": line["lineno"], "index": line["index"],
            })
            if source == "OTV":
                voices = [by_id[use_id] for use_id in item["use_ids"] if by_id[use_id]["role"] == "voice-play"]
                if len(voices) == 1 and voices[0]["asset_key"]:
                    voice, = voices
                    step["voice"] = {field: voice[field] for field in ("source", "asset_key")}
                    step["voice_when"] = voice["condition"]
        elif item.get("original_body_sha256") and not line:
            step.update(kind="blocked", reason="original_message_translation_anchor_unproved")
        elif item["command"] in ("NextScene", "End", "Jump_Tag") or "control" in item:
            step.update(kind="blocked", reason="original_control_requires_supported_dispatch")
        else:
            args = {field: item[field] for field in (
                "properties", "children", "condition", "items", "operands", "call",
            ) if field in item}
            if item["use_ids"]:
                args["source_use_ids"] = item["use_ids"]
            step.update(kind="action", command=f"{source.lower()}.{item['command']}",
                        args=args, wait=action_wait(source, item))
            inputs = [by_id[use_id] for use_id in item["use_ids"] if by_id[use_id]["asset_key"] is not None]
            if len(inputs) == 1 and inputs[0]["resolved"] and inputs[0]["status"] == "direct":
                step["media"] = {field: inputs[0][field] for field in ("source", "asset_key")}
        result.append(step)
    return result


def candidate_events(source, scene, events, actions, uses):
    """Expose exact source-to-text anchors without silently promoting a handler."""
    lookup = {row["native_index"]: row for row in actions if row["kind"] == "action"}
    media = {row["use_id"]: row for row in uses}
    next_line = None
    for item in reversed(events):
        if ref := item.get("line_ref"):
            if ref["kind"] in VISIBLE:
                next_line = ref
            continue
        if item["start"] not in lookup or next_line is None:
            continue
        step = lookup[item["start"]]
        # Grouped actors and intro/loop music stay a single ordered native
        # dispatch. Do not turn their resource uses into independent effects.
        refs = [media[use_id] for use_id in item["use_ids"]]
        if not refs and action_wait(source, item) != "complete":
            continue
        yield {
            "source": source, "scene": scene,
            "anchor": {"position": "before", "order": item["start"], "legacy_seq": next_line["seq"]},
            "step": step, "status": "candidate",
            "reason": "native_operation_and_source_anchor_evidenced_target_dispatch_unverified",
        }


def links(selection, producer, raw, seam):
    source, scene = key(selection)
    if source == "OTR":
        relation = {"reviewed_native_named_edges": producer.edges(scene, raw)}
        if selection["use_policy"] == "site_only":
            matching = [entry for entry in producer.refs["sites"] if entry.get("OT_scene") == short(scene)]
            relation.update(ot_preferred_body=True, verified_cut_inputs=matching)
        return relation
    if source == "OTV" and scene == "S01_14J2":
        return {name: seam[name] for name in ("gate", "j2_body_fence", "handoff_protocol", "start")}
    if source == "NP":
        name = short(scene)
        if name in {"title", "scnrslct"}:
            return {"reviewed_menu_dispatch": producer.control["menu_dispatch"],
                    "selected_work_index": 1, "other_product_modules_outside_scope": True}
        if name == "start_oretuba":
            return {k: producer.control[k] for k in (
                "normal_entry", "choice_sites", "ordered_prefix", "mode1_calls", "date_calls", "after_choices",
                "structural_cfg",
            )}
        controls = next((entry for field in ("scenes", "controls", "additional_direct_bcs")
                         for entry in producer.program_map[field] if entry["name"].casefold() == name), None)
        if controls:
            fields = ("source_id", "sha256", "decision", "single_run", "call_site_id", "call_code_offset",
                      "call_file_offset", "source_pool_slots")
            return {field: controls[field] for field in fields if field in controls}
    return {}


def manuscript():
    found = {}
    pins = {}
    for source in SOURCES:
        path = SCRIPT / f"scene_{source.lower()}.jsonl"
        pins[path.name] = file_sha(path)
        with path.open("rb") as stream:
            while raw := stream.readline():
                offset = stream.tell() - len(raw)
                body = json.loads(raw)
                name = source, short(body["script"])
                assert name not in found, name
                ref = {"file": path.name, "offset": offset, "length": len(raw),
                       "sha256": sha(raw), "legacy_scene_id": body["scene_id"]}
                found[name] = (body, ref)
    return found, pins


def check_file(path, payload, write):
    if write:
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(payload)
    assert path.read_bytes() == payload, path


def build(write):
    assert {path: file_sha(path) for path in EXPECTED} == EXPECTED
    selected = [row for row in jsonlines(SCOPE / "场景.jsonl")
                if row["status"] == "selected" and row["source"] in SOURCES]
    assert Counter(row["source"] for row in selected) == {"OTV": 28, "OTR": 62, "NP": 32}
    sites = defaultdict(list)
    for row in jsonlines(SCOPE / "用点.jsonl"):
        if row["status"] == "selected":
            sites[key(row)].append(row)
    bodies, body_pins = manuscript()
    readback = {"OTV": OTV(), "OTR": OTR(), "NP": NP()}
    seam = read(SEAM)
    assert file_sha(SEAM) == "ceab2d6c23a1c6d70e8851359d8198c239f32dbe98343561be002a553dad8a8e"
    index = []
    import_events = []
    with closing(sqlite3.connect(DB.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        db.row_factory = sqlite3.Row
        for selection in selected:
            source, scene = key(selection)
            policy = selection["use_policy"]
            positions = sites[(source, scene)] if policy == "site_only" else None
            body, ref = bodies.get((source, short(scene)), (None, None))
            # With site_only the products continue to prefer OT content (OTR)
            # and only separately proved linked lines may enter this stream.
            if positions is not None and scene != "s03c_01d2.tob":
                body, ref = None, None
            producer = readback[source]
            raw, events, diagnostics = producer.extract(scene, positions, body)
            uses = media_uses(db, selection, positions)
            unplaced = attach_media(events, uses, source)
            actions = executable(source, scene, events, uses)
            if policy == "scene_uses":
                import_events.extend(candidate_events(source, scene, events, actions, uses))
            if not actions or policy == "site_only":
                actions.insert(0, {"id": "scope-entry", "kind": "blocked",
                                   "reason": "site_only_requires_original_entry_and_upstream_control",
                                   "origin": {"system": source, "locator": scene, "site": "entry"}})
            if actions[-1]["kind"] != "blocked":
                actions.append({"id": "end-fence", "kind": "blocked",
                                "reason": "target_scene_exit_must_follow_original_control",
                                "origin": {"system": source, "locator": scene, "site": "end"}})
            relation = links(selection, producer, raw, seam)
            obj = {
                "schema": "vn-execution/1", "source": source, "scene": scene, "entry": actions[0]["id"],
                "text_source": ref, "steps": actions, "scope": selection, "approved_sites": positions,
                "source_manifest": {"system": producer.system, "sha256": sha(raw), "bytes": len(raw)},
                "source_readiness": "source_projection_requires_runtime_handler_and_guard_acceptance",
                "control_links": relation, "original": events, "resource_uses": uses,
                "unplaced_use_ids": unplaced, "decode_diagnostics": diagnostics,
            }
            relative = Path("逐场") / source / f"{scene.rsplit(':', 1)[-1]}.json"
            payload = encode(obj)
            check_file(HERE / relative, payload, write)
            index.append({
                "source": source, "scene": scene, "use_policy": policy, "path": relative.as_posix(),
                "sha256": sha(payload), "source_sha256": sha(raw), "native_records": len(events),
                "body_refs": sum("line_ref" in row for row in events), "resources": len(uses),
                "unplaced_resources": len(unplaced), "steps": len(actions),
                "blocked_steps": sum(row["kind"] == "blocked" for row in actions),
                "decode_diagnostics": len(diagnostics),
            })
    out = b"".join(map(encode, index))
    check_file(HERE / "逐场索引.jsonl", out, write)
    imported = b"".join(map(encode, sorted(import_events, key=lambda row: (
        row["source"], row["scene"], row["anchor"]["order"]))))
    check_file(HERE / "演出动作候选锚.jsonl", imported, write)
    preview = {"schema": "vn-execution/1", "entry": {"source": "OTV", "scene": "M01_01", "step": "native-0"},
               "entry_role": "standalone_loader_probe",
               "scenes": [{"source": row["source"], "scene": row["scene"], "file": row["path"]} for row in index]}
    check_file(HERE / "逐场预览清单.json", encode(preview), write)
    summary = {"schema": "vn-native-original-three-sources/1", "index_sha256": sha(out),
               "manuscript_sha256": body_pins, "sources": {}, "g02_candidate_anchors": len(import_events),
               "g02_candidate_anchors_sha256": sha(imported)}
    for source in SOURCES:
        group = [row for row in index if row["source"] == source]
        summary["sources"][source] = {"scenes": len(group), **{field: sum(row[field] for row in group)
            for field in ("native_records", "body_refs", "resources", "unplaced_resources", "steps",
                          "blocked_steps", "decode_diagnostics")}}
    check_file(HERE / "复验.json", encode(summary), write)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    build(parser.parse_args().write)
