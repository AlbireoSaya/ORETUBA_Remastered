from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(parent for parent in HERE.parents if (parent / "Galgame.md").is_file())
FORMAL = HERE.parents[2]
CHAPTER = FORMAL / "逐场演出/OT/第一章-r03/机器/s01_02a.json"
RESTORE = FORMAL / "逐场演出/跨源对照/返场状态-r03/README.md"
REVIEW = ROOT / "工程记录/2026-11-28_对于五源原位存档日志和流程图返场差分r03的独立差审.md"
CAPTURE = ROOT / "临时/FIVE-SEM-20261128-godot-cues/ot-original-capture-r01/ot-jp-original/natural-r05-classroom"
BUILD = ROOT / "临时/Godot-r07-program-release-hotfix-r06"
RUN = BUILD / "build-16-fast"
LIB = FORMAL.parents[1] / "游戏资源库/五源定稿候选/r05"
PCK = "a2f672477a0937ead298b40185714135eb43a4a17c6c39566b41f2690aea0845"
REVIEW_SHA = "efc841205bd224c14b399804b09e1dacfa8dfcda3b6d7eff95aa55a59fe48836"
OVERLAYS = (
    "presentation-audio-chapter01.json",
    "presentation-visual-chapter01.json",
    "presentation-visual-chapter01-v2.json",
    "presentation-visual-chapter01-media.json",
    "presentation-visual-chapter01-media-v2.json",
    "presentation-media-index-visual-v2.json",
)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def file_sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def pin(path):
    return {"file": path.relative_to(ROOT).as_posix(), "sha256": file_sha(path)}


def actions(file):
    scene = next(
        s for s in read(file)["scenes"]
        if s["source"] == "OT" and s["scene"] == "s01_02a.sob"
    )
    for group in scene["before"]:
        for action in group["actions"]:
            yield {
                "before": group["anchor"],
                "site": action["origin"]["site"]["offset"],
                "id": action["id"],
                "command": action["command"],
                "args": action["args"],
                "wait": action["wait"],
            }


def product_samples(result):
    samples = {}
    for name, sample in result["visual_samples"].items():
        assert sample["reference"]["scene"] == "s01_02a.sob"
        stage = sample["stage"]
        layers = {
            slot: {
                "asset_key": layer["asset"]["asset_key"],
                "rect": layer["rect"],
                "native_geometry": layer["asset"]["geometry"],
                "motion": layer.get("motion", {}),
            }
            for slot, layer in stage["layers"].items()
        }
        samples[name] = {
            "reference": sample["reference"],
            "png": pin(RUN / sample["screenshot"]),
            "has_text_field": "text" in sample,
            "speaker": sample.get("speaker"),
            "active_layers_only": layers,
            "active_background": stage["background"],
            "transition": stage["chapter01"]["transition"],
            "player_slots": {
                slot: {"path": player["path"], "position": player["position"]}
                for slot, player in sample["sounds"].items()
            },
        }
    return samples


def matches_family(name, family):
    return any(
        name == f"{entry}-{family}" for entry in ("fresh", "flow", "old")
    ) or name == f"old-{family.split('-')[0]}-{family}"


def rect_matches(sample, slot, expected):
    actual = sample["active_layers_only"][slot]["rect"]
    return all(abs(left - right) < 0.001 for left, right in zip(actual, expected, strict=True))


def verify_pcm(original, product, expected):
    evidence = []
    for file in (original, product):
        digest = subprocess.check_output(
            ["ffmpeg", "-nostdin", "-v", "error", "-i", str(file), "-map", "0:a:0",
             "-f", "hash", "-hash", "sha256", "-"],
            text=True,
        ).strip()
        assert digest == "SHA256=" + expected, (file, digest)
        stream = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "stream=sample_rate,channels,duration",
             "-of", "compact=p=0", str(file)], text=True,
        ).strip()
        evidence.append({**pin(file), "decoded_pcm_sha256": expected, "stream": stream})
    return evidence


def build():
    deployment = read(BUILD / "deployment-receipt.json")
    install = Path(deployment["install"])
    assert deployment["pck_sha256"] == PCK
    binary = [pin(folder / "Wingless.pck") for folder in (BUILD, install)]
    assert all(row["sha256"] == PCK for row in binary)
    overlays = {}
    for name in OVERLAYS:
        copies = [pin(folder / "formal_data" / name) for folder in (BUILD, install)]
        assert copies[0]["sha256"] == copies[1]["sha256"], name
        overlays[name] = copies
    assert file_sha(REVIEW) == REVIEW_SHA
    result = read(RUN / "result.json")
    assert result["status"] == "passed" and len(result["checks"]) == 180
    assert all(test["ok"] is True for test in result["checks"])
    assert len(result["screens"]) == 38
    samples = product_samples(result)

    for name in ("fresh-machine-in", "flow-machine-in"):
        moving = samples[name]
        assert moving["reference"]["step"] == "chapter01.visual:s01_02a.sob:18060"
        layer = moving["active_layers_only"]["3"]
        assert layer["motion"]["target"] == [800.0, 98.0] and layer["rect"][0] > 248
    for name in samples:
        if matches_family(name, "machine-center"):
            assert rect_matches(samples[name], "3", [248, 98, 304, 404])
        if matches_family(name, "machine-out"):
            assert samples[name]["active_layers_only"]["3"]["motion"]["target"] == [-304, 98]
        if matches_family(name, "machine-after"):
            assert samples[name]["reference"]["step"] == "line-325"
            assert rect_matches(samples[name], "3", [-304, 98, 304, 404])
        if matches_family(name, "kazuma-first"):
            assert set(samples[name]["active_layers_only"]) == {"0"}
            assert samples[name]["speaker"] == "和马" and rect_matches(samples[name], "0", [246, 15, 398, 585])
            assert samples[name]["active_layers_only"]["0"]["asset_key"] == "OT:CHR.LPK/kaz01a.elg"
        if matches_family(name, "kazuma-later"):
            assert set(samples[name]["active_layers_only"]) == {"0", "1"}
            assert samples[name]["speaker"] == "和马"
            assert rect_matches(samples[name], "0", [372, 59, 473, 541])
            assert rect_matches(samples[name], "1", [24, 15, 321, 585])
            assert samples[name]["active_layers_only"]["0"]["asset_key"] == "OT:CHR.LPK/asu08d.elg"
            assert samples[name]["active_layers_only"]["1"]["asset_key"] == "OT:CHR.LPK/kaz01b.elg"

    def installed_sound(sample, player):
        relative = samples[sample]["player_slots"][player]["path"].removeprefix("res://")
        return install / "formal_data" / relative

    se809 = installed_sound("fresh-title-center-out", "se:0.0")
    assert se809.stem == "1f8f8330ca2734c13035f7ad0228ec65016514cf9d7f09a11d545d748f3d0918"
    assert all(
        installed_sound(name, "se:0.0") == se809 for name in samples
        if matches_family(name, "title-center-out")
    )
    se809_identity = [pin(se809), pin(LIB / "objects/1f" / se809.name)]
    assert all(item["sha256"] == se809.stem for item in se809_identity)
    se623 = installed_sound("fresh-machine-center", "se:0")
    assert se623.stem == "d039a582c501d722babc8590c07897d7fa648dbb3940fb74e0bbcef7af0d2080"
    se623_pcm = verify_pcm(
        LIB / "objects/ed/ed9a8959508afa6a1ff9e91aad5eefccc27be0c06aef67b8256d91e736c02611.ogg",
        se623, "f06e9b452e8ef0a97820191f0df75be0653e379173a632902f0047674d9293cd",
    )
    se815 = installed_sound("old-kazuma-later", "se:0")
    assert se815.stem == "dfda5f5cbcbc029c1c13269c9aa72a31f87472d457921ba5e15c0ff3b73522d7"
    assert not any("se:0" in samples[name]["player_slots"] for name in ("fresh-kazuma-later", "flow-kazuma-later"))
    voice_entities = {}
    for family, voice_hash in (
        ("kazuma-first", "9769f2a2315b4a1d04ed0aab91f16cfe25a26ad12cb3a37b10e2f5f389114414"),
        ("kazuma-later", "87bc8888da98274cca25325114488223fbb05a60c621324c0e5dbf0fb14cdfa1"),
    ):
        names = [name for name in samples if matches_family(name, family)]
        assert len(names) == 3
        copies = {installed_sound(name, "voice") for name in names}
        assert len(copies) == 1
        (voice,) = copies
        voice_entities[family] = pin(voice)
        assert voice_entities[family]["sha256"] == voice_hash
    se815_pcm = verify_pcm(
        LIB / "objects/72/722a0fc805889e2ad5ed1a95af20d98434ff11abe8e09f89ffdf77b1adf2f2c9.ogg",
        se815, "446506090173cfa4ff8ab99f63b43157007a0cf58ff75e24efdbd5bb7e6dedf3",
    )

    with (HERE / "逐点.tsv").open(encoding="utf-8-sig", newline="") as file:
        notes = {int(row[0]): row[1:] for row in list(csv.reader(file, delimiter="\t"))[1:]}
    source_events = [
        (group["id"], event)
        for group in read(CHAPTER)["focused_sequences"] for event in group["events"]
    ]
    assert len(notes) == len(source_events) == 45 == len({event["pc"] for _, event in source_events})
    assert set(notes) == {event["pc"] for _, event in source_events}
    active = [
        action for name in ("presentation-visual-chapter01-v2.json", "presentation-audio-chapter01.json")
        for action in actions(install / "formal_data" / name) if action["site"] in notes
    ]
    records = []
    for group, event in source_events:
        pc = event["pc"]
        original, families, status = notes[pc]
        keys = [name for name in samples if any(matches_family(name, f) for f in families.split(","))]
        assert bool(keys) == bool(families), pc
        records.append({
            "original_anchor": f"OT:s01_02a.sob@{pc}", "group": group,
            "source_effect": event["effect"], "original_natural_evidence": original,
            "product_overlay_actions": [action for action in active if action["site"] == pc],
            "product_sample_refs": keys, "observation_and_gap": status,
        })

    original = read(HERE / "原作取证清单.json")
    original_files = [pin(CAPTURE / path) for path in original["reference_files"]]
    stereo = read(CAPTURE / "line833-se815-stereo-confirmation.json")
    assert {channel["channel"] for channel in stereo["channels"]} == {"L", "R"}
    assert all(channel["effect_time_s"] == 917.962125 for channel in stereo["channels"])
    assert stereo["raw_source_sha256"] == se815_pcm[0]["sha256"]
    recording = original["sealed_recording"]
    recording_path = CAPTURE / recording["file"]
    captured = pin(recording_path)
    assert captured["sha256"] == recording["sha256"]
    assert recording_path.stat().st_size == recording["bytes"]
    original_files.append(captured)
    return {
        "schema": "ot-s01-02a-original-sites-build16-evidence/1",
        "scope": {
            "focus_sites": 45, "outside_scope": "八场的其余调用、旧档外推、成品最终混音及物理输入",
            "result_checks": len(result["checks"]), "result_screens": len(result["screens"]),
            "s01_02a_result_samples": len(samples), "product_stage_window": result["stage_window"],
        },
        "evidence": {
            "source": pin(CHAPTER), "first_audit": pin(HERE.parent / "对账.json"),
            "build_deployment": pin(BUILD / "deployment-receipt.json"), "product_result": pin(RUN / "result.json"),
            "build_and_install": binary, "formal_data_overlays": overlays,
            "original_capture": {**original, "pins": original_files},
            "restore_current": pin(RESTORE), "restore_review": pin(REVIEW),
            "se809_container_match": se809_identity,
            "se623_pcm_match_original_then_product": se623_pcm,
            "se815_pcm_match_original_then_old": se815_pcm,
            "product_voice_entities": voice_entities,
        },
        "related_restore_outside_the_45": {
            "anchor": "OT:s01_02a.sob@36468",
            "original_reservation": {"wait_pc": 36428, "nonzero_return_pc": 36464,
                                     "g850_write_pc": 36468, "line": "line-833",
                                     "h462_pc": 36500, "consumer_pc": 36532},
            "original_audio": {"source_slot": 7, "onset_s": 917.962125,
                               "voice_at_same_onset": "Y101029", "stereo": stereo["channels"]},
            "built_early_cue": {"original_line_before": "line-830", "line_after": "line-833",
                                "legacy_stage_index": 87, "player_slot": "se:0"},
            "old_save_06": {"line": "line-935", "g850_reservation_at_this_line": False,
                            "legacy_player_slot": "se:0", "old_saved_position_s": 0.467302,
                            "product_sample": "old-kazuma-later",
                            "scope": "r03 已证旧槽和资源指纹；合法原槽及其它活动轨独立保留"},
        },
        "product_visual_samples": samples,
        "points": records,
    }


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    print(json.dumps(build(), ensure_ascii=False, indent=2, sort_keys=True))
