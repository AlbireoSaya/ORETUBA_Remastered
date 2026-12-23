#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Thin finite-chain connector for an explicit, already-authorized ready list.

The node hands a finite, ordered chain.  Each task after the first must carry an
owner-declared ``requires`` block naming the exact technical fields that the
previous runner receipt must show.  This tool starts the next fixed ready only
after:

  * the previous task has a real terminal receipt;
  * the owner-declared status/cleanup/exit fields match exactly; and
  * the previous runner and any recorded game-owned process are no longer alive
    under the recorded PID + creation FILETIME.

It is deliberately not a scheduler, scanner, queue selector, or business judge:

  * no project scan and no automatic discovery of unauthorized ready files;
  * no argv/cwd/budget/source/candidate rewrite;
  * no new model request and no new model operator;
  * ``business_pass`` is always null; exit 0 is not a business pass;
  * a predecessor refusal/failure/unknown/missing receipt stops the chain;
  * the existing per-task and batch tools remain the only execution/receipt
    writers, and their bytes are pinned, not edited.

Manifest shape (absolute paths recommended; relative paths resolve against the
manifest's own directory):

  {
    "schema": "apeiria-authorized-ready-chain/1",
    "max_parallel": 1,
    "total_tvp_max": 2,
    "task_tool_sha256": "<current run_authorized_ready_task.py sha256>",
    "batch_tool_sha256": "<current run_authorized_ready_batch.py sha256>",
    "stop_file": "<optional existing stop file>",
    "chain": {"mode": "linear_explicit_requires", ...},
    "tasks": [
      {"task_id": "load", "ready_request": "...", "control_dir": "...",
       "grant_ref": "...", "starts_game": false},
      {"task_id": "scene", "ready_request": "...", "control_dir": "...",
       "grant_ref": "...", "starts_game": true,
       "requires": {
         "predecessor": "load",
         "runner_status": "pass",
         "runner_cleanup_ok": true,
         "runner_timed_out": false,
         "owned_clear": true,
         "owned_wait_s": 60
       }}
    ]
  }

``requires`` must name an exact ``runner_status`` or ``terminal_reason`` from the
owner's own receipt.  Exit code alone is not accepted as a success condition.
``owned_clear`` is always enforced; setting it false is rejected.

Commands:
  run       execute the finite chain (or --dry-run = full preflight only)
"""
from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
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
BATCH = GT / "run_authorized_ready_batch.py"
ALLOWED_ROOTS = (ROOT, D_BORROW)
MAX_TOTAL_TVP = 2
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

SCHEMA_CHAIN = "apeiria-authorized-ready-chain/1"
SCHEMA_BATCH = "apeiria-authorized-ready-batch/1"
SCHEMA_OUTBOX = "apeiria-authorized-ready-batch-outbox/1"

REQUIRES_KEYS = {
    "predecessor", "terminal", "runner_status", "runner_run_status",
    "terminal_reason", "runner_cleanup_ok", "runner_timed_out",
    "runner_exit_code", "target_reached", "owned_clear", "owned_wait_s",
}
NON_CLAIMS = [
    "chain connector only; the per-task runner receipt remains the business result",
    "business_pass is never set true by this connector",
    "exit 0 or a matching gate is not a business/AV pass",
    "no queue scan, no task selection, no argv construction, no game start",
    "gate checks only owner-declared technical fields and owned liveness",
]


class ChainError(Exception):
    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code = code
        self.detail = detail


def now_local() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="milliseconds")


def read_json(path: Path):
    with path.open("r", encoding="utf-8-sig") as stream:
        return json.load(stream)


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp." + str(os.getpid()))
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def sha256_file(path: Path) -> str:
    import hashlib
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
        raise ChainError("E_PATH_OUTSIDE",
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


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ChainError("E_CHAIN_TOOL_IMPORT", "cannot load %s" % path)
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as exc:  # pragma: no cover - import guard
        raise ChainError("E_CHAIN_TOOL_IMPORT",
                         "cannot import %s: %s" % (path, exc)) from exc
    return module


def verify_tool_pin(path: Path, expected: str, label: str) -> str:
    if not path.is_file():
        raise ChainError("E_CHAIN_TOOL_MISSING", "%s missing: %s" % (label, path))
    actual = sha256_file(path)
    if expected and expected.casefold() != actual.casefold():
        raise ChainError("E_CHAIN_TOOL_PIN",
                         "%s SHA mismatch: %s != %s" % (label, actual, expected))
    return actual


def validate_requires(task_id: str, requires, previous_id: str) -> dict:
    if not isinstance(requires, dict) or not requires:
        raise ChainError("E_CHAIN_GATE_MISSING",
                         "task %s needs a non-empty owner-declared requires block" % task_id)
    if "runner_status" not in requires and "terminal_reason" not in requires:
        raise ChainError(
            "E_CHAIN_GATE_STATUS",
            "task %s requires runner_status or terminal_reason; exit code alone is not a gate"
            % task_id)
    for key in ("runner_status", "runner_run_status", "terminal_reason"):
        if key in requires and (not isinstance(requires[key], str) or not requires[key]):
            raise ChainError("E_CHAIN_GATE", "task %s requires.%s must be a non-empty string"
                             % (task_id, key))
    for key in ("terminal", "runner_cleanup_ok", "runner_timed_out", "target_reached"):
        if key in requires and not isinstance(requires[key], bool):
            raise ChainError("E_CHAIN_GATE", "task %s requires.%s must be boolean"
                             % (task_id, key))
    if "terminal" in requires and requires["terminal"] is not True:
        raise ChainError("E_CHAIN_GATE", "task %s requires.terminal must be true" % task_id)
    if "owned_clear" in requires and requires["owned_clear"] is not True:
        raise ChainError("E_CHAIN_OWNED_REQUIRED",
                         "task %s requires.owned_clear must not be false" % task_id)
    if "owned_wait_s" in requires:
        raw = requires["owned_wait_s"]
        try:
            wait_s = int(raw)
        except (TypeError, ValueError):
            raise ChainError("E_CHAIN_GATE", "task %s requires.owned_wait_s must be int"
                             % task_id)
        if wait_s < 0 or wait_s > 600:
            raise ChainError("E_CHAIN_GATE",
                             "task %s requires.owned_wait_s must be 0..600" % task_id)
    if "runner_exit_code" in requires and not isinstance(requires["runner_exit_code"], int):
        raise ChainError("E_CHAIN_GATE", "task %s requires.runner_exit_code must be int"
                         % task_id)
    predecessor = str(requires.get("predecessor") or previous_id)
    if predecessor != previous_id:
        raise ChainError(
            "E_CHAIN_PREDECESSOR",
            "task %s requires.predecessor=%s but the linear chain predecessor is %s"
            % (task_id, predecessor, previous_id))
    ignored = sorted(set(requires) - REQUIRES_KEYS)
    return {"predecessor": predecessor, "ignored": ignored}


def load_chain(path: Path, args) -> dict:
    path = path.resolve()
    if not path.is_file():
        raise ChainError("E_MANIFEST_MISSING", str(path))
    data = read_json(path)
    if not isinstance(data, dict):
        raise ChainError("E_MANIFEST", "manifest is not an object")
    if str(data.get("schema") or "") != SCHEMA_CHAIN:
        raise ChainError("E_MANIFEST_SCHEMA",
                         "schema must be %s, got %r" % (SCHEMA_CHAIN, data.get("schema")))
    raw_tasks = data.get("tasks")
    if not isinstance(raw_tasks, list) or not raw_tasks:
        raise ChainError("E_MANIFEST", "manifest has no non-empty tasks list")

    raw_parallel = data.get("max_parallel")
    if raw_parallel is not None and clamp(raw_parallel, 1, MAX_TOTAL_TVP) != 1:
        raise ChainError("E_CHAIN_PARALLEL",
                         "a linear finite chain only supports max_parallel=1")
    if raw_parallel is not None:
        try:
            if int(raw_parallel) != 1:
                raise ChainError("E_CHAIN_PARALLEL",
                                 "a linear finite chain only supports max_parallel=1")
        except (TypeError, ValueError):
            raise ChainError("E_CHAIN_PARALLEL", "max_parallel must be 1")

    total_raw = data.get("total_tvp_max") or MAX_TOTAL_TVP
    try:
        total_tvp_max = int(total_raw)
    except (TypeError, ValueError):
        total_tvp_max = MAX_TOTAL_TVP
    total_tvp_max_clamped = total_tvp_max > MAX_TOTAL_TVP or total_tvp_max < 1
    total_tvp_max = clamp(total_tvp_max, 1, MAX_TOTAL_TVP)

    outbox_raw = getattr(args, "outbox", "") or ""
    if not outbox_raw:
        raise ChainError("E_OUTBOX", "--outbox is required")
    outbox = resolve_path(outbox_raw, Path.cwd())
    if outbox.exists():
        raise ChainError("E_OUTBOX_USED", "outbox already exists: %s" % outbox)
    run_dir_raw = getattr(args, "run_dir", "") or ""
    run_dir = (resolve_path(run_dir_raw, Path.cwd()) if run_dir_raw
               else outbox.parent / (outbox.stem + ".run"))
    if run_dir.exists() and any(run_dir.iterdir()):
        raise ChainError("E_RUN_DIR_USED", "run dir is not empty: %s" % run_dir)
    assert_allowed(outbox, "outbox")
    assert_allowed(run_dir, "run dir")

    stop_file = ""
    raw_stop = getattr(args, "stop_file", "") or data.get("stop_file") or ""
    if raw_stop:
        stop_file = str(resolve_path(str(raw_stop), path.parent))

    task_expected = str(getattr(args, "task_tool_sha256", "") or
                        data.get("task_tool_sha256") or "")
    batch_expected = str(getattr(args, "batch_tool_sha256", "") or
                         data.get("batch_tool_sha256") or "")
    task_actual = verify_tool_pin(PER_TASK, task_expected, "per-task tool")
    batch_actual = verify_tool_pin(BATCH, batch_expected, "batch tool")

    tasks = []
    seen_ids = set()
    seen_controls = set()
    seen_outputs = set()
    for index, raw in enumerate(raw_tasks):
        if not isinstance(raw, dict):
            raise ChainError("E_MANIFEST", "task[%d] is not an object" % index)
        task_id = str(raw.get("task_id") or "task-%02d" % (index + 1))
        if task_id in seen_ids:
            raise ChainError("E_MANIFEST", "duplicate task_id: %s" % task_id)
        seen_ids.add(task_id)
        ready_raw = str(raw.get("ready_request") or "")
        control_raw = str(raw.get("control_dir") or "")
        if not ready_raw or not control_raw:
            raise ChainError("E_MANIFEST",
                             "task %s needs ready_request and control_dir" % task_id)
        ready_request = resolve_path(ready_raw, path.parent)
        control_dir = resolve_path(control_raw, path.parent)
        assert_allowed(control_dir, "task %s control_dir" % task_id)
        control_key = str(control_dir).casefold()
        if control_key in seen_controls:
            raise ChainError("E_MANIFEST", "duplicate control_dir: %s" % control_dir)
        seen_controls.add(control_key)
        if not ready_request.is_file():
            raise ChainError("E_CHAIN_READY_MISSING",
                             "task %s ready_request missing: %s" % (task_id, ready_request))
        try:
            ready_data = read_json(ready_request)
        except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise ChainError("E_CHAIN_READY",
                             "task %s ready_request cannot be read: %s" % (task_id, exc))
        output = str((ready_data or {}).get("output") or "") if isinstance(ready_data, dict) else ""
        if not output and isinstance(ready_data, dict) and isinstance(ready_data.get("command"), list):
            command = ready_data["command"]
            for token_index, token in enumerate(command):
                if token == "--output" and token_index + 1 < len(command):
                    output = str(command[token_index + 1])
                    break
                if str(token).startswith("--output="):
                    output = str(token).split("=", 1)[1]
                    break
        if output:
            output_path = resolve_path(output, ready_request.parent)
            output_key = str(output_path).casefold()
            if output_key in seen_outputs:
                raise ChainError("E_MANIFEST", "duplicate task output: %s" % output_path)
            seen_outputs.add(output_key)
        grant_ref = str(raw.get("grant_ref") or "")
        if not grant_ref:
            raise ChainError("E_NO_GRANT", "task %s has no grant_ref" % task_id)
        starts_game = raw.get("starts_game", True)
        if not isinstance(starts_game, bool):
            raise ChainError("E_MANIFEST",
                             "task %s starts_game must be boolean" % task_id)
        requires = raw.get("requires")
        if index == 0:
            if requires:
                raise ChainError("E_CHAIN_FIRST_REQUIRES",
                                 "the first task cannot require a predecessor")
            requires = None
            requires_meta = None
        else:
            previous_id = tasks[-1]["task_id"]
            requires_meta = validate_requires(task_id, requires, previous_id)
            requires = dict(requires)
        tasks.append({
            "task_id": task_id,
            "ready_request": ready_request,
            "control_dir": control_dir,
            "grant_ref": grant_ref,
            "starts_game": starts_game,
            "requires": requires,
            "requires_meta": requires_meta,
        })

    chain_meta = data.get("chain") if isinstance(data.get("chain"), dict) else {}
    reference_case = chain_meta.get("reference_case") if isinstance(
        chain_meta.get("reference_case"), dict) else None
    return {
        "path": str(path),
        "sha256": sha256_file(path),
        "schema": SCHEMA_CHAIN,
        "max_parallel": 1,
        "total_tvp_max": total_tvp_max,
        "total_tvp_max_clamped": total_tvp_max_clamped,
        "task_tool_sha256_expected": task_expected,
        "task_tool_sha256_actual": task_actual,
        "batch_tool_sha256_expected": batch_expected,
        "batch_tool_sha256_actual": batch_actual,
        "stop_file": stop_file,
        "outbox": outbox,
        "run_dir": run_dir,
        "metadata": chain_meta,
        "reference_case": reference_case,
        "tasks": tasks,
    }


def project_task(task: dict) -> dict:
    return {
        "task_id": task["task_id"],
        "ready_request": str(task["ready_request"]),
        "control_dir": str(task["control_dir"]),
        "grant_ref": task["grant_ref"],
        "starts_game": task["starts_game"],
    }


def write_batch_manifest(path: Path, chain: dict, tasks: list[dict], label: str) -> None:
    payload = {
        "schema": SCHEMA_BATCH,
        "generated_by": str(Path(__file__).resolve()),
        "generated_at": now_local(),
        "chain_manifest": {
            "path": chain["path"],
            "sha256": chain["sha256"],
            "label": label,
        },
        "max_parallel": 1,
        "total_tvp_max": chain["total_tvp_max"],
        "task_tool_sha256": chain["task_tool_sha256_expected"],
        "stop_file": chain["stop_file"],
        "tasks": [project_task(task) for task in tasks],
    }
    write_json(path, payload)


def invoke_batch(manifest: Path, outbox: Path, run_dir: Path, log_path: Path,
                 chain: dict, dry_run: bool = False) -> int:
    command = [
        sys.executable, "-B", "-X", "utf8", str(BATCH), "run",
        "--manifest", str(manifest),
        "--outbox", str(outbox),
        "--run-dir", str(run_dir),
        "--max-parallel", "1",
        "--total-tvp-max", str(chain["total_tvp_max"]),
    ]
    if dry_run:
        command.append("--dry-run")
    if chain["stop_file"]:
        command.extend(["--stop-file", chain["stop_file"]])
    if chain["task_tool_sha256_expected"]:
        command.extend(["--task-tool-sha256", chain["task_tool_sha256_expected"]])
    log_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with log_path.open("w", encoding="utf-8", errors="replace", newline="\n") as stream:
            completed = subprocess.run(
                command, cwd=str(ROOT), stdin=subprocess.DEVNULL,
                stdout=stream, stderr=subprocess.STDOUT,
                creationflags=CREATE_NO_WINDOW)
    except OSError as exc:
        raise ChainError("E_CHAIN_BATCH_START", "batch could not start: %s" % exc) from exc
    return int(completed.returncode)


def identity_state(record) -> dict:
    if not isinstance(record, dict) or not record.get("pid"):
        return {"present": False, "alive": False, "pid": None,
                "creation_filetime_exact": "", "observed_creation_filetime_exact": "",
                "error": "missing owned record"}
    try:
        pid = int(record.get("pid"))
    except (TypeError, ValueError):
        return {"present": True, "alive": False, "pid": record.get("pid"),
                "creation_filetime_exact": "", "observed_creation_filetime_exact": "",
                "error": "invalid pid"}
    expected = str(record.get("creation_filetime_exact") or "")
    facts = per_task.process_facts(pid)
    observed = str(facts.get("creation_filetime_exact") or "")
    alive = bool(facts.get("alive")) and (not expected or observed == expected)
    return {
        "present": True,
        "alive": alive,
        "pid": pid,
        "creation_filetime_exact": expected,
        "observed_creation_filetime_exact": observed,
        "identity_match": (not expected or observed == expected),
        "error": "",
    }


def terminal_of(task: dict) -> dict:
    terminal = task.get("terminal")
    return terminal if isinstance(terminal, dict) else {}


def business_terminal_of(task: dict) -> dict:
    business = terminal_of(task).get("business_terminal")
    return business if isinstance(business, dict) else {}


def runner_receipt_of(task: dict) -> tuple[dict, str]:
    terminal = terminal_of(task)
    info = terminal.get("runner_receipt")
    path = ""
    if isinstance(info, dict):
        path = str(info.get("path") or "")
    if path and Path(path).is_file():
        try:
            data = read_json(Path(path))
            return (data if isinstance(data, dict) else {}), path
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            return {}, path
    return {}, path


def receipt_process(data: dict) -> dict:
    process = data.get("process") if isinstance(data, dict) else {}
    if isinstance(process, dict) and process:
        return process
    cleanup = data.get("cleanup") if isinstance(data, dict) else {}
    return cleanup if isinstance(cleanup, dict) else {}


def evaluate_gate(previous: dict, result: dict, current: dict) -> dict:
    requires = current.get("requires") or {}
    checks: list[dict] = []

    def add(name: str, expected, actual, ok: bool, source: str) -> None:
        checks.append({
            "name": name,
            "expected": expected,
            "actual": actual,
            "ok": bool(ok),
            "source": source,
        })

    terminal = terminal_of(result)
    business = business_terminal_of(result)
    receipt, receipt_path = runner_receipt_of(result)
    process = receipt_process(receipt)

    add("terminal", True,
        {"is_terminal": terminal.get("is_terminal"), "final": terminal.get("final")},
        bool(terminal.get("is_terminal") and terminal.get("final")),
        "batch outbox task.terminal")

    if "runner_status" in requires:
        actual = receipt.get("status")
        if actual is None:
            actual = business.get("status")
        add("runner_status", requires["runner_status"], actual,
            str(actual) == str(requires["runner_status"]),
            "runner receipt status")
    if "runner_run_status" in requires:
        actual = receipt.get("run_status")
        if actual is None:
            actual = business.get("run_status")
        add("runner_run_status", requires["runner_run_status"], actual,
            str(actual) == str(requires["runner_run_status"]),
            "runner receipt run_status")
    if "terminal_reason" in requires:
        actual = terminal.get("terminal", {}).get("reason") if isinstance(
            terminal.get("terminal"), dict) else None
        add("terminal_reason", requires["terminal_reason"], actual,
            str(actual) == str(requires["terminal_reason"]),
            "batch outbox terminal.reason")
    if "runner_cleanup_ok" in requires:
        actual = process.get("cleanup_ok")
        if actual is None:
            actual = receipt.get("cleanup_ok")
        add("runner_cleanup_ok", requires["runner_cleanup_ok"], actual,
            actual is requires["runner_cleanup_ok"],
            "runner receipt process.cleanup_ok")
    if "runner_timed_out" in requires:
        actual = process.get("timed_out")
        if actual is None and isinstance(receipt.get("cleanup"), dict):
            actual = receipt["cleanup"].get("timed_out")
        add("runner_timed_out", requires["runner_timed_out"], actual,
            actual is requires["runner_timed_out"],
            "runner receipt process.timed_out")
    if "runner_exit_code" in requires:
        actual = process.get("returncode")
        if actual is None:
            actual = terminal.get("terminal", {}).get("exit_code") if isinstance(
                terminal.get("terminal"), dict) else None
        add("runner_exit_code", requires["runner_exit_code"], actual,
            actual == requires["runner_exit_code"],
            "runner receipt process.returncode")
    if "target_reached" in requires:
        actual = business.get("target_reached")
        if actual is None:
            actual = receipt.get("target_reached")
        if actual is None and isinstance(receipt.get("actual_run"), dict):
            actual = receipt["actual_run"].get("target_reached")
        add("target_reached", requires["target_reached"], actual,
            actual is requires["target_reached"],
            "runner receipt target_reached")

    wait_s = int(requires.get("owned_wait_s", 60))
    deadline = time.monotonic() + max(0, wait_s)
    runner_state = identity_state(result.get("owned"))
    game_state = identity_state(result.get("game_owned"))
    while runner_state["alive"] or game_state["alive"]:
        if time.monotonic() >= deadline:
            break
        time.sleep(0.25)
        runner_state = identity_state(result.get("owned"))
        game_state = identity_state(result.get("game_owned"))

    add("owned_runner_clear", False,
        {"present": runner_state["present"], "alive": runner_state["alive"],
         "pid": runner_state["pid"],
         "creation_filetime_exact": runner_state["creation_filetime_exact"],
         "observed_creation_filetime_exact": runner_state["observed_creation_filetime_exact"]},
        runner_state["present"] and not runner_state["alive"],
        "exact pid + creation FILETIME liveness")

    claims = receipt.get("claims") if isinstance(receipt.get("claims"), dict) else {}
    game_claim = claims.get("game_started")
    starts_game = bool(result.get("starts_game", True))
    game_applicable = bool(result.get("game_owned")) or (
        starts_game and game_claim is not False)
    if game_applicable:
        add("owned_game_clear", False,
            {"alive": game_state["alive"], "present": game_state["present"],
             "pid": game_state["pid"],
             "creation_filetime_exact": game_state["creation_filetime_exact"],
             "observed_creation_filetime_exact": game_state["observed_creation_filetime_exact"]},
            game_state["present"] and not game_state["alive"],
            "recorded game-owned pid + creation FILETIME liveness")
        add("owned_game_known", True,
            {"present": game_state["present"], "claim_game_started": game_claim},
            game_state["present"] or game_claim is False,
            "predecessor starts_game / runner claim")
    else:
        add("owned_game_clear", False,
            {"applicable": False, "reason": "starts_game=false and no recorded game-owned"},
            True, "no game owned by predecessor")

    failed = [check["name"] for check in checks if not check["ok"]]
    return {
        "ok": not failed,
        "reason": "" if not failed else "gate_failed:" + ",".join(failed),
        "predecessor": previous["task_id"],
        "for_task": current["task_id"],
        "checked_at": now_local(),
        "requires": requires,
        "checks": checks,
        "owned": {
            "runner": runner_state,
            "game": game_state,
            "wait_s": wait_s,
        },
        "runner_receipt": {
            "path": receipt_path,
            "status": receipt.get("status"),
            "run_status": receipt.get("run_status"),
            "cleanup_ok": process.get("cleanup_ok"),
            "timed_out": process.get("timed_out"),
            "returncode": process.get("returncode"),
        },
        "business_pass": None,
        "business_pass_basis": "not_evaluated_by_connector",
    }


def skipped_task(chain: dict, index: int, status: str, reason: str,
                 gate_before=None) -> dict:
    task = chain["tasks"][index]
    return {
        "task_id": task["task_id"],
        "ready_request": str(task["ready_request"]),
        "control_dir": str(task["control_dir"]),
        "grant_ref": task["grant_ref"],
        "starts_game": task["starts_game"],
        "status": status,
        "preflight": None,
        "owned": None,
        "game_owned": None,
        "terminal": None,
        "business_terminal": None,
        "business_pass": None,
        "started_at": "",
        "ended_at": now_local(),
        "error": reason,
        "chain": {
            "index": index,
            "requires": task.get("requires"),
            "gate_before": gate_before,
            "gate_after": None,
            "step_outbox": "",
            "step_manifest": "",
            "step_run_dir": "",
            "step_exit": None,
            "batch_status": "",
            "skipped": True,
        },
    }


def summarize(tasks: list[dict]) -> dict:
    counts: dict[str, int] = {}
    for task in tasks:
        status = str(task.get("status") or "unknown")
        counts[status] = counts.get(status, 0) + 1
    refused = sum(1 for task in tasks
                  if str(task.get("status", "")).startswith("refused"))
    skipped = sum(1 for task in tasks
                  if str(task.get("status", "")).startswith("skipped"))
    errors = sum(1 for task in tasks
                 if str(task.get("status", "")).startswith("error")
                 or str(task.get("status", "")).startswith("connector_error"))
    terminal = counts.get("terminal", 0) + counts.get("terminal_recovered", 0)
    return {
        "total": len(tasks),
        "terminal": terminal,
        "recovered": counts.get("terminal_recovered", 0),
        "refused": refused,
        "skipped": skipped,
        "error": errors,
        "pending": counts.get("pending", 0),
        "running": counts.get("running", 0),
        "validated": counts.get("validated", 0),
        "by_status": counts,
    }


def build_outbox(chain: dict, tasks: list[dict], status: str, stop_requested: bool,
                 stop_reason: str, preflight_ok: bool, preflight_outbox: str,
                 gates: list[dict], step_outboxes: list[str],
                 tvp_start: dict, tvp_now: dict) -> dict:
    summary = summarize(tasks)
    return {
        "schema": SCHEMA_OUTBOX,
        "generated_at": now_local(),
        "status": status,
        "manifest": {
            "path": chain["path"],
            "sha256": chain["sha256"],
            "schema": chain["schema"],
        },
        "chain": {
            "schema": SCHEMA_CHAIN,
            "mode": "linear_explicit_requires",
            "preflight_ok": preflight_ok,
            "preflight_outbox": preflight_outbox,
            "gates": gates,
            "step_outboxes": step_outboxes,
            "reference_case": chain.get("reference_case"),
            "metadata": chain.get("metadata") or {},
            "tasks_total": len(chain["tasks"]),
            "policy": ("next task starts only after the previous real terminal and "
                       "the owner-declared requires match; owned must be clear; "
                       "business_pass stays null"),
        },
        "tool": {
            "per_task": str(PER_TASK),
            "per_task_sha256": chain["task_tool_sha256_actual"],
            "per_task_pin_ok": (not chain["task_tool_sha256_expected"] or
                                chain["task_tool_sha256_expected"].casefold() ==
                                chain["task_tool_sha256_actual"].casefold()),
            "batch": str(BATCH),
            "batch_sha256": chain["batch_tool_sha256_actual"],
            "batch_pin_ok": (not chain["batch_tool_sha256_expected"] or
                             chain["batch_tool_sha256_expected"].casefold() ==
                             chain["batch_tool_sha256_actual"].casefold()),
            "chain": str(Path(__file__).resolve()),
            "chain_sha256": sha256_file(Path(__file__).resolve()),
        },
        "limits": {
            "max_parallel": 1,
            "total_tvp_max": chain["total_tvp_max"],
            "total_tvp_max_clamped": chain["total_tvp_max_clamped"],
            "tvp_count_at_start": tvp_start.get("count"),
            "tvp_count_now": tvp_now.get("count"),
            "tvp_pids_now": tvp_now.get("pids", []),
            "tvp_count_error": tvp_now.get("error", ""),
        },
        "stop": {
            "requested": stop_requested,
            "reason": stop_reason,
            "stop_file": chain["stop_file"],
        },
        "summary": summary,
        "tasks": tasks,
        "model_turns_used": 0,
        "manual_steps": 1,
        "node_calls_saved": max(0, summary["terminal"] - 1),
        "business_pass": None,
        "business_pass_basis": "not_evaluated_by_connector",
        "non_claims": NON_CLAIMS,
    }


def finish(chain: dict, tasks: list[dict], status: str, stop_requested: bool,
           stop_reason: str, preflight_ok: bool, preflight_outbox: str,
           gates: list[dict], step_outboxes: list[str], tvp_start: dict) -> int:
    tvp_now = batch.count_tvp()
    payload = build_outbox(chain, tasks, status, stop_requested, stop_reason,
                           preflight_ok, preflight_outbox, gates, step_outboxes,
                           tvp_start, tvp_now)
    write_json(Path(chain["outbox"]), payload)
    print(json.dumps({
        "status": status,
        "outbox": str(chain["outbox"]),
        "summary": payload["summary"],
        "limits": payload["limits"],
        "business_pass": None,
    }, ensure_ascii=False, indent=2))
    if status == "dry_run":
        return 0
    if status == "user_stop":
        return 3
    if status in ("preflight_failed", "predecessor_not_satisfied", "stopped", "error"):
        return 2
    return 0


def run_chain(chain: dict, args) -> int:
    tvp_start = batch.count_tvp()
    run_dir = Path(chain["run_dir"])
    run_dir.mkdir(parents=True, exist_ok=True)
    preflight_dir = run_dir / "preflight"
    preflight_dir.mkdir(parents=True, exist_ok=True)
    preflight_manifest = preflight_dir / "manifest.json"
    preflight_outbox = preflight_dir / "outbox.json"
    preflight_run = preflight_dir / "run"
    preflight_log = preflight_dir / "batch.log"
    write_batch_manifest(preflight_manifest, chain, chain["tasks"], "preflight")
    preflight_rc = invoke_batch(preflight_manifest, preflight_outbox, preflight_run,
                                preflight_log, chain, dry_run=True)
    if not preflight_outbox.is_file():
        raise ChainError("E_CHAIN_PREFLIGHT",
                         "batch preflight wrote no outbox: %s" % preflight_outbox)
    preflight_payload = read_json(preflight_outbox)
    preflight_tasks = preflight_payload.get("tasks") if isinstance(
        preflight_payload.get("tasks"), list) else []
    bad = [task for task in preflight_tasks
           if str(task.get("status") or "") not in ("validated", "pending")]
    preflight_ok = preflight_rc == 0 and not bad and len(preflight_tasks) == len(chain["tasks"])
    for index, task in enumerate(preflight_tasks):
        if index < len(chain["tasks"]):
            task["chain"] = {
                "index": index,
                "requires": chain["tasks"][index].get("requires"),
                "gate_before": None,
                "gate_after": None,
                "step_outbox": "",
                "step_manifest": "",
                "step_run_dir": "",
                "step_exit": None,
                "batch_status": preflight_payload.get("status", ""),
                "preflight": True,
                "skipped": False,
            }
    if not preflight_ok:
        return finish(chain, preflight_tasks, "preflight_failed", False,
                      "preflight_refused", False, str(preflight_outbox),
                      [], [], tvp_start)
    if args.dry_run:
        return finish(chain, preflight_tasks, "dry_run", False, "",
                      True, str(preflight_outbox), [], [], tvp_start)

    tasks_out: list[dict] = []
    results: dict[str, dict] = {}
    gates: list[dict] = []
    step_outboxes: list[str] = []
    status = "completed"
    stop_requested = False
    stop_reason = ""
    steps_dir = run_dir / "steps"
    steps_dir.mkdir(parents=True, exist_ok=True)

    for index, task in enumerate(chain["tasks"]):
        gate_before = None

        if chain["stop_file"] and Path(chain["stop_file"]).is_file():
            status = "user_stop"
            stop_requested = True
            stop_reason = "stop_file"
            for later in range(index, len(chain["tasks"])):
                tasks_out.append(skipped_task(
                    chain, later, "skipped_user_stop", stop_reason, gate_before))
            break

        if index > 0:
            previous = chain["tasks"][index - 1]
            gate_before = evaluate_gate(previous, results[previous["task_id"]], task)
            gates.append(gate_before)
            results[previous["task_id"]]["chain"]["gate_after"] = gate_before
            if not gate_before["ok"]:
                status = "predecessor_not_satisfied"
                stop_reason = gate_before["reason"]
                for later in range(index, len(chain["tasks"])):
                    tasks_out.append(skipped_task(
                        chain, later, "skipped_predecessor", stop_reason, gate_before))
                break

        step_name = "step-%02d-%s" % (index + 1, task["task_id"])
        step_dir = steps_dir / step_name
        step_dir.mkdir(parents=True, exist_ok=True)
        step_manifest = step_dir / "manifest.json"
        step_outbox = step_dir / "outbox.json"
        step_run = step_dir / "run"
        step_log = step_dir / "batch.log"
        write_batch_manifest(step_manifest, chain, [task], step_name)
        step_rc = invoke_batch(step_manifest, step_outbox, step_run, step_log, chain)
        step_outboxes.append(str(step_outbox))
        if not step_outbox.is_file():
            error = {
                "task_id": task["task_id"],
                "ready_request": str(task["ready_request"]),
                "control_dir": str(task["control_dir"]),
                "grant_ref": task["grant_ref"],
                "starts_game": task["starts_game"],
                "status": "error",
                "preflight": None,
                "owned": None,
                "game_owned": None,
                "terminal": None,
                "business_terminal": None,
                "business_pass": None,
                "started_at": "",
                "ended_at": now_local(),
                "error": "batch step wrote no outbox",
                "chain": {
                    "index": index,
                    "requires": task.get("requires"),
                    "gate_before": gate_before,
                    "gate_after": None,
                    "step_outbox": str(step_outbox),
                    "step_manifest": str(step_manifest),
                    "step_run_dir": str(step_run),
                    "step_exit": step_rc,
                    "batch_status": "",
                    "skipped": False,
                },
            }
            tasks_out.append(error)
            results[task["task_id"]] = error
            status = "error"
            stop_reason = "step_outbox_missing"
            for later in range(index + 1, len(chain["tasks"])):
                tasks_out.append(skipped_task(
                    chain, later, "skipped_chain_error", stop_reason, None))
            break
        step_payload = read_json(step_outbox)
        step_tasks = step_payload.get("tasks") if isinstance(
            step_payload.get("tasks"), list) else []
        if len(step_tasks) != 1:
            raise ChainError("E_CHAIN_STEP",
                             "step %s outbox must contain exactly one task" % step_name)
        step_task = step_tasks[0]
        step_task["chain"] = {
            "index": index,
            "requires": task.get("requires"),
            "gate_before": gate_before,
            "gate_after": None,
            "step_outbox": str(step_outbox),
            "step_manifest": str(step_manifest),
            "step_run_dir": str(step_run),
            "step_exit": step_rc,
            "batch_status": step_payload.get("status", ""),
            "skipped": False,
        }
        tasks_out.append(step_task)
        results[task["task_id"]] = step_task
        if step_payload.get("status") == "user_stop":
            stop_requested = True
            stop_reason = "stop_file"
        step_status = str(step_task.get("status") or "")
        if step_status not in ("terminal", "terminal_recovered"):
            if step_status.startswith("skipped_user_stop") or step_payload.get("status") == "user_stop":
                status = "user_stop"
                stop_requested = True
                stop_reason = "stop_file"
            else:
                status = "stopped"
                stop_reason = step_task.get("error") or step_status or "step_not_terminal"
            for later in range(index + 1, len(chain["tasks"])):
                tasks_out.append(skipped_task(
                    chain, later, "skipped_chain_stopped", stop_reason, None))
            break

    return finish(chain, tasks_out, status, stop_requested, stop_reason, True,
                  str(preflight_outbox), gates, step_outboxes, tvp_start)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("--manifest", required=True)
    run.add_argument("--outbox", required=True)
    run.add_argument("--run-dir", default="")
    run.add_argument("--stop-file", default="")
    run.add_argument("--total-tvp-max", type=int, default=0)
    run.add_argument("--task-tool-sha256", default="")
    run.add_argument("--batch-tool-sha256", default="")
    run.add_argument("--dry-run", action="store_true")
    return parser


def main(argv=None) -> int:
    global batch, per_task
    args = build_parser().parse_args(argv)
    try:
        chain = load_chain(Path(args.manifest), args)
        if args.total_tvp_max:
            requested = int(args.total_tvp_max)
            if requested < 1:
                raise ChainError("E_CHAIN_TOTAL", "--total-tvp-max must be >= 1")
            chain["total_tvp_max"] = clamp(requested, 1, MAX_TOTAL_TVP)
            chain["total_tvp_max_clamped"] = (chain["total_tvp_max_clamped"] or
                                              requested > MAX_TOTAL_TVP)
        batch = load_module(BATCH, "chain_batch_tool")
        per_task = load_module(PER_TASK, "chain_per_task_tool")
        if not hasattr(batch, "count_tvp") or not hasattr(per_task, "process_facts"):
            raise ChainError("E_CHAIN_TOOL_CONTRACT",
                             "pinned tools lack count_tvp/process_facts")
        for path, expected, label in (
                (PER_TASK, chain["task_tool_sha256_expected"], "per-task tool"),
                (BATCH, chain["batch_tool_sha256_expected"], "batch tool")):
            if expected and sha256_file(path).casefold() != expected.casefold():
                raise ChainError("E_CHAIN_TOOL_PIN",
                                 "%s changed during load" % label)
        return run_chain(chain, args)
    except ChainError as exc:
        print(json.dumps({"ok": False, "error": exc.code, "detail": exc.detail},
                         ensure_ascii=False, indent=2))
        return 3
    except KeyboardInterrupt:
        print(json.dumps({"ok": False, "error": "E_CHAIN_INTERRUPTED",
                          "detail": "chain interrupted; existing stop_file/batch semantics still apply"},
                         ensure_ascii=False, indent=2))
        return 3
    except (OSError, ValueError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        print(json.dumps({"ok": False, "error": "E_INTERNAL", "detail": str(exc)[:500]},
                         ensure_ascii=False, indent=2))
        return 4


if __name__ == "__main__":
    sys.exit(main())
