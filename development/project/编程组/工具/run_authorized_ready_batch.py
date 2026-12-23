#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Thin rolling executor for a fixed, node-authorized batch manifest.

This is deliberately not a scheduler or a ready-task scanner.  The node hands a
finite manifest of already-authorized tasks:

  {
    "schema": "apeiria-authorized-ready-batch/1",
    "max_parallel": 2,
    "total_tvp_max": 2,
    "stop_file": "<optional existing stop file>",
    "task_tool_sha256": "<optional pin for run_authorized_ready_task.py>",
    "tasks": [
      {"task_id": "t1", "ready_request": "...json",
       "control_dir": "...control", "grant_ref": "...",
       "starts_game": false}
    ]
  }

Each task is executed by the existing run_authorized_ready_task.py.  This tool
only rolls the next task, reads the per-task owned/terminal receipts, and writes
one outbox.  It does not build argv, start a game directly, scan queues, kill
in-flight tasks, or judge business_pass (that stays null).

Commands:
  run       execute a fixed manifest (or --dry-run = preflight only)
"""
from __future__ import annotations

import argparse
import ctypes
import ctypes.wintypes as wintypes
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(r"E:\ZCode Workspace\Galgame")
D_BORROW = Path(r"D:\E盘暂存\codex借用")
GT = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "工具"
PER_TASK = GT / "run_authorized_ready_task.py"
ALLOWED_ROOTS = (ROOT, D_BORROW)
MAX_TOTAL_TVP = 2
CREATE_NO_WINDOW = 0x08000000
CREATE_NEW_PROCESS_GROUP = 0x00000200
SCHEMA_MANIFEST = "apeiria-authorized-ready-batch/1"
SCHEMA_OUTBOX = "apeiria-authorized-ready-batch-outbox/1"
NON_CLAIMS = [
    "batch connector only; per-task runner receipt remains the business result",
    "business_pass is never set true by this connector",
    "no queue scan, no task selection, no argv construction",
]


class BatchError(Exception):
    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code = code
        self.detail = detail


def now_local() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="milliseconds")


def read_json(path: Path):
    with path.open("r", encoding="utf-8-sig") as stream:
        return json.load(stream)


def read_json_shared(path: Path, attempts: int = 20):
    """Read a control JSON without blocking a writer's os.replace.

    Python's normal open does not request FILE_SHARE_DELETE on Windows, so a
    reader can make a concurrent os.replace fail with WinError 5.  The rolling
    outbox must never be the reason the per-task terminal writer aborts.
    """
    if os.name != "nt":
        try:
            return read_json(path)
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            return None
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    generic_read = 0x80000000
    share_all = 0x00000001 | 0x00000002 | 0x00000004
    open_existing = 3
    file_attribute_normal = 0x80
    invalid_handle = ctypes.c_void_p(-1).value
    kernel32.CreateFileW.restype = wintypes.HANDLE
    kernel32.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    kernel32.ReadFile.argtypes = [
        wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    kernel32.ReadFile.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    delay = 0.01
    for attempt in range(max(1, int(attempts))):
        handle = kernel32.CreateFileW(
            str(path), generic_read, share_all, None, open_existing,
            file_attribute_normal, None)
        if not handle or handle == invalid_handle:
            if attempt >= attempts - 1:
                return None
            time.sleep(delay)
            delay = min(0.2, delay * 1.5)
            continue
        chunks = []
        try:
            buffer = ctypes.create_string_buffer(65536)
            read = wintypes.DWORD()
            while True:
                ok = kernel32.ReadFile(handle, buffer, len(buffer),
                                       ctypes.byref(read), None)
                if not ok or read.value == 0:
                    break
                chunks.append(buffer.raw[:read.value])
        finally:
            kernel32.CloseHandle(handle)
        try:
            return json.loads(b"".join(chunks).decode("utf-8-sig"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            if attempt >= attempts - 1:
                return None
            time.sleep(delay)
            delay = min(0.2, delay * 1.5)
    return None


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp." + str(os.getpid()))
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except (ValueError, OSError):
        return False


def assert_allowed(path: Path, label: str) -> None:
    if not any(is_within(path, root) for root in ALLOWED_ROOTS):
        raise BatchError("E_PATH_OUTSIDE",
                         "%s is outside the project root and the authorized D borrow root: %s"
                         % (label, path))


def resolve_path(value: str, base: Path) -> Path:
    path = Path(value)
    if not path.is_absolute():
        path = base / path
    return path.resolve()


def clamp(value, low: int, high: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = high
    return max(low, min(high, number))


def count_tvp() -> dict:
    try:
        import psutil
    except Exception as exc:  # pragma: no cover - environment guard
        return {"count": -1, "pids": [], "error": "psutil missing: %s" % exc}
    pids = []
    for proc in psutil.process_iter(["pid", "name"]):
        try:
            name = (proc.info.get("name") or "").casefold()
            if name in ("tvpwin32.exe", "tvpwin64.exe"):
                pids.append(int(proc.info["pid"]))
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    return {"count": len(pids), "pids": sorted(pids), "error": ""}


def slot_allowed(tvp_count: int, starting_games: int, total_tvp_max: int) -> bool:
    if tvp_count < 0:
        return False
    return tvp_count + starting_games < total_tvp_max


def load_manifest(path: Path, args) -> dict:
    path = path.resolve()
    if not path.is_file():
        raise BatchError("E_MANIFEST_MISSING", str(path))
    data = read_json(path)
    if not isinstance(data, dict) or not isinstance(data.get("tasks"), list) or not data["tasks"]:
        raise BatchError("E_MANIFEST", "manifest has no non-empty tasks list")
    max_parallel = clamp(args.max_parallel or data.get("max_parallel") or 2, 1, MAX_TOTAL_TVP)
    total_tvp_max = clamp(args.total_tvp_max or data.get("total_tvp_max") or MAX_TOTAL_TVP,
                          1, MAX_TOTAL_TVP)
    try:
        max_parallel_clamped = int(data.get("max_parallel") or 0) > MAX_TOTAL_TVP
    except (TypeError, ValueError):
        max_parallel_clamped = False
    try:
        total_tvp_max_clamped = int(data.get("total_tvp_max") or 0) > MAX_TOTAL_TVP
    except (TypeError, ValueError):
        total_tvp_max_clamped = False
    expected_tool_sha = str(args.task_tool_sha256 or data.get("task_tool_sha256") or "")
    if not PER_TASK.is_file():
        raise BatchError("E_TASK_TOOL_MISSING", str(PER_TASK))
    actual_tool_sha = sha256_file(PER_TASK)
    if expected_tool_sha and expected_tool_sha.casefold() != actual_tool_sha.casefold():
        raise BatchError("E_TASK_TOOL_PIN",
                         "per-task tool SHA mismatch: %s != %s" % (actual_tool_sha, expected_tool_sha))
    outbox = resolve_path(args.outbox, Path.cwd()) if args.outbox else (
        path.parent / (path.stem + ".outbox.json"))
    if outbox.exists():
        raise BatchError("E_OUTBOX_USED", "outbox already exists: %s" % outbox)
    run_dir = resolve_path(args.run_dir, Path.cwd()) if args.run_dir else (
        outbox.parent / (outbox.stem + ".run"))
    if run_dir.exists() and any(run_dir.iterdir()):
        raise BatchError("E_RUN_DIR_USED", "run dir is not empty: %s" % run_dir)
    stop_file = ""
    raw_stop = args.stop_file or data.get("stop_file") or ""
    if raw_stop:
        stop_file = str(resolve_path(str(raw_stop), path.parent))
    assert_allowed(outbox, "outbox")
    assert_allowed(run_dir, "run dir")

    tasks = []
    seen_ids = set()
    seen_controls = set()
    seen_outputs = set()
    for index, raw in enumerate(data["tasks"]):
        if not isinstance(raw, dict):
            raise BatchError("E_MANIFEST", "task[%d] is not an object" % index)
        task_id = str(raw.get("task_id") or "task-%02d" % (index + 1))
        if task_id in seen_ids:
            raise BatchError("E_MANIFEST", "duplicate task_id: %s" % task_id)
        seen_ids.add(task_id)
        ready_raw = str(raw.get("ready_request") or "")
        control_raw = str(raw.get("control_dir") or "")
        if not ready_raw or not control_raw:
            raise BatchError("E_MANIFEST",
                             "task %s needs ready_request and control_dir" % task_id)
        ready_request = resolve_path(ready_raw, path.parent)
        control_dir = resolve_path(control_raw, path.parent)
        assert_allowed(control_dir, "task %s control_dir" % task_id)
        control_key = str(control_dir).casefold()
        if control_key in seen_controls:
            raise BatchError("E_MANIFEST", "duplicate control_dir: %s" % control_dir)
        seen_controls.add(control_key)
        output = ""
        if ready_request.is_file():
            try:
                request_data = read_json(ready_request)
                output = str(request_data.get("output") or "")
            except (OSError, json.JSONDecodeError, UnicodeDecodeError):
                output = ""
        if output:
            output_key = str(resolve_path(output, ready_request.parent)).casefold()
            if output_key in seen_outputs:
                raise BatchError("E_MANIFEST", "duplicate task output: %s" % output)
            seen_outputs.add(output_key)
        starts_game = raw.get("starts_game", True)
        if not isinstance(starts_game, bool):
            raise BatchError("E_MANIFEST",
                             "task %s starts_game must be a boolean" % task_id)
        tasks.append({
            "task_id": task_id,
            "ready_request": str(ready_request),
            "control_dir": str(control_dir),
            "grant_ref": str(raw.get("grant_ref") or ""),
            "starts_game": starts_game,
            "starts_game_defaulted": "starts_game" not in raw,
            "status": "pending",
            "preflight": None,
            "owned": None,
            "game_owned": None,
            "terminal": None,
            "business_terminal": None,
            "business_pass": None,
            "started_at": "",
            "ended_at": "",
            "owned_seen_at": "",
            "game_owned_seen_at": "",
            "terminal_seen_at": "",
            "child_pid": None,
            "child_exit_code": None,
            "stdout_log": "",
            "stderr_log": "",
            "error": "",
        })
    return {
        "path": str(path),
        "sha256": sha256_file(path),
        "schema": str(data.get("schema") or ""),
        "max_parallel": max_parallel,
        "total_tvp_max": total_tvp_max,
        "max_parallel_clamped": max_parallel_clamped,
        "total_tvp_max_clamped": total_tvp_max_clamped,
        "stop_file": stop_file,
        "task_tool_sha256_expected": expected_tool_sha,
        "task_tool_sha256_actual": actual_tool_sha,
        "task_tool_pin_ok": (not expected_tool_sha or
                             expected_tool_sha.casefold() == actual_tool_sha.casefold()),
        "outbox": str(outbox),
        "run_dir": str(run_dir),
        "tasks": tasks,
    }


def compact_preflight(payload: dict, returncode: int, stdout_tail: str,
                      stderr_tail: str) -> dict:
    command = payload.get("command") if isinstance(payload.get("command"), dict) else {}
    preflight = payload.get("preflight") if isinstance(payload.get("preflight"), dict) else {}
    return {
        "ok": bool(payload.get("ok")) and returncode == 0,
        "error": str(payload.get("error") or ("connector_exit_%s" % returncode
                                              if returncode else "")),
        "detail": str(payload.get("detail") or "")[:300],
        "check_only": bool(command.get("check_only") or preflight.get("check_only")),
        "executable_ready": bool(command.get("executable_ready",
                                             preflight.get("executable_ready", False))),
        "control_dir": str(payload.get("control_dir") or ""),
        "output": str(preflight.get("source_output") or preflight.get("command_output") or ""),
        "wait_cap_s": command.get("wait_cap_s") or preflight.get("wait_cap_s"),
        "stdout_tail": stdout_tail[-800:],
        "stderr_tail": stderr_tail[-500:],
    }


def per_task_validate(task: dict) -> dict:
    if not task.get("grant_ref"):
        return {"ok": False, "error": "E_NO_GRANT", "check_only": False,
                "executable_ready": False, "detail": "task has no grant_ref"}
    ready = Path(task["ready_request"])
    if not ready.is_file():
        return {"ok": False, "error": "E_READY_REQUEST_MISSING", "check_only": False,
                "executable_ready": False, "detail": str(ready)}
    command = [sys.executable, "-B", "-X", "utf8", str(PER_TASK), "validate",
               "--ready-request", str(ready),
               "--control-dir", str(task["control_dir"])]
    try:
        completed = subprocess.run(command, cwd=str(ROOT), capture_output=True,
                                   text=True, encoding="utf-8", errors="replace",
                                   timeout=60, creationflags=CREATE_NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "error": "E_PREFLIGHT_PROCESS", "check_only": False,
                "executable_ready": False, "detail": str(exc)[:300]}
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        payload = {}
    if not isinstance(payload, dict):
        payload = {}
    result = compact_preflight(payload, completed.returncode,
                               completed.stdout or "", completed.stderr or "")
    if result["check_only"] or not result["executable_ready"]:
        result["ok"] = False
        if result["check_only"]:
            result["error"] = "E_CHECK_ONLY"
    return result


def start_task(task: dict, batch: dict) -> subprocess.Popen:
    task_dir = Path(batch["run_dir"]) / "tasks"
    task_dir.mkdir(parents=True, exist_ok=True)
    stdout_path = task_dir / (task["task_id"] + ".stdout.log")
    stderr_path = task_dir / (task["task_id"] + ".stderr.log")
    out = stdout_path.open("w", encoding="utf-8", errors="replace", newline="\n")
    err = stderr_path.open("w", encoding="utf-8", errors="replace", newline="\n")
    command = [sys.executable, "-B", "-X", "utf8", str(PER_TASK), "run",
               "--ready-request", task["ready_request"],
               "--control-dir", task["control_dir"],
               "--execute",
               "--grant-ref", task["grant_ref"]]
    try:
        proc = subprocess.Popen(command, cwd=str(ROOT), stdin=subprocess.DEVNULL,
                                stdout=out, stderr=err, env=os.environ.copy(),
                                creationflags=CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP,
                                close_fds=True)
    except OSError as exc:
        out.close()
        err.close()
        raise BatchError("E_TASK_START", "task %s could not start: %s"
                         % (task["task_id"], exc)) from exc
    task["status"] = "running"
    task["started_at"] = now_local()
    task["child_pid"] = int(proc.pid)
    task["stdout_log"] = str(stdout_path)
    task["stderr_log"] = str(stderr_path)
    task["_proc"] = proc
    task["_out"] = out
    task["_err"] = err
    return proc


def close_task_handles(task: dict) -> None:
    for key in ("_out", "_err"):
        handle = task.get(key)
        if handle is not None:
            try:
                handle.close()
            except OSError:
                pass
            task[key] = None


def read_control(task: dict) -> dict:
    control = Path(task["control_dir"])
    terminal_path = control / "terminal-receipt.json"
    if not terminal_path.is_file():
        recovery_path = control / "terminal-receipt.recovery.json"
        if recovery_path.is_file():
            terminal_path = recovery_path
    owned = read_json_shared(control / "owned-process.json") if (
        control / "owned-process.json").is_file() else None
    terminal = read_json_shared(terminal_path) if terminal_path.is_file() else None
    live = read_json_shared(control / "live-state.json") if (
        control / "live-state.json").is_file() else None
    return {"owned": owned, "terminal": terminal, "live": live,
            "terminal_path": str(terminal_path) if terminal else ""}


def compact_terminal(terminal: dict) -> dict:
    if not isinstance(terminal, dict):
        return {}
    receipt = terminal.get("runner_receipt") if isinstance(terminal.get("runner_receipt"), dict) else {}
    return {
        "path": str(terminal.get("path") or ""),
        "generated_at": terminal.get("generated_at"),
        "is_terminal": terminal.get("is_terminal"),
        "final": terminal.get("final"),
        "terminal": terminal.get("terminal"),
        "game_owned": terminal.get("game_owned"),
        "business_terminal": terminal.get("business_terminal"),
        "business_pass": terminal.get("business_pass"),
        "runner_receipt": {
            "path": receipt.get("path", ""),
            "sha256": receipt.get("sha256", ""),
            "summary": receipt.get("summary", {}),
        },
    }


def update_task(task: dict, batch: dict) -> bool:
    changed = False
    snapshot = read_control(task)
    owned = snapshot["owned"]
    terminal = snapshot["terminal"]
    live = snapshot["live"]
    if owned and not task.get("owned"):
        task["owned"] = owned
        task["owned_seen_at"] = now_local()
        try:
            task["owned_written_at"] = dt.datetime.fromtimestamp(
                (Path(task["control_dir"]) / "owned-process.json").stat().st_mtime
            ).astimezone().isoformat(timespec="milliseconds")
        except OSError:
            task["owned_written_at"] = ""
        changed = True
    game_owned = None
    business_terminal = None
    if isinstance(terminal, dict):
        game_owned = terminal.get("game_owned")
        business_terminal = terminal.get("business_terminal")
    elif isinstance(live, dict):
        game_owned = live.get("game_owned")
        business_terminal = live.get("business_terminal")
    if game_owned and not task.get("game_owned"):
        task["game_owned"] = game_owned
        task["game_owned_seen_at"] = now_local()
        changed = True
    if business_terminal and task.get("business_terminal") != business_terminal:
        task["business_terminal"] = business_terminal
        changed = True
    if isinstance(terminal, dict):
        compact = compact_terminal(terminal)
        compact["path"] = snapshot.get("terminal_path") or str(
            Path(task["control_dir"]) / "terminal-receipt.json")
        if compact["path"].endswith("terminal-receipt.recovery.json"):
            compact["recovered"] = True
            task["terminal_recovered"] = True
        if task.get("terminal") != compact:
            task["terminal"] = compact
            task["terminal_seen_at"] = now_local()
            task["ended_at"] = terminal.get("generated_at") or now_local()
            task["business_pass"] = terminal.get("business_pass")
            task["status"] = "terminal"
            changed = True
    return changed


def public_task(task: dict) -> dict:
    return {key: value for key, value in task.items()
            if not key.startswith("_")}


def per_task_status(task: dict) -> dict | None:
    control = Path(task["control_dir"])
    if not control.is_dir():
        return None
    command = [sys.executable, "-B", "-X", "utf8", str(PER_TASK), "status",
               "--control-dir", str(control)]
    try:
        completed = subprocess.run(command, cwd=str(ROOT), capture_output=True,
                                   text=True, encoding="utf-8", errors="replace",
                                   timeout=30, creationflags=CREATE_NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired):
        return None
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return None
    return payload if isinstance(payload, dict) else None


def recover_task_from_status(task: dict) -> bool:
    """Use the existing per-task status reader to recover a terminal view.

    This never writes the old control terminal and never restarts the runner.
    """
    status = per_task_status(task)
    if not status:
        return False
    game_owned = status.get("game_owned")
    business_terminal = status.get("business_terminal")
    runner_receipt = status.get("runner_receipt")
    terminal = status.get("terminal")
    if game_owned and not task.get("game_owned"):
        task["game_owned"] = game_owned
    if business_terminal:
        task["business_terminal"] = business_terminal
    if isinstance(terminal, dict):
        compact = compact_terminal(terminal)
        compact["path"] = str(Path(task["control_dir"]) / "terminal-receipt.json")
        compact["recovered"] = True
        task["terminal"] = compact
        task["terminal_recovered"] = True
        task["terminal_seen_at"] = now_local()
        task["ended_at"] = terminal.get("generated_at") or now_local()
        task["business_pass"] = terminal.get("business_pass")
        task["status"] = "terminal_recovered"
        task["error"] = "connector_child_exit_recovered_from_terminal"
        return True
    if runner_receipt and business_terminal:
        task["terminal"] = {
            "path": str(runner_receipt.get("path") or ""),
            "recovered": True,
            "is_terminal": True,
            "terminal": status.get("terminal"),
            "game_owned": game_owned,
            "business_terminal": business_terminal,
            "business_pass": None,
            "runner_receipt": runner_receipt,
        }
        task["terminal_recovered"] = True
        task["terminal_seen_at"] = now_local()
        task["ended_at"] = now_local()
        task["business_pass"] = None
        task["status"] = "terminal_recovered"
        task["error"] = "connector_child_exit_recovered_from_runner_receipt"
        return True
    return False


def build_outbox(batch: dict, status: str, stop_requested: bool, stop_reason: str,
                 tvp: dict) -> dict:
    tasks = [public_task(task) for task in batch["tasks"]]
    counts = {}
    for task in tasks:
        counts[task["status"]] = counts.get(task["status"], 0) + 1
    refused_count = sum(1 for task in tasks if task["status"].startswith("refused"))
    skipped_count = sum(1 for task in tasks if task["status"].startswith("skipped"))
    recovered_count = sum(1 for task in tasks if task["status"] == "terminal_recovered")
    error_count = sum(1 for task in tasks
                      if task["status"].startswith("error")
                      or task["status"].startswith("connector_error"))
    start_tvp = batch.get("tvp_count_at_start", tvp["count"])
    return {
        "schema": SCHEMA_OUTBOX,
        "generated_at": now_local(),
        "status": status,
        "manifest": {"path": batch["path"], "sha256": batch["sha256"],
                     "schema": batch["schema"]},
        "tool": {"per_task": str(PER_TASK),
                 "per_task_sha256": batch["task_tool_sha256_actual"],
                 "per_task_pin_ok": batch["task_tool_pin_ok"],
                 "batch": str(Path(__file__).resolve()),
                 "batch_sha256": sha256_file(Path(__file__).resolve())},
        "limits": {
            "max_parallel": batch["max_parallel"],
            "max_parallel_clamped": batch["max_parallel_clamped"],
            "total_tvp_max": batch["total_tvp_max"],
            "total_tvp_max_clamped": batch["total_tvp_max_clamped"],
            "tvp_count_at_start": start_tvp,
            "tvp_count_now": tvp["count"],
            "tvp_pids_now": tvp["pids"],
            "tvp_count_error": tvp.get("error", ""),
        },
        "stop": {"requested": stop_requested, "reason": stop_reason,
                 "stop_file": batch["stop_file"]},
        "summary": {
            "total": len(tasks),
            "pending": counts.get("pending", 0),
            "validated": counts.get("validated", 0),
            "running": counts.get("running", 0),
            "terminal": counts.get("terminal", 0),
            "recovered": recovered_count,
            "refused": refused_count,
            "skipped": skipped_count,
            "error": error_count,
            "by_status": counts,
        },
        "tasks": tasks,
        "model_turns_used": 0,
        "manual_steps": 1,
        "node_calls_saved": max(0, len(tasks) - 1),
        "business_pass": None,
        "business_pass_basis": "not_evaluated_by_connector",
        "non_claims": NON_CLAIMS,
    }


def write_outbox(batch: dict, status: str, stop_requested: bool, stop_reason: str,
                 tvp: dict) -> dict:
    payload = build_outbox(batch, status, stop_requested, stop_reason, tvp)
    write_json(Path(batch["outbox"]), payload)
    return payload


def task_preflight_status(task: dict, preflight: dict) -> str:
    if preflight.get("ok"):
        return "pending"
    error = str(preflight.get("error") or "")
    if error == "E_CHECK_ONLY":
        return "refused_check_only"
    if error == "E_CONTROL_USED":
        return "skipped_control_used"
    if error == "E_NO_GRANT":
        return "refused_no_grant"
    return "refused"


def run_batch(batch: dict, dry_run: bool = False) -> int:
    tvp = count_tvp()
    batch["tvp_count_at_start"] = tvp["count"]
    if dry_run:
        for task in batch["tasks"]:
            task["preflight"] = per_task_validate(task)
            task["status"] = ("validated" if task["preflight"].get("ok")
                              else task_preflight_status(task, task["preflight"]))
            task["would_start"] = bool(task["preflight"].get("ok")) and (
                not task["starts_game"] or slot_allowed(tvp["count"], 0, batch["total_tvp_max"]))
        payload = write_outbox(batch, "dry_run", False, "", tvp)
        print(json.dumps({"status": "dry_run", "outbox": batch["outbox"],
                          "summary": payload["summary"],
                          "limits": payload["limits"]},
                         ensure_ascii=False, indent=2))
        return 0 if all(task["status"] != "refused" and task["status"] != "error"
                        for task in batch["tasks"]) else 2

    pending = list(batch["tasks"])
    active = []
    stop_requested = False
    stop_reason = ""
    last_write = 0.0
    write_outbox(batch, "running", False, "", tvp)
    try:
        while pending or active:
            if batch["stop_file"] and Path(batch["stop_file"]).is_file():
                if not stop_requested:
                    stop_requested = True
                    stop_reason = "stop_file"
            tvp = count_tvp()
            changed = False
            for task in list(active):
                if update_task(task, batch):
                    changed = True
                proc = task.get("_proc")
                child_done = proc.poll() is not None if proc is not None else True
                if child_done:
                    task["child_exit_code"] = proc.returncode if proc is not None else None
                    close_task_handles(task)
                    if task["status"] != "terminal":
                        update_task(task, batch)
                    if task["status"] == "terminal":
                        active.remove(task)
                        changed = True
                        continue
                    if recover_task_from_status(task):
                        active.remove(task)
                        changed = True
                        continue
                    snapshot = read_control(task)
                    live = snapshot.get("live") if isinstance(snapshot.get("live"), dict) else {}
                    runner_alive = bool(live.get("runner_alive"))
                    if live.get("game_owned") and not task.get("game_owned"):
                        task["game_owned"] = live["game_owned"]
                    task["connector_exit_at"] = now_local()
                    task["runner_alive_at_connector_exit"] = runner_alive
                    task["terminal_missing"] = True
                    if runner_alive:
                        task["status"] = "connector_error_runner_alive"
                        task["error"] = ("connector_exit_without_terminal; "
                                         "runner/game may still be alive; no kill/restart")
                        task["not_game_dead"] = True
                    else:
                        task["status"] = "error"
                        task["error"] = ("connector_exit_without_terminal; "
                                         "runner not observed alive; no terminal")
                    task["ended_at"] = now_local()
                    active.remove(task)
                    changed = True
            if not stop_requested:
                if tvp["count"] < 0:
                    for row in list(pending):
                        if row["starts_game"]:
                            pending.remove(row)
                            row["status"] = "refused"
                            row["error"] = "E_TVP_COUNT_UNKNOWN"
                            row["ended_at"] = now_local()
                            changed = True
                while len(active) < batch["max_parallel"] and pending:
                    starting_games = sum(1 for row in active
                                         if row["starts_game"] and not row.get("game_owned"))
                    chosen = None
                    for index, row in enumerate(pending):
                        if not row["starts_game"] or slot_allowed(
                                tvp["count"], starting_games, batch["total_tvp_max"]):
                            chosen = index
                            break
                    if chosen is None:
                        break
                    task = pending[chosen]
                    preflight = per_task_validate(task)
                    task["preflight"] = preflight
                    if not preflight.get("ok"):
                        pending.pop(chosen)
                        task["status"] = task_preflight_status(task, preflight)
                        task["ended_at"] = now_local()
                        changed = True
                        continue
                    if task["starts_game"] and tvp["count"] < 0:
                        pending.pop(chosen)
                        task["status"] = "refused"
                        task["error"] = "E_TVP_COUNT_UNKNOWN"
                        task["ended_at"] = now_local()
                        changed = True
                        continue
                    try:
                        start_task(task, batch)
                    except BatchError as exc:
                        pending.pop(chosen)
                        task["status"] = "error"
                        task["error"] = "%s: %s" % (exc.code, exc.detail)
                        task["ended_at"] = now_local()
                        changed = True
                        continue
                    pending.pop(chosen)
                    active.append(task)
                    changed = True
            if stop_requested and not active:
                for task in pending:
                    task["status"] = "skipped_user_stop"
                    task["ended_at"] = now_local()
                pending.clear()
                changed = True
            now = time.monotonic()
            if changed or now - last_write >= 1.0:
                write_outbox(batch, "running" if not stop_requested else "user_stop",
                             stop_requested, stop_reason, tvp)
                last_write = now
            if not pending and not active:
                break
            time.sleep(0.25)
    except KeyboardInterrupt:
        stop_requested = True
        stop_reason = "ctrl-c"
        while active:
            tvp = count_tvp()
            changed = False
            for task in list(active):
                if update_task(task, batch):
                    changed = True
                proc = task.get("_proc")
                if proc is not None and proc.poll() is not None:
                    task["child_exit_code"] = proc.returncode
                    close_task_handles(task)
                    active.remove(task)
                    changed = True
            if changed:
                write_outbox(batch, "user_stop", True, stop_reason, tvp)
            time.sleep(0.25)
        for task in pending:
            task["status"] = "skipped_user_stop"
            task["ended_at"] = now_local()
        pending.clear()
        write_outbox(batch, "user_stop", True, stop_reason, tvp)
    final_tvp = count_tvp()
    tasks = batch["tasks"]
    pending_count = sum(1 for task in tasks if task["status"] == "pending")
    running_count = sum(1 for task in tasks if task["status"] == "running")
    refused = sum(1 for task in tasks if task["status"].startswith("refused")
                  or task["status"].startswith("skipped")
                  or task["status"].startswith("error")
                  or task["status"].startswith("connector_error"))
    status = "user_stop" if stop_requested else "completed"
    payload = write_outbox(batch, status, stop_requested, stop_reason, final_tvp)
    print(json.dumps({"status": status, "outbox": batch["outbox"],
                      "summary": payload["summary"], "limits": payload["limits"]},
                     ensure_ascii=False, indent=2))
    if stop_requested:
        return 3
    if pending_count or running_count or refused:
        return 2
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("--manifest", required=True)
    run.add_argument("--outbox", default="")
    run.add_argument("--run-dir", default="")
    run.add_argument("--stop-file", default="")
    run.add_argument("--max-parallel", type=int, default=0)
    run.add_argument("--total-tvp-max", type=int, default=0)
    run.add_argument("--task-tool-sha256", default="")
    run.add_argument("--dry-run", action="store_true")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        batch = load_manifest(Path(args.manifest), args)
        if args.dry_run:
            return run_batch(batch, dry_run=True)
        return run_batch(batch)
    except BatchError as exc:
        print(json.dumps({"ok": False, "error": exc.code, "detail": exc.detail},
                         ensure_ascii=False, indent=2))
        return 3
    except (OSError, ValueError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        print(json.dumps({"ok": False, "error": "E_INTERNAL", "detail": str(exc)[:500]},
                         ensure_ascii=False, indent=2))
        return 4


if __name__ == "__main__":
    sys.exit(main())
