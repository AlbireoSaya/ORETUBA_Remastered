#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Thin R M1 scene runner: legal scene entry -> natural source end/choice.

This is an adapter, not a second VM/renderer/scheduler.  It reuses the frozen
FCB0 silent-runner helpers for process identity, desktop creation, console
decoding, memory checks, window capture validation and process-scoped WASAPI
mute.  The only new logic is the M1 loop:

  * start the already assembled candidate from its product startup entry;
  * post normal left-clicks only when the recipe assigns input to this runner;
    recipes with an RNP-owned continuation never receive runner clicks;
  * continue past the historical 9203/op116 checkpoint instead of stopping
    there;
  * stop on the product session's own natural_eof / choice_pending / block
    markers, or on timeout/process exit;
  * write separate harness_pass and scene_complete fields.

The candidate and the recipe are inputs.  This runner never writes the formal
G tree and never auto-relaunches a consumed run label.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path

try:
    import psutil
except Exception:
    psutil = None

ROOT = Path(r"E:\ZCode Workspace\Galgame")
FCB0 = ROOT / "子代理工作区" / "ISSUE-20261011-02" / "dispatch-20261102-node3-current-production-intake" / "110-silent-caller" / "run_first_scene_silent-run29.py"
CAPTURE_SCRIPT = ROOT / "工具" / "game-window-capture" / "capture_owned_window.ps1"
OWNED_WINDOW_CAPTURE_TOOL = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "工具" / "capture_owned_game_window.py"
AUDIO_TOOL = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "工具" / "capture_ot_process_audio.py"
AUDIO_SESSION_PROBE = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "工具" / "probe_owned_audio_session.py"
DEFAULT_RECIPE = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "原作忠实层" / "R" / "r_m1_scene_recipe.json"

WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_CHAR = 0x0102
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
VK_RETURN = 0x0D
VK_SPACE = 0x20
MK_LBUTTON = 0x0001
WAIT_TIMEOUT = 0x00000102
WAIT_OBJECT_0 = 0x00000000
CREATE_UNICODE_ENVIRONMENT = 0x00000400
CREATE_NO_WINDOW = 0x08000000
STARTF_USESHOWWINDOW = 0x00000001
SW_HIDE = 0
SW_SHOW = 5
SW_SHOWNOACTIVATE = 4
SW_RESTORE = 9
HWND_TOP = 0
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_SHOWWINDOW = 0x0040
DESKTOP_ACCESS = 0x0001 | 0x0002 | 0x0004 | 0x0080
DESKTOP_ENUMERATE = 0x0040
PW_RENDERFULLCONTENT = 0x00000002
DIB_RGB_COLORS = 0
SRCCOPY = 0x00CC0020
R3_CAPTURE_SETTLEMENT_GRACE_SECONDS = 25.0


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def game_memory_mib(pid: int) -> dict:
    """Owned game RSS/commit at the existing sample point; empty if unavailable."""
    if psutil is None:
        return {}
    try:
        mi = psutil.Process(pid).memory_info()
    except Exception:
        return {}
    commit = getattr(mi, "private", None)
    if commit is None:
        commit = getattr(mi, "pagefile", None)
    out = {"game_rss_mib": int(mi.rss // (1024 * 1024))}
    if commit is not None:
        out["game_commit_mib"] = int(commit // (1024 * 1024))
    return out


class _PERFORMANCE_INFORMATION(ctypes.Structure):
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


try:
    _psapi = ctypes.WinDLL("Psapi.dll", use_last_error=True)
    _get_performance_info = _psapi.GetPerformanceInfo
    _get_performance_info.argtypes = [ctypes.POINTER(_PERFORMANCE_INFORMATION), wintypes.DWORD]
    _get_performance_info.restype = wintypes.BOOL
except (AttributeError, OSError):
    _psapi = None
    _get_performance_info = None


def system_memory_mib() -> dict:
    """One system commit snapshot; empty if unavailable.  Read-only."""
    if _get_performance_info is None:
        return {}
    try:
        info = _PERFORMANCE_INFORMATION()
        info.cb = ctypes.sizeof(info)
        if not _get_performance_info(ctypes.byref(info), info.cb):
            return {}
        denom = 1024 * 1024
        return {
            "system_commit_used_mib": int(info.CommitTotal * info.PageSize // denom),
            "system_commit_limit_mib": int(info.CommitLimit * info.PageSize // denom),
            "system_cache_mib": int(info.SystemCache * info.PageSize // denom),
            "system_kernel_paged_mib": int(info.KernelPaged * info.PageSize // denom),
            "system_kernel_nonpaged_mib": int(info.KernelNonpaged * info.PageSize // denom),
            "system_physical_total_mib": int(info.PhysicalTotal * info.PageSize // denom),
            "system_physical_available_mib": int(info.PhysicalAvailable * info.PageSize // denom),
            "system_process_count": int(info.ProcessCount),
        }
    except Exception:
        return {}


def memory_guard_decision(free_mib: int, commit_headroom_mib: int | None,
                          ram_floor_mib: int, ram_emergency_floor_mib: int,
                          commit_floor_mib: int, below_floor_consecutive: int,
                          floor_confirm_samples: int) -> str:
    """Use emergency limits immediately and require sustained crossing of the normal RAM floor."""
    if ram_emergency_floor_mib > 0 and free_mib < ram_emergency_floor_mib:
        return "memory_emergency_floor"
    if commit_floor_mib > 0 and (
            commit_headroom_mib is None or commit_headroom_mib < commit_floor_mib):
        return "commit_headroom_below_guard"
    if free_mib < ram_floor_mib and below_floor_consecutive >= max(1, floor_confirm_samples):
        return "memory_below_guard_sustained"
    return ""


def load_fcb0():
    spec = importlib.util.spec_from_file_location("fcb0_m1_reuse", str(FCB0))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify_candidate(recipe: dict) -> dict:
    game = Path(recipe["game"])
    runtime = Path(recipe["runtime_exe"])
    checks = {}
    ok = 1
    for name, want in sorted((recipe.get("expected_files") or {}).items()):
        p = game / name
        if not p.is_file():
            checks[name] = {"ok": 0, "error": "missing"}
            ok = 0
            continue
        got = sha(p)
        good = 1 if got.casefold() == str(want).casefold() else 0
        checks[name] = {"ok": good, "sha256": got, "expected": str(want).casefold()}
        if not good:
            ok = 0
    for pin in recipe.get("external_expected_files") or []:
        if not isinstance(pin, dict):
            checks["external_expected_files"] = {"ok": 0, "error": "invalid pin entry"}
            ok = 0
            continue
        name = str(pin.get("name") or "external_input")
        raw_path = pin.get("path")
        want = str(pin.get("sha256") or "").casefold()
        if not raw_path or len(want) != 64:
            checks["external:" + name] = {"ok": 0, "error": "path or sha256 missing"}
            ok = 0
            continue
        p = Path(str(raw_path)).expanduser()
        if not p.is_file():
            checks["external:" + name] = {"ok": 0, "error": "missing", "path": str(p)}
            ok = 0
            continue
        got = sha(p)
        good = 1 if got.casefold() == want else 0
        checks["external:" + name] = {"ok": good, "sha256": got, "expected": want, "path": str(p)}
        if not good:
            ok = 0
    if not runtime.is_file():
        checks["runtime_exe"] = {"ok": 0, "error": "missing"}
        ok = 0
    else:
        checks["runtime_exe"] = {"ok": 1, "sha256": sha(runtime), "path": str(runtime)}
    for name in ("startup.tjs", "k09_boot.tjs", "product_initial_state.tjs", "product_services.tjs"):
        p = game / name
        checks[name] = {"ok": 1 if p.is_file() else 0, "sha256": sha(p) if p.is_file() else ""}
        if not p.is_file():
            ok = 0
    return {"ok": ok, "files": checks}


def scan_console(text: str) -> dict:
    lines = text.splitlines()
    status_re = re.compile(
        r"\[K09\]\[STATUS\] terminal=([^\s]+) code=([^\s]*) offset=(-?\d+) "
        r"harness=(-?\d+) scene_complete=(-?\d+) av_human=(-?\d+)")
    consumption_re = re.compile(
        r"\[K09\]\[INITIAL_STATE_CONSUMPTION\] "
        r"source_payload_consumed=(-?\d+) consumer_initial_state_complete=(-?\d+) "
        r"scope=([^\s]+) mapping_readback_verified=(-?\d+) mapping_readback_bytes=(-?\d+) "
        r"source_reads=(-?\d+) source_unique_bytes=(-?\d+) source_known_reads=(-?\d+) source_known_unique_bytes=(-?\d+) unknown_reads=(-?\d+) "
        r"legal=(-?\d+) legal_reason=([^\s]+) consumption_allowed=(-?\d+) "
        r"consumption_reason=([^\s]+) terminal=([^\s]+) source_offset=(-?\d+)")
    last_terminal = ""
    last_offset = -1
    scene_complete = 0
    initial_state_consumption = None
    non_dialog_wait_offset = None
    rnp_restore_continue = 0
    statuses = []
    for line in lines:
        if re.search(r"\[RNP\]\[RESTORE_CONTINUE\]\s+ok=1\b", line):
            rnp_restore_continue = 1
        wait_input_none = re.search(
            r"\[RNP\]\[CONTINUE_WAIT\]\s+offset=(-?\d+)\b.*\binput=none\b", line)
        if wait_input_none:
            non_dialog_wait_offset = int(wait_input_none.group(1))
        elif re.search(r"\[RNP\]\[CONTINUE_INPUT\]", line):
            non_dialog_wait_offset = None
        m = status_re.search(line)
        if m:
            item = {
                "terminal": m.group(1),
                "code": m.group(2),
                "offset": int(m.group(3)),
                "harness": int(m.group(4)),
                "scene_complete": int(m.group(5)),
                "av_human": int(m.group(6)),
            }
            statuses.append(item)
            last_terminal = item["terminal"]
            last_offset = item["offset"]
            scene_complete = item["scene_complete"]
        cm = consumption_re.search(line)
        if cm:
            initial_state_consumption = {
                "source_payload_consumed": int(cm.group(1)),
                "consumer_initial_state_complete": int(cm.group(2)),
                "scope": cm.group(3),
                "mapping_readback_verified": int(cm.group(4)),
                "mapping_readback_bytes": int(cm.group(5)),
                "source_reads": int(cm.group(6)),
                "source_unique_bytes": int(cm.group(7)),
                "source_known_reads": int(cm.group(8)),
                "source_known_unique_bytes": int(cm.group(9)),
                "unknown_reads": int(cm.group(10)),
                "legal_initial_state": int(cm.group(11)),
                "legal_gate_reason": cm.group(12),
                "consumption_allowed": int(cm.group(13)),
                "consumption_gate_reason": cm.group(14),
                "terminal": cm.group(15),
                "source_offset": int(cm.group(16)),
            }

    def count(pattern: str) -> int:
        return sum(1 for line in lines if re.search(pattern, line))

    natural_scene = count(r"\[K09\]\[SCENE\] natural_eof")
    choice_scene = count(r"\[K09\]\[SCENE\] choice_pending")
    block_lines = [line for line in lines if re.search(r"\[K09\]\[(?:COMPOSE|SESSION)?\[?BLOCK\]?|\[K09\]\[BLOCK\]", line)]
    block_lines = [line for line in block_lines if "[K09][BLOCK]" in line or "[K09][COMPOSE][BLOCK]" in line or "[K09][SESSION][BLOCK]" in line]
    switch = [line for line in lines if "[K09][CROSS_SOURCE][SWITCH]" in line]
    target_lines = [line for line in lines if re.search(r"(?:rel|offset|source_offset)=9203\b", line)]
    natural = natural_scene > 0 or last_terminal == "natural_eof"
    choice = choice_scene > 0 or last_terminal == "choice"
    blocked = bool(block_lines) or last_terminal == "blocked"
    stopped = last_terminal == "stopped"
    return {
        "lines": len(lines),
        "statuses": statuses[-40:],
        "last_terminal": last_terminal,
        "last_offset": last_offset,
        "scene_complete_flag": scene_complete,
        "initial_state_consumption": initial_state_consumption,
        "natural_eof": 1 if natural else 0,
        "choice_pending": 1 if choice else 0,
        "blocked": 1 if blocked else 0,
        "stopped": 1 if stopped else 0,
        "block_lines": block_lines[-8:],
        "cross_source_switch_lines": switch[-8:],
        "target_9203_lines": target_lines[-8:],
        "target_9203_seen": 1 if target_lines or switch else 0,
        "non_dialog_wait_offset": non_dialog_wait_offset,
        "rnp_restore_continue": rnp_restore_continue,
        "text_events": count(r"\[RTF\]\[TEXT\]|\[K09\]\[TEXT_IDENTITY\]"),
        "voice_events": count(r"\[AUDIO\] voice"),
        "bgm_events": count(r"\[AUDIO\] bgm|\[AUDIO\] BGM"),
        "se_events": count(r"\[AUDIO\] se|\[AUDIO\] SE"),
        "input_orig_exception": count(r"\[H09\]\[INPUT\]\[ORIG-EXCEPTION\]"),
        "bucket4_event_source_missing": count(r"H09_BUCKET4_EVENT_SOURCE_MISSING"),
        "se051_missing": count(r"SE/SE051\.OGG|SE051\.OGG"),
        "source_sha_mismatch": count(r"SOURCE_SHA_MISMATCH"),
        "unknown_initial_memory": count(r"UNKNOWN_INITIAL_MEMORY"),
        "blocked_handler_unproven": count(r"BLOCKED_HANDLER_ACTION_UNPROVEN"),
        "record_dispatch_exception": count(r"RECORD_DISPATCH_EXCEPTION"),
        "audio_fail": count(r"\[AUDIO\].*failed=1|\[AUDIO\].*failed:1|AUDIO_SE_FAILED"),
        "exception_lines": count(r"==== An exception occured|EXCEPTION"),
        "rnp_capture_ok": 1 if re.search(r"\[RNP\]\[CAPTURE\] ok=1", text) else 0,
        "rnp_capture_fail": 1 if re.search(r"\[RNP\]\[CAPTURE_FAIL\]", text) else 0,
        "rnp_restore_ok": 1 if re.search(r"\[RNP\]\[RESTORE\] ok=1", text) else 0,
        "rnp_restore_fail": 1 if re.search(r"\[RNP\]\[RESTORE_FAIL\]", text) else 0,
        "rnp_r3_restore_present": 1 if re.search(r"\[RNP\]\[R3_RESTORE\]\s+present=1\b", text) else 0,
    }


def rnp_stop_reason(scan: dict) -> str:
    """First RNP result wins; empty means no RNP result in this scan."""
    if scan.get("rnp_capture_ok"):
        return "checkpoint_written"
    if scan.get("rnp_capture_fail"):
        return "checkpoint_capture_failed"
    if scan.get("rnp_restore_ok"):
        return "restore_resumed"
    if scan.get("rnp_restore_fail"):
        return "restore_failed"
    return ""


def main() -> int:
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--recipe", default=str(DEFAULT_RECIPE))
    ap.add_argument("--run", required=True, help="fresh run label, e.g. run148-01")
    ap.add_argument("--timeout", type=int, default=0, help="override recipe timeout seconds")
    ap.add_argument("--interval", type=float, default=0.0, help="override recipe click interval")
    ap.add_argument("--desktop", choices=("default", "private"), default="default")
    ap.add_argument("--check", action="store_true", help="static preflight only; never start TVP")
    ap.add_argument("--no-mute", action="store_true", help="do not mute the owned process session")
    ap.add_argument("--audio-capture", action="store_true",
                    help="capture actual process audio when the first [AUDIO] voice appears; implies --no-mute")
    ap.add_argument("--audio-after-restore", action="store_true",
                    help="with --audio-capture, wait for this run's successful [RNP][R3_RESTORE] marker before capturing")
    ap.add_argument("--audio-duration", type=float, default=3.0, help="audio capture seconds (192 cap 30)")
    ap.add_argument("--require-clean-machine", action="store_true",
                    help="refuse to start when another tvpwin32.exe is already running")
    ap.add_argument("--hold-on-block", type=float, default=0.0,
                    help="bounded seconds to keep the owned window visible after a real block; default 0=disabled")
    ap.add_argument("--hold-release-file", default="",
                    help="optional file whose appearance ends the bounded hold early")
    ap.add_argument("--capture-root", default="", help="override capture evidence root")
    args = ap.parse_args()
    if args.audio_capture:
        args.no_mute = True
    if args.audio_after_restore and not args.audio_capture:
        ap.error("--audio-after-restore requires --audio-capture")
    if args.hold_on_block < 0:
        ap.error("--hold-on-block must be >= 0")

    recipe_path = Path(args.recipe).expanduser().resolve()
    recipe = read_json(recipe_path)
    game = Path(recipe["game"]).expanduser().resolve()
    runtime_exe = Path(recipe["runtime_exe"]).expanduser().resolve()
    startup = Path(recipe["startup"]).expanduser().resolve()
    candidate_root = Path(recipe["candidate_root"]).expanduser().resolve()
    timeout = int(args.timeout or recipe.get("timeout_s", 900))
    hold_on_block = max(0.0, float(args.hold_on_block or recipe.get("hold_on_block_seconds", 0) or 0))
    hold_release_file = (Path(args.hold_release_file).expanduser().resolve()
                         if args.hold_release_file else None)
    interval = float(args.interval or recipe.get("interval_s", 2.5))
    ram_gate = int(recipe.get("ram_gate_mib", 2560))
    ram_gate_one = int(recipe.get("ram_gate_one_other_mib", 3072))
    ram_floor = int(recipe.get("ram_floor_mib", 1536))
    ram_floor_confirm_samples = max(1, int(recipe.get("ram_floor_confirm_samples", 1) or 1))
    ram_emergency_floor = max(0, int(recipe.get("ram_emergency_floor_mib", 0) or 0))
    stop_on_rnp = int(recipe.get("stop_on_rnp_result", 0) or 0)
    capture_r3_restore_window = int(recipe.get("capture_r3_restore_window", 0) or 0)
    commit_gate = int(recipe.get("ram_gate_commit_headroom_mib", 0) or 0)
    commit_floor = int(recipe.get("ram_floor_commit_headroom_mib", 0) or 0)
    restore_phase_timeout = max(0, int(recipe.get("restore_phase_timeout_s", 0) or 0))
    post_continue_observation = max(0, int(recipe.get("post_continue_observation_s", 0) or 0))
    checkpoint_settlement_s = max(
        0, int((recipe.get("phase_budget") or {}).get("capture_settlement_s", 0) or 0))
    resource_mode = str(recipe.get("resource_mode", "") or "")
    capture_root = Path(args.capture_root or recipe.get("capture", {}).get("evidence_root", str(ROOT / "临时" / "r-m1-capture"))).expanduser().resolve()
    capture_cfg = recipe.get("capture", {})
    window_capture_mode = str(capture_cfg.get("window_capture_mode", "legacy"))
    if window_capture_mode not in ("legacy", "external_wgc_one_shot"):
        raise SystemExit("unsupported window_capture_mode: %s" % window_capture_mode)
    capture_ids = {}
    for stage in ("startup", "body", "scene", "checkpoint", "final"):
        raw = str(capture_cfg.get(stage + "_run_id", "") or "")
        if raw:
            raw = raw.replace("run148-01", args.run)
        if not raw:
            raw = "r-m1-%s-%s" % (args.run, stage)
        capture_ids[stage] = raw

    run_root = Path(recipe["run_root"]).expanduser().resolve()
    if args.check:
        # A static preflight belongs to its own evidence path and must not
        # consume the real run label. The same label can then be used for the
        # authorized launch without deleting or moving this evidence.
        check_stamp = str(time.time_ns())
        run_dir = run_root / ".preflight" / (args.run + "-" + check_stamp)
    else:
        run_dir = run_root / args.run
    logs = run_dir / "logs"
    evidence = run_dir / "evidence"
    if not args.check and run_dir.exists():
        print(json.dumps({"ok": False, "state": "run_label_consumed", "run": args.run, "path": str(run_dir)}, ensure_ascii=False))
        return 2
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", args.run):
        print(json.dumps({"ok": False, "state": "invalid_run_label"}, ensure_ascii=False))
        return 2

    checks = verify_candidate(recipe)
    fcb0 = load_fcb0()
    memory = fcb0.mem_status()
    procs = fcb0.tvp_processes()
    clean_required = 1 if args.require_clean_machine else 0
    gate = ram_gate if len(procs) == 0 else (ram_gate_one if len(procs) == 1 else 0)
    if clean_required and len(procs) > 0:
        gate = 0
    helper_path = fcb0.HELPER
    sysmem = system_memory_mib() if (commit_gate or commit_floor) else {}
    commit_headroom = (
        sysmem.get("system_commit_limit_mib", 0) - sysmem.get("system_commit_used_mib", 0)
        if sysmem else None
    )
    nearpoint_cfg = recipe.get("nearpoint") or {}
    continuation_chain = str(nearpoint_cfg.get("continue_chain", "") or "").strip()
    rnp_owns_inputs = int(recipe.get("rnp_continuation_owns_inputs", 0) or 0)
    input_metadata = recipe.get("input_contract") or {}
    input_contract_ok = 1 if (
        (not continuation_chain or rnp_owns_inputs == 1)
        and (not input_metadata or int(input_metadata.get("rnp_continuation_owns_inputs", -1)) == rnp_owns_inputs)
        and (not input_metadata or int(input_metadata.get("runner_owned_hwnd_postmessage", -1)) == 0)
        and (not input_metadata or int(input_metadata.get("global_sendinput", -1)) == 0)
    ) else 0
    preflight = {
        "schema": "r-m1-scene-preflight/1",
        "run": args.run,
        "recipe": str(recipe_path),
        "recipe_sha256": sha(recipe_path),
        "candidate_root": str(candidate_root),
        "game": str(game),
        "runtime_exe": str(runtime_exe),
        "startup": str(startup),
        "candidate_checks": checks,
        "memory": memory,
        "ram_gate_mib": gate,
        "ram_floor_mib": ram_floor,
        "ram_floor_confirm_samples": ram_floor_confirm_samples,
        "ram_emergency_floor_mib": ram_emergency_floor,
        "stop_on_rnp_result": stop_on_rnp,
        "input_contract": {
            "continuation_chain": continuation_chain,
            "rnp_continuation_owns_inputs": rnp_owns_inputs,
            "runner_owned_hwnd_postmessage": 0 if rnp_owns_inputs == 1 else 1,
            "global_sendinput": 0,
            "contract_ok": input_contract_ok,
        },
        "resource_mode": resource_mode,
        "system_memory": sysmem,
        "commit_headroom_mib": commit_headroom,
        "ram_gate_commit_headroom_mib": commit_gate,
        "ram_floor_commit_headroom_mib": commit_floor,
        "tvp_processes": procs,
        "other_game_count": len(procs),
        "require_clean_machine": clean_required,
        "helper": {"path": str(helper_path), "sha256": sha(helper_path) if helper_path.is_file() else ""},
        "capture_script": {"path": str(CAPTURE_SCRIPT), "sha256": sha(CAPTURE_SCRIPT) if CAPTURE_SCRIPT.is_file() else ""},
        "timeout_s": timeout,
        "restore_phase_timeout_s": restore_phase_timeout,
        "post_continue_observation_s": post_continue_observation,
        "interval_s": interval,
        "desktop": args.desktop,
        "one_shot": True,
        "no_more_auto_launch": True,
        "runtime_test": "not_run",
    }
    commit_gate_ok = 1 if (
        commit_gate <= 0 or (commit_headroom is not None and commit_headroom >= commit_gate)
    ) else 0
    preflight["commit_gate_ok"] = commit_gate_ok
    preflight["ok"] = 1 if (checks["ok"] == 1 and gate and memory["free_mib"] >= gate and len(procs) < 2 and CAPTURE_SCRIPT.is_file() and commit_gate_ok and input_contract_ok) else 0
    if args.check:
        out = evidence / "preflight.json"
        write_json(out, preflight)
        print(json.dumps({"ok": preflight["ok"], "preflight": str(out), "checks_ok": checks["ok"], "free_mib": memory["free_mib"], "gate_mib": gate, "other_game_count": len(procs)}, ensure_ascii=False))
        return 0 if preflight["ok"] == 1 else 3
    if checks["ok"] != 1:
        print(json.dumps({"ok": False, "state": "candidate_hash_mismatch", "checks": checks}, ensure_ascii=False))
        return 3
    if args.require_clean_machine and len(procs) > 0:
        print(json.dumps({"ok": False, "state": "blocked_preflight", "reason": "other_game_present", "tvp_processes": procs}, ensure_ascii=False))
        return 3
    if len(procs) >= 2 or not gate:
        print(json.dumps({"ok": False, "state": "blocked_preflight", "reason": "two_or_more_other_games", "tvp_processes": procs}, ensure_ascii=False))
        return 3
    if memory["free_mib"] < gate:
        print(json.dumps({"ok": False, "state": "blocked_preflight", "reason": "ram_below_gate", "free_mib": memory["free_mib"], "gate_mib": gate}, ensure_ascii=False))
        return 3
    if commit_gate_ok != 1:
        print(json.dumps({"ok": False, "state": "blocked_preflight", "reason": "commit_headroom_below_gate", "commit_headroom_mib": commit_headroom, "gate_mib": commit_gate}, ensure_ascii=False))
        return 3
    if input_contract_ok != 1:
        print(json.dumps({"ok": False, "state": "blocked_preflight", "reason": "continuation_input_contract_missing_or_conflicting", "input_contract": preflight["input_contract"]}, ensure_ascii=False))
        return 3

    logs.mkdir(parents=True, exist_ok=True)
    evidence.mkdir(parents=True, exist_ok=True)
    write_json(evidence / "preflight.json", preflight)

    helper = fcb0.load_helper()
    kernel32, user32 = helper._win_dlls()
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    _BOOL = ctypes.c_int
    _DWORD = ctypes.c_uint32
    _HANDLE = ctypes.c_void_p
    _LPWSTR = ctypes.c_wchar_p

    class STARTUPINFOW(ctypes.Structure):
        _fields_ = [
            ("cb", _DWORD), ("lpReserved", _LPWSTR), ("lpDesktop", _LPWSTR),
            ("lpTitle", _LPWSTR), ("dwX", _DWORD), ("dwY", _DWORD),
            ("dwXSize", _DWORD), ("dwYSize", _DWORD), ("dwXCountChars", _DWORD),
            ("dwYCountChars", _DWORD), ("dwFillAttribute", _DWORD), ("dwFlags", _DWORD),
            ("wShowWindow", ctypes.c_uint16), ("cbReserved2", ctypes.c_uint16),
            ("lpReserved2", ctypes.POINTER(ctypes.c_ubyte)),
            ("hStdInput", _HANDLE), ("hStdOutput", _HANDLE), ("hStdError", _HANDLE),
        ]

    class PROCESS_INFORMATION(ctypes.Structure):
        _fields_ = [("hProcess", _HANDLE), ("hThread", _HANDLE),
                    ("dwProcessId", _DWORD), ("dwThreadId", _DWORD)]

    EnumProc = ctypes.WINFUNCTYPE(_BOOL, _HANDLE, _HANDLE)
    user32.EnumDesktopWindows.argtypes = [_HANDLE, EnumProc, _HANDLE]
    user32.EnumDesktopWindows.restype = _BOOL
    user32.OpenDesktopW.argtypes = [_LPWSTR, _DWORD, _BOOL, _DWORD]
    user32.OpenDesktopW.restype = _HANDLE
    user32.CloseDesktop.argtypes = [_HANDLE]
    user32.CloseDesktop.restype = _BOOL
    user32.SetForegroundWindow.argtypes = [_HANDLE]
    user32.SetForegroundWindow.restype = _BOOL
    user32.GetWindowThreadProcessId.argtypes = [_HANDLE, ctypes.POINTER(_DWORD)]
    user32.GetWindowThreadProcessId.restype = _DWORD
    user32.PostMessageW.argtypes = [_HANDLE, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t]
    user32.PostMessageW.restype = _BOOL
    user32.GetClientRect.argtypes = [_HANDLE, ctypes.POINTER(fcb0.RECT)]
    user32.GetClientRect.restype = _BOOL
    user32.GetWindowRect.argtypes = [_HANDLE, ctypes.POINTER(fcb0.RECT)]
    user32.GetWindowRect.restype = _BOOL
    user32.GetClassNameW.argtypes = [_HANDLE, _LPWSTR, ctypes.c_int]
    user32.GetClassNameW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [_HANDLE, _LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.IsWindowVisible.argtypes = [_HANDLE]
    user32.IsWindowVisible.restype = _BOOL
    user32.EnumChildWindows.argtypes = [_HANDLE, EnumProc, _HANDLE]
    user32.EnumChildWindows.restype = _BOOL
    user32.ShowWindow.argtypes = [_HANDLE, ctypes.c_int]
    user32.ShowWindow.restype = _BOOL
    user32.BringWindowToTop.argtypes = [_HANDLE]
    user32.BringWindowToTop.restype = _BOOL
    user32.SetWindowPos.argtypes = [_HANDLE, _HANDLE, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int, ctypes.c_uint]
    user32.SetWindowPos.restype = _BOOL
    user32.PrintWindow.argtypes = [_HANDLE, ctypes.c_void_p, ctypes.c_uint]
    user32.PrintWindow.restype = _BOOL
    user32.GetWindowDC.argtypes = [_HANDLE]
    user32.GetWindowDC.restype = ctypes.c_void_p
    user32.ReleaseDC.argtypes = [_HANDLE, ctypes.c_void_p]
    user32.ReleaseDC.restype = ctypes.c_int
    gdi32.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
    gdi32.CreateCompatibleDC.restype = ctypes.c_void_p
    gdi32.CreateCompatibleBitmap.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    gdi32.CreateCompatibleBitmap.restype = ctypes.c_void_p
    gdi32.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    gdi32.SelectObject.restype = ctypes.c_void_p
    gdi32.BitBlt.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                             ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                             ctypes.c_uint32]
    gdi32.BitBlt.restype = _BOOL
    gdi32.GetDIBits.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint,
                                ctypes.c_uint, ctypes.c_void_p, ctypes.POINTER(fcb0.BITMAPINFO),
                                ctypes.c_uint]
    gdi32.GetDIBits.restype = ctypes.c_int
    gdi32.DeleteObject.argtypes = [ctypes.c_void_p]
    gdi32.DeleteObject.restype = _BOOL
    gdi32.DeleteDC.argtypes = [ctypes.c_void_p]
    gdi32.DeleteDC.restype = _BOOL
    kernel32.CreateProcessW.restype = _BOOL
    kernel32.CreateProcessW.argtypes = [
        _LPWSTR, _LPWSTR, ctypes.c_void_p, ctypes.c_void_p, _BOOL, _DWORD,
        ctypes.c_void_p, _LPWSTR, ctypes.POINTER(STARTUPINFOW),
        ctypes.POINTER(PROCESS_INFORMATION)]

    if args.desktop == "default":
        desktop_name = r"WinSta0\Default"
        desktop = user32.OpenDesktopW("Default", 0, False, DESKTOP_ACCESS | DESKTOP_ENUMERATE)
    else:
        desktop_name = helper._new_desktop_name()
        desktop = user32.CreateDesktopW(desktop_name, None, None, 0, DESKTOP_ACCESS, None)
    if not desktop:
        raise SystemExit("desktop open/create failed %d" % ctypes.get_last_error())

    pi = PROCESS_INFORMATION()
    startup_info = STARTUPINFOW()
    startup_info.cb = ctypes.sizeof(STARTUPINFOW)
    startup_info.lpDesktop = desktop_name
    startup_info.dwFlags = STARTF_USESHOWWINDOW
    startup_info.wShowWindow = SW_SHOWNOACTIVATE if args.desktop == "default" else SW_HIDE
    argv = [str(runtime_exe), str(game), "-startup=" + str(startup),
            "-datapath=" + str(logs),
            "-assetdir=" + str(game), "-logdir=" + str(logs)]
    env = helper._environment_block(os.environ.copy())
    cmdline = subprocess.list2cmdline(argv)
    cmd_buf = ctypes.create_unicode_buffer(cmdline)
    ok = kernel32.CreateProcessW(
        str(runtime_exe), ctypes.cast(cmd_buf, _LPWSTR), None, None, False,
        CREATE_UNICODE_ENVIRONMENT | CREATE_NO_WINDOW,
        ctypes.cast(env, ctypes.c_void_p), str(game),
        ctypes.byref(startup_info), ctypes.byref(pi))
    if not ok:
        user32.CloseDesktop(desktop)
        raise SystemExit("CreateProcessW failed %d" % ctypes.get_last_error())
    pid = int(pi.dwProcessId)
    owned_started_monotonic = time.monotonic()
    owned_deadline_monotonic = owned_started_monotonic + timeout
    created = helper._FILETIME()
    exited = helper._FILETIME()
    kern = helper._FILETIME()
    user = helper._FILETIME()
    creation = None
    if kernel32.GetProcessTimes(pi.hProcess, ctypes.byref(created), ctypes.byref(exited),
                                ctypes.byref(kern), ctypes.byref(user)):
        creation = helper._filetime_to_int(created)
    actual_exe = ""
    try:
        buf = ctypes.create_unicode_buffer(32768)
        size = ctypes.c_uint32(len(buf))
        if kernel32.QueryFullProcessImageNameW(pi.hProcess, 0, buf, ctypes.byref(size)):
            actual_exe = buf.value
    except Exception:
        actual_exe = ""
    observed_argv = fcb0.process_command_line(pi.hProcess)
    argv_tokens = [str(game), "-datapath=" + str(logs),
                   "-assetdir=" + str(game), "-logdir=" + str(logs)]
    argv_match = None
    if observed_argv:
        argv_match = 1 if all(t.lower() in observed_argv.lower() for t in argv_tokens) else 0
    exe_resolved = str(runtime_exe)
    exe_match = actual_exe.lower() in (str(runtime_exe).lower(), exe_resolved.lower())
    identity_start = bool(exe_match and creation is not None and argv_match != 0)
    started_at = time.strftime("%Y-%m-%dT%H:%M:%S%z")

    owned = {
        "schema": "r-m1-scene-owned-process/1",
        "state": "live",
        "run": args.run,
        "pid": pid,
        "creation_time": creation,
        "requested_exe": str(runtime_exe),
        "actual_exe": actual_exe,
        "argv": argv,
        "argv_observed": observed_argv,
        "argv_match": argv_match,
        "identity_start_ok": 1 if identity_start else 0,
        "game": str(game),
        "logdir": str(logs),
        "desktop": desktop_name,
        "started_at": started_at,
        "one_shot": True,
        "no_more_auto_launch": True,
    }
    write_json(run_dir / "owned-process.json", owned)
    owner_sha = sha(run_dir / "owned-process.json")
    live_identity = {
        "schema": "dsh-runtime-live-identity/1",
        "thread": "Apeiria thread 148",
        "label": args.run,
        "state": "live",
        "written_at": started_at,
        "purpose": "R M1 unique assembly; one actual run under the node slot",
        "game_pid": pid,
        "raw_filetime_string": str(creation),
        "actual_argv": argv,
        "actual_exe": actual_exe,
        "desktop": desktop_name,
        "candidate": str(candidate_root),
        "owner_ledger": str(run_dir / "owned-process.json"),
        "owner_ledger_sha256": owner_sha,
        "one_shot": True,
        "no_more_auto_launch": True,
    }
    write_json(Path(recipe["run_root"]).parent / ("dsh-runtime-live-identity-%s.json" % args.run), live_identity)

    deadline_enforcement = {
        "anchor": "successful CreateProcessW return; monotonic clock",
        "timeout_s": timeout,
        "armed": False,
        "triggered": False,
        "identity_verified": False,
        "termination_requested": False,
        "termination_confirmed": False,
        "capture_settlement_grace_s": R3_CAPTURE_SETTLEMENT_GRACE_SECONDS,
        "reason": "identity_start_not_verified",
    }
    deadline_lock = threading.Lock()
    capture_settlement_lock = threading.Lock()
    deadline_timer = None
    terminated = False
    stop_reason = "timeout"
    phase_enforcement = {
        "restore_phase_timeout_s": restore_phase_timeout,
        "post_continue_observation_s": post_continue_observation,
        "checkpoint_settlement_s": checkpoint_settlement_s,
        "restore_continue_seen": False,
        "restore_continue_elapsed_s": None,
        "post_continue_deadline_elapsed_s": None,
        "checkpoint_settlement_deadline_elapsed_s": None,
        "stop_reason": "",
    }
    r3_capture_marker_seen = threading.Event()
    r3_capture_worker_done = threading.Event()

    def wait_for_r3_capture_settlement(trigger: str) -> bool:
        """Let an already-triggered owned-window capture finish within one bounded grace."""
        if not r3_capture_marker_seen.is_set():
            return False
        with capture_settlement_lock:
            if r3_capture_worker_done.is_set():
                deadline_enforcement["capture_settlement_worker_done"] = True
                deadline_enforcement["capture_settlement_outcome"] = "worker_done"
                return True
            grace_deadline = owned_deadline_monotonic + R3_CAPTURE_SETTLEMENT_GRACE_SECONDS
            remaining = max(0.0, grace_deadline - time.monotonic())
            wait_started = time.monotonic()
            deadline_enforcement["capture_settlement_wait_trigger"] = trigger
            deadline_enforcement["capture_settlement_grace_deadline_monotonic_s"] = round(grace_deadline, 6)
            deadline_enforcement["capture_settlement_wait_started_monotonic_s"] = round(wait_started, 6)
            completed = r3_capture_worker_done.wait(remaining)
            deadline_enforcement["capture_settlement_waited_s"] = round(time.monotonic() - wait_started, 3)
            deadline_enforcement["capture_settlement_worker_done"] = bool(completed or r3_capture_worker_done.is_set())
            deadline_enforcement["capture_settlement_outcome"] = (
                "worker_done" if deadline_enforcement["capture_settlement_worker_done"]
                else "grace_expired"
            )
            return bool(deadline_enforcement["capture_settlement_worker_done"])

    if identity_start:
        def enforce_owned_deadline():
            nonlocal terminated, stop_reason
            with deadline_lock:
                deadline_enforcement["triggered"] = True
                deadline_enforcement["triggered_monotonic_s"] = round(time.monotonic(), 6)
                try:
                    wait_for_r3_capture_settlement("deadline_timer")
                    if kernel32.WaitForSingleObject(pi.hProcess, 0) != WAIT_TIMEOUT:
                        deadline_enforcement["reason"] = "owned_process_already_exited"
                        return
                    current_exe = ctypes.create_unicode_buffer(32768)
                    current_size = ctypes.c_uint32(len(current_exe))
                    current_creation = helper._FILETIME()
                    current_exit = helper._FILETIME()
                    current_kernel = helper._FILETIME()
                    current_user = helper._FILETIME()
                    same_creation = bool(kernel32.GetProcessTimes(
                        pi.hProcess, ctypes.byref(current_creation), ctypes.byref(current_exit),
                        ctypes.byref(current_kernel), ctypes.byref(current_user)
                    ) and helper._filetime_to_int(current_creation) == creation)
                    same_exe = bool(kernel32.QueryFullProcessImageNameW(
                        pi.hProcess, 0, current_exe, ctypes.byref(current_size)
                    ) and current_exe.value.lower() in (str(runtime_exe).lower(), exe_resolved.lower()))
                    if not (same_creation and same_exe):
                        deadline_enforcement["reason"] = "identity_mismatch_not_terminated"
                        return
                    deadline_enforcement["identity_verified"] = True
                    requested = bool(kernel32.TerminateProcess(pi.hProcess, 9))
                    deadline_enforcement["termination_requested"] = requested
                    if requested:
                        wait_result = kernel32.WaitForSingleObject(pi.hProcess, 5000)
                        confirmed = wait_result == WAIT_OBJECT_0
                    else:
                        confirmed = False
                    deadline_enforcement["termination_confirmed"] = confirmed
                    deadline_enforcement["reason"] = "deadline_terminated" if confirmed else "deadline_termination_unconfirmed"
                    if confirmed:
                        terminated = True
                        stop_reason = "timeout_deadline_terminated"
                except Exception as exc:
                    deadline_enforcement["reason"] = "deadline_cleanup_error:" + type(exc).__name__
        deadline_timer = threading.Timer(
            max(0.0, owned_deadline_monotonic - time.monotonic()),
            enforce_owned_deadline,
        )
        deadline_enforcement["armed"] = True
        deadline_enforcement["reason"] = "armed"
        deadline_timer.daemon = True
        deadline_timer.start()

    inputs = []
    screenshots = []
    direct_screenshots = []
    mute_events = []
    mute_stop = threading.Event()
    mute_thread = None
    if not args.no_mute:
        mute_thread = threading.Thread(target=fcb0._mute_worker, args=(pid, mute_stop, mute_events), daemon=True)
        mute_thread.start()

    audio_capture_state = {
        "schema": "r-m1-scene-audio-capture/1",
        "requested": 1 if args.audio_capture else 0,
        "state": "disabled",
        "trigger_mode": "post_restore_r3_restore" if args.audio_after_restore else "first_voice",
        "audio_on": 0 if args.no_mute is False else 1,
        "tool": str(AUDIO_TOOL),
        "output": str(run_dir / "audio"),
    }
    audio_thread = None
    if args.audio_capture:
        audio_capture_state["state"] = "waiting_restore" if args.audio_after_restore else "waiting_voice"
        duration = max(0.25, min(30.0, float(args.audio_duration)))
        audio_capture_state["duration_requested_s"] = duration

        def audio_worker():
            live_log = logs / "krkr.console.log"
            # Audio-after-restore must use the same timeout window as the owned game.
            # A shorter independent cap can expire before the known 14614 comparison returns.
            deadline = owned_deadline_monotonic
            trigger_marker = "[RNP][R3_RESTORE] present=1" if args.audio_after_restore else "[AUDIO] voice #"
            while time.monotonic() < deadline:
                if live_log.is_file():
                    try:
                        text = fcb0.decode_log(live_log.read_bytes())
                    except Exception:
                        text = ""
                    if trigger_marker in text:
                        audio_capture_state["state"] = "triggered"
                        audio_capture_state["trigger"] = trigger_marker
                        audio_capture_state["trigger_log_seen_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
                        break
                time.sleep(0.2)
            else:
                audio_capture_state["state"] = "not_triggered"
                return

            out = run_dir / "audio"
            out.mkdir(parents=True, exist_ok=True)

            # Owned-session precondition: read the target PID's own render
            # sessions and (optionally) unmute/set 1.0 only for that PID.
            # Never touches the default endpoint, device or another app.
            probe_path = out / "session-probe.json"
            probe_cmd = [
                sys.executable, "-B", "-X", "utf8", str(AUDIO_SESSION_PROBE),
                "--pid", str(pid),
                "--creation-filetime", str(creation),
                "--expected-image", Path(runtime_exe).name,
                "--out", str(probe_path),
                "--unmute-owned",
            ]
            audio_capture_state["session_probe_command"] = probe_cmd
            audio_capture_state["session_probe_path"] = str(probe_path)
            if AUDIO_SESSION_PROBE.is_file():
                try:
                    probe = subprocess.run(
                        probe_cmd, capture_output=True, text=True,
                        timeout=10.0, creationflags=CREATE_NO_WINDOW,
                    )
                    audio_capture_state["session_probe_returncode"] = int(probe.returncode)
                    audio_capture_state["session_probe_stdout_tail"] = (probe.stdout or "")[-1000:]
                    audio_capture_state["session_probe_stderr_tail"] = (probe.stderr or "")[-1000:]
                    if probe_path.is_file():
                        pr = read_json(probe_path)
                        audio_capture_state["session_probe"] = pr
                        audio_capture_state["target_session_found"] = 1 if pr.get("target_session_found") else 0
                        audio_capture_state["session_changed"] = 1 if pr.get("changed") else 0
                except Exception as exc:
                    audio_capture_state["session_probe_error"] = "%s: %s" % (type(exc).__name__, exc)
            else:
                audio_capture_state["session_probe_error"] = "probe_tool_missing"

            cmd = [
                sys.executable, "-B", "-X", "utf8", str(AUDIO_TOOL),
                "--pid", str(pid),
                "--creation-filetime", str(creation),
                "--expected-image", Path(runtime_exe).name,
                "--out", str(out),
                "--duration", str(duration),
                "--label", args.run + ("-post-restore" if args.audio_after_restore else "-first-voice"),
            ]
            audio_capture_state["command"] = cmd
            audio_capture_state["started_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
            try:
                proc = subprocess.run(
                    cmd, capture_output=True, text=True,
                    timeout=max(10.0, duration + 10.0),
                    creationflags=CREATE_NO_WINDOW,
                )
                audio_capture_state["returncode"] = int(proc.returncode)
                audio_capture_state["stdout_tail"] = (proc.stdout or "")[-2000:]
                audio_capture_state["stderr_tail"] = (proc.stderr or "")[-2000:]
            except Exception as exc:
                audio_capture_state["state"] = "failed"
                audio_capture_state["error"] = "%s: %s" % (type(exc).__name__, exc)
                return
            receipt_path = out / "receipt.json"
            if receipt_path.is_file():
                audio_capture_state["receipt_path"] = str(receipt_path)
                audio_capture_state["receipt_sha256"] = sha(receipt_path)
                try:
                    ar = read_json(receipt_path)
                    audio_capture_state["audio_wav_path"] = (ar.get("audio") or {}).get("wav_path", "")
                    audio_capture_state["audio_start_unix"] = (ar.get("capture") or {}).get("audio_start_unix")
                    audio_capture_state["audio_duration_sec"] = (ar.get("audio") or {}).get("duration_s")
                    audio_capture_state["audio_rms_dbfs"] = (ar.get("audio") or {}).get("rms_dbfs")
                except Exception as exc:
                    audio_capture_state["receipt_read_error"] = "%s: %s" % (type(exc).__name__, exc)
            audio_capture_state["state"] = (
                "captured" if audio_capture_state.get("returncode") == 0 and receipt_path.is_file()
                else "failed"
            )
            audio_capture_state["ended_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")

        audio_thread = threading.Thread(target=audio_worker, daemon=True)
        audio_thread.start()

    def enum_windows():
        current = []

        def collect(hwnd, _):
            wpid = _DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(wpid))
            if int(wpid.value) == pid:
                h = int(hwnd)
                if h not in current:
                    current.append(h)
            return True

        cb = EnumProc(collect)
        user32.EnumDesktopWindows(desktop, cb, None)
        for top in list(current):
            user32.EnumChildWindows(top, cb, None)
        return current

    def main_window():
        candidates = []
        for hwnd in enum_windows():
            cbuf = ctypes.create_unicode_buffer(128)
            user32.GetClassNameW(hwnd, cbuf, 128)
            r = fcb0.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            if cbuf.value == "TVPMainWindow" and r.right > r.left and r.bottom > r.top:
                candidates.append((hwnd, [int(r.left), int(r.top), int(r.right), int(r.bottom)]))
        if len(candidates) == 1:
            hwnd, rect = candidates[0]
            if not user32.IsWindowVisible(hwnd):
                user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
            return hwnd, {"hwnd": hwnd, "class": "TVPMainWindow", "rect": rect,
                          "visible": int(user32.IsWindowVisible(hwnd))}
        if len(candidates) > 1:
            return 0, {"error": "ambiguous_visible_main_windows", "hwnds": [c[0] for c in candidates]}
        return 0, {}

    def invoke_capture(stage: str, run_id: str, hwnd: int, window_record: dict) -> dict:
        if window_capture_mode == "external_wgc_one_shot":
            return {
                "state": "external_wgc_one_shot_pending",
                "stage": stage,
                "run_id": run_id,
                "pid": pid,
                "creation_filetime_raw": str(creation),
                "hwnd": hwnd,
                "window_class": "TVPMainWindow",
                "capture_owner": "H195 WGC one-shot with fresh H200 preflight",
            }
        # Always retain a direct frame under this unique run directory.  The
        # external capture helper has a separate allowlist that may not include
        # a D-borrowed task root; its rejection must not leave the run without
        # an owned-window screenshot or send output to another run's directory.
        direct = {}
        try:
            direct = fcb0.capture_window(hwnd, evidence / ("direct-%s-window.png" % stage),
                                         user32, gdi32)
            direct["tag"] = "direct-" + stage
            direct_screenshots.append(direct)
        except Exception as exc:
            direct = {"ok": 0, "error": type(exc).__name__}
            direct_screenshots.append(direct)

        if not CAPTURE_SCRIPT.is_file():
            return {"state": "direct_only_capture_helper_missing", "direct": direct}
        receipt_path = capture_root / "evidence" / run_id / "capture_receipt.json"
        if receipt_path.parent.exists():
            return {"state": "direct_only_capture_output_directory_exists",
                    "run_id": run_id, "direct": direct, "path": str(receipt_path)}
        try:
            user32.ShowWindow(hwnd, SW_RESTORE)
            user32.BringWindowToTop(hwnd)
            user32.SetWindowPos(hwnd, HWND_TOP, 0, 0, 0, 0,
                                SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
            user32.SetForegroundWindow(hwnd)
            time.sleep(0.5)
        except Exception:
            pass
        ready = {
            "schema": "r-m1-scene-capture-ready/1",
            "stage": stage,
            "run": args.run,
            "capture_run_id": run_id,
            "pid": pid,
            "creation_filetime_raw": str(creation),
            "actual_exe": actual_exe,
            "argv_anchor": str(game),
            "argv_evidence_source": str(run_dir / "owned-process.json"),
            "argv_evidence_sha256": owner_sha,
            "desktop": desktop_name,
            "hwnd": hwnd,
            "window_class": "TVPMainWindow",
            "window_rect": window_record.get("rect"),
            "capture_receipt_path": str(receipt_path),
            "capture_helper": str(CAPTURE_SCRIPT),
            "wait_seconds": 30,
        }
        ready_path = evidence / ("capture-ready-%s.json" % stage)
        write_json(ready_path, ready)
        command = [
            "pwsh", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
            "-File", str(CAPTURE_SCRIPT),
            "-TargetPid", str(pid),
            "-CreationFiletime", str(creation),
            "-TargetHwnd", str(hwnd),
            "-ExpectedExecutable", actual_exe,
            "-ArgvAnchor", str(game),
            "-ArgvEvidenceSource", str(run_dir / "owned-process.json"),
            "-EvidenceRoot", str(capture_root),
            "-RunId", run_id,
        ]
        stdout_path = logs / ("%s-capture-%s.pwsh.stdout.log" % (args.run, stage))
        stderr_path = logs / ("%s-capture-%s.pwsh.stderr.log" % (args.run, stage))
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= 0x0001
        startupinfo.wShowWindow = 0
        try:
            with stdout_path.open("wb") as out_f, stderr_path.open("wb") as err_f:
                result = subprocess.run(command, stdout=out_f, stderr=err_f,
                                        startupinfo=startupinfo, timeout=30,
                                        creationflags=CREATE_NO_WINDOW, check=False)
        except subprocess.TimeoutExpired:
            return {"state": "timeout", "run_id": run_id, "receipt_path": str(receipt_path),
                    "stdout": str(stdout_path), "stderr": str(stderr_path)}
        except OSError as exc:
            return {"state": "direct_only_capture_helper_os_error", "run_id": run_id,
                    "error": type(exc).__name__, "direct": direct,
                    "receipt_path": str(receipt_path)}
        try:
            helper_stdout = stdout_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            helper_stdout = ""
        if "evidence_root_outside_allowed_roots" in helper_stdout:
            return {"state": "direct_only_capture_root_refused", "run_id": run_id,
                    "direct": direct, "stdout": str(stdout_path), "stderr": str(stderr_path)}
        if int(result.returncode) != 0:
            return {"state": "direct_only_capture_helper_failed", "run_id": run_id,
                    "returncode": int(result.returncode), "direct": direct,
                    "stdout": str(stdout_path), "stderr": str(stderr_path)}
        checked = fcb0.visible_capture_receipt(receipt_path, run_id, pid, creation, hwnd,
                                               actual_exe, owner_sha)
        if checked["state"] != "captured":
            return {"state": "failed", "run_id": run_id, "validation": checked,
                    "returncode": int(result.returncode), "direct": direct, "stdout": str(stdout_path),
                    "stderr": str(stderr_path), "receipt_path": str(receipt_path)}
        copied_frame = evidence / ("visible-%s-window-frame.png" % stage)
        copied_receipt = evidence / ("visible-%s-window-capture-receipt.json" % stage)
        shutil.copyfile(checked["frame_path"], copied_frame)
        shutil.copyfile(checked["receipt_path"], copied_receipt)
        shot = {
            "ok": 1,
            "tag": "visible-" + stage + "-window",
            "method": checked["capture_method"],
            "hwnd": hwnd,
            "window_class": "TVPMainWindow",
            "width": checked["frame_width"],
            "height": checked["frame_height"],
            "bytes": checked["frame_bytes"],
            "sha256": checked["frame_sha256"],
            "path": str(copied_frame),
            "capture_receipt_sha256": checked["receipt_sha256"],
        }
        screenshots.append(shot)
        return {"state": "captured", "run_id": run_id, **shot, "receipt_path": str(copied_receipt),
                "direct": direct}

    def console_log_path() -> Path:
        # The engine writes Debug.startLogToFile() under -datapath.  The runner
        # normally sets -datapath=-logdir=logs, but keep the fallback for a
        # candidate started with a separate savedata directory.
        for candidate in (logs / "krkr.console.log", run_dir / "savedata" / "krkr.console.log"):
            if candidate.is_file():
                return candidate
        return logs / "krkr.console.log"

    r3_capture_lock = threading.Lock()
    r3_capture_stop = threading.Event()
    r3_restore_window_capture = {
        "requested": 1 if capture_r3_restore_window else 0,
        "state": "waiting_restore_marker" if capture_r3_restore_window else "disabled",
        "helper": str(OWNED_WINDOW_CAPTURE_TOOL),
    }

    def publish_r3_capture(update: dict) -> None:
        with r3_capture_lock:
            r3_restore_window_capture.update(update)
            receipt = dict(r3_restore_window_capture)
        write_json(evidence / "r3-restore-owned-window-runner.json", receipt)

    def owned_process_identity_now() -> tuple[bool, str]:
        if kernel32.WaitForSingleObject(pi.hProcess, 0) != WAIT_TIMEOUT:
            return False, "target_exited"
        current_exe = ctypes.create_unicode_buffer(32768)
        current_size = ctypes.c_uint32(len(current_exe))
        current_creation = helper._FILETIME()
        current_exit = helper._FILETIME()
        current_kernel = helper._FILETIME()
        current_user = helper._FILETIME()
        same_creation = bool(kernel32.GetProcessTimes(
            pi.hProcess, ctypes.byref(current_creation), ctypes.byref(current_exit),
            ctypes.byref(current_kernel), ctypes.byref(current_user)
        ) and helper._filetime_to_int(current_creation) == creation)
        same_exe = bool(kernel32.QueryFullProcessImageNameW(
            pi.hProcess, 0, current_exe, ctypes.byref(current_size)
        ) and current_exe.value.lower() in (str(runtime_exe).lower(), exe_resolved.lower()))
        if not (same_creation and same_exe):
            return False, "owned_identity_mismatch"
        return True, "owned_identity_verified"

    def r3_restore_window_worker() -> None:
        if not capture_r3_restore_window:
            return
        marker = "[RNP][R3_RESTORE] present=1"
        marker_deadline = deadline
        marker_seen_at = ""
        last_log_size = -1
        while time.monotonic() < marker_deadline and not r3_capture_stop.is_set():
            alive, state = owned_process_identity_now()
            if not alive:
                publish_r3_capture({"state": "target_exited_before_marker" if state == "target_exited" else state})
                return
            log_path = console_log_path()
            if log_path.is_file():
                try:
                    current_size = log_path.stat().st_size
                    if current_size != last_log_size:
                        last_log_size = current_size
                        with log_path.open("rb") as stream:
                            stream.seek(max(0, current_size - 1024 * 1024))
                            raw_tail = stream.read()
                        log_text = fcb0.decode_log(raw_tail)
                        if marker in log_text:
                            marker_seen_at = time.strftime("%Y-%m-%dT%H:%M:%S%z")
                            break
                except Exception:
                    pass
            r3_capture_stop.wait(0.1)
        if not marker_seen_at:
            publish_r3_capture({"state": "marker_not_seen_before_deadline"})
            return

        r3_capture_marker_seen.set()
        publish_r3_capture({
            "trigger": marker,
            "trigger_seen_at": marker_seen_at,
            "pid": pid,
            "creation_filetime_raw": str(creation),
            "actual_exe": actual_exe,
            "desktop": desktop_name,
        })
        hwnd_deadline = min(deadline, time.monotonic() + 5.0)
        hwnd = 0
        window_record = {}
        while time.monotonic() < hwnd_deadline and not r3_capture_stop.is_set():
            alive, state = owned_process_identity_now()
            if not alive:
                publish_r3_capture({"state": "target_exited_before_capture" if state == "target_exited" else state})
                return
            if main_hwnd:
                candidate_pid = _DWORD()
                user32.GetWindowThreadProcessId(main_hwnd, ctypes.byref(candidate_pid))
                cbuf = ctypes.create_unicode_buffer(128)
                user32.GetClassNameW(main_hwnd, cbuf, 128)
                rect = fcb0.RECT()
                if (int(candidate_pid.value) == pid and cbuf.value == "TVPMainWindow"
                        and user32.IsWindow(main_hwnd)
                        and user32.GetWindowRect(main_hwnd, ctypes.byref(rect))
                        and rect.right > rect.left and rect.bottom > rect.top):
                    hwnd = int(main_hwnd)
                    window_record = {"hwnd": hwnd, "class": cbuf.value,
                                     "rect": [int(rect.left), int(rect.top),
                                              int(rect.right), int(rect.bottom)]}
                    break
            r3_capture_stop.wait(0.1)
        if not hwnd:
            publish_r3_capture({"state": "owned_hwnd_not_ready"})
            return
        alive, state = owned_process_identity_now()
        if not alive:
            publish_r3_capture({"state": "target_exited_before_capture" if state == "target_exited" else state})
            return

        ready_path = evidence / "capture-ready-r3-restore.json"
        receipt_path = evidence / "r3-restore-owned-window.json"
        image_name = "r3-restore-owned-window.png"
        ready = {
            "schema": "r-m1-scene-capture-ready/1",
            "stage": "r3_restore",
            "run": args.run,
            "capture_run_id": args.run + "-r3-restore",
            "pid": pid,
            "creation_filetime_decimal": str(creation),
            "creation_filetime_raw": str(creation),
            "actual_exe": actual_exe,
            "argv_anchor": str(game),
            "argv_evidence_source": str(run_dir / "owned-process.json"),
            "argv_evidence_sha256": owner_sha,
            "desktop": desktop_name,
            "desktop_name": desktop_name,
            "hwnd": hwnd,
            "window_class": "TVPMainWindow",
            "window_rect": window_record.get("rect"),
            "capture_receipt_path": str(receipt_path),
            "capture_helper": str(OWNED_WINDOW_CAPTURE_TOOL),
            "wait_seconds": 0,
        }
        write_json(ready_path, ready)
        ready_sha = sha(ready_path)
        ready_identity = read_json(ready_path)
        real_desktop_name = str(ready_identity.get("desktop_name") or "")
        if not real_desktop_name or real_desktop_name != desktop_name:
            publish_r3_capture({"state": "capture_ready_desktop_identity_mismatch",
                                "capture_ready_path": str(ready_path),
                                "capture_ready_sha256": ready_sha})
            return

        capture_command = [
            sys.executable, "-B", "-X", "utf8",
            str(OWNED_WINDOW_CAPTURE_TOOL),
            "--sidecar", str(ready_path),
            "--desktop", "private",
            "--desktop-name", real_desktop_name,
            "--pid", str(pid),
            "--creation-filetime", str(creation),
            "--hwnd", str(hwnd),
            "--expected-exe", actual_exe,
            "--scope", "client",
            "--method", "auto",
            "--run-dir", str(evidence),
            "--out-name", image_name,
            "--receipt-name", receipt_path.name,
            "--wait-seconds", "0",
        ]
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= 0x0001
        startupinfo.wShowWindow = 0
        result = {
            "requested": 1,
            "trigger": marker,
            "trigger_seen_at": marker_seen_at,
            "capture_ready_path": str(ready_path),
            "capture_ready_sha256": ready_sha,
            "desktop": real_desktop_name,
            "pid": pid,
            "creation_filetime_raw": str(creation),
            "hwnd": hwnd,
            "actual_exe": actual_exe,
            "helper": str(OWNED_WINDOW_CAPTURE_TOOL),
            "image_path": str(evidence / image_name),
            "receipt_path": str(receipt_path),
            "command": capture_command,
        }
        try:
            proc = subprocess.run(
                capture_command, capture_output=True, text=True, timeout=20.0,
                creationflags=CREATE_NO_WINDOW, startupinfo=startupinfo,
            )
            result["returncode"] = int(proc.returncode)
            result["stdout_tail"] = (proc.stdout or "")[-2000:]
            result["stderr_tail"] = (proc.stderr or "")[-2000:]
            result["state"] = "helper_returned"
        except subprocess.TimeoutExpired:
            result["state"] = "timeout"
        except OSError as exc:
            result["state"] = "os_error"
            result["error"] = "%s: %s" % (type(exc).__name__, exc)
        if receipt_path.is_file():
            result["receipt_sha256"] = sha(receipt_path)
            result["receipt"] = read_json(receipt_path)
        if Path(result["image_path"]).is_file():
            result["image_sha256"] = sha(Path(result["image_path"]))
        if (result.get("returncode") == 0 and result.get("receipt", {}).get("status") == "captured"
                and result.get("image_sha256")):
            result["state"] = "captured"
        publish_r3_capture(result)

    def r3_restore_window_worker_guarded() -> None:
        try:
            r3_restore_window_worker()
        finally:
            r3_capture_worker_done.set()

    start = owned_started_monotonic
    deadline = owned_deadline_monotonic
    last_log_size = -1
    text = ""
    scan = scan_console("")
    main_hwnd = 0
    main_record = {}
    startup_captured = False
    body_captured = False
    scene_captured = False
    checkpoint_captured = False
    final_captured = False
    next_input = start + max(6.0, interval)
    ram_min = memory["free_mib"]
    ram_min_free_sample = {"t": 0.0, **memory, **game_memory_mib(pid)}
    ram_samples = [dict(ram_min_free_sample)]
    r3_capture_thread = None
    if capture_r3_restore_window:
        r3_capture_thread = threading.Thread(target=r3_restore_window_worker_guarded, daemon=True)
        r3_capture_thread.start()
    guard_stop_sample = None
    ram_below_floor_consecutive = 0
    ram_guard_recent_samples = []
    identity_exit_ok = False
    creation_exit = None
    actual_now = ""
    exit_code = None
    hold_summary = None

    try:
        while time.monotonic() < deadline:
            if not main_hwnd:
                hwnd, record = main_window()
                if hwnd:
                    main_hwnd = hwnd
                    main_record = record
            if main_hwnd and not startup_captured:
                startup_captured = True
                cap = invoke_capture("startup", capture_ids["startup"], main_hwnd, main_record)
                write_json(evidence / "startup-capture.json", cap)
            if main_hwnd and not body_captured and scan["last_terminal"] == "waiting" and scan["last_offset"] >= 1700:
                # Capture the first real classroom text wait, not a cross-source
                # transition frame.  The 9203/op116 checkpoint is captured
                # separately and may legitimately be a transition/black frame.
                body_captured = True
                time.sleep(0.5)
                cap = invoke_capture("body", capture_ids["body"], main_hwnd, main_record)
                write_json(evidence / "body-capture.json", cap)
            if main_hwnd and not scene_captured and scan["last_terminal"] == "waiting" and scan["last_offset"] >= 3500:
                # After the s01_02a cross-source switch the classroom content is
                # on screen; capture this later wait as the real scene frame.
                scene_captured = True
                time.sleep(0.5)
                cap = invoke_capture("scene", capture_ids["scene"], main_hwnd, main_record)
                write_json(evidence / "scene-capture.json", cap)
            if main_hwnd and not checkpoint_captured and scan["target_9203_seen"]:
                checkpoint_captured = True
                time.sleep(1.0)
                cap = invoke_capture("checkpoint", capture_ids["checkpoint"], main_hwnd, main_record)
                write_json(evidence / "checkpoint-capture.json", cap)
            if main_hwnd and not final_captured and (scan["natural_eof"] or scan["choice_pending"] or scan["blocked"]):
                final_captured = True
                time.sleep(1.0)
                cap = invoke_capture("final", capture_ids["final"], main_hwnd, main_record)
                write_json(evidence / "final-capture.json", cap)

            now_monotonic = time.monotonic()
            if main_hwnd and now_monotonic >= next_input:
                # Refresh the console immediately before a normal click. The
                # product explicitly marks opcode103/visual/effect waits as
                # input=none; a dialog click there is rejected by K05.
                log_path = console_log_path()
                if log_path.is_file():
                    size = log_path.stat().st_size
                    if size != last_log_size:
                        last_log_size = size
                        try:
                            text = fcb0.decode_log(log_path.read_bytes())
                        except Exception:
                            text = ""
                        scan = scan_console(text)
                if (not (scan["natural_eof"] or scan["choice_pending"] or scan["blocked"])
                        and scan.get("non_dialog_wait_offset") is None
                        and int(recipe.get("rnp_continuation_owns_inputs", 0) or 0) != 1):
                    rect = fcb0.RECT()
                    if user32.GetClientRect(main_hwnd, ctypes.byref(rect)):
                        w = max(1, rect.right - rect.left)
                        h = max(1, rect.bottom - rect.top)
                    else:
                        w, h = 1, 1
                    x = (w // 2) if w > 2 else 640
                    y = (h // 2) if h > 2 else 360
                    lp = (x & 0xffff) | ((y & 0xffff) << 16)
                    user32.PostMessageW(main_hwnd, WM_LBUTTONDOWN, MK_LBUTTON, lp)
                    user32.PostMessageW(main_hwnd, WM_LBUTTONUP, 0, lp)
                    inputs.append({"t_monotonic_elapsed_s": round(time.monotonic() - start, 2),
                                   "hwnd": main_hwnd, "x": x, "y": y})
                next_input = time.monotonic() + interval

            ms = fcb0.mem_status()
            sysmem = system_memory_mib() if (commit_gate or commit_floor) else {}
            commit_headroom = (
                sysmem.get("system_commit_limit_mib", 0) - sysmem.get("system_commit_used_mib", 0)
                if sysmem else None
            )
            memory_sample = {
                "t_monotonic_elapsed_s": round(time.monotonic() - start, 2),
                **ms,
                **game_memory_mib(pid),
                **sysmem,
                "commit_headroom_mib": commit_headroom,
            }
            if len(ram_samples) < 400:
                ram_samples.append(memory_sample)
            if ms["free_mib"] < ram_floor:
                ram_below_floor_consecutive += 1
            else:
                ram_below_floor_consecutive = 0
            ram_guard_recent_samples.append(memory_sample)
            if len(ram_guard_recent_samples) > ram_floor_confirm_samples:
                ram_guard_recent_samples.pop(0)
            if ms["free_mib"] < ram_min:
                ram_min = ms["free_mib"]
                ram_min_free_sample = dict(memory_sample)
            commit_below_floor = bool(
                commit_floor and (commit_headroom is None or commit_headroom < commit_floor)
            )
            stop_reason = memory_guard_decision(
                free_mib=int(ms["free_mib"]),
                commit_headroom_mib=commit_headroom,
                ram_floor_mib=ram_floor,
                ram_emergency_floor_mib=ram_emergency_floor,
                commit_floor_mib=commit_floor,
                below_floor_consecutive=ram_below_floor_consecutive,
                floor_confirm_samples=ram_floor_confirm_samples,
            )
            if stop_reason:
                guard_stop_sample = dict(memory_sample)
                guard_stop_sample["guard_policy"] = {
                    "ram_floor_mib": ram_floor,
                    "ram_floor_confirm_samples": ram_floor_confirm_samples,
                    "ram_below_floor_consecutive_samples": ram_below_floor_consecutive,
                    "ram_emergency_floor_mib": ram_emergency_floor,
                    "commit_floor_mib": commit_floor,
                    "commit_below_floor": 1 if commit_below_floor else 0,
                    "recent_samples": ram_guard_recent_samples,
                }
                break

            log_path = console_log_path()
            if log_path.is_file():
                size = log_path.stat().st_size
                if size != last_log_size:
                    last_log_size = size
                    try:
                        text = fcb0.decode_log(log_path.read_bytes())
                    except Exception:
                        text = ""
                    scan = scan_console(text)
            phase_now = time.monotonic()
            phase_elapsed = phase_now - start
            if scan.get("rnp_restore_continue") and not phase_enforcement["restore_continue_seen"]:
                phase_enforcement["restore_continue_seen"] = True
                phase_enforcement["restore_continue_elapsed_s"] = round(phase_elapsed, 3)
                if post_continue_observation > 0:
                    phase_enforcement["post_continue_deadline_elapsed_s"] = round(
                        phase_elapsed + post_continue_observation, 3)
            if (restore_phase_timeout > 0
                    and not phase_enforcement["restore_continue_seen"]
                    and phase_elapsed >= restore_phase_timeout):
                stop_reason = "restore_phase_timeout"
                phase_enforcement["stop_reason"] = stop_reason
                phase_enforcement["restore_phase_elapsed_s"] = round(phase_elapsed, 3)
                break
            if (post_continue_observation > 0
                    and phase_enforcement["restore_continue_seen"]
                    and phase_elapsed >= (phase_enforcement["post_continue_deadline_elapsed_s"] or 0)):
                stop_reason = "post_continue_observation_timeout"
                phase_enforcement["stop_reason"] = stop_reason
                phase_enforcement["post_continue_elapsed_s"] = round(
                    phase_elapsed - phase_enforcement["restore_continue_elapsed_s"], 3)
                break
            if stop_on_rnp:
                rnp_stop = rnp_stop_reason(scan)
                if rnp_stop:
                    if rnp_stop == "checkpoint_written" and checkpoint_settlement_s > 0:
                        if phase_enforcement["checkpoint_settlement_deadline_elapsed_s"] is None:
                            phase_enforcement["checkpoint_written_elapsed_s"] = round(phase_elapsed, 3)
                            phase_enforcement["checkpoint_settlement_deadline_elapsed_s"] = round(
                                phase_elapsed + checkpoint_settlement_s, 3)
                        if phase_elapsed < phase_enforcement["checkpoint_settlement_deadline_elapsed_s"]:
                            stop_reason = "checkpoint_capture_settlement"
                        else:
                            stop_reason = rnp_stop
                            phase_enforcement["checkpoint_settlement_complete"] = True
                            phase_enforcement["stop_reason"] = stop_reason
                            break
                    else:
                        stop_reason = rnp_stop
                        phase_enforcement["stop_reason"] = stop_reason
                        break
            if scan["natural_eof"]:
                stop_reason = "natural_eof"
                break
            if scan["choice_pending"]:
                stop_reason = "choice_pending"
                break
            if scan["blocked"]:
                stop_reason = "blocked"
                if hold_on_block > 0 and main_hwnd:
                    hold_started = time.monotonic()
                    hold_limit = min(hold_started + hold_on_block, deadline - 5.0)
                    hold_path = evidence / "hold-on-block.json"
                    block_line = scan["block_lines"][-1] if scan.get("block_lines") else ""
                    hold_summary = {
                        "schema": "r-m1-hold-on-block/1",
                        "state": "holding",
                        "run": args.run,
                        "pid": pid,
                        "creation_filetime_raw": str(creation),
                        "hwnd": main_hwnd,
                        "desktop": desktop_name,
                        "desktop_mode": args.desktop,
                        "blocked_offset": scan.get("last_offset"),
                        "blocked_terminal": scan.get("last_terminal"),
                        "blocked_line": block_line,
                        "stop_reason": "blocked",
                        "business_terminal": "blocked",
                        "harness_pass": 0,
                        "hold_seconds_requested": hold_on_block,
                        "hold_started_local": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                        "hold_deadline_local": time.strftime(
                            "%Y-%m-%dT%H:%M:%S%z",
                            time.localtime(time.time() + max(0.0, hold_limit - time.monotonic()))),
                        "hold_deadline_monotonic": hold_limit,
                        "hold_release_file": str(hold_release_file) if hold_release_file else "",
                        "note": "bounded visual-observation hold only; the business terminal remains blocked",
                    }
                    write_json(hold_path, hold_summary)
                    hold_end_reason = "hold_timeout"
                    while time.monotonic() < hold_limit:
                        if hold_release_file is not None and hold_release_file.is_file():
                            hold_end_reason = "release_file"
                            break
                        if kernel32.WaitForSingleObject(pi.hProcess, 0) != WAIT_TIMEOUT:
                            hold_end_reason = "process_exited"
                            break
                        hold_mem = fcb0.mem_status()
                        hold_sys = system_memory_mib() if (commit_gate or commit_floor) else {}
                        hold_commit = (
                            hold_sys.get("system_commit_limit_mib", 0)
                            - hold_sys.get("system_commit_used_mib", 0)
                            if hold_sys else None
                        )
                        if (hold_mem["free_mib"] < ram_floor
                                or (commit_floor and (hold_commit is None or hold_commit < commit_floor))):
                            hold_end_reason = "resource_guard"
                            break
                        time.sleep(0.5)
                    hold_summary.update({
                        "state": "finished",
                        "hold_end_reason": hold_end_reason,
                        "hold_elapsed_s": round(time.monotonic() - hold_started, 3),
                        "hold_ended_local": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                        "process_alive_at_hold_end": 1 if kernel32.WaitForSingleObject(pi.hProcess, 0) == WAIT_TIMEOUT else 0,
                        "business_terminal_unchanged": "blocked",
                        "harness_pass": 0,
                    })
                    write_json(hold_path, hold_summary)
                break
            if scan["stopped"]:
                stop_reason = "stopped_without_natural"
                break

            wait = kernel32.WaitForSingleObject(pi.hProcess, 0)
            if wait != WAIT_TIMEOUT:
                stop_reason = "process_exited_after_start"
                break
            time.sleep(0.25)
        else:
            stop_reason = "timeout"
    finally:
        if r3_capture_marker_seen.is_set():
            wait_for_r3_capture_settlement("main_finally")
        if deadline_timer is not None:
            deadline_timer.cancel()
            deadline_timer.join(timeout=R3_CAPTURE_SETTLEMENT_GRACE_SECONDS + 6.0)
        if not final_captured and main_hwnd and time.monotonic() < deadline:
            final_captured = True
            try:
                cap = invoke_capture("final", capture_ids["final"], main_hwnd, main_record)
                write_json(evidence / "final-capture.json", cap)
            except Exception:
                pass
        actual_now = ""
        try:
            buf = ctypes.create_unicode_buffer(32768)
            size = ctypes.c_uint32(len(buf))
            if kernel32.QueryFullProcessImageNameW(pi.hProcess, 0, buf, ctypes.byref(size)):
                actual_now = buf.value
        except Exception:
            actual_now = ""
        try:
            c2 = helper._FILETIME()
            e2 = helper._FILETIME()
            k2 = helper._FILETIME()
            u2 = helper._FILETIME()
            if kernel32.GetProcessTimes(pi.hProcess, ctypes.byref(c2), ctypes.byref(e2),
                                        ctypes.byref(k2), ctypes.byref(u2)):
                creation_exit = helper._filetime_to_int(c2)
        except Exception:
            creation_exit = None
        identity_exit_ok = bool(actual_now.lower() in (str(runtime_exe).lower(), exe_resolved.lower())
                                and creation is not None and creation_exit == creation)
        if deadline_enforcement.get("termination_confirmed"):
            terminated = True
            stop_reason = "timeout_deadline_terminated"
        elif identity_exit_ok:
            requested = bool(kernel32.TerminateProcess(pi.hProcess, 9))
            wait_result = kernel32.WaitForSingleObject(pi.hProcess, 5000) if requested else WAIT_TIMEOUT
            confirmed = wait_result == WAIT_OBJECT_0
            time.sleep(0.5)
            terminated = confirmed
            if time.monotonic() >= owned_deadline_monotonic:
                deadline_enforcement["triggered"] = True
                deadline_enforcement.setdefault("triggered_monotonic_s", round(time.monotonic(), 6))
                deadline_enforcement["identity_verified"] = True
                deadline_enforcement["termination_requested"] = requested
                deadline_enforcement["termination_confirmed"] = confirmed
                deadline_enforcement["reason"] = (
                    "deadline_terminated_main_cleanup" if confirmed
                    else "deadline_termination_unconfirmed_main_cleanup"
                )
                if confirmed:
                    stop_reason = "timeout_deadline_terminated"
        else:
            stop_reason = "identity_mismatch_not_terminated"
        code = _DWORD(0)
        kernel32.GetExitCodeProcess(pi.hProcess, ctypes.byref(code))
        exit_code = int(code.value)
        mute_stop.set()
        if mute_thread is not None:
            mute_thread.join(timeout=2.0)

    r3_capture_stop.set()
    if r3_capture_thread is not None:
        r3_capture_thread.join(timeout=21.0)
        if r3_capture_thread.is_alive():
            publish_r3_capture({"state": "capture_worker_join_timeout"})
    with r3_capture_lock:
        r3_restore_window_capture = dict(r3_restore_window_capture)

    log_path = console_log_path()
    raw = log_path.read_bytes() if log_path.is_file() else b""
    text = fcb0.decode_log(raw) if raw else ""
    scan = scan_console(text)
    tvp_after = fcb0.tvp_processes()
    log_sha = hashlib.sha256(raw).hexdigest() if raw else ""
    chain = [
        "[RUN] run=%s pid=%s creation=%s game=%s" % (args.run, pid, creation, game),
        "[SOURCE] scene=%s source_sha=%s entry_offset=%s" % (
            recipe.get("scene", {}).get("source_id", ""),
            recipe.get("scene", {}).get("source_sha256", ""),
            recipe.get("scene", {}).get("entry_offset", "")),
        "[SOURCE_LOG] path=%s bytes=%d sha256=%s" % (str(log_path), len(raw), log_sha),
    ]
    for line in scan["cross_source_switch_lines"]:
        chain.append(line[:500])
    for line in scan["statuses"]:
        chain.append("[STATUS] terminal=%s code=%s offset=%s harness=%s scene_complete=%s" % (
            line["terminal"], line["code"], line["offset"], line["harness"], line["scene_complete"]))
    for line in scan["block_lines"]:
        chain.append("[BLOCK] " + line[:500])
    for line in text.splitlines():
        if "[RTF][TEXT]" in line or "[K09][TEXT_IDENTITY]" in line:
            chain.append(line[:500])
        elif "[AUDIO] voice" in line or "[AUDIO] bgm" in line or "[AUDIO] se" in line:
            chain.append(line[:500])
    (evidence / "chain.log").write_text("\n".join(chain) + ("\n" if chain else ""), encoding="utf-8", newline="\n")
    (evidence / "krkr.console.log").write_bytes(raw)

    natural = 1 if (scan["natural_eof"] and not scan["blocked"]) else 0
    choice = 1 if scan["choice_pending"] else 0
    scene_complete = 1 if (natural and scan["scene_complete_flag"] == 1) else 0
    if audio_thread is not None:
        audio_thread.join(timeout=max(10.0, duration + 10.0))
        audio_capture_state["thread_alive"] = 1 if audio_thread.is_alive() else 0
    write_json(evidence / "audio-capture.json", audio_capture_state)
    target_9203 = 1 if scan["target_9203_seen"] else 0
    identity_ok = 1 if (identity_start and identity_exit_ok) else 0
    terminal_outcome = 1 if (natural or choice or scan["blocked"] or stop_reason.startswith("process_exited")) else 0
    harness_pass = 1 if (identity_ok and target_9203 and terminal_outcome and not scan["blocked"]) else 0
    receipt = {
        "schema": "r-m1-scene-run-receipt/1",
        "state": "finished",
        "thread": "Apeiria thread 148",
        "run": args.run,
        "recipe": str(recipe_path),
        "recipe_sha256": sha(recipe_path),
        "candidate_preflight": {
            "path": str(evidence / "preflight.json"),
            "sha256": sha(evidence / "preflight.json"),
            "meaning": "candidate_checks in this prelaunch file record actual module file hashes before CreateProcessW",
        },
        "candidate_root": str(candidate_root),
        "game": str(game),
        "runtime_exe": str(runtime_exe),
        "startup": str(startup),
        "pid": pid,
        "creation_time": creation,
        "creation_time_at_exit": creation_exit,
        "actual_exe": actual_exe,
        "actual_exe_at_exit": actual_now,
        "argv": argv,
        "argv_observed": observed_argv,
        "argv_match": argv_match,
        "identity_start_ok": 1 if identity_start else 0,
        "identity_exit_ok": 1 if identity_exit_ok else 0,
        "identity_ok": identity_ok,
        "desktop": desktop_name,
        "desktop_isolation": {
            "mode": args.desktop,
            "desktop_name_created": desktop_name,
            "actual_desktop_name": "unknown",
            "actual_desktop_name_reason": "runner creates/opens the named desktop and enumerates it; it does not query the child thread desktop",
            "owned_hwnd_found": 1 if main_hwnd else 0,
            "owned_identity": {"pid": pid, "creation_time": creation,
                               "actual_exe": actual_exe, "main_hwnd": main_hwnd},
            "input_source": (
                "RNP-owned continuation; no runner clicks"
                if int(recipe.get("rnp_continuation_owns_inputs", 0) or 0) == 1
                else "PostMessageW to owned hwnd only; harness keyboard injection disabled"
            ),
            "keyboard_input_injected": 0,
            "send_input_called": 0,
            "switch_desktop_called": 0,
            "desktop_closed": "pending",
            "get_async_key_state_isolated": "unknown",
        },
        "started_at": started_at,
        "ended_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "stop_reason": stop_reason,
        "deadline_enforcement": dict(deadline_enforcement),
        "phase_enforcement": dict(phase_enforcement),
        "hold_on_block_s": hold_on_block,
        "hold_release_file": str(hold_release_file) if hold_release_file else "",
        "hold_on_block": hold_summary,
        "stop_on_rnp_result": stop_on_rnp,
        "rnp_result": {
            "capture_ok": scan.get("rnp_capture_ok", 0),
            "capture_fail": scan.get("rnp_capture_fail", 0),
            "restore_ok": scan.get("rnp_restore_ok", 0),
            "restore_fail": scan.get("rnp_restore_fail", 0),
        },
        "resource_mode": resource_mode,
        "terminated_by_harness": 1 if terminated else 0,
        "exit_code": exit_code,
        "timeout_s": timeout,
        "interval_s": interval,
        "inputs_total": len(inputs),
        "inputs": inputs,
        "ram_gate_mib": gate,
        "ram_floor_mib": ram_floor,
        "ram_floor_confirm_samples": ram_floor_confirm_samples,
        "ram_emergency_floor_mib": ram_emergency_floor,
        "ram_gate_commit_headroom_mib": commit_gate,
        "ram_floor_commit_headroom_mib": commit_floor,
        "input_contract": preflight["input_contract"],
        "commit_gate_ok": commit_gate_ok,
        "guard_stop_sample": guard_stop_sample,
        "preflight_free_mib": memory["free_mib"],
        "ram_min_free_mib": ram_min,
        "ram_min_free_sample": ram_min_free_sample,
        "ram_samples": ram_samples,
        "other_game_count_before": len(procs),
        "tvp_processes_before": procs,
        "tvp_processes_after": tvp_after,
        "tvp_left": 1 if pid in tvp_after else 0,
        "owner_left_running": 1 if pid in tvp_after else 0,
        "mute_events": mute_events,
        "mute_session_muted": any(e.get("ok") is True and e.get("muted", 0) >= 1 for e in mute_events),
        "audio_on": audio_capture_state["audio_on"],
        "audio_capture": audio_capture_state,
        "window_capture_mode": window_capture_mode,
        "r3_restore_window_capture": r3_restore_window_capture,
        "screenshots": screenshots,
        "direct_screenshots": direct_screenshots,
        "main_window": main_record,
        "scan": scan,
        "source_log": {"path": str(log_path), "bytes": len(raw), "sha256": log_sha},
        "target_9203": target_9203,
        "cross_source_switch": 1 if scan["cross_source_switch_lines"] else 0,
        "natural_eof": natural,
        "choice_pending": choice,
        "scene_complete": scene_complete,
        "harness_pass": harness_pass,
        "full_scene": 0,
        "human_av": 0,
        "m1": 0,
        "legal_initial_state": int(recipe.get("initial_state", {}).get("legal_initial_state", 0)),
        "initial_state": recipe.get("initial_state", {}),
        "initial_state_runtime_consumption": scan["initial_state_consumption"],
        "claims": {
            "actual_run": 1,
            "captured_newgame_payload_consumed": (
                scan["initial_state_consumption"]["source_payload_consumed"]
                if scan["initial_state_consumption"] else 0),
            "captured_newgame_consumer_complete_for_executed_prefix": (
                scan["initial_state_consumption"]["consumer_initial_state_complete"]
                if scan["initial_state_consumption"] else 0),
            "source_target_9203_consumed": target_9203,
            "source_crossed_to_next_scene": 1 if scan["cross_source_switch_lines"] else 0,
            "source_natural_eof": natural,
            "source_choice_pending": choice,
            "scene_complete": scene_complete,
            "harness_pass": harness_pass,
            "human_av": 0,
            "m1": 0,
        },
        "non_claims": [
            "No human AV: machine capture only (audio_on=%d); the audible/manual check is separate." % audio_capture_state["audio_on"],
            "No M1 pass: source-consumption status is scoped to the executed prefix and does not establish a natural scene end or full route.",
            "The assembled wrapper retains origin=observed_partial, so the full-world legal initial-state gate remains 0 even when captured payload reads are verified.",
            "No full-route or four-version claim.",
        ],
        "one_shot": True,
        "slot_consumed": 1,
        "no_more_auto_launch": True,
    }
    write_json(evidence / "receipt.json", receipt)
    write_json(run_dir / "run-receipt.json", receipt)
    write_json(Path(recipe["run_root"]).parent / ("dsh-runtime-no-more-%s.json" % args.run), {
        "schema": "dsh-runtime-no-more/1",
        "thread": "Apeiria thread 148",
        "label": args.run,
        "state": "finished",
        "no_more": True,
        "actual_start": True,
        "own_process_running": False,
        "written_at": receipt["ended_at"],
        "game_pid": pid,
        "raw_getprocesstimes_filetime": str(creation),
        "tvp_left": receipt["tvp_left"],
        "owner_left_running": receipt["owner_left_running"],
        "one_shot": True,
        "no_automatic_relaunch": True,
        "candidate": str(candidate_root),
    })
    owned_final = dict(owned)
    owned_final.update({
        "state": (
            "deadline_terminated" if deadline_enforcement.get("termination_confirmed")
            else "finished" if identity_exit_ok else "identity_mismatch"
        ),
        "creation_time_at_exit": creation_exit,
        "actual_exe_at_exit": actual_now,
        "identity_exit_ok": 1 if identity_exit_ok else 0,
        "tvp_processes_after": tvp_after,
        "tvp_left": receipt["tvp_left"],
        "owner_left_running": receipt["owner_left_running"],
        "ended_at": receipt["ended_at"],
    })
    write_json(run_dir / "owned-process.json", owned_final)
    kernel32.CloseHandle(pi.hThread)
    kernel32.CloseHandle(pi.hProcess)
    desktop_closed = 1 if user32.CloseDesktop(desktop) else 0
    receipt["desktop_isolation"]["desktop_closed"] = desktop_closed
    write_json(evidence / "receipt.json", receipt)
    write_json(run_dir / "run-receipt.json", receipt)
    owned_final["desktop_closed"] = desktop_closed
    owned_final["desktop_isolation"] = receipt["desktop_isolation"]
    write_json(run_dir / "owned-process.json", owned_final)
    print(json.dumps({
        "ok": True,
        "run": args.run,
        "pid": pid,
        "creation_time": creation,
        "desktop_closed": desktop_closed,
        "stop_reason": stop_reason,
        "target_9203": target_9203,
        "cross_source_switch": receipt["cross_source_switch"],
        "natural_eof": natural,
        "choice_pending": choice,
        "scene_complete": scene_complete,
        "harness_pass": harness_pass,
        "text_events": scan["text_events"],
        "voice_events": scan["voice_events"],
        "bgm_events": scan["bgm_events"],
        "se_events": scan["se_events"],
        "input_orig_exception": scan["input_orig_exception"],
        "source_sha_mismatch": scan["source_sha_mismatch"],
        "block_lines": len(scan["block_lines"]),
        "screenshots": len(screenshots),
        "direct_screenshots": len(direct_screenshots),
        "out": str(run_dir),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
