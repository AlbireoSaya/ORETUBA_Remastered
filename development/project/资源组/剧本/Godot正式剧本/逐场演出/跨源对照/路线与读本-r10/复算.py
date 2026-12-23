"""Build a minimal route-ledger successor fixing OTV's natural terminal edge."""
from __future__ import annotations
import argparse
import copy
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(parent for parent in HERE.parents if (parent / "Galgame.md").is_file())
CROSS = HERE.parent
R03 = CROSS / "路线与读本-r03"
FLOW = ROOT / "工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/流程图/连接证据.jsonl"
R03_LEDGER_SHA256 = "DD15C63B523771814980ADBDA527FCC75C64353D8B07DFD7BC713625D862C5E2"
R03_RECEIPT_SHA256 = "D5B0CDB36DF9FE7A0F6902AC96E892073ED0D47E874ADC999E487212B362CD24"
FLOW_SHA256 = "B8A66CAB8F0949AB696ADD2057A00EE3BB306561004DCCDB275107BBCAF9A413"
EXPECTED_EDGE_ID = "OTV:M09_02@PSV_BYTE:8244:terminal:return"
EXPECTED_OLD_EDGE_ID = "OTR:s03c_20a.tob@TOB:16588:jump:OTR:s03_23a.tob"


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest().upper()


def dump(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def build():
    r03_bytes = (R03 / "路线对账.json").read_bytes()
    receipt_bytes = (R03 / "固定回执.json").read_bytes()
    flow_bytes = FLOW.read_bytes()
    if sha(r03_bytes) != R03_LEDGER_SHA256:
        raise ValueError("Frozen r03 route ledger changed")
    if sha(receipt_bytes) != R03_RECEIPT_SHA256:
        raise ValueError("Frozen r03 receipt changed")
    if sha(flow_bytes) != FLOW_SHA256:
        raise ValueError("Frozen flow connection evidence changed")
    prior_receipt = json.loads(receipt_bytes)
    if prior_receipt.get("outputs_sha256", {}).get("路线对账.json", "").upper() != R03_LEDGER_SHA256:
        raise ValueError("r03 receipt does not bind the frozen route ledger")

    routes = json.loads(r03_bytes.decode("utf-8"))
    old_routes = copy.deepcopy(routes)
    old_end = routes["OTV"]["original_end"]
    if old_end.get("edge_id") != EXPECTED_OLD_EDGE_ID:
        raise ValueError("r03 OTV endpoint does not match the reported stale OTR edge")
    route = routes["OTV"].get("no_jump_route", [])
    if len(route) != 28 or route[-1] != "OTV:M09_02":
        raise ValueError("Frozen OTV NoJump route does not uniquely terminate at M09_02")

    graph = [json.loads(line) for line in flow_bytes.decode("utf-8").splitlines() if line.strip()]
    candidates = [row for row in graph
                  if row.get("from") == "OTV:M09_02"
                  and row.get("kind") == "terminal"
                  and row.get("to") is None
                  and row.get("task") == "Task490"]
    if len(candidates) != 1:
        raise ValueError(f"Expected one M09_02 Task490 terminal:return, got {len(candidates)}")
    terminal = candidates[0]
    if (terminal.get("edge_id") != EXPECTED_EDGE_ID
            or terminal.get("source_anchor") != {"coordinate": "PSV_BYTE", "offset": 8244}
            or terminal.get("condition") != {"path": "NoJump", "branch": "End"}
            or terminal.get("grade") != "source_static"):
        raise ValueError("Unique terminal row no longer matches the approved OTV source evidence")
    exact = [row for row in graph if row.get("edge_id") == EXPECTED_EDGE_ID]
    if len(exact) != 1 or exact[0] != terminal:
        raise ValueError("OTV endpoint edge_id is not unique in connection evidence")

    routes["OTV"]["original_end"] = terminal
    changed = []
    for source in old_routes:
        if source != "OTV":
            if old_routes[source] != routes[source]:
                changed.append(source)
            continue
        for key in old_routes[source]:
            if key != "original_end" and old_routes[source][key] != routes[source][key]:
                changed.append(f"OTV.{key}")
    if changed:
        raise AssertionError(f"Unexpected semantic changes outside OTV.original_end: {changed}")

    delta = {
        "schema": "five-source-route-ledger-delta/1",
        "version": "路线与读本-r10",
        "base": {"path": "../路线与读本-r03/路线对账.json", "sha256": R03_LEDGER_SHA256},
        "change_scope": ["OTV.original_end"],
        "reason": "r01 recomputation retained the OTV NoJump traversal edge in a loop variable later overwritten by OTR route construction; r03 inherited that stale OTR terminal as OTV.original_end.",
        "previous_value": old_end,
        "corrected_value": terminal,
        "evidence": {"path": "../../../流程图/连接证据.jsonl", "sha256": FLOW_SHA256,
                     "selector": {"edge_id": EXPECTED_EDGE_ID, "task": "Task490", "from": "OTV:M09_02", "kind": "terminal", "to": None}},
        "route_witness": {"path": "../路线与读本-r03/路线对账.json#OTV.no_jump_route", "length": len(route), "last_scene": route[-1]},
        "regression": {"only_changed_semantic_path": "OTV.original_end", "other_source_and_OTV_fields_equal": True},
    }
    entry_html = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><title>五源路线与读本 r10 · OTV 终点差量</title>
<body><main><h1>五源路线与读本 r10：OTV 原路线终点差量</h1>
<p>本入口将现行 OTV 路由机器账指向本版修正。r03 仍保留为冻结基线，其余来源和 OTV 字段保持原值。</p>
<ul><li><a href="路线对账.json">打开 r10 路由机器对账</a></li>
<li><a href="路线差量.json">查看机器差量与原证据</a></li>
<li><a href="路线核对-r03.md">打开原人类路线核对稿（r03 基线）</a></li>
<li><a href="接入差量.md">查看稳定入口切换差量</a></li></ul>
<p>原终点为 OTV:M09_02，Task490，PSV_BYTE 8244，NoJump End，terminal:return，目标为空。</p>
</main></body></html>
"""
    human = """# 五源路线核对稿 r03（r10 机器终点修正入口）

人类路线说明仍沿用冻结的 r03，不复制或重写整本读本。最新机器账见本目录的 [路线对账.json](路线对账.json)，它只修正 OTV 的原终点字段；完整机器差量见 [路线差量.json](路线差量.json)。

OTV NoJump 由 S01_14J2 接入，经 M01_01 到 M09_02。唯一结束证据是 `OTV:M09_02@PSV_BYTE:8244:terminal:return`（Task490，NoJump/End，`to: null`）；该原结束没有自然边跳到 OTA 或 NP。R03 中 `OTV.original_end` 错误复用了 OTR `s03c_20a → s03_23a` 跳转，已在 r10 纠正。各路线是否完整实录仍按独立片段与路线门记录，机器路由账不替代实录验收。
"""
    integration = """# 稳定入口切换差量

r03 与 r09 都保留原样。本目录提供新版机器账入口；把主索引/常用路线核对稿的「路由机器对账」目标改到本目录即可接入。

```diff
- 工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/跨源对照/路线与读本-r03/路线对账.json
+ 工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/跨源对照/路线与读本-r10/路线对账.json
```

绑定版本：r03 SHA-256 `DD15C63B523771814980ADBDA527FCC75C64353D8B07DFD7BC713625D862C5E2`；r10 哈希记录在 `固定回执.json`。若共用稳定入口由总控改接，只替换机器账目标，不改 r03/r09 冻结文件。
"""
    outputs = {
        "路线对账.json": dump(routes),
        "路线差量.json": dump(delta),
        "索引.html": entry_html.encode("utf-8"),
        "路线核对-r03.md": human.encode("utf-8"),
        "接入差量.md": integration.encode("utf-8"),
    }
    receipt = {
        "schema": "five-source-route-ledger-r10-receipt/1",
        "version": "路线与读本-r10",
        "inputs_sha256": {"r03_route_ledger.json": R03_LEDGER_SHA256,
                          "r03_receipt.json": R03_RECEIPT_SHA256,
                          "formal_connection_evidence.jsonl": FLOW_SHA256},
        "generator_sha256": sha(Path(__file__).read_bytes()),
        "outputs_sha256": {name: sha(raw) for name, raw in outputs.items()},
        "semantic_change_paths": ["OTV.original_end"],
        "approved_terminal_edge_id": EXPECTED_EDGE_ID,
    }
    outputs["固定回执.json"] = dump(receipt)
    return outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--generate", action="store_true")
    args = parser.parse_args()
    outputs = build()
    for name, raw in outputs.items():
        path = HERE / name
        if args.generate:
            path.write_bytes(raw)
        elif not path.is_file() or path.read_bytes() != raw:
            raise ValueError(f"Fixed r10 output differs: {path}")
        print(name, len(raw), sha(raw))

if __name__ == "__main__":
    main()

