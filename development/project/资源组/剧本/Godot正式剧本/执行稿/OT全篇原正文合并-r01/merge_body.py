"""Join effective OT r05 H462 records to the production execution reader without copying a whole corpus."""

import argparse
from collections import Counter
import hashlib
from itertools import groupby
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "Galgame.md").is_file())
FORMAL = HERE.parents[1]
OT = FORMAL / "逐场演出/OT"
R05 = OT / "全篇-r05"
INSTALL = ROOT / "成品/我们没有翅膀_Godot试玩/formal_data/执行稿/r07/manifest.json"
INSTALL_SHA = "7471d9d09bde0336a5f4d36472a1c8caad5728f05de3de4a237e951b1fd98f69"
NORMAL = "immediate_FUNC_LIB11324_flag0"
CONDITIONAL = "conditional_G786_FUNC_LIB11324_flag1"
HISTORY = {"replaced_by_next_H462_without_wait", "alternate_public_consumer"}
VERSIONS = {
    "版本-r01.json": "5074d335e1e0511ea6fbc6168befb036ee764c54af35ef8f2cc078b77f93a99a",
    "全篇-r02/版本.json": "99801c0a284202d17395752bbf6a5968a280242f4ff05e6df6b955cb93a621c0",
    "全篇-r03/版本.json": "bc0bfbf919edc687c074bb4b8318a3173b58136f1de3509450551ff00d92db61",
    "全篇-r04/版本.json": "568ed212bb8367c397f5651ff0dbb7b53a106ee3cadcff48d411fe37e94117ef",
    "全篇-r05/版本.json": "c70546cff5e12e82e250882372287ccdacaf786011f6159fb0f1570ad1eb06c8",
}


def require(condition, message):
    if not condition:
        raise ValueError(str(message))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, digest):
    data = path.read_bytes()
    require(sha(data) == digest, f"Input drifted: {path}")
    return data


def relative(path):
    return path.resolve().relative_to(ROOT).as_posix()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def read_window(ref):
    with (ROOT / ref["file"]).open("rb") as stream:
        stream.seek(ref["offset"])
        raw = stream.read(ref["length"])
    require(sha(raw) == ref["sha256"], f"Text window changed: {ref}")
    return raw


def read_versioned():
    versions = {Path(key).parent.as_posix(): json.loads(read(OT / key, pin)) for key, pin in VERSIONS.items()}
    return versions


def source_id(scene, pc):
    return f"native-line:OT:{scene}@SOB_CODE:{pc}"


def supplement_windows(raw, scene, submissions):
    """Pin each of the 95 source JSON objects as a directly consumable byte window."""
    pattern = re.compile(rb'"supplement"\s*:\s*(\{[^{}]*\})')
    hits = list(pattern.finditer(raw))
    missing = [s for s in submissions if s["line_id"] is None]
    require(len(hits) == len(missing), f"Unrecognized supplement object at {scene}")
    for row, hit in zip(missing, hits, strict=True):
        span = hit.group(1)
        require(json.loads(span) == row["supplement"] and row["supplement"]["zh"],
                f"Supplement byte window does not identify row: {scene} at {row['h462_pc']}")
        yield row["h462_pc"], {
            "offset": hit.start(1), "length": len(span), "sha256": sha(span), "text_field": "zh",
        }


def script_scene(versions, index):
    scene = index["scene"]
    src_path = (R05 / index["machine"]).resolve()
    version = src_path.relative_to(OT).parts[0]
    pin = versions[version]["files"][src_path.relative_to(OT / version).as_posix()]
    raw = read(src_path, pin)
    src = json.loads(raw)
    require(src["source"] == "OT" and src["scene"] == scene and src["source_sha256"] == index["source_sha256"],
            f"Source identity differs: {scene}")
    source_calls_path = OT / "各场" / (Path(scene).stem + ".json")
    calls_pin = versions["."]["fingerprints"][source_calls_path.relative_to(OT).as_posix()]
    call_data = json.loads(read(source_calls_path, calls_pin))
    require(call_data["scene"] == scene and call_data["source_sha256"] == src["source_sha256"],
            f"Original script readback differs: {scene}")
    director = R05 / index["director"]
    director_pin = versions["全篇-r05"]["files"][index["director"]]
    html = read(director, director_pin)
    anchors = {int(pc) for pc in re.findall(rb'\bid="h462-([0-9]+)"', html)}
    subs = src.get("original_dialogue_submissions", [])
    require(anchors == {r["h462_pc"] for r in subs}, f"OT r05 director and machine anchors disagree: {scene}")
    paths = {"machine": {"file": relative(src_path), "sha256": pin},
             "director": {"file": relative(director), "sha256": director_pin},
             "original_calls": {"file": relative(source_calls_path), "sha256": calls_pin}}
    return src, raw, call_data, paths


def get_execution(manifest_path, item):
    scene = json.loads(read(manifest_path.parent / item["file"], item["sha256"]))
    require(scene["schema"] == "vn-execution/1" and scene["source"] == item["source"]
            and scene["scene"] == item["scene"], f"Execution scene differs: {item}")
    return scene


def compile_ops(src, source_calls, steps):
    scene = src["scene"]
    subs = src.get("original_dialogue_submissions", [])
    calls = {r["pc"]: r for r in source_calls["calls"]}
    branches = {pc: (op, target) for pc, op, target in source_calls["local_branch_sites_pc_op_target"]}
    require(len(subs) == len({r["read_id"] for r in subs}), f"Duplicate original read_id in {scene}")
    require(set(pc for pc, r in calls.items() if r["function"] == "H462") == {r["h462_pc"] for r in subs},
            f"Original H462 census drift: {scene}")
    by_step = {s["id"]: s["origin"]["site"]["source_address"] for s in steps if s["kind"] == "line"}
    require(by_step == {s["line_id"]: s["operand_pc"] for s in subs if s["line_id"] is not None},
            f"Legacy step aliases changed: {scene}")
    dispatch, wait_map = [], {}
    for s in subs:
        pc = s["h462_pc"]
        require(s["operand_pc"] == pc - 4 and s["director_anchor"] == f"h462-{pc}"
                and calls[pc]["stack_top_first"] == [{"space": "module_buffer", "value": s["record_pc"]}],
                f"Original H462 operand drift: {scene} {pc}")
        k = s["continuation"]
        op = {"site_id": source_id(scene, pc), "legacy_step": s["line_id"],
              "h462_pc": pc, "operand_pc": s["operand_pc"], "record_pc": s["record_pc"],
              "read_id": s["read_id"], "submit_return_pc": calls[pc]["after_cleanup_pc"],
              "raw_record_sha256_excluding_NUL": s["raw_record_sha256_excluding_NUL"],
              "director_anchor": s["director_anchor"], "presentation": s["name_voice_category"],
              "source_controls": s["source_controls"], "voice_token": s["voice_token"], "route": k}
        if "voice_asset_candidate" in s:
            op["voice_binding"] = s["voice_asset_candidate"]
        if k["kind"] in HISTORY:
            require(not k["body_wait"] and not k["body_draw"] and not k["starts_voice"],
                    f"History-only semantics drifted: {scene} {pc}")
        else:
            wait = k["call_pc"]
            require(k["kind"] in {NORMAL, CONDITIONAL}
                    and calls[wait]["function"] == "FUNC_LIB+11324"
                    and calls[wait]["stack_top_first"] == [k["flag"]]
                    and branches[wait + 24] == (30, wait + 40) and branches[wait + 36] == (1, None),
                    f"Original dialogue wait return drifted: {scene} {wait}")
            if k["kind"] == CONDITIONAL:
                gate = k["G786_branch_pc"]
                require(branches[gate][1] == k["on_nonzero_G786"]["original_resume_pc"],
                        f"Original G786 branch differs: {scene} {gate}")
            wait_map[str(wait)] = {"submitted_h462_pc": pc, "flag": k["flag"], "br_pc": wait + 24,
                                   "zero_return_resume_pc": wait + 40, "nonzero_return_RET_pc": wait + 36}
            op["expected_wait_pc"] = wait
        dispatch.append(op)
    require(len(dispatch) == len({s["h462_pc"] for s in dispatch}), f"Duplicate original dispatch key: {scene}")
    extra = src.get("original_extra_body_wrapper")
    if extra:
        wait = extra["pc"]
        require(str(wait) not in wait_map and calls[wait]["function"] == extra["function"]
                and calls[wait]["stack_top_first"] == extra["args"]
                and branches[wait + 24] == (30, wait + 40) and branches[wait + 36] == (1, None),
                f"Retained body wrapper drift: {scene} {wait}")
        wait_map[str(wait)] = {"submitted_h462_pc": extra["retained_h462_pc"], "flag": extra["args"][0],
                               "br_pc": wait + 24, "zero_return_resume_pc": wait + 40,
                               "nonzero_return_RET_pc": wait + 36, "retained_record": extra}
    return {
        "by_h462": {str(r["h462_pc"]): r for r in dispatch}, "waits": wait_map,
        "by_old_step": {r["legacy_step"]: r["h462_pc"] for r in dispatch if r["legacy_step"] is not None},
        "by_read_id": {str(r["read_id"]): r["h462_pc"] for r in dispatch},
    }


def certify_intervals(dispatch, source_calls, baseline):
    """Admit a legacy sequential edge only with both original flank waits and no intermediate effects."""
    rows = list(dispatch["by_h462"].values())
    positions = {step["id"]: i for i, step in enumerate(baseline)}
    for missing, group in groupby(enumerate(rows), lambda item: item[1]["legacy_step"] is None):
        if not missing:
            continue
        indices, block = zip(*group)
        begin = indices[0]
        end = indices[-1]
        left = rows[begin - 1] if begin else None
        right = rows[end + 1] if end + 1 < len(rows) else None
        result = {"h462_pcs": [row["h462_pc"] for row in block],
                  "legacy_edges": [x["legacy_step"] if x else None for x in (left, right)],
                  "control": {}, "adapter": "source_pc_dispatch"}
        if left and right and all(r["route"]["kind"] == NORMAL for r in [left, *block, right]):
            lo, hi = left["expected_wait_pc"], right["h462_pc"]
            allowed_calls = {pc for r in block for pc in [r["h462_pc"], r["expected_wait_pc"]]}
            routine_waits = [dispatch["waits"][str(r["expected_wait_pc"])] for r in [left, *block]]
            allowed_branches = {b for w in routine_waits for b in (
                (w["br_pc"], 30, w["zero_return_resume_pc"]), (w["nonzero_return_RET_pc"], 1, None))}
            extra_calls = [[r["pc"], r["function"], r["stack_top_first"]]
                           for r in source_calls["calls"] if lo < r["pc"] < hi and r["pc"] not in allowed_calls]
            extra_controls = [x for x in source_calls["local_branch_sites_pc_op_target"]
                              if ((lo < x[0] < hi) or (x[2] is not None and lo < x[2] < hi))
                              and tuple(x) not in allowed_branches]
            writes = [x for x in source_calls["global_writes_pc_var_value"] if lo < x[0] < hi]
            base_gap = baseline[positions[left["legacy_step"]] + 1:positions[right["legacy_step"]]]
            result["control"] = {"source_interval_open_pc": [lo, hi], "unmerged_calls": extra_calls,
                                 "other_branch_or_incoming_target": extra_controls, "other_global_writes": writes,
                                 "unlocated_base_steps": [s["id"] for s in base_gap]}
            if not any((extra_calls, extra_controls, writes, base_gap)):
                result["adapter"] = "certified_normal_edge"
        else:
            low = left["h462_pc"] if left else -1
            high = right["h462_pc"] if right else float("inf")
            result["control"]["entry_or_tail_pc"] = {
                "from_previous_h462_or_scene_start": left["h462_pc"] if left else None,
                "first_operand_pc": block[0]["operand_pc"], "last_wait_pc": block[-1]["expected_wait_pc"],
                "next_h462_pc_or_scene_tail": right["h462_pc"] if right else None,
                "source_calls": [[r["pc"], r["function"], r["stack_top_first"]]
                                 for r in source_calls["calls"] if low < r["pc"] < high],
                "source_branches": [r for r in source_calls["local_branch_sites_pc_op_target"]
                                    if low < r[0] < high or (r[2] is not None and low < r[2] < high)],
                "source_global_writes": [r for r in source_calls["global_writes_pc_var_value"]
                                         if low < r[0] < high],
            }
        yield result


def make_scene(versions, index, manifest_path, item):
    src, raw, call_data, paths = script_scene(versions, index)
    scene = get_execution(manifest_path, item)
    dispatch = compile_ops(src, call_data, scene["steps"])
    subs = src.get("original_dialogue_submissions", [])
    require(len(subs) == index["lines"], f"Scene denominator differs: {src['scene']}")
    additions = []
    old_native_by_operand = {}
    for step in scene.get("native_lines", []):
        operand = step["origin"]["site"].get("source_address")
        require(operand not in old_native_by_operand, f"Duplicate legacy native operand: {src['scene']} {operand}")
        old_native_by_operand[operand] = step
    by_pc = dispatch["by_h462"]
    missing = {s["h462_pc"]: s for s in subs if s["line_id"] is None}
    for pc, ref in supplement_windows(raw, src["scene"], subs):
        op = by_pc[str(pc)]
        incumbent = old_native_by_operand[op["operand_pc"]]
        old_text = incumbent["line_ref"]
        row = json.loads(read_window(old_text))
        seed = missing[pc]["supplement"]
        require(row["addr"] == op["operand_pc"] and old_text["text_field"] == "body"
                and row["seq"] == old_text["seq"] == int(seed["original_slot"].split("#")[-1])
                and sha(row["body"].encode("cp932")) == seed["original_body_sha256"],
                f"Legacy native record does not identify the same r05 payload: {src['scene']} {pc}")
        op["data_step_id"] = incumbent["id"]
        require(op["route"]["kind"] == NORMAL and op["presentation"] == "narration_no_header"
                and op["voice_token"] is None and "voice_binding" not in op,
                f"Supplement is not a normal silent narration: {src['scene']} {pc}")
        additions.append({"id": incumbent["id"], "source_site_id": op["site_id"],
                          "kind": "line", "presentation_class": "narration", "speaker": "",
                          "previous_window_sha256": old_text["sha256"],
                          "origin": {"system": "ot-r05-native-body", "locator": paths["machine"]["file"],
                                     "site": {"coordinate": "SOB_CODE", "offset": pc,
                                              "source_address": op["operand_pc"], "read_id": op["read_id"]}},
                          "line_ref": {"file": paths["machine"]["file"], **ref}})
    dispatch["by_old_native_step"] = {s["id"]: s["origin"]["site"]["offset"] for s in additions}
    intervals = list(certify_intervals(dispatch, call_data, scene["steps"])) if additions else []
    counters = Counter(op["route"]["kind"] for op in by_pc.values())
    dispatch["shared_rules"] = src.get("original_dialogue_rules")
    stats = {"scene": index["scene"], "role": index["role"], "source_sha256": index["source_sha256"],
             "execution": item, **paths,
             "original_H462": len(subs), "legacy_line_steps": len(subs) - len(additions),
             "supplements": len(additions), "roles": dict(counters),
             "extra_waits": sum("retained_record" in w for w in dispatch["waits"].values())}
    sparse = {"native_line_steps": additions, "supplement_edges": intervals,
              "nonstandard_sites": [op for op in by_pc.values() if op["route"]["kind"] != NORMAL],
              "extra_wrapper_sites": {pc: w for pc, w in dispatch["waits"].items() if "retained_record" in w}}
    return scene, dispatch, stats, sparse


def open_inputs(manifest_path):
    versions = read_versioned()
    index_pin = versions["全篇-r05"]["files"]["场景索引.jsonl"]
    order = [json.loads(line) for line in read(R05 / "场景索引.jsonl", index_pin).splitlines()]
    manifest = json.loads(read(manifest_path, INSTALL_SHA))
    items = {row["scene"]: row for row in manifest["scenes"] if row["source"] == "OT"}
    require(len(order) == len(items) == 413 and {row["scene"] for row in order} == items.keys(), "OT scope differs")
    return order, items, versions, index_pin, manifest


def compile_all(manifest_path):
    order, items, versions, index_pin, manifest = open_inputs(manifest_path)
    coverage = []
    patches = {}
    total = Counter()
    normal_edges = 0
    shared_rules = None
    for index in order:
        scene = index["scene"]
        _, dispatch, counts, sparse = make_scene(versions, index, manifest_path, items[scene])
        if counts["original_H462"]:
            if shared_rules is None:
                shared_rules = dispatch["shared_rules"]
            require(shared_rules == dispatch["shared_rules"], f"Shared body wrapper rule changed: {scene}")
        coverage.append(counts)
        if any(sparse.values()):
            patches[scene] = {field: value for field, value in sparse.items() if value}
        total.update(counts["roles"])
        normal_edges += sum(len(r["h462_pcs"]) for r in sparse["supplement_edges"]
                            if r["adapter"] == "certified_normal_edge")
    assert_totals = (sum(total.values()), sum(r["legacy_line_steps"] for r in coverage),
                     sum(r["supplements"] for r in coverage), sum(r["extra_waits"] for r in coverage),
                     sum(r["supplements"] > 0 for r in coverage), normal_edges)
    require(assert_totals == (57865, 57770, 95, 1, 50, 44), assert_totals)
    result = {"schema": "ot-r05-body-merge/1", "source": "OT", "director_version": "ot-whole-source-r05",
              "input_versions": VERSIONS, "director_index_sha256": index_pin,
              "base_manifest_sha256": INSTALL_SHA, "base_scene_tree_sha256": manifest["scene_tree_sha256"],
              "scope": {"scenes": 413, "H462": assert_totals[0], "legacy_lines": assert_totals[1],
                        "supplements": 95, "scenes_with_supplements": 50, "extra_waits": 1,
                        "certified_normal_edge_supplements": 44, "precise_dispatch_only_supplements": 51,
                        "routing_counts": dict(total)},
              "scene_inputs": coverage, "shared_rules": shared_rules, "sparse_changes": patches}
    return result


def pack_supplements(contract, text_root):
    """Emit the release's 95 extra Store windows, reusing the exact r05 JSON bytes."""
    leaf = "ot-r05-body/supplement.jsonseq"
    output = text_root / leaf
    output.parent.mkdir(parents=True, exist_ok=True)
    refs = {}
    with output.open("xb") as stream:
        for scene in contract["scene_inputs"]:
            patch = contract["sparse_changes"].get(scene["scene"], {})
            for step in patch.get("native_line_steps", []):
                key, old = step["source_site_id"], step["line_ref"]
                require(key not in refs and old["file"] == scene["machine"]["file"], key)
                raw = read_window(old)
                refs[key] = {**old, "file": leaf, "offset": stream.tell()}
                # JSON allows interior newlines. Use a JSON-object stream with
                # the exact byte windows, rather than assuming one physical line.
                stream.write(raw + b"\n")
    require(len(refs) == contract["scope"]["supplements"], "Incomplete release supplemental windows")
    return refs


def materialized_scene(versions, index, manifest_path, item, preview_normal=False, release_refs=None):
    scene, dispatch, stats, sparse = make_scene(versions, index, manifest_path, item)
    native = sparse["native_line_steps"]
    if release_refs is not None:
        native = [{**s, "line_ref": release_refs[s["source_site_id"]]} for s in native]
    replacements = {s["id"]: s for s in native}
    require(not replacements.keys() & {s["id"] for s in scene["steps"]},
            f"Native alias overlaps default steps: {scene['scene']}")
    # Replace the known original-position holder. Keep its old Store ID and
    # preserve its position among unrelated legacy native rows.
    scene["native_lines"] = [replacements.get(s["id"], s) for s in scene["native_lines"]]
    scene["original_dialogue"] = {"schema": "ot-r05-scene-body/1", "director": stats["director"],
                                  "original_calls": stats["original_calls"], **dispatch, "normal_edge_preview": False}
    if preview_normal:
        # For an isolated check of the ordinary path. A shipping native dispatcher
        # must leave steps alone and route at the actual H462 / wrapper PC.
        by_id = {s["source_site_id"]: {**s, "id": s["source_site_id"]} for s in native}
        before = {x["legacy_edges"][1]: [by_id[source_id(scene["scene"], pc)] for pc in x["h462_pcs"]]
                  for x in sparse["supplement_edges"] if x["adapter"] == "certified_normal_edge"}
        scene["steps"] = [s for step in scene["steps"] for s in (*before.get(step["id"], []), step)]
        scene["original_dialogue"]["normal_edge_preview"] = True
    return scene


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=INSTALL)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--write-contract", action="store_true")
    modes.add_argument("--verify", action="store_true")
    modes.add_argument("--scene")
    parser.add_argument("--preview-normal", action="store_true")
    args = parser.parse_args()
    if args.preview_normal and not args.scene:
        parser.error("--preview-normal is only valid with --scene")
    if args.scene:
        order, items, versions, _, _ = open_inputs(args.base)
        index = next(r for r in order if r["scene"] == args.scene)
        sys.stdout.buffer.write(encode(materialized_scene(versions, index, args.base, items[args.scene], args.preview_normal)))
        return
    contract = encode(compile_all(args.base))
    path = HERE / "合并输入.json"
    if args.verify:
        require(path.read_bytes() == contract, "Recompiled scene body source differs")
    else:
        with path.open("xb") as file:
            file.write(contract)
    print(json.loads(contract)["scope"])


if __name__ == "__main__":
    main()

