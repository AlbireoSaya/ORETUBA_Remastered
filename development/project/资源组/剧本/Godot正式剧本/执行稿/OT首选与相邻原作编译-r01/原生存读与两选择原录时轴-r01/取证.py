"""Combine a single original visit and its native reloads without merging their dialogue occurrences."""
from __future__ import annotations

import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import runpy
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ALIGN = HERE.parent / "连续原录对齐-r01/原录对齐.py"
NAV = HERE.parent / "原录时轴入口-r02/导航.py"
SETTINGS = HERE / "分段录像范围.json"
REVIEW = HERE / "复看片位.json"
INTERFACE = HERE / "分支与界面取证点.json"
SOUND = HERE / "存读音轨核验.json"
PREDECESSOR = HERE.parent / "后续自然场原录对齐-r01/整批原录时轴.json"
DENOMINATOR_SCENES = ("s01_02d1", "s01_02e", "s01_02f1", "s01_03a", "s01_02d2", "s01_02f2")


def write(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def profile(config, name):
    chosen = config["visits"][name]
    return {
        **chosen, "audio_template_tool": config["audio_template_tool"],
        "recordings": [{**config["recordings"][clip], "bounds": span}
                       for clip, span in chosen["recordings"].items()],
    }


def frame_rgb(file, seconds):
    data = subprocess.check_output([
        "ffmpeg", "-nostdin", "-v", "error", "-ss", str(seconds), "-i", str(file),
        "-frames:v", "1", "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1",
    ])
    return np.frombuffer(data, np.uint8).reshape(600, 800, 3)


def capture_actions(tool, config, record):
    root = tool["ROOT"]
    reference = root / config["recordings"]["r07"]["receipt"]
    old = root / config["recordings"]["r06"]["receipt"]
    path = reference.with_name(record["actions"])
    captures = {"r06": tool["read_json"](old)["capture"]["obs_start_utc"],
                "r07": record["recording"]["obs_zero_utc"]}
    start = {clip: datetime.fromisoformat(t) for clip, t in captures.items()}
    events = []
    for item in tool["read_json"](path):
        if "at" not in item:
            if "exact_original_capture_s" in item:
                events.append({**item, "recording": "r07", "s": item["exact_original_capture_s"]})
            continue
        event = datetime.fromisoformat(item["at"])
        clip = "r07" if event >= start["r07"] else "r06"
        elapsed = round((event - start[clip]).total_seconds(), 6)
        if elapsed >= 0:
            events.append({**item, "recording": clip, "s": elapsed})
    return path, events


def attest_interface(tool, config, parser):
    marks = tool["read_json"](INTERFACE)
    root = tool["ROOT"]
    clips = {clip: root / data["path"] for clip, data in config["recordings"].items()}
    receipt = root / config["recordings"]["r07"]["receipt"]
    record = tool["read_json"](receipt)
    assert record["recording"]["sha256"].lower() == tool["digest"](clips["r07"])
    assert clips["r07"].stat().st_size == record["recording"]["size"]
    frames = {}

    def decoded(clip, seconds):
        key = (clip, seconds)
        if key not in frames:
            frames[key] = frame_rgb(clips[clip], seconds)
        return frames[key]

    def pinned(clip, seconds):
        pixels = decoded(clip, seconds)
        return {"recording": clip, "s": seconds, "rgb_sha256": sha256(pixels.tobytes()).hexdigest()}

    observations = {name: pinned(clip, s) for name, clip, s in marks["observations"]}
    color_rows = []
    for name, clip, seconds, right in marks["colors"]:
        image = decoded(clip, seconds).astype(np.int16)
        choices = []
        for top in (194, 224):
            region = image[top:top + 21, 59:right]
            cyan = np.abs(region - [143, 223, 223]).max(axis=2) <= 16
            white = region.min(axis=2) >= 230
            choices.append({"roi_xywh": [59, top, right - 59, 21],
                            "near_read_cyan": int(cyan.sum()), "near_unselected_white": int(white.sum())})
        assert (choices[0]["near_read_cyan"] > 100) == ("读回" in name)
        assert choices[1]["near_read_cyan"] == 0 and choices[1]["near_unselected_white"] > 300
        color_rows.append({"state": name, "frame": pinned(clip, seconds), "options": choices})
    toolbar = []
    for name, clip, seconds in marks["auto"]:
        area = decoded(clip, seconds).astype(np.int16)[580:594, 587:629]
        colored = (area[:, :, 0] > 120) & (area[:, :, 0] - area[:, :, 1] > 30)
        toolbar.append({"state": name, "frame": pinned(clip, seconds), "roi_xywh": [587, 580, 42, 14],
                        "red_over_green_count": int(colored.sum())})
    assert [entry["red_over_green_count"] > 100 for entry in toolbar] == [
        True, False, False, True, False, False, False,
    ]

    scenes = {row[0] for typ in ("choices", "named_edges") for row in marks[typ]}
    scenes.update(row[4] for row in marks["choices"])
    scenes.update(row[4] for row in marks["named_edges"])
    rows_by_scene = {}
    original = {}
    for scene in scenes:
        rows, _ = tool["read_source"](scene, parser)
        rows_by_scene[scene] = {row["line_id"]: row for row in rows}
        original[scene] = tool["read_json"](tool["OT"] / f"全篇-r02/机器/{scene}.json")

    def text_frame(scene, line, clip, s):
        row = rows_by_scene[scene][line]
        return {"anchor": tool["anchor"](row), "operand_pc": row["operand_pc"], "line": line,
                "frame": pinned(clip, s)}

    native_choices = []
    for source, index, clip, at, target, first_line, first_clip, first_s in marks["choices"]:
        model = original[source]
        menu = model["menu"]
        edge, = [item for item in model["original_flow_edges"]
                 if item["to"] == f"OT:{target}.sob" and item["kind"] == f"choice_{index}"]
        entry, = [item for item in record["observed_choices"]
                  if item["original_scene"] == source and item["index_top_is_zero"] == index]
        assert menu["h491_pc"] == entry["h491_pc"]
        assert edge["condition"]["native_action"] == 20 + index
        native_choices.append({
            "source": source, "h491_pc": menu["h491_pc"], "row": index,
            "record_pc": entry["original_choice_record_pc"], "release_action": 20 + index,
            "recording": clip, "input_s": at, "target": target, "source_branch": edge,
            "target_first_caption": text_frame(target, first_line, first_clip, first_s),
        })

    connected = []
    for source, last, cl, at, target, first, cr, after in marks["named_edges"]:
        original_edge, = [r for r in original[source]["named_tail_candidates"]
                          if r["target"] == f"OT:{target}.sob"]
        entered = (text_frame(target, first, cr, after) if first
                   else {"system_prompt": "已读场景跳过询问", "entry_caller": "OT:s01_02e.sob@448 H0 ScSkip",
                         "frame": pinned(cr, after), "answer": None})
        connected.append({"from": source, "to": target, "named_source_exit": original_edge,
                          "last_caption": text_frame(source, last, cl, at), "arrival": entered})

    actions_file, actions = capture_actions(tool, config, record)
    bed = [
        {"slot": "DATA0000.SAV", "body": text_frame("s01_02c", "line-341", "r07", 921),
         "natural_frame": pinned("r06", 1077.2), "picture": "原城镇和居中剑切入",
         "source_art": [{"site": 14364, "key": "OT:PIC.LPK/bg63.elg"},
                        {"site": 15092, "key": "OT:CHR.LPK/cin058.elg"}],
         "heard": ["c_save_before", "c_restore_after", "c_restore_hold"],
         "body_voice": "原记录无配音标记", "choices": ["上项已读青", "下项未读白"]},
        {"slot": "DATA0001.SAV", "body": text_frame("s01_02e", "line-494", "r07", 1304),
         "natural_frame": pinned("r07", 707.9), "picture": "原绿地、中间吊坠和佩加萨斯名牌",
         "source_art": [{"site": 19160, "key": "OT:PIC.LPK/bg68.elg"},
                        {"site": 20144, "key": "OT:CHR.LPK/cin057.elg"}],
         "heard": ["kaz1099_natural", "kaz1099_restore", "e_restore_held_kaz_window", "e_restore_hold"],
         "body_voice": "KAZ1099 确认读档后重新起声", "choices": ["上项已读青", "下项未读白"]},
        {"slot": "DATA0002.SAV", "body": text_frame("s01_03a", "line-67", "r07", 1411),
         "natural_frame": pinned("r07", 871.2), "picture": "原浴室背景、保留旁白，无名牌",
         "source_art": [{"site": 1512, "key": "OT:PIC.LPK/bg28b.elg"}],
         "heard": ["natural_03a_before_save", "restored_03a_first_visible_hold", "restored_03a_later_hold"],
         "body_voice": "原记录无配音标记", "choices": []},
    ]
    for entry, save in zip(bed, record["checkpoints"], strict=True):
        assert entry["slot"] == save["file"]
        entry.update(native_save_receipt=save)
    return {"capture_reference": tool["pin"](receipt), "log": tool["pin"](actions_file),
            "input_events": actions, "frames": observations, "option_colors": color_rows,
            "auto_toolbar": toolbar, "native_choices": native_choices, "scene_transitions": connected,
            "readback": bed, "original_exit_utc": record["original"]["original_exit_utc"],
            "earlier_coarse_03a_time": {"receipt_s": 842, "white_frame_s": 842.2,
                                      "caption_readable_s": 842.45, "h462_pc": 1204}}


def attach_voice(tool, audio, key, cues, metadata=None):
    original = dict(metadata or audio["rows"].get(key) or {})
    assert original["source_asset_key"] == cues["asset"]
    assert original["source_asset_sha256"] == cues["sha256"]
    selected = tool["voice_groups"]([(cues["recording"], sample) for sample in cues["windows"]])
    assert selected[0]["corroborating_windows"] >= 5
    audio["rows"][key] = {**original, "candidates": selected}


def collect(work, recalc):
    tool = runpy.run_path(str(ALIGN))
    nav = runpy.run_path(str(NAV))
    assert tool["digest"](ALIGN) == "f04c374a92d27dcfba2c408e95c003f4201f6f5de924b0b8ef9ea926204c1d77"
    assert tool["digest"](NAV) == "09de89aa9ea8767df676445e98f528ca189724aacdfaaffa815530a6d8385763"
    config = tool["read_json"](SETTINGS)
    parser = runpy.run_path(str(tool["PARSER"]))
    review = tool["read_json"](REVIEW)
    sounds = tool["read_json"](SOUND)
    by_visit = {}
    voice_meta = None
    pins = []
    for name, settings in config["visits"].items():
        prepared = profile(config, name)
        rows, source_pins = tool["relevant_sources"](prepared, parser)
        pins.extend(source_pins)
        visual_path = work / (name + "-visual.json")
        if recalc:
            write(visual_path, tool["extract_visual"](prepared, rows))
        visual = tool["read_json"](visual_path)
        if name == "natural":
            audio_path = work / "natural-audio.json"
            if recalc:
                write(audio_path, tool["extract_audio"](prepared, rows, visual))
            audio = tool["read_json"](audio_path)
            if audio.get("overlap") is None:
                raise ValueError("前后封片缺少跨录片校时")
            attach_voice(tool, audio, "OT:s01_02e.sob@20832", sounds["kaz1099_natural"])
            voice_meta = audio["rows"]["OT:s01_02e.sob@20832"]
        else:
            audio = {"overlap": None, "rows": {}, "source_inputs": []}
            if name == "load_e":
                attach_voice(tool, audio, "OT:s01_02e.sob@20832", sounds["kaz1099_restore"], voice_meta)
        file = work / (name + "-readback.json")
        write(file, {"rows": review[name]})
        manual = tool["reviewed_frames"](prepared, rows, file)
        scenes = {}
        for target in settings["targets"]:
            data = tool["merge_timeline"]({**prepared, "target_scene": target}, rows, [], visual, audio, manual)
            observed, held_out = [], []
            for row in data["rows"]:
                if row["caption"]:
                    row["reader"] = nav["published_reader"](row)
                    row["occurrence"] = f"{name}/{row['anchor']}"
                    observed.append(row)
                else:
                    held_out.append({"anchor": row["anchor"], "line": row["original"]["line"],
                                     "candidate_evidence": row.get("pending_recheck"),
                                     "reason": "此录像分段未看到对应正文"})
            scenes[target] = {"visible_occurrences": observed, "examined_unseen_neighbors": held_out,
                              "scanned_source_anchors": len(data["rows"])}
        by_visit[name] = {"recordings": data["recordings"], "overlap": data["overlap"], "scenes": scenes}
    pinned = {row["path"]: row for row in pins}
    nav_rows = [row for visit in by_visit.values() for group in visit["scenes"].values()
                for row in group["visible_occurrences"]]
    predecessor = tool["read_json"](PREDECESSOR)
    d1_rows = predecessor["scenes"]["s01_02d1"]["rows"]
    assert all(row["caption"] for row in d1_rows)
    seen_anchors = {row["anchor"] for row in nav_rows + d1_rows}
    denominators = {}
    for scene in DENOMINATOR_SCENES:
        all_original, _ = tool["read_source"](scene, parser)
        reached = sum(tool["anchor"](row) in seen_anchors for row in all_original)
        denominators[scene] = {"observed": reached, "whole_source": len(all_original),
                               "not_reached_in_these_visits": len(all_original) - reached}
    return {
        "schema": "ot-original-native-choice-visits/1",
        "scope": "同一原版会话的自然上项与三次原生读回，按实际可见访问分开登记",
        "fixed_inputs": list(pinned.values()) + [tool["pin"](f) for f in (SETTINGS, REVIEW, INTERFACE, SOUND, ALIGN, NAV)],
        "natural_scene_denominators": denominators,
        "counts": {"visible_occurrences": len(nav_rows), "distinct_original_anchors": len({r["anchor"] for r in nav_rows}),
                   "voice_onsets": sum(r["voice"].get("onset_s") is not None for r in nav_rows),
                   "pending_visible_occurrences": sum("pending_recheck" in r for r in nav_rows)},
        "initial_d1_full_evidence": tool["pin"](PREDECESSOR),
        "visits": by_visit, "source_interface": attest_interface(tool, config, parser),
    }


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--recalc", action="store_true")
    ap.add_argument("--output", type=Path, default=HERE / "原生分支原录时轴.json")
    args = ap.parse_args()
    write(args.output, collect(args.work, args.recalc))


if __name__ == "__main__":
    main()
