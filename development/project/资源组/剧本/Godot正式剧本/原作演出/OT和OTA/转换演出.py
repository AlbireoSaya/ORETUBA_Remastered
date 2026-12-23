"""Convert the existing PC staging tables without copying dialogue or running original game code."""

from __future__ import annotations

import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
from contextlib import closing
import csv
import gzip
from hashlib import file_digest
import json
from pathlib import Path
import re
import sqlite3


HERE = Path(__file__).resolve().parent
RESOURCE = HERE.parents[3]
PROJECT = RESOURCE.parent
ROOT = PROJECT.parents[1]
LEGACY = RESOURCE / "演出"
STORY = RESOURCE / "剧本"
SUPPLEMENT = STORY / "Godot正式剧本/正文对位/原场增量.jsonl"
SUPPLEMENT_SHA = "85d5488f8fc732ad7752d98def3c1588e308031ed57916fe817139d58d45bdda"
SCOPE = RESOURCE / "游戏资源库/收录范围/场景.jsonl"
INDEX = ROOT / "工具/五源素材索引/asset-index.sqlite3"
OTA_POSITIONS = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114/ota-3212-coverage/r01/sites.jsonl.gz")
TECH = {
    "OT": PROJECT / "编程组/SOB0解码/解出_ot.tsv",
    "OTA": PROJECT / "编程组/新源侧/TOB0/演出新源_ota.tsv",
}
TOB_LOCATOR = re.compile(r"记录\s*@(?P<offset>0x[0-9a-f]+).*?\bop=(?P<opcode>0x[0-9a-f]+)", re.I)
SOB_LOCATOR = re.compile(r"\bcode#(?P<cell>\d+)\s+V=(?P<call>0x[0-9a-f]+)", re.I)
SOB_SLOT = re.compile(r"槽#(\d+)")
LEGACY_COLUMNS = ("scene_id", "seq", "op", "target", "arg1", "arg2", "arg3", "evidence", "confidence")
OTA_PROOF = "X:/E盘暂存/codex借用/临时/unified-semantics-20261114/ota-3226-coverage/original-manual-r06a/手册.md"
OT_BG_PROOF = "X:/E盘暂存/codex借用/临时/unified-semantics-20261114/sol-3150-ot-background-selection/REPORT-r01.md"
OTA_DIRECT_PROOF = "X:/E盘暂存/codex借用/临时/unified-semantics-20261114/ota-reviews-3210/3213-r01/review.md"
SOURCED_OTA_OPEN = {("54_1", 160), ("54_1", 194), ("54_1", 212)}
SOURCED_OT_OPEN = {("s01_01a.sob", 628)}
VISIBLE = {"dialogue", "narration"}


def file_sha(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def display_path(path):
    return path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.as_posix()


def location(path, line):
    return f"{display_path(path)}:{line}"


def load_jsonl(path):
    with path.open(encoding="utf-8-sig") as stream:
        yield from map(json.loads, stream)


def tsv(path, expect=None):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, delimiter="\t")
        if expect and tuple(reader.fieldnames or ()) != expect:
            raise ValueError(f"Unexpected input columns: {path}")
        for line, row in enumerate(reader, 2):
            if None in row:
                raise ValueError(f"Unexpected extra TSV column: {path}:{line}")
            yield line, row


def chapter_key(source, script):
    return script.casefold() + (".sob" if source == "OT" else "")


def sources_in_scope():
    scenes = {"OT": {}, "OTA": {}}
    for row in load_jsonl(SCOPE):
        source = row["source"]
        if source in scenes and row["status"] == "selected":
            scenes[source][row["scene"]] = row
    return scenes


def story_refs(source):
    path = STORY / f"scene_{source.lower()}.jsonl"
    result = {}
    for number, scene in enumerate(load_jsonl(path), 1):
        local_key = chapter_key(source, scene["script"])
        lines = {}
        for row in scene["lines"]:
            sequence = row["seq"]
            if sequence in lines:
                raise ValueError(f"Duplicate line sequence: {scene['scene_id']}@{sequence}")
            lines[sequence] = {
                "scene_id": scene["scene_id"], "legacy_seq": sequence,
                "source_index": row.get("index"), "source_line": row.get("lineno"),
                "visible": row["kind"] in VISIBLE and not row.get("empty_slot", False),
            }
        result[local_key] = (scene["scene_id"], location(path, number), lines)
    return result


def supplement_refs():
    if file_sha(SUPPLEMENT) != SUPPLEMENT_SHA:
        raise ValueError("The added OT alignment must remain at the accepted 21-scene revision")
    for number, scene in enumerate(load_jsonl(SUPPLEMENT), 1):
        if scene["source"] != "OT" or scene["original"]["coordinate"] != "SOB0_CODE":
            raise ValueError(f"Unexpected original address basis: {scene['scene']}")
        rows = {
            row["seq"]: {"legacy_seq": row["seq"], "source_index": row["index"],
                         "source_line": row["lineno"], "address": row["source_address"],
                         "visible": row["kind"] in VISIBLE and not row.get("empty_slot", False)}
            for row in scene["rows"]
        }
        if len(rows) != len(scene["rows"]):
            raise ValueError(f"Duplicate added scene line: {scene['scene']}")
        yield scene["scene"], (None, location(SUPPLEMENT, number), rows)


def supplement_use_records(db, scene, line_rows):
    positions = sorted((row["address"], seq) for seq, row in line_rows.items() if row["visible"])
    anchors = [pc for pc, _ in positions]
    if len(set(anchors)) != len(anchors):
        raise ValueError(f"Ambiguous visible source addresses at {scene}")
    for use_id, status, key, payload in db.execute(
            "SELECT use_id,status,asset_key,record_json FROM asset_use WHERE source='OT' AND scene=? ORDER BY use_id",
            (scene,)):
        raw = json.loads(payload)
        address = raw["site"]
        next_line = bisect_right(anchors, address) if type(address) is int else None
        anchor = None
        if next_line is not None and positions:
            if next_line == len(positions):
                anchor = {"legacy_seq": positions[-1][1], "position": "after", "order": address}
            else:
                anchor = {"legacy_seq": positions[next_line][1], "position": "before", "order": address}
        yield {
            "origin": {"system": "OT", "locator": f"{display_path(INDEX)}#asset_use={use_id}",
                       "site": {"coordinate": "SOB_CODE" if type(address) is int else "INDEX",
                                "value": address}},
            "index_use_id": use_id, "asset_key": key, "index_status": status, "role": raw.get("role"),
            "source_call": raw.get("call"), "source_condition": raw.get("condition"),
            "native_parameters": raw.get("detail"), "nearest_line_anchor": anchor,
            "attachment": "position_only",
        }


def location_from_row(source, evidence):
    if source == "OT":
        slot = SOB_SLOT.search(evidence)
        if slot:
            return {"coordinate": "SOB_SLOT", "index": int(slot[1])}
        call = SOB_LOCATOR.search(evidence)
        if call:
            return {"coordinate": "SOB_CODE", "offset": int(call["cell"]) * 4, "callee": int(call["call"], 16)}
    if source == "OTA":
        site = TOB_LOCATOR.search(evidence)
        if site:
            return {"coordinate": "TOB_FILE", "offset": int(site["offset"], 16),
                    "opcode": int(site["opcode"], 16)}
    return None


def text_anchor(seq, evidence, order, lines):
    if seq not in lines:
        return None
    position = "after" if "after_last_line" in evidence else "before"
    return {"legacy_seq": seq, "position": position, "order": order}


def legacy_observations(source, refs):
    path = LEGACY / f"演出_{source.lower()}.tsv"
    grouped = defaultdict(list)
    by_key = {r[0]: key for key, r in refs.items() if r[0]}
    for order, row in tsv(path, LEGACY_COLUMNS):
        key = by_key[row["scene_id"]]
        ref = refs[key]
        seq = int(row["seq"])
        if seq == 0 and row["op"] != "skip" or seq and seq not in ref[2]:
            raise ValueError(f"Invalid text anchor in {path}:{order}")
        grouped[key].append({
            "row": order, "legacy_seq": seq, "op": row["op"], "target": row["target"],
            "arguments": [row["arg1"], row["arg2"], row["arg3"]],
            "confidence": row["confidence"], "evidence": row["evidence"],
            "origin": {"system": source, "locator": location(path, order),
                       "site": location_from_row(source, row["evidence"])},
            "anchor": text_anchor(seq, row["evidence"], order, ref[2]),
        })
    return grouped


def technical_rows(source, refs):
    by_key = {r[0]: key for key, r in refs.items() if r[0]}
    seen = set()
    for row_no, row in tsv(TECH[source]):
        line_key = by_key.get(row["scene_id"])
        if line_key is None:
            continue
        site = location_from_row(source, row["evidence"])
        if site is None or "offset" not in site:
            continue
        ident = line_key, site["offset"]
        if ident in seen:
            raise ValueError(f"Duplicate technical point {ident}")
        seen.add(ident)
        yield line_key, row_no, row, site


def ota_records():
    with gzip.open(OTA_POSITIONS, "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["id"].endswith(":tob_record") and row["op"] in (20, 34, 91, 93):
                yield (row["scene"], row["offset"]), row


def check_media(db, source, scene, offset, target):
    site = offset if source == "OT" else f"tob:{offset}"
    query = """
        SELECT u.use_id, u.asset_key, u.record_json, a.name
        FROM asset_use u JOIN asset a ON u.asset_key=a.asset_key AND u.source=a.source
        WHERE u.source=? AND u.scene=? AND u.site_json=? AND u.resolved=1
        ORDER BY u.use_id
    """
    candidates = []
    expected_stem = Path(target).stem.lower().removeprefix(source.lower() + "_")
    for use_id, key, raw, name in db.execute(query, (source, scene, json.dumps(site))):
        if Path(name).stem.lower() == expected_stem:
            item = json.loads(raw)
            candidates.append(({"source": source, "asset_key": key, "scene": scene, "use_id": use_id,
                                "site": site}, item))
    return candidates


def action_ota(scene, site, candidates, record, table_row):
    opcode = site["opcode"]
    if not record or record["op"] != opcode:
        return None, "no_same_record_contract"
    if record.get("condition_tag") != 1 or record.get("dynamic_value_items") != 0:
        return None, "runtime_condition_or_expression"
    operands = record.get("operands", [])
    raw_args = table_row["args"]
    proofs = [OTA_PROOF]
    if (scene, site["offset"]) in SOURCED_OTA_OPEN:
        proofs.append(OTA_DIRECT_PROOF)
    if opcode == 34:
        if (len(candidates) != 1 or candidates[0][1]["role"] != "background_image"
                or len(operands) != 2 or operands[0]["kind"] != "string"
                or operands[1]["kind"] != "integer"):
            return None, "background_asset_or_parameter_missing"
        media, src = candidates[0]
        if src.get("status") != "direct" or src.get("condition") is not None:
            return None, "background_reference_conditional"
        command = "background.prepare"
        args = {"source_opcode": opcode, "scope": "pending", "source_flag": operands[1]["value_u32"]}
        return {"command": command, "args": args, "wait": "none", "media": media}, proofs
    if opcode in (20, 93):
        if len(operands) == 1 and operands[0]["kind"] == "integer" and operands[0].get("tag") == 1:
            duration = operands[0]["value_u32"]
        elif opcode == 20 and record.get("wire_shape") == "integer:0" and re.fullmatch(r"i\d+", raw_args):
            duration = int(raw_args[1:])
        else:
            return None, "duration_default_or_nonliteral"
        if not isinstance(duration, int) or duration < 0 or duration > 3600000 or (opcode == 93 and duration == 0):
            return None, "duration_requires_runtime_default"
        command = "timer.wait" if opcode == 20 else "transition.cross"
        return {"command": command, "wait": "complete" if opcode == 20 else "none",
                "args": {"duration_ms": duration, "source_opcode": opcode}}, proofs
    if opcode == 91 and raw_args in ("u1", "i1"):
        return {"command": "transition.wait", "wait": "complete",
                "args": {"source_opcode": opcode, "source_wait_flag": 1}}, proofs
    return None, "wait_recipe_requires_context"


def action_ot(site, uses):
    if site["callee"] != 40692:
        return None, "loader_action_semantics_open"
    if len(uses) != 1:
        return None, "background_use_not_unique"
    media, use = uses[0]
    stack = use.get("detail", {}).get("stack_top_first")
    if (use.get("call") != "FUNC_LIB+40692" or use.get("condition") is not None
            or use.get("status") != "direct" or not isinstance(stack, list)
            or len(stack) != 2 or type(stack[0]) is not int or stack[0] not in (0, 1)
            or not isinstance(stack[1], str)):
        return None, "loader_requires_runtime_binding"
    return {"command": "background.prepare", "wait": "none", "media": media,
            "args": {"source_callee": site["callee"], "source_group": stack[0],
                     "source_role": use["role"]}}, [OT_BG_PROOF]


def convert_source(db, source, scope, ota):
    refs = story_refs(source)
    additions = dict(supplement_refs()) if source == "OT" else {}
    if set(additions) & set(refs):
        raise ValueError("New and preexisting OT manuscript scene sources overlap")
    refs.update(additions)
    if set(refs) - set(scope):
        raise ValueError(f"Staging story contains unknown scene names: {source}")
    old = legacy_observations(source, refs)
    known = defaultdict(list)
    diagnostics = defaultdict(Counter)
    work = Counter()
    for scene, row_no, row, site in technical_rows(source, refs):
        seq = int(row["seq"])
        anchor = text_anchor(seq, row["evidence"], site["offset"], refs[scene][2])
        conf = row["confidence"] if source == "OT" else row["conf"]
        if not anchor or conf != "exact":
            diagnostics[scene]["technical_record_without_exact_line_anchor"] += 1
            continue
        target = row["target"] if source == "OT" else row["tgt"]
        if source == "OT":
            if site["callee"] != 40692:
                diagnostics[scene]["other_original_rule"] += 1
                continue
            candidates = check_media(db, source, scene, site["offset"], target) if target else []
            action, reason = action_ot(site, candidates)
        else:
            if site["opcode"] not in (20, 34, 91, 93):
                diagnostics[scene]["other_original_rule"] += 1
                continue
            candidates = check_media(db, source, scene, site["offset"], target) if target else []
            action, reason = action_ota(scene, site, candidates, ota.get((scene, site["offset"])), row)
        if action is None:
            diagnostics[scene][reason] += 1
            continue
        if not refs[scene][2][seq]["visible"]:
            diagnostics[scene]["anchor_not_visible"] += 1
            continue
        event_id = f"{source.lower()}:{scene}:{site['offset']}"
        step = {
            "id": event_id, "kind": "action",
            "origin": {"system": source, "locator": location(TECH[source], row_no), "site": site},
            **action, "proof": reason,
        }
        if source == "OTA":
            step["origin"]["source_record"] = ota[(scene, site["offset"])]["id"]
            step["origin"]["source_sha256"] = ota[(scene, site["offset"])]["source_sha256"]
        directly_reviewed = (scene, site["offset"]) in (SOURCED_OT_OPEN if source == "OT" else SOURCED_OTA_OPEN)
        known[scene].append({
            "source": source, "scene": scene, "anchor": anchor, "step": step,
            "status": "selected" if directly_reviewed else "candidate",
            "scope": "reviewed_slice" if directly_reviewed else "local_anchor_and_reviewed_rule",
        })
        work[action["command"]] += 1
    scene_output = []
    refs_output = []
    for scene, raw in scope.items():
        if scene not in refs:
            if raw["details"].get("source_role") == "plot":
                refs_output.append({"source": source, "scene": scene, "status": "project_story_missing",
                                    "observations": [], "steps": 0})
            continue
        project_scene, story_locator, line_refs = refs[scene]
        steps = sorted(known[scene], key=lambda event: event["step"]["origin"]["site"]["offset"])
        use_records = list(supplement_use_records(db, scene, line_refs)) if scene in additions else []
        refs_output.append({
            "source": source, "scene": scene, "project_scene_id": project_scene, "story_ref": story_locator,
            "status": "supplement_with_position_index" if scene in additions else
                      "anchored" if line_refs else "project_story_has_no_line_anchor",
            "text_ref_count": len(line_refs), "observations": old[scene], "steps": len(steps),
            "diagnostics": dict(diagnostics[scene]), "position_observations": use_records,
        })
        scene_output.extend(steps)
    return scene_output, refs_output, {
        "indexed_scope": len(scope), "legacy_scenes": len(refs) - len(additions),
        "supplement_scenes": len(additions),
        "supplement_index_uses": sum(len(row["position_observations"]) for row in refs_output if row.get("position_observations")),
        "legacy_rows": sum(map(len, old.values())),
        "scene_with_actions": len({row["scene"] for row in scene_output}),
        "selected_events": sum(row["status"] == "selected" for row in scene_output),
        "action_counts": dict(sorted(work.items())),
        "missing_project_story": [r["scene"] for r in refs_output if r["status"] == "project_story_missing"],
    }


def json_lines(rows):
    return "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows).encode()


def build():
    scope = sources_in_scope()
    ota = dict(ota_records())
    files = {}
    overview = {}
    with closing(sqlite3.connect(INDEX.as_uri() + "?mode=ro", uri=True)) as db:
        for source in ("OT", "OTA"):
            events, refs, summary = convert_source(db, source, scope[source], ota)
            files[f"{source}-锚定动作.jsonl"] = json_lines(events)
            files[f"{source}-交接观测.jsonl"] = json_lines(refs)
            overview[source] = summary
    inputs = [SCOPE, INDEX, OTA_POSITIONS, SUPPLEMENT, *TECH.values()]
    inputs.extend(path for src in ("ot", "ota")
                  for path in (LEGACY / f"演出_{src}.tsv", STORY / f"scene_{src}.jsonl"))
    result = {"release": "G04-pc-staging-r01", "state": "anchored_partial_input",
              "sources": overview, "inputs_sha256": {display_path(path): file_sha(path) for path in inputs}}
    files["覆盖.json"] = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode()
    return files, overview


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="write the converted JSONL files")
    args = parser.parse_args()
    files, overview = build()
    for file, data in files.items():
        out = HERE / file
        if args.write:
            out.write_bytes(data)
        elif out.read_bytes() != data:
            raise ValueError(f"Previous conversion differs: {out}")
        print(f"{file} {len(data)} bytes {file_sha(out)}")
    print(json.dumps(overview, ensure_ascii=False))


if __name__ == "__main__":
    main()
