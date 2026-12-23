"""Publish OTV observation pages with verified links to existing dialogue and media identities."""
import argparse
from collections import Counter
from contextlib import closing
from hashlib import file_digest, sha256
from html import unescape
import json
from pathlib import Path
import re
import sqlite3

from 渲染 import index_page, scene_page

HERE = Path(__file__).resolve().parent
OTV = HERE.parent
WORKSPACE = next(p for p in OTV.parents if (p / "AGENTS.md").is_file())
BOOK = OTV.parents[1] / "演出读本/各场"
CORPUS = OTV.parents[2] / "scene_otv.jsonl"
R02 = OTV / "原作核验-r02"
MEDIA = OTV.parents[3] / "游戏资源库/五源定稿候选/r02"
LIBRARY_HASH = "91a57e207a99a6120898760f54ff6edb4db0094a037d9f5ea02d7a34928e007b"
R02_HASH = "69bbced70bbcb253d31d0cb94863558e89937d6aa8ce804fb6b4b99d169070cc"
PROOF = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114/otv-20261121")
TRANSITION_REVIEW = PROOF / "review-source-rule-transitions-full-r01/review.md"
GRAPHICS_REVIEW = PROOF / "review-source-active-graphics-full-r01/review.md"
BODY_BLOCK = re.compile(r'<article\b[^>]*\bid="line-(\d+)"[^>]*>(.*?)</article>', re.S)
DIALOGUE = re.compile(r'<p class="dialogue">(?:<span class="speaker">(.*?)</span>)?(.*?)</p>', re.S)
ACTION_WITNESS = {
    1: ("S02_03F", "Task2900", "0x8104cf01"),
    2: ("P04_01C", "Task2770", "0x8104d5d5"),
    6: ("S01_03A", "Task630", "0x8104e8b5"),
}


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def unpack(path):
    return json.loads(path.read_text(encoding="utf-8"))


def compact(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def relative_workspace(path):
    return path.relative_to(WORKSPACE).as_posix()


def emit(path, content, write):
    encoded = content.encode("utf-8")
    destination = HERE / path
    if write and not destination.exists():
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(encoded)
    else:
        assert destination.read_bytes() == encoded, path
    return sha256(encoded).hexdigest()


def read_body(scene, base, native, corpus):
    if not any(row["body_reference"] for row in base["records"]):
        return {}, None
    source = native["body_alignment"]
    start, length = source["offset"], source["length"]
    source_bytes = corpus[start:start + length]
    assert sha256(source_bytes).hexdigest() == source["sha256"], scene
    source_lines = json.loads(source_bytes)["lines"]
    existing = {row["seq"]: row for row in source_lines}
    assert len(existing) == len(source_lines), scene
    html_file, = BOOK.glob(f"OTV_{scene}-*.html")
    html_bytes = html_file.read_bytes()
    rendered = {}
    anchors = set()
    for seq, block in BODY_BLOCK.findall(html_bytes.decode("utf-8")):
        dialogue = DIALOGUE.search(block)
        assert seq not in anchors, (scene, seq)
        anchors.add(seq)
        if dialogue:
            speaker, text = dialogue.groups()
            rendered[int(seq)] = (unescape(speaker or ""), unescape(text))
    return (existing, rendered), {
        "reader": relative_workspace(html_file),
        "reader_sha256": sha256(html_bytes).hexdigest(),
        "corpus": relative_workspace(CORPUS),
        "corpus_byte_range": [start, start + length],
        "corpus_region_sha256": source["sha256"],
    }


def verified_dialogue(reference, source, observed_by_anchor, native_call):
    seq = reference["seq"]
    line = source[seq]
    assert line["cn"] and observed_by_anchor[seq] == (line["speaker"], line["cn"]), seq
    assert sha256(line["cn"].encode("utf-8")).hexdigest() == reference["cn_sha256"], seq
    jp_anchor_hash = reference["jp_sha256"]
    assert jp_anchor_hash in {
        sha256(line["jp"].encode("utf-8")).hexdigest(),
        sha256(line["jp"].replace("\\n", "\n").encode("utf-8")).hexdigest(),
        sha256(line["jp"].replace("\n", "\\n").encode("utf-8")).hexdigest(),
    }, seq
    return {**reference, "reader_fragment": f"line-{seq}", "speaker_cn": line["speaker"],
            "speaker_jp": line["speaker_jp"], "original_name_selector": native_call["parameters"]["values"].get("Name"),
            "line_kind": line["kind"], "rendered_anchor_text_matches_corpus": True}


def frozen_calls():
    catalog = MEDIA / "catalog.sqlite3"
    verify = unpack(MEDIA / "verification.json")
    independent = unpack(MEDIA / "evidence-verification.json")
    assert not (MEDIA / "catalog.sqlite3-journal").exists()
    assert digest(catalog) == verify["catalog_sha256"] == independent["catalog_sha256"] == LIBRARY_HASH
    parts = {}
    calls = {}
    with closing(sqlite3.connect(catalog.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        db.row_factory = sqlite3.Row
        for row in db.execute(
            "SELECT use_id,scene,site_json,asset_key,scope_status,selection_status,"
            "canonical_id,reason,geometry_json FROM asset_call WHERE source='OTV' AND use_id IS NOT NULL"
        ):
            assert row["use_id"] not in calls
            calls[row["use_id"]] = dict(row)
        for row in db.execute(
            "SELECT DISTINCT p.canonical_id,p.part,o.object_id,o.relative_path,o.byte_sha256,o.bytes "
            "FROM asset_call c JOIN asset_part p USING(canonical_id) JOIN media_object o USING(object_id) "
            "WHERE c.source='OTV' AND c.canonical_id IS NOT NULL"
        ):
            parts.setdefault(row["canonical_id"], []).append(dict(row))
    for objects in parts.values():
        objects.sort(key=lambda p: (p["part"], p["object_id"]))
    return calls, parts


def join_media(scene, use, frozen, parts, paths):
    binding = frozen[use["use_id"]]
    assert (binding["scene"], json.loads(binding["site_json"]), binding["asset_key"]) == (
        scene, use["site"], use["asset_key"]
    ), (scene, use["use_id"])
    entity = binding["canonical_id"]
    if use["asset_key"] is not None:
        assert binding["scope_status"] == "selected" and entity is not None, (scene, use["use_id"])
    else:
        assert entity is None, (scene, use["use_id"])
    objects = parts[entity] if entity else []
    selected = []
    for blob in objects:
        relative = blob["relative_path"]
        if relative not in paths:
            path = (MEDIA / relative).resolve()
            assert path.is_relative_to(MEDIA.resolve()) and path.stat().st_size == blob["bytes"], relative
            paths.add(relative)
        selected.append({k: blob[k] for k in ("part", "object_id", "relative_path", "byte_sha256")})
    return {**use,
            "final_catalog_selection": {"scope": binding["scope_status"], "status": binding["selection_status"],
                                        "canonical_id": entity, "reason": binding["reason"],
                                        "geometry": json.loads(binding["geometry_json"] or "null"),
                                        "objects": selected}}


def note_action(observation):
    if not observation.get("action_variant") or observation["type"] not in ACTION_WITNESS:
        return False
    kind = observation["type"]
    scene, task, pc = ACTION_WITNESS[kind]
    observation["stage_evidence"] = {
        "original_call_and_parameters": "this_site_static",
        "two_capture_ready_bytes_equal": {"values": [1, 1], "coverage": "same_command_family"},
        "slot_25_construction_and_first_gxm_registration": {
            "coverage": "type_matched_controlled_sample", "scene": scene, "task": task, "cpu_site": pc,
        },
        "shader_analysis": "original_shader_bytes_and_controlled_parameters",
        "registration_result": "pending", "actual_adoption": "pending",
        "actual_slot_release": "pending", "actual_original_queue_advance": "pending",
        "device_composition_and_timing": "pending",
        "proof": [TRANSITION_REVIEW.as_posix(), GRAPHICS_REVIEW.as_posix()],
    }
    observation["device_limits"] = list(dict.fromkeys(observation["device_limits"] + [
        "gxm_registration_result", "actual_adoption", "actual_slot_release", "original_queue_advance"
    ]))
    observation["note_zh"] += (
        f"Type{kind} 的对照取 {scene} {task}。双面就绪是同族机制证据，"
        "本类型原动态到首次 GXM 注册请求。注册返回、实际采纳、槽释放、任务放行以及上屏时点待实证。"
    )
    return True


def publish(write):
    assert digest(R02 / "回执.json") == R02_HASH
    earlier = unpack(R02 / "回执.json")
    for path, expected in earlier["outputs_sha256"].items():
        assert digest(R02 / path) == expected, path
    native_entries = [json.loads(line) for line in (OTV / "逐场索引.jsonl").read_text(encoding="utf-8").splitlines()]
    media_calls, media_parts = frozen_calls()
    corpus = CORPUS.read_bytes()
    used_native = set()
    loaded_paths = set()
    updated_types = Counter()
    media_states = Counter()
    scene_outputs = {}
    scenes = {}
    readers = {}
    totals = Counter()
    ed = None
    for entry in native_entries:
        name = entry["scene"]
        base = unpack(R02 / "场景" / f"{name}.json")
        baseline = OTV / entry["path"]
        assert digest(baseline) == entry["sha256"]
        native = unpack(baseline)
        body_rows, source = read_body(name, base, native, corpus)
        if source:
            source_rows, anchor_rows = body_rows
            readers[source["reader"]] = source["reader_sha256"]
        for row, origin in zip(base["records"], native["calls"], strict=True):
            site = row["site"]
            assert site["byte"][0] == origin["coordinate"]["start"]
            if note_action(row["observation"]):
                updated_types[str(row["observation"]["type"])] += 1
            if row["body_reference"] is not None:
                assert source is not None, name
                row["body_reference"] = verified_dialogue(row["body_reference"], source_rows, anchor_rows, origin)
                totals["body"] += 1
            for index, use in enumerate(row["uses"]):
                use_id = use["use_id"]
                assert use_id not in used_native
                used_native.add(use_id)
                joined = join_media(name, use, media_calls, media_parts, loaded_paths)
                row["uses"][index] = joined
                chosen = joined["final_catalog_selection"]
                media_states[chosen["status"]] += 1
                if use_id == 556880:
                    ed = chosen
        base["release"] = "OTV-original-audit-r03"
        base["existing_body_reader"] = source
        base["media_catalog"] = {"version": MEDIA.name, "path_base": relative_workspace(MEDIA), "sha256": LIBRARY_HASH}
        totals["records"] += len(base["records"])
        scenes[name] = base
    assert len(scenes) == 28 and totals == {"records": 7248, "body": 4323} and len(used_native) == 35407
    assert updated_types == {"1": 6, "2": 13, "6": 11}, updated_types
    assert sum(count for state, count in media_states.items() if state.startswith("selected_")) == 12395
    movie, = ed["objects"]
    movie_hash = "1d0492c4567a8b1a9d073fd98146ee61ff19899916f2ee8241d3588959c0c021"
    assert ed["status"] == "selected_user_movie" and ed["geometry"]["preserve_video_aspect"]
    assert movie["byte_sha256"] == movie_hash == digest(MEDIA / movie["relative_path"])
    order = ["S01_14J2", *sorted(set(scenes) - {"S01_14J2"})]
    assert len(readers) == 27 and sum(media_states.values()) == 35407
    for position, name in enumerate(order):
        scene = scenes[name]
        document = HERE / "场景" / f"{name}.html"
        previous = order[position - 1] if position else None
        successor = order[position + 1] if position + 1 < len(order) else None
        scene_outputs[f"场景/{name}.json"] = emit(f"场景/{name}.json", compact(scene) + "\n", write)
        scene_outputs[f"场景/{name}.html"] = emit(f"场景/{name}.html",
            scene_page(document, WORKSPACE, scene, previous, successor), write)
    scene_outputs["索引.html"] = emit("索引.html", index_page(order), write)
    receipt = {"release": "OTV-original-audit-r03", "previous_receipt_sha256": R02_HASH,
               "corpus_sha256": sha256(corpus).hexdigest(), "body_reader_sha256": readers,
               "action_proof_sha256": {p.as_posix(): digest(p) for p in (TRANSITION_REVIEW, GRAPHICS_REVIEW)},
               "tools_sha256": {p.name: digest(p) for p in (HERE / "复算.py", HERE / "渲染.py")},
               "action_bounded_types": updated_types, "total": totals,
               "asset_catalog": {"version": MEDIA.name, "sha256": LIBRARY_HASH,
                                 "receipt_sha256": digest(MEDIA / "verification.json"),
                                 "evidence_receipt_sha256": digest(MEDIA / "evidence-verification.json"),
                                 "use_count": len(used_native), "selection_statuses": media_states,
                                 "referenced_object_paths_checked": len(loaded_paths), "ed_sha256": movie_hash},
               "actual_render_audio_and_player_route": "pending", "outputs_sha256": scene_outputs}
    result = emit("回执.json", compact(receipt) + "\n", write)
    print(compact({"receipt_sha256": result, "scenes": len(scenes), "total": totals, "types": updated_types,
                   "uses": len(used_native), "selection_statuses": media_states,
                   "media_paths": len(loaded_paths)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Create missing fixed files")
    publish(parser.parse_args().write)
