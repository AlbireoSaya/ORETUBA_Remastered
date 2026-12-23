"""Build the supplemental, source-qualified film and credit contracts against r07."""

import hashlib
import argparse
import json
from pathlib import Path
import sqlite3
import sys
from contextlib import closing


HERE = Path(__file__).resolve().parent
STORY = HERE.parent
WORKSPACE = HERE.parents[5]
EVIDENCE = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
R07 = STORY / "执行稿/r07/manifest.json"
SCOPE = STORY.parent.parent / "游戏资源库/收录范围/场景.jsonl"
INDEX = WORKSPACE / "工具/五源素材索引/asset-index.sqlite3"
TREE = "33e1cf6fdb00ec4828614aa635315916ecc76a43721e04d3a7936a723786f355"
NP = "np-v101-bgi1539:data01100.arc:"
INPUTS = {}


def jsonfile(path):
    raw = path.read_bytes()
    INPUTS[str(path)] = hashlib.sha256(raw).hexdigest()
    return json.loads(raw)


def jsonl(path):
    raw = path.read_bytes()
    INPUTS[str(path)] = hashlib.sha256(raw).hexdigest()
    return [json.loads(line) for line in raw.splitlines() if line.strip()]


def point(source, scene, coordinate, site):
    return {"source": source, "scene": scene, "coordinate": coordinate, "site": site}


def state_equals(field, value):
    return {"op": "eq", "field": field, "value": value}


def movie_use(db, use_id):
    row = db.execute("SELECT source, scene, site_json, asset_key, record_json FROM asset_use WHERE use_id=? AND kind='video' AND resolved=1", (use_id,)).fetchone()
    assert row, use_id
    source, scene, site, key, raw = row
    asset = db.execute("SELECT raw_sha256 FROM asset WHERE source=? AND asset_key=?", (source, key)).fetchone()
    return {"source": source, "scene": scene, "site": json.loads(site), "asset_key": key, "use_id": use_id,
            "raw_sha256": asset[0], "original_use": json.loads(raw)}


def music_use(db, source, scene, key):
    row = db.execute("SELECT use_id,site_json FROM asset_use WHERE source=? AND scene=? AND asset_key=? AND resolved=1 ORDER BY use_id LIMIT 1", (source, scene, key)).fetchone()
    assert row, (source, scene, key)
    return {"source": source, "scene": scene, "asset_key": key, "use_id": row[0], "site": json.loads(row[1])}


def policy(inputs=None, repeat=None, start_writes=None, complete_writes=None):
    return {"input": inputs or [], "repeat_input": repeat or [], "start_writes": start_writes or [],
            "complete_writes": complete_writes or []}


def original_presentation(source, scene, coordinate, site, media, resume, **extras):
    return {"trigger": point(source, scene, coordinate, site), "media": media, "resume": resume,
            "scope": "product", "mode": "movie", "occurrence": "once_per_native_visit",
            "predicates": [], "requires": [], "policy": policy(), **extras}


def build(db):
    flow = STORY / "流程图"
    exact_op = jsonl(flow / "入口和已证场尾.jsonl")[0]["exit"]
    pc_tails = {row["scene"]: row["exit"] for row in jsonl(flow / "OT原片尾控制.jsonl")}
    ot_raw = jsonfile(EVIDENCE / "sol-3124-ot-startup/source-movie-r01.json")
    pc = jsonfile(EVIDENCE / "sol-3195-ot-original-credits/source-credits-r01.json")
    comparison = jsonfile(EVIDENCE / "network-20261121/original-credits-three-versions-r01.json")
    psv = jsonfile(EVIDENCE / "otv-20261121/source-movie-ending-full-r01/census-r02.json")
    np = jsonfile(EVIDENCE / "np-20261121-ending/movie-original-r01/original-movie-facts.json")
    ota_review = EVIDENCE / "ota-reviews-3210/3218-original-boundaries-r03/review.md"
    ota_credits_review = EVIDENCE / "ota-reviews-3210/3220-presentation-r03/review.md"
    otr_review = EVIDENCE / "otr-20261121/review/source-media-r01/review.md"
    np_roll = EVIDENCE / "np-20261121-ending/roll_source_r01/DELIVERY-roll-r01.md"
    for path in (ota_review, ota_credits_review, otr_review, np_roll):
        INPUTS[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
    assert exact_op["args"]["movie"]["parent_resume_offset"] == 784
    assert ot_raw["cases"]["enabled"]["stop"]["site"] == ["s01_01a", 0]
    source_script = WORKSPACE / "工程/我们没有翅膀/解包/SCRIPT/s04_06j2.sob"
    sys.path.insert(0, str(HERE.parents[3] / "编程组/原作语义"))
    from source_ir import decode, parse_container

    script_bytes = source_script.read_bytes()
    INPUTS[str(source_script)] = hashlib.sha256(script_bytes).hexdigest()
    source_module = parse_container(script_bytes, source_script.name)
    decode(source_module)
    op2_ops = {item["codeoffset"]: item["op"] for item in source_module["items"]}
    assert {pc: op2_ops[pc] for pc in (2628, 2692, 2724, 2752, 2804, 2856, 2900, 2924)} == {
        2628: 32, 2692: 31, 2724: 5, 2752: 31, 2804: 5, 2856: 31, 2900: 5, 2924: 1,
    }
    op = {}
    for id_, scene, use, at, resume, seen, next_scene in (
        ("ot.op1", "s00_00.sob", 4946, 756, 784, 0, "s01_01a.sob"),
        ("ot.op2", "s04_06j2.sob", 50760, 2724, 2752, 1, "s04_07a.sob"),
    ):
        row = original_presentation("OT", scene, "SOB_CODE", at, movie_use(db, use), point("OT", scene, "SOB_CODE", resume),
            before_r07_step=exact_op["id"] if seen == 0 else "OT:s04_06j2.sob@SOB_CODE:2900:jump:OT:s04_07a.sob",
            after_resume={"source": "OT", "scene": next_scene},
            predicates=[state_equals("G905", 0), {"op": "and_nonzero", "fields": ["H5(4)", "H9(6,4)"]}],
            disabled_resume_reason="native_gate", matched_resolver=exact_op["resolver"] if seen == 0 else None,
            native_open_error_allowed=True, early_bypass_field="G905",
            requires=["animated_op_child_returned"] if seen == 0 else ["parent_prefix_completed"],
            playback={"owner": "movieplay.sob", "child_open": 1316, "child_ret": 3144, "selector": {"global": 912, "index": 0, "value": seen},
                      "canvas": [800, 600], "embedded_audio": True, "input_seen_field": f"G0[{seen}]",
                      "editorial_media_origin": "用户指定最终字幕 OT2 制作版，与 PSV OP02 存在相近镜头但保留 OT 原资源键" if seen == 1 else "用户指定最终字幕 OT1 制作版"},
            policy=policy(["esc_edge"], ["logical_ok_edge", "logical_cancel_edge", "left_edge", "right_edge"],
                complete_writes=[{"bank": "G0", "index": seen, "value": 1, "when": ["ended", "skipped", "setting_off", "native_open_error"]}]),
            resume_source=exact_op["args"]["resumed_source"] if seen == 0 else {
                "G708_write": 2752, "H57": 2804, "G912_clear": 2856, "H1": 2900, "RET": 2924,
            },
            evidence=["sol-3124-ot-startup/source-movie-r01.json", "固定 r07 场尾与原 SOB 调用位置"])
        op[id_] = row
    op["ota.op"] = original_presentation("OTA", "50_1", "TOB_FILE", 31482, movie_use(db, 82041),
        point("OTA", "50_1", "TOB_FILE", 31611), matched_resolver="ota.control_at",
        native_open_error_allowed=True,
        requires=["parent_prefix_completed"], predicates=[state_equals("G267", 0), state_equals("original_movie_settings_allowed", True)],
        gate_rejections=[{"field": "G267", "resume": point("OTA", "50_1", "TOB_FILE", 31468), "reason": "original_mode_return"}],
        playback={"owner": "movieplay.sob", "embedded_audio": True, "input_seen_field": "V25", "child_start_wait": 1972,
                  "child_cleanup_yield": 3040, "child_ret": 3064, "parent_mode": 2},
        policy=policy(["esc_native_query_edge"], ["logical_bucket4_edge", "logical_bucket5_edge", "auto", "skip"],
            complete_writes=[{"bank": "V25", "value": 1, "when": ["ended", "skipped", "setting_off", "native_open_error"]}]),
        evidence=[str(ota_review), "50_1 原 @31315 后写 G249=1，且不同于 V25"])
    assert ["makerlogo", 1276, 639] in np["movie_and_wait_bcs_sites"]
    for id_, at, wait, use, gate in (("np.logo", 668, 1012, 725839, []), ("np.op", 1252, 1276, 725843, [state_equals("flag1910", 0)])):
        op[id_] = original_presentation("NP", NP + "makerlogo", "BCS_CODE", at, movie_use(db, use),
            point("NP", NP + "makerlogo", "BCS_CODE", wait), scope="conditional_system_entry",
            requires=["original_np_startup_owner"], predicates=gate,
            use_original_non_taken_branch=True,
            playback={"owner": "scrgrp3/moviemngr", "layout": "movie_background", "original_slot": 128,
                      "embedded_audio": id_ == "np.op", "se_code": 604 if id_ == "np.logo" else None,
                      "independent_se": music_use(db, "NP", NP + "makerlogo", "np-v101-bgi1539:data03100.arc:678") if id_ == "np.logo" else None,
                      "wait_graph": "27F(1)", "wait_returns": {"normal":1,"early_or_no_deadline":0},
                      "resume_is_original_wait": True, "start_requires_graph92_f2_zero": True},
            policy=policy(["original_0x720_or_aux", "original_word494"]),
            evidence=["np-20261121-ending/movie-original-r01/original-movie-facts.json"])
    psv_contexts = {x["scene"]: x for x in psv["movieContexts"]}
    for scene, use_id in (("P01_01D", 558105), ("P02_01E", 559037), ("P03_01D", 560110)):
        item = psv_contexts[scene]
        use = movie_use(db, use_id)
        op[f"otv.op3.{scene}"] = original_presentation("OTV", scene, "PSV_TASK", item["task"], use,
            point("OTV", scene, "PSV_TASK", item["after"][0]), scope="out_of_product_reference", requires=["prelude_original_owner"],
            playback={"embedded_audio": True, "input_seen_field": "MovieViewed[11]", "input_seen_rule": "equals_one", "cue": 11, "parameters": item["fields"]},
            after_resume=[task for task in item["near"] if task["line"] > use["original_use"]["line"]],
            policy=policy([], ["start_edge"], start_writes=[{"bank": "MovieViewed", "index": 11, "value": 1}]),
            evidence=["otv-20261121/source-movie-ending-full-r01/census-r02.json"])
    op["otv.op3.gallery"] = original_presentation("OTV", "@system/movie-gallery", "PSV_GALLERY", "0x81081126/row/3",
        movie_use(db, 652123), {"source": "OTV", "scene": "@system/movie-gallery", "return_to": "same_gallery_owner"},
        scope="out_of_product_reference", requires=["original_gallery_selected_row_3", "media_idle"],
        predicates=[state_equals("MovieViewed[11]", 1)], playback={"cue": 11, "embedded_audio": True},
        evidence=["五源素材索引 use_id 652123，现产品范围只供原作查阅"])
    item = psv_contexts["M09_01"]
    op["otv.misaki.ed"] = original_presentation("OTV", "M09_01", "PSV_BYTE", 147019, movie_use(db, 556880),
        point("OTV", "M09_01", "PSV_TASK", "Task6400"), matched_resolver="otv.misaki_next",
        requires=["native_movie_start_task_reached"], predicates=[state_equals("scene_jump_bypassed", False)],
        use_original_non_taken_branch=True,
        playback={"embedded_audio": True, "cue": 7, "input_seen_field": "MovieViewed[7]", "input_seen_rule": "equals_one",
                  "start_async": True, "wait_fence": point("OTV", "M09_01", "PSV_BYTE", 147530),
                  "parameters": item["fields"], "observed_task_chain": item["stopPair"]},
        policy=policy([], ["start_edge"], start_writes=[{"bank": "MovieViewed", "index": 7, "value": 1}]),
        after_resume={"source": "OTV", "scene": "M09_02", "task": "Task6420"},
        evidence=["otv-20261121/source-movie-ending-full-r01/census-r02.json", "G05 r07 native movie.start/stop"])
    psv_ed_uses = {"S01_15B": 581238, "S01_17A": 581531, "S02_15C": 598892, "S03_21C": 633470,
                   "S03C_19A": 609162, "S04_27A": 651812}
    for row in comparison["rows"]:
        scene = row["scene"]
        if scene not in psv_ed_uses:
            continue
        source = row["OTV"]
        item = psv_contexts[scene]
        use = movie_use(db, psv_ed_uses[scene])
        cue = use["original_use"]["cue"]
        op[f"otv.ed.reference.{scene}"] = original_presentation("OTV", scene, "PSV_TASK", item["task"], use,
            point("OTV", scene, "PSV_TASK", item["stopPair"]["after_stop"]["task"]), scope="out_of_product_reference",
            playback={"cue": cue, "embedded_audio": True, "input_seen_field": f"MovieViewed[{cue}]", "input_seen_rule": "equals_one",
                      "wait_fence": point("OTV", scene, "PSV_TASK", item["stopPair"]["stop"]["task"]),
                      "parameters": item["fields"], "original_chain": source["chain"]},
            policy=policy([], ["start_edge"], start_writes=[{"bank": "MovieViewed", "index": cue, "value": 1}]),
            after_resume={"source": "OTV", "scene": source["named_scene"]},
            evidence=["network-20261121/original-credits-three-versions-r01.json"])
    for credit in pc["routes"]:
        parent, present = credit["parent"], credit["presentation"]
        scene, reel = parent["parent"], credit["credits_module"]
        tail = pc_tails[scene]
        psv_scene = scene.removesuffix(".sob").upper()
        asset = movie_use(db, psv_ed_uses[psv_scene]) if psv_scene != "S02_15C" else None
        op[f"ot.credits.{reel.removesuffix('.sob')}"] = original_presentation("OT", scene, "SOB_CODE", parent["call_pc"], None,
            point("OT", scene, "SOB_CODE", parent["mark"]["pc"]), mode="native_credits", matched_resolver=tail["resolver"],
            predicates=[state_equals("G905", 0)], requires=["parent_prefix_completed"], completion_owned_by_native=True,
            native_boundary=point("OT", reel, "SOB_CODE", present["ret_pc"]),
            playback={"input_seen_field": f"G7[{present['natural_mark']['index']}]", "program": credit,
                      "music": music_use(db, "OT", reel, f"OT:BGM.LPK/bgm{present['start_bgm']['id']}.ogg"),
                      "tail_guard": "visual complete then inspect both BGM slots under original elapsed versus length+1000ms"},
            adapters=[{"id": "same_character_subtitled_ed", "activation": "explicit_product_selection", "media": asset,
                       "mixed_native_credits_audio": False}] if asset else [],
            policy=policy(["esc_edge"], ["logical_ok_edge", "logical_cancel_edge", "left_edge", "right_edge"]),
            after_resume=tail["args"]["parent_resume"], evidence=["sol-3195-ot-original-credits/source-credits-r01.json"])
    ai = next(row["OTR"] for row in comparison["rows"] if row["scene"] == "S03C_19A")
    op["otr.credits.sr_05"] = original_presentation("OTR", "s03c_19a.tob", "TOB_FILE", ai["call_expr"], None,
        point("OTR", "s03c_19a.tob", "TOB_FILE", ai["return_writes"][0]), mode="native_credits",
        matched_resolver="otr.ai_19a_after_sr05", requires=["parent_prefix_completed"], completion_owned_by_native=True,
        native_boundary=point("OTR", "s03c_19a.tob", "TOB_FILE", ai["return_writes"][0]),
        playback={"owner": "sr_05.sob", "music": music_use(db, "OTR", "sr_05.sob", "OTR:bgm.lpk:bgm95.ogg"),
                      "input_seen_field": "G0[10]+20", "visual_canvas": [800, 600], "source_program": ai},
        adapters=[{"id": "same_character_subtitled_ed", "activation": "explicit_product_selection",
                   "media": movie_use(db, 609162), "mixed_native_credits_audio": False}],
        policy=policy(["esc_edge"], ["logical_ok_edge", "logical_cancel_edge", "left_edge", "right_edge"]),
        after_resume={"write": ai["return_writes"], "next_at": ai["next_at"], "scene": ai["named_scene"]}, evidence=[str(otr_review)])
    op["ota.credits.24_5b"] = original_presentation("OTA", "24_5b", "TOB_FILE", 10467, None,
        point("OTA", "24_5b", "TOB_FILE", 10673), mode="native_credits", matched_resolver="ota.control_at",
        predicates=[state_equals("G0[26]", 0)], completion_owned_by_native=True,
        use_original_non_taken_branch=True,
        native_boundary=point("OTA", "24_5b", "TOB_FILE", 10673),
        playback={"owner": "func_lib.sob", "script": "SYS/SR.DAT", "music_request": "BGM102", "original_cross_ms": 1500,
                  "music": music_use(db, "OTA", "24_5b", "ota:bgm.lpk:bgm102.ogg"),
                  "child_calls": [22444, 19772], "parent_returns": [10513, 10553], "natural_or_first_cancel_writes": "G0[26]=1", "parent_end": 10698},
        policy=policy(["esc_native_query_edge"]), evidence=[str(ota_credits_review)])
    op["np.credits.end_oretuba"] = original_presentation("NP", NP + "end_oretuba", "BCS_CODE", 1048, None,
        point("NP", NP + "end_oretuba", "BCS_CODE", 0x670), mode="native_credits", matched_resolver="np.source_return.0",
        requires=["native_endroll_owner"], completion_owned_by_native=True,
        native_boundary=point("NP", NP + "end_oretuba", "BCS_CODE", 0x670),
        playback={"owner": "END_STAFF/Endroll1", "music": music_use(db, "NP", NP + "end_oretuba", "np-v101-bgi1539:data05100.arc:134"),
                  "roll_size": [421,6531], "roll_from": [-210,360,0], "roll_to": [-210,-6891,0], "roll_ms": 293800,
                  "first_view_after_image_wait": True, "seen_flag": 1921, "cancel_before_roll": "word494",
                  "after_wait": {"capture": "Graph90:05", "ticks": 1200},
                  "native_return_chain": [["end_oretuba", 0x330], ["a06_c0", 0x66c], ["framework", 0x1be4], ["start_oretuba", 0x21f8]]},
        evidence=[str(np_roll)])
    return op


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=HERE / "影片合同-r01.json")
    path = parser.parse_args().out
    manifest = jsonfile(R07)
    assert manifest["scene_tree_sha256"] == TREE
    scope = {(row["source"], row["scene"]): row["status"] for row in jsonl(SCOPE)}
    with closing(sqlite3.connect(INDEX.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        entries = build(db)
    scenes = {(row["source"], row["scene"]): row for row in manifest["scenes"]}
    for row in entries.values():
        trigger = row["trigger"]
        key = trigger["source"], trigger["scene"]
        expectation = {"product": "selected", "conditional_system_entry": "candidate", "out_of_product_reference": "excluded"}
        assert scope[key] == expectation[row["scope"]], (key, row["scope"], scope[key])
        if row["scope"] == "product":
            scene = jsonfile(R07.parent / scenes[key]["file"])
            if row.get("before_r07_step"):
                assert any(step["id"] == row["before_r07_step"] for step in scene["steps"]), key
            if row.get("matched_resolver"):
                assert scene["steps"][-1].get("resolver") == row["matched_resolver"], key
    out = {"schema": "vn-film-contract/1", "execution_tree_sha256": TREE, "inputs_sha256": INPUTS, "entries": entries}
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(out, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(f"{len(entries)} source-qualified contracts")


if __name__ == "__main__":
    main()
