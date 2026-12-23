"""固定 OTR 预览、章题和选择行的原字串证据。"""

import argparse
from collections import Counter
import json
from pathlib import Path

from 构建 import BASE, HERE, RESOURCES, SOURCE_TOB, lines, native, offset, rows, sha, stable


def raw_string(item):
    raw = bytes.fromhex(item["data_hex"])
    text, terminator, padding = raw.partition(b"\0")
    assert terminator and padding.strip(b"\0") == b""
    assert text.decode("cp932") == item["text"]
    return {"original_text": item["text"], "raw_text_sha256": sha(raw)}


def main(verify):
    out = []
    translated = {
        r["scene_id"]: r for r in rows(RESOURCES / "剧本/scene_otr.jsonl")
        if r["choices"] or r["title_variants"]
    }
    for row in rows(BASE / "逐场索引.jsonl"):
        raw = (BASE / row["path"]).read_bytes()
        assert sha(raw) == row["sha256"]
        scene = json.loads(raw)
        name = scene["scene"]
        binary = (SOURCE_TOB / name).read_bytes()
        original = [r for r in scene["calls"] if native(r) in ("op18", "op127", "op13")]
        if not original:
            continue
        body = scene["body_alignment"]
        scene_id = body["legacy_scene_id"] if body else "otr_" + Path(name).stem
        tpl = translated[scene_id]
        for call in original:
            coord = call["coordinate"]
            assert coord["sha256"] == sha(binary[offset(call):coord["end"]])
            identity = {"source": "OTR", "scene": name, "coordinate": coord, "native": native(call)}
            items = call["parameters"]["wire_record"]
            if native(call) == "op18":
                text = raw_string(items[0])
                options = {r["jp"]: r for r in tpl["title_variants"]}
                localization = options[text["original_text"]]
                assert localization["cn"] and localization["cn"] == tpl["title_cn"]
                out.append({**identity, **text, "role": "chapter_title", "cn": localization["cn"],
                            "cn_origin": localization["cn_origin"], "translation_status": "pinned_existing_cn"})
            if native(call) == "op127":
                text = raw_string(items[-1])
                assert text["original_text"]
                out.append({**identity, **text, "role": "revisit_summary", "cn": None, "argument_0_based": 6,
                            "translation_status": "no_exact_cn_mapping_in_pinned_manuscript"})
            if native(call) == "op13":
                tag = [item for item in items if item["kind"] == "string"]
                assert len(tag) == len(tpl["choices"]) == 2
                for i, (wire, choice) in enumerate(zip(tag, tpl["choices"], strict=True)):
                    text = raw_string(wire)
                    assert text["original_text"] == choice["text_jp"] and choice["confirmed"]
                    out.append({**identity, **text, "role": "choice_text", "row_0_based": i,
                                "cn": choice["text_cn"], "cn_origin": choice["cn_origin"],
                                "translation_status": "pinned_existing_cn"})
    counts = Counter(r["role"] for r in out)
    assert counts == {"chapter_title": 31, "revisit_summary": 31, "choice_text": 2}
    data = lines(out).encode("utf-8")
    path = HERE / "控件文字原位.jsonl"
    if verify:
        assert path.read_bytes() == data
    else:
        with path.open("xb") as file:
            file.write(data)
    print(stable({"rows": counts, "sha256": sha(data)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    main(parser.parse_args().verify)
