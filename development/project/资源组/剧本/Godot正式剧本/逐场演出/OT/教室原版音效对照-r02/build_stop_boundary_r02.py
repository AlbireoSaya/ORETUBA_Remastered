#!/usr/bin/env python3
"""Build the r02 full-scene snapshot with confirmed SE one-shot stop commands."""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
from pathlib import Path
from typing import Any


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[7]
GAME = PROJECT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原"
R01 = HERE.parent / "教室原版音效对照-r01"
BASE_TIMELINE = R01 / "timeline.json"
MACHINE_PATH = GAME / "资源组/剧本/Godot正式剧本/逐场演出/OT/第一章-r03/机器/s01_02a.json"
EXPECTED_PAIRS = {
    13192: (12956, 5089),
    19296: (18904, 5102),
    21984: (21584, 5118),
    46208: (45724, 5292),
    52120: (51856, 5325),
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def compact_round(value: Any, digits: int = 6) -> Any:
    if isinstance(value, float):
        if not math.isfinite(value):
            return None
        return round(value, digits)
    if isinstance(value, dict):
        return {key: compact_round(item, digits) for key, item in value.items()}
    if isinstance(value, list):
        return [compact_round(item, digits) for item in value]
    return value


def stop_commands(base: dict[str, Any], machine: dict[str, Any]) -> list[dict[str, Any]]:
    if machine.get("source_sha256") != base["input"].get("scene_source_sha256"):
        raise ValueError("The r03 machine source SHA does not match the frozen r01 base.")
    timeline_by_pc = {row["coordinate"]["value"]: row for row in base["events"]}
    calls = sorted(machine.get("source_calls", []), key=lambda row: int(row.get("pc", -1)))
    pending: dict[int, dict[str, Any]] = {}
    resolved: list[dict[str, Any]] = []
    for call in calls:
        performance = call.get("performance") or {}
        operation = performance.get("operation")
        args = performance.get("args") or {}
        if operation == "se.one_shot_request":
            slot = int(args["slot_index"])
            pending[slot] = call
            continue
        if operation != "se.one_shot_stop":
            continue
        slot = int(args["slot_index"])
        request = pending.pop(slot, None)
        if request is None:
            raise ValueError(f"Stop PC {call.get('pc')} has no prior same-slot one-shot request.")
        request_args = (request.get("performance") or {}).get("args") or {}
        request_pc = int(request["pc"])
        stop_pc = int(call["pc"])
        use_ids = request.get("use_ids") or []
        if len(use_ids) != 1:
            raise ValueError(f"Expected one UseID at request PC {request_pc}, got {use_ids!r}.")
        use_id = int(use_ids[0])
        timeline_event = timeline_by_pc.get(request_pc)
        if timeline_event is None:
            raise ValueError(f"Request PC {request_pc} is absent from the frozen r01 timeline.")
        if timeline_event.get("use_id") != use_id:
            raise ValueError(f"UseID mismatch at request PC {request_pc}.")
        pair = EXPECTED_PAIRS.get(stop_pc)
        if pair != (request_pc, use_id):
            raise ValueError(f"Unexpected same-slot pair at stop PC {stop_pc}: {(request_pc, use_id)!r}.")
        resolved.append({
            "request_pc": request_pc,
            "use_id": use_id,
            "asset_key": timeline_event["key"],
            "asset_path": request_args.get("path"),
            "slot_index": slot,
            "request_call": request.get("function"),
            "stop_pc": stop_pc,
            "stop_return_pc": call.get("call_return_pc"),
            "stop_call": call.get("function"),
            "stop_previous_line": call.get("previous_line_by_address"),
            "stop_next_line": call.get("next_line_by_address"),
            "command_status": "confirmed_static_same_slot",
            "command_wallclock_time_s": None,
            "observed_audio_stop_time_s": None,
            "actual_stop_status": "not_localized_in_natural_recording",
            "review_note": "原机同槽 one_shot_stop 坐标明确；原录没有可与该 SOB 命令一一对应的精确墙钟边沿，源尾声也未提供唯一可判定的切断点。",
        })
    resolved.sort(key=lambda row: row["stop_pc"])
    if len(resolved) != len(EXPECTED_PAIRS):
        raise ValueError(f"Expected {len(EXPECTED_PAIRS)} same-slot stops, found {len(resolved)}.")
    if {row["stop_pc"] for row in resolved} != set(EXPECTED_PAIRS):
        raise ValueError("The full-scene same-slot stop set differs from the reviewed five-command set.")
    if pending:
        raise ValueError(f"Unstopped one-shot requests remain in the same-slot scan: {sorted(pending)}")
    return resolved


def make_timeline() -> dict[str, Any]:
    base = json.loads(BASE_TIMELINE.read_text(encoding="utf-8"))
    machine = json.loads(MACHINE_PATH.read_text(encoding="utf-8"))
    timeline = copy.deepcopy(base)
    commands = stop_commands(base, machine)
    by_pc = {event["coordinate"]["value"]: event for event in timeline["events"]}
    for command in commands:
        event = by_pc[command["request_pc"]]
        boundaries = event.setdefault("boundaries", {})
        boundaries.update({
            "explicit_stop_coordinate_pc": command["stop_pc"],
            "stop_slot_index": command["slot_index"],
            "stop_command_status": command["command_status"],
            "stop_command_wallclock_time_s": None,
            "observed_stop_time_s": None,
            "stop_status": command["actual_stop_status"],
            "stop_note": command["review_note"],
        })
        event["stop_command_evidence"] = command

    timeline["schema"] = "ot-s01-02a-original-se-timeline/2"
    timeline["revision"] = {
        "revision_id": "r02",
        "base_schema": base.get("schema"),
        "base_timeline_path": str(BASE_TIMELINE.relative_to(PROJECT)).replace("\\", "/"),
        "base_timeline_sha256": sha256_file(BASE_TIMELINE),
        "change": "Added all five confirmed slot-0 se.one_shot_stop command coordinates. Prior request counts, source onsets, overlaps and loop evidence are inherited unchanged from r01.",
        "commands": commands,
        "same_slot_request_count": 5,
        "same_slot_stop_count": 5,
        "actual_stop_times_localized": 0,
        "machine_source_path": str(MACHINE_PATH.relative_to(PROJECT)).replace("\\", "/"),
        "machine_source_sha256": sha256_file(MACHINE_PATH),
    }
    return compact_round(timeline)


def render_readme(data: dict[str, Any]) -> str:
    lines = [
        "# OT《序章～美空学院的人们～》S01_02A 教室段原版音效时间表 r02",
        "",
        "本版是整场可读快照：24 个 SE.LPK 请求、17 个原键及所有 r01 声起、循环和并行证据原样沿用；只补全本场五条同槽 `se.one_shot_stop` 命令坐标。r01 固定文件不变，机器对照见 `../教室原版音效对照-r01/README.md`。",
        "",
        "## 全场逐请求索引",
        "",
        "时间均为自然 r05 录像音频轨 ordinal 0 的秒数。‘源名义末尾’是 OGG 解码长度加声起，仅作媒体边界；不等于原录实际声止或 Stop 命令发生时间。",
        "",
        "| 原坐标 | UseID / 台词锚 | 原键 | 声起（秒） | 同槽 Stop 命令（SOB PC） | 源名义末尾（秒） | 实录声止 |",
        "|---:|---|---|---:|---:|---:|---|",
    ]
    for event in data["events"]:
        pc = event["coordinate"]["value"]
        uid = str(event["use_id"]) if event.get("use_id") is not None else "—"
        anchor = event.get("next_line") or "—"
        onset = event.get("acoustic_onset_s")
        onset_text = f"{onset:.6f}" if isinstance(onset, (int, float)) else "未定位"
        boundaries = event.get("boundaries") or {}
        cmd = boundaries.get("explicit_stop_coordinate_pc")
        cmd_text = f"{cmd}（slot {boundaries.get('stop_slot_index', 0)}）" if cmd else "未见本场同槽命令关联"
        nominal_end = boundaries.get("nominal_source_end_s")
        nominal_text = f"{nominal_end:.6f}" if isinstance(nominal_end, (int, float)) else "未计算"
        actual = "未定位" if cmd else "未记录同槽命令"
        lines.append(f"| {pc} | {uid} / {anchor} | {event['key'].rsplit('/',1)[-1]} | {onset_text} | {cmd_text} | {nominal_text} | {actual} |")
    lines += [
        "",
        "## 五条已核实的 slot 0 停止命令",
        "",
        "| 播放调用 PC / UseID | 原键 | 停止调用 PC | 机器稿前后台词锚 | 命令 | 精确原录声止 |",
        "|---:|---|---:|---|---|---|",
    ]
    for row in data["revision"]["commands"]:
        lines.append(
            f"| {row['request_pc']} / {row['use_id']} | {row['asset_key'].rsplit('/',1)[-1]} | "
            f"{row['stop_pc']} | {row['stop_previous_line']} → {row.get('stop_next_line') or '场尾'} | "
            "se.one_shot_stop(slot_index=0)，静态命令已确认 | 未定位 |"
        )
    lines += [
        "",
        "这五个命令在同一场的机器 `source_calls` 中是全部五个 `se.one_shot_stop`，且各自与最近的未停止 slot 0 `se.one_shot_request` 配对；播放调用、UseID、资源名和停止调用均交叉对应。r01 已有的 PC 13192 保留，其余四条为本次补齐：19296、21984、46208、52120。",
        "",
        "原录中的声音可以与 OGG 请求起点对齐，但没有可把上述 SOB PC 精确换算成墙钟秒的输入/运行标记。几个源文件的尾段又短且衰减，尾声匹配没有给出唯一硬切边沿。因此命令坐标已知，实际停止命令的录制时间和该命令是否截断了仍在发声的波形均保留未知；不将源名义末尾冒充实测 Stop。",
        "",
        "## 复算",
        "",
        "在项目根运行以下命令，生成本目录的完整 `timeline.json` 与本页：",
        "",
        "```powershell",
        "python 工程/我们没有翅膀——格雷塔迦露德与柳木原/资源组/剧本/Godot正式剧本/逐场演出/OT/教室原版音效对照-r02/build_stop_boundary_r02.py --write",
        "```",
        "",
        "脚本核对 r01 固定时间表与第一章-r03 同源机器稿的 SHA，并验证五个 request/stop 同槽配对。声起和声学自动搜索证据沿用 r01，不重复全段扫描。",
        "",
        "## 证据边界",
        "",
        "- 此版将现有 24/17 数据与 r02 停止命令并列，未更改任何 r01 时间、声起或并行证据。",
        "- 实录声止全部为未定位；SE809 食堂调用、SE809 后续调用、SE309、SE207 均不按源文件名义长度推定原引擎何时停声。",
        "- 所有请求的资源路径、原声匹配细节、SE049 循环和两组并行混音数值见 r01 的机读表和 README。",
    ]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Write the r02 full-scene timeline and README")
    args = parser.parse_args()
    result = make_timeline()
    if args.write:
        (HERE / "timeline.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (HERE / "README.md").write_text(render_readme(result), encoding="utf-8")
        print("wrote timeline.json and README.md")
    else:
        print(json.dumps({
            "requests": result["request_count"],
            "keys": result["distinct_key_count"],
            "stop_commands": result["revision"]["commands"],
        }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
