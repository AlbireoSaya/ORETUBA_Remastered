"""Prepare original OT Aya exits from the fixed graph and source instructions."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
ROOT = PROJECT.parents[1]
SCRIPT = ROOT / "工程/我们没有翅膀/解包/SCRIPT"
R_SCRIPT = ROOT / "工程/我们没有翅膀R/语料/R版SCRIPT"
R_CASES = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114/otr-20261121/route/r01/route-scope.json")
SUPPLEMENT = HERE.parent / "正文对位/原场增量.jsonl"
GRAPH_HASH = "b8a66cab8f0949ab696add2057a00ee3bb306561004dccdb275107bbcaf9a413"
SUPPLEMENT_HASH = "85d5488f8fc732ad7752d98def3c1588e308031ed57916fe817139d58d45bdda"
R_CASES_HASH = "89a871f667f0748b4e135de84278494c6f03cbc206b7ae945ee0e3daf8906ef5"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def check(value, reason):
    if not value:
        raise ValueError(reason)


def verify_bytes(path, digest):
    raw = path.read_bytes()
    check(sha(raw) == digest, f"Changed input {path}")
    return raw


def query_source_tail(scene, edge, digest):
    from source_ir import decode, parse_container
    raw = verify_bytes(SCRIPT / scene, digest)
    source = parse_container(raw, scene)
    instructions = {item["codeoffset"]: item for item in decode(source)}
    h57, h1 = edge["name_write_offset"], edge["source_anchor"]["offset"]
    check(h1 == h57 + 96 and source["maps"][1].get(h57 + 4) == 57 and source["maps"][1].get(h1 + 4) == 1,
          f"Different original named exit {scene}")
    prefix = source["header"] + source["maps"][4][h57 - 4]
    name = raw[prefix:raw.index(b"\0", prefix)].decode("ascii")
    check(edge["to"] == "OT:" + name.casefold() + ".sob", f"Different original target {scene}")
    order = [item["op"] for pc, item in instructions.items() if h57 <= pc <= h1 + 24]
    check(order == [5, 12, 31, 13, 31, 40, 32, 8, 5, 12, 1], f"Additional original exit operation {scene}: {order}")
    check(source["maps"][0].get(h57 - 24) == 805 and source["maps"][0].get(h57 + 28) == 912, f"Original name/flag banks {scene}")
    check(instructions[h57 + 52]["operands"][0]["raw"] == 0 and instructions[h1 + 24]["op"] == 1, f"Original G912[0] or RET {scene}")
    return {"h57": h57, "h1": h1, "ret": h1 + 24,
            "staged_writes": [{"index": 912, "array_index": 0, "offset": h57 + 52, "value": 0}]}


def build():
    sys.path.insert(0, str(PROJECT / "编程组/原作语义"))
    graph = [json.loads(raw) for raw in verify_bytes(HERE / "连接证据.jsonl", GRAPH_HASH).splitlines()]
    scope = [json.loads(raw) for raw in verify_bytes(SUPPLEMENT, SUPPLEMENT_HASH).splitlines()]
    scene_sources = {row["node_id"]: row["source_sha256"] for row in map(json.loads, (HERE / "节点.jsonl").read_bytes().splitlines())}
    target_scenes = sorted({row["scene"] for row in scope if row["source"] == "OT" and row["scene"].startswith("s03c_")})
    check(len(target_scenes) == 21, "OT supplemental scene count differs")
    rows = []
    for scene in target_scenes:
        if scene == "s03c_02b.sob":
            check(any(edge["from"] == "OT:" + scene and "OTGuards" in edge["evidence"] for edge in graph), "Missing 02B guard")
            continue
        source = "OT:" + scene
        current = [edge for edge in graph if edge["from"] == source and edge["kind"] == "jump"]
        check(len(current) == 1, f"No single original H1 target {scene}")
        edge = current[0]
        terminal = query_source_tail(scene, edge, scene_sources[source])
        target = {"source": "OT", "scene": edge["to"].removeprefix("OT:")}
        origin = {"system": "original_evidence", "locator": (SCRIPT / scene).relative_to(ROOT).as_posix(),
                  "site": terminal["h1"], "coordinate": "SOB_CODE", "source_sha256": scene_sources[source],
                  "grade": "read_original_named_dispatch"}
        exit_data = {"id": edge["edge_id"], "kind": "jump", "origin": origin, "target": target,
                     "source_state": terminal, "reason": "该场实际正常正文及影音控制完成后，原 H57/H1+RET 的唯一具名后继"}
        if scene == "s03c_01d.sob":
            exit_data.pop("target")
            exit_data.update(kind="dispatch", resolver="otr.ai_01d_handoff_or_ot_continue",
                             candidates=[{"source": "OTR", "scene": "s03c_01d.tob"}, target],
                             args={"formal_crossing": {"origin_pc": 12480, "recipient_pc": 14494,
                                    "requires": ["同世代实际原 OT wait+12440 正常返回", "12464 的正常继续分支",
                                                 "R 流程已拥有正当 C2 前史与真实原选择状态", "父输入与画音确实完成移交"],
                                    "OT_request_if_rejected": target},
                                   "original_normal_tail": terminal, "original_normal_target": target})
        rows.append({"source": "OT", "scene": scene, "exit": exit_data})
    return rows


def r_return_controls():
    scope = json.loads(verify_bytes(R_CASES, R_CASES_HASH))
    native = scope["old_target_edge_link"]["rows"]
    continued = []
    for source, offset in (("s03c_01d1", 4307), ("s03c_01d2", 4121)):
        edge = next(row for row in native if row["scene"] == source and row["pc"] == offset)
        scene = source + ".tob"
        raw = verify_bytes(R_SCRIPT / scene, edge["source_sha256"])
        check(edge["target"] == "s03c_01e" and edge["target_body"] == 654 and edge["condition"] == "always",
              f"Original R shared return changed {scene}")
        check(b"S03C_01E" in raw[offset:offset + 48].upper(), f"Wrong R named record {scene}")
        target = {"source": "OT", "scene": "s03c_01e.sob"}
        continued.append({
            "source": "OTR", "scene": scene, "text_policy": "control_only", "exit": {
                "id": f"OTR:{scene}@TOB:{offset}:canon-OT:s03c_01e.sob", "kind": "dispatch",
                "resolver": "otr.ai_rejoin_ot_shared_after_native",
                "origin": {"system": "original_evidence", "locator": R_CASES.as_posix(), "site": offset,
                           "coordinate": "TOB", "source_sha256": edge["source_sha256"]},
                "candidates": [target],
                "args": {"first_observe_native_r_target": {"source": "OTR", "scene": "s03c_01e.tob", "offset": 654},
                         "canonical_body": target, "inherit_V766": True,
                         "requires": ["原分支正文等待已在同场完成", "具名原 R 装入有实际回执", "R 控制状态继续保留", "OT 共享正文接续已确认"]},
            }})
    return continued


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--verify", action="store_true")
    args = cli.parse_args()
    outputs = {"OT亚衣公共后继.jsonl": build(), "OTR亚衣两支回接.jsonl": r_return_controls()}
    for name, rows in outputs.items():
        data = "".join(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n" for row in rows).encode()
        path = HERE / name
        if args.verify:
            check(path.read_bytes() == data, f"Changed output {name}")
        else:
            path.write_bytes(data)
        print(name, len(rows), sha(data))


if __name__ == "__main__":
    main()
