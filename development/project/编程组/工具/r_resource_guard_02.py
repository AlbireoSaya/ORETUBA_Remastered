#!/usr/bin/env python3
"""thread148 R nearpoint resource-only policy evaluator (thin adaptation of thread202 -02).

This is a policy evaluator, not an executor:
  - one snapshot (caller-provided JSON, or --live one-shot counters);
  - returns the resource mode, recipe delta, timeouts, stop conditions, and the
    source/checkpoint legality gate.

It does not start TVP/game/GUI, does not monitor, and does not read command
lines, paths, environment, or credentials.

Usage:
  python resource_guard_02.py --snapshot snapshot.json --policy policy-early-pair-02.json
  python resource_guard_02.py --live --other-games 0 --policy policy-early-pair-02.json
"""
from __future__ import annotations

import argparse
import ctypes
import json
import time
from ctypes import wintypes
from pathlib import Path

MIB = 1024 * 1024


class PERFORMANCE_INFORMATION(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("CommitTotal", ctypes.c_size_t),
        ("CommitLimit", ctypes.c_size_t),
        ("CommitPeak", ctypes.c_size_t),
        ("PhysicalTotal", ctypes.c_size_t),
        ("PhysicalAvailable", ctypes.c_size_t),
        ("SystemCache", ctypes.c_size_t),
        ("KernelTotal", ctypes.c_size_t),
        ("KernelPaged", ctypes.c_size_t),
        ("KernelNonpaged", ctypes.c_size_t),
        ("PageSize", ctypes.c_size_t),
        ("HandleCount", wintypes.DWORD),
        ("ProcessCount", wintypes.DWORD),
        ("ThreadCount", wintypes.DWORD),
    ]


def _load_performance_info():
    try:
        psapi = ctypes.WinDLL("Psapi.dll", use_last_error=True)
        fn = psapi.GetPerformanceInfo
        fn.argtypes = [ctypes.POINTER(PERFORMANCE_INFORMATION), wintypes.DWORD]
        fn.restype = wintypes.BOOL
        return fn
    except (AttributeError, OSError):
        return None


_GET_PERFORMANCE_INFO = _load_performance_info()


def system_memory_mib() -> dict:
    """One system snapshot; {} if unavailable."""
    if _GET_PERFORMANCE_INFO is None:
        return {}
    try:
        info = PERFORMANCE_INFORMATION()
        info.cb = ctypes.sizeof(info)
        if not _GET_PERFORMANCE_INFO(ctypes.byref(info), info.cb):
            return {}
        return {
            "system_commit_used_mib": int(info.CommitTotal * info.PageSize // MIB),
            "system_commit_limit_mib": int(info.CommitLimit * info.PageSize // MIB),
            "system_cache_mib": int(info.SystemCache * info.PageSize // MIB),
            "system_kernel_paged_mib": int(info.KernelPaged * info.PageSize // MIB),
            "system_kernel_nonpaged_mib": int(info.KernelNonpaged * info.PageSize // MIB),
            "system_physical_total_mib": int(info.PhysicalTotal * info.PageSize // MIB),
            "system_physical_available_mib": int(info.PhysicalAvailable * info.PageSize // MIB),
            "system_process_count": int(info.ProcessCount),
        }
    except Exception:
        return {}


def commit_headroom(snapshot: dict):
    used = snapshot.get("commit_used_mib")
    limit = snapshot.get("commit_limit_mib")
    if used is None or limit is None:
        return None
    try:
        return int(limit) - int(used)
    except Exception:
        return None


def evaluate(snapshot: dict, policy: dict) -> dict:
    available = snapshot.get("available_mib")
    other = snapshot.get("other_game_count")
    headroom = commit_headroom(snapshot)
    reasons = []

    modes = policy["modes"]
    normal_gate = int(modes["normal"]["ram_gate_mib"])
    low_gate = int(modes["low_window"]["ram_gate_mib"])
    commit_gate = int(policy["commit"]["gate_headroom_mib"])
    other_max = int(policy["other_games_max"])

    mode = ""
    if available is not None:
        try:
            available = int(available)
        except Exception:
            available = None
    if available is None:
        reasons.append("available_mib missing; cannot evaluate a physical gate")
    elif available >= normal_gate:
        mode = "normal"
    elif available >= low_gate:
        mode = "low_window"
    else:
        reasons.append("available_mib=%d < low_window gate %d" % (available, low_gate))

    if other is None:
        reasons.append("other_game_count missing; cannot prove other_games_max")
    else:
        try:
            other = int(other)
        except Exception:
            other = None
        if other is None or other > other_max:
            reasons.append("other_game_count=%s > max %d" % (other, other_max))

    if headroom is None:
        reasons.append("commit_headroom missing; cannot satisfy %d MiB gate" % commit_gate)
    elif headroom < commit_gate:
        reasons.append("commit_headroom_mib=%d < gate %d" % (headroom, commit_gate))

    resource_ok = (
        bool(mode)
        and other is not None
        and other <= other_max
        and headroom is not None
        and headroom >= commit_gate
    )
    resource_decision = "allow" if resource_ok else "defer"

    candidate = policy.get("checkpoint_candidate", {}) or {}
    source_scope = str(policy.get("source_scope") or "resource_only")
    if source_scope == "resource_only" or not candidate:
        # Source/checkpoint legality is owned by the fixed capture/restore pair
        # and the RNP result, not by this resource evaluator.  Do not label the
        # old 6371 evidence as a permanent ban.
        source_decision = "not_evaluated"
        source_ok = None
        reasons.append("source/checkpoint legality is not evaluated by this resource policy")
        overall = "resource_allow" if resource_decision == "allow" else "defer_resource"
    else:
        source_ok = bool(candidate.get("source_ok")) and candidate.get("status") == "legal"
        if not source_ok:
            reasons.append(
                "checkpoint candidate %s/%s status=%s: %s"
                % (candidate.get("wait_offset"), candidate.get("resume_offset"),
                   candidate.get("status"), candidate.get("evidence"))
            )
            reasons.append(candidate.get("next_action", "select a legal checkpoint point"))
        source_decision = "allow" if source_ok else "defer"
        if resource_decision != "allow":
            overall = "defer_resource"
        elif not source_ok:
            overall = "defer_source"
        else:
            overall = "allow"

    selected = modes.get(mode, {}) if mode else {}
    recipe_delta = {
        "ram_gate_mib": selected.get("ram_gate_mib"),
        "ram_gate_one_other_mib": selected.get("ram_gate_one_other_mib"),
        "ram_floor_mib": selected.get("ram_floor_mib"),
        "ram_gate_commit_headroom_mib": commit_gate,
        "ram_floor_commit_headroom_mib": int(policy["commit"]["floor_headroom_mib"]),
        "stop_on_rnp_result": int(selected.get("stop_on_rnp_result", 0) or 0),
        "interval_s": 2.5,
        "resource_mode": mode,
    }

    return {
        "schema": "thread202.r-nearpoint-resource-decision/2",
        "evaluated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "overall": overall,
        "resource_decision": resource_decision,
        "source_decision": source_decision,
        "source_scope": source_scope,
        "mode": mode,
        "snapshot": snapshot,
        "commit_headroom_mib": headroom,
        "recipe_delta": recipe_delta,
        "timeouts": {
            "capture_s": selected.get("timeout_capture_s"),
            "restore_s": selected.get("timeout_restore_s"),
        },
        "audio_capture": bool(selected.get("audio_capture", False)),
        "stop_conditions": policy.get("stop_conditions", []),
        "checkpoint_candidate": candidate,
        "reasons": reasons,
        "action": (
            "resource allows; source/checkpoint legality is owned by a new fixed source pair; do not execute an old point"
            if overall == "resource_allow"
            else ("allow one bounded capture then one restore with the selected mode; apply the stop hunk; no auto-retry"
                  if overall == "allow"
                  else ("resource window allows, but the fixed-pair source gate is deferred; do not grant this point"
                        if overall == "defer_source"
                        else "defer; do not start a game"))
        ),
    }


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main() -> int:
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(description="thread202 R nearpoint resource/source policy evaluator")
    ap.add_argument("--policy", default=str(here / "r_early_pair_policy_02.json"))
    ap.add_argument("--snapshot", default="", help="JSON with available_mib/commit_used_mib/commit_limit_mib/other_game_count")
    ap.add_argument("--live", action="store_true", help="one-shot system counters; requires --other-games")
    ap.add_argument("--other-games", type=int, default=None)
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    policy = load_json(Path(args.policy))
    if args.snapshot:
        snapshot = load_json(Path(args.snapshot))
    elif args.live:
        sysmem = system_memory_mib()
        snapshot = {
            "captured_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "available_mib": sysmem.get("system_physical_available_mib"),
            "commit_used_mib": sysmem.get("system_commit_used_mib"),
            "commit_limit_mib": sysmem.get("system_commit_limit_mib"),
            "other_game_count": args.other_games,
            "source": "resource_guard_02 --live one-shot GetPerformanceInfo; not a peak",
        }
    else:
        snapshot = {
            "captured_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "available_mib": None,
            "commit_used_mib": None,
            "commit_limit_mib": None,
            "other_game_count": args.other_games,
            "source": "missing snapshot/live",
        }

    result = evaluate(snapshot, policy)
    text = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.out:
        out = Path(args.out).expanduser().resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8", newline="\n")
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
