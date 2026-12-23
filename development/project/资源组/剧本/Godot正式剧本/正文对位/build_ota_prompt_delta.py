"""Restore original After Story prompt display slots and reference their existing option labels."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import gzip
import json
from pathlib import Path
import sqlite3

from build_ot_text_delta import HERE, INDEX, SCRIPT_GROUP, WORKSPACE, digest, repo_path, rows


CORPUS = WORKSPACE / "工程/我们没有翅膀 After Story/语料"
STUDY = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
PARTITION = STUDY / "ota-3212-coverage/r01/sites.jsonl.gz"
TOB_RECORDS = STUDY / "ota-3226-coverage/original-manual-r06/原TOB用点.jsonl.gz"
OUTPUT = HERE / "OTA选择补齐.jsonl"

# Six already translated prompts are read from the curated scene table.
# Repeated late prompts retain a single phrasing per exact source string.
SUPPLEMENTS = {
    "「どうする、羽田君。やっぱり渡来さんと組む？」": "“怎么办，羽田君？还是跟渡来同学一组？”",
    "「か、考えてますよ。たとえば……」": "“有、有在想啊。比如说……”",
    "　どの俺が返事をしますか？": "由哪个我来回答？",
    "　どの俺が署名をもらいに行きますか？": "由哪个我去要签名？",
    "　どの俺が追いかけますか？": "由哪个我去追？",
}


def load(path):
    return json.loads(path.read_bytes())


def filtered_gzip(path, scenes):
    by_scene = defaultdict(list)
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        for row in map(json.loads, stream):
            if row.get("scene") in scenes:
                by_scene[row["scene"]].append(row)
    return by_scene


def source_position(raw, expected_jp, offset):
    text_bytes = expected_jp.encode("cp932")
    assert raw[offset:offset + len(text_bytes)] == text_bytes
    return {"offset": offset, "length": len(text_bytes), "sha256": digest(text_bytes)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    desired = defaultdict(list)
    omitted_ref = CORPUS / "_缺失正文.json"
    choices_path = CORPUS / "选择支补译.json"
    for order, row in enumerate(load(omitted_ref)):
        desired[Path(row["file"]).stem].append((order, row))
    assert len(desired) == 20
    options = {(row["file"], row["idx"]): (index, row) for index, row in enumerate(load(choices_path))}
    native_partition = filtered_gzip(PARTITION, desired)
    native_records = filtered_gzip(TOB_RECORDS, desired)
    translated = {row["script"]: row for row in rows(SCRIPT_GROUP / "scene_ota.jsonl")}
    current_scene_file = repo_path(SCRIPT_GROUP / "scene_ota.jsonl")

    with closing(sqlite3.connect(INDEX.as_uri() + "?mode=ro", uri=True)) as con:
        index = {scene: json.loads(raw) for scene, raw in con.execute(
            "select scene,record_json from scene where source='OTA'") if scene in desired}
    result = []
    for scene, ((old_prompt_id, prompt), (old_option_id, old_option)) in desired.items():
        source = CORPUS / "原文" / prompt["file"]
        source_bytes = source.read_bytes()
        assert digest(source_bytes) == index[scene]["source_sha256"]
        prompt_raw = prompt["jp"].encode("cp932")
        literal, = (row for row in native_partition[scene]
                    if row.get("kind") == "literal"
                    and source_bytes[row["offset"]:row["offset"] + len(prompt_raw)] == prompt_raw)
        assert digest(source_bytes[literal["offset"]:literal["end"]]) == literal["raw_sha256"]
        prepare, = (row for row in native_records[scene] if row["op"] == 14 and row["offset"] >= literal["end"])
        menu, = (row for row in native_records[scene] if row["op"] == 13 and row["offset"] >= prepare["end"])
        prompt_cn, = (l for l in translated[scene]["lines"] if l["index"] == prompt["idx"])
        option_id, option_group = options[old_option["file"], old_option["idx"]]
        labels = []
        for ordinal, option in enumerate(option_group["options"]):
            if option["jp"] != old_option["jp"]:
                continue
            assert menu["offset"] < option["off"] < menu["end"]
            assert option["cn"]
            labels.append({
                "source": source_position(source_bytes, option["jp"], option["off"]),
                "translation": {"file": repo_path(choices_path), "json_pointer": f"/{option_id}/options/{ordinal}/cn"},
                "candidate_ordinal": ordinal,
            })
        assert labels
        # Existing Chinese prompt bytes are preserved where the user's curated text has it.
        existing_cn = prompt_cn["cn"]
        chosen_cn = existing_cn or SUPPLEMENTS[prompt["jp"]]
        if not existing_cn:
            assert "\u3000" not in chosen_cn and chosen_cn.encode("gbk")
        result.append({
            "source": "OTA", "scene": scene,
            "original": {"file": repo_path(source), "sha256": index[scene]["source_sha256"],
                         "coordinate": "TOB_FILE"},
            "prepare_site": {"offset": prepare["offset"], "opcode": 14},
            "menu_site": {"offset": menu["offset"], "opcode": 13},
            "prompt": {"kind": "choice_prompt", "message_index": prompt["idx"], "jp": prompt["jp"],
                       "cn": chosen_cn, "source": source_position(source_bytes, prompt["jp"], literal["offset"]),
                       "historical_source": {"file": repo_path(omitted_ref), "json_pointer": f"/{old_prompt_id}/jp"},
                       "legacy": {"file": current_scene_file, "scene_id": translated[scene]["scene_id"],
                                  "seq": prompt_cn["seq"]},
                       "translation_status": "reuse_existing" if existing_cn else "source_verified_supplement"},
            "historical_option": {
                "kind": "choice_option", "message_index": old_option["idx"], "jp": old_option["jp"],
                "historical_source": {"file": repo_path(omitted_ref), "json_pointer": f"/{old_option_id}/jp"},
                "forms": labels, "emit_separate_dialogue": False,
            },
        })
    output = "".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in result).encode("utf-8")
    if args.verify:
        assert OUTPUT.read_bytes() == output
    else:
        temporary = OUTPUT.with_suffix(".tmp")
        temporary.write_bytes(output)
        temporary.replace(OUTPUT)
    print(json.dumps({"blocks": len(result), "label_addresses": sum(len(r["historical_option"]["forms"]) for r in result),
                      "prompts": Counter(r["prompt"]["translation_status"] for r in result),
                      "sha256": digest(output)}))


if __name__ == "__main__":
    main()
