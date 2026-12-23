"""Publish native OTA scene annotations with the bound Chinese text and proven media order."""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from html import escape
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
R04 = HERE.parent / "ota-source-r04"
PROJECT = HERE.parents[7]
VERSION = "ota-source-r05"
R04_SHA = "99083d972abc6bdfb80fb40f5f7a296e7e30c06a15ba617d8ab6c2031358cffd"
sys.path.insert(0, str(R04))
from 生成逐场 import AssetCatalog, event_description


def read_json(raw):
    return json.loads(raw)


def digest(raw):
    return sha256(raw).hexdigest()


def file_pin(path):
    return {"path": path.relative_to(PROJECT).as_posix(), "sha256": digest(path.read_bytes())}


def jsonl(raw):
    return map(read_json, raw.splitlines())


def compact(value):
    return (json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def read_checked(pin):
    raw = (PROJECT / pin["path"]).read_bytes()
    assert digest(raw) == pin["sha256"], pin["path"]
    return raw


class ExistingChinese:
    def __init__(self, paths):
        self.text_file = paths["existing_text"]["path"]
        self.prompt_file = paths["choice_prompt"]["path"]
        self.raw_text = read_checked(paths["existing_text"])
        self.scenes = {r["scene_id"]: r for r in jsonl(self.raw_text)}
        self.prompts = {r["scene"]: r for r in jsonl(read_checked(paths["choice_prompt"]))}
        assert len(self.scenes) == 172 and len(self.prompts) == 20

    def line(self, scene, entry):
        row = self.scenes[f"ota_{scene}"]
        number = entry["seq"]
        line = row["lines"][number - 1]
        assert entry["kind"] == line["kind"] and entry["index"] == line["index"]
        assert number == line["seq"] and line["cn"] and entry["has_cn"]
        assert entry["original_literal_prefix_matches"]
        if line["kind"] == "dialogue":
            assert line["speaker"]
        return {
            "kind": line["kind"], "speaker_cn": line["speaker"] or None, "text_cn": line["cn"],
            "source_ref": {"file": self.text_file, "scene_id": row["scene_id"], "seq": number,
                           "field": "cn", "source_address": entry["source_address"]},
        }

    def prepare(self, scene, source_sha, proof):
        item = self.prompts[scene]
        assert item["original"]["sha256"] == source_sha
        prompt = item["prompt"]
        assert prompt["source"]["sha256"] == proof["prompt"]["raw_sha256"]
        assert prompt["source"]["offset"] == proof["prompt"]["offset"]
        assert prompt["cn"] and item["prepare_site"]["offset"] == proof["prompt_prep"]["offset"]
        assert item["menu_site"]["offset"] == proof["menu"]["offset"]
        status = prompt["translation_status"]
        if status == "reuse_existing":
            legacy = prompt["legacy"]
            line = self.scenes[legacy["scene_id"]]["lines"][legacy["seq"] - 1]
            assert line["seq"] == legacy["seq"] and line["cn"] == prompt["cn"]
        return {
            "kind": "choice_prompt", "speaker_cn": None, "text_cn": prompt["cn"],
            "translation_status": status,
            "source_ref": {"file": self.prompt_file, "scene_id": scene, "field": "prompt.cn",
                           "source_address": prompt["source"]["offset"]},
        }

    def label(self, choice):
        reference = choice["label_ref"]
        assert reference["file"] == self.text_file
        start, count = reference["file_offset"], reference["length"]
        raw = self.raw_text[start:start + count]
        assert digest(raw) == reference["sha256"]
        row = read_json(raw)
        assert row["scene_id"] == reference["scene_id"]
        value = row
        for member in reference["path"]:
            value = value[member]
        assert isinstance(value, str) and value
        return value


def attach_chinese(doc, chinese, counts):
    scene = doc["scene"]
    source = doc["original_scene"]
    if source["script_kind"] != "TOB":
        return
    events = doc["events"]
    by_offset = {e["site"]["offset"]: e for e in events}
    assert len(by_offset) == len(events)
    presented = set()
    for event in events:
        offset = event["site"]["offset"]
        for ref in event.get("body_refs", []):
            assert "chinese" not in event
            display = chinese.line(scene, ref)
            event["chinese"] = display
            seq = display["source_ref"]["seq"]
            assert seq not in presented
            presented.add(seq)
            counts[display["kind"]] += 1
        op = event["operation"]
        if op == "ota.op.16":
            counts["anchored_page_waits"] += 1
            page = event["performance"]["page"]
            previous = by_offset[page["literal"]["offset"]]
            assert previous["chinese"]["source_ref"]["seq"] == page["text"]["seq"]
            assert previous["original"]["raw_sha256"] == page["literal"]["raw_sha256"]
            event["display_text_site"] = page["literal"]["offset"]
        if op != "ota.op.17":
            continue
        proof = event["performance"]["choice"]
        prompt = chinese.prepare(scene, source["source_sha256"], proof)
        text_at = prompt["source_ref"]["source_address"]
        literal = by_offset[text_at]
        assert literal["operation"] == "ota.literal" and "chinese" not in literal
        literal["chinese"] = prompt
        counts[prompt["translation_status"]] += 1
        counts["choice_prompt"] += 1
        refs = event["next"]["choice"]
        assert len(refs["options"]) == len(proof["options"])
        menu = by_offset[proof["menu"]["offset"]]
        assert menu["operation"] == "ota.op.13"
        labels = []
        for view, chosen in zip(refs["options"], proof["options"]):
            assert {k: view[k] for k in chosen} == chosen
            ref = view["label_ref"]
            assert ref["scene_id"] == f"ota_{scene}"
            labels.append({
                "row": view["row"], "input": view["input_value"], "text_cn": chinese.label(view),
                "original_label_site": ref["original_file_offset"], "write": view["write"], "target": view["target"],
                "source_ref": ref,
            })
        counts["choice_option"] += len(labels)
        cancel = refs["cancel"]
        assert cancel["preserve_g285"] and cancel["do_not_dispatch_choice"]
        menu["choice_display"] = {"options": labels}
        event["choice_display"] = {"menu_offset": proof["menu"]["offset"], "cancel": cancel}
        counts["choice_wait"] += 1


def media_refs(event, counts):
    resources = event["resources"]
    performance = event.get("performance", {})
    if event["operation"] != "ota.op.115" or not resources:
        return "用点", "、", resources
    order = performance["source_request_order"]
    by_use = {r["use_id"]: r for r in resources}
    assert len(order) <= 2 and len(order) == len(by_use) and set(order) == set(by_use)
    effective = [by_use[use] for use in order]
    if len(order) == 2:
        assert effective[0]["name"].upper().endswith("B.OGG")
        assert effective[1]["name"].upper().endswith("A.OGG")
        roles = ["B 轨 · 首参", "A 轨 · 次参"]
        counts["bgm_paired_argument_order"] += 1
    else:
        roles = ["单轨 · 首参"]
        counts["bgm_single_argument"] += 1
    event["presented_media_order"] = {
        "meaning": "original_music_player_arguments", "use_ids": order, "roles_cn": roles,
    }
    return "原播放器入参", " → ", effective


def cell(value):
    return escape(str(value), quote=False).replace("|", "&#124;").replace("\r\n", "<br>").replace("\n", "<br>")


def chinese_value(surface):
    label = surface["speaker_cn"] or {
        "choice_prompt": "选前提示", "title": "题名", "narration": "旁白",
    }[surface["kind"]]
    return f"<strong>{cell(label)}</strong>　{cell(surface['text_cn'])}"


def choose_line(options):
    rows = []
    for item in options:
        where = item["target"]
        write = item["write"]
        rows.append(
            f"{item['row'] + 1}. {cell(item['text_cn'])}　"
            f"@{item['original_label_site']}  → {cell(where['scene'])}@{where['original_offset']}　"
            f"写 {cell(write['bank'])}[{write['index']}][{write['element']}]={write['value']}"
        )
    return "<br>".join(rows)


def director(doc, counts):
    scene = doc["scene"]
    body = [
        f"# OTA · {scene} 原作演出", "",
        f"[机读场稿]({scene}.json) · [逐场入口](../README.md)", "",
        "按原地址查阅。中文栏直接显示已有稿。分支、输入和任务状态决定实际到达顺序。", "",
    ]
    if module := doc["control"].get("module"):
        body.extend([module["use"], "", module["flow"], ""])
    body.extend([
        "| 原位 | 动作 | 中文与原状态 | 正常后继 |",
        "| --- | --- | --- | --- |",
    ])
    for event in doc["events"]:
        if not event["reader"]:
            continue
        site = event["site"]
        position = site["offset"]
        detail = []
        if text := event.get("chinese"):
            detail.append(chinese_value(text))
        if choice := event.get("choice_display"):
            if "options" in choice:
                detail.append(choose_line(choice["options"]))
            else:
                detail.append(f"选择结果按原选单 @{choice['menu_offset']} 分流。取消保留 G0[285][0]，不触发选择分派。")
        summary = event_description(event)
        if summary:
            detail.append(cell(summary))
        if offset := event.get("display_text_site"):
            detail.append(f"本页正文 @{offset}")
        label, sep, assets = media_refs(event, counts)
        if assets:
            roles = event.get("presented_media_order", {}).get("roles_cn", [""] * len(assets))
            entries = sep.join(
                f"{cell(item['name'])} [{item['use_id']}]（{cell(role + '，' if role else '')}"
                f"{cell(AssetCatalog.STATUS_NAMES.get(status, status))}）"
                for item, role in zip(assets, roles) for status in (item["asset_binding"]["status"],)
            )
            detail.append(f"{label}　{entries}")
        nxt = event["next"].get("lexical", {}).get("offset")
        if nxt is None:
            nxt = event["next"].get("fallthrough", {}).get("offset")
        cells = (f"{site['coordinate']} {position}", cell(event["label"]),
                 "<br>".join(detail), "" if nxt is None else f"@{nxt}")
        body.append("| " + " | ".join(cells) + " |")
    if doc["rules"]:
        body.extend(["", "## 本场动作规则", ""])
        for rule in doc["rules"].values():
            summary = [rule["flow"]] if rule.get("flow") else []
            for steps in rule.get("paths", {}).values():
                summary.append(steps if isinstance(steps, str) else "。".join(steps))
            if summary:
                body.append(f"- **{rule['label']}**。" + "。".join(s.rstrip("。") for s in summary) + "。")
    return "\n".join(body) + "\n"


def build():
    baseline = (R04 / "复核.json").read_bytes()
    assert digest(baseline) == R04_SHA
    receipt = read_json(baseline)
    index_path = R04 / "逐场索引.jsonl"
    old_index = index_path.read_bytes()
    assert digest(old_index) == receipt["index_sha256"]
    chinese = ExistingChinese(receipt["inputs"])
    seen = Counter()
    new_index = []
    for meta in jsonl(old_index):
        raw = (R04 / meta["machine"]).read_bytes()
        assert digest(raw) == meta["machine_sha256"]
        doc = read_json(raw)
        assert doc["scene"] == meta["scene"] and doc["version"] == "ota-source-r04"
        assert doc["original_scene"]["source_sha256"] == meta["original_sha256"]
        assert len(doc["events"]) == meta["event_count"]
        attach_chinese(doc, chinese, seen)
        markdown = director(doc, seen)
        text = markdown.encode("utf-8")
        doc["version"] = VERSION
        doc["director"] = {"sha256": digest(text), "markdown": markdown}
        candidate = compact(doc)
        new_meta = {**meta, "machine_sha256": digest(candidate), "reader_sha256": digest(text)}
        new_index.append(new_meta)
        yield meta["machine"], candidate
        yield meta["reader"], text
    assert len(new_index) == 187
    assert {key: seen[key] for key in (
        "choice_prompt", "choice_option", "choice_wait", "title", "dialogue", "narration", "anchored_page_waits",
        "bgm_paired_argument_order", "bgm_single_argument",
    )} == {
        "choice_prompt": 20, "choice_option": 55, "choice_wait": 20, "title": 166,
        "dialogue": 11667, "narration": 6340, "anchored_page_waits": 18007,
        "bgm_paired_argument_order": 539, "bgm_single_argument": 34,
    }
    index = b"".join(map(compact, new_index))
    assert digest((R04 / "原边界待证.jsonl").read_bytes()) == receipt["pending_sha256"]
    yield "逐场索引.jsonl", index
    yield "复核.json", json.dumps({
        "version": VERSION,
        "asset_catalog": receipt["asset_catalog"],
        "counts": dict(sorted(seen.items())),
        "index_sha256": digest(index),
        "r04_receipt": file_pin(R04 / "复核.json"),
        "r04_index": file_pin(index_path),
        "r04_director_helpers": receipt["inputs"]["unified_generator"],
        "existing_text": receipt["inputs"]["existing_text"],
        "choice_prompt": receipt["inputs"]["choice_prompt"],
        "generator": file_pin(Path(__file__).resolve()),
    }, ensure_ascii=False, indent=2).encode("utf-8") + b"\n"


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    if args.write and (HERE / "复核.json").is_file():
        cli.error("版本已固定")
    mismatches = []
    for path, blob in build():
        file = HERE / path
        if args.write:
            file.parent.mkdir(exist_ok=True)
            file.write_bytes(blob)
        elif not file.is_file() or file.read_bytes() != blob:
            mismatches.append(path)
    if mismatches:
        raise SystemExit("差异 " + ", ".join(mismatches[:6]) + f"（{len(mismatches)} 件）")
    print("OTA source r05: scene and inline Chinese director bytes verified")


if __name__ == "__main__":
    main()
