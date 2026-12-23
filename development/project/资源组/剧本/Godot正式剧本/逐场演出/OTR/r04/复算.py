"""冻结 OTR 真实回访简介与 01D 选择窗资料。"""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
R02 = HERE.parent / "r02"
R03 = HERE.parent / "r03"
# Use the pinned parser and serializers without modifying old versions.
sys.path.insert(0, str(R02))
from 构建 import BASE, RESOURCES, ROOT, SOURCE_TOB, file_sha, lines, md, native, offset, rows, sha, stable
sys.path.remove(str(R02))
from 核定稿 import verify_library
from 核选择窗 import choice_dependencies

R03_HASH = "ac28a584e2eadfbc99029055b10a5ca7d7528aea20f907c1af7e5f001439559e"
R03_REVIEW = ROOT / "工程记录/2026-11-28_对于OTR亚衣线地基审查返工r03与定稿候选绑定的独立差审.md"
SYNOPSIS = RESOURCES / "剧本/章节简介.tsv"
RAW_SYNOPSIS = RESOURCES / "剧本/简介/_raw_otr.tsv"
MISSING_NOTE = "该条回访简介沿原字串，中文待精确对位。"


def tsv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        yield from csv.DictReader(stream, delimiter="\t")


def from_cell(text):
    return text.replace("\\n", "\n").replace("\\t", "\t")


def pull_text(ref, approved, extraction):
    scene = ref["scene"]
    coord = ref["coordinate"]
    body = json.loads((BASE / "场景" / f"{scene}.json").read_bytes())
    raw = (SOURCE_TOB / scene).read_bytes()
    assert sha(raw) == body["source_manifest"]["sha256"]
    record = next(r for r in body["calls"] if offset(r) == coord["start"])
    assert native(record) == "op127" and record["coordinate"] == coord
    assert coord["sha256"] == sha(raw[coord["start"]:coord["end"]])
    operand = record["parameters"]["wire_record"][6]
    payload = bytes.fromhex(operand["data_hex"])
    original, nul, padding = payload.partition(b"\0")
    assert nul and not padding.strip(b"\0")
    assert ref["raw_text_sha256"] == sha(payload)
    jp = original.decode("cp932")
    assert jp == ref["original_text"] == from_cell(approved["简介jp"]) == from_cell(extraction["简介jp"])
    cell_start = int(extraction["tob偏移"])
    cell = bytes.fromhex(operand["raw_hex"])
    assert len(cell) == len(payload) + 4 and cell[4:] == payload
    assert coord["start"] <= cell_start < cell_start + len(cell) <= coord["end"]
    assert raw[cell_start:cell_start + len(cell)] == cell
    text_start = cell_start + 4
    assert approved["采用"] == "是" and approved["来源"] == "otr"
    cn = from_cell(approved["简介cn"])
    assert cn.strip() and cn != jp and approved["译文状态"] != "需新译", scene
    return {
        "source": "OTR", "scene": scene, "coordinate": coord,
        "role": "revisit_summary", "parameter_1_based": 7,
        "original_string_parameter_start": cell_start,
        "payload_original_cp932_span": [text_start, text_start + len(original)],
        "payload_wire_sha256": ref["raw_text_sha256"], "original_utf8_sha256": sha(jp.encode("utf-8")),
        "cn": cn, "cn_utf8_sha256": sha(cn.encode("utf-8")),
        "translation_provenance": {
            "source": "pinned_existing_same_source_exact_original",
            "table": SYNOPSIS.name, "table_serial": int(approved["序号"]),
            "table_source": approved["来源"], "table_status": approved["译文状态"],
            "table_translation_origin": approved["译文来源"],
            "table_original_newline_positions": approved["原文换行位置"],
        },
    }


def build(verify):
    assert file_sha(R03 / "固定回执.json") == R03_HASH
    r03_receipt = json.loads((R03 / "固定回执.json").read_bytes())
    for name in ("逐场索引.jsonl", "逐位修订.jsonl"):
        assert file_sha(R03 / name) == r03_receipt["outputs_sha256"][name]
    summaries = {
        r["scene"]: r for r in rows(R02 / "控件文字原位.jsonl") if r["role"] == "revisit_summary"
    }
    found = {}
    for r in tsv(SYNOPSIS):
        scene = r["脚本"] + ".tob"
        if r["来源"] == "otr" and scene in summaries and from_cell(r["简介jp"]) == summaries[scene]["original_text"]:
            assert scene not in found
            found[scene] = r
    extracted = {r["script"] + ".tob": r for r in tsv(RAW_SYNOPSIS)}
    assert len(summaries) == 31 and set(found) == set(summaries)
    text = {n: pull_text(summary, found[n], extracted[n]) for n, summary in summaries.items()}
    prior_rules = {
        r["scene"]: r for r in rows(R03 / "逐位修订.jsonl") if r["affected_rule"] == "preview_modal"
    }
    director_index = []
    out = {}
    overlays = []
    for previous in rows(R03 / "逐场索引.jsonl"):
        scene = previous["scene"]
        prior_path = R03 / previous["director"]
        page = prior_path.read_bytes()
        assert sha(page) == previous["director_sha256"]
        if scene not in text:
            director_index.append({**previous, "director": "../r03/" + previous["director"]})
            continue
        source = text[scene]
        rule = prior_rules[scene]
        assert rule["coordinate"] == source["coordinate"]
        new_rule = dict(rule["original_rule_detail"])
        assert new_rule["revisit_summary"]["original_wire_sha256"] == source["payload_wire_sha256"]
        assert new_rule["zh"].count(MISSING_NOTE) == 1
        new_rule["zh"] = new_rule["zh"].replace(MISSING_NOTE, "回访简介　" + source["cn"])
        new_rule["revisit_summary"] = {
            **new_rule["revisit_summary"], "cn_status": "pinned_existing_same_source_exact_original",
            "cn": source["cn"], "cn_sha256": source["cn_utf8_sha256"],
        }
        overlays.append({
            "source": "OTR", "scene": scene, "coordinate": rule["coordinate"], "rule_to_replace": "preview_modal",
            "r03_rule_sha256": sha(stable(rule["original_rule_detail"]).encode("utf-8")),
            "translated_text_ref": {"file": "回访简介原位.jsonl", "table_serial": source["translation_provenance"]["table_serial"]},
            "original_rule_detail": new_rule,
        })
        old_sentence = md(rule["original_rule_detail"]["zh"])
        new_sentence = md(new_rule["zh"])
        page_text = page.decode("utf-8")
        anchor = f'<a id="tob-{source["coordinate"]["start"]}"></a>'
        assert sum(anchor in line and old_sentence in line for line in page_text.splitlines()) == 1
        assert page_text.count(old_sentence) == 1
        current = page_text.replace(old_sentence, new_sentence, 1)
        filename = f"导演稿/{scene}.md"
        out[filename] = current
        director_index.append({**previous, "director": filename, "director_sha256": sha(current.encode("utf-8"))})
    assert len(out) == len(overlays) == 31 and len(director_index) == 62
    assets, asset_check, withheld = verify_library(R02)
    choice = choice_dependencies(R02, withheld)
    out.update({
        "回访简介原位.jsonl": lines(text.values()), "逐位修订.jsonl": lines(overlays),
        "逐场索引.jsonl": lines(director_index), "01D选择窗原图.json": stable(choice) + "\n",
        "定稿绑定-r03.jsonl": assets, "定稿复验-r03.json": stable(asset_check) + "\n",
    })
    receipt = {
        "release": "FIVE-SEM-20261128/otr-groundwork-r04",
        "base_release": r03_receipt["release"], "r03_receipt_sha256": R03_HASH,
        "inputs_sha256": {path.as_posix(): file_sha(path) for path in
                          (R03_REVIEW, SYNOPSIS, RAW_SYNOPSIS, R02 / "控件文字原位.jsonl",
                           R02 / "候选绑定-r01.jsonl", R02 / "素材用点.jsonl", R02 / "准入差额.jsonl")},
        "output_sha256": {n: sha(v.encode("utf-8")) for n, v in out.items()},
        "counts": {"director_pages": len(director_index), "director_pages_updated": len(overlays),
                   "existing_same_source_exact_translations": len(text), "new_translations": 0,
                   "final_library_use_ids": asset_check["use_count"],
                   "source_UI_assets": len({u["asset_key"] for u in choice["dependencies"]}),
                   "source_UI_dependencies": len(choice["dependencies"])},
    }
    out["固定回执.json"] = stable(receipt) + "\n"
    for path, content in out.items():
        dest = HERE / path
        data = content.encode("utf-8")
        if verify:
            assert dest.read_bytes() == data, dest
        else:
            dest.parent.mkdir(exist_ok=True)
            with dest.open("xb") as stream:
                stream.write(data)
    print(stable(receipt["counts"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    build(parser.parse_args().verify)
