"""只读复算 OT 相邻八场的源记录、定稿引用和隔离宿主差分。"""

from argparse import ArgumentParser
from collections import Counter, defaultdict
from contextlib import closing
from hashlib import file_digest
import json
from pathlib import Path
import runpy
import sqlite3
import subprocess


HERE = Path(__file__).resolve().parent
FORMAL = HERE.parent.parent
ROOT = next(p for p in HERE.parents if (p / "Galgame.md").is_file() and (p / "工程记录").is_dir())
OT = FORMAL / "逐场演出/OT"
DIRECTOR = OT / "全篇-r05"
SOURCE = OT / "各场"
CURATED = OT / "第一章-r03"
RESTORE = FORMAL / "逐场演出/跨源对照/返场状态-r02"
CATALOG = FORMAL.parent.parent / "游戏资源库/五源定稿候选/r05"
HOST = ROOT / "临时/Godot-build16-r04-素材接入-r01/chapter"
BUILD = ROOT / "临时/Godot-r07-program-release-hotfix-r06"
DATA = HOST / "formal_data"
R07 = DATA / "执行稿/r07"
RECEIPT = HOST / "e2e/evidence-chapter-r01/receipt.json"
ORIGINAL_CAPTURE = ROOT / "临时/FIVE-SEM-20261128-godot-cues/ot-original-capture-r01/ot-jp-original/natural-r03-fullframe"
ANCHORS = ("s01_02a", "s01_02b", "s01_02c", "s01_02d1", "s01_02d2", "s01_02e", "s01_02f1", "s01_02f2")
SCENES = tuple(s + ".sob" for s in ANCHORS)
INCOMING, BOUNDARY = "s01_01a.sob", "s01_03a.sob"
SE815 = "OT:SE.LPK/se815.ogg"
OLD_SHA = "dfda5f5cbcbc029c1c13269c9aa72a31f87472d457921ba5e15c0ff3b73522d7"
NEW_SHA = "722a0fc805889e2ad5ed1a95af20d98434ff11abe8e09f89ffdf77b1adf2f2c9"
PCM_SHA = "446506090173cfa4ff8ab99f63b43157007a0cf58ff75e24efdbd5bb7e6dedf3"
PINS = {
    DIRECTOR / "版本.json": "c70546cff5e12e82e250882372287ccdacaf786011f6159fb0f1570ad1eb06c8",
    CURATED / "版本.json": "769f538e0f7e9d7d765e4688860bff0d5eeca763c24fb0dd6189e4b4a393acf8",
    OT / "版本-r01.json": "5074d335e1e0511ea6fbc6168befb036ee764c54af35ef8f2cc078b77f93a99a",
    CATALOG / "catalog.sqlite3": "42ff4111be163ff405ac681f357e6800e953048e90f96c2c33812961622aaf93",
}
CUE_FILES = ("presentation-visual-chapter01-v2.json", "presentation-audio-chapter01.json")
HOST_FILES = (
    "session.gd", "session_cues.gd", "controls_ot.gd", "vendor/execution_store.gd",
    "presentation.gd", "presentation_stage.gd", "chapter01_visual.gd", "presentation_audio_ot.gd",
    "chapter_av_restore.gd", "navigation_history.gd", "player_storage.gd", "presentation_movie.gd",
)


def check(when, text):
    if not when:
        raise ValueError(text)


def rel(path):
    return path.resolve().relative_to(ROOT).as_posix()


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def record(path, inputs, expected=None):
    sha = digest(path)
    check(expected is None or sha == expected, f"Changed input: {path}")
    inputs[rel(path)] = sha
    return path


def read(path, inputs, expected=None):
    return json.loads(record(path, inputs, expected).read_bytes())


def unpack_catalog(db, scene, raw, effective):
    rows = db.execute("""
        SELECT use_id, pc, asset_key, call_id, canonical_id, selection_status
        FROM asset_call WHERE source='OT' AND scene=? ORDER BY COALESCE(use_id, 0), pc, asset_key
    """, (scene,)).fetchall()
    actual = {r[0]: r[1:] for r in rows if r[0] is not None}
    indirect = {(r[1], r[2]): r[3:] for r in rows if r[0] is None}
    declared = {r["use_id"]: r for r in raw["asset_uses"]}
    check(set(actual) == set(declared)
          and set(indirect) == {(r["pc"], r["asset_key"]) for r in raw["indirect_line_sound_requests"]},
          f"R05 scope differs from original: {scene}")
    check(all(key == declared[use]["key"] and
              [key, call, canonical, status] == next(r[1:] for r in effective["formal_media_links"] if r[0] == use)
              for use, (_, key, call, canonical, status) in actual.items()), f"R05 formal media identity differs: {scene}")
    check(all(list(indirect[(pc, key)]) == [call, canonical, status]
              for pc, key, call, canonical, status in effective["G850_media_links"]),
          f"R05 indirect media identity differs: {scene}")
    return rows


def pcm(path):
    result = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-map", "0:a:0", "-f", "hash", "-hash", "sha256", "-"],
        check=True, stdout=subprocess.PIPE, text=True, encoding="ascii")
    stream = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate,channels,duration",
         "-of", "json", str(path)], check=True, stdout=subprocess.PIPE, text=True, encoding="ascii")
    details, = json.loads(stream.stdout)["streams"]
    sha = result.stdout.strip().removeprefix("SHA256=")
    check(sha == PCM_SHA, f"Known PCM differs: {path}")
    return {"sha256": sha, **details}


def local_refs(found, at, names):
    return {str(pc): found[pc]["function"] for pc in at if pc in found and found[pc]["function"] in names}


def build():
    inputs = {}
    for path, sha in PINS.items():
        record(path, inputs, sha)
    manifest_files = runpy.run_path(str(DIRECTOR / "生成核验.py"))["find_parent_manifests"](DIRECTOR / "版本.json", PINS[DIRECTOR / "版本.json"])
    index = read(DIRECTOR / "版本.json", inputs, PINS[DIRECTOR / "版本.json"])
    index_path = record(DIRECTOR / "场景索引.jsonl", inputs, index["files"]["场景索引.jsonl"])
    active = {r["scene"]: r for r in map(json.loads, index_path.read_bytes().splitlines())}
    raw_files = read(OT / "版本-r01.json", inputs, PINS[OT / "版本-r01.json"])["fingerprints"]
    hostmanifest = read(R07 / "manifest.json", inputs)
    host_index = {r["scene"]: r for r in hostmanifest["scenes"] if r["source"] == "OT"}
    custody = read(RESTORE / "回执.json", inputs)
    host_run = read(RECEIPT, inputs)
    cues, omissions = defaultdict(list), defaultdict(set)
    for name in CUE_FILES:
        table = read(DATA / name, inputs)
        check(table["scene_tree_sha256"] == hostmanifest["scene_tree_sha256"], f"Active cue tree differs: {name}")
        for row in table["scenes"]:
            if row["source"] != "OT":
                continue
            check(row["scene_sha256"] == host_index[row["scene"]]["sha256"], f"Active cue source differs: {row['scene']}")
            omissions[row["scene"]].update(row["suppress"])
            for anchor in row["before"]:
                for action in anchor["actions"]:
                    cues[row["scene"]].append((action["origin"]["site"]["offset"], anchor["anchor"], action["id"], action["command"]))
    chosen, source_calls, stages, originals, host_steps = {}, {}, {}, {}, {}
    with closing(sqlite3.connect((CATALOG / "catalog.sqlite3").resolve().as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        for scene in (*SCENES, INCOMING, BOUNDARY, "s00_00.sob", "op.sob", "movieplay.sob", "eyecatch.sob", "func_lib.sob"):
            row = active[scene]
            live = (DIRECTOR / row["machine"]).resolve()
            owner = live.parent.parent
            original = read(live, inputs, manifest_files[owner]["files"][live.relative_to(owner).as_posix()])
            originals[scene] = original
            relative = f"各场/{Path(scene).stem}.json"
            stage = read(OT / relative, inputs, raw_files[relative])
            stages[scene] = stage
            check(stage["source_sha256"] == original["source_sha256"] == row["source_sha256"], f"Original scene signature differs: {scene}")
            source_calls[scene] = {r["pc"]: r for r in stage["calls"]}
            chosen[scene] = unpack_catalog(db, scene, stage, original)
            if scene in host_index:
                hostrow = host_index[scene]
                host_steps[scene] = read(R07 / hostrow["file"], inputs, hostrow["sha256"])["steps"]
        check(all("bgm81a.ogg" not in (r[2] or "").lower() for scene in ("s00_00.sob", "op.sob", "movieplay.sob") for r in chosen[scene]),
              "Unexpected original prologue use of the legacy music")
        check(all("black" not in (r[2] or "").lower() for r in chosen[SCENES[0]]),
              "Unexpected original standalone black raster call")
        asset = next(r for r in chosen[SCENES[0]] if r[1] == 36468 and r[2] == SE815)
        live_relative, = db.execute("""
            SELECT m.relative_path FROM asset_part p JOIN media_object m ON m.object_id=p.object_id
            WHERE p.canonical_id=? AND p.part='main'
        """, (asset[4],)).fetchone()
        official = record(CATALOG / live_relative, inputs, NEW_SHA)
    background = source_calls["eyecatch.sob"]
    check(background[9812]["performance"]["operation"] == "background.prepare_color" and background[9812]["stack_top_first"] == [1, 0],
          "Original EyeCatch black color branch changed")
    records = read(CURATED / "机器/s01_02a.json", inputs, read(CURATED / "版本.json", inputs)["files"]["机器/s01_02a.json"])
    focus = []
    current_lines = {r["id"]: r for r in host_steps[SCENES[0]] if r["kind"] == "line"}
    for group in records["focused_sequences"]:
        sites = []
        for observed in group["events"]:
            pc = observed["pc"]
            bindings = []
            for use, at, key, call, model, status in chosen[SCENES[0]]:
                if at == pc or use in source_calls[SCENES[0]].get(pc, {}).get("use_ids", []):
                    bindings.append({"use_id": use, "site": at, "original_key": key, "catalog_call_id": call,
                                     "canonical_id": model, "selection_status": status})
            line_id = observed.get("execution", {}).get("line")
            sites.append({
                "source_pc": pc, "function": observed["function"], "source_evidence_labels": observed["proof"],
                "effective_source_line_id": line_id, "current_fixture_line_exists": line_id in current_lines,
                "original_catalog_bindings": bindings,
                "current_candidate_source_cue_ids": [c[2] for c in cues[SCENES[0]] if c[0] == pc],
                "absence_scope": "Direct cue absence does not measure shared native behavior",
            })
        focus.append({"id": group["id"], "line_anchors": group["anchors"], "original_site_count": len(sites), "sites": sites})
    summary = []
    for scene in SCENES:
        original, stage, steps = originals[scene], stages[scene], host_steps[scene]
        legacy = [t for t in steps if t.get("priority") == "production_fallback"]
        target_rows = [(r["h57_pc"], r["h1_pc"], r["ret_pc"], r["target"]) for r in original["named_tail_candidates"]]
        menu = original["menu"]
        summary.append({
            "scene": scene, "source_fingerprint": original["source_sha256"], "director": rel(DIRECTOR / active[scene]["director"]),
            "original_calls": len(stage["calls"]), "original_text_submissions": len(original["lines"]),
            "original_voice_tokens": sum(bool(r["voice_token"]) for r in original["original_dialogue_submissions"]),
            "original_assets": len(chosen[scene]), "original_G850_count": len(original["G850_media_links"]),
            "original_asset_selection": dict(Counter(r[5] for r in chosen[scene])),
            "source_behavior_families": dict(Counter(r["performance"]["operation"] for r in stage["calls"] if "performance" in r)),
            "source_functions_without_local_performance_annotation": dict(Counter(r["function"] for r in stage["calls"] if "performance" not in r)),
            "candidate_loaded_file": rel(R07 / host_index[scene]["file"]),
            "candidate_existing_step_kind_counts": dict(Counter(r["kind"] for r in steps)),
            "candidate_existing_source_cues": len(cues[scene]), "candidate_declared_legacy": len(legacy),
            "candidate_explicit_legacy_omits": [r["id"] for r in legacy if r["id"] in omissions[scene]],
            "candidate_legacy_remaining": [{"id": r["id"], "family": r.get("fallback_domain"), "command": r.get("command")}
                                          for r in legacy if r["id"] not in omissions[scene]],
            "existing_natural_runtime_scope": "first visible product line only" if scene == SCENES[0] else "not in cited chapter e2e receipt",
            "original_named_tail_count": len(target_rows), "original_named_tails": target_rows,
            "choice": None if not menu else {
                "h491_pc": menu["h491_pc"], "rows": len(menu["options"]), "normal_wrapper_pc": menu["wrapper_pc"],
                "row_evidence": [
                    {"row": r["row"], "native_confirmation_code": r["native_confirmation_code"],
                     "branch_source_references": [(x["target"], x["h1_pc"], x["ret_pc"]) for x in r["branches"]]}
                    for r in menu["options"]
                ],
            },
        })
    check(len(summary) == 8 and sum(s["original_named_tail_count"] for s in summary) == 10
          and sum(s["choice"]["rows"] for s in summary if s["choice"]) == 4, "Route scope differs")
    issue_ids = {"g08:ot_s00_00:bgm[0]", "g08:ot_s01_02a:stage[0]"}
    issues = {r["location"]["step"]: {"scene": r["location"]["scene"], "kind": r["kind"], "reason": r["reason"],
              "legacy_reference": r["media"]["product_asset"]} for r in host_run["media_issues"]}
    check(set(issues) == issue_ids and all(r["reason"] == "media_reference_unbound" for r in issues.values()), "Focused host issues differ")
    line_bounds = {}
    for scene in (INCOMING, BOUNDARY):
        lines = originals[scene]["original_dialogue_submissions"]
        line_bounds[scene] = {label: {"h462_pc": line["h462_pc"], "line_id": line["line_id"]}
                              for label, line in (("first", lines[0]), ("last", lines[-1]))}
    old = record(BUILD / "formal_data/media/df" / (OLD_SHA + ".ogg"), inputs, OLD_SHA)
    comparison = {rel(path): pcm(path) for path in (old, official)}
    check(list(comparison.values())[0] == list(comparison.values())[1], "SE815 decoded format or PCM differs")
    record(ORIGINAL_CAPTURE / "s01_02a-line-10-t386.png", inputs)
    record(ORIGINAL_CAPTURE / "chapter-end-stage-t374-through-389.png", inputs)
    for file in HOST_FILES:
        record(HOST / "project/formal" / file, inputs)
    return {
        "schema": "ot-adjacent-scene-compatibility-audit/1", "scope": list(SCENES),
        "evidence_boundary": "Evidence and compatibility audit. No executable scene content. Existing product and original receipts are distinct.",
        "original_prior_exit": originals[INCOMING]["named_tail_candidates"],
        "original_neighbor_line_bounds": line_bounds, "outbound_first_original_scene": BOUNDARY,
        "original_and_candidate_scene_counts": summary, "focused_existing_source_sites": focus,
        "product_disjoint_unbound_requests": issues, "candidate_e2e": {"next_visible": host_run["next_line"],
          "voice_identities": host_run["voice_identity_counts"], "reported_successor_flags": host_run["successor_flags"],
          "original_software_not_exercised_by_this_receipt": True},
        "title_after_incoming_white": {
            "original_s01_01a": local_refs(source_calls[INCOMING], (5828, 5868, 6048, 6144), {"FUNC_LIB+106844", "FUNC_LIB+105816", "H57", "H1"}),
            "original_s01_02a": local_refs(source_calls[SCENES[0]], (616, 656, 728, 964, 1012), {"FUNC_LIB+106396", "FUNC_LIB+105816", "H564", "H0", "H462"}),
            "original_eyecatch": local_refs(background, (9812, 9860, 9900, 9992), {"FUNC_LIB+39816", "FUNC_LIB+108908", "FUNC_LIB+105816", "H426"}),
            "pure_color_has_catalog_file": False,
            "source_capture": rel(ORIGINAL_CAPTURE / "s01_02a-line-10-t386.png"),
        },
        "SE815_reference": {"original_G850_pc": 36468, "new_h462_pc": 36500, "new_wait_pc": 36532,
            "original_catalog_call_id": asset[3], "original_canonical_id": asset[4], "decoded_PCM": comparison,
            "legacy_restore_baseline": custody.get("pck_sha256")},
        "inputs_sha256": inputs,
    }


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    data = build()
    dest = HERE / "对账.json"
    host_source_drift = {}
    if not args.write:
        frozen = json.loads(dest.read_bytes())["inputs_sha256"]
        for name in HOST_FILES:
            path = rel(HOST / "project/formal" / name)
            current = data["inputs_sha256"][path]
            if current != frozen[path]:
                host_source_drift[name] = {"observed_with_audit": frozen[path], "current_mutable_checkout": current}
                data["inputs_sha256"][path] = frozen[path]
    packed = (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf8")
    if args.write:
        with dest.open("xb") as out:
            out.write(packed)
    else:
        check(dest.read_bytes() == packed, "The fixed compatibility audit differs")
    rows = data["original_and_candidate_scene_counts"]
    print(json.dumps({"scenes": len(rows), "original_calls": sum(r["original_calls"] for r in rows),
      "original_H462": sum(r["original_text_submissions"] for r in rows), "original_asset_requests": sum(r["original_assets"] for r in rows),
      "source_focus_rows": sum(r["original_site_count"] for r in data["focused_existing_source_sites"]), "audit_sha256": digest(dest),
      "host_source_drift": host_source_drift}))


if __name__ == "__main__":
    main()
