"""Cross-check the authored clock, stage, resource and control links against existing records."""
from 编译交接 import HERE, HOST, PINS, SOURCE, pin, read


LIBRARY = HERE.parents[4] / "资源组/游戏资源库/五源定稿候选/r05"


def read_source(scene):
    return read(SOURCE / f"各场/{scene}.json")


def main():
    graph = read(HERE / "原任务边.json")
    queue = read(HERE / graph["queue_input"])["scene_order"]
    rows = {scene["scene"]: {r["site"]["offset"]: r for r in scene["sequence"]} for scene in queue}
    for interval in graph["stage_intervals"]:
        events = rows[interval["scene"]]
        offsets = interval["offsets"]
        assert sorted(set(offsets)) == offsets
        for offset in offsets:
            cursor = events[offset]["existing_cursor_anchor"]
            assert cursor["before_step"] == interval["before"]
            assert cursor.get("after-previous-wait") == interval["after"]
        for wait in interval["waits"]:
            event = events[wait["site"]]
            opcode = 116 if wait["owner"] == "bgm" else 91
            assert event["site"]["operation"] == f"ota.op.{opcode}"
            assert event["parameters"][0]["signed"] == wait["raw_flag"]
        for registration in interval["register"]:
            event = events[registration["site"]]
            if duration := registration.get("duration_ms"):
                raw_ints = [p.get("signed") for p in event["parameters"]]
                assert duration in raw_ints
        uses = [res["use_id"] for offset in offsets for res in events[offset].get("resources", ())]
        for key in ("background_use", "image_use", "se_use", "mask_use"):
            if key in interval:
                assert interval[key] in uses
        if interval.get("bgm_order"):
            assert any(events[o].get("performance", {}).get("source_request_order") == interval["bgm_order"]
                       for o in offsets)
        if state := interval.get("state_write"):
            actual = events[state["site"]]["performance"]["state_write"]
            assert actual["destination"] == {"bank": state["bank"], "index": state["index"]}
            assert actual["value"] == {"u32": state["value"]}
        if follow := interval.get("next_display_wait"):
            actual = events[follow["site"]]["existing_cursor_anchor"]
            assert actual == {"before_step": follow["before"], "after-previous-wait": follow["after"]}
        if eye := interval.get("standalone"):
            event = events[eye["site"]]
            assert event["next"]["reviewed_return"]["family"] == "眼幕"
            assert event["next"]["lexical"]["offset"] == eye["resume"]
            assert [r["use_id"] for r in event["resources"]] == eye["source_resource_inventory"]
        if jump := interval.get("exit"):
            actual = events[offsets[-1]]["next"]["control"]["if_taken"]["position"]
            assert actual == f"{jump['scene']}@{jump['offset']}"
    real = read(HOST / "receipt.json", PINS["host"])
    target = real["target"]
    assert target["scene"] == "11_1a" and target["lines"] == len(target["dispatched_bindings"]) == 19
    assert real["scene_route"][-1][:3] == ["OTA", "11_1b", "line-2"]
    assert real["manual_native_stage_replay"]["gameplay_dispatch"] is False
    assert len(real["manual_native_stage_replay"]["records"]) == 9
    assert {r["reference"]["step"] for r in real["presentation_errors"]} <= {
        r["id"] for r in queue[0]["installed_fallbacks"]}

    controls = graph["story_service_boundaries"]
    title = read_source("title")["control"]["module"]["fourth_story_gate"]
    assert title["initial"] == controls["ordinary_entry"]["initial_available"]
    gate = controls["opening"]
    opening = next(e for e in read_source("50_1")["events"] if e["site"]["offset"] == gate["guard_site"])
    assert opening["next"]["lexical"]["offset"] == gate["gallery"]["skip_path"]
    control = opening["next"]["control"]
    assert control["invert_gate"] and control["predicate"]["index"] == gate["index"]
    assert control["if_taken"]["position"] == f"50_1@{gate['ordinary']['call_offset']}"
    choice = read_source("24_1b")["control"]["choice"]
    assert choice["wait_offset"] == controls["story_choice"]["wait_offset"]
    assert [o["write"]["value"] for o in choice["options"]] == [0, 1, 2]
    chapter_assets = {60846, 60847, 60848, 60858, 60861, 60870, 60871, 60883, 60884, 60885, 60889}
    checked = set()
    for scene, facts in rows.items():
        objects = read_source(scene)["canonical_assets"]
        for event in facts.values():
            for res in event.get("resources", ()):
                use = res["use_id"]
                if use not in chapter_assets:
                    continue
                asset = objects[res["r05"]["canonical_id"]]
                for part in asset["parts"].values():
                    assert pin(LIBRARY / part["relative_path"])["sha256"] == part["byte_sha256"]
                checked.add(use)
    assert checked == chapter_assets
    print({"source_scenes": len(rows), "phase_intervals": len(graph["stage_intervals"]),
           "r05_payloads_verified": len(checked), "phase_graph": pin(HERE / "原任务边.json")["sha256"]})


if __name__ == "__main__":
    main()
