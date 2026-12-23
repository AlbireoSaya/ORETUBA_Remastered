"""Connect the music packet to the two required route traversals and existing runtime receipts."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from compile_bgm import HERE, FORMAL, ROOT, RELEASE, CANDIDATE, OT_R05, OTA, read, lines, hash_file, write_or_verify, check

OTA_COMPILED = HERE.with_name("OTA后日谈原作编译-r02")
OTA_R03_RECEIPT = CANDIDATE / "ota-compiled-route-evidence/candidate-r03/receipt.json"
OTA_R03_RELATION = CANDIDATE / "ota-compiled-route-evidence/windows-r03-source-comparison.json"
NATIVE_ROOT = ROOT / "临时/FIVE-SEM-20261128-godot-cues/ot-original-capture-r01/ot-jp-original/natural-r05-classroom"
NAVIGATION = CANDIDATE / "otr-credits-material/prefix-r01/receipt.json"
BGM82 = "file-sha256-6b0c5afdc4885570f6ed237c4dc324473f99060e584e72f997afa50a7d02c55d"
OT_SOURCE = ("s01_01a.sob", "s01_02a.sob", "s01_02b.sob", "s01_02c.sob",
             "s01_02d1.sob", "s01_02d2.sob", "s01_02e.sob")


def ot_original_music_witness():
    sys.path.insert(0, str(HERE.with_name("OT首章原作与实机音画核对-r01")))
    from compare_audio import RATE, decode, find_tool, normalized_scores, record_window

    source_pin = NATIVE_ROOT / "s01_02b-c-d1-original-r06.json"
    capture = read(source_pin)
    rec = NATIVE_ROOT / capture["capture"]["relative_path"]
    check(hash_file(rec) == capture["capture"]["sha256"].lower(), "Original OT recording changed")
    media_plan = read(HERE / "配乐文件装配.json")["canonical_objects"][BGM82]
    media = ROOT / media_plan["source_library_file"]
    check(hash_file(media) == media_plan["sha256"], "Original BGM82 bytes changed")
    tool = find_tool("ffmpeg.exe")
    start, stop = 1050, 1163
    recorded, sampled_sha = record_window(tool, rec, start, stop)
    source, _ = decode(tool, ["-i", str(media)])

    def matched(pts):
        start_i = round((pts - start) * RATE)
        snippet = recorded[start_i:start_i + RATE // 2]
        peaks = normalized_scores(source, snippet)
        point = int(peaks.argmax())
        return {"capture_pts_s": pts, "source_track_position_s": round(point / RATE, 6),
                "phase_origin_s": round(pts - point / RATE, 6),
                "normalized_match": round(float(peaks[point]), 6)}

    groups = {
        "same_phase_02c_choice_through_d1_and_fade": [1072, 1078.6, 1109, 1111, 1112, 1112.5, 1113, 1114, 1119, 1152, 1153.5, 1154],
        "fresh_phase_before_02e_first_line": [1154.5, 1155, 1156, 1159],
    }
    witnesses = {key: [matched(t) for t in times] for key, times in groups.items()}
    centers = []
    for evidence in witnesses.values():
        offsets = {x["phase_origin_s"] for x in evidence}
        check(max(offsets) - min(offsets) < 0.001 and min(x["normalized_match"] for x in evidence) > 0.75, evidence)
        centers.append(sorted(offsets)[len(offsets) // 2])
    entered = capture["first_branch"]["selected_top_recording_s"]
    check(abs(entered - 1112.122) < 0.001 and centers[0] < entered < centers[1]
          and centers[1] - centers[0] > 80, (entered, centers))
    nav = read(NAVIGATION)
    first = next(r for r in nav["choices"] if r["scene"] == "s01_02c.sob")
    check(first["row"] == 0 and first["step"] == "native-choice-15612", first)

    def stamp(path):
        return {"file": path.relative_to(ROOT).as_posix(), "sha256": hash_file(path)}

    return {"boundary": "OT original full-client natural top branch with waveform phase; separate candidate navigation receipt does not measure physical audio",
            "capture_readback": stamp(source_pin), "recording": stamp(rec),
            "continuity_same_process": [stamp(NATIVE_ROOT / n) for n in (
                "joined-source-audio-continuity.json", "02e-join-source-audio-continuity.json")],
            "source_mix_read_window_s": [start, stop], "source_mix_pcm_sha256": sampled_sha,
            "source_asset": BGM82, "source_asset_sha256": media_plan["sha256"],
            "selected_row0_capture_pts_s": entered, "matched_original_BGM82": witnesses,
            "old_and_new_phase_origins_s": centers, "candidate_navigation": {"evidence": stamp(NAVIGATION), "first_choice": first}}


def ot_route(music):
    index = {r["scene"]: r for r in lines(OT_R05 / "场景索引.jsonl")}
    maps = {s: read(OT_R05 / index[s]["machine"]) for s in OT_SOURCE}
    graph = {s: [{"to": g["to"], "kind": g["kind"], "site": g["source_anchor"], "condition": g["condition"]}
                 for g in maps[s]["original_flow_edges"]] for s in OT_SOURCE}
    control = maps["s01_02c.sob"]["menu"]
    check(control["h491_pc"] == 15612 and control["wrapper_pc"] == 15880, "First OT menu moved")
    common = ["s01_02a.sob", "s01_02b.sob", "s01_02c.sob"]
    options = []
    for index, name in enumerate(("s01_02d1.sob", "s01_02d2.sob")):
        chain = [*common, name, "s01_02e.sob"]
        for start, stop in zip(chain, chain[1:]):
            check(any(e["to"] == "OT:" + stop for e in graph[start]), (start, stop))
        edge = next(x for x in graph[common[-1]] if x["to"] == "OT:" + name)
        check(edge["kind"] == f"choice_{index}" and edge["condition"]["accepted_row"] == index, edge)
        options.append({"row": index, "native_confirm": edge["condition"]["native_action"], "scenes": chain})
    signatures = {}
    for scene in OT_SOURCE:
        signatures[scene] = [{k: r[k] for k in ("id", "pc", "signature", "schedule_state")} for (_, sc, _), r in music.items()
                             if sc == scene and r["source"] == "OT"]
    check(all(all(a["pc"] < b["pc"] for a, b in zip(rows, rows[1:])) for rows in signatures.values()), "OT lexical site order")
    # Both outcomes remain explicit and the current owner stays singular at the seam.
    overlap = [r for sc in OT_SOURCE[:-1] for r in signatures[sc] if r["schedule_state"] != "owned_by_current_native_program"]
    expected_handoff = signatures["s01_02a.sob"][0]
    check(expected_handoff["pc"] == 3536 and expected_handoff["signature"]["track"] == 5, "Wrong initial OT successor music")
    return {"boundary": "original source choice and ordered source inventory; one existing owner per source call. Availability and live playback are separate.",
            "chapter_handoff": {"from": "s01_01a.sob", "to": "s01_02a.sob", "first_entry_music": expected_handoff,
                                "old_owner": "OT chapter source program"},
            "original_menu": {"H491_pc": control["h491_pc"], "wrapper_pc": control["wrapper_pc"],
                              "G786_branch": control["entry"]["G786_branch"], "options": options},
            "original_edges": graph, "scene_music_in_original_order": signatures,
            "between_chapter_and_route_gaps": [r["id"] for r in overlap],
            "original_audio_continuity_and_candidate_menu": ot_original_music_witness()}


def ota_route(music):
    sys.path.insert(0, str(OTA_COMPILED))
    from 编译路线 import entry_for, model_inputs
    from 复核路线 import preflight, walk

    _, graph, _ = model_inputs()
    complete = graph["reuse_check"]
    trajectory = walk(complete, "21_1a", {285: 0, 286: 0, 267: 0}, {})
    check(trajectory["return_site"] == "21_3b@7862" and trajectory["parent"] == "H793 -> MAIN@3492"
          and len(trajectory["trace"]) == 4968 and len(complete) == 9, trajectory.get("return_site"))
    site_lookup = preflight(complete)
    route_events = []
    last_four = []
    for pos in trajectory["trace"]:
        scene, pc = pos.rsplit("@", 1)
        key = "OTA", scene, int(pc)
        compiled = site_lookup[pos]
        if key in music:
            row = music[key]
            data = row["signature"]
            check(data["record_sha256"] == compiled["original"]["record_sha256"], (pos, "original session digest"))
            if data["opcode"] == 115:
                order = compiled.get("original_performance", {}).get("source_request_order", [])
                check(order == data["source_request_order"], (pos, "original B-to-A argument order"))
            else:
                # For these natural waits, the previous task registration and
                # visual wait have to precede the BGM wait on the actual source path.
                prior = last_four[-3:]
                check([r["original"]["operation"] for r in prior] == ["ota.op.115", "ota.op.97", "ota.op.91"],
                      (pos, [r["position"] for r in prior]))
                origin = music["OTA", scene, int(prior[0]["position"].rsplit("@", 1)[1])]["signature"]
                check(origin["params"] == [0, 1200, 1] and data["params"] == [1], pos)
            route_events.append({"position": pos, "id": row["id"], "record_sha256": data["record_sha256"],
                                 "schedule_state": row["schedule_state"], "source_operation": data["operation"],
                                 "prior_tail_sites": [r["position"] for r in last_four[-3:]] if data["opcode"] == 116 else []})
        last_four.append(compiled)
        last_four = last_four[-4:]
    visited_scenes = list(dict.fromkeys(pos.split("@")[0] for pos in trajectory["trace"]))
    return {"boundary": "reused original-coordinate path model with assumed display / input acknowledgements; no Windows runtime or original window claimed for this branch.",
            "entry": entry_for("21_1a"), "source_scene_count": len(complete), "scenes": visited_scenes,
            "source_path_positions": len(trajectory["trace"]), "parent": trajectory["parent"], "return_site": trajectory["return_site"],
            "music_operations": dict(Counter(e["source_operation"] for e in route_events)), "ordered_music_sites": route_events,
            "base_proof_sha256": hash_file(OTA_COMPILED / "遍历复核.json")}


def ota_current_evidence():
    expected = "424515fb32e1649dabb7129832a56e993e9d6e2b5e49ae07aeaec65c9dd73944"
    check(hash_file(OTA_R03_RECEIPT) == expected, "Official candidate receipt changed")
    relation = read(OTA_R03_RELATION)
    return {"scope": "existing full-run receipt of 11_1a & 11_1b through 11_2a first original line",
            "action_bound": {"11_1a": [141, 3281, 3346], "11_1b_first_selection": 1595},
            "evidence": {"receipt": str(OTA_R03_RECEIPT.relative_to(ROOT)), "sha256": expected,
                         "windows_source_inputs": str(OTA_R03_RELATION.relative_to(ROOT)),
                         "windows_source_inputs_sha256": hash_file(OTA_R03_RELATION),
                         "relation_schema_or_keys": relation.get("schema", list(relation))}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    bundle = HERE / "原位配乐.jsonl"
    rows = lines(bundle)
    music = {(r["source"], r["scene"], r["pc"]): r for r in rows}
    proof = {"schema": "ot-ota-music-priority-path-evidence/1", "music_sha256": hash_file(bundle),
             "OT_opening_to_both_first_menu_outcomes": ot_route(music),
             "OTA_nine_scene_complete_additional_route": ota_route(music),
             "existing_OTA_story_runtime": ota_current_evidence()}
    write_or_verify("优先路线回执.json", (json.dumps(proof, ensure_ascii=False, indent=2) + "\n").encode("utf-8"), args.verify)
    print(proof["OTA_nine_scene_complete_additional_route"]["music_operations"])
    print(proof["OT_opening_to_both_first_menu_outcomes"]["between_chapter_and_route_gaps"])


if __name__ == "__main__":
    main()

