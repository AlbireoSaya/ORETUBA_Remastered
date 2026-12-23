"""Resolve the short story's native handoffs against the installed steps and source anchor map."""

import argparse
from collections import Counter
from pathlib import Path
import json

from 复算短篇对账 import HERE, NATIVE, NP, ROOT, digest, json_lines, project_ref, read

ORIGINAL_REVIEW = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114/"
                       "np-20261121-review/branches-original-r01/review.md")
SOURCE_RULES = NATIVE / "原位语义规则.json"
ORIGINAL_INDEX = NATIVE / "逐场索引.jsonl"
R07 = NP / "np-r07-封口实录与勘误"
R06 = NP / "np-r06-续录与勘误"
SELECTION = "start_oretuba"
PLAYTHROUGH = ("a01_a0", "a01_b0", "a01_c0", "a02_a0", "a02_b0", "a03_a0", "a03_b0", "a04_a0")
OUTFITS = (
    (0, "ribbon", "a04_a1", 2364, 3868, "a06_b1", 7268, 2240, 0, 2020),
    (1, "cat_ears", "a04_a3", 2676, 4268, "a06_b2", 7580, 2668, 0, 2448),
    (2, "headdress", "a04_a2", 2988, 2512, "a06_b3", 7892, 2356, 0, 2136),
    (3, "nose_glasses", "a04_a4", 3300, 3356, "a06_b4", 8204, 1980, 1, 1760),
)


def by_tag():
    index = {path.stem: read(path) for path in (NATIVE / "各场").glob("*.json")}
    return {tag: {r["site"]["CODE"]: r for r in doc["sites"] if r["site"].get("CODE") is not None}
            for tag, doc in index.items()}


def native_anchor(tag, location, original):
    r = original[tag][location]
    return {"scene": tag, "site": r["site"], "operation": r["operation"], "use_ids": r["resource_use_ids"]}


def chapter_call(tag, site, original):
    r = original[SELECTION][site]
    assert r["rule"] == "chapter_call" and r["encoded_push_order"][0].lower() == tag
    return {"callee": tag, "site": r["site"], "native_arguments": r["encoded_push_order"], "resume": r["continuation"]["lexical"]}


def route_matrix(original):
    main = original[SELECTION]
    for read_code, then in ((2136, "np.op.0E1"), (2148, "np.op.0E0"), (7100, "np.op.0E1")):
        assert main[read_code]["operation"] == then
    choice = main[2060]["continuation"]["choice"]
    assert tuple(choice["targets"]) == tuple(r[2] for r in OUTFITS)
    assert tuple(choice["options"]) == tuple(r[1] for r in OUTFITS)
    outfits = []
    for value, label, early, early_call, early_ret, final, final_call, final_ret, lane, lane_fade in OUTFITS:
        early_end = native_anchor(early, early_ret, original)
        final_end = native_anchor(final, final_ret, original)
        assert early_end["operation"] == final_end["operation"] == "np.op.01B"
        assert original[final][lane_fade]["encoded_push_order"][:2] == [lane, 300]
        outfits.append({
            "row": value, "option": label, "persistent_work1_value": value,
            "early_variant": {"parent_call": chapter_call(early, early_call, original), "return": early_end},
            "late_variant": {"parent_call": chapter_call(final, final_call, original), "return": final_end,
                             "outgoing_music_fade": native_anchor(final, lane_fade, original), "outgoing_music_logical_lane": lane},
        })
    direct_b = [chapter_call("a05_b0", 4236, original), chapter_call("a05_b1", 4432, original)]
    direct_c = [chapter_call("a05_c0", 4800, original), chapter_call("a05_c1", 4996, original)]
    for code in (5516, 6300):
        assert main[code]["continuation"]["choice"]["targets"] == ["goto start code0x1004", "goto start code0x1238"]
    return {
        "source_of_branch_proof": {"path": ORIGINAL_REVIEW.as_posix(), "sha256": digest(ORIGINAL_REVIEW)},
        "confirmed_stock_window_so_far": list(PLAYTHROUGH),
        "natural_follow_up_start": {"slot": "NavelPlus001.sud", "scene": "a04_a0", "CODE": 6996, "FILE": 7060,
                                    "first_step": "confirm LOAD and match same original nameplate, line, picture and audible state"},
        "outfit_choice": choice,
        "original_state_flow": {"read_choice_work0": main[2136]["site"], "copy_to_work1": main[2148]["site"],
                                "choose_final_variant_from_work1": main[7100]["site"]},
        "outfits": outfits,
        "join_after_outfit": {"parent_call": chapter_call("a04_b0", 3620, original),
                              "input_state_must_be_preserved": ["work1", "active_eye_layer", "voice_and_se_lanes", "current_bgm_and_fades"],
                              "scene_reinitializes_at": [native_anchor("a04_b0", c, original) for c in (144, 280)]},
        "mid_choice": {"source": main[4000]["continuation"]["choice"], "B": direct_b, "C": direct_c,
                       "D": {"call": chapter_call("a05_d0", 5364, original), "secondary_choice": main[5516]["continuation"]["choice"]},
                       "E": {"call": chapter_call("a05_e0", 6148, original), "secondary_choice": main[6300]["continuation"]["choice"]},
                       "both_secondary_return_to_B_C": [4100, 4664]},
        "join_after_midnight": chapter_call("a06_a0", 7052, original),
        "join_after_outfit_finale": chapter_call("a06_c0", 8580, original),
        "join_scope": "shared program address; incoming graphical/audio objects and work1 can still differ",
        "normal_replay_factorization": {
            "outfit_times_mid_choice_edges": 24,
            "natural_anchor_run": ["slot-001 load", "one outfit", "A04_B0", "A05_A0", "one B/C route", "A06_A0",
                                   "matching A06_B branch", "A06_C0", "first staff roll", "title usable"],
            "separate_short_outfit_windows": ["choice through A04_A* to start of A04_B0",
                                             "A06_A0 return through matching A06_B* to the start of A06_C0"],
            "midnight_extra_windows": ["direct alternate B/C full branch body", "D0 and E0 through their separate choice",
                                       "check both rows in both D/E menus through the first corresponding B/C original cue"],
            "original_read_skip_prerequisites": ["natural chapter return or other documented read mark",
                                                 "confirm-skip enabled", "accept original Yes dialog",
                                                 "work1 and active audiovisual state demonstrably match at the rejoin"],
            "coverage_boundary": "branch factoring plans fieldwork; do not count unplayed combinations or skipped boundary states",
        },
    }


def focus_cases(original):
    scenes = {r["scene"].split(":")[-1]: r for r in json_lines(HERE / "逐场对照.jsonl")}
    indexed = {(r["scene"].split(":")[-1], r["source"].get("CODE")): r for r in json_lines(HERE / "原位差量.jsonl")}
    audio = read(HERE / "A04原画音与隔离档.json")
    receipts = {
        "r05_first_sound": project_ref(NP / "np-r05-原作实录/A01_B0首组画音复核.json"),
        "r06_a02": project_ref(R06 / "A02_B0六处原画音.json"),
        "r07_visual": project_ref(R07 / "画面阶段及原位.json"),
        "r06_bg63": project_ref(R06 / "A03_B0背景卷动实录.json"),
        "r08_a04_audio_save": project_ref(HERE / "A04原画音与隔离档.json"),
        "rules": project_ref(SOURCE_RULES),
        "dynamic_faces": project_ref(NP / "np-r04-动态同步脸/动态同步脸原位条件.jsonl"),
    }
    definitions = (
        ("a01-a0-bgm-pair", "a01_a0", (584,), ("bgmCue[0]",)),
        ("a01-b0-se-pair", "a01_b0", (280, 512), ("stage[0]", "bgmCue[0]")),
        ("a01-b0-missed-voice-face", "a01_b0", (1220, 1292, 1576, 1860, 30712), ("stage[3]", "stage[4]")),
        ("a01-b0-eye", "a01_b0", (22036, 22124, 22260, 22332), ("stage[31]",)),
        ("a02-b0-dynamic-and-paired-tracks", "a02_b0", (472, 2532, 2604, 3680, 11524, 11944, 23004), ()),
        ("a03-a0-play-once-and-nameplate", "a03_a0", (4844, 5040, 5124, 5196, 5400, 5472, 5528, 5612, 5684, 5740, 5824, 5896),
         ("bgmCue[1]", "stage[9]", "stage[10]", "stage[11]")),
        ("a03-a0-reused-text-anchor", "a03_a0", (2024, 29376, 29448), ()),
        ("a03-b0-opening", "a03_b0", (648, 788, 860, 1136, 1208), ("bgmCue[0]", "stage[2]")),
        ("a03-b0-eye-scroll", "a03_b0", (7320, 7408, 7520, 7608, 7704, 7776, 7848, 8588, 8660),
         ("bgmCue[1]", "stage[16]", "stage[17]")),
        ("a04-a0-old-order", "a04_a0", (280, 364, 436, 508, 724, 812, 1172, 1244, 4104, 4576),
         ("stage[0]", "stage[2]", "bgmCue[0]", "stage[11]")),
        ("a04-old-save-anchor", "a04_a0", (3064, 6648, 6924, 6996), ("stage[15]",)),
        ("a05-b0-persistent-sprite-motion", "a05_b0", (1388, 1460, 1532, 2044, 2516), ()),
        ("a06-a0-bg-scroll", "a06_a0", (280, 512, 928, 1800, 8240, 8516), ("bgmCue[0]",)),
        ("a06-credits-voice-and-return", "end_oretuba", (656, 816), ()),
    )
    cases = {}
    for name, scene, codes, fallbacks in definitions:
        r = {a["id"].split(":")[-1]: a for a in scenes[scene]["legacy_steps"]}
        assert all(n in r for n in fallbacks)
        clips = []
        for code in codes:
            record = indexed[scene, code]
            if record.get("host_side_table"):
                assert not record["host_side_table"]["in_default_steps"]
            clips.append(record)
        cases[name] = {"scene": scene, "original_anchors": clips,
                       "build16_relevant_legacy_steps": [{k: r[step][k] for k in ("id", "before_line_step", "command", "args", "lookup")}
                                                         for step in fallbacks]}
    b = cases["a03-a0-play-once-and-nameplate"]["original_anchors"]
    by_code = {r["source"]["CODE"]: r for r in b}
    assert all(by_code[c]["installed"]["lookup"]["path"] == by_code[5196]["installed"]["lookup"]["path"] for c in (5400, 5472))
    assert all(by_code[c]["source_voice_setup_use_id"] is None for c in (5400, 5472))
    assert indexed["a03_a0", 29376]["voice"]["name"] == "HIY30026"
    assert indexed["a03_a0", 29448]["installed"]["source_audio_file_matches"] is False
    assert indexed["a01_b0", 30712]["line_ref"]["original_speaker"] == "鷹志"
    assert indexed["a01_b0", 30712]["installed"]["speaker"] == "明日香"
    captures = read(R07 / "封口录像.json")
    return {
        "references": receipts, "focus": cases, "source_rules": {
            "paired_calls": {"music": 52, "stream_se": 5, "keep_same_logical_lane_and_engine_gate": True},
            "missing_voice": {"ordinary": 573, "ending": 1, "first_lookup_returns": 0,
                              "no_new_voice": True, "do_not_start_from_neighboring_line": True,
                              "existing_sounds_obey_original_tasks": True},
            "animation_and_wait": {"stateful_face": 336, "active_inheritance_no_file_reload": 44,
                                   "original_scroll_pause_is_separate": True},
            "restore": {"stock": "C5 extracts the last scenario record for exact source PRINT history; global read history is retained",
                        "build16": "default validates WSF bookmarks and restores legacy presentation snapshot; OT-only source repair bypasses NP",
                        "expected_migration_gate": ["source scene, exact CODE/FILE", "build/cue revision when present",
                                                    "current asset and lane/phase provenance", "matching native call/choice frame"],
                        "source_sud_is_not_a_wsf_input": True},
        },
        "sealed_original_recordings": [r["sha256"] for r in captures["original_recordings"]],
        "paired_capture_A04_gap_s": audio["sealed_a04"]["a_to_b_gap_s"],
        "route": route_matrix(original),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    result = focus_cases(by_tag())
    path = HERE / "原机制与路线差量.json"
    if args.write:
        with path.open("x", encoding="utf-8", newline="\n") as out:
            json.dump(result, out, ensure_ascii=False, indent=2)
            out.write("\n")
    else:
        assert read(path) == result
    print(path.name, digest(path))


if __name__ == "__main__":
    main()
