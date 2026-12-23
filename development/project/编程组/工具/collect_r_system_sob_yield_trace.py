#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Collect the first three r_system_sob_vm_trace rings from a UTF-16 log.

Only lines carrying the [R][SOB-VM-TRACE] diagnostic prefix are parsed.  The
JSON output contains derived numeric fields only; no raw log line, script text,
dialogue, asset or credential is copied.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

PREFIX = "[R][SOB-VM-TRACE]"
ROW_MARK = PREFIX + "[ROW]"
BEGIN_RE = re.compile(re.escape(PREFIX) + r"\[BEGIN\]\s+yield=(\d+)\s+rows=(\d+)")
END_RE = re.compile(re.escape(PREFIX) + r"\[END\]\s+yield=(\d+)\s+rows=(\d+)")
FIELD_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)=(-?\d+)")

ROW_KEYS = (
    "seq", "fsteps", "beforepc", "op", "control", "afterpc",
    "beforesp", "aftersp", "dsp", "frames", "c20", "c24",
    "body", "rel", "afterrel", "exc",
)


def read_console(path: Path) -> str:
    data = path.read_bytes()
    if data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    for encoding in ("utf-16-le", "utf-8-sig", "cp932"):
        try:
            text = data.decode(encoding)
        except UnicodeDecodeError:
            continue
        if PREFIX in text:
            return text
    return data.decode("utf-16-le", errors="replace")


def parse_blocks(text: str) -> List[Dict[str, Any]]:
    blocks: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None
    order = 0
    for line in text.splitlines():
        begin = BEGIN_RE.search(line)
        if begin:
            if current is not None and current["rows"]:
                blocks.append(current)
            current = {
                "yield": int(begin.group(1)),
                "declared_rows": int(begin.group(2)),
                "rows": [],
                "closed": False,
                "order": order,
            }
            order += 1
            continue
        if current is not None and ROW_MARK in line:
            fields = {key: int(value) for key, value in FIELD_RE.findall(line)}
            if fields:
                current["rows"].append(fields)
            continue
        end = END_RE.search(line)
        if end and current is not None:
            current["closed"] = True
            current["end_yield"] = int(end.group(1))
            current["end_rows"] = int(end.group(2))
            blocks.append(current)
            current = None
    if current is not None and current["rows"]:
        blocks.append(current)
    return blocks


def select_rings(blocks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    selected: List[Dict[str, Any]] = []
    selected_ids = set()
    for wanted in (1, 2, 3):
        for block in blocks:
            if block["yield"] == wanted and id(block) not in selected_ids:
                selected.append(block)
                selected_ids.add(id(block))
                break
    if len(selected) < 3:
        for block in blocks:
            if id(block) not in selected_ids and len(selected) < 3:
                selected.append(block)
                selected_ids.add(id(block))
    selected.sort(key=lambda block: (block["yield"], block["order"]))
    return selected


def compact_row(row: Dict[str, int], index: int) -> Dict[str, int]:
    result = {"i": index}
    for key in ROW_KEYS:
        if key in row:
            result[key] = row[key]
    return result


def opcode_sort_key(item: Any) -> int:
    try:
        return int(item[0])
    except (TypeError, ValueError):
        return 10 ** 9


def row_dsp(row: Dict[str, int]) -> Optional[int]:
    before = row.get("beforesp")
    after = row.get("aftersp")
    if (
        isinstance(before, int)
        and before >= 0
        and isinstance(after, int)
        and after >= 0
    ):
        return after - before
    return None


def consecutive_pc_runs(rows: List[Dict[str, int]]) -> List[Dict[str, Any]]:
    usable = [
        row
        for row in rows
        if isinstance(row.get("beforepc"), int) and row["beforepc"] >= 0
    ]
    runs: List[Dict[str, Any]] = []
    if not usable:
        return runs
    start = 0
    for index in range(1, len(usable) + 1):
        if (
            index == len(usable)
            or usable[index].get("beforepc") != usable[start].get("beforepc")
        ):
            length = index - start
            if length >= 2:
                runs.append({
                    "pc": usable[start].get("beforepc"),
                    "start_seq": usable[start].get("seq"),
                    "length": length,
                })
            start = index
    return runs


def analyze_rows(rows: List[Dict[str, int]]) -> Dict[str, Any]:
    pc_counts = Counter(
        row["beforepc"]
        for row in rows
        if isinstance(row.get("beforepc"), int) and row["beforepc"] >= 0
    )
    opcode_counts = Counter(
        str(row["op"]) for row in rows if isinstance(row.get("op"), int)
    )
    control_counts = Counter(
        str(row["control"])
        for row in rows
        if isinstance(row.get("control"), int)
    )

    sp_start = next(
        (
            row["beforesp"]
            for row in rows
            if isinstance(row.get("beforesp"), int) and row["beforesp"] >= 0
        ),
        None,
    )
    sp_end = next(
        (
            row["aftersp"]
            for row in reversed(rows)
            if isinstance(row.get("aftersp"), int) and row["aftersp"] >= 0
        ),
        None,
    )
    sp_net = (
        sp_end - sp_start
        if isinstance(sp_start, int) and isinstance(sp_end, int)
        else None
    )

    dsp_values = [
        value
        for value in (row_dsp(row) for row in rows)
        if isinstance(value, int)
    ]
    sp_values: List[int] = []
    for row in rows:
        for key in ("beforesp", "aftersp"):
            value = row.get(key)
            if isinstance(value, int) and value >= 0:
                sp_values.append(value)

    dsp_by_op: Dict[int, Dict[str, int]] = {}
    for row in rows:
        op = row.get("op")
        dsp = row_dsp(row)
        if isinstance(op, int) and isinstance(dsp, int):
            record = dsp_by_op.setdefault(op, {"count": 0, "dsp_sum": 0})
            record["count"] += 1
            record["dsp_sum"] += dsp

    frame_values = sorted({
        row["frames"]
        for row in rows
        if isinstance(row.get("frames"), int) and row["frames"] >= 0
    })

    pc_runs = consecutive_pc_runs(rows)
    max_run = max((run["length"] for run in pc_runs), default=0)
    pc_top = pc_counts.most_common(8)

    calls: List[Dict[str, Any]] = []
    returns: List[Dict[str, Any]] = []
    allocs: List[Dict[str, Any]] = []
    frees: List[Dict[str, Any]] = []

    for index, row in enumerate(rows):
        op = row.get("op")
        base = {
            "i": index,
            "seq": row.get("seq"),
            "fsteps": row.get("fsteps"),
            "pc": row.get("beforepc"),
            "afterpc": row.get("afterpc"),
            "sp_before": row.get("beforesp"),
            "sp_after": row.get("aftersp"),
            "control": row.get("control"),
        }
        if op == 4:
            item = dict(base)
            pc = item.get("pc")
            item["return_address"] = (
                (pc + 8) & 0xFFFFFFFF
                if isinstance(pc, int) and pc >= 0
                else None
            )
            calls.append(item)
        elif op in (1, 2):
            item = dict(base)
            item["kind"] = "zero_return" if item.get("control") == 0 else "return"
            returns.append(item)
        elif op == 12:
            item = dict(base)
            before = item.get("sp_before")
            after = item.get("sp_after")
            item["amount"] = (
                before - after
                if isinstance(before, int)
                and before >= 0
                and isinstance(after, int)
                and after >= 0
                else None
            )
            allocs.append(item)
        elif op == 11:
            item = dict(base)
            before = item.get("sp_before")
            after = item.get("sp_after")
            item["amount"] = (
                after - before
                if isinstance(before, int)
                and before >= 0
                and isinstance(after, int)
                and after >= 0
                else None
            )
            frees.append(item)

    call_stack: List[Dict[str, Any]] = []
    call_pairs: List[Dict[str, Any]] = []
    call_mismatch: List[Dict[str, Any]] = []
    unmatched_returns: List[int] = []
    unmatched_calls_boundary: List[int] = []

    for returned in returns:
        if returned.get("kind") == "zero_return":
            unmatched_calls_boundary.extend(call["i"] for call in call_stack)
            call_stack.clear()
            continue
        if call_stack:
            call = call_stack.pop()
            matched = call.get("return_address") == returned.get("afterpc")
            pair = {
                "call_i": call["i"],
                "return_i": returned["i"],
                "return_address_match": bool(matched),
            }
            call_pairs.append(pair)
            if not matched:
                call_mismatch.append(pair)
        else:
            unmatched_returns.append(returned["i"])

    unmatched_calls = [call["i"] for call in call_stack]

    alloc_stack: List[Dict[str, Any]] = []
    alloc_pairs: List[Dict[str, Any]] = []
    alloc_mismatch: List[Dict[str, Any]] = []
    unmatched_frees: List[int] = []
    events = [(item["i"], "alloc", item) for item in allocs]
    events.extend((item["i"], "free", item) for item in frees)
    events.sort(key=lambda item: item[0])
    for _, kind, event in events:
        if kind == "alloc":
            alloc_stack.append(event)
        elif alloc_stack:
            alloc = alloc_stack.pop()
            matched = (
                alloc.get("amount") == event.get("amount")
                and alloc.get("sp_after") == event.get("sp_before")
                and alloc.get("sp_before") == event.get("sp_after")
            )
            pair = {
                "alloc_i": alloc["i"],
                "free_i": event["i"],
                "amount_match": bool(matched),
            }
            alloc_pairs.append(pair)
            if not matched:
                alloc_mismatch.append(pair)
        else:
            unmatched_frees.append(event["i"])

    unmatched_allocs = [alloc["i"] for alloc in alloc_stack]

    stack = {
        "calls": len(calls),
        "returns": sum(1 for item in returns if item["kind"] == "return"),
        "zero_returns": sum(1 for item in returns if item["kind"] == "zero_return"),
        "allocs": len(allocs),
        "frees": len(frees),
        "call_return_pairs": len(call_pairs),
        "call_return_mismatch": len(call_mismatch),
        "unmatched_calls": len(unmatched_calls) + len(unmatched_calls_boundary),
        "unmatched_calls_at_zero_boundary": len(unmatched_calls_boundary),
        "unmatched_returns": len(unmatched_returns),
        "alloc_free_pairs": len(alloc_pairs),
        "alloc_free_mismatch": len(alloc_mismatch),
        "unmatched_allocs": len(unmatched_allocs),
        "unmatched_frees": len(unmatched_frees),
        "alloc_amount": sum(
            item["amount"]
            for item in allocs
            if isinstance(item.get("amount"), int)
        ),
        "free_amount": sum(
            item["amount"]
            for item in frees
            if isinstance(item.get("amount"), int)
        ),
    }
    stack["alloc_free_net"] = stack["alloc_amount"] - stack["free_amount"]

    transitions = {
        "calls": calls,
        "returns": returns,
        "allocs": allocs,
        "frees": frees,
        "call_pairs": call_pairs,
        "call_mismatch": call_mismatch,
        "unmatched_call_i": unmatched_calls + unmatched_calls_boundary,
        "unmatched_return_i": unmatched_returns,
        "alloc_pairs": alloc_pairs,
        "alloc_mismatch": alloc_mismatch,
        "unmatched_alloc_i": unmatched_allocs,
        "unmatched_free_i": unmatched_frees,
    }

    return {
        "pc": {
            "unique": len(pc_counts),
            "top": [
                {"pc": pc, "count": count}
                for pc, count in pc_top
            ],
            "top_truncated": max(0, len(pc_counts) - len(pc_top)),
            "consecutive_runs": pc_runs,
            "max_consecutive_run": max_run,
        },
        "sp": {
            "start": sp_start,
            "end": sp_end,
            "net": sp_net,
            "dsp_sum": sum(dsp_values) if dsp_values else None,
            "min": min(sp_values) if sp_values else None,
            "max": max(sp_values) if sp_values else None,
            "by_op": [
                {
                    "op": op,
                    "count": record["count"],
                    "dsp_sum": record["dsp_sum"],
                }
                for op, record in sorted(dsp_by_op.items())
            ],
        },
        "opcode_counts": dict(sorted(opcode_counts.items(), key=opcode_sort_key)),
        "control_counts": dict(sorted(control_counts.items(), key=opcode_sort_key)),
        "frames": {
            "min": frame_values[0] if frame_values else None,
            "max": frame_values[-1] if frame_values else None,
            "values": frame_values,
        },
        "stack": stack,
        "transitions": transitions,
    }


def summarize_ring(block: Dict[str, Any]) -> Dict[str, Any]:
    rows = [compact_row(row, index) for index, row in enumerate(block["rows"])]
    result = {
        "yield": block["yield"],
        "closed": block["closed"],
        "declared_rows": block["declared_rows"],
        "row_count": len(rows),
        "first_seq": rows[0].get("seq") if rows else None,
        "last_seq": rows[-1].get("seq") if rows else None,
        "first_fsteps": rows[0].get("fsteps") if rows else None,
        "last_fsteps": rows[-1].get("fsteps") if rows else None,
        "rows": rows,
    }
    result.update(analyze_rows(rows))
    return result


def unique_rows(selected: List[Dict[str, Any]]) -> List[Dict[str, int]]:
    by_seq: Dict[int, Dict[str, int]] = {}
    fallback: List[Dict[str, int]] = []
    for block in selected:
        for index, raw in enumerate(block["rows"]):
            row = compact_row(raw, index)
            seq = row.get("seq")
            if isinstance(seq, int):
                if seq not in by_seq:
                    by_seq[seq] = row
            else:
                fallback.append(row)
    rows = [by_seq[seq] for seq in sorted(by_seq)]
    rows.extend(fallback)
    return rows


def build_yield_intervals(rows: List[Dict[str, int]]) -> List[Dict[str, Any]]:
    indices = [
        index for index, row in enumerate(rows) if row.get("control") == 1
    ]
    intervals: List[Dict[str, Any]] = []
    for start, end in zip(indices, indices[1:]):
        segment = rows[start + 1:end + 1]
        if not segment:
            continue
        analysis = analyze_rows(segment)
        start_sp = segment[0].get("beforesp")
        end_sp = segment[-1].get("aftersp")
        sp_net = (
            end_sp - start_sp
            if isinstance(start_sp, int)
            and start_sp >= 0
            and isinstance(end_sp, int)
            and end_sp >= 0
            else None
        )
        from_fsteps = rows[start].get("fsteps")
        to_fsteps = rows[end].get("fsteps")
        fsteps_delta = (
            to_fsteps - from_fsteps
            if isinstance(from_fsteps, int) and isinstance(to_fsteps, int)
            else None
        )
        intervals.append({
            "from_seq": rows[start].get("seq"),
            "to_seq": rows[end].get("seq"),
            "from_fsteps": from_fsteps,
            "to_fsteps": to_fsteps,
            "fsteps_delta": fsteps_delta,
            "steps": len(segment),
            "sp_start": start_sp,
            "sp_end": end_sp,
            "sp_net": sp_net,
            "opcode_counts": analysis["opcode_counts"],
            "sp_by_op": analysis["sp"]["by_op"],
            "pc": analysis["pc"],
            "stack": analysis["stack"],
            "transitions": analysis["transitions"],
        })
    return intervals


def aggregate(
    selected: List[Dict[str, Any]],
    ring_summaries: List[Dict[str, Any]],
) -> Dict[str, Any]:
    rows = unique_rows(selected)
    analysis = analyze_rows(rows)
    result: Dict[str, Any] = {
        "basis": "unique_seq_rows_overlap_removed",
        "rings": len(selected),
        "ring_rows": sum(ring["row_count"] for ring in ring_summaries),
        "unique_steps": len(rows),
        "seq_min": rows[0].get("seq") if rows else None,
        "seq_max": rows[-1].get("seq") if rows else None,
        "yield_rows": [],
        "yield_intervals": build_yield_intervals(rows),
        "per_ring_sp": [],
        "per_ring_opcode_counts": [],
    }
    result.update(analysis)

    for ring in ring_summaries:
        result["per_ring_sp"].append({
            "yield": ring["yield"],
            "start": ring["sp"]["start"],
            "end": ring["sp"]["end"],
            "net": ring["sp"]["net"],
        })
        result["per_ring_opcode_counts"].append({
            "yield": ring["yield"],
            "counts": ring["opcode_counts"],
        })
        yield_row = None
        for row in ring["rows"]:
            if row.get("control") == 1:
                yield_row = row
        if yield_row is not None:
            result["yield_rows"].append({
                "yield": ring["yield"],
                "i": yield_row.get("i"),
                "seq": yield_row.get("seq"),
                "fsteps": yield_row.get("fsteps"),
                "beforepc": yield_row.get("beforepc"),
                "op": yield_row.get("op"),
                "control": yield_row.get("control"),
                "afterpc": yield_row.get("afterpc"),
                "beforesp": yield_row.get("beforesp"),
                "aftersp": yield_row.get("aftersp"),
                "dsp": yield_row.get("dsp"),
                "frames": yield_row.get("frames"),
                "body": yield_row.get("body"),
                "rel": yield_row.get("rel"),
                "afterrel": yield_row.get("afterrel"),
            })
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Collect [R][SOB-VM-TRACE] rolling rings from a UTF-16 console log. "
            "Only the first three yield rings are selected."
        )
    )
    parser.add_argument("--console", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()

    if not args.console.is_file():
        parser.error(f"console log not found: {args.console}")

    text = read_console(args.console)
    blocks = parse_blocks(text)
    selected = select_rings(blocks)
    ring_summaries = [summarize_ring(block) for block in selected]
    result = {
        "collector": "collect_r_system_sob_yield_trace",
        "version": 1,
        "diagnostic_prefix": PREFIX,
        "source_console": str(args.console),
        "blocks_seen": len(blocks),
        "rings_selected": len(selected),
        "aggregate": aggregate(selected, ring_summaries),
        "rings": ring_summaries,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    total_rows = sum(ring["row_count"] for ring in ring_summaries)
    print(
        f"{PREFIX}[COLLECT] rings={len(selected)} "
        f"rows={total_rows} out={args.out}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
