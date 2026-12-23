"""Join frozen original-recording timestamps to the current OT H462 anchors."""

import json
from collections import Counter
from pathlib import Path

TIMELINES = [
    ("首章", "OT首章完整原窗口AUTO-r01/fullframe-auto-timeline.json"),
    ("第二场", "OT首选与相邻原作编译-r01/连续原录对齐-r01/逐句原录时轴.json"),
    ("续片三场", "OT首选与相邻原作编译-r01/后续自然场原录对齐-r01/整批原录时轴.json"),
]
EXPECTED = {"OT:s01_01a.sob": 52, "OT:s01_02a.sob": 364, "OT:s01_02b.sob": 192,
            "OT:s01_02c.sob": 101, "OT:s01_02d1.sob": 18}
CLIP_LENGTHS = {"r04": 900.2, "r05": 1257.866, "r06": 1236.6}
OFFSETS = {"r04": 0, "r05": 856.259625, "r06": 2085.1245}


def read_json(path, sha, pin):
    return json.loads(pin(path, sha).read_bytes())


def point(clip, second, basis):
    if not 0 <= second < CLIP_LENGTHS[clip]:
        raise ValueError(f"Recording time out of known bounds: {clip} {second}")
    return {"clip": clip, "s": second, "basis": basis}


def clip_ref(base, spec):
    file = (base.WORKSPACE / spec["path"]).resolve()
    if not file.is_relative_to(base.CAPTURES) or file.suffix != ".mkv":
        raise ValueError(f"Not an approved recording: {file}")
    return {"url": base.to_url(file), "sha256": spec["sha256"], "bytes": file.stat().st_size,
            "duration_s": CLIP_LENGTHS[spec["id"]], "r04_clock_shift_s": OFFSETS[spec["id"]]}


def chapter_index(chapter, bilateral):
    assert bilateral["original_recording_sha256"] == chapter["sha256"]
    indexed = {item["source_pc"]["h462"]: item for item in bilateral["rows"]}
    for item in chapter["lines"]:
        pc = item["source_call_pc"]
        cross = indexed.pop(pc)
        assert cross["source_pc"]["operand"] == item["source_operand_pc"] and cross["id"] == item["line"]
        assert abs(cross["original"]["visible_glyph_ms"] / 1000 - item["first_visible_glyph_s"]) < 0.000001
        assert abs(cross["original"]["stable_text_pattern_ms"] / 1000 - item["first_settled_text_pattern_s"]) < 0.000001
        voice_time = item.get("matched_voice_onset_s")
        if voice_time is None:
            assert cross["audio"]["original_request"] is None
            voice_basis = "no_source_voice_token"
        else:
            assert cross["audio"]["original_request"] == item["r04_voice_use_id"]
            assert abs(cross["audio"]["native_mixed_onset_ms"] / 1000 - voice_time) < 0.000001
            voice_basis = "native_mixed_onset"
        yield {"scene": "OT:s01_01a.sob", "h462": pc, "operand": item["source_operand_pc"], "line": item["line"],
               "voice_use_id": item.get("r04_voice_use_id"),
               "points": {"caption": point("r04", item["first_settled_text_pattern_s"], "settled_text_pattern"),
                          "glyph": point("r04", item["first_visible_glyph_s"], "first_visible_glyph"),
                          **({"voice": point("r04", voice_time, voice_basis)} if voice_time is not None else {})},
               "voice_basis": voice_basis, "batch": "首章"}
    assert not indexed


def aligned_index(items, batch, edge_frames, chapter_entry=None):
    for item in items:
        original, caption, voice = (item[key] for key in ("original", "caption", "voice"))
        pc = original["h462_pc"]
        scene = f'OT:{original["scene"]}'
        ref = f"{scene}@{pc}"
        assert item["anchor"] == ref
        timeline_caption = point(caption["recording"], caption["observed_caption_s"], caption["confidence"])
        selected = {"caption": timeline_caption}
        if edge := edge_frames.get(ref):
            if (edge["recording"], edge["s"]) != (caption["recording"], caption["observed_caption_s"]):
                selected["caption"] = point(edge["recording"], edge["s"], "same_line_boundary_readback")
        if chapter_entry and chapter_entry["original_h462_pc"] == pc:
            selected["glyph"] = point("r04", chapter_entry["first_visible_glyph_s"], "first_visible_glyph")
        if "onset_s" in voice:
            selected["voice"] = point(voice["recording"], voice["onset_s"], voice["status"])
        else:
            assert voice["status"] == "no_source_voice_token"
        yield {"scene": scene, "h462": pc, "operand": original["operand_pc"], "line": original["line"],
               "record_sha256": original["record_sha256"], "voice_token": voice.get("source_token"),
               "points": selected, "voice_basis": voice["status"], "batch": batch,
               **({"timeline_caption_alternate": timeline_caption} if selected["caption"] != timeline_caption else {})}


def build(base, older, previous, current, configuration, candidate=False, check_media=False):
    root = base.FORMAL / "执行稿"
    original_data = {}
    batches = {}
    for name, default_path in TIMELINES:
        config = configuration["batches"][name]
        source = root / config.get("path", default_path)
        original_data[name] = read_json(source, config["sha256"], older.pin)
        review = config.get("review")
        if review:
            review_file = base.WORKSPACE / review["path"]
            older.pin(review_file, review["sha256"])
        batches[name] = {"timeline": base.to_url(source), "timeline_sha256": config["sha256"],
                         "review": base.to_url(review_file) if review else None,
                         "review_sha256": review["sha256"] if review else None}

    chapter, second, sequel = (original_data[name] for name, _ in TIMELINES)
    bilateral_input = configuration["bilateral"]
    bilateral = read_json(root / bilateral_input["path"], bilateral_input["sha256"], older.pin)
    assert bilateral["inputs"][(root / TIMELINES[0][1]).as_posix()] == batches["首章"]["timeline_sha256"]
    assert bilateral["original_end_observations"]["next"] == chapter["next"]
    assert second["overlap"]["recordings"] == ["r04", "r05"]
    assert second["overlap"]["measured_offset_s"] == OFFSETS["r05"]
    assert sequel["overlap"]["recordings"] == ["r05", "r06"]
    assert abs(sequel["overlap"]["measured_offset_s"] - (OFFSETS["r06"] - OFFSETS["r05"])) < 0.00000001

    clips = {}
    for spec in second["recordings"] + sequel["recordings"]:
        data = clip_ref(base, spec)
        clip = spec["id"]
        assert clips.get(clip, data) == data
        clips[clip] = data
        if check_media:
            file = base.resolve_url(data["url"])
            older.pin(file, data["sha256"])
    assert base.to_url(Path(chapter["recording"])) == clips["r04"]["url"]
    assert chapter["sha256"] == clips["r04"]["sha256"]

    edges = sequel["observed_original_interface"]["scene_edges"]
    frames = {item["source"]: item["frame"] for edge in edges for item in [edge["first"], edge["last"]]}
    seek_frames = {key: frames[key] for key in (
        "OT:s01_02b.sob@848", "OT:s01_02b.sob@34204", "OT:s01_02c.sob@1052",
        "OT:s01_02c.sob@15484", "OT:s01_02d1.sob@972", "OT:s01_02d1.sob@2932"
    )}
    all_rows = [*chapter_index(chapter, bilateral), *aligned_index(second["rows"], "第二场", {}, chapter["next"])]
    all_rows += list(aligned_index((item for scene in sequel["scenes"].values() for item in scene["rows"]),
                                   "续片三场", seek_frames))
    assert Counter(item["scene"] for item in all_rows) == EXPECTED
    source_index = {}
    scene_info = {}
    for scene in EXPECTED:
        row = current[scene]
        director, reading, machine = (previous.target(row, key) for key in ("source_reader", "earlier_reader", "machine"))
        current_ids, reader_ids = older.ids(director), older.ids(reading)
        script = json.loads(machine.read_bytes())
        assert script["node_id"] == scene
        source_index[scene] = {item["h462_pc"]: item for item in script["original_dialogue_submissions"]}
        assert len(source_index[scene]) == EXPECTED[scene]
        scene_info[scene] = {"title": row["title"], "director": base.to_url(director), "chinese": base.to_url(reading),
                             "machine": base.to_url(machine), "machine_sha256": older.file_sha(machine),
                             "_current_ids": current_ids, "_reader_ids": reader_ids}
    result = {}
    for item in all_rows:
        scene, pc = item["scene"], item["h462"]
        old = source_index[scene].pop(pc)
        actual = scene_info[scene]
        dom_id = f"h462-{pc}"
        assert (item["operand"], item["line"], dom_id) == (old["operand_pc"], old["line_id"], old["director_anchor"])
        assert dom_id in actual["_current_ids"]
        assert item["line"] in actual["_reader_ids"]
        if item["batch"] == "首章":
            candidate_voice = old.get("voice_asset_candidate") or {}
            assert item["voice_use_id"] == candidate_voice.get("use_id")
        else:
            assert item["record_sha256"] == old["raw_record_sha256_excluding_NUL"]
            assert item["voice_token"] == old.get("voice_token")
        item["director_anchor"] = dom_id
        ref = f"{scene}@{pc}"
        assert ref not in result
        if batches[item["batch"]]["review"] or candidate:
            result[ref] = item
    assert not any(source_index.values())
    for info in scene_info.values():
        del info["_current_ids"], info["_reader_ids"]
    used = {point["clip"] for item in result.values() for point in item["points"].values()}
    boundaries = {}
    if {"r04", "r05"} <= used:
        boundaries["r04_minus_r05_s"] = second["overlap"]["measured_offset_s"]
    if {"r05", "r06"} <= used:
        boundaries["r05_minus_r06_s"] = sequel["overlap"]["measured_offset_s"]
    return {"timeline_batches": batches, "clips": {key: value for key, value in clips.items() if key in used},
            "scenes": scene_info, "rows": result, "overlap": boundaries,
            "interface_reference": edges if candidate or batches["续片三场"]["review"] else [],
            "native_bilateral_sha256": bilateral_input["sha256"]}

