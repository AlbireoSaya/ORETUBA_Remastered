"""Verify the current readers for the audited OTA context and catalogue delta."""
from hashlib import sha256
import json
import subprocess
import sys

from 读取原场 import ROOT, read_scene
from 合读原境 import bgm_choice, checked_bytes, inputs


def unpack(name, values=None):
    return json.loads(read_scene(name, values))


def all_uses(doc):
    for event in doc["events"]:
        for resource in event["resources"]:
            yield resource, event
        if corrected := event.get("original_resource_index_exception"):
            yield corrected, event
    for resource in doc["other_uses"]:
        yield resource, None


def by_use(doc, use):
    return next((resource, event) for resource, event in all_uses(doc)
                if resource["use_id"] == use)


def read_cli(scene, values):
    return subprocess.check_output([
        sys.executable, "-B", "-X", "utf8", str(ROOT / "读取原场.py"),
        scene, "--director", "--context", json.dumps(values),
    ]).decode("utf-8")


def director_row(markdown, coordinate, offset):
    return next(line for line in markdown.splitlines() if line.startswith(f"| {coordinate} {offset} |"))


def check_history(portrait):
    base = unpack("main")
    resource, _ = by_use(base, 83807)
    binding = resource["asset_binding"]
    assert resource["original_context"]["resolution"]["state"] == "requires_original_context"
    assert binding["canonical_id"] is None
    assert len({target["asset_key"] for target in binding["targets"]}) == 32
    assert len({target["canonical_id"] for target in binding["targets"]}) == 26
    fixed, _ = by_use(base, 83815)
    assert fixed["site"] == "native:0x43c7ad"
    assert fixed["asset_key"] == "ota:sys.lpk:th_x.elg"
    assert fixed["asset_binding"]["canonical_id"]

    upstream = {"history_active": True, "voice_table_ready": True}
    for expected in portrait["source_positive_aliases"]:
        doc = unpack("main", {**upstream, "voice_name": expected["alias"] + "0123"})
        selected, event = by_use(doc, 83807)
        result = selected["original_context"]["resolution"]
        assert result["state"] == "request_original_portrait"
        assert result["selected"]["selector"] == expected["alias"]
        assert result["selected"]["evidence"]["request"] == expected["request"]
        assert result["selected"]["canonical_id"] in doc["canonical_assets"]
        assert expected["request"] in director_row(doc["director"]["markdown"], "PE_VA", event["site"]["offset"])

    bad_cases = [
        ({**upstream, "history_active": False, "voice_name": "X01"}, "outside_original_history"),
        ({**upstream, "voice_name": None}, "no_voice_name"),
        ({**upstream, "voice_name": ""}, "no_voice_name"),
        ({**upstream, "voice_name": "ZZZ0001"}, "no_alias_prefix_match"),
        ({**upstream, "voice_name": "asu0001"}, "no_alias_prefix_match"),
        ({**upstream, "voice_table_ready": False, "voice_name": "X01"}, "voice_table_missing"),
    ]
    for values, expected in bad_cases:
        doc = unpack("main", values)
        selected, event = by_use(doc, 83807)
        assert selected["original_context"]["resolution"] == {"state": "no_request", "reason": expected}
        assert by_use(doc, 83815)[0] == fixed
        assert "本处不请求" in director_row(doc["director"]["markdown"], "PE_VA", event["site"]["offset"])
    assert "请求 SYS/TH_Y.ELG" in read_cli("main", {**upstream, "voice_name": "Y15-01"})
    assert "本处不请求" in read_cli("main", {**upstream, "voice_name": "ZZZ"})


def check_gallery():
    for values, expected_state, expected_names, phrase in [
        ({}, "requires_original_context", [], "换曲优先"),
        ({"captured_track": 0, "current_track": 0}, "stop_now", [], "立即停止并清余轨"),
        ({"captured_track": 89, "current_track": 89}, "keep_existing_progress", [], "沿用原播放进度"),
        ({"captured_track": 89, "current_track": 0}, "restore_changed_track",
         ["bgm89b.ogg", "bgm89a.ogg"], "bgm89b.ogg → bgm89a.ogg"),
        ({"captured_track": 102, "current_track": 89}, "restore_changed_track",
         ["bgm102.ogg"], "播放器按 bgm102.ogg 入参"),
    ]:
        doc = unpack("gallery", values)
        resource, event = by_use(doc, 83683)
        rule = resource["original_context"]
        assert rule["capture"]["offset"] == 114252 and rule["store"]["offset"] == 114276
        assert resource["asset_binding"]["canonical_id"] is None
        assert rule["resolution"]["state"] == expected_state
        args = rule["resolution"].get("player_arguments", ())
        assert [arg["asset_key"].rsplit(":", 1)[-1] for arg in args] == expected_names
        assert all(a["original_member_present"] and a["canonical_id"] in doc["canonical_assets"] for a in args)
        if expected_names == ["bgm89b.ogg", "bgm89a.ogg"]:
            assert [{"asset_key": a["asset_key"], "canonical_id": a["canonical_id"]} for a in args] == (
                rule["cases"][2]["player_argument_order"])
        assert phrase in director_row(doc["director"]["markdown"], "SOB_CODE", event["site"]["offset"])
    assert "bgm89b.ogg → bgm89a.ogg" in read_cli("gallery", {"captured_track": 89, "current_track": 0})


def check_overlay():
    entry = json.loads((ROOT / "现行逐场.json").read_bytes())
    aux = entry["augmentation"]
    workspace = next(p for p in ROOT.parents if (p / "Galgame.md").is_file())
    for proof in (aux["context_review"], aux["asset_catalog"]["review"]):
        checked_bytes(workspace / proof["path"], proof["sha256"])
    _, sites, uses, portrait, media = inputs(ROOT, aux["context_manifest"], aux["context_sha256"],
                                           aux["asset_projection"], aux["asset_projection_sha256"])
    other_track = bgm_choice(media["original_bgm"], {"captured_track": 66, "current_track": 0})
    assert [a["original_member_present"] for a in other_track["player_arguments"]] == [True, True]
    assert [a["canonical_id"] for a in other_track["player_arguments"]] == [None, None]
    affected = {r["scene"] for r in sites + uses + media["changed_calls"]} | {"11_1a"}
    docs = {name: unpack(name) for name in affected}
    assert all(d["canonical_catalog"]["sha256"] == media["asset_catalog_sha256"] for d in docs.values())
    for row in sites:
        scene = docs[row["scene"]]
        event = next(e for e in scene["events"] if (e["site"]["coordinate"], e["site"]["offset"]) ==
                     (row["coordinate"], row["offset"]))
        condition = event["original_context"]
        if row["state"] == "asset_owner_open":
            disposition = condition["asset_disposition"]
            resource, actual = by_use(scene, disposition["use_id"])
            assert actual is event and resource["asset_binding"]["canonical_id"] is None
            assert "原安装缺件" not in director_row(scene["director"]["markdown"], row["coordinate"], row["offset"])
            is_missing = disposition["use_id"] == 83777
            assert (disposition["status"] == "missing") == is_missing
            assert (condition["state"] == "original_visual_lookup_open") == is_missing
            assert any(i["id"] == "source_asset_missing" for i in event["open_items"]) == is_missing
            if is_missing:
                assert "MS_FRAME.GMP" in director_row(scene["director"]["markdown"], row["coordinate"], row["offset"])
        else:
            assert condition == row
            if row["state"] == "resolved_original_optional_navigation":
                line = director_row(scene["director"]["markdown"], row["coordinate"], row["offset"])
                assert "已登记、可用且可见才转焦" in line and "原回退 0x45C44D" in line
                assert condition["success"]["no_replay_until_confirm"]
                expected = {20: (250, "51_1"), 21: (251, "52_1"), 22: (252, "53_1")}
                if row["action"] in expected:
                    slot = condition["category_1_replay_route"]["slot"]
                    assert (slot["unlock_global"], slot["name"]) == expected[row["action"]]
                    assert f"G0[{slot['unlock_global']}]" in line and slot["name"] in line
    for row in uses:
        resource, _ = by_use(docs[row["scene"]], row["use_id"])
        assert resource["original_context"]["request_kind"] == row["request_kind"]
    for row in media["changed_calls"]:
        resource, _ = by_use(docs[row["scene"]], row["use_id"])
        assert all(resource["asset_binding"][k] == v for k, v in row["binding"].items())
    logo = by_use(docs["logo"], 83804)[0]["original_context"]["terminal_image"]
    assert (logo["width"], logo["height"], logo["rgba"]) == (1, 1, [255] * 4)
    assert "1×1 不透明白像素" in docs["logo"]["director"]["markdown"]
    for use in (83703, 83704):
        resource, _ = by_use(docs["gallery"], use)
        assert resource["asset_binding"]["canonical_id"] is None
        assert resource["asset_binding"]["targets"][0]["mode"] == "source_only"
    checked_bytes(ROOT / entry["index"], entry["index_sha256"])
    check_history(portrait)
    check_gallery()
    print(json.dumps({"affected_scene_reads": len(affected), "context_sites": len(sites),
                      "dynamic_uses": len(uses), "asset_changes": len(media["changed_calls"]),
                      "pointer_sha256": sha256((ROOT / "现行逐场.json").read_bytes()).hexdigest()},
                     ensure_ascii=False))


if __name__ == "__main__":
    check_overlay()
