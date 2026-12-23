"""Check the scene coordinates and print anchors against packed retail sources."""

import argparse
from collections import Counter
import json
from pathlib import Path
import struct

from 核验原语音 import HERE, NP, ORIGINAL, ArcFile, compact, digest, read, rows, sha, write_artifact
from bgi_arc import dsc_decompress, dsc_is_dsc

BODY = NP.parents[2] / "scene_np.jsonl"


def raw_member(scene):
    original = scene["original_scene"]
    location = original["locator"]
    path = ORIGINAL / Path(location["archive"]).name
    with ArcFile(path) as arc:
        member = arc.entries[location["member_index"]]
        assert (member.name, member.offset, member.size) == (
            location["member"], location["offset"], location["raw_bytes"])
        packed = arc.read(member)
    assert sha(packed) == original["packed_sha256"]
    raw = dsc_decompress(packed) if dsc_is_dsc(packed) else packed
    assert sha(raw) == original["content_sha256"]
    return raw


def original_c_string(raw, at):
    assert 0 < at < len(raw), at
    return raw[at:raw.index(b"\0", at)]


def print_operands(raw, earlier, event, text_rows):
    site = event["site"]
    base = site["FILE"] - site["CODE"]
    assert base == 0x40
    assert len(earlier) == 5
    ops = [struct.unpack_from("<II", raw, op["site"]["FILE"]) for op in earlier]
    assert [opcode for opcode, _ in ops] in ([0, 0, 0, 0, 3], [0, 0, 0, 3, 3])
    assert [value for _, value in ops[:3]] == [1, 1, 0]
    name = original_c_string(raw, base + ops[3][1]) if ops[3][0] == 3 else b""
    if ops[3][0] == 0:
        assert ops[3][1] == 0
    text = original_c_string(raw, base + ops[4][1])
    semantic = event["original"]["line_ref"]
    assert sha(text) == event["original"]["original_body_sha256"]
    source_line = text_rows[(semantic["scene"], semantic["seq"])]
    assert text.decode("cp932") == source_line["jp"]
    assert semantic["jp_sha256"] == sha(source_line["jp"].encode())
    assert semantic["cn_sha256"] == sha(source_line["cn"].encode())
    assert semantic["lineno"] == source_line["lineno"]
    original_speaker = name.decode("cp932")
    projected_speaker = source_line["speaker_jp"]
    if "original_speaker_jp" in semantic:
        assert semantic["original_speaker_jp"] == original_speaker
    return {
        "source": "NP", "scene": event["scene"], "site": site, "body_scene": semantic["scene"],
        "body_seq": semantic["seq"], "line_index": semantic["index"], "text_literal_FILE": base + ops[4][1],
        "original_text_cp932_sha256": sha(text), "original_speaker_cp932_sha256": sha(name),
        "original_speaker": original_speaker, "original_window_text_kind": "named" if name else "unnamed",
        "old_formal_speaker_matches": original_speaker == projected_speaker,
        "original_speaker_literal_FILE": base + ops[3][1] if ops[3][0] == 3 else None,
        "formal_translation_sha256": semantic["cn_sha256"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    raw_index = NP / "逐场索引.jsonl"
    assert digest(raw_index) == read(HERE / "原语音回执.json")["base_index_sha256"]
    body = {(scene["scene_id"], row["seq"]): row for scene in rows(BODY) for row in scene["lines"]}
    lines, receipt_rows, bytes_results = [], [], Counter()
    for base_entry in rows(raw_index):
        name = base_entry["scene"]
        machine = NP / base_entry["machine"]
        assert digest(machine) == base_entry["sha256"]
        base = read(machine)
        raw = raw_member(base)
        all_sites = base["events"]
        check_count = Counter()
        for i, event in enumerate(all_sites):
            site, original = event["site"], event["original"] or {}
            if "raw_hex" in original:
                want = bytes.fromhex(original["raw_hex"])
                assert raw[site["FILE"]:site["FILE"] + len(want)] == want, (name, site)
                check_count["original_opcode_bytes"] += 1
            else:
                assert event["reader"]
                check_count["source_member_pinned_control_anchors"] += 1
            if event["operation"] == "np.op.140":
                lines.append(print_operands(raw, all_sites[i - 5:i], event, body))
                check_count["original_print_operands"] += 1
        bytes_results.update(check_count)
        receipt_rows.append({"scene": name, "unpacked_sha256": sha(raw), "source_doc_sha256": base_entry["sha256"],
                             "original_byte_checks": dict(sorted(check_count.items()))})
    assert len(receipt_rows) == 32
    assert bytes_results["original_opcode_bytes"] + bytes_results["source_member_pinned_control_anchors"] == 44460
    assert len(lines) == bytes_results["original_print_operands"] == 1877
    assert len({(r["scene"], r["site"]["CODE"]) for r in lines}) == 1877
    mapped_lines = Counter((r["body_scene"], r["body_seq"]) for r in lines)
    result = {
        "verified_members": receipt_rows, "counts": dict(sorted(bytes_results.items())),
        "named_prints": sum(row["original_window_text_kind"] == "named" for row in lines),
        "formal_speaker_differences": sum(not row["old_formal_speaker_matches"] for row in lines),
        "distinct_formal_text_anchors": len(mapped_lines),
        "reused_formal_text_anchors": [
            {"body_scene": name, "body_seq": seq, "original_print_sites": count}
            for (name, seq), count in sorted(mapped_lines.items()) if count > 1
        ],
        "body_source_sha256": digest(BODY),
        "print_sites_sha256": write_artifact("原正文核对.jsonl", "".join(compact(r) + "\n" for r in lines), args.write),
    }
    print(compact({**result["counts"], "formal_speaker_differences": result["formal_speaker_differences"],
                   "receipt_sha256": write_artifact("原成员复核.json", json.dumps(result, ensure_ascii=False, indent=2) + "\n", args.write)}))


if __name__ == "__main__":
    main()
