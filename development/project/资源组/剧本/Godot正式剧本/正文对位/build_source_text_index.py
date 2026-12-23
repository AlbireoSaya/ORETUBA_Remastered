"""Audit coverage and source/display positions independently of gameplay scheduling."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from functools import cache
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import struct
import sys

from build_ot_text_delta import (
    HERE, INDEX, OT, OUTPUT as OT_DELTA, SCRIPT_GROUP, SCOPE, WORKSPACE, digest, extractor, repo_path, rows,
)
from build_ota_prompt_delta import CORPUS as OTA_CORPUS, OUTPUT as OTA_DELTA, STUDY, load


R_ROOT = WORKSPACE / "工程/我们没有翅膀R"
V_ROOT = WORKSPACE / "工程/我们没有翅膀PSV"
NP_ROOT = WORKSPACE / "工程/涅布＊普拉斯"
R_ALIGNMENT = STUDY / "otr-ai-control/crossing-r01/delivery-crossing-r01/source-alignment.json"
V_SEAM = STUDY / "otv-20261121/public-content-coverage-r02/seam-contract.json"
NP_PROOF = STUDY / "np-asuka-product-2922"
NP_CONTROL = NP_PROOF / "control-contract-r01.json"
V_ARCHIVE = V_ROOT / "解密/PCSG00299/media/SCRIPT.cpk"
SOURCES = ("OT", "OTA", "OTR", "OTV", "NP")


def get_stem(scene):
    return scene.rsplit(":", 1)[-1].lower().removesuffix(".sob").removesuffix(".tob")


def line_ref(row):
    return {"seq": row["seq"], "lineno": row["lineno"], "index": row["index"]}


@cache
def vita_cpk():
    sys.path.insert(0, str(WORKSPACE / "工具/pylibs"))
    from cricodecs import cpk
    previous = Path.cwd()
    try:
        os.chdir(V_ARCHIVE.parent)
        return cpk.load(V_ARCHIVE.name)
    finally:
        os.chdir(previous)


def original_bytes(source, scene, original):
    if source == "OT":
        path = OT / "解包/SCRIPT" / scene
        return path.read_bytes(), {"file": repo_path(path), "sha256": original["sha256"]}
    if source == "OTA":
        path = OTA_CORPUS / "原文" / original["script"]
        return path.read_bytes(), {"file": repo_path(path), "sha256": original["source_sha256"]}
    if source == "OTR":
        path = Path(original["original_mirror"])
        return path.read_bytes(), {"file": repo_path(path), "sha256": original["script_sha256"]}
    if source == "OTV":
        path = V_ROOT / "素材/美咲线/script" / scene
        if path.is_file():
            return path.read_bytes(), {"file": repo_path(path), "sha256": original["source_sha256"]}
        member = original["toc_index"]
        raw = vita_cpk().file_bytes(member)
        return raw, {"archive": repo_path(V_ARCHIVE), "member": scene,
                     "member_index": member, "sha256": original["source_sha256"]}
    where = original["locator"]
    archive = Path(where["archive"])
    with archive.open("rb") as handle:
        handle.seek(where["offset"])
        raw = handle.read(where["raw_bytes"])
    return raw, {"archive": repo_path(archive), "member": where["member"],
                 "member_index": where["member_index"], "offset": where["offset"],
                 "length": where["raw_bytes"], "sha256": original["packed_sha256"]}


def existing_file(source):
    return SCRIPT_GROUP / f"scene_{source.lower()}.jsonl"


def legacy_tables():
    result = {}
    for source in SOURCES:
        scene_path = existing_file(source)
        table = {}
        for lineno, row in enumerate(rows(scene_path), 1):
            name = row["script"].lower()
            assert name not in table and len(row["lines"]) == row["line_count"]
            table[name] = row, {"file": repo_path(scene_path), "lineno": lineno,
                                "scene_id": row["scene_id"], "text_field": "lines[].cn"}
        result[source] = table
    return result


def group_rows(items, scene_field, locator):
    grouped = defaultdict(dict)
    for row in items:
        name = get_stem(row[scene_field])
        index = row[locator]
        assert index not in grouped[name], (name, index)
        grouped[name][index] = row
    return grouped


def source_corpora():
    ota = load(OTA_CORPUS / "译文.json")
    r_table = load(R_ROOT / "亜衣线资源/剧本/台词对照.json")["scenes"]
    return {
        "OTA": {get_stem(name): {i: row for i, row in enumerate(entry["messages"], 1)}
                for name, entry in ota.items()},
        "OTR": {get_stem(entry["file"]): {row["lineno"]: row for row in entry["lines"]}
                for entry in r_table},
        "OTV": group_rows(load(V_ROOT / "汉化/台词对照.json"), "脚本", "行序"),
        "NP": group_rows(load(NP_ROOT / "语料/明日香线_原文.json"), "file", "idx"),
    }


def text_role(source, row, native):
    if source == "OT":
        if native["sel"]:
            return "choice_metadata"
        if native["kind"] == "dialogue":
            return "dialogue"
        if native["td"] == 1:
            return "narration"
        if native["kind"] == "other" and native["td"] == 0:
            return "recap" if native["jp"].startswith("\u3000") or len(native["jp"]) > 40 else "title"
        return "other"
    if row["empty_slot"]:
        return "legacy_empty_origin_unproven"
    if source == "NP" and row["align_method"] != "np_direct":
        return "non_body_" + row["align_method"].removeprefix("np_")
    if row["kind"] == "summary":
        return "recap"
    return row["kind"]


def text_positions(source, stem, scene, legacy, raw, native_corpora, source_evidence, ot_parser, ota_choice):
    parsed_ot, header = (ot_parser.parse_sob0(raw) if source == "OT" else (None, None))
    if source == "OT":
        raw_file = OT / "汉化/剧情汉化" / (scene + ".jsonl")
        correspondence = {row["seq"]: row for row in rows(raw_file)}
    else:
        correspondence = native_corpora[source][stem]
    positions = []
    for old in legacy["lines"]:
        if source == "NP":
            native = correspondence[old["index"]]
        else:
            native = correspondence[old["lineno"]]
        item = line_ref(old)
        role = text_role(source, old, native)
        if source == "OT":
            assert old["index"] == native["idx"]
            original_slot = parsed_ot[old["lineno"]]
            assert (original_slot["addr"], original_slot["idx"], original_slot["sel"]) == (
                native["addr"], native["idx"], native["sel"]), (scene, old["seq"])
            item["source_address"] = native["addr"]
            item["source_file_address"] = header["header_end"] + native["addr"]
        elif source in {"OTA", "OTR"}:
            assert old["index"] == native["index"], (scene, old["seq"])
            offset = native.get("off") if source == "OTA" else native.get("offset")
            item["source_address"] = offset
            if offset is not None and old["jp"]:
                encoded = old["jp"].encode("cp932", "replace")
                item["original_literal_prefix_matches"] = raw[offset:offset + len(encoded)] == encoded
        elif source == "OTV":
            item["source_task"] = native["Task"]
            if old["empty_slot"] and native["Task"] == "Task100":
                start = raw.index(b"[Task100]")
                end = raw.index(b"[Task", start + 1)
                assert b'"\x81\x40"' in raw[start:end] and b'"SceneJumpDialog"' in raw[start:end]
                role = "empty_recap_metadata"
        else:
            item["source_string_offset"] = native["offset"]
        item.update(kind=role, has_cn=bool(old["cn"]), cn_origin=old["cn_origin"])
        if ota_choice and old["index"] == ota_choice["prompt"]["message_index"]:
            prompt = ota_choice["prompt"]
            item.update(kind="choice_prompt", has_cn=True, source_address=prompt["source"]["offset"],
                        cn_origin=prompt["translation_status"], delta=repo_path(OTA_DELTA))
        elif ota_choice and old["index"] == ota_choice["historical_option"]["message_index"]:
            forms = ota_choice["historical_option"]["forms"]
            item.update(kind="choice_option", has_cn=True, source_address=None,
                        source_addresses=[form["source"]["offset"] for form in forms],
                        cn_origin="existing_choice_label", delta=repo_path(OTA_DELTA))
        positions.append(item)
    return {"source": source, "scene": scene, "original": source_evidence, "line_positions": positions,
            "counts": Counter(row["kind"] for row in positions)}


def cut_receipts(scope, data, legacy, verified_sources):
    result = []
    align = load(R_ALIGNMENT)
    raw_r = group_rows((row for row in load(R_ROOT / "语料/R版台词.json")
                        if row["offset"] is not None and get_stem(row["file"]) in
                        {entry["R_scene"] for entry in align["scenes"]}), "file", "offset")
    for entry in align["scenes"]:
        scene = entry["R_scene"] + ".tob"
        original, info = verified_sources["OTR", scene]
        assert info["sha256"] == entry["R_sha256"]
        ot_name = entry["OT_scene"] + ".sob"
        assert verified_sources["OT", ot_name][1]["sha256"] == entry["OT_sha256"]
        old, selector = legacy["OTR"].get(entry["R_scene"], (None, None))
        lrefs = {q["index"]: q for q in old["lines"] if q["index"] is not None} if old else {}
        literals = []
        for row in entry["rows"]:
            start, end = row["R_literal_start"], row["R_literal_end"]
            assert digest(original[start:end]) == row["literal_sha256"], (scene, start)
            text = raw_r[entry["R_scene"]].get(start)
            existing = lrefs.get(text["index"]) if text else None
            item = {"source_start": start, "source_end": end, "sha256": row["literal_sha256"],
                    "ot_candidates": row["OT_text_operand_matches"]}
            if existing and existing["cn"] and existing["jp"] == text["text"]:
                item["existing_zh"] = {**line_ref(existing), "cn_base": existing["cn_base"],
                                       "provenance": "existing_scene_table_row"}
                if not item["ot_candidates"] and existing["cn_base"] == "ot":
                    item["existing_zh"]["provenance"] = "ot_derived_existing_variant_needs_review"
            literals.append(item)
        result.append({
            "source": "OTR", "scene": scene, "use_policy": scope["OTR", scene]["use_policy"],
            "legacy": selector, "source_text_evidence": str(R_ALIGNMENT), "ot_scene": ot_name,
            "literal_windows": literals,
            "consume_policy": "apply_only_if_admitted_original_control_branch",
        })

    seam = load(V_SEAM)["j2_body_fence"]
    takeover = seam["takeover"]
    payload, info = verified_sources["OTV", "S01_14J2"]
    assert digest(payload) == takeover["original_source_sha256"]
    tasks = []
    for item in takeover["retained_nojump_roles"]:
        start, end = item["start"], item["end"]
        segment = payload[start:end]
        assert item["task"].encode("ascii") in segment and item["kind"] != "Message"
        tasks.append({"task": item["task"], "kind": item["kind"], "start": start, "end": end,
                      "sha256": digest(segment)})
    assert len(tasks) == 11 and seam["all_42_psv_message_slots_aligned_in_order"]
    result.append({"source": "OTV", "scene": "S01_14J2", "original": info, "use_policy": "site_only",
                   "ot_scene": "s01_14j2.sob", "ot_body_end": seam["last_ot_visible_dispatch"]["fence"],
                   "shared_message_count": 42, "tasks": tasks, "new_body_rows": 0,
                   "consume_policy": "ot_body_and_only_then_psv_control_suffix",
                   "source_text_evidence": str(V_SEAM)})
    for scene in ("fadess", "framework", "scnrslct._bp", "title._bp"):
        key, = (s for src, s in verified_sources if src == "NP" and get_stem(s) == scene)
        _packed, info = verified_sources["NP", key]
        entry = data["NP", key]
        result.append({"source": "NP", "scene": key, "original": info, "use_policy": scope["NP", key]["use_policy"],
                       "category": entry["category"], "source_text_evidence": str(NP_CONTROL),
                       "consume_policy": "orig_selected_entry_only",
                       "existing_body_scene": None})
    return result


def np_choices(legacy, verified_sources):
    scene = "np-v101-bgi1539:data01100.arc:start_oretuba"
    native = NP_ROOT / "解包/data01100.arc/start_oretuba"
    raw = native.read_bytes()
    unpacked = load(NP_PROOF / "start_oretuba.decoded.json")
    assert digest(raw) == unpacked["sha256"]
    header = unpacked["header"]
    instructions = {r["code_offset"]: r["text"] for r in unpacked["instructions"]}
    old = legacy["NP"]["start_oretuba"][0]
    translated = {l["jp"]: l for l in old["lines"] if l["align_method"] == "np_option_string"}
    exact_operands = {2060: (1896, 1940, 1984, 2028), 4000: (3836, 3880, 3924, 3968),
                      5516: (5440, 5484), 6300: (6224, 6268)}
    result = []
    for group in load(NP_CONTROL)["choice_sites"]:
        code = group["code_offset"]
        assert instructions[code] == "slct::f_16b()"
        payloads = []
        for position, expected_target in zip(exact_operands[code], group["targets"], strict=True):
            opcode, pointer = struct.unpack_from("<II", raw, header + position)
            assert opcode == 3
            start = header + pointer
            data = raw[start:raw.index(b"\0", start)]
            jp = data.decode("cp932")
            assert json.loads(instructions[position].removeprefix("push_string(").removesuffix(")")) == jp
            text = translated[jp]
            assert text["cn"]
            payloads.append({"code_operand": position, "file_string_offset": start, "sha256": digest(data),
                             "existing_zh": line_ref(text), "target_from_static_original_control": expected_target})
        result.append({
            "source": "NP", "scene": scene, "code": code, "file_offset": group["file_offset"],
            "original": verified_sources["NP", scene][1],
            "unpacked": {"file": repo_path(native), "sha256": digest(raw)},
            "legacy": legacy["NP"]["start_oretuba"][1], "options": payloads,
        })
    assert len(result) == 4 and sum(len(r["options"]) for r in result) == 12
    return result


def deliver(name, entries, verify):
    path = HERE / name
    data = "".join(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n"
                   for entry in entries).encode("utf-8")
    if verify:
        assert path.read_bytes() == data, name
    else:
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(path)
    return {"rows": len(entries), "sha256": digest(data)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    scope = {(r["source"], r["scene"]): r for r in rows(SCOPE)}
    selected_sites = defaultdict(list)
    for event in rows(SCOPE.with_name("用点.jsonl")):
        if event["status"] == "selected":
            selected_sites[event["source"], event["scene"]].append(event)
    with closing(sqlite3.connect(INDEX.as_uri() + "?mode=ro", uri=True)) as con:
        data = {(s, k): json.loads(raw) for s, k, raw in con.execute("select source,scene,record_json from scene")}
    assert len(scope) == 1684 and scope.keys() == data.keys()
    legacy = legacy_tables()
    native_corpora = source_corpora()
    ot_parser = extractor()
    ot_delta = {r["scene"]: r for r in rows(OT_DELTA)}
    ot_delta_sha256 = digest(OT_DELTA)
    ota_choices = {r["scene"]: r for r in rows(OTA_DELTA)}
    verified_sources = {}
    work = []
    positions = []
    summaries = defaultdict(Counter)
    for (source, scene), entry in scope.items():
        stem = get_stem(scene)
        existing, ref = legacy[source].get(stem, (None, None))
        original = data[source, scene]
        item = {"source": source, "scene": scene, "scope_status": entry["status"],
                "scope_role": entry["role"], "use_policy": entry["use_policy"], "legacy": ref,
                "scope_reason": entry["reason"], "scope_evidence": entry["evidence"]}
        stats = summaries[source]
        stats[entry["status"]] += 1
        if entry["status"] != "selected":
            item["text_decision"] = "outside_current_selection"
            work.append(item)
            continue
        raw, evidence = original_bytes(source, scene, original)
        assert digest(raw) == evidence["sha256"], (source, scene)
        verified_sources[source, scene] = raw, evidence
        item["original"] = evidence
        if entry["use_policy"] == "site_only":
            item["text_decision"] = "site_only"
            item["selected_positions"] = selected_sites[source, scene]
            if source == "OTR":
                owner_stem = {"s03c_01d1": "s03c_01d", "s03c_01d2": "s03c_01d",
                              "s03c_04b1": "s03c_04b"}.get(stem, stem)
                owner_scene = owner_stem + ".sob"
                if ("OT", owner_scene) in scope:
                    item["shared_story_owner"] = {"source": "OT", "scene": owner_scene}
            elif source == "OTV":
                item["shared_story_owner"] = {"source": "OT", "scene": "s01_14j2.sob"}
        elif source == "OT" and scene in ot_delta:
            item["text_decision"] = "original_existing_translation_delta"
            item["delta"] = {"file": repo_path(OT_DELTA), "sha256": ot_delta_sha256}
            item["line_counts"] = ot_delta[scene]["counts"]
        elif existing:
            item["text_decision"] = "existing_scene_text"
            pos = text_positions(source, stem, scene, existing, raw, native_corpora, evidence,
                                 ot_parser, ota_choices.get(stem) if source == "OTA" else None)
            positions.append(pos)
            item["line_counts"] = pos["counts"]
            if stem in ota_choices and source == "OTA":
                item["choice_prompt_delta"] = {"file": repo_path(OTA_DELTA), "message_index": ota_choices[stem]["prompt"]["message_index"]}
        else:
            assert source in {"OT", "OTA", "NP"}
            item["native_category"] = original.get("role") or original.get("scope_role") or original.get("category")
            item["text_decision"] = "selected_control_or_system_without_legacy_story_table"
            if source == "OT":
                text, _ = ot_parser.parse_sob0(raw)
                if text is not None:
                    item["original_sob0_string_categories"] = Counter(
                        ot_parser.classify(slot["raw"])[0] for slot in text)
        stats[item["text_decision"]] += 1
        work.append(item)
    cuts = cut_receipts(scope, data, legacy, verified_sources)
    np_options = np_choices(legacy, verified_sources)
    outputs = {
        "场景对位.jsonl": deliver("场景对位.jsonl", work, args.verify),
        "正文行位.jsonl": deliver("正文行位.jsonl", positions, args.verify),
        "接缝对位.jsonl": deliver("接缝对位.jsonl", cuts, args.verify),
        "NP正常选择.jsonl": deliver("NP正常选择.jsonl", np_options, args.verify),
    }
    print(json.dumps({"scene_summary": summaries, "outputs": outputs}, ensure_ascii=False))


if __name__ == "__main__":
    main()
