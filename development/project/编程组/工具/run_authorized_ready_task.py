#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Thin launcher / receipt connector for an already-authorized fixed ready task.

The input is an existing fixed command array, not a new business contract:
  * a thread ready-request JSON with a top-level "command" array
    (schema apeiria-thread-ready-request/1), or
  * an owner plan JSON with a named command array (for example
    command_check / command_foreground), or
  * one item from the mature four-version queue whose state is "ready".

The connector only performs the missing link between that ready input and the
existing runner: one process start, an immediate owned-process receipt, a
terminal receipt as soon as the process exits, and a one-command status read.
It does not start a game itself, does not implement a scene/business result, does
not replace the runner's RAM/owned/deadline guards, and does not create a
resident service or a second scheduler.

Commands:
  validate   parse/preflight only; never starts a process
  run        start once; write owned immediately and terminal at exit
             (without --execute it is equivalent to validate)
  status     read the control directory and the runner's own receipt; no start

A run is deliberately one-shot: an existing control directory containing
dispatch/owned/terminal receipts is refused.  Use a new control directory for a
new attempt; this avoids silent replay of an old run.
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wintypes
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(r"E:\ZCode Workspace\Galgame")
D_BORROW = Path(r"D:\E盘暂存\codex借用")
ALLOWED_ROOTS = (ROOT, D_BORROW)
CREATE_NO_WINDOW = 0x08000000
STILL_ACTIVE = 259
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
SYNCHRONIZE = 0x00100000

SCHEMA_DISPATCH = "apeiria-authorized-ready-task-dispatch/1"
SCHEMA_OWNED = "apeiria-authorized-ready-task-owned/1"
SCHEMA_LIVE = "apeiria-authorized-ready-task-live/1"
SCHEMA_TERMINAL = "apeiria-authorized-ready-task-terminal/1"
SCHEMA_STATUS = "apeiria-authorized-ready-task-status/1"

NON_CLAIMS = [
    "connection receipt only; the runner's own receipt is the business result",
    "no scene/AV/story pass is promoted by this wrapper",
    "no game is started directly by this wrapper; the runner owns the game process",
]


class Refusal(Exception):
    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code = code
        self.detail = detail


def now_local() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="milliseconds")


def read_json(path: Path):
    with path.open("r", encoding="utf-8-sig") as stream:
        return json.load(stream)


def _is_publish_transient(exc: OSError) -> bool:
    if isinstance(exc, PermissionError):
        return True
    if getattr(exc, "winerror", None) in (5, 32, 33):
        return True
    return getattr(exc, "errno", None) in (1, 11, 13, 16)


def write_json(path: Path, value, attempts: int = 20, critical: bool = True) -> bool:
    """Publish JSON via a same-directory temp + os.replace.

    On Windows a concurrent reader (for example the rolling outbox reader) can
    temporarily make os.replace fail with WinError 5/32/33.  Retry the atomic
    publish instead of aborting the whole connector; advisory live-state writes
    are allowed to drop after the retry budget, while terminal receipts have a
    longer budget and a recovery filename fallback.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp." + str(os.getpid()))
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8", newline="\n")
    delay = 0.02
    last_error = None
    for attempt in range(max(1, int(attempts))):
        try:
            os.replace(tmp, path)
            return True
        except OSError as exc:
            last_error = exc
            if not _is_publish_transient(exc) or attempt >= attempts - 1:
                break
            time.sleep(delay)
            delay = min(0.5, delay * 1.5)
    try:
        tmp.unlink(missing_ok=True)
    except OSError:
        pass
    if critical:
        assert last_error is not None
        raise last_error
    return False


def write_live_state(control_dir: Path, live: dict, attempts: int = 10) -> bool:
    """Advisory live-state publish must never kill the terminal writer."""
    ok = write_json(control_dir / "live-state.json", live,
                    attempts=attempts, critical=False)
    if not ok:
        live["publish_errors"] = int(live.get("publish_errors", 0)) + 1
    return ok


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except (ValueError, OSError):
        return False


def assert_allowed(path: Path, label: str) -> None:
    if not any(is_within(path, root) for root in ALLOWED_ROOTS):
        raise Refusal("E_PATH_OUTSIDE",
                      "%s is outside the project root and the authorized D borrow root: %s"
                      % (label, path))


def split_windows_command_line(raw: str) -> list[str]:
    """Split a Windows command line using the MS C runtime quoting rules.

    The mature queue stores its command as one already-quoted string.  We only
    split that existing string; we never re-quote or reorder it.
    """
    args: list[str] = []
    current: list[str] = []
    in_quotes = False
    index = 0
    length = len(raw)
    while index < length:
        char = raw[index]
        if char == "\\":
            slashes = 0
            while index < length and raw[index] == "\\":
                slashes += 1
                index += 1
            if index < length and raw[index] == '"':
                current.append("\\" * (slashes // 2))
                if slashes % 2 == 0:
                    in_quotes = not in_quotes
                else:
                    current.append('"')
                index += 1
            else:
                current.append("\\" * slashes)
            continue
        if char == '"':
            if in_quotes and index + 1 < length and raw[index + 1] == '"':
                current.append('"')
                index += 2
                continue
            in_quotes = not in_quotes
            index += 1
            continue
        if char in " \t" and not in_quotes:
            if current:
                args.append("".join(current))
                current = []
            index += 1
            continue
        current.append(char)
        index += 1
    if current:
        args.append("".join(current))
    return args


def resolve_launcher(argv: list[str]) -> tuple[list[str], dict]:
    """Resolve the py.exe launcher to its real interpreter.

    py.exe exits after spawning the real Python process, so using its PID as the
    owned runner would produce a false early terminal.  The replacement is only
    the launcher token; the script and all arguments are unchanged.
    """
    if not argv:
        raise Refusal("E_INPUT", "command array is empty")
    first = Path(argv[0])
    if first.name.casefold() not in ("py.exe", "py"):
        return list(argv), {}
    candidates = [argv[0]]
    which_py = shutil.which("py")
    if which_py:
        candidates.append(which_py)
    resolved = ""
    for candidate in candidates:
        try:
            completed = subprocess.run(
                [candidate, "-3", "-c", "import sys; print(sys.executable)"],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=15, creationflags=CREATE_NO_WINDOW)
        except (OSError, subprocess.TimeoutExpired):
            continue
        lines = [line.strip() for line in completed.stdout.splitlines() if line.strip()]
        if completed.returncode == 0 and lines and Path(lines[-1]).is_file():
            resolved = lines[-1]
            break
    if not resolved:
        for name in ("python.exe", "python"):
            found = shutil.which(name)
            if found:
                resolved = found
                break
    if not resolved:
        raise Refusal("E_PREFLIGHT", "cannot resolve py.exe to a real Python interpreter")
    executed = [resolved] + list(argv[1:])
    removed = []
    while len(executed) > 1 and re.match(r"^-(?:2|3)(?:\.\d+)?(?:-64)?$", executed[1]):
        removed.append(executed.pop(1))
    return executed, {
        "from": argv[:1] + removed,
        "to": resolved,
        "reason": "py.exe exits before its child; exact runner ownership needs the interpreter PID",
    }


def find_arg(argv: list[str], names: tuple[str, ...]) -> str:
    for index, token in enumerate(argv):
        for name in names:
            if token == name and index + 1 < len(argv):
                return argv[index + 1]
            if token.startswith(name + "="):
                return token.split("=", 1)[1]
    return ""


def parse_timeout(argv: list[str], default: int = 1800) -> int:
    raw = find_arg(argv, ("--timeout", "--max-seconds"))
    try:
        value = int(float(raw))
    except (TypeError, ValueError):
        return default
    return value if value > 0 else default


def process_facts(pid: int) -> dict:
    """Return exact creation FILETIME and liveness for a PID."""
    if os.name != "nt":
        return {"pid": pid, "alive": False, "creation_filetime_exact": ""}
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel32.GetExitCodeProcess.restype = wintypes.BOOL
    kernel32.GetProcessTimes.argtypes = [
        wintypes.HANDLE, ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME), ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME)]
    kernel32.GetProcessTimes.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = kernel32.OpenProcess(
        PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, False, int(pid))
    if not handle:
        return {"pid": pid, "alive": False, "creation_filetime_exact": ""}
    try:
        code = wintypes.DWORD()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return {"pid": pid, "alive": False, "creation_filetime_exact": ""}
        creation = wintypes.FILETIME()
        exit_time = wintypes.FILETIME()
        kernel = wintypes.FILETIME()
        user = wintypes.FILETIME()
        raw = ""
        if kernel32.GetProcessTimes(handle, ctypes.byref(creation), ctypes.byref(exit_time),
                                    ctypes.byref(kernel), ctypes.byref(user)):
            raw = str((int(creation.dwHighDateTime) << 32) | int(creation.dwLowDateTime))
        return {"pid": int(pid), "alive": code.value == STILL_ACTIVE,
                "creation_filetime_exact": raw}
    finally:
        kernel32.CloseHandle(handle)


def owned_alive(owned: dict) -> bool:
    try:
        pid = int(owned.get("pid"))
    except (TypeError, ValueError):
        return False
    expected = str(owned.get("creation_filetime_exact") or "")
    facts = process_facts(pid)
    if not facts.get("alive"):
        return False
    return not expected or str(facts.get("creation_filetime_exact")) == expected


def tail_text(path: Path, max_bytes: int = 65536) -> str:
    if not path.is_file():
        return ""
    try:
        size = path.stat().st_size
        with path.open("rb") as stream:
            if size > max_bytes:
                stream.seek(size - max_bytes)
            data = stream.read()
    except OSError:
        return ""
    if data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    return data.decode("utf-8", errors="replace")


def extract_owned(data) -> dict | None:
    if not isinstance(data, dict):
        return None
    obj = data.get("owned_process")
    if not isinstance(obj, dict):
        obj = data
    pid = obj.get("pid")
    if not pid:
        return None
    creation = (obj.get("creation_filetime_exact")
                or obj.get("original_creation_filetime_decimal")
                or obj.get("original_filetime")
                or obj.get("creation_filetime_raw")
                or obj.get("creation_filetime")
                or obj.get("creation_time") or "")
    return {
        "pid": int(pid),
        "creation_filetime_exact": str(creation),
        "exe": str(obj.get("actual_exe") or obj.get("executable") or obj.get("exe") or ""),
        "argv": obj.get("argv") if isinstance(obj.get("argv"), list) else [],
    }


def _compact_event_stop(value) -> dict | str | None:
    if isinstance(value, dict):
        block = value.get("block") if isinstance(value.get("block"), dict) else {}
        return {
            "kind": value.get("kind"),
            "timestamp": value.get("timestamp"),
            "line": value.get("line"),
            "code": block.get("code"),
            "offset": block.get("offset"),
            "message": block.get("message"),
            "line_text": str(value.get("line_text") or "")[:300],
        }
    if isinstance(value, str):
        return value[:300]
    return None


def summarize_receipt(data) -> dict:
    if not isinstance(data, dict):
        return {}
    result = {}
    for key in ("schema", "state", "status", "run_status", "exit_code", "stop_reason",
                "terminal_reason", "duration_sec", "started_at", "ended_at",
                "started_local", "ended_local", "started_at_local", "ended_at_local",
                "pid", "creation_time", "actual_exe", "terminated_by_harness",
                "identity_ok", "target_reached", "owned_process_stopped", "stop_scene",
                "run_error_seen", "scene_body_observed", "done_marker_count", "stop_module",
                "game_exit_code", "inputs_total", "tvp_left", "scene_complete", "harness_pass",
                "natural_eof", "choice_pending", "m1", "legal_initial_state",
                "remaining_tvp_count", "cleanup_ok", "written_at_finished"):
        if key in data:
            result[key] = data[key]
    if isinstance(data.get("tvp_processes_after"), list):
        result["tvp_processes_after_count"] = len(data["tvp_processes_after"])
    stop_detail = data.get("stop_detail")
    if isinstance(stop_detail, dict):
        result["stop_detail"] = {key: stop_detail.get(key) for key in
                                 ("code", "detail", "scene", "next", "source_scene")
                                 if key in stop_detail}
    event_stop = _compact_event_stop(data.get("event_stop"))
    if event_stop:
        result["event_stop"] = event_stop
    cleanup = data.get("cleanup")
    if isinstance(cleanup, dict):
        result["cleanup"] = {key: cleanup.get(key) for key in
                             ("ok", "all_flags_removed", "flags_after",
                              "remaining_tvp_count", "cleanup_ok", "returncode",
                              "desktop_closed", "timed_out")
                             if key in cleanup}
    flags = data.get("flags")
    if isinstance(flags, dict):
        result["flags"] = {
            "all_removed": flags.get("all_removed"),
            "created_count": len(flags.get("created") or [])
            if isinstance(flags.get("created"), list) else None,
            "removed_count": len(flags.get("removed") or [])
            if isinstance(flags.get("removed"), list) else None,
        }
    guard = data.get("guard")
    if isinstance(guard, dict):
        result["guard"] = {key: guard.get(key) for key in
                           ("guard_mib", "min_free_mib", "sampled")
                           if key in guard}
    log_summary = data.get("log_summary")
    if isinstance(log_summary, dict):
        result["log_summary"] = {key: log_summary.get(key) for key in
                                 ("actual_return_903", "actual_return_903_marker",
                                  "parent_body_linked", "parent_body_consumed",
                                  "probe_stop_seen", "wait_count")
                                 if key in log_summary}
    crash = data.get("crash_capture")
    if isinstance(crash, dict):
        result["crash_capture"] = {key: crash.get(key) for key in
                                   ("status", "capture_complete", "returncode",
                                    "first_chance_exceptions_count",
                                    "second_chance_exceptions_count")
                                   if key in crash}
    claims = data.get("claims")
    if isinstance(claims, dict):
        result["runner_claims"] = {key: claims.get(key) for key in list(claims)
                                   if isinstance(claims.get(key), (bool, int, float, str))}
    counts = data.get("counts")
    if isinstance(counts, dict):
        done = counts.get("scene_dones")
        if isinstance(done, list):
            result["scene_done_ids"] = [row.get("id") for row in done
                                        if isinstance(row, dict) and row.get("id")]
        for key in ("scene_switches", "blocks", "errors", "choices", "choice_results"):
            if isinstance(counts.get(key), list):
                result[key + "_count"] = len(counts[key])
        errors = counts.get("errors")
        if isinstance(errors, list):
            result["error_codes"] = [row.get("code") for row in errors
                                     if isinstance(row, dict) and row.get("code")][:10]
    run = data.get("actual_run")
    if not isinstance(run, dict):
        run = data.get("run")
    if isinstance(run, dict):
        for key in ("result", "target_reached", "duration_sec", "last_scene_module",
                    "started_at_local", "ended_at_local", "done_seen"):
            if key in run:
                result[key] = run[key]
    scan = data.get("scan")
    if isinstance(scan, dict):
        for key in ("last_terminal", "last_offset", "text_events", "voice_events"):
            if key in scan:
                result["scan_" + key] = scan[key]
    return result


def business_terminal_from(receipt_info: dict | None) -> dict:
    summary = (receipt_info or {}).get("summary") or {}
    present = bool(receipt_info)
    return {
        "present": present,
        "source": "runner_receipt" if present else "",
        "path": (receipt_info or {}).get("path", ""),
        "sha256": (receipt_info or {}).get("sha256", ""),
        "schema": summary.get("schema", ""),
        "status": summary.get("status"),
        "state": summary.get("state"),
        "stop_reason": summary.get("stop_reason"),
        "terminal_reason": summary.get("terminal_reason"),
        "run_status": summary.get("run_status"),
        "exit_code": summary.get("exit_code"),
        "game_exit_code": summary.get("game_exit_code"),
        "terminated_by_harness": summary.get("terminated_by_harness"),
        "event_stop": summary.get("event_stop"),
        "stop_detail": summary.get("stop_detail"),
        "error_codes": summary.get("error_codes"),
        "cleanup": summary.get("cleanup"),
        "cleanup_returncode": (summary.get("cleanup") or {}).get("returncode")
        if isinstance(summary.get("cleanup"), dict) else None,
        "flags": summary.get("flags"),
        "remaining_tvp_count": summary.get("remaining_tvp_count"),
        "tvp_left": summary.get("tvp_left"),
        "target_reached": summary.get("target_reached"),
        "runner_claims": summary.get("runner_claims"),
        "log_summary": summary.get("log_summary"),
        "business_pass": None,
        "business_pass_basis": "not_evaluated_by_connector",
    }


def receipt_candidates(argv: list[str], output_path: Path | None, control_dir: Path,
                       extra_terminal: tuple[str, ...] = (),
                       extra_owned: tuple[str, ...] = ()) -> tuple[list[Path], list[Path]]:
    receipts: list[Path] = []
    owned: list[Path] = []
    for name in ("--receipt-out", "--receipt", "--terminal-out", "--run-receipt",
                 "--out", "--private-run", "--timeline-out"):
        value = find_arg(argv, (name,))
        if value:
            receipts.append(Path(value))
    for name in ("--owned-out", "--owned-process", "--owned"):
        value = find_arg(argv, (name,))
        if value:
            owned.append(Path(value))
    if output_path is not None:
        receipts.extend([
            output_path / "run-receipt.json",
            output_path / "receipt.json",
            output_path / "private_run.json",
            output_path / "timeline.json",
        ])
        owned.extend([
            output_path / "owned_process.json",
            output_path / "owned-process.json",
        ])
        logs = output_path / "logs"
        if logs.is_dir():
            owned.extend(sorted(logs.glob("*owned*.json"))[:5])
            receipts.extend(sorted(logs.glob("*receipt*.json"))[:5])
    for raw in extra_terminal:
        if raw:
            receipts.append(Path(raw))
    for raw in extra_owned:
        if raw:
            owned.append(Path(raw))
    if (control_dir / "game-owned.json").is_file():
        owned.append(control_dir / "game-owned.json")
    seen_r, seen_o = set(), set()
    receipts = [path for path in receipts
                if path.is_file() and not (str(path) in seen_r or seen_r.add(str(path)))]
    owned = [path for path in owned
             if path.is_file() and not (str(path) in seen_o or seen_o.add(str(path)))]
    return receipts, owned


def discover_receipts(argv: list[str], output_path: Path | None, control_dir: Path,
                      extra_terminal: tuple[str, ...] = (),
                      extra_owned: tuple[str, ...] = ()) -> dict:
    receipts, owned_paths = receipt_candidates(argv, output_path, control_dir,
                                               extra_terminal, extra_owned)
    receipt_info = None
    receipt_data = None
    for path in receipts:
        try:
            data = read_json(path)
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            data = None
        receipt_info = {
            "path": str(path),
            "bytes": path.stat().st_size,
            "mtime_epoch": path.stat().st_mtime,
            "mtime_local": dt.datetime.fromtimestamp(path.stat().st_mtime).astimezone()
                           .isoformat(timespec="milliseconds"),
            "sha256": sha256_file(path),
            "summary": summarize_receipt(data),
        }
        receipt_data = data
        break
    game_owned = None
    for path in owned_paths:
        try:
            candidate = extract_owned(read_json(path))
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            candidate = None
        if candidate:
            game_owned = candidate
            game_owned["receipt_path"] = str(path)
            game_owned["source"] = "owned_file"
            break
    if game_owned is None and isinstance(receipt_data, dict):
        candidate = extract_owned(receipt_data)
        if candidate:
            game_owned = candidate
            game_owned["receipt_path"] = receipt_info["path"] if receipt_info else ""
            game_owned["source"] = "runner_receipt"
    return {"runner_receipt": receipt_info, "game_owned": game_owned}


def _dedupe_paths(paths: list[str]) -> list[str]:
    result: list[str] = []
    seen = set()
    for raw in paths:
        if not isinstance(raw, str) or not raw.strip():
            continue
        key = os.path.normcase(str(Path(raw)))
        if key in seen:
            continue
        seen.add(key)
        result.append(raw)
    return result


def extract_receipt_paths(data) -> dict:
    """Read only the existing path fields used by actual-ready requests.

    Supported shapes are the ones already present in the project: R
    `owned_terminal` (runner_receipt/game_owned_process/evidence_receipt),
    OTA `owned` (path/mirror), `runtime_receipt` (path/mirror) and
    `event_stop`, plus the standard output-root names.
    """
    owned: list[str] = []
    terminal: list[str] = []
    supplemental: list[str] = []
    if not isinstance(data, dict):
        return {"owned_paths": [], "terminal_paths": [], "supplemental_paths": []}

    def add(target: list[str], value) -> None:
        if isinstance(value, str):
            target.append(value)

    owned_terminal = data.get("owned_terminal")
    if isinstance(owned_terminal, dict):
        add(owned, owned_terminal.get("game_owned_process"))
        add(owned, owned_terminal.get("owned"))
        add(owned, owned_terminal.get("owned_process"))
        add(terminal, owned_terminal.get("runner_receipt"))
        add(terminal, owned_terminal.get("terminal"))
        add(terminal, owned_terminal.get("receipt"))
        add(terminal, owned_terminal.get("evidence_receipt"))
    owned_data = data.get("owned")
    if isinstance(owned_data, dict):
        add(owned, owned_data.get("path"))
        add(owned, owned_data.get("mirror"))
    elif isinstance(owned_data, str):
        add(owned, owned_data)
    runtime_receipt = data.get("runtime_receipt")
    if isinstance(runtime_receipt, dict):
        add(terminal, runtime_receipt.get("mirror"))
        add(terminal, runtime_receipt.get("path"))
    elif isinstance(runtime_receipt, str):
        add(terminal, runtime_receipt)
    for key in ("terminal", "terminal_receipt", "run_receipt"):
        add(terminal, data.get(key))
    add(owned, data.get("owned_process"))
    add(supplemental, data.get("event_stop"))
    return {
        "owned_paths": _dedupe_paths(owned),
        "terminal_paths": _dedupe_paths(terminal),
        "supplemental_paths": _dedupe_paths(supplemental),
    }


def source_from_ready_request(path: Path) -> dict:
    data = read_json(path)
    command = data.get("command")
    if not isinstance(command, list) or not command or not all(isinstance(x, str) for x in command):
        raise Refusal("E_INPUT", "ready-request has no complete command string array: %s" % path)
    status = str(data.get("status") or "")
    if status and not status.startswith("ready"):
        raise Refusal("E_NOT_READY", "ready-request status is %r" % status)
    if data.get("not_started") is False:
        raise Refusal("E_NOT_READY", "ready-request says not_started=false; refusing replay")
    window = data.get("window") if isinstance(data.get("window"), dict) else {}
    try:
        duration = int(window.get("duration_s") or parse_timeout(command))
    except (TypeError, ValueError):
        duration = parse_timeout(command)
    output = str(data.get("output") or "")
    try:
        wait_cap = int(window.get("wait_cap_s") or 0)
    except (TypeError, ValueError):
        wait_cap = 0
    paths = extract_receipt_paths(data)
    return {
        "kind": "ready-request",
        "path": str(path),
        "sha256": sha256_file(path),
        "thread": data.get("thread"),
        "issue": data.get("issue"),
        "status": status,
        "request": str(data.get("request") or ""),
        "blocked_by": str(data.get("blocked_by") or ""),
        "owner": str(data.get("owner") or ""),
        "command": list(command),
        "cwd": str(data.get("cwd") or ""),
        "output": output,
        "window_s": max(1, duration),
        "window_wait_cap_s": max(0, wait_cap),
        "owned_paths": paths["owned_paths"],
        "terminal_paths": paths["terminal_paths"],
        "supplemental_paths": paths["supplemental_paths"],
        "checkpoint": data.get("checkpoint") if isinstance(data.get("checkpoint"), dict) else {},
        "must_not": data.get("must_not") if isinstance(data.get("must_not"), list) else [],
        "non_claims": data.get("non_claims") if isinstance(data.get("non_claims"), list) else [],
    }


def source_from_plan(path: Path, command_key: str) -> dict:
    data = read_json(path)
    command = data.get(command_key)
    if not isinstance(command, list) or not command or not all(isinstance(x, str) for x in command):
        raise Refusal("E_INPUT", "plan has no complete %r string array: %s" % (command_key, path))
    status = str(data.get("status") or "")
    if status and not status.startswith("ready"):
        raise Refusal("E_NOT_READY", "plan status is %r" % status)
    output = str(data.get("output") or "")
    window = data.get("window") if isinstance(data.get("window"), dict) else {}
    try:
        wait_cap = int(window.get("wait_cap_s") or data.get("wait_cap_s") or 0)
    except (TypeError, ValueError):
        wait_cap = 0
    paths = extract_receipt_paths(data)
    return {
        "kind": "plan",
        "path": str(path),
        "sha256": sha256_file(path),
        "thread": data.get("thread"),
        "issue": data.get("issue"),
        "status": status,
        "request": str(data.get("request") or command_key),
        "blocked_by": "",
        "owner": str(data.get("owner") or ""),
        "command": list(command),
        "command_key": command_key,
        "cwd": str(data.get("cwd") or ""),
        "output": output,
        "window_s": max(1, parse_timeout(command)),
        "window_wait_cap_s": max(0, wait_cap),
        "owned_paths": paths["owned_paths"],
        "terminal_paths": paths["terminal_paths"],
        "supplemental_paths": paths["supplemental_paths"],
        "checkpoint": data.get("checkpoint") if isinstance(data.get("checkpoint"), dict) else {},
        "must_not": data.get("must_not") if isinstance(data.get("must_not"), list) else [],
        "non_claims": data.get("non_claims") if isinstance(data.get("non_claims"), list) else [],
    }


def source_from_queue(state_dir: Path, queue_id: str, use_check: bool) -> dict:
    queue_path = state_dir / "queue.json"
    if not queue_path.is_file():
        raise Refusal("E_INPUT", "queue.json not found under %s" % state_dir)
    queue = read_json(queue_path)
    items = queue.get("items") if isinstance(queue.get("items"), list) else []
    item = next((row for row in items
                 if isinstance(row, dict) and str(row.get("queue_id")) == queue_id), None)
    if item is None:
        raise Refusal("E_INPUT", "queue item not found: %s" % queue_id)
    if str(item.get("state") or "") != "ready":
        raise Refusal("E_NOT_READY", "queue item %s state is %r"
                      % (queue_id, item.get("state")))
    if item.get("do_not_replay") is True:
        raise Refusal("E_NOT_READY", "queue item %s is marked do_not_replay" % queue_id)
    key = "command_check" if use_check else "command"
    raw = str(item.get(key) or "")
    if not raw.strip():
        raise Refusal("E_INPUT", "queue item %s has no %s" % (queue_id, key))
    command = split_windows_command_line(raw)
    if not command:
        raise Refusal("E_INPUT", "queue item %s command did not split into argv" % queue_id)
    return {
        "kind": "queue-item",
        "path": str(queue_path),
        "sha256": sha256_file(queue_path),
        "item_sha256": sha256_text(json.dumps(item, ensure_ascii=False, sort_keys=True)),
        "queue_id": queue_id,
        "command_key": key,
        "thread": 193,
        "issue": "ISSUE-20261011-02",
        "status": "ready",
        "request": str(item.get("substate") or ""),
        "blocked_by": str(item.get("blocked_reason") or ""),
        "owner": str(item.get("owner") or ""),
        "command": command,
        "command_raw": raw,
        "output": str(item.get("output") or ""),
        "window_s": max(1, parse_timeout(command)),
        "checkpoint": {},
        "must_not": [entry for entry in (item.get("notes") or []) if isinstance(entry, str)],
        "non_claims": ["queue ready is a legal recipe/command state, not a runtime/AV pass"],
    }


def load_source(args) -> dict:
    if args.ready_request:
        return source_from_ready_request(Path(args.ready_request).resolve())
    if args.plan:
        return source_from_plan(Path(args.plan).resolve(), args.command_key)
    if args.queue_item:
        if not args.state_dir:
            raise Refusal("E_INPUT", "--state-dir is required with --queue-item")
        return source_from_queue(Path(args.state_dir).resolve(), args.queue_item,
                                 bool(args.use_check_command))
    raise Refusal("E_INPUT", "provide --ready-request, --plan or --queue-item")


def derive_control_dir(source: dict, args) -> Path:
    if args.control_dir:
        control = Path(args.control_dir).resolve()
    elif source.get("output"):
        control = Path(str(source["output"]) + ".control").resolve()
    else:
        raise Refusal("E_INPUT", "--control-dir is required when the source has no output path")
    assert_allowed(control, "control dir")
    return control


def preflight(source: dict, control_dir: Path, grant_ref: str,
              require_grant: bool) -> dict:
    argv_original = list(source["command"])
    argv, launcher = resolve_launcher(argv_original)
    if require_grant and not grant_ref.strip():
        raise Refusal("E_NO_GRANT", "--execute requires --grant-ref (the node's authorization reference)")
    exe = Path(argv[0])
    if not exe.is_file():
        found = shutil.which(argv[0])
        if not found:
            raise Refusal("E_PREFLIGHT", "executable not found: %s" % argv[0])
        argv[0] = found
        exe = Path(found)
    if not exe.is_file():
        raise Refusal("E_PREFLIGHT", "executable is not a file: %s" % exe)

    candidate_raw = find_arg(argv, ("--candidate",))
    candidate = Path(candidate_raw).resolve() if candidate_raw else None
    if candidate is not None and not candidate.is_dir():
        raise Refusal("E_PREFLIGHT", "candidate directory missing: %s" % candidate)

    output_raw = find_arg(argv, ("--output",))
    command_output = Path(output_raw).resolve() if output_raw else None
    source_output = Path(source["output"]).resolve() if source.get("output") else None
    for label, path in (("runner --output", command_output), ("source output", source_output)):
        if path is None:
            continue
        if path.exists():
            if not path.is_dir() or any(path.iterdir()):
                raise Refusal("E_OUTPUT_NOT_EMPTY",
                              "%s exists and is not empty: %s" % (label, path))
    if command_output is not None and is_within(control_dir, command_output):
        raise Refusal("E_PREFLIGHT", "control dir must not be inside the runner output")
    if command_output is not None and is_within(command_output, control_dir):
        raise Refusal("E_PREFLIGHT", "runner output must not be inside the control dir")

    checkpoint_raw = find_arg(argv, ("--prefix-resume",))
    checkpoint_sha = ""
    checkpoint_sha_ok = None
    expected_checkpoint_sha = ""
    request_checkpoint = source.get("checkpoint") or {}
    if isinstance(request_checkpoint, dict):
        expected_checkpoint_sha = str(request_checkpoint.get("sha256") or "")
        checkpoint_raw = checkpoint_raw or str(request_checkpoint.get("path") or "")
    if checkpoint_raw:
        checkpoint = Path(checkpoint_raw).resolve()
        if not checkpoint.is_file():
            raise Refusal("E_PREFLIGHT", "checkpoint missing: %s" % checkpoint)
        checkpoint_sha = sha256_file(checkpoint)
        arg_sha = find_arg(argv, ("--prefix-resume-sha256",))
        expected = arg_sha or expected_checkpoint_sha
        if expected:
            checkpoint_sha_ok = checkpoint_sha.casefold() == expected.casefold()
            if not checkpoint_sha_ok:
                raise Refusal("E_PREFLIGHT",
                              "checkpoint SHA mismatch: %s != %s" % (checkpoint_sha, expected))

    if control_dir.exists():
        used = [name for name in ("dispatch-request.json", "owned-process.json",
                                  "terminal-receipt.json", "live-state.json")
                if (control_dir / name).is_file()]
        if used:
            raise Refusal("E_CONTROL_USED",
                          "control dir already has %s; use a new control dir for a new attempt"
                          % ", ".join(used))
        if any(control_dir.iterdir()):
            raise Refusal("E_CONTROL_USED",
                          "control dir is not empty; use a new control dir: %s" % control_dir)

    cwd_raw = find_arg(argv, ("--cwd",)) or str(source.get("cwd") or "")
    if cwd_raw:
        cwd = Path(cwd_raw).resolve()
    elif candidate is not None:
        cwd = candidate
    else:
        cwd = ROOT
    if not cwd.is_dir():
        raise Refusal("E_PREFLIGHT", "working directory missing: %s" % cwd)

    timeout_raw = find_arg(argv, ("--timeout", "--max-seconds"))
    try:
        timeout_s = int(float(timeout_raw)) if timeout_raw else int(source.get("window_s") or 1800)
    except (TypeError, ValueError):
        timeout_s = int(source.get("window_s") or 1800)
    window_s = int(source.get("window_s") or timeout_s)
    wait_extra = int(source.get("wait_extra_s") or 60)
    try:
        source_wait_cap = int(source.get("window_wait_cap_s") or 0)
    except (TypeError, ValueError):
        source_wait_cap = 0
    wait_cap_s = source_wait_cap if source_wait_cap > 0 else max(window_s, timeout_s) + wait_extra
    check_tokens = {"check", "--check", "preflight", "--preflight"}
    check_only = any(str(token).casefold() in check_tokens for token in argv[1:])
    return {
        "argv_original": argv_original,
        "argv_executed": argv,
        "launcher_normalization": launcher,
        "cwd": str(cwd),
        "exe": str(exe),
        "candidate": str(candidate) if candidate else "",
        "command_output": str(command_output) if command_output else "",
        "source_output": str(source_output) if source_output else "",
        "owned_paths": list(source.get("owned_paths") or []),
        "terminal_paths": list(source.get("terminal_paths") or []),
        "supplemental_paths": list(source.get("supplemental_paths") or []),
        "checkpoint": str(Path(checkpoint_raw).resolve()) if checkpoint_raw else "",
        "checkpoint_sha256": checkpoint_sha,
        "checkpoint_sha_ok": checkpoint_sha_ok,
        "timeout_s": timeout_s,
        "window_s": window_s,
        "wait_cap_s": wait_cap_s,
        "wait_cap_source": "ready_request" if source_wait_cap > 0 else "computed",
        "check_only": check_only,
        "executable_ready": not check_only,
        "capacity": {},
    }


def compact_started(plan: dict, owned: dict, control_dir: Path) -> dict:
    return {
        "ok": True,
        "status": "started",
        "control_dir": str(control_dir),
        "owned_process": owned,
        "command": plan["argv_executed"],
        "cwd": plan["cwd"],
        "window_s": plan["window_s"],
        "wait_cap_s": plan["wait_cap_s"],
        "model_turns_used": 0,
        "manual_steps": 1,
    }


def start_process(plan: dict, source: dict, grant_ref: str, control_dir: Path) -> tuple:
    control_dir.mkdir(parents=True, exist_ok=True)
    invoked_at = now_local()
    invoked_epoch = time.time()
    dispatch = {
        "schema": SCHEMA_DISPATCH,
        "generated_at": invoked_at,
        "source": {key: value for key, value in source.items() if key != "command"},
        "grant_ref": grant_ref,
        "command": {
            "argv_original": plan["argv_original"],
            "argv_executed": plan["argv_executed"],
            "launcher_normalization": plan["launcher_normalization"],
            "cwd": plan["cwd"],
            "window_s": plan["window_s"],
            "wait_cap_s": plan["wait_cap_s"],
        },
        "control_dir": str(control_dir),
        "output": plan["command_output"] or plan["source_output"],
        "model_turns_used": 0,
        "manual_steps": 1,
        "starts_game_directly": False,
        "runner_owns_game_process": True,
        "non_claims": NON_CLAIMS,
    }
    write_json(control_dir / "dispatch-request.json", dispatch)
    stdout_path = control_dir / "stdout.log"
    stderr_path = control_dir / "stderr.log"
    env = os.environ.copy()
    started_epoch = time.time()
    try:
        with stdout_path.open("w", encoding="utf-8", errors="replace", newline="\n") as out, \
                stderr_path.open("w", encoding="utf-8", errors="replace", newline="\n") as err:
            process = subprocess.Popen(
                plan["argv_executed"], cwd=plan["cwd"], env=env,
                stdout=out, stderr=err, stdin=subprocess.DEVNULL,
                creationflags=CREATE_NO_WINDOW, close_fds=True)
    except OSError as exc:
        failure = {
            "schema": SCHEMA_TERMINAL,
            "final": True,
            "is_terminal": True,
            "generated_at": now_local(),
            "source": dispatch["source"],
            "grant_ref": grant_ref,
            "terminal": {"reason": "spawn_failed", "exit_code": None,
                         "detail": str(exc)[:500], "started_local": invoked_at,
                         "ended_local": now_local()},
            "model_turns_used": 0,
            "no_more": True,
            "non_claims": NON_CLAIMS,
        }
        write_json(control_dir / "terminal-receipt.json", failure)
        raise Refusal("E_SPAWN", "could not start runner: %s" % exc)
    spawn_ms = int((time.time() - started_epoch) * 1000)
    facts = {}
    for _ in range(40):
        facts = process_facts(process.pid)
        if facts.get("creation_filetime_exact"):
            break
        time.sleep(0.05)
    owned = {
        "schema": SCHEMA_OWNED,
        "role": "runner",
        "pid": int(process.pid),
        "creation_filetime_exact": str(facts.get("creation_filetime_exact") or ""),
        "argv": plan["argv_executed"],
        "cwd": plan["cwd"],
        "started_local": invoked_at,
        "started_epoch": started_epoch,
        "deadline_local": (dt.datetime.fromtimestamp(
            started_epoch + plan["window_s"]).astimezone().isoformat(timespec="milliseconds")),
        "window_s": plan["window_s"],
        "wait_cap_s": plan["wait_cap_s"],
        "owned": True,
        "reuse_allowed": False,
        "no_more": False,
    }
    write_json(control_dir / "owned-process.json", owned)
    owned_ms = int((time.time() - started_epoch) * 1000)
    timing = {
        "invoked_at": invoked_at,
        "invoked_epoch": invoked_epoch,
        "spawned_at": dt.datetime.fromtimestamp(started_epoch).astimezone().isoformat(timespec="milliseconds"),
        "spawned_epoch": started_epoch,
        "owned_written_at": now_local(),
        "spawn_ms": spawn_ms,
        "owned_ms": owned_ms,
    }
    live = {
        "schema": SCHEMA_LIVE,
        "updated_local": now_local(),
        "status": "running",
        "runner_alive": True,
        "runner_pid": owned["pid"],
        "runner_creation_filetime_exact": owned["creation_filetime_exact"],
        "game_owned": None,
        "runner_receipt": None,
        "terminal_reason": "",
        "control_dir": str(control_dir),
        "model_turns_used": 0,
    }
    write_live_state(control_dir, live)
    return process, owned, timing, live, stdout_path, stderr_path


def wait_and_receipt(process, plan: dict, source: dict, grant_ref: str,
                     control_dir: Path, owned: dict, timing: dict, live: dict,
                     stdout_path: Path, stderr_path: Path) -> dict:
    output_raw = plan["command_output"] or plan["source_output"]
    output_path = Path(output_raw).resolve() if output_raw else None
    extra_terminal = tuple(plan.get("terminal_paths") or ())
    extra_owned = tuple(plan.get("owned_paths") or ())
    start_mono = time.monotonic()
    exit_code = None
    wait_cap_hit = False
    last_live_write = 0.0
    last_receipt_key = ""
    game_owned = None
    receipt_info = None
    while True:
        exit_code = process.poll()
        found = discover_receipts(plan["argv_executed"], output_path, control_dir,
                                  extra_terminal, extra_owned)
        if found["game_owned"] and found["game_owned"] != game_owned:
            game_owned = found["game_owned"]
            live["game_owned"] = game_owned
            live["updated_local"] = now_local()
            write_live_state(control_dir, live)
            last_live_write = time.monotonic()
        if found["runner_receipt"]:
            key = found["runner_receipt"].get("sha256", "")
            if key != last_receipt_key:
                receipt_info = found["runner_receipt"]
                last_receipt_key = key
                live["runner_receipt"] = receipt_info
                live["business_terminal"] = business_terminal_from(receipt_info)
                live["updated_local"] = now_local()
                write_live_state(control_dir, live)
                last_live_write = time.monotonic()
        if exit_code is not None:
            break
        elapsed = time.monotonic() - start_mono
        if elapsed > plan["wait_cap_s"]:
            wait_cap_hit = True
            break
        if time.monotonic() - last_live_write >= 1.0:
            live["updated_local"] = now_local()
            live["runner_alive"] = owned_alive(owned)
            write_live_state(control_dir, live)
            last_live_write = time.monotonic()
        time.sleep(0.25)
    exit_detected_epoch = time.time()
    exit_detected_at = now_local()
    if exit_code is None:
        exit_code = process.poll()
    # Let the runner flush its own receipt without hiding an early failure.
    # Always refresh once at exit: the last poll may have caught a partial file.
    # Only wait when the command actually names a receipt/output target.
    has_receipt_target = bool(extra_terminal or extra_owned or
                              (output_path is not None and output_path.exists()) or
                              find_arg(plan["argv_executed"],
                                       ("--receipt-out", "--receipt", "--terminal-out",
                                        "--run-receipt", "--owned-out")))
    flush_deadline = time.monotonic() + (2.0 if (exit_code is not None and has_receipt_target) else 0.0)
    last_receipt = receipt_info
    while time.monotonic() < flush_deadline:
        time.sleep(0.1)
        found = discover_receipts(plan["argv_executed"], output_path, control_dir,
                                  extra_terminal, extra_owned)
        if found["game_owned"]:
            game_owned = found["game_owned"]
        if found["runner_receipt"]:
            last_receipt = found["runner_receipt"]
            if found["runner_receipt"].get("summary"):
                receipt_info = found["runner_receipt"]
                break
    if receipt_info is None:
        receipt_info = last_receipt
    terminal_written_epoch = time.time()
    terminal_written_at = now_local()
    alive = owned_alive(owned)
    if wait_cap_hit and exit_code is None:
        is_terminal = False
        reason = "wrapper_wait_cap_runner_still_running"
    elif exit_code == 0:
        is_terminal = True
        reason = "runner_exit_0"
    else:
        is_terminal = True
        reason = "runner_exit_%s" % exit_code
    process_exit_code = exit_code
    if receipt_info and receipt_info.get("summary", {}).get("terminal_reason"):
        reason = str(receipt_info["summary"]["terminal_reason"])
    elif receipt_info and receipt_info.get("summary", {}).get("status"):
        reason = str(receipt_info["summary"]["status"])
    business_terminal = business_terminal_from(receipt_info)
    receipt_to_terminal_ms = None
    if receipt_info and receipt_info.get("mtime_epoch"):
        receipt_to_terminal_ms = int(
            (terminal_written_epoch - float(receipt_info["mtime_epoch"])) * 1000)
    duration_s = round(max(0.0, time.monotonic() - start_mono), 3)
    terminal = {
        "schema": SCHEMA_TERMINAL,
        "final": bool(is_terminal),
        "is_terminal": bool(is_terminal),
        "generated_at": terminal_written_at,
        "source": {key: value for key, value in source.items() if key != "command"},
        "grant_ref": grant_ref,
        "run": {
            "control_dir": str(control_dir),
            "cwd": plan["cwd"],
            "argv": plan["argv_executed"],
            "window_s": plan["window_s"],
            "wait_cap_s": plan["wait_cap_s"],
            "wait_cap_source": plan.get("wait_cap_source", ""),
        },
        "owned": owned,
        "game_owned": game_owned,
        "terminal": {
            "reason": reason,
            "process_exit_code": process_exit_code,
            "exit_code": exit_code,
            "started_local": timing["invoked_at"],
            "ended_local": terminal_written_at,
            "duration_s": duration_s,
            "runner_alive": alive,
            "wait_cap_hit": wait_cap_hit,
        },
        "runner_receipt": receipt_info,
        "business_terminal": business_terminal,
        "business_pass": None,
        "ok_basis": "connector/receipt availability; not a business pass",
        "timing": {
            **timing,
            "exit_detected_at": exit_detected_at,
            "terminal_written_at": terminal_written_at,
            "terminal_write_ms": int((terminal_written_epoch - exit_detected_epoch) * 1000),
            "runner_receipt_to_terminal_ms": receipt_to_terminal_ms,
            "model_turns_used": 0,
            "manual_steps": 1,
        },
        "stdout_log": str(stdout_path),
        "stderr_log": str(stderr_path),
        "stdout_tail": tail_text(stdout_path, 4096),
        "stderr_tail": tail_text(stderr_path, 2048),
        "model_turns_used": 0,
        "manual_steps": 1,
        "no_more": bool(is_terminal),
        "non_claims": NON_CLAIMS,
    }
    terminal["live_publish_errors"] = int(live.get("publish_errors", 0))
    terminal_path = control_dir / "terminal-receipt.json"
    try:
        write_json(terminal_path, terminal, attempts=40)
    except OSError as exc:
        recovery_path = control_dir / "terminal-receipt.recovery.json"
        terminal["recovery"] = {"primary_error": str(exc)[:300],
                                "path": str(recovery_path)}
        write_json(recovery_path, terminal, attempts=20)
    live.update({
        "updated_local": terminal_written_at,
        "status": "terminal" if is_terminal else "wait_cap",
        "runner_alive": alive,
        "game_owned": game_owned,
        "runner_receipt": receipt_info,
        "business_terminal": business_terminal,
        "terminal_reason": reason,
    })
    write_live_state(control_dir, live)
    return terminal


def run_task(args) -> int:
    source = load_source(args)
    source["wait_extra_s"] = max(0, int(args.wait_extra_s or 0))
    control_dir = derive_control_dir(source, args)
    grant_ref = str(args.grant_ref or "")
    plan = preflight(source, control_dir, grant_ref, require_grant=bool(args.execute))
    if args.execute and plan.get("check_only"):
        raise Refusal("E_CHECK_ONLY",
                      "command contains check/preflight; it is preflight only and is not an executable ready run")
    if not args.execute:
        print(json.dumps({
            "ok": True,
            "executed": False,
            "reason": "--execute not supplied; validation only",
            "source": {key: value for key, value in source.items() if key != "command"},
            "command": {
                "argv_original": plan["argv_original"],
                "argv_executed": plan["argv_executed"],
                "launcher_normalization": plan["launcher_normalization"],
                "cwd": plan["cwd"],
                "window_s": plan["window_s"],
                "wait_cap_s": plan["wait_cap_s"],
                "check_only": plan.get("check_only", False),
                "executable_ready": plan.get("executable_ready", True),
            },
            "control_dir": str(control_dir),
            "preflight": {key: value for key, value in plan.items()
                          if key not in ("argv_original", "argv_executed")},
            "model_turns_used": 0,
            "manual_steps": 1,
            "non_claims": NON_CLAIMS,
        }, ensure_ascii=False, indent=2))
        return 0
    process, owned, timing, live, stdout_path, stderr_path = start_process(
        plan, source, grant_ref, control_dir)
    if args.start_only:
        print(json.dumps(compact_started(plan, owned, control_dir),
                         ensure_ascii=False, indent=2))
        return 0
    terminal = wait_and_receipt(process, plan, source, grant_ref, control_dir,
                                owned, timing, live, stdout_path, stderr_path)
    print(json.dumps({
        "ok": bool(terminal["is_terminal"] and terminal["terminal"]["exit_code"] == 0),
        "ok_basis": "connector/process availability; not a business pass",
        "status": "terminal" if terminal["is_terminal"] else "wait_cap",
        "control_dir": str(control_dir),
        "owned_process": terminal["owned"],
        "game_owned": terminal.get("game_owned"),
        "terminal": terminal["terminal"],
        "runner_receipt": (terminal.get("runner_receipt") or {}).get("path", ""),
        "runner_receipt_summary": (terminal.get("runner_receipt") or {}).get("summary", {}),
        "business_terminal": terminal.get("business_terminal"),
        "business_pass": None,
        "timing": terminal["timing"],
        "model_turns_used": 0,
        "manual_steps": 1,
    }, ensure_ascii=False, indent=2))
    if not terminal["is_terminal"]:
        return 3
    return 0 if terminal["terminal"]["exit_code"] == 0 else 2


def paths_from_dispatch(dispatch: dict) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
    source = dispatch.get("source") if isinstance(dispatch.get("source"), dict) else {}
    owned = list(source.get("owned_paths") or [])
    terminal = list(source.get("terminal_paths") or [])
    supplemental = list(source.get("supplemental_paths") or [])
    if (not owned or not terminal) and source.get("path"):
        source_path = Path(str(source["path"]))
        if source_path.is_file():
            try:
                paths = extract_receipt_paths(read_json(source_path))
            except (OSError, json.JSONDecodeError, UnicodeDecodeError):
                paths = {}
            owned = list(paths.get("owned_paths") or []) or owned
            terminal = list(paths.get("terminal_paths") or []) or terminal
            supplemental = list(paths.get("supplemental_paths") or []) or supplemental
    return tuple(owned), tuple(terminal), tuple(supplemental)


def status_run(control_dir: Path) -> int:
    control_dir = control_dir.resolve()
    assert_allowed(control_dir, "control dir")
    dispatch_path = control_dir / "dispatch-request.json"
    if not dispatch_path.is_file():
        print(json.dumps({
            "schema": SCHEMA_STATUS,
            "ok": False,
            "status": "no_dispatch",
            "control_dir": str(control_dir),
        }, ensure_ascii=False, indent=2))
        return 3
    dispatch = read_json(dispatch_path)
    owned_path = control_dir / "owned-process.json"
    owned = read_json(owned_path) if owned_path.is_file() else {}
    terminal_path = control_dir / "terminal-receipt.json"
    if not terminal_path.is_file():
        recovery_path = control_dir / "terminal-receipt.recovery.json"
        if recovery_path.is_file():
            terminal_path = recovery_path
    terminal = read_json(terminal_path) if terminal_path.is_file() else None
    argv = ((dispatch.get("command") or {}).get("argv_executed")
            or (dispatch.get("command") or {}).get("argv_original") or [])
    output = dispatch.get("output") or ""
    output_path = Path(output).resolve() if output else None
    alive = owned_alive(owned) if owned else False
    extra_owned, extra_terminal, extra_supplemental = paths_from_dispatch(dispatch)
    found = discover_receipts(argv, output_path, control_dir,
                              extra_terminal, extra_owned)
    game_owned = found["game_owned"] or (terminal or {}).get("game_owned")
    runner_receipt = found["runner_receipt"] or (terminal or {}).get("runner_receipt")
    business_terminal = business_terminal_from(runner_receipt)
    if not business_terminal.get("present") and isinstance(terminal, dict) \
            and isinstance(terminal.get("business_terminal"), dict):
        business_terminal = terminal["business_terminal"]
    if terminal is not None:
        status = "terminal" if terminal.get("is_terminal") else "wait_cap"
        if alive and terminal.get("is_terminal"):
            status = "terminal_receipt_but_runner_alive"
    elif alive:
        status = "running"
    elif found["runner_receipt"]:
        status = "terminal_from_runner"
    elif owned:
        status = "process_exited_no_runner_receipt"
    else:
        status = "owned_missing"
    payload = {
        "schema": SCHEMA_STATUS,
        "ok": status in ("terminal", "terminal_from_runner"),
        "ok_basis": "connector/receipt availability; not a business pass",
        "status": status,
        "control_dir": str(control_dir),
        "source": dispatch.get("source"),
        "grant_ref": dispatch.get("grant_ref"),
        "owned": owned or None,
        "runner_alive": alive,
        "game_owned": game_owned,
        "runner_receipt": runner_receipt,
        "business_terminal": business_terminal,
        "business_pass": None,
        "terminal": terminal,
        "supplemental_paths": list(extra_supplemental),
        "derived_at": now_local(),
        "stdout_log": str(control_dir / "stdout.log"),
        "stderr_log": str(control_dir / "stderr.log"),
        "stdout_tail": tail_text(control_dir / "stdout.log", 4096),
        "stderr_tail": tail_text(control_dir / "stderr.log", 2048),
        "model_turns_used": 0,
        "non_claims": NON_CLAIMS,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if payload["ok"] else 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    common = argparse.ArgumentParser(add_help=False)
    group = common.add_mutually_exclusive_group(required=True)
    group.add_argument("--ready-request", help="ready-request JSON with a command array")
    group.add_argument("--plan", help="owner plan JSON with a named command array")
    group.add_argument("--queue-item", help="queue_id from the mature four-version queue")
    common.add_argument("--command-key", default="command_foreground",
                        help="plan key for --plan (default command_foreground)")
    common.add_argument("--state-dir", help="queue state dir (with --queue-item)")
    common.add_argument("--use-check-command", action="store_true",
                        help="use the queue item's non-game command_check")
    common.add_argument("--control-dir", help="receipt/control dir; default <output>.control")
    common.add_argument("--grant-ref", default="", help="node authorization reference")
    common.add_argument("--execute", action="store_true",
                        help="actually start once; without it the run is validation only")
    common.add_argument("--start-only", action="store_true",
                        help="start and write owned, then return without waiting for terminal")
    common.add_argument("--wait-extra-s", type=int, default=60,
                        help="extra seconds after the runner timeout before the wrapper wait cap")
    for name in ("validate", "run"):
        sub.add_parser(name, parents=[common])
    status = sub.add_parser("status")
    status.add_argument("--control-dir", required=True)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        if args.command == "status":
            return status_run(Path(args.control_dir))
        return run_task(args)
    except Refusal as exc:
        print(json.dumps({"ok": False, "error": exc.code, "detail": exc.detail},
                         ensure_ascii=False, indent=2))
        return 3
    except (OSError, ValueError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        print(json.dumps({"ok": False, "error": "E_INTERNAL", "detail": str(exc)[:500]},
                         ensure_ascii=False, indent=2))
        return 4


if __name__ == "__main__":
    sys.exit(main())
