"""固定原转场后的生产、正文续址与画面等待。"""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
OT = HERE.parent
ROOT = OT.parents[6]
COMMON = OT / "共用转场-r01"
EVIDENCE = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
PATHS = {
    "ot_original_calls": OT / "版本-r01.json",
    "common_set": COMMON / "版本.json",
    "common_sites": COMMON / "换面用点.jsonl",
    "rule_followers": EVIDENCE / "sol-3136-ot-transition-followers/followers-r02.json",
    "rule_dialogue_original": EVIDENCE / "sol-3136-ot-transition-followers/original-dialogue-r01.json",
    "rule_scene_samples": EVIDENCE / "sol-3136-ot-transition-followers/original-witness-r02.json",
    "ordinary_rule_wait": EVIDENCE / "sol-3131-ot-rule-transition/source-wait-r01.json",
}


def load(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open(encoding="utf-8") as f:
        for text in f:
            yield json.loads(text)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def wait_at(value):
    check(value["function"] == "FUNC_LIB+105816", f'Not an original screen wait: +{value["pc"]}')
    return {
        "wait_pc": value["pc"], "stack_top_first": value["stack_top_first"],
        "call_return_pc": value["call_return_pc"], "after_cleanup_pc": value.get("after_cleanup_pc"),
        "behaviour": "G905 early return applies. Normal entry yields once before querying activity.",
    }


def verify_rule(original, current, proof):
    pc = current["pc"]
    cls = proof["category"]
    result = {"class": cls, "source_evidence_id": proof["id"], "first_wait_owner": proof["first_wait_owner"]}
    calls = {c["pc"]: c for c in original["calls"]}
    rets = {row[0] for row in original["local_branch_sites_pc_op_target"] if row[1] == 1}
    if cls == "sound_then_same_rule_wait":
        sound = calls[proof["sound_call"]]
        check(sound["function"] == "FUNC_LIB+130904", f"Sound follower changed: {original['scene']} +{pc}")
        result.update({"sound": {"pc": sound["pc"], "asset": proof["sound_asset"],
                                 "formal_use_ids": sound.get("use_ids", []),
                                 "origin_stack_top_first": sound["stack_top_first"]},
                       "screen_wait": wait_at(calls[proof["wait"]["pc"]])})
    elif cls == "dialogue_control_before_any_rule_wait":
        submit, text_wait = proof["dialogue_submit"], proof["dialogue_call"]
        check(calls[submit]["function"] == "H462" and calls[text_wait]["function"] == "FUNC_LIB+11324",
              f"Dialogue follower changes: {original['scene']} +{pc}")
        zero = dict(proof["zero_ret"])
        wait = zero.pop("immediate_rule_wait")
        normal = {
            "cleanup_in_func_lib": zero["direct_normal_cleanup"],
            "caller_resume_pc": zero["caller_resume"], "next_original_boundary": zero["next_boundary"],
            "screen_wait": wait_at(calls[wait["pc"]]) if wait else None,
        }
        nonzero = proof["nonzero_ret"]
        check(nonzero["outer_ret"] in rets, f"Nonzero parent RET moved: {original['scene']} +{pc}")
        result.update({
            "dialogue": {"h462_pc": submit, "wrapper_pc": text_wait, "wrapper_stack": calls[text_wait]["stack_top_first"],
                         "before_dialogue": proof["prelude"], "prelude_sound": proof["prelude_sound"]},
            "normal_return": normal, "nonzero_return": {
                **nonzero, "local_later_wait_bypassed": True, "active_transition_can_remain": True
            },
        })
    elif cls == "replacement_without_own_wait":
        next_ = proof["next_transition"]
        active = calls[next_["pc"]]
        check(active["function"] == f'FUNC_LIB+{next_["wrapper"]}', f"Next transition producer changed: {original['scene']} +{pc}")
        end = proof["wait"]["pc"]
        between = [{"pc": r["pc"], "function": r["function"], "stack_top_first": r["stack_top_first"]}
                   for r in original["calls"] if pc < r["pc"] < end]
        local_writes = [r for r in original["global_writes_pc_var_value"] if pc < r[0] < end]
        if original["scene"] == "s03_13c.sob":
            check(local_writes == [[9540, 241, 1]] and next_["args"] == [1000, 48, 500],
                  "Named second transition and G241 write differ")
        result.update({
            "second_producer": {**next_, "stack_top_first": active["stack_top_first"]},
            "between_original_calls": between, "intervening_direct_global_writes": local_writes,
            "second_screen_wait": wait_at(calls[end]), "first_has_own_local_wait": False,
            "prior_effect_close_options": proof["prior_effect_close_options"],
        })
    else:
        raise ValueError(f"Unknown original rule follower classification: {cls}")
    return result


def seen_next(original, indices, pc):
    calls = original["calls"]
    j = indices[pc] + 1
    if j >= len(calls):
        return None, []
    candidate = calls[j]
    edges = [b for b in original["local_branch_sites_pc_op_target"] if pc < b[0] < candidate["pc"]]
    return candidate, edges


def build():
    base_manifest = load(PATHS["ot_original_calls"])
    common_manifest = load(PATHS["common_set"])
    check(digest(PATHS["common_sites"]) == common_manifest["files"]["换面用点.jsonl"], "Common transition input differs")
    known = {}
    for item in load(PATHS["rule_followers"])["sites"]:
        known[(item["module"], item["pc"])] = item
    by_scene = defaultdict(list)
    for r in rows(PATHS["common_sites"]):
        if r["fn_lib_entry"] == 108908:
            by_scene[r["scene"]].append(r)
    audit = Counter()
    output = []
    for scene, sites in by_scene.items():
        filename = f"各场/{Path(scene).stem}.json"
        path = OT / filename
        check(digest(path) == base_manifest["fingerprints"][filename], f"Frozen source calls changed: {scene}")
        original = load(path)
        indices = {c["pc"]: i for i, c in enumerate(original["calls"])}
        for item in sites:
            pc = item["pc"]
            key = (scene, pc)
            direct, edges = seen_next(original, indices, pc)
            rule = item["kind_in_ordinary_animation"] == "rule"
            if key in known:
                proof = known.pop(key)
                check(rule and item["source_sha256"] == proof["sob_sha256"], f"Rule variant provenance differs: {scene} +{pc}")
                consequence = verify_rule(original, item, proof)
            elif rule:
                check(direct and not edges and direct["pc"] == item["first_followup"]["pc"],
                      f"Immediate rule wait not local fallthrough: {scene} +{pc}")
                consequence = {"class": "immediate_rule_wait", "screen_wait": wait_at(direct)}
            elif direct and direct["function"] == "FUNC_LIB+105816" and not edges:
                consequence = {"class": "immediate_cross_wait", "screen_wait": wait_at(direct)}
            else:
                consequence = {
                    "class": "cross_without_immediate_local_wait",
                    "next_named_call_by_address": {"pc": direct["pc"], "function": direct["function"]} if direct else None,
                    "intervening_branch_or_ret": edges,
                    "known_local_wait_at_this_call": None,
                }
            audit[consequence["class"]] += 1
            output.append({
                "source": "OT", "scene": scene, "source_sha256": item["source_sha256"], "pc": pc,
                "kind_in_ordinary_animation": item["kind_in_ordinary_animation"],
                "producer": {"helper": 108908, "duration_word_ms": item["duration_word_ms"],
                             "selector": item["selector"], "rule_edge_width_word": item["rule_edge_width_word"],
                             "gate": "G905, original fast flags and acknowledged input apply"},
                "continuation": consequence,
            })
    expected = {"immediate_cross_wait": 619, "cross_without_immediate_local_wait": 1282,
                "immediate_rule_wait": 1074, "sound_then_same_rule_wait": 49,
                "dialogue_control_before_any_rule_wait": 90, "replacement_without_own_wait": 2}
    check(not known and audit == expected, f"Continuation scope differs: {audit}; missing {len(known)}")
    dialogue = [r["continuation"] for r in output if r["continuation"]["class"] == "dialogue_control_before_any_rule_wait"]
    count_with_wait = sum(r["normal_return"]["screen_wait"] is not None for r in dialogue)
    check(count_with_wait == 60, "Original 60/30 dialogue continuation split differs")
    records = "".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in output)
    manifest = {
        "schema": "vn-ot-common-transition-followup/1", "version": "ot-common-transition-followup-r01",
        "inputs": {key: {"file": path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.as_posix(),
                         "sha256": digest(path)} for key, path in PATHS.items()},
        "groups": dict(audit), "dialogue_normal_return_with_wait": 60, "dialogue_normal_return_other": 30,
        "files": {"续行.jsonl": sha256(records.encode("utf-8")).hexdigest()}
    }
    return manifest, {"续行.jsonl": records, "版本.json": json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    manifest, files = build()
    for name, content in files.items():
        path = HERE / name
        data = content.encode("utf-8")
        if args.write:
            path.write_bytes(data)
        else:
            check(path.is_file() and path.read_bytes() == data, f"Frozen output differs: {name}")
    print(json.dumps(manifest["groups"], ensure_ascii=False))


if __name__ == "__main__":
    main()
