"""核验 OT 共用转场的原压字，并列出系统原位的后续取证优先级。"""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import runpy


HERE = Path(__file__).resolve().parent
OT = HERE.parent
ROOT = OT.parents[6]
OLD = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
INPUTS = {
    "chapter": OT / "第一章-r03/版本.json",
    "calls_r01": OT / "版本-r01.json",
    "common_callers": OLD / "sol-3126-ot-shared-call-108908/callers-r01.json",
    "common_control": OLD / "sol-3126-ot-shared-call-108908/original-branches-r04.json",
    "distinct_followers": OLD / "sol-3136-ot-transition-followers/followers-r02.json",
    "rule_wait": OLD / "sol-3131-ot-rule-transition/source-wait-r01.json",
    "pure_and_scroll": OLD / "sol-3148-ot-multistage-scene-change/source-index-r01.json",
    "pure_and_scroll_samples": OLD / "sol-3148-ot-multistage-scene-change/original-composed-r02.json",
    "fog_draw": OLD / "sol-3116-ot-layer-binding/h214-r02-context-exchange/source-exchange-r01.json",
}
HELPERS = {
    108908: "shared_named_cross_or_rule",
    106396: "black_cross",
    106844: "white_cross",
    110240: "scroll",
}
TRIAGE = {
    "main.sob": "开局、寻档与换场",
    "gameinit.sob": "开局、寻档与换场",
    "gamereset.sob": "开局、寻档与换场",
    "advinit.sob": "开局、寻档与换场",
    "op.sob": "开局、寻档与换场",
    "movieplay.sob": "开局、寻档与换场",
    "title.sob": "开局、寻档与换场",
    "title2.sob": "开局、寻档与换场",
    "saveload.sob": "会打断或恢复剧情的操作",
    "history.sob": "会打断或恢复剧情的操作",
    "scskip.sob": "会打断或恢复剧情的操作",
    "ssskip.sob": "会打断或恢复剧情的操作",
    "func_lib.sob": "共用服务，先核调用前史",
}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def hash_file(path):
    return sha256(path.read_bytes()).hexdigest()


def reference(path):
    return str(path.relative_to(ROOT)).replace("\\", "/") if path.is_relative_to(ROOT) else path.as_posix()


def check(condition, problem):
    if not condition:
        raise ValueError(problem)


def priority(scene):
    if scene in TRIAGE:
        return TRIAGE[scene]
    if scene.startswith("config"):
        return "配置及原按键和开关"
    return "专用界面与其他服务"


def index_manifest():
    manifest = read(INPUTS["calls_r01"])
    transition = {}
    unknown = []
    r03_known = {}
    for row in read(INPUTS["chapter"])["scenes"]:
        path = INPUTS["chapter"].parent / row["machine"]
        package = read(path)
        for key in ("supplemental_original_service_sites", "native_service_partial_boundaries"):
            for pc in package[key]:
                r03_known[(package["scene"], int(pc))] = (
                    "当期有界原脚本证" if key == "supplemental_original_service_sites" else "当期有部分原生证")
    for path in sorted((OT / "各场").glob("*.json")):
        key = f"各场/{path.name}"
        raw = path.read_bytes()
        check(sha256(raw).hexdigest() == manifest["fingerprints"][key], f"Base scene differs: {path.name}")
        data = json.loads(raw)
        scene = data["scene"]
        for call in data["calls"]:
            call_name = call["function"]
            pc = call["pc"]
            origin = (scene, pc)
            if call_name and call_name.startswith("FUNC_LIB+"):
                entry = int(call_name.split("+")[1])
                if entry in HELPERS:
                    transition[origin] = (entry, call, data["source_sha256"])
            if call["grade"] != "source_site_only":
                continue
            if call_name and call_name.startswith("LOCAL+"):
                mechanism = f"{scene}/{call_name}"
            else:
                mechanism = call_name
            unknown.append({
                "source": "OT", "scene": scene, "coordinate": "SOB_CODE", "pc": pc,
                "source_sha256": data["source_sha256"], "source_role": data["source_role"],
                "function": call_name, "mechanism_key": mechanism, "priority": priority(scene),
                "stack_top_first": call["stack_top_first"], "return_pc": call["call_return_pc"],
                "asset_use_ids": call.get("use_ids", []),
                "status": r03_known.get(origin, "按当前服务资料复核"),
                "window_observation": "unknown",
            })
    check(len(unknown) == 2200 and {u["source_role"] for u in unknown} == {"system_code"}, "OT unknown corpus differs")
    return transition, unknown


def compile_transitions(base):
    shared = read(INPUTS["common_callers"])["sites"]
    special = read(INPUTS["pure_and_scroll"])["groups"]
    followers = {r["id"]: r for r in read(INPUTS["distinct_followers"])["sites"]}
    waits = set(read(INPUTS["rule_wait"])["census"]["waits"])
    site_results = []
    for site in shared:
        module, pc = site["module"], site["pc"]
        entry, call, source = base.pop((module, pc))
        duration, selector, width = site["raw_literals"]
        check(entry == 108908 and source == site["sha256"] and call["stack_top_first"] == [width, selector, duration],
              f"Raw +108908 input mismatch: {module} +{pc}")
        rule = selector != 0xFFFFFFFF
        row = {
            "source": "OT", "scene": module, "coordinate": "SOB_CODE", "pc": pc, "source_sha256": source,
            "fn_lib_entry": entry, "kind_in_ordinary_animation": "rule" if rule else "cross",
            "push_order": [duration, selector, width], "duration_word_ms": duration,
            "animated_ms_with_zero_default": duration or 1000,
            "selector": selector, "rule_edge_width_word": width,
            "rule_width_with_zero_default": (width or 32) if rule else None,
            "wait_nearby_candidate": site["wait_file_candidate"],
            "static_reachability": site["reachability"], "analysis_limit": site["analysis_limit"],
            "source_basis": "common_callers",
        }
        if site["id"] in waits:
            check(rule and site["id"] not in followers, f"Conflicting original wait evidence: {module} +{pc}")
            row["first_followup"] = {"class": "immediate_rule_wait", "pc": site["wait_file_candidate"]}
        if site["id"] in followers:
            follow = followers[site["id"]]
            check(rule and follow["sob_sha256"] == source, f"Followers source mismatch: {module} +{pc}")
            row["first_followup"] = {"class": follow["category"], "wait": follow.get("wait"),
                                      "first_wait_owner": follow.get("first_wait_owner")}
        site_results.append(row)
    for label, group in special.items():
        for site in group["caller_sites"]:
            module, pc = site["module"], site["scene_call"]
            entry, call, source = base.pop((module, pc))
            words = call["stack_top_first"]
            check(entry == site["entry"] and source == site["source_sha256"] and words == site["words_top_first"],
                  f"Raw +{entry} input mismatch: {module} +{pc}")
            row = {
                "source": "OT", "scene": module, "coordinate": "SOB_CODE", "pc": pc, "source_sha256": source,
                "fn_lib_entry": entry, "kind_in_ordinary_animation": label, "stack_top_first": words,
                "next_static_fallthrough": site["local_fallthrough"], "after_local_wait": site["after_local_wait"],
                "source_basis": "pure_and_scroll",
            }
            if label == "scroll":
                row["original_scroll_direction_word"] = words[1]
                row["duration_word_ms"] = words[2]
            else:
                row["duration_word_ms"] = words[0]
                row["animated_ms_with_zero_default"] = words[0] or 1000
            site_results.append(row)
    check(not base and len(site_results) == 3758, f"Unmatched base transition sites: {sorted(base)[:5]}")
    return sorted(site_results, key=lambda row: (row["scene"], row["pc"]))


def gen():
    base, unknown = index_manifest()
    rows = compile_transitions(base)
    names = {
        "换面用点.jsonl": rows,
        "系统原位待核.jsonl": unknown,
    }
    strings = {name: "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in subset)
               for name, subset in names.items()}
    inventory = {
        "schema": "vn-ot-common-transition-r01",
        "source": "OT",
        "inputs": {key: {"file": reference(path), "sha256": hash_file(path)} for key, path in INPUTS.items()},
        "common_animated": {
            "restoration_path": "G905 and per-wrapper gate",
            "script_slot_swap": {"present_helper": 105280, "call_pc": 105300, "helper": 163864,
                                 "g820_slice": [167388, 167548], "trigger": "after original factory registers effect"},
            "physical_swap": "Ordinary time-based completion switches DrawContext in last frame. Original forced completion may end earlier.",
            "effect_gate_immediate": "F105604 uses H250 and F163864 in same original helper without registering animated effect",
            "chapter_r03": "s01_01a.sob +772 and +5828 are distinct worked examples",
        },
        "counts": dict(Counter(row["kind_in_ordinary_animation"] for row in rows)),
        "static_caller_modules": len({r["scene"] for r in rows}),
        "unknown_priority": dict(Counter(row["priority"] for row in unknown)),
        "unknown_status": dict(Counter(row["status"] for row in unknown)),
        "top_unknown_mechanisms": Counter(row["mechanism_key"] for row in unknown if row["status"] == "按当前服务资料复核").most_common(30),
        "limits": [
            "Original locations and shared entry preconditions only. Do not infer that a site is triggered on a given playthrough.",
            "Other rule/strip helpers are outside this family cut. A nearby candidate is not a wait-owner proof.",
            "System priorities indicate player impact and activated menu context. They aren't verified runtime reach or implemented behavior.",
        ],
        "files": {name: sha256(content.encode("utf-8")).hexdigest() for name, content in strings.items()},
    }
    strings["版本.json"] = json.dumps(inventory, ensure_ascii=False, indent=2) + "\n"
    return inventory, strings


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    inventory, files = gen()
    for name, content in files.items():
        target = HERE / name
        blob = content.encode("utf-8")
        if args.write:
            target.write_bytes(blob)
        else:
            check(target.is_file() and target.read_bytes() == blob, f"Frozen artifact differs: {name}")
    print(json.dumps({n: inventory[n] for n in ("counts", "static_caller_modules", "unknown_priority", "unknown_status")},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
