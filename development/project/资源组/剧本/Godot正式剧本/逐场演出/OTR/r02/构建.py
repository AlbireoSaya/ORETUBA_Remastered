"""从固定 OTR 证据复算 r02 原位语义与同锚导演稿。"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

from 源规则 import (
    expression, flag, native, offset, playback_rule, preview_rules, rule,
    service_rules, sha, shape, static_control,
)


HERE = Path(__file__).resolve().parent
BASE = HERE.parent
ROOT = HERE.parents[7]
RESOURCES = HERE.parents[4]
LIB = RESOURCES / "游戏资源库"
ORIGINALS = LIB / "原始媒体"
SOURCE_TOB = ROOT / "工程/我们没有翅膀R/语料/R版SCRIPT"
RESEARCH = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114/otr-20261121")
RELEASE = "FIVE-SEM-20261128/otr-groundwork-r02"
BASE_RELEASE = "FIVE-SEM-20261128/otv-otr-r01"
EXPR_HELPER = ROOT / "子代理工作区/ISSUE-20261011-02/unified-semantics-20261114/otr-ai-control"
sys.path.insert(0, str(EXPR_HELPER))
from inspect_refs import relocs as inline_relocs


def stable(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def rows(path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def lines(values):
    return "".join(stable(value) + "\n" for value in values)


def file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def connect(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)


def evidence_path(key):
    folder = RESEARCH / "review" / key
    lower = folder / "review.md"
    return lower if lower.is_file() else folder / "REVIEW.md"


def next_same_page(calls):
    """Associate only the admitted contiguous run with a matching original text consumer."""
    page = []
    matches = {}
    end = None
    literal = None
    for call in calls:
        op = native(call)
        if end != offset(call):
            page.clear()
            literal = None
        if op in ("op25", "op28", "literal", "op12", "op16"):
            page.append(call)
            if op == "literal" and call["line_ref"]:
                literal = call
            if op == "op16":
                if literal and call["line_ref"] == literal["line_ref"]:
                    for prior in page:
                        matches[offset(prior)] = (literal["line_ref"], offset(literal), offset(call))
                page.clear()
                literal = None
        else:
            page.clear()
            literal = None
        end = call["coordinate"]["end"]
    return matches


def boundary_rules(call):
    pos = (call["scene"], offset(call))
    if pos == ("s03c_01d.tob", 14534):
        return rule("queue_original_choice_rows",
                    "把原两选项交给选择器。两项确认结果在后面的原等待写入，控件状态图的依赖见准入差额表。",
                    "choice-origin-accept-r02", row_count=2, result_flag=flag(752), wait_site=15209)
    if pos == ("s03c_01d2.tob", 2140):
        return rule("refusal_line_wait",
                    "完成亚衣这句正文的点按等待。它与 @2077 的 AI_5001 和 @2110 的正文是同一页。"
                    "原 @2122 的读号是该页内部位置，单独准入仍沿范围表。",
                    "choice-origin-accept-r02", original_page={"voice": 2077, "literal": 2110,
                                                               "read_id": 2122, "input_wait": 2140},
                    later_rejoin_requires=["original_named_load", "same_state", "approved_OT_body"])
    if pos == ("s04_05i.tob", 25833):
        return rule("disable_second_row_when_ineligible",
                    "首行一直可选。三项通关位按位相与非零且局内 G763 非零时，才解锁第二行。"
                    "在资格门前恢复会按现况重算，在待选页恢复会保留旧行并清焦点。",
                    "late-entry-source-r01", history_evidence="history-r03", disabled_row=1,
                    enable_if={"bitwise_and_nonzero": [1, 2, 3], "and_nonzero": 763},
                    ordinary_wait=26979, revisit_wait=26773)
    if pos == ("s04_06j1.tob", 314):
        return rule("derive_same_visit_route_cache",
                    "场头依次检查 G763、G757 或 G758、G766。先匹配者写同访次缓存 G718。"
                    "场尾按缓存分至 03_16A、06K、06L 或亚衣 06A。",
                    "late-entry-source-r01",
                    source_conditions=[314, 615, 948], write=flag(718), cases=[
                        {"gate": "G763==0", "cache": 0, "original_target": "s03_16a.tob@1162", "exit": 8459},
                        {"gate": "(G757|G758)!=0", "cache": 1, "original_target": "s04_06k.tob@218", "exit": 8570},
                        {"gate": "G766==0", "cache": 2, "original_target": "s04_06l.tob@130", "exit": 8681},
                        {"gate": "otherwise", "cache": 3, "original_target": "s03c_06a.tob@434", "exit": 8792},
                    ])
    if pos == ("s03c_06a.tob", 14332):
        return rule("persist_first_arrival_for_revisit",
                    "正常场尾写 G683=1，随后进入 06B。合法上一选择恢复局内快照时保留此全局到达位。",
                    "source-06a-revisit-r02", write=flag(683), source_next="s03c_06b.tob@446")
    if pos == ("s03c_20a.tob", 16221):
        return rule("route_completion_pair",
                    "原尾写 G8=1 并据当前通关组合重算 G9。它们与 SR_05 子完成字及原标题三项共同位各自保存。",
                    "source-title-r01", write_flags=[8, 9], independent_state="G4/G5/G7")
    if pos == ("s03_23a.tob", 5231):
        return rule("terminal_original_branch_or_return",
                    "原 G718=0 才请求原 S03_24，另一支转向原当前帧返回。"
                    "当前引用同时保留 OT 正文停止处和 R 尾控制的组合前提。",
                    "returns-r02", condition=flag(718), native_target="s03_24.tob@146",
                    other_path="s03_23a.tob@5341", cross_source_fence="requires_confirmed_OT_body_completion")
    return None


def original_asset(original, declared, rehash):
    assert original["status"] == "available"
    assert original["original_sha256"] == declared["raw_sha256"], original["asset_key"]
    payload = ORIGINALS / original["path"]
    assert payload.stat().st_size == original["bytes"], payload
    if rehash:
        assert file_sha(payload) == original["sha256"], payload
    assert payload.stem == original["sha256"]
    kind = original["kind"]
    bindings = original.get("bindings", {})
    if kind == "image":
        properties = declared["properties"]
        assert original["rgba8_sha256"] == properties["visual_sha256"]
        dims = [original["width"], original["height"]]
        anchor = bindings["anchor"]
        assert dims == [properties["width"], properties["height"]]
        assert anchor == properties["anchor"]
        return {
            "dedup_material": {"scheme": "rgba8-full-canvas", "dimensions": dims,
                               "sha256": original["rgba8_sha256"]},
            "origin": {"x": anchor["x"], "y": anchor["y"]},
        }
    if kind == "audio":
        props = declared["properties"]
        audio = {k: original[k] for k in ("channels", "sample_rate", "samples")}
        assert all(props[k] == v for k, v in audio.items())
        return {"dedup_material": {"scheme": "same-original-file", "sha256": original["sha256"]},
                "audio": {**audio, "pcm_sha256": props["pcm_sha256"],
                          "loop_comments": props["vorbis_loop_comments"]}}
    return {"dedup_material": {"scheme": "same-original-file", "sha256": original["sha256"]}}


def scope_difference(scopes, bound):
    wanted, withheld = set(), []
    with connect(LIB / "catalog-r02.sqlite3") as catalog, connect(ROOT / "工具/五源素材索引/asset-index.sqlite3") as db:
        site_rows = {}
        for use_id, raw in catalog.execute("select use_id,record_json from scope_use"):
            row = json.loads(raw)
            if row["source"] == "OTR":
                site_rows[use_id] = row
        for scene, scope in scopes.items():
            for use_id, site_json, key, raw in db.execute(
                "select use_id,site_json,asset_key,record_json from asset_use where source='OTR' and scene=?",
                (scene,),
            ):
                site = site_rows.get(use_id)
                if scope == "scene_uses" or site and site["admit_assets"]:
                    want = bound[use_id]
                    assert want["scene"] == scene and want["asset_key"] == key
                    assert want["site"] == json.loads(site_json)
                    original = json.loads(raw)
                    assert want["condition"] == original["condition"]
                    assert want["original_use_fingerprint"] == original["use_id"]
                    wanted.add(use_id)
                elif site:
                    original = json.loads(raw)
                    withheld.append({
                        "source": "OTR", "scene": scene, "use_id": use_id, "site": json.loads(site_json),
                        "asset_key": key, "original_use_fingerprint": original["use_id"],
                        "record_sha256": site["details"]["record_sha256"], "condition": original["condition"],
                        "role": original["role"], "admit_assets": False, "scope_rule": site["reason"],
                        "evidence": "choice-origin-accept-r02",
                    })
    assert set(bound) == wanted and len(wanted) == 4369
    withheld.sort(key=lambda r: r["use_id"])
    assert [r["use_id"] for r in withheld] == [*range(697334, 697343), *range(697358, 697367)]
    assert len({r["asset_key"] for r in withheld}) == 9
    return withheld


def compact_values(values):
    return "、".join("原空" if v is None else "依原表达式/声明" if isinstance(v, dict) else str(v)
                    for v in values)


def md(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("|", "&#124;").replace("\n", "<br>")


def graph_lines(graph):
    result = []
    for edge in graph["out"]:
        anchor = edge.get("source_anchor") or {}
        pos = anchor.get("offset", anchor.get("site", "场级"))
        grade = edge.get("grade", "")
        if grade == "composed_original_plan":
            relation = "重制接桥候选"
        else:
            relation = "既有边证"
        result.append(f"- {relation} · `{edge['from']}` → `{edge['to']}`，原锚 `{pos}`。")
    return result


def director_page(scene, title, calls, descriptions, texts, graph, scope, body_rows):
    caption = f" · {title}" if title else ""
    page = [
        f"# OTR · {scene}{caption}",
        "",
        f"[逐位基线](<../../场景/{scene}.md>) · [路线与实录要求](../路线与实录.md)",
        "",
    ]
    if scope == "site_only":
        page.append("本页按准入原位列 OTR 的控制和特许片段。公共正文随正式 OT 选源。")
    if graph["out"]:
        page.extend(["", *graph_lines(graph)])
    if not calls:
        return "\n".join([*page, "", "此场在当前范围只有连接身份。", ""])
    page.extend(["", "按原文件位置查阅。条件分支、快速推进、等待和子帧完成决定实际出场顺序。", "",
                 "| 原址 | 动作、对白与等待 |", "| --- | --- |"])
    for call, entries in zip(calls, descriptions, strict=True):
        pos = offset(call)
        text = texts.get(pos)
        chinese = []
        if text is not None:
            speaker = text["speaker"]
            chinese.append(f"〔台词 {text['seq']}〕" + (f"{speaker}　" if speaker else "") + text["cn"])
        chinese.extend(entry["zh"] for entry in entries)
        if not chinese:
            params = compact_values(call["parameters"]["values"])
            profile = call["operation"]["summary"]
            chinese.append(profile + (f"〔{params}〕" if params else ""))
        if call["resources"]:
            original_keys = "、".join(dict.fromkeys(use["name"] for use in call["resources"]))
            chinese.append("原素材 " + original_keys)
        if native(call) in ("op0", "op3", "op8", "op9"):
            targets = [edge.get("target") for edge in call["next"]["control"]]
            targets = [f"{t['scene']}@{t['offset']}" for t in targets if t and t.get("offset") is not None]
            if targets:
                chinese.append("原后继 " + "／".join(targets))
        if pos in body_rows and text is None and native(call) in ("op25", "op16"):
            body_ref, body_pos, _ = body_rows[pos]
            chinese.append(f"对应〔台词 {body_ref['seq']}〕@{body_pos}")
        page.append(f"| <a id=\"tob-{pos}\"></a>{pos} · {native(call)} | {md(' '.join(chinese))} |")
    return "\n".join([*page, ""])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="只读复算并与固定结果逐字节比较")
    parser.add_argument("--rehash-media", action="store_true", help="另逐一读取素材实体的 SHA-256")
    parser.add_argument("--output", type=Path, default=HERE, help="复算产物目录，写入时不得已有产物")
    args = parser.parse_args()
    index = list(rows(BASE / "逐场索引.jsonl"))
    summary = json.loads((BASE / "摘要.json").read_bytes())
    assert summary["release"] == BASE_RELEASE and len(index) == 62
    assets_in = {r["asset_key"]: r for r in rows(BASE / "资源身份.jsonl")}
    assets_orig = {r["asset_key"]: r for r in rows(ORIGINALS / "manifest-OTR.jsonl")}
    eyes_in = RESEARCH / "story-services/r01-source-eyecatch/service-index-r01.json"
    media_in = RESEARCH / "ending/source-media-r01/caller-movie-r03.json"
    eye_map = {e["scene"]: e for e in json.loads(eyes_in.read_bytes())["eye_catches"]["uses"]}
    media_caller = next(c for c in json.loads(media_in.read_bytes())["callers"]
                        if Path(c["tob"]["path"]).name == "s03c_19a.tob")
    ref = json.loads((BASE / "场景/s03c_06a.tob.json").read_bytes())
    ref_data = (SOURCE_TOB / ref["scene"]).read_bytes()
    preview_templates = {
        name: shape(*expression(next(c for c in ref["calls"] if offset(c) == pos), ref_data, inline_relocs, kind))
        for name, pos, kind in [("gate", 632, "op4"), ("selector", 838, "standalone")]
    }
    source_pins = {}
    outputs = {}
    all_calls = []
    all_uses = {}
    all_assets = {}
    index_out = []
    rule_counts = Counter()
    scopes = {}
    by_scene = {row["scene"]: row for row in index}
    assert len(by_scene) == 62
    with (RESOURCES / "剧本/scene_otr.jsonl").open("rb") as body:
        for indexed in index:
            scene = indexed["scene"]
            path = BASE / indexed["path"]
            scope = scopes[scene] = indexed["use_policy"]
            raw = path.read_bytes()
            assert sha(raw) == indexed["sha256"]
            doc = json.loads(raw)
            assert doc["scope"]["use_policy"] == scope
            data = (SOURCE_TOB / scene).read_bytes()
            assert sha(data) == doc["source_manifest"]["sha256"]
            source_pins[scene] = {"tob": sha(data), "r01": indexed["sha256"]}
            body_meta = doc["body_alignment"]
            title = ""
            by_seq = {}
            if body_meta:
                body.seek(body_meta["offset"])
                source_lines = body.read(body_meta["length"])
                assert sha(source_lines) == body_meta["sha256"], scene
                manuscript = json.loads(source_lines)
                assert manuscript["scene_id"] == body_meta["legacy_scene_id"], scene
                title = manuscript["title_cn"]
                by_seq = {line["seq"]: line for line in manuscript["lines"]}
            calls = doc["calls"]
            by_offset = {offset(c): c for c in calls}
            assert len(calls) == len(by_offset) == indexed["counts"]["calls"]
            page_map = next_same_page(calls)
            if scene == "s03c_01d2.tob":
                body_call = by_offset[2110]
                assert native(by_offset[2077]) == "op25" and native(by_offset[2140]) == "op16"
                assert body_call["coordinate"]["end"] == 2122
                for pos in (2077, 2110, 2140):
                    page_map[pos] = (body_call["line_ref"], 2110, 2140)
            dynamic = {}
            if scope == "scene_uses":
                dynamic.update(preview_rules(calls, preview_templates, data, inline_relocs))
            for call in calls:
                if call["system_service_calls"]:
                    eye = eye_map.get(Path(scene).stem)
                    if eye:
                        assert eye["TOB_sha256"] == sha(data)
                    if call["system_service_calls"][0]["literal_child"] == "SR_05":
                        assert media_caller["tob"]["sha256"] == sha(data)
                    dynamic.update(service_rules(call, by_offset, eye, media_caller))
            texts = {}
            descriptions = []
            first_call = len(all_calls)
            for call in calls:
                pos = offset(call)
                coord = call["coordinate"]
                assert 0 <= pos < coord["end"] <= len(data)
                assert coord["sha256"] == sha(data[pos:coord["end"]])
                rules = static_control(call, data, inline_relocs)
                rules.extend(entry for entry in (dynamic.get(pos), boundary_rules(call), playback_rule(call)) if entry)
                descriptions.append(rules)
                rule_counts.update(entry["rule"] for entry in rules)
                still_depends_on = [u["id"] for u in call["unresolved"]]
                if "vm_result_depends_on_state" in still_depends_on:
                    assert pos in dynamic, (scene, pos)
                    still_depends_on.remove("vm_result_depends_on_state")
                    still_depends_on.append("known_original_rule_requires_live_state")
                line_ref = call["line_ref"]
                if native(call) == "literal" and line_ref:
                    original_text = by_seq[line_ref["seq"]]
                    for field in ("index", "lineno", "kind"):
                        assert original_text[field] == line_ref[field]
                    for language in ("cn", "jp"):
                        assert sha(original_text[language].encode("utf-8")) == line_ref[language + "_sha256"]
                    texts[pos] = original_text
                same_page = page_map.get(pos)
                record = {
                    "source": "OTR", "scene": scene, "coordinate": coord, "native": native(call),
                    "r01_row": pos, "evidence_state": "same_version_original_bytes",
                    "scope": scope, "original_rule_details": rules, "state_dependent": still_depends_on,
                    "body_ref": line_ref, "page_ref": {"line_ref": same_page[0], "literal": same_page[1],
                                                        "input_wait": same_page[2]} if same_page else None,
                    "asset_use_ids": [u["use_id"] for u in call["resources"]],
                }
                all_calls.append(record)
                for u in call["resources"]:
                    use_id = u["use_id"]
                    assert u["source"] == "OTR" and u["scene"] == scene and use_id not in all_uses
                    key = u["asset_key"]
                    original = assets_orig[key]
                    if key not in all_assets:
                        all_assets[key] = {
                            "source": "OTR", "asset_key": key, "kind": original["kind"],
                            "source_locator": assets_in[key]["locator"], "source_sha256": original["original_sha256"],
                            "original_media": {"path": original["path"], "sha256": original["sha256"],
                                               "representation": original["representation"], "bytes": original["bytes"]},
                            **original_asset(original, assets_in[key], args.rehash_media),
                        }
                    binding = u["binding"]
                    layout = {k: binding[k] for k in ("actor_placement", "actor_slot", "logical_side",
                                                     "instruction_offset", "via") if k in binding}
                    all_uses[use_id] = {
                        "source": "OTR", "scene": scene, "coordinate": coord, "site": u["site"], "use_id": use_id,
                        "asset_key": key, "role": u["role"], "original_status": u["status"], "scope": scope,
                        "original_use_fingerprint": binding["use_id"],
                        "condition": u["condition"], "layout": layout,
                    }
            director = f"导演稿/{scene}.md"
            outputs[director] = director_page(scene, title, calls, descriptions, texts, doc["graph"], scope, page_map)
            excerpt = all_calls[first_call:]
            index_out.append({
                "source": "OTR", "scene": scene, "scope": scope, "r01_source": indexed["path"],
                "r01_sha256": indexed["sha256"], "r02_director": director,
                "r02_director_sha256": sha(outputs[director].encode("utf-8")),
                "records": len(calls), "row_start_0": first_call, "text_lines": len(texts),
                "page_wait_anchors": sum(1 for row in excerpt if row["native"] == "op16" and row["page_ref"]),
                "asset_uses": sum(len(row["asset_use_ids"]) for row in excerpt),
                "graph": doc["graph"],
            })

    withheld = scope_difference(scopes, all_uses)
    assert (len(all_calls), len(all_uses), len(all_assets)) == (19652, 4369, 1957)
    assert sum(row["text_lines"] for row in index_out) == 3898
    assert {name: rule_counts[name] for name in (
        "preview_visited_gate", "preview_next_declaration_index", "eyecatch_subroutine", "sr05_child_credits",
    )} == {"preview_visited_gate": 31, "preview_next_declaration_index": 31, "eyecatch_subroutine": 14,
           "sr05_child_credits": 1}
    outputs["逐位语义.jsonl"] = lines(all_calls)
    outputs["素材用点.jsonl"] = lines(all_uses[key] for key in sorted(all_uses))
    outputs["原素材实体.jsonl"] = lines(all_assets[key] for key in sorted(all_assets))
    outputs["逐场索引.jsonl"] = lines(index_out)
    outputs["准入差额.jsonl"] = lines(withheld)
    evidence = sorted({value for call in all_calls for row in call["original_rule_details"]
                       for key, value in row.items() if key == "evidence" or key.endswith("_evidence")})
    evidence_pins = {e: {"path": evidence_path(e).as_posix(), "sha256": file_sha(evidence_path(e))} for e in evidence}
    static_inputs = [BASE / "摘要.json", BASE / "逐场索引.jsonl", BASE / "资源身份.jsonl",
                     ORIGINALS / "manifest-OTR.jsonl", LIB / "收录范围/场景.jsonl", LIB / "收录范围/用点.jsonl",
                     eyes_in, media_in, EXPR_HELPER / "inspect_refs.py"]
    pinned = {p.as_posix(): file_sha(p) for p in static_inputs}
    receipt = {
        "source": "OTR", "release": RELEASE, "previous": BASE_RELEASE,
        "inputs_sha256": pinned, "original_control_evidence": evidence_pins, "scene_source_pins": source_pins,
        "counts": {"scenes": len(index_out), "native_positions": len(all_calls), "admitted_media_uses": len(all_uses),
                   "body_lines": sum(row["text_lines"] for row in index_out), "original_asset_keys": len(all_assets),
                   "directors": len(index_out), "withheld_comparison_uses": len(withheld),
                   "withheld_comparison_keys": len({r["asset_key"] for r in withheld}),
                   "rules": rule_counts},
        "outputs_sha256": {k: sha(v.encode("utf-8")) for k, v in outputs.items()},
        "verification_ceiling": "original static bytes plus separately reviewed controlled original slices",
    }
    outputs["固定回执.json"] = stable(receipt) + "\n"
    if not args.verify:
        args.output.mkdir(exist_ok=True)
    for rel, body in outputs.items():
        target = args.output / rel
        raw = body.encode("utf-8")
        if args.verify:
            assert target.read_bytes() == raw, target
        else:
            target.parent.mkdir(exist_ok=True)
            with target.open("xb") as stream:
                stream.write(raw)
    print(stable({"verified": args.verify, "media_rehashed": args.rehash_media, **receipt["counts"]}))


if __name__ == "__main__":
    main()
