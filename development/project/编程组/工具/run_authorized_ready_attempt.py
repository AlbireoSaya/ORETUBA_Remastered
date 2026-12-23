#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One-shot same-source new-attempt entry for an existing fixed ready card.

This is a thin derivation/validation/execution connector, not a scheduler:

  * input: one existing fixed ready card plus an explicit new output directory,
    a new label when the source command carries --label/--run, and a node grant;
  * output: one new ready card whose only business argv changes are the label and
    the output/control/owned/receipt paths derived from that new output;
  * the new card is validated with the existing pinned
    run_authorized_ready_task.py; with --execute (and a grant) that same tool runs
    it once and owns the game process.

Nothing else is changed: candidate/source pins, cwd, restore checkpoint, entry,
choices, audio, window, budgets, resource floors and guards stay byte-for-byte
the same.  The source card, its control dir, receipts and terminals are read-only.
No blind global string replacement is used: only the values of known argv flags
are replaced, and any leftover exact old path token is refused.

Safety before deriving:
  * the source card hash (when supplied) and every resolvable source pin are
    verified; a changed pin refuses the retry;
  * the source attempt must have one real terminal receipt and no live runner or
    game-owned process (PID + exact creation FILETIME);
  * same-source sibling cards in the source card's directory and the local
    attempt ledger are checked; a live/pending same-source attempt refuses;
  * a process-wide lock in the new card's directory prevents two one-shot calls
    from deriving/starting at the same time.

Commands:
  run      derive + validate; with --execute and --grant-ref run once
  status   compact read of an existing control dir (delegates to the pinned tool)

Exit codes: 0 ok, 2 validation/execution failure, 3 refusal, 4 internal.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib.util
import json
import os
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True

ROOT = Path(r"E:\ZCode Workspace\Galgame")
D_BORROW = Path(r"D:\E盘暂存\codex借用")
ALLOWED_ROOTS = (ROOT, D_BORROW)
GT = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "工具"
TASK_TOOL = GT / "run_authorized_ready_task.py"
TASK_TOOL_PIN = "50e65d7ebb364ffbb43d7e7443de35b5fb2f5851677809aa7dfb982b106bbac1"
BATCH_TOOL_PIN = "ecf635b1a5ecb4d64dfad8c5ed7ba76a2b568561154409991a916172002f240f"
CHAIN_TOOL_PIN = "0b9e17fc25009e5323fdb36b8f40dec67595c3bc3ef2129fa23a580501e8c1ce"
CREATE_NO_WINDOW = 0x08000000
MAX_PIN_BYTES = 64 * 1024 * 1024
MAX_SIBLING_FILES = 200
MAX_SIBLING_BYTES = 8 * 1024 * 1024
LOCK_STALE_SECONDS = 12 * 3600

SCHEMA_CARD = "apeiria-authorized-ready-same-source-attempt/1"
SCHEMA_RECEIPT = "apeiria-authorized-ready-same-source-attempt-receipt/1"
SCHEMA_LEDGER = "apeiria-authorized-ready-same-source-attempt-ledger/1"
SCHEMA_STATUS = "apeiria-authorized-ready-same-source-attempt-status/1"

LABEL_FLAGS = ("--label", "--run", "--run-label")
CHANGE_FLAGS = {
    "--label": "label",
    "--run": "label",
    "--run-label": "label",
    "--output": "output",
    "--control-dir": "control",
    "--owned-out": "owned",
    "--receipt-out": "receipt",
}
NON_CLAIMS = [
    "derivation/validation connector only; the runner receipt remains the business result",
    "no business/AV/scene pass is promoted; business_pass stays null",
    "no guard, budget, candidate, checkpoint or source pin is changed",
    "not a scheduler/daemon/scanner; one call derives or starts at most one attempt",
]

SECRET_FLAG = re.compile(
    r"^--(?:token|api[-_]?key|password|passwd|secret|credential|auth[-_]?token)(?:=|$)",
    re.IGNORECASE)


class AttemptError(Exception):
    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code = code
        self.detail = detail


def now_local() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="milliseconds")


def canonical_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path):
    with path.open("r", encoding="utf-8-sig") as stream:
        return json.load(stream)


def is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except (ValueError, OSError):
        return False


def assert_allowed(path: Path, label: str) -> None:
    if not any(is_within(path, root) for root in ALLOWED_ROOTS):
        raise AttemptError("E_PATH_OUTSIDE",
                           "%s is outside the project root and the authorized D borrow root: %s"
                           % (label, path))


def load_task_module(path: Path = TASK_TOOL):
    if not path.is_file():
        raise AttemptError("E_TASK_TOOL_MISSING", str(path))
    spec = importlib.util.spec_from_file_location("_pinned_ready_task", path)
    if spec is None or spec.loader is None:
        raise AttemptError("E_TASK_TOOL_LOAD", str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify_task_tool(path: Path, expected: str) -> str:
    if not path.is_file():
        raise AttemptError("E_TASK_TOOL_MISSING", str(path))
    actual = sha256_file(path)
    if expected and actual.casefold() != expected.casefold():
        raise AttemptError(
            "E_TASK_TOOL_PIN",
            "pinned task tool SHA mismatch: %s != %s (pass --task-tool-sha256 only for a deliberate owner update)"
            % (actual, expected))
    return actual


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp." + str(os.getpid()))
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def flag_occurrences(command: list[str], flag: str) -> list[tuple[int, str]]:
    if any(token.startswith(flag + "=") for token in command):
        raise AttemptError("E_FLAG_EQUALS_UNSUPPORTED",
                           "%s is used as --flag=value; the existing cards use separate tokens" % flag)
    found: list[tuple[int, str]] = []
    index = 0
    while index < len(command):
        if command[index] == flag:
            # A boolean flag such as AM's bare --run is followed by another
            # flag; it does not own the next token.
            if index + 1 < len(command) and command[index + 1].startswith("--"):
                index += 1
                continue
            if index + 1 >= len(command):
                raise AttemptError("E_FLAG_VALUE_MISSING", "%s has no value" % flag)
            found.append((index + 1, command[index + 1]))
            index += 2
        else:
            index += 1
    return found


def find_flag_value(command: list[str], flags: tuple[str, ...]) -> str:
    for flag in flags:
        found = flag_occurrences(command, flag)
        if found:
            return found[0][1]
    return ""


def replace_flag(command: list[str], flag: str, new_value: str,
                 expected_old: str | None = None) -> list[int]:
    found = flag_occurrences(command, flag)
    if not found:
        return []
    olds = {value for _, value in found}
    if len(olds) > 1:
        raise AttemptError("E_FLAG_AMBIGUOUS",
                           "%s has different values in the command: %s" % (flag, sorted(olds)))
    if expected_old is not None and found[0][1] != expected_old:
        raise AttemptError("E_FLAG_DRIFT",
                           "%s value %r does not match card/contract value %r"
                           % (flag, found[0][1], expected_old))
    for index, _ in found:
        command[index] = new_value
    return [index for index, _ in found]


def normalized_command(command: list[str]) -> list[str]:
    result = list(command)
    for flag, role in CHANGE_FLAGS.items():
        for index, _ in flag_occurrences(result, flag):
            result[index] = "<%s>" % role.upper()
    return result


CONTRACT_KEYS = (
    "schema", "owner", "consumers", "cwd", "candidate",
    "candidate_manifest_sha256", "candidate_table_sha256",
    "candidate_global_story_state_sha256", "candidate_entry_events_sha256",
    "candidate_entry_state_sha256", "candidate_startup_sha256", "frozen",
    "initial_provider", "window", "resource_budget", "budget", "guard", "sources",
    "source_manifest", "source_manifest_sha256", "entry", "entry_index",
    "prefix_resume", "checkpoint", "expected_scenes", "expected_choices",
    "target_scene", "operation_scene", "expected_resume_scenes", "must_not",
    "non_claims", "acceptance", "closure", "fast_input_policy_check",
    "machine_visual", "audio_capture", "consumer_diagnostic", "success_signals",
)


def contract_payload(card: dict) -> dict:
    payload = {key: card[key] for key in CONTRACT_KEYS if key in card}
    command = card.get("command")
    if isinstance(command, list) and all(isinstance(token, str) for token in command):
        payload["command_invariant"] = normalized_command(command)
    return payload


def contract_sha256(card: dict) -> str:
    return sha256_text(canonical_json(contract_payload(card)))


def card_paths(card: dict) -> dict:
    """Return the existing path fields without inventing missing ones."""
    result = {"output": "", "control_dir": "", "owned": "", "receipt": "",
              "owned_terminal": "", "owned_mirror": "", "receipt_mirror": ""}
    if isinstance(card.get("output"), str):
        result["output"] = card["output"]
    if isinstance(card.get("control_dir"), str):
        result["control_dir"] = card["control_dir"]
    owned = card.get("owned")
    if isinstance(owned, dict):
        result["owned"] = str(owned.get("path") or "")
        result["owned_mirror"] = str(owned.get("mirror") or "")
    elif isinstance(owned, str):
        result["owned"] = owned
    receipt = card.get("runtime_receipt")
    if isinstance(receipt, dict):
        result["receipt"] = str(receipt.get("path") or "")
        result["receipt_mirror"] = str(receipt.get("mirror") or "")
    elif isinstance(receipt, str):
        result["receipt"] = receipt
    terminal = card.get("owned_terminal")
    if isinstance(terminal, dict):
        result["owned_terminal"] = str(terminal.get("path") or "")
    elif isinstance(terminal, str):
        result["owned_terminal"] = terminal
    return result


def resolve_control(card: dict) -> Path | None:
    raw = card_paths(card)["control_dir"]
    if not raw:
        raw = find_flag_value(card.get("command") or [], ("--control-dir",))
    if not raw:
        output = card_paths(card)["output"] or find_flag_value(
            card.get("command") or [], ("--output",))
        if output:
            raw = output + ".control"
    return Path(raw).resolve() if raw else None


def resolve_output(card: dict) -> Path | None:
    raw = card_paths(card)["output"] or find_flag_value(
        card.get("command") or [], ("--output",))
    return Path(raw).resolve() if raw else None


def label_info(card: dict) -> tuple[str, list[str]]:
    command = card.get("command") or []
    labels = {}
    flags_used = []
    for flag in LABEL_FLAGS:
        for _, value in flag_occurrences(command, flag):
            labels.setdefault(value, []).append(flag)
            flags_used.append(flag)
    card_label = str(card.get("run_label") or "")
    if len(labels) > 1:
        raise AttemptError("E_LABEL_AMBIGUOUS",
                           "source command carries different label values: %s" % sorted(labels))
    argv_label = next(iter(labels)) if labels else ""
    if card_label and argv_label and card_label != argv_label:
        raise AttemptError("E_LABEL_AMBIGUOUS",
                           "run_label %r differs from argv label %r" % (card_label, argv_label))
    if card_label and not argv_label:
        raise AttemptError("E_RUN_LABEL_WITHOUT_ARGV",
                           "card has run_label %r but the command has no --label/--run" % card_label)
    return argv_label or card_label, sorted(set(flags_used))


def safe_label(value: str, label: str) -> str:
    value = str(value or "").strip()
    if not value:
        raise AttemptError("E_LABEL_REQUIRED", "%s is required for this source card" % label)
    if len(value) > 80 or not re.match(r"^[^\s/\\:*?\"<>|]+$", value):
        raise AttemptError("E_LABEL_INVALID",
                           "%s must be 1..80 chars and contain no path/quote characters" % label)
    return value


def safe_attempt_id(value: str) -> str:
    value = str(value or "").strip()
    if not value:
        value = dt.datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3)
    if not re.match(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$", value):
        raise AttemptError("E_ATTEMPT_ID",
                           "attempt id must match [A-Za-z0-9][A-Za-z0-9._-]{0,63}")
    return value


def path_key(value: str | Path) -> str:
    return os.path.normcase(os.path.abspath(str(value)))


def path_equal(left: str | Path, right: str | Path) -> bool:
    return path_key(left) == path_key(right)


def ensure_absolute(value: str, label: str) -> Path:
    path = Path(value)
    if not path.is_absolute():
        raise AttemptError("E_RELATIVE_PATH", "%s must be absolute: %s" % (label, value))
    return path.resolve()


def derive_one_path(old_value: str, old_output: Path, new_output: Path,
                    old_label: str, new_label: str, attempt_id: str,
                    label: str) -> Path:
    if not old_value:
        raise AttemptError("E_DERIVE_PATH", "%s is empty" % label)
    old_path = Path(old_value)
    if not old_path.is_absolute():
        raise AttemptError("E_RELATIVE_PATH", "%s must be absolute: %s" % (label, old_value))
    if is_within(old_path, old_output):
        return (new_output / old_path.resolve().relative_to(old_output.resolve())).resolve()
    name = old_path.name
    if old_label and old_label in name:
        return old_path.with_name(name.replace(old_label, new_label)).resolve()
    if attempt_id:
        return old_path.with_name(old_path.stem + "-" + attempt_id + old_path.suffix).resolve()
    raise AttemptError("E_DERIVE_PATH",
                       "cannot derive %s without changing an input path: %s" % (label, old_value))


def check_new_path(path: Path, old_value: str, label: str) -> None:
    assert_allowed(path, label)
    if old_value and path_equal(path, old_value):
        raise AttemptError("E_PATH_UNCHANGED", "%s still points at the old path: %s" % (label, path))
    if path.exists() and path.is_file():
        raise AttemptError("E_PATH_EXISTS", "%s is an existing file: %s" % (label, path))


def check_new_dir(path: Path, old_value: str, label: str, *,
                  allow_non_empty: bool) -> None:
    assert_allowed(path, label)
    if old_value and path_equal(path, old_value):
        raise AttemptError("E_PATH_UNCHANGED", "%s still points at the old path: %s" % (label, path))
    if path.exists():
        if not path.is_dir():
            raise AttemptError("E_PATH_EXISTS", "%s is not a directory: %s" % (label, path))
        if any(path.iterdir()) and not allow_non_empty:
            raise AttemptError("E_OUTPUT_NOT_EMPTY",
                               "%s exists and is not empty: %s" % (label, path))


def deep_copy(value):
    return json.loads(json.dumps(value, ensure_ascii=False))


def diff_paths(before, after, prefix: str = "") -> list[str]:
    paths: list[str] = []
    if type(before) is not type(after):
        return [prefix or "<root>"]
    if isinstance(before, dict):
        for key in sorted(set(before) | set(after)):
            path = (prefix + "." + key) if prefix else key
            if key not in before or key not in after:
                paths.append(path)
            else:
                paths.extend(diff_paths(before[key], after[key], path))
        return paths
    if isinstance(before, list):
        if len(before) != len(after):
            return [prefix or "<root>"]
        for index, (left, right) in enumerate(zip(before, after)):
            paths.extend(diff_paths(left, right, "%s[%d]" % (prefix, index)))
        return paths
    if before != after:
        return [prefix or "<root>"]
    return []


def assert_allowed_diff(before: dict, after: dict, changed_command_indices: set[int]) -> list[str]:
    changes = diff_paths(before, after)
    allowed_top = {
        "command", "name", "status", "not_started", "no_auto_start", "tvp_started",
        "created_local", "output", "control_dir", "owned", "runtime_receipt",
        "owned_terminal", "run_label", "same_source_attempt",
    }
    for path in changes:
        top = re.split(r"[.\[]", path, maxsplit=1)[0]
        if top not in allowed_top:
            raise AttemptError("E_DERIVE_UNSAFE",
                               "unexpected field changed outside the allowed set: %s" % path)
        if top == "command":
            match = re.match(r"^command\[(\d+)\]$", path)
            if not match or int(match.group(1)) not in changed_command_indices:
                raise AttemptError("E_DERIVE_UNSAFE",
                                   "unexpected command token changed: %s" % path)
        if top in ("owned", "runtime_receipt") and "." in path:
            leaf = path.rsplit(".", 1)[-1]
            if leaf not in ("path", "mirror"):
                raise AttemptError("E_DERIVE_UNSAFE",
                                   "unexpected %s subfield changed: %s" % (top, path))
        if top == "owned_terminal" and "." in path:
            raise AttemptError("E_DERIVE_UNSAFE",
                               "unexpected owned_terminal subfield changed: %s" % path)
    return changes


def raw_creation(data) -> object:
    """Return the recorded creation token without numeric/string coercion."""
    if not isinstance(data, dict):
        return ""
    obj = data.get("owned_process") if isinstance(data.get("owned_process"), dict) else data
    for key in ("creation_filetime_exact", "original_creation_filetime_decimal",
                "original_filetime", "creation_filetime_raw", "creation_filetime",
                "creation_time"):
        if key in obj and obj[key] not in (None, ""):
            return obj[key]
    return ""


def strip_flag(command: list[str], flag: str) -> list[str]:
    result: list[str] = []
    index = 0
    while index < len(command):
        if command[index] == flag:
            index += 2 if index + 1 < len(command) else 1
            continue
        result.append(command[index])
        index += 1
    return result


def same_identity(left: dict | None, right: dict | None) -> bool:
    if not left or not right:
        return False
    return (str(left.get("pid")) == str(right.get("pid"))
            and str(left.get("creation_filetime_exact"))
            == str(right.get("creation_filetime_exact")))


def inspect_attempt(task, card_or_paths: dict, control_dir: Path | None,
                    output_dir: Path | None) -> dict:
    command = card_or_paths.get("command") if isinstance(card_or_paths, dict) else []
    if not isinstance(command, list):
        command = []
    paths = card_paths(card_or_paths) if isinstance(card_or_paths, dict) else {}
    terminal = None
    terminal_path = None
    if control_dir is not None:
        for name in ("terminal-receipt.json", "terminal-receipt.recovery.json"):
            candidate = control_dir / name
            if candidate.is_file():
                try:
                    terminal = read_json(candidate)
                    terminal_path = candidate
                except (OSError, json.JSONDecodeError, UnicodeDecodeError):
                    terminal = None
                    terminal_path = None
                break
    runner_candidates: list[Path] = []
    if control_dir is not None:
        for name in ("owned-process.json", "owned_process.json"):
            candidate = control_dir / name
            if candidate.is_file():
                runner_candidates.append(candidate)
    for key in ("owned", "owned_mirror"):
        raw = paths.get(key)
        if raw:
            path = Path(raw)
            if output_dir is not None and is_within(path, output_dir):
                continue
            runner_candidates.append(path)
    extra_terminal: list[str] = []
    if paths.get("receipt"):
        extra_terminal.append(paths["receipt"])
    if paths.get("receipt_mirror"):
        extra_terminal.append(paths["receipt_mirror"])
    if paths.get("owned_terminal"):
        extra_terminal.append(paths["owned_terminal"])

    terminal_game_raw = None
    if isinstance(terminal, dict) and isinstance(terminal.get("game_owned"), dict):
        terminal_game_raw = terminal.get("game_owned")

    runner_alive = False
    runner_owned = None
    raw_runner_value = ""
    for candidate in runner_candidates:
        try:
            data = read_json(candidate)
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            continue
        extracted = task.extract_owned(data)
        if not extracted:
            continue
        if runner_owned is None:
            runner_owned = extracted
            raw_runner_value = raw_creation(data)
        if task.owned_alive(extracted):
            runner_alive = True
            break
    if runner_owned is None and isinstance(terminal, dict):
        extracted = task.extract_owned(terminal.get("owned"))
        if extracted:
            runner_owned = extracted
            raw_runner_value = raw_creation(terminal.get("owned"))
            runner_alive = task.owned_alive(extracted)
    if runner_owned is not None and raw_runner_value not in (None, ""):
        runner_owned = dict(runner_owned)
        runner_owned["creation_filetime_exact"] = raw_runner_value
    # If the card's "owned" path actually records the game, do not call it the
    # runner.  The terminal's explicit game_owned is the discriminator.
    if terminal_game_raw is not None and same_identity(runner_owned, terminal_game_raw):
        runner_owned = None
        runner_alive = False

    # discover_receipts treats --owned-out as a possible game owned path.  Some
    # cards (for example the AM card) use that flag for the runner instead, so
    # ask it without the flag and handle --owned-out explicitly below.
    discovery_command = strip_flag(command, "--owned-out")
    found = task.discover_receipts(discovery_command, output_dir, control_dir or Path("."),
                                   tuple(extra_terminal), ())
    runner_receipt = found.get("runner_receipt")
    game_owned = found.get("game_owned")
    raw_game_value = ""
    if game_owned is not None:
        raw_game_path = str(game_owned.get("receipt_path") or "")
        if raw_game_path and Path(raw_game_path).is_file():
            try:
                raw_game_value = raw_creation(read_json(Path(raw_game_path)))
            except (OSError, json.JSONDecodeError, UnicodeDecodeError):
                raw_game_value = ""
        if same_identity(game_owned, runner_owned):
            game_owned = None
            raw_game_value = ""
    if game_owned is None and terminal_game_raw is not None:
        game_owned = task.extract_owned(terminal_game_raw)
        raw_game_value = raw_creation(terminal_game_raw)
    if game_owned is None:
        owned_out = find_flag_value(command, ("--owned-out",))
        if owned_out and Path(owned_out).is_file():
            try:
                data = read_json(Path(owned_out))
            except (OSError, json.JSONDecodeError, UnicodeDecodeError):
                data = None
            extracted = task.extract_owned(data) if data else None
            if extracted and not same_identity(extracted, runner_owned):
                game_owned = extracted
                raw_game_value = raw_creation(data)
    if game_owned is not None:
        game_owned = {
            "pid": game_owned.get("pid"),
            "creation_filetime_exact": (raw_game_value
                                        if raw_game_value not in (None, "")
                                        else game_owned.get("creation_filetime_exact", "")),
            "exe": str(game_owned.get("exe") or ""),
            "receipt_path": str(game_owned.get("receipt_path") or ""),
            "source": str(game_owned.get("source") or ""),
        }
    game_alive = bool(game_owned and task.owned_alive(game_owned))
    terminal_is_terminal = False
    terminal_reason = ""
    terminal_exit = None
    if isinstance(terminal, dict):
        terminal_is_terminal = bool(terminal.get("is_terminal") and terminal.get("final"))
        block = terminal.get("terminal") if isinstance(terminal.get("terminal"), dict) else {}
        terminal_reason = str(block.get("reason") or block.get("terminal_reason") or "")
        terminal_exit = block.get("exit_code")
        if terminal.get("runner_alive") is True:
            runner_alive = True
    runner_summary = (runner_receipt or {}).get("summary") or {}
    capacity_markers = {
        "free_mib": runner_summary.get("free_mib"),
        "threshold_mib": runner_summary.get("threshold_mib"),
        "capacity": runner_summary.get("capacity"),
    }
    has_capacity_marker = any(value not in (None, "", False)
                              for value in capacity_markers.values())
    if runner_alive or game_alive:
        classification = "live"
    elif isinstance(terminal, dict) and terminal_is_terminal:
        classification = "terminal"
    elif control_dir is None or not control_dir.exists():
        classification = "not_started"
    elif isinstance(terminal, dict) and not terminal_is_terminal:
        classification = "not_terminal"
    elif runner_receipt:
        classification = "terminal_receipt_only"
    else:
        classification = "unknown"
    if classification == "terminal" and not game_owned and (
            has_capacity_marker or "capacity" in terminal_reason.casefold()
            or terminal_exit in (1, 2)):
        classification = "terminal_no_game"
    return {
        "control_dir": str(control_dir) if control_dir else "",
        "output_dir": str(output_dir) if output_dir else "",
        "terminal_path": str(terminal_path) if terminal_path else "",
        "terminal_bytes": terminal_path.stat().st_size if terminal_path and terminal_path.is_file() else 0,
        "terminal_sha256": sha256_file(terminal_path) if terminal_path and terminal_path.is_file() else "",
        "terminal_is_terminal": terminal_is_terminal,
        "terminal_reason": terminal_reason,
        "terminal_exit_code": terminal_exit,
        "runner_receipt": {
            "path": (runner_receipt or {}).get("path", ""),
            "sha256": (runner_receipt or {}).get("sha256", ""),
            "summary": runner_summary,
        } if runner_receipt else None,
        "runner_owned": {
            "pid": (runner_owned or {}).get("pid"),
            "creation_filetime_exact": (runner_owned or {}).get("creation_filetime_exact", ""),
        } if runner_owned else None,
        "runner_alive": runner_alive,
        "game_owned": game_owned,
        "game_alive": game_alive,
        "owned_clear": not runner_alive and not game_alive,
        "clean_terminal": classification in ("terminal", "terminal_no_game") and not runner_alive and not game_alive,
        "classification": classification,
        "capacity_markers": capacity_markers if has_capacity_marker else None,
    }


def inspect_card(task, card: dict, control_dir: Path | None = None) -> dict:
    return inspect_attempt(task, card, control_dir or resolve_control(card), resolve_output(card))


def require_source_terminal(state: dict) -> None:
    if state["classification"] == "live":
        raise AttemptError("E_SOURCE_ATTEMPT_LIVE",
                           "source runner or game-owned process is still alive: %s"
                           % (state.get("game_owned") or state.get("runner_owned")))
    if state["classification"] in ("not_started", "unknown", "not_terminal", "terminal_receipt_only"):
        raise AttemptError("E_SOURCE_TERMINAL_UNKNOWN",
                           "source attempt has no unambiguous terminal receipt: %s"
                           % state["classification"])
    if not state["clean_terminal"]:
        raise AttemptError("E_SOURCE_CLEANUP_UNKNOWN",
                           "source terminal exists but owned cleanup is not clear: runner_alive=%s game_alive=%s"
                           % (state["runner_alive"], state["game_alive"]))


def iter_pin_records(value, prefix: str = "") -> list[tuple[str, str, str, int | None]]:
    records: list[tuple[str, str, str, int | None]] = []
    if isinstance(value, dict):
        path = value.get("path")
        sha = value.get("sha256")
        if isinstance(path, str) and isinstance(sha, str) and re.match(r"^[0-9a-fA-F]{64}$", sha):
            size = value.get("bytes")
            try:
                size_int = int(size) if size is not None else None
            except (TypeError, ValueError):
                size_int = None
            records.append((prefix or "pin", path, sha, size_int))
        for key, child in value.items():
            if isinstance(child, (dict, list)):
                records.extend(iter_pin_records(child, (prefix + "." + key) if prefix else key))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            records.extend(iter_pin_records(child, "%s[%d]" % (prefix, index)))
    return records


def verify_pins(card: dict) -> dict:
    records: list[tuple[str, str, str, int | None]] = []
    for key in ("sources", "frozen", "prefix_resume", "checkpoint", "precondition",
                "closure", "static_check", "revision_source_compile", "fast_input",
                "runtime_display", "entry", "acceptance"):
        if key in card:
            records.extend(iter_pin_records(card[key], key))
    fast_input = card.get("fast_input")
    if isinstance(fast_input, dict):
        module = fast_input.get("module")
        module_sha = fast_input.get("module_sha256")
        module_bytes = fast_input.get("module_bytes")
        if isinstance(module, str) and isinstance(module_sha, str):
            try:
                size = int(module_bytes) if module_bytes is not None else None
            except (TypeError, ValueError):
                size = None
            records.append(("fast_input.module", module, module_sha, size))
    for key in ("source_manifest",):
        if isinstance(card.get(key), str) and isinstance(card.get(key + "_sha256"), str):
            records.append((key, card[key], card[key + "_sha256"], None))
    for key in ("candidate_manifest_sha256", "candidate_table_sha256",
                "candidate_global_story_state_sha256", "candidate_entry_events_sha256",
                "candidate_entry_state_sha256", "candidate_startup_sha256"):
        if key in card and not any(record[2].casefold() == str(card[key]).casefold()
                                   for record in records):
            records.append((key, "", str(card[key]), None))
    command = card.get("command") if isinstance(card.get("command"), list) else []
    for index, token in enumerate(command[:-1]):
        if not token.startswith("--") or token.startswith("--no-"):
            continue
        sha_flag = token + "-sha256"
        if sha_flag not in command and (token + "_sha256") in command:
            sha_flag = token + "_sha256"
        sha = find_flag_value(command, (sha_flag,))
        if not sha or not re.match(r"^[0-9a-fA-F]{64}$", sha):
            continue
        if token in command:
            value_index = index + 1
            if value_index < len(command):
                value = command[value_index]
                if not value.startswith("--") and Path(value).is_file():
                    records.append(("argv:" + token, value, sha, None))
    checked_files = 0
    checked_bytes = 0
    drift: list[dict] = []
    missing: list[dict] = []
    unverified: list[dict] = []
    seen = set()
    for label, raw_path, expected, expected_bytes in records:
        if not raw_path:
            unverified.append({"label": label, "sha256": expected,
                               "reason": "no path paired with this pin"})
            continue
        path = Path(raw_path)
        key = (path_key(path), expected.casefold())
        if key in seen:
            continue
        seen.add(key)
        if not path.is_absolute():
            unverified.append({"label": label, "path": raw_path,
                               "reason": "relative path is not resolved"})
            continue
        if path.is_dir():
            unverified.append({"label": label, "path": raw_path,
                               "reason": "directory pin content is not hashed"})
            continue
        if not path.is_file():
            missing.append({"label": label, "path": raw_path, "sha256": expected})
            continue
        size = path.stat().st_size
        if size > MAX_PIN_BYTES:
            if expected_bytes is not None and expected_bytes != size:
                drift.append({"label": label, "path": raw_path, "field": "bytes",
                              "expected": expected_bytes, "actual": size})
            unverified.append({"label": label, "path": raw_path, "bytes": size,
                               "reason": "larger than the pin hash cap"})
            continue
        actual = sha256_file(path)
        checked_files += 1
        checked_bytes += size
        if expected_bytes is not None and expected_bytes != size:
            drift.append({"label": label, "path": raw_path, "field": "bytes",
                          "expected": expected_bytes, "actual": size})
        if actual.casefold() != expected.casefold():
            drift.append({"label": label, "path": raw_path, "field": "sha256",
                          "expected": expected.casefold(), "actual": actual})
    if missing:
        raise AttemptError("E_SOURCE_PIN_MISSING",
                           "pinned source file(s) missing: %s"
                           % json.dumps(missing[:5], ensure_ascii=False))
    if drift:
        raise AttemptError("E_SOURCE_PIN_DRIFT",
                           "pinned source changed; refuse same-source retry: %s"
                           % json.dumps(drift[:5], ensure_ascii=False))
    return {
        "checked_files": checked_files,
        "checked_bytes": checked_bytes,
        "unverified": unverified[:20],
        "unverified_count": len(unverified),
        "drift": [],
        "missing": [],
        "note": "only explicitly pinned files are read; directory contents and large pins are listed as unverified, not treated as pass",
    }


def sibling_cards(source_path: Path, source_contract: str) -> list[tuple[Path, dict]]:
    parent = source_path.parent
    if not parent.is_dir():
        return []
    results: list[tuple[Path, dict]] = []
    budget = MAX_SIBLING_BYTES
    count = 0
    stem = source_path.stem
    prefix = re.sub(r"[-_]?\d+$", "", stem) or stem
    try:
        entries = [entry for entry in parent.iterdir()
                   if entry.is_file() and entry.suffix.casefold() == ".json"]
    except OSError:
        return []

    def rank(entry: Path) -> tuple:
        name = entry.name.casefold()
        related = name.startswith(prefix.casefold()) or name.startswith(stem.casefold())
        try:
            mtime = entry.stat().st_mtime
        except OSError:
            mtime = 0.0
        return (0 if related else 1, -mtime, name)

    for entry in sorted(entries, key=rank):
        if count >= MAX_SIBLING_FILES or budget <= 0:
            break
        try:
            size = entry.stat().st_size
        except OSError:
            continue
        if size > 1024 * 1024:
            continue
        count += 1
        budget -= size
        try:
            data = read_json(entry)
        except (OSError, json.JSONDecodeError, UnicodeDecodeError):
            continue
        if not isinstance(data, dict) or not isinstance(data.get("command"), list):
            continue
        if data.get("output") is None and data.get("control_dir") is None:
            continue
        try:
            if contract_sha256(data) != source_contract:
                continue
        except AttemptError:
            continue
        results.append((entry.resolve(), data))
    return results


def ledger_path(card_parent: Path) -> Path:
    return card_parent / "same-source-attempt-ledger.json"


def load_ledger(path: Path) -> dict:
    if not path.is_file():
        return {"schema": SCHEMA_LEDGER, "entries": [], "updated_local": ""}
    try:
        data = read_json(path)
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise AttemptError("E_LEDGER_INVALID", "cannot read attempt ledger: %s" % exc)
    if not isinstance(data, dict) or data.get("schema") != SCHEMA_LEDGER \
            or not isinstance(data.get("entries"), list):
        raise AttemptError("E_LEDGER_INVALID", "unexpected ledger schema: %s" % path)
    return data


def reconcile_ledger(task, ledger: dict) -> dict:
    for entry in ledger.get("entries", []):
        control = Path(entry["control_dir"]) if entry.get("control_dir") else None
        output = Path(entry["output"]) if entry.get("output") else None
        card = {}
        card_path = Path(entry["card_path"]) if entry.get("card_path") else None
        if card_path and card_path.is_file():
            try:
                card = read_json(card_path)
            except (OSError, json.JSONDecodeError, UnicodeDecodeError):
                card = {}
        state = inspect_attempt(task, card, control, output)
        if state["classification"] == "live":
            entry["state"] = "live"
        elif state["clean_terminal"]:
            entry["state"] = "terminal"
        elif state["classification"] == "not_started":
            entry["state"] = entry.get("state") or "derived"
        elif state["classification"] in ("unknown", "not_terminal", "terminal_receipt_only"):
            entry["state"] = "unknown"
        entry["checked_terminal"] = {
            "classification": state["classification"],
            "terminal_path": state["terminal_path"],
            "terminal_sha256": state["terminal_sha256"],
            "runner_alive": state["runner_alive"],
            "game_alive": state["game_alive"],
        }
        entry["updated_local"] = now_local()
    return ledger


def ledger_previous_attempt(ledger: dict, source_contract: str) -> dict | None:
    candidates = [entry for entry in ledger.get("entries", [])
                  if entry.get("source_contract_sha256") == source_contract
                  and entry.get("state") == "terminal"]
    if not candidates:
        return None
    candidates.sort(key=lambda entry: str(entry.get("updated_local") or ""))
    return candidates[-1]


def check_ledger_conflicts(ledger: dict, source_contract: str, attempt_id: str) -> list[dict]:
    previous = []
    for entry in ledger.get("entries", []):
        if entry.get("source_contract_sha256") != source_contract:
            continue
        if entry.get("attempt_id") == attempt_id:
            raise AttemptError("E_ATTEMPT_EXISTS", "attempt id already in ledger: %s" % attempt_id)
        state = entry.get("state")
        if state == "live":
            raise AttemptError("E_SAME_SOURCE_LIVE",
                               "same-source attempt is live: %s" % entry.get("card_path"))
        if state in ("derived", "started", "unknown"):
            raise AttemptError("E_SAME_SOURCE_PENDING",
                               "same-source attempt is not clearly terminal: %s (%s)"
                               % (entry.get("card_path"), state))
        if state == "terminal":
            previous.append(entry)
    return previous


def acquire_lock(task, lock_path: Path) -> None:
    """Exclusive one-shot lock in the new card directory.

    The task module's process_facts is used so the lock's stale check and the
    run/owned checks use the same exact PID + creation FILETIME contract.
    """
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    if lock_path.exists():
        stale = False
        try:
            if time.time() - lock_path.stat().st_mtime > LOCK_STALE_SECONDS:
                stale = True
            else:
                pid_text = lock_path.read_text(encoding="utf-8", errors="replace").strip()
                if pid_text.isdigit():
                    facts = task.process_facts(int(pid_text))
                    stale = not facts.get("alive")
                elif time.time() - lock_path.stat().st_mtime > 60:
                    stale = True
        except OSError:
            stale = False
        if stale:
            try:
                lock_path.unlink()
            except OSError:
                pass
    try:
        fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise AttemptError("E_LOCKED",
                           "another same-source attempt call holds the lock: %s" % lock_path)
    os.write(fd, str(os.getpid()).encode("ascii"))
    os.close(fd)


def release_lock(lock_path: Path) -> None:
    try:
        lock_path.unlink()
    except OSError:
        pass


def select_previous(siblings: list[dict], ledger_previous: dict | None) -> dict | None:
    candidates = []
    for sibling in siblings:
        state = sibling.get("state") or {}
        if state.get("clean_terminal"):
            candidates.append({
                "card_path": sibling["card_path"],
                "control_dir": state.get("control_dir", ""),
                "terminal_path": state.get("terminal_path", ""),
                "terminal_sha256": state.get("terminal_sha256", ""),
                "terminal_reason": state.get("terminal_reason", ""),
                "terminal_exit_code": state.get("terminal_exit_code"),
                "classification": state.get("classification", ""),
                "game_owned": state.get("game_owned"),
                "sort_key": state.get("terminal_sha256", ""),
            })
    if ledger_previous:
        candidates.append({
            "card_path": ledger_previous.get("card_path", ""),
            "control_dir": ledger_previous.get("control_dir", ""),
            "terminal_path": (ledger_previous.get("checked_terminal") or {}).get("terminal_path", ""),
            "terminal_sha256": (ledger_previous.get("checked_terminal") or {}).get("terminal_sha256", ""),
            "terminal_reason": (ledger_previous.get("checked_terminal") or {}).get("classification", ""),
            "terminal_exit_code": None,
            "classification": (ledger_previous.get("checked_terminal") or {}).get("classification", ""),
            "game_owned": (ledger_previous.get("source_terminal") or {}).get("game_owned"),
            "sort_key": ledger_previous.get("updated_local", ""),
        })
    if not candidates:
        return None
    candidates.sort(key=lambda item: str(item.get("sort_key") or ""))
    return candidates[-1]


def derive_command(source: dict, old_output: Path, new_output: Path,
                   old_control: Path | None, new_control: Path,
                   old_label: str, new_label: str,
                   new_owned: Path | None, new_receipt: Path | None) -> tuple[list[str], list[int]]:
    command = list(source["command"])
    changed: list[int] = []

    for flag in LABEL_FLAGS:
        changed.extend(replace_flag(command, flag, new_label, old_label if old_label else None))
    changed.extend(replace_flag(command, "--output", str(new_output)))
    if old_control is not None:
        changed.extend(replace_flag(command, "--control-dir", str(new_control)))
    if new_owned is not None:
        changed.extend(replace_flag(command, "--owned-out", str(new_owned)))
    if new_receipt is not None:
        changed.extend(replace_flag(command, "--receipt-out", str(new_receipt)))

    # Only values of known flags were rewritten.  A leftover exact old path or
    # label token would leave the new card pointing at a consumed artifact, so
    # refuse instead of doing a blind global string replacement.
    old_tokens = [str(old_output)]
    if old_control is not None:
        old_tokens.append(str(old_control))
    if old_label:
        old_tokens.append(old_label)
    for index, token in enumerate(command):
        if not isinstance(token, str) or token.startswith("--"):
            continue
        for old_token in old_tokens:
            if path_equal(token, old_token) if Path(token).is_absolute() else token == old_token:
                raise AttemptError(
                    "E_UNSAFE_TOKEN",
                    "command still carries an exact old token at index %d (sha256 %s); "
                    "only known flag values are rewritten"
                    % (index, sha256_text(token)[:16]))
    return command, sorted(set(changed))


def derive_mapping(old_value, old_output: Path, new_output: Path,
                   old_label: str, new_label: str, attempt_id: str,
                   label: str) -> dict:
    """Derive path/mirror separately so a distinct mirror is not collapsed."""
    result: dict[str, str] = {}
    if isinstance(old_value, dict):
        for sub in ("path", "mirror"):
            value = old_value.get(sub)
            if isinstance(value, str) and value:
                result[sub] = str(derive_one_path(
                    value, old_output, new_output, old_label, new_label,
                    attempt_id, label + "." + sub))
    elif isinstance(old_value, str) and old_value:
        result["path"] = str(derive_one_path(
            old_value, old_output, new_output, old_label, new_label,
            attempt_id, label))
    return result


def build_derived_card(source: dict, source_path: Path, source_sha: str,
                       source_bytes: int, source_state: dict, previous: dict | None,
                       contract_sha: str, args, attempt_id: str,
                       new_output: Path, new_control: Path,
                       new_owned: Path | None, new_receipt: Path | None,
                       new_terminal: Path | None, new_label: str,
                       old_label: str, old_output: Path, old_control: Path | None,
                       changed_command_indices: list[int]) -> dict:
    card = deep_copy(source)
    card["command"], _ = derive_command(
        source, old_output, new_output, old_control, new_control,
        old_label, new_label, new_owned, new_receipt)
    if "output" in card:
        card["output"] = str(new_output)
    if "control_dir" in card:
        card["control_dir"] = str(new_control)
    if new_owned is not None:
        owned = card.get("owned")
        if isinstance(owned, dict):
            derived = derive_mapping(source.get("owned"), old_output, new_output,
                                     old_label, new_label, attempt_id, "owned")
            for sub, value in derived.items():
                if sub in owned:
                    owned[sub] = value
        elif isinstance(owned, str):
            card["owned"] = str(new_owned)
    if new_receipt is not None:
        receipt = card.get("runtime_receipt")
        if isinstance(receipt, dict):
            derived = derive_mapping(source.get("runtime_receipt"), old_output, new_output,
                                     old_label, new_label, attempt_id, "runtime_receipt")
            for sub, value in derived.items():
                if sub in receipt:
                    receipt[sub] = value
        elif isinstance(receipt, str):
            card["runtime_receipt"] = str(new_receipt)
    if new_terminal is not None and "owned_terminal" in card:
        terminal = card["owned_terminal"]
        if isinstance(terminal, str):
            card["owned_terminal"] = str(new_terminal)
        elif isinstance(terminal, dict):
            derived = derive_mapping(source.get("owned_terminal"), old_output, new_output,
                                     old_label, new_label, attempt_id, "owned_terminal")
            for sub in ("path", "mirror"):
                if sub in terminal and sub in derived:
                    terminal[sub] = derived[sub]
    if "run_label" in card:
        card["run_label"] = new_label
    source_name = str(source.get("name") or "")
    card["name"] = (new_label or new_output.name) + "-same-source-" + attempt_id
    card["status"] = "ready_not_started"
    card["not_started"] = True
    card["no_auto_start"] = True
    card["tvp_started"] = False
    card["created_local"] = now_local()
    card["same_source_attempt"] = {
        "schema": SCHEMA_CARD,
        "attempt_id": attempt_id,
        "derived_at": now_local(),
        "source": {
            "path": str(source_path),
            "sha256": source_sha,
            "bytes": source_bytes,
            "name": source_name,
        },
        "source_contract_sha256": contract_sha,
        "grant_ref": str(args.grant_ref or ""),
        "only_changed": [],
        "source_terminal": {
            "control_dir": source_state.get("control_dir", ""),
            "terminal_path": source_state.get("terminal_path", ""),
            "terminal_sha256": source_state.get("terminal_sha256", ""),
            "terminal_bytes": source_state.get("terminal_bytes", 0),
            "is_terminal": source_state.get("terminal_is_terminal"),
            "reason": source_state.get("terminal_reason", ""),
            "exit_code": source_state.get("terminal_exit_code"),
            "classification": source_state.get("classification", ""),
            "game_owned": source_state.get("game_owned"),
            "runner_alive": source_state.get("runner_alive"),
            "game_alive": source_state.get("game_alive"),
        },
        "previous_same_source_attempt": previous,
        "guard_unchanged": True,
        "window_unchanged": True,
        "business_pass": None,
        "non_claims": NON_CLAIMS,
    }
    return card


def derive_everything(task, source_path: Path, args) -> dict:
    source_path = source_path.resolve()
    assert_allowed(source_path, "source card")
    if not source_path.is_file():
        raise AttemptError("E_SOURCE_MISSING", str(source_path))
    source_bytes = source_path.stat().st_size
    source_sha = sha256_file(source_path)
    if args.source_sha256 and source_sha.casefold() != args.source_sha256.casefold():
        raise AttemptError("E_SOURCE_SHA",
                           "source card SHA mismatch: %s != %s" % (source_sha, args.source_sha256))
    source = read_json(source_path)
    if not isinstance(source, dict):
        raise AttemptError("E_SOURCE_INVALID", "source card is not a JSON object")
    command = source.get("command")
    if not isinstance(command, list) or not command or not all(isinstance(token, str) for token in command):
        raise AttemptError("E_SOURCE_INVALID", "source card has no complete command string array")
    for token in command:
        if SECRET_FLAG.match(token):
            raise AttemptError("E_SOURCE_ARGV_SECRET",
                               "source command contains a credential-like flag %s; refusing to copy or echo it"
                               % token.split("=", 1)[0])
    old_output = resolve_output(source)
    if old_output is None:
        raise AttemptError("E_SOURCE_INVALID", "source card has no output/--output")
    if not Path(str(old_output)).is_absolute():
        raise AttemptError("E_RELATIVE_PATH", "source output must be absolute: %s" % old_output)
    command_output = find_flag_value(command, ("--output",))
    if command_output:
        if not path_equal(command_output, old_output):
            raise AttemptError("E_OUTPUT_AMBIGUOUS",
                               "card output (%s) differs from command --output (%s)"
                               % (old_output, command_output))
    old_control = resolve_control(source)
    old_label, label_flags = label_info(source)
    contract_sha = contract_sha256(source)

    new_output = ensure_absolute(args.output, "new output")
    assert_allowed(new_output, "new output")
    if path_equal(new_output, old_output):
        raise AttemptError("E_PATH_UNCHANGED", "new output equals the source output")
    if is_within(new_output, old_output) or is_within(old_output, new_output):
        raise AttemptError("E_PATH_NESTED", "new output and source output must not contain each other")
    check_new_dir(new_output, str(old_output), "new output", allow_non_empty=False)
    attempt_id = safe_attempt_id(args.attempt_id)

    if args.label:
        new_label = safe_label(args.label, "--label")
    elif label_flags:
        raise AttemptError("E_LABEL_REQUIRED",
                           "source command has %s; pass --label for the new attempt" % ", ".join(label_flags))
    else:
        new_label = safe_label(new_output.name, "new label")
    if old_label and new_label == old_label:
        raise AttemptError("E_LABEL_UNCHANGED", "new label equals the source label: %s" % new_label)

    new_control = (ensure_absolute(args.control_dir, "new control")
                   if args.control_dir else Path(str(new_output) + ".control"))
    assert_allowed(new_control, "new control")
    if old_control is not None and path_equal(new_control, old_control):
        raise AttemptError("E_PATH_UNCHANGED", "new control equals the source control")
    if is_within(new_control, new_output) or is_within(new_output, new_control):
        raise AttemptError("E_PATH_NESTED", "new control and new output must not contain each other")
    check_new_dir(new_control, str(old_control) if old_control else "", "new control", allow_non_empty=False)

    old_owned = card_paths(source)["owned"] or find_flag_value(command, ("--owned-out",))
    old_receipt = card_paths(source)["receipt"] or find_flag_value(command, ("--receipt-out",))
    old_terminal = card_paths(source)["owned_terminal"]
    new_owned = None
    if args.owned:
        new_owned = ensure_absolute(args.owned, "new owned")
    elif old_owned:
        new_owned = derive_one_path(old_owned, old_output, new_output, old_label,
                                     new_label, attempt_id, "owned")
    new_receipt = None
    if args.runtime_receipt:
        new_receipt = ensure_absolute(args.runtime_receipt, "new runtime receipt")
    elif old_receipt:
        new_receipt = derive_one_path(old_receipt, old_output, new_output, old_label,
                                       new_label, attempt_id, "runtime receipt")
    new_terminal = None
    if args.owned_terminal:
        new_terminal = ensure_absolute(args.owned_terminal, "new owned terminal")
    elif old_terminal:
        new_terminal = derive_one_path(old_terminal, old_output, new_output, old_label,
                                        new_label, attempt_id, "owned terminal")
    for label, path, old in (("new owned", new_owned, old_owned),
                             ("new runtime receipt", new_receipt, old_receipt),
                             ("new owned terminal", new_terminal, old_terminal)):
        if path is None:
            continue
        assert_allowed(path, label)
        if old and path_equal(path, old):
            raise AttemptError("E_PATH_UNCHANGED", "%s still points at the old path: %s" % (label, path))
        if path.exists():
            raise AttemptError("E_PATH_EXISTS", "%s already exists: %s" % (label, path))

    card_out = (ensure_absolute(args.card_out, "card out") if args.card_out
                else (Path(str(new_output) + ".attempt") / ("ready-" + attempt_id + ".json")))
    assert_allowed(card_out, "card out")
    if card_out.exists():
        raise AttemptError("E_CARD_EXISTS", "derived card already exists: %s" % card_out)
    if is_within(card_out, new_output) or is_within(card_out, new_control):
        raise AttemptError("E_PATH_NESTED", "derived card must not be inside the new output/control")

    lock_path = card_out.parent / ".same-source-attempt.lock"
    acquire_lock(task, lock_path)
    try:
        ledger = reconcile_ledger(task, load_ledger(ledger_path(card_out.parent)))
        previous_from_ledger = ledger_previous_attempt(ledger, contract_sha)
        check_ledger_conflicts(ledger, contract_sha, attempt_id)

        pin_summary = verify_pins(source)
        source_state = inspect_card(task, source, old_control)
        require_source_terminal(source_state)

        siblings = []
        for sibling_path, sibling_card in sibling_cards(source_path, contract_sha):
            if sibling_path == source_path or sibling_path == card_out:
                continue
            state = inspect_card(task, sibling_card)
            siblings.append({
                "card_path": str(sibling_path),
                "card": sibling_card,
                "state": state,
            })
            if state["classification"] == "live":
                raise AttemptError("E_SAME_SOURCE_LIVE",
                                   "same-source sibling attempt is live: %s" % sibling_path)
            if state["classification"] in ("not_started", "unknown", "not_terminal",
                                           "terminal_receipt_only"):
                raise AttemptError("E_SAME_SOURCE_PENDING",
                                   "same-source sibling attempt is not clearly terminal: %s (%s)"
                                   % (sibling_path, state["classification"]))
            if not state["clean_terminal"]:
                raise AttemptError("E_SAME_SOURCE_CLEANUP_UNKNOWN",
                                   "same-source sibling terminal cleanup is not clear: %s" % sibling_path)
        previous = select_previous(siblings, previous_from_ledger)

        # Prove the command replacement is index-only before writing anything.
        trial_command, changed_indices = derive_command(
            source, old_output, new_output, old_control, new_control,
            old_label, new_label, new_owned, new_receipt)
        if not changed_indices:
            raise AttemptError("E_DERIVE_UNSAFE", "no allowed command token changed")
        card = build_derived_card(
            source, source_path, source_sha, source_bytes, source_state,
            previous, contract_sha, args, attempt_id, new_output, new_control,
            new_owned, new_receipt, new_terminal, new_label, old_label,
            old_output, old_control, changed_indices)
        if card.get("command") != trial_command:
            raise AttemptError("E_DERIVE_UNSAFE", "command derivation mismatch")
        changes = assert_allowed_diff(source, card, set(changed_indices))
        card["same_source_attempt"]["only_changed"] = changes
        write_json(card_out, card)
        card_sha = sha256_file(card_out)

        entry = {
            "attempt_id": attempt_id,
            "source_path": str(source_path),
            "source_sha256": source_sha,
            "source_contract_sha256": contract_sha,
            "card_path": str(card_out),
            "card_sha256": card_sha,
            "control_dir": str(new_control),
            "output": str(new_output),
            "state": "derived",
            "created_local": now_local(),
            "updated_local": now_local(),
            "grant_ref": str(args.grant_ref or ""),
            "changed": changes,
            "pins_checked_files": pin_summary["checked_files"],
            "pins_unverified_count": pin_summary["unverified_count"],
            "source_terminal": source_state,
            "previous": previous,
        }
        ledger["entries"].append(entry)
        ledger["updated_local"] = now_local()
        write_json(ledger_path(card_out.parent), ledger)

        return {
            "task": task,
            "source": source,
            "source_path": source_path,
            "source_sha": source_sha,
            "source_bytes": source_bytes,
            "source_state": source_state,
            "pin_summary": pin_summary,
            "contract_sha": contract_sha,
            "card": card,
            "card_path": card_out,
            "card_sha": card_sha,
            "new_output": new_output,
            "new_control": new_control,
            "new_owned": new_owned,
            "new_receipt": new_receipt,
            "new_terminal": new_terminal,
            "new_label": new_label,
            "old_label": old_label,
            "old_output": old_output,
            "old_control": old_control,
            "attempt_id": attempt_id,
            "changed": changes,
            "previous": previous,
            "ledger_path": ledger_path(card_out.parent),
            "lock_path": lock_path,
        }
    finally:
        release_lock(lock_path)


def update_ledger_entry(path: Path, attempt_id: str, state: str, extra: dict) -> None:
    try:
        ledger = load_ledger(path)
    except AttemptError:
        return
    for entry in ledger.get("entries", []):
        if entry.get("attempt_id") == attempt_id:
            entry["state"] = state
            entry["updated_local"] = now_local()
            entry.update(extra)
            break
    ledger["updated_local"] = now_local()
    try:
        write_json(path, ledger)
    except OSError:
        pass


def task_validate(task_tool: Path, card_path: Path, control_dir: Path) -> dict:
    command = [sys.executable, "-B", "-X", "utf8", str(task_tool), "validate",
               "--ready-request", str(card_path), "--control-dir", str(control_dir)]
    try:
        completed = subprocess.run(command, cwd=str(ROOT), capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=180,
                                   creationflags=CREATE_NO_WINDOW)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "E_VALIDATE_TIMEOUT", "detail": "task validate exceeded 180s",
                "returncode": None}
    except OSError as exc:
        return {"ok": False, "error": "E_VALIDATE_SPAWN", "detail": str(exc)[:300],
                "returncode": None}
    payload = None
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        payload = None
    if not isinstance(payload, dict):
        return {"ok": False, "error": "E_VALIDATE_OUTPUT",
                "detail": (completed.stderr or completed.stdout or "")[-500:],
                "returncode": completed.returncode}
    preflight = payload.get("preflight") if isinstance(payload.get("preflight"), dict) else {}
    cmd = payload.get("command") if isinstance(payload.get("command"), dict) else {}
    return {
        "ok": bool(payload.get("ok")) and completed.returncode == 0,
        "error": str(payload.get("error") or ""),
        "detail": str(payload.get("detail") or "")[:500],
        "returncode": completed.returncode,
        "check_only": bool(cmd.get("check_only") or preflight.get("check_only")),
        "executable_ready": bool(cmd.get("executable_ready", preflight.get("executable_ready", False))),
        "control_dir": str(payload.get("control_dir") or ""),
        "wait_cap_s": cmd.get("wait_cap_s") or preflight.get("wait_cap_s"),
        "window_s": cmd.get("window_s") or preflight.get("window_s"),
    }


def compact_task_run(payload: dict, returncode: int) -> dict:
    if not isinstance(payload, dict):
        return {"ok": False, "returncode": returncode, "error": "E_TASK_OUTPUT"}
    terminal = payload.get("terminal") if isinstance(payload.get("terminal"), dict) else {}
    owned = payload.get("owned_process") if isinstance(payload.get("owned_process"), dict) else {}
    game = payload.get("game_owned") if isinstance(payload.get("game_owned"), dict) else {}
    business = payload.get("business_terminal") if isinstance(payload.get("business_terminal"), dict) else {}
    receipt = payload.get("runner_receipt") if isinstance(payload.get("runner_receipt"), dict) else {}
    return {
        "ok": bool(payload.get("ok")),
        "returncode": returncode,
        "status": str(payload.get("status") or ""),
        "control_dir": str(payload.get("control_dir") or ""),
        "owned_process": {
            "pid": owned.get("pid"),
            "creation_filetime_exact": str(owned.get("creation_filetime_exact") or ""),
        } if owned else None,
        "game_owned": {
            "pid": game.get("pid"),
            "creation_filetime_exact": str(game.get("creation_filetime_exact") or ""),
            "exe": str(game.get("exe") or ""),
        } if game else None,
        "terminal": {
            "reason": terminal.get("reason"),
            "exit_code": terminal.get("exit_code"),
            "process_exit_code": terminal.get("process_exit_code"),
            "duration_s": terminal.get("duration_s"),
            "runner_alive": terminal.get("runner_alive"),
            "wait_cap_hit": terminal.get("wait_cap_hit"),
        },
        "runner_receipt": {
            "path": receipt.get("path", ""),
            "sha256": receipt.get("sha256", ""),
        } if receipt else None,
        "business_terminal": {
            key: business.get(key) for key in
            ("present", "status", "state", "stop_reason", "terminal_reason",
             "run_status", "exit_code", "game_exit_code", "terminated_by_harness",
             "remaining_tvp_count", "tvp_left", "target_reached", "cleanup")
            if key in business
        },
        "business_pass": None,
    }


def task_execute(task_tool: Path, card_path: Path, control_dir: Path, grant_ref: str) -> dict:
    command = [sys.executable, "-B", "-X", "utf8", str(task_tool), "run",
               "--ready-request", str(card_path), "--control-dir", str(control_dir),
               "--execute", "--grant-ref", grant_ref]
    started = time.time()
    try:
        completed = subprocess.run(command, cwd=str(ROOT), capture_output=True, text=True,
                                   encoding="utf-8", errors="replace",
                                   creationflags=CREATE_NO_WINDOW)
    except OSError as exc:
        return {"ok": False, "returncode": None, "error": "E_EXECUTE_SPAWN",
                "detail": str(exc)[:300], "duration_s": round(time.time() - started, 3)}
    payload = None
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        payload = None
    result = compact_task_run(payload, completed.returncode)
    result["duration_s"] = round(time.time() - started, 3)
    return result


def task_status_summary(task_tool: Path, control_dir: Path) -> dict:
    command = [sys.executable, "-B", "-X", "utf8", str(task_tool), "status",
               "--control-dir", str(control_dir)]
    try:
        completed = subprocess.run(command, cwd=str(ROOT), capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=120,
                                   creationflags=CREATE_NO_WINDOW)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "error": "E_STATUS", "detail": str(exc)[:300]}
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return {"ok": False, "error": "E_STATUS_OUTPUT",
                "detail": (completed.stderr or completed.stdout or "")[-500:]}
    if not isinstance(payload, dict):
        return {"ok": False, "error": "E_STATUS_OUTPUT"}
    owned = payload.get("owned") if isinstance(payload.get("owned"), dict) else {}
    game = payload.get("game_owned") if isinstance(payload.get("game_owned"), dict) else {}
    business = payload.get("business_terminal") if isinstance(payload.get("business_terminal"), dict) else {}
    return {
        "schema": SCHEMA_STATUS,
        "ok": bool(payload.get("ok")),
        "status": str(payload.get("status") or ""),
        "control_dir": str(payload.get("control_dir") or ""),
        "runner_alive": bool(payload.get("runner_alive")),
        "owned_process": {
            "pid": owned.get("pid"),
            "creation_filetime_exact": str(owned.get("creation_filetime_exact") or ""),
        } if owned else None,
        "game_owned": {
            "pid": game.get("pid"),
            "creation_filetime_exact": str(game.get("creation_filetime_exact") or ""),
            "exe": str(game.get("exe") or ""),
        } if game else None,
        "business_terminal": {
            key: business.get(key) for key in
            ("present", "status", "state", "stop_reason", "terminal_reason",
             "run_status", "exit_code", "game_exit_code", "terminated_by_harness",
             "remaining_tvp_count", "tvp_left", "target_reached", "cleanup")
            if key in business
        },
        "business_pass": None,
        "returncode": completed.returncode,
    }


def write_attempt_receipt(card_path: Path, attempt_id: str, value: dict) -> Path:
    path = card_path.parent / ("attempt-receipt-" + attempt_id + ".json")
    if path.exists():
        raise AttemptError("E_RECEIPT_EXISTS",
                           "attempt receipt already exists; use a new attempt id: %s" % path)
    write_json(path, value)
    return path


def run_command(args) -> int:
    expected = args.task_tool_sha256 or TASK_TOOL_PIN
    task_sha = verify_task_tool(TASK_TOOL, expected)
    task = load_task_module()
    if args.execute and not str(args.grant_ref or "").strip():
        raise AttemptError("E_NO_GRANT", "--execute requires --grant-ref")
    derived = derive_everything(task, Path(args.source), args)
    card_path = derived["card_path"]
    control_dir = derived["new_control"]
    attempt_id = derived["attempt_id"]
    validation = task_validate(TASK_TOOL, card_path, control_dir)
    state = "derived_validated" if validation["ok"] else "derived_validation_failed"
    update_ledger_entry(derived["ledger_path"], attempt_id, state, {
        "validation": validation,
    })
    receipt = {
        "schema": SCHEMA_RECEIPT,
        "ok": bool(validation["ok"]),
        "status": state,
        "attempt_id": attempt_id,
        "generated_at": now_local(),
        "source": {
            "path": str(derived["source_path"]),
            "sha256": derived["source_sha"],
            "bytes": derived["source_bytes"],
            "contract_sha256": derived["contract_sha"],
            "terminal": {
                key: derived["source_state"].get(key) for key in
                ("classification", "terminal_path", "terminal_sha256", "terminal_is_terminal",
                 "terminal_reason", "terminal_exit_code", "runner_alive", "game_alive",
                 "game_owned")
            },
        },
        "card": {
            "path": str(card_path),
            "sha256": derived["card_sha"],
            "bytes": card_path.stat().st_size,
            "new_label": derived["new_label"],
            "old_label": derived["old_label"],
            "output": str(derived["new_output"]),
            "control_dir": str(control_dir),
            "owned": str(derived["new_owned"]) if derived["new_owned"] else "",
            "runtime_receipt": str(derived["new_receipt"]) if derived["new_receipt"] else "",
            "owned_terminal": str(derived["new_terminal"]) if derived["new_terminal"] else "",
            "changed": derived["changed"],
        },
        "previous_same_source_attempt": derived["previous"],
        "pins": derived["pin_summary"],
        "validation": validation,
        "execution": None,
        "task_tool": {"path": str(TASK_TOOL), "sha256": task_sha, "pin_ok": True},
        "old_tool_pins": {"batch": BATCH_TOOL_PIN, "chain": CHAIN_TOOL_PIN, "edited": False},
        "lock_path": str(derived["lock_path"]),
        "business_pass": None,
        "non_claims": NON_CLAIMS,
    }
    if not validation["ok"]:
        receipt_path = write_attempt_receipt(card_path, attempt_id, receipt)
        print(json.dumps({
            "ok": False,
            "status": "derived_validation_failed",
            "attempt_id": attempt_id,
            "source": str(derived["source_path"]),
            "source_sha256": derived["source_sha"],
            "card": str(card_path),
            "card_sha256": derived["card_sha"],
            "control_dir": str(control_dir),
            "output": str(derived["new_output"]),
            "changed": derived["changed"],
            "validation": validation,
            "receipt": str(receipt_path),
            "business_pass": None,
        }, ensure_ascii=False, indent=2))
        return 2
    if not args.execute:
        receipt_path = write_attempt_receipt(card_path, attempt_id, receipt)
        print(json.dumps({
            "ok": True,
            "executed": False,
            "status": "derived_validated",
            "attempt_id": attempt_id,
            "source": str(derived["source_path"]),
            "source_sha256": derived["source_sha"],
            "card": str(card_path),
            "card_sha256": derived["card_sha"],
            "control_dir": str(control_dir),
            "output": str(derived["new_output"]),
            "new_label": derived["new_label"],
            "changed": derived["changed"],
            "pins_checked_files": derived["pin_summary"]["checked_files"],
            "pins_unverified_count": derived["pin_summary"]["unverified_count"],
            "validation": {key: validation.get(key) for key in
                           ("ok", "returncode", "check_only", "executable_ready",
                            "wait_cap_s", "window_s")},
            "receipt": str(receipt_path),
            "business_pass": None,
            "non_claims": NON_CLAIMS,
        }, ensure_ascii=False, indent=2))
        return 0
    update_ledger_entry(derived["ledger_path"], attempt_id, "started", {
        "started_local": now_local(),
        "validation": validation,
    })
    execution = task_execute(TASK_TOOL, card_path, control_dir, str(args.grant_ref))
    terminal_ok = bool(execution.get("ok"))
    state_after = inspect_attempt(derived["task"], derived["card"], control_dir,
                                  derived["new_output"])
    if state_after["runner_alive"] or state_after["game_alive"]:
        execution_state = "live"
        execution["live_after_task"] = {
            "classification": state_after["classification"],
            "runner_alive": state_after["runner_alive"],
            "game_alive": state_after["game_alive"],
            "game_owned": state_after.get("game_owned"),
            "terminal_path": state_after.get("terminal_path", ""),
        }
    elif terminal_ok:
        execution_state = "terminal"
    else:
        execution_state = "task_failed"
    receipt["execution"] = execution
    receipt["status"] = execution_state
    receipt["ok"] = terminal_ok
    receipt_path = write_attempt_receipt(card_path, attempt_id, receipt)
    update_ledger_entry(derived["ledger_path"], attempt_id, execution_state, {
        "validation": validation,
        "execution": execution,
        "receipt_path": str(receipt_path),
    })
    print(json.dumps({
        "ok": terminal_ok,
        "executed": True,
        "status": execution_state,
        "attempt_id": attempt_id,
        "source": str(derived["source_path"]),
        "source_sha256": derived["source_sha"],
        "card": str(card_path),
        "card_sha256": derived["card_sha"],
        "control_dir": str(control_dir),
        "output": str(derived["new_output"]),
        "new_label": derived["new_label"],
        "changed": derived["changed"],
        "validation": {key: validation.get(key) for key in
                       ("ok", "returncode", "check_only", "executable_ready")},
        "execution": execution,
        "receipt": str(receipt_path),
        "business_pass": None,
        "non_claims": NON_CLAIMS,
    }, ensure_ascii=False, indent=2))
    return 0 if terminal_ok else 2


def status_command(args) -> int:
    expected = args.task_tool_sha256 or TASK_TOOL_PIN
    verify_task_tool(TASK_TOOL, expected)
    control_dir = ensure_absolute(args.control_dir, "control dir")
    assert_allowed(control_dir, "control dir")
    payload = task_status_summary(TASK_TOOL, control_dir)
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0 if payload.get("ok") else 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="derive + validate one new attempt (optionally execute once)")
    run.add_argument("--source", required=True, help="existing fixed ready card (read-only)")
    run.add_argument("--source-sha256", default="", help="expected SHA-256 of the source card")
    run.add_argument("--output", required=True, help="new exclusive output directory")
    run.add_argument("--label", default="", help="new --label/--run value when the source has one")
    run.add_argument("--attempt-id", default="", help="new attempt id (safe id generated when omitted)")
    run.add_argument("--control-dir", default="", help="new control dir (default <output>.control)")
    run.add_argument("--owned", default="", help="new owned file (default derived from source)")
    run.add_argument("--runtime-receipt", default="", help="new runner receipt file (default derived)")
    run.add_argument("--owned-terminal", default="", help="new terminal path (default derived)")
    run.add_argument("--card-out", default="", help="new card path (default <output>.attempt/ready-<id>.json)")
    run.add_argument("--grant-ref", default="", help="node authorization reference; required with --execute")
    run.add_argument("--execute", action="store_true", help="run once through the pinned task tool")
    run.add_argument("--task-tool-sha256", default="",
                     help="override the pinned task tool SHA only for a deliberate owner update")
    status = sub.add_parser("status", help="compact read of an existing control dir")
    status.add_argument("--control-dir", required=True)
    status.add_argument("--task-tool-sha256", default="")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        if args.command == "status":
            return status_command(args)
        return run_command(args)
    except AttemptError as exc:
        print(json.dumps({"ok": False, "error": exc.code, "detail": exc.detail},
                         ensure_ascii=False, indent=2))
        return 3
    except (OSError, ValueError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        print(json.dumps({"ok": False, "error": "E_INTERNAL", "detail": str(exc)[:500]},
                         ensure_ascii=False, indent=2))
        return 4


if __name__ == "__main__":
    sys.exit(main())
