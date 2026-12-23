"""Compare admitted NP source anchors, build16's installed steps and the r05 catalog."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

HERE = Path(__file__).resolve().parent
NP = HERE.parent
RESOURCES = NP.parents[3]
ROOT = next(p for p in HERE.parents if (p / "Galgame.md").is_file())
NATIVE = NP / "np-r02"
FINAL_DB = RESOURCES / "游戏资源库/五源定稿候选/r05/catalog.sqlite3"
INSTALL = ROOT / "成品/我们没有翅膀_Godot试玩"
DATA = INSTALL / "formal_data"
PACK = DATA / "执行稿/r07"
BUILD = ROOT / "临时/Godot-r07-program-release-hotfix-r06/build-16"
BASELINES = {
    "Wingless.exe": "d34d36f3be1a6c49c56525ae86469b92e4f417ddf0b43cf00dd80c385c4b0562",
    "Wingless.pck": "a2f672477a0937ead298b40185714135eb43a4a17c6c39566b41f2690aea0845",
    "r05": "42ff4111be163ff405ac681f357e6800e953048e90f96c2c33812961622aaf93",
}
OVERLAYS = ("presentation-visual-chapter01-v2.json", "presentation-audio-chapter01.json")
HOST_FILES = (
    "data_paths.gd", "vendor/execution_store.gd", "session.gd", "session_cues.gd", "side_host.gd", "side_np.gd",
    "player.gd", "player_storage.gd", "presentation.gd", "presentation_stage.gd",
    "presentation_catalog.gd", "presentation_audio_ot.gd", "navigation_history.gd",
    "chapter_av_restore.gd", "presentation_staff_roll.gd",
)
FAMILY = {
    "paired_audio": "bgm", "fade_paired_audio": "bgm", "audio_stop": "audio_stop",
    "voice_first_miss": "voice", "voice_present": "voice", "short_audio": "se", "short_audio_fade": "se",
    "face_bind": "face", "print": "print", "move_bustshot": "motion", "fade_bustshot": "motion",
    "recip_bustshot": "motion", "shake_bustshot": "motion", "stop_bustshot_shake": "motion",
    "scroll": "motion", "wait_for_scroll": "motion", "quake": "motion", "stop_quake": "motion",
}


def digest(path):
    with path.open("rb") as file:
        h = sha256()
        while block := file.read(1024 * 1024):
            h.update(block)
    return h.hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def json_lines(path):
    with path.open(encoding="utf-8-sig") as f:
        return [json.loads(line) for line in f if line.strip()]


def project_ref(path, expected=None):
    checksum = digest(path)
    if expected is not None:
        assert checksum == expected, (path, checksum)
    relative = path.relative_to(ROOT)
    return {"path": relative.as_posix(), "sha256": checksum}


def subset(path, *, skip=()):
    return [row for row in read(path)["scenes"] if row["source"] == "NP" and row["scene"] not in skip]


def identity(value):
    return value if isinstance(value, dict) else {}


def raw_site(step):
    site = step.get("origin", {}).get("site")
    return site.get("site", site) if isinstance(site, dict) else {}


def key(site):
    return site.get("coordinate", "CODE"), site.get(site.get("coordinate", "CODE"))


def source_anchor(row):
    return {"coordinate": row["site"]["coordinate"], **{k: row["site"][k] for k in ("CODE", "FILE") if k in row["site"]}}


def installed_rows(asset_index):
    indexed = defaultdict(list)
    by_step = defaultdict(list)
    for ordinal, row in enumerate(asset_index):
        ref = row["reference"]
        detail = {"row": ordinal, "status": row["status"], "reason": row.get("reason"),
                  "kind": row.get("kind"), "reference": ref, "files": row.get("files", {}),
                  "operation": row.get("operation"), "native_dependency": row.get("native_dependency")}
        by_step[ref["step_id"]].append(detail)
        if ref.get("use_id") is not None and str(ref["use_id"]).isdigit():
            indexed[int(ref["use_id"])].append(detail)
    return indexed, by_step


def runtime_pick(candidates, wanted, kind):
    rows = [r for r in candidates if r["kind"] in (None, kind) and not r["native_dependency"] and
            all(r["reference"].get(k) == wanted[k] for k in
                ("asset_key", "product_asset", "use_id", "site", "intent", "job_id") if wanted.get(k) is not None)]
    def rank(row):
        return 10 * (row["status"] == "staged") + (row["reason"] != "explicit_product_fallback")
    if not rows:
        return None
    best = max(map(rank, rows))
    finalists = [r for r in rows if rank(r) == best]
    primary = finalists[0]
    if any((r["files"], r["operation"]) != (primary["files"], primary["operation"]) for r in finalists[1:]):
        return {"reason": "ambiguous_exact_media_reference", "rows": [r["row"] for r in finalists]}
    return {"row": primary["row"], "path": primary["files"].get("main"),
            "reason": primary["reason"], "reference": primary["reference"]}


def r05_calls():
    with sqlite3.connect(FINAL_DB.as_uri() + "?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        objects = defaultdict(list)
        statement = """SELECT p.canonical_id,p.part,o.object_id,o.relative_path,o.byte_sha256 FROM asset_part p
                       JOIN media_object o ON p.object_id=o.object_id
                       WHERE EXISTS (SELECT 1 FROM asset_call a WHERE a.source='NP' AND a.canonical_id=p.canonical_id)
                       ORDER BY p.canonical_id,p.part"""
        for row in db.execute(statement):
            rec = dict(row)
            objects[rec.pop("canonical_id")].append(rec)
        inherited = {r["use_id"]: dict(r) for r in db.execute("""
                    SELECT i.* FROM asset_inheritance i JOIN asset_call a ON a.use_id=i.use_id WHERE a.source='NP'""")}
        result = {}
        for row in db.execute("SELECT * FROM asset_call WHERE source='NP' ORDER BY pc,use_id"):
            use = dict(row)
            uid = use["use_id"]
            assert uid not in result
            result[uid] = {k: use[k] for k in ("call_id", "scene", "asset_key", "kind", "role", "selection_status",
                                               "canonical_id", "reason")}
            result[uid]["site"] = json.loads(use["site_json"])
            result[uid]["geometry"] = json.loads(use["geometry_json"]) if use["geometry_json"] else None
            result[uid]["parts"] = objects.get(use["canonical_id"], [])
            if uid in inherited:
                prev = inherited[uid]
                result[uid]["runtime_inheritance"] = {
                    "producer_use_id": prev["producer_use_id"],
                    "canonical_id_if_active": prev["canonical_id_if_producer_still_active"],
                    "active_slot": json.loads(prev["runtime_slot_json"]),
                    "guard": prev["original_guard"], "file_load": bool(prev["file_load_at_this_call"]),
                }
    return result


def manuscript(document):
    ref = document.get("text_source")
    if not ref:
        return {}
    path = DATA / "text" / ref["file"]
    with path.open("rb") as content:
        content.seek(ref["offset"])
        data = content.read(ref["length"])
    assert sha256(data).hexdigest() == ref["sha256"]
    source = json.loads(data.decode("utf-8-sig"))
    assert source["scene_id"] == ref["legacy_scene_id"]
    return {x["seq"]: x for x in source["lines"]}


def installed_voice(step, by_step):
    wanted = identity(step.get("voice"))
    request = step.get("voice_request")
    return {"legacy_requested_name": request, "voice_gate": step.get("voice_gate"),
            "lookup": runtime_pick(by_step.get(step["id"], []), wanted, "audio") if request or wanted else None}


def step_card(step, order):
    return {"order": order, "id": step["id"], "kind": step["kind"], "command": step.get("command"),
            "resolver": step.get("resolver"), "origin": step["origin"]}


def production_actions(steps, by_step):
    actions = []
    upcoming = None
    for order, step in reversed(list(enumerate(steps))):
        if step["kind"] == "line":
            upcoming = step["id"]
        if step["kind"] != "action" or step["origin"]["system"] != "legacy_production":
            continue
        wanted = identity(step.get("media"))
        kind = "audio" if step["command"].startswith("audio.") else "image"
        lookup = runtime_pick(by_step.get(step["id"], []), wanted, kind)
        actions.append({**step_card(step, order), "before_line_step": upcoming,
                        "lookup": lookup, "args": step.get("args", {}), "media": wanted})
    return list(reversed(actions))


def print_row(site, line_step, body, voice, installed_media):
    ref = site["line_ref"]
    result = {"line_ref": {k: ref[k] for k in ("scene", "seq", "cn_sha256", "original_speaker")},
              "source_voice_setup_use_id": voice["use_id"] if voice else None}
    if line_step is None:
        result["installed"] = {"status": "original_print_has_no_default_line"}
        return result
    current = installed_voice(line_step, installed_media)
    current["speaker"] = body["speaker"]
    current["speaker_matches_original"] = body["speaker"] == ref["original_speaker"]
    current["same_cn_payload"] = sha256(body["cn"].encode("utf-8")).hexdigest() == ref["cn_sha256"]
    if voice:
        if voice["lookup_rule"].endswith(".present"):
            voice_asset = voice["offline_playability"]["ogg_sha256"]
            candidate = identity(current["lookup"]).get("path") or ""
            current["source_audio_file_matches"] = bool(candidate) and digest(DATA / candidate.removeprefix("res://")) == voice_asset
        else:
            current["source_request_first_miss"] = True
            current["legacy_substitution_found"] = bool(identity(current["lookup"]).get("path"))
    else:
        current["legacy_request_without_source_setup"] = bool(current["legacy_requested_name"])
        current["legacy_voice_candidate_without_source_setup"] = bool(identity(current["lookup"]).get("path"))
    result["installed"] = {"status": "legacy_line", "step": line_step["id"], **current}
    return result


def scene_compare(entry, media_row, original, voices, assets):
    executed = project_ref(PACK / entry["file"], entry["sha256"])
    installed = read(PACK / entry["file"])
    scene = entry["scene"]
    steps = installed["steps"]
    body = manuscript(installed)
    by_seq = {s["line_ref"]["seq"]: s for s in steps if s["kind"] == "line"}
    by_id = {s["id"]: s for s in steps}
    assert len(by_id) == len(steps) and len(by_seq) == sum(s["kind"] == "line" for s in steps)
    native_by_pos = {(x["step"]["args"]["code_offset"], x["step"]["args"]["file_offset"]): x
                     for x in installed.get("native_controls", [])
                     if "code_offset" in x["step"].get("args", {}) and "file_offset" in x["step"]["args"]}
    installed_index, installed_media = installed_rows(read(DATA / media_row["file"]) if media_row else [])
    active_origin = defaultdict(list)
    for index, s in enumerate(steps):
        if s.get("origin", {}).get("system") != "NP":
            continue
        loc = raw_site(s)
        active_origin[key(loc)].append(step_card(s, index))
    orig_voice = {r["following_print"]["site"]["CODE"]: r for r in voices if r["following_print"]}
    orig_voice_at = {r["site"]["CODE"]: r for r in voices}
    placements = []
    printed = set()
    for site in original["sites"]:
        anchor = source_anchor(site)
        code, file = anchor.get("CODE"), anchor.get("FILE")
        listed = native_by_pos.get((code, file))
        record = {"scene": scene, "source": anchor, "operation": site["operation"],
                  "rule": site["rule"], "family": FAMILY.get(site["rule"], "other"),
                  "guard": site["cursor_condition"], "use_ids": site["resource_use_ids"]}
        if site["rule"] != "print":
            record["source_arguments_push_order"] = site["encoded_push_order"]
            record["continuation"] = site["continuation"]
        if listed:
            sid = listed["step"]["id"]
            record["host_side_table"] = {"step": sid, "command": listed["step"].get("command"),
                                         "handler": listed.get("host_handler"), "in_default_steps": sid in by_id}
        matches = active_origin.get(key(anchor), [])
        if matches:
            record["explicit_host_steps_at_same_coordinate"] = matches
        if site["rule"] == "print":
            seq = site["line_ref"]["seq"]
            printed.add(seq)
            record.update(print_row(site, by_seq.get(seq), body.get(seq), orig_voice.get(code), installed_media))
        if code in orig_voice_at:
            voice = orig_voice_at[code]
            record["voice"] = {"use_id": voice["use_id"], "name": voice["requested_name"],
                               "rule": voice["lookup_rule"], "physical_lane": voice["physical_lane"],
                               "continuation": voice["original_continuation"]}
        placements.append(record)
    counts = Counter(x["family"] for x in placements)
    print_calls = [r["installed"] for r in placements if r["rule"] == "print"]
    selected_assets = []
    for uid in sorted(assets):
        row = assets[uid]
        selected_assets.append({"use_id": uid, **row, "installed_exact_rows": installed_index.get(uid, [])})
    specials = [step_card(s, i) for i, s in enumerate(steps) if s.get("resolver", "").startswith("np.")]
    return ({
        "scene": scene, "build16_scene": executed, "build16_media_shard": project_ref(DATA / media_row["file"]) if media_row else None,
        "source_scene": project_ref(NATIVE / "各场" / (scene.split(":")[-1] + ".json")),
        "default_entry": installed["entry"], "default_steps": dict(Counter(s["kind"] for s in steps)),
        "legacy_steps": production_actions(steps, installed_media),
        "legacy_jumps": [{"step": s["id"], "target": s.get("target")} for s in steps if s["kind"] == "jump"],
        "distinct_original_print_text_anchors": len(printed),
        "native_controls_count": len(installed.get("native_controls", [])),
        "native_controls_placed_count": sum(s["step"]["id"] in by_id for s in installed.get("native_controls", [])),
        "special_dispatch": specials, "legacy_lines_without_original_print_seq": sorted(set(by_seq) - printed),
        "original_sites_by_family": dict(counts),
        "original_prints_without_default_line": sum(r["status"] != "legacy_line" for r in print_calls),
        "origin_nameplate_differences": sum(r.get("speaker_matches_original") is False for r in print_calls),
        "default_voice_without_source_setup": sum(r.get("legacy_request_without_source_setup", False) for r in print_calls),
        "default_voice_asset_without_source_setup": sum(r.get("legacy_voice_candidate_without_source_setup", False)
                                                       for r in print_calls),
        "source_present_voice_matches": sum(r.get("source_audio_file_matches", False) for r in print_calls),
        "source_miss_with_legacy_audio_candidate": sum(r.get("legacy_substitution_found", False) for r in print_calls),
    }, placements, selected_assets)


def group_by_scene(input_rows):
    result = defaultdict(list)
    for row in input_rows:
        result[row["scene"]].append(row)
    return result


def collect():
    pins = {leaf: project_ref(INSTALL / leaf, expected) if leaf != "r05" else project_ref(FINAL_DB, expected)
            for leaf, expected in BASELINES.items()}
    manifest_path = PACK / "manifest.json"
    manifest = read(manifest_path)
    np_scenes = [e for e in manifest["scenes"] if e["source"] == "NP"]
    index_path = DATA / "presentation-media-index.json"
    shards = {e["scene"]: e for e in subset(index_path)}
    fixed_files = {r["File"].replace(chr(92), "/"): r["SHA256"].lower()
                   for r in read(BUILD / "formal-source-sha256.json")}
    host = {f: project_ref(BUILD / "project/formal" / f, fixed_files["formal/" + f]) for f in HOST_FILES}
    overlays = []
    for fn in OVERLAYS:
        path = DATA / fn
        spec = read(path)
        assert spec["scene_tree_sha256"] == manifest["scene_tree_sha256"]
        assert not any(x["source"] == "NP" for x in spec["scenes"])
        overlays.append({**project_ref(path), "scene_counts": dict(Counter(x["source"] for x in spec["scenes"]))})

    ref_r05 = r05_calls()
    orig_use_file = NATIVE / "原位素材用点.jsonl"
    np_use = {row["use_id"]: row for row in json_lines(orig_use_file)}
    assert set(np_use) <= set(ref_r05)
    for uid, row in np_use.items():
        catalog = ref_r05[uid]
        assert row["scene"] == catalog["scene"] and row["site"] == catalog["site"], (uid, row["site"], catalog["site"])
    candidate_missing = sorted(set(ref_r05) - set(np_use))
    assert all(ref_r05[u]["selection_status"] == "candidate" for u in candidate_missing)
    voices = group_by_scene(json_lines(NATIVE / "原语音用点.jsonl"))
    results, placements, assets = [], [], []
    for entry in np_scenes:
        scene = entry["scene"]
        original = read(NATIVE / "各场" / (scene.split(":")[-1] + ".json"))
        assert original["scene"] == scene
        own_assets = {u: v for u, v in ref_r05.items() if v["scene"] == scene}
        summary, mapped, materials = scene_compare(entry, shards.get(scene), original, voices[scene], own_assets)
        results.append(summary)
        placements.extend(mapped)
        assets.extend(materials)
    assert len(results) == 32 and len(assets) == len(ref_r05)
    services = DATA / "presentation-services.json"
    service_spec = read(services)["services"]["np-asuka-ending"]
    installed_service = {scene: {"allow_skip": info["allow_skip"], "steps": info["steps"]}
                         for scene, info in service_spec.items()}
    return ({
        "baseline": pins, "scope": "installed default paths, static only; no game runtime launched",
        "scene_tree_sha256": manifest["scene_tree_sha256"], "execution_manifest": project_ref(manifest_path),
        "media_index": project_ref(index_path), "overlays": overlays, "host_source": host,
        "original_uses": project_ref(orig_use_file),
        "asset_catalogue_only_conditional_candidates": candidate_missing,
        "explicit_services": {"manifest": project_ref(services), "np-asuka-ending": installed_service},
        "scene_count": len(results), "source_sites": len(placements), "r05_use_rows": len(assets),
        "count_source_rules": dict(Counter(row["rule"] for row in placements)),
        "count_r05_select": dict(Counter(row["selection_status"] for row in assets)),
        "total_default_steps": dict(sum((Counter(r["default_steps"]) for r in results), Counter())),
        "total_native_controls": sum(r["native_controls_count"] for r in results),
        "total_native_controls_placed_in_default": sum(r["native_controls_placed_count"] for r in results),
        "common_coverage": {k: sum(r[k] for r in results) for k in (
            "original_prints_without_default_line", "origin_nameplate_differences", "default_voice_without_source_setup",
            "default_voice_asset_without_source_setup", "source_present_voice_matches", "source_miss_with_legacy_audio_candidate",
            "distinct_original_print_text_anchors")},
    }, results, placements, assets)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    summary, scenes, sites, assets = collect()
    files = {"范围与固定入口.json": json.dumps(summary, indent=2, ensure_ascii=False) + "\n"}
    for name, rows in (("逐场对照.jsonl", scenes), ("原位差量.jsonl", sites), ("素材用点对照.jsonl", assets)):
        files[name] = "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows)
    for name, output in files.items():
        path = HERE / name
        if args.write:
            with path.open("w", encoding="utf-8", newline="\n") as stream:
                stream.write(output)
        else:
            assert path.read_text(encoding="utf-8") == output, path
        print(name, digest(path))


if __name__ == "__main__":
    main()
