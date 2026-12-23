"""核对 31 场预览状态写入及 20A 通关位组合。"""

import argparse
import json
import struct

from 构建 import BASE, HERE, SOURCE_TOB, inline_relocs, lines, native, offset, rows, sha, stable
from 源规则 import verified_expression


def read_words(code):
    return struct.unpack(f"<{len(code) // 4}I", code)


def relocation_values(relocs):
    return {r["slot_offset"]: (r["group"], r["index"]) for r in relocs}


def preview_init(code, relocs):
    assert len(code) >= 44 and (len(code) - 44) % 40 == 0
    count = (len(code) - 44) // 40
    words = read_words(code)
    refs = {8: (0, 720), 20: (0, 721), 32 + 40 * count: (0, 722)}
    assert words[0] == words[3] == 31
    values = []
    for i in range(count):
        pc = 24 + 40 * i
        chunk = words[pc // 4:pc // 4 + 10]
        assert (chunk[0], chunk[3], chunk[4], chunk[5], chunk[7], chunk[9]) == (31, 13, 0, i * 4, 31, 0)
        refs.update({pc + 4: (0, 723), pc + 8: (4, pc + 16), pc + 24: (4, pc + 36)})
        values.append(chunk[8])
    assert words[-5] == 31 and words[-4] == count and words[-2:] == (1, 0)
    assert relocation_values(relocs) == refs
    return {"G720": words[1], "G721": words[4], "G722": count, "G723_first8": values[:8]}


def completion(code, relocs):
    w = read_words(code)
    refs = relocation_values(relocs)
    assert w[:2] == (31, 1) and refs[8] == (0, 8)
    assert w[3] == w[6] == 32
    source_flags = [refs[16][1], refs[28][1]]
    expected = {8: (0, 8), 16: (0, 5), 20: (4, 40), 28: (0, 6), 32: (4, 44), 144: (0, 9)}
    for i, source in enumerate((2, 7, 4)):
        pc = 36 + 28 * i
        assert w[pc // 4:pc // 4 + 3] == (19, 0, 0)
        assert w[(pc + 16) // 4] == 32
        expected.update({pc + 12: (4, pc + 32), pc + 20: (0, source), pc + 24: (4, pc + 36)})
        source_flags.append(refs[pc + 20][1])
    assert w[30:33] == (19, 0, 0) and w[34:36] == (31, 0) and w[-2:] == (1, 0)
    expected[132] = (4, 140)
    assert refs == expected and source_flags == [5, 6, 2, 7, 4]
    return {"G8": 1, "G9": {"bitwise_and": source_flags}}


def main(verify):
    states = []
    for row in rows(BASE / "逐场索引.jsonl"):
        if row["use_policy"] != "scene_uses":
            continue
        raw = (BASE / row["path"]).read_bytes()
        assert sha(raw) == row["sha256"]
        scene = json.loads(raw)
        data = (SOURCE_TOB / row["scene"]).read_bytes()
        assert sha(data) == scene["source_manifest"]["sha256"]
        calls = scene["calls"]
        modal = next(c for c in calls if native(c) == "op127")
        for call in calls:
            if native(call) != "standalone_expression" or call["unresolved"]:
                continue
            coord = call["coordinate"]
            assert sha(data[offset(call):coord["end"]]) == coord["sha256"]
            code, relocs = verified_expression(call, data, inline_relocs, "standalone")
            state = {"source": "OTR", "scene": row["scene"], "coordinate": coord}
            if offset(call) < offset(modal):
                observed = preview_init(code, relocs)
                assert all(use["condition"]["arguments"] == observed for use in modal["resources"])
                fields = [use["name"] for use in modal["resources"] if use["role"] == "preview-character-chip"]
                assert set(fields) == {f"SYS/SS_F{i:02}.ELG" for i in observed["G723_first8"]}
                assert bool(observed["G721"]) == any(use["role"] == "preview-date-image" for use in modal["resources"])
                state.update(rule="initialize_original_preview", write=observed, consumer=offset(modal),
                             original_use_ids=[use["use_id"] for use in modal["resources"]],
                             zh="原场头写预览样式、日期、角色头像数组及个数。日期为 0 时无日期图。"
                                "头像依原数组前 min(G722,8) 项出场。")
            else:
                assert row["scene"] == "s03c_20a.tob" and offset(call) == 16221
                state.update(rule="calculate_original_completion", write=completion(code, relocs),
                             zh="写 G8=1，按 G5、G6、G2、G7、G4 的共同位赋 G9。"
                                "后续原 Main 判断标题时另读 G4、G5、G7 的共同位。")
            states.append(state)
    assert len(states) == 32 and len({r["scene"] for r in states}) == 31
    payload = lines(states).encode("utf-8")
    target = HERE / "章节与结局状态.jsonl"
    if verify:
        assert target.read_bytes() == payload
    else:
        with target.open("xb") as file:
            file.write(payload)
    print(stable({"positions": len(states), "sha256": sha(payload)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    main(parser.parse_args().verify)
