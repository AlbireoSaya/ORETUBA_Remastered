#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Formal OTV continuous-scene host driver.

This is a parameterized extraction of thread 121's proven F2 driver contract.
It writes only the existing per-run OTV_TEST_DRIVE flag and, unless --auto off,
the legacy otv_auto.txt flag to the supplied prepared candidate; it launches
that candidate, follows its console log to an explicit stop scene, and cleans
only its own flags and exact process.
It does not change the default product story and never auto-selects a choice
that was not supplied with --selection.
"""
from __future__ import annotations

import argparse
import ctypes
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

import psutil
from runtime_probe_support import ConsoleTail, ResourcePeaks

CREATE_NO_WINDOW = 0x08000000
FLAGS = (
    "otv_auto.txt", "otv_shot.txt", "otv_ec_evidence.txt", "otv_geo_evidence.txt",
    "otv_audio_test_mute.txt", "otv_seam_start.txt", "otv_test_drive.tjs",
    "otv_component_test.tjs", "otv_continue_seam.tjs", "otv_test_log.tjs",
    "otv_resume_state.tjs", "otv_prefix_checkpoint.tjs", "otv_prefix_fastinput.tjs",
)
PREFIX_FAST_UNTIL = "P03_01C"
PREFIX_FAST_SCENES = "P03_01A,P03_01B"
PREFIX_FAST_CLICKS = 2
PREFIX_FAST_MODULE_NAME = "otv_prefix_fastinput.tjs"
PREFIX_FAST_ENTRY_PREFIX = {1: "P03", 2: "P01", 4: "P04"}
SCENE_ID_RE = re.compile(r"^[A-Za-z0-9_]+$")
SCENE_SWITCH = re.compile(r"SCENE_SWITCH from=(\S+) to=(\S+)")
SCENE_DONE = re.compile(r"SCENE_DONE id=(\S+) next=(\S+)(?: executed=(\d+))?")
CHOICE_OPEN = re.compile(r"CHOICE_OPEN task=(\d+) count=(\d+)")
CHOICE_RESULT = re.compile(r"CHOICE_RESULT task=(\d+) choice=(\d+) tag=(\S+)")
TEST_STOP = re.compile(r"TEST_STOP reason=(\S+)")
TEST_BLOCK = re.compile(r"TEST_BLOCK scene=(\S+)")
ERROR_CODE = re.compile(r"ERROR code=(\S+)")
INPUT_ERROR = re.compile(r"INPUT_ERROR tick=(\d+)")
GLOBAL_FLAG_ERROR = re.compile(
    r"GLOBAL_FLAG_ERROR scene=(\S+) task=(-?\d+) source_line=(-?\d+) "
    r"flag=(\S*) field=(\S+) type=(\S+) phase=(\S+) code=(\S+) value=(.*)")
AUDIO_KIND = re.compile(r"\[OTV\] AUDIO .*?kind=(\w+)")
PREFIX_FAST_READY = re.compile(r"PREFIX_FAST_READY (.+)")
PREFIX_FAST_EXIT = re.compile(r"PREFIX_FAST_EXIT (.+)")
PREFIX_FAST_STOP = re.compile(r"PREFIX_FAST_STOP (.+)")
PREFIX_FAST_PROGRESS = re.compile(r"PREFIX_FAST_PROGRESS (.+)")
FAST_INPUT_READY = re.compile(r"FAST_INPUT_READY (.+)")
FAST_INPUT_STOP = re.compile(r"FAST_INPUT_STOP (.+)")
FAST_INPUT_PROGRESS = re.compile(r"FAST_INPUT_PROGRESS (.+)")
PREFIX_CHECKPOINT = re.compile(r"PREFIX_CHECKPOINT (.+)")
PREFIX_RESUME_ENTRY = re.compile(r"PREFIX_RESUME_ENTRY (.+)")
PREFIX_RESUME_LOAD = re.compile(r"PREFIX_RESUME_LOAD (.+)")
PREFIX_RESUME_START = re.compile(r"PREFIX_RESUME_START (.+)")
NORMAL_ENTRY_RESTORED = re.compile(r"NORMAL_ENTRY_RESTORED (.+)")
LIB_BLOCK = re.compile(r"LIB_BLOCK id=(\S+) reason=(\S+)")
BOUNDARY = re.compile(r"BOUNDARY sc=(\S+) id=(\d+) next=(\S+)")
DONE_LINE = re.compile(r"DONE status=(\S+) executed=(\d+) blocked=(\d+) scenes=(\d+)")
SCENE_LOADED = re.compile(r"SCENE id=(\S+) ")
CGFLAGS = re.compile(r"CGFLAGS set=(\S*) count=(\d+)")
SCENE_ENTRY_CHECK = re.compile(
    r"SCENE_ENTRY_CHECK id=(\S+) from=(\S+) component=(\d+) tasks=(\d+) "
    r"demand=(\d+) cleared=(\d+) gaps=(\d+) action=(\S+)")
ENTRY_DEMAND_CHECK = re.compile(
    r"ENTRY_DEMAND_CHECK id=(\S+) tasks=(\d+) demand=(\d+) cleared=(\d+) "
    r"gaps=(\d+) action=(\S+)")
SCENE_DEMAND_CHECK = re.compile(
    r"SCENE_DEMAND_CHECK id=(\S+) from=(\S+) edge=(\d+) tasks=(\d+) "
    r"demand=(\d+) cleared=(\d+) gaps=(\d+) action=(\S+)")
LIB_DEMAND_BLOCK = re.compile(
    r"LIB_DEMAND_BLOCK id=(\S+) reason=(\S+) demand=(\d+) gaps=(\d+)")


def parse_event_kv(text: str) -> dict:
    """Parse only the runner's numeric/control key=value event text."""
    return {m.group(1): m.group(2) for m in re.finditer(r"(\w+)=([^\s]+)", text)}


def parse_scene_clicks(text: object) -> dict:
    """Parse the module's scene_clicks=SCENE:COUNT,SCENE:COUNT field."""
    counts = {}
    for part in str(text or "").split(","):
        if ":" not in part:
            continue
        name, value = part.rsplit(":", 1)
        name = name.strip()
        if not SCENE_ID_RE.match(name):
            continue
        try:
            counts[name] = int(value, 10)
        except ValueError:
            counts[name] = -1
    return counts


def inspect_prefix_fast_module(path: Path, mode: str = "prefix-fast") -> dict:
    """Fail closed unless the private module is the normal-input module.

    This is a static boundary guard for the external per-run file, not a TJS
    parser and not a second input implementation.  It rejects code lines that
    would jump, select, rewrite waits/state, or bypass otvOnClick.  The module
    is scene-set agnostic: the verified prefix and boundary are runner input,
    so no particular scene literal is required here.
    """
    forbidden = (
        "otvWake(", "otvJumpTag(", "otvSelectChoice(", "otvDriveNoJump(",
        "OTV_WAIT.left =", "OTV_WAIT.choice =", "OTV_AUTO =", "OTV_INDEX =",
        "OTV_STATE =", "OTV_RUN[", "OTV_TASKS[", "OTV_LABELS[",
        "OTV_MSG", "OTV_TRANS", "OTV_DRIVE_",
        "otvDriveStop(", "System.exit(", "Application.exit(",
    )
    info = {"path": str(path), "sha256": sha256_file(path), "ok": False,
            "forbidden": [], "error": ""}
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        info["error"] = str(exc)[:200]
        return info
    required = (("OtvPrefixFastInstall", "OtvPrefixFastSceneOf", "otvOnClick(",
                 "PREFIX_FAST_READY", "PREFIX_FAST_EXIT", "until_scene",
                 "until_clicks", "scene_clicks=") if mode == "prefix-fast" else
                ("OtvFastInputInstall", "OtvFastInputTick", "otvOnClick(",
                 "FAST_INPUT_READY", "FAST_INPUT_STOP", "FAST_INPUT_PROGRESS",
                 'kind != "message"', 'kind != "eye"'))
    for token in required:
        if token not in text:
            info["error"] = "missing token: " + token
            return info
    for line in text.splitlines():
        code = line.strip()
        if not code or code.startswith("//"):
            continue
        for token in forbidden:
            if token in code:
                info["forbidden"].append(token)
    if info["forbidden"]:
        info["error"] = "forbidden code token(s): " + ",".join(sorted(set(info["forbidden"])))
        return info
    info["ok"] = True
    return info


class FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]


kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.GetProcessTimes.argtypes = [wintypes.HANDLE, ctypes.POINTER(FILETIME),
                                     ctypes.POINTER(FILETIME), ctypes.POINTER(FILETIME),
                                     ctypes.POINTER(FILETIME)]
kernel32.GetProcessTimes.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
kernel32.WaitForSingleObject.restype = wintypes.DWORD


def now_local() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="milliseconds")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def decode_checkpoint_bytes(data: bytes) -> str:
    if data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    if b"\x00" in data[:200]:
        return data.decode("utf-16-le", errors="replace")
    return data.decode("utf-8", errors="replace")


def parse_kv(text: str) -> dict:
    return {m.group(1): m.group(2) for m in re.finditer(r"(\w+)=([^\s]+)", text)}


def parse_int_token(value: object, default: int = -1) -> int:
    """Accept TJS Integer or integral Real text such as '+0.0'."""
    text = str(value).strip()
    try:
        return int(text, 10)
    except ValueError:
        try:
            number = float(text)
            if number == number and number not in (float("inf"), float("-inf")) \
                    and number.is_integer():
                return int(number)
        except ValueError:
            pass
    return default


def extract_normal_block(text: str) -> dict:
    """Extract the engine-owned normal_entry section between its markers."""
    lines = text.splitlines()
    begin = -1
    end = -1
    for index, line in enumerate(lines):
        if line.strip() == "// OTV_NORMAL_ENTRY_BEGIN":
            begin = index
        elif line.strip() == "// OTV_NORMAL_ENTRY_END":
            end = index
            break
    if begin < 0 or end <= begin + 1:
        return {"present": False, "block_present": False, "sha256": "",
                "bytes": 0, "lines": 0, "text": ""}
    block_lines = lines[begin + 1:end]
    block_text = "\n".join(block_lines) + "\n"
    return {"present": True, "block_present": True,
            "sha256": hashlib.sha256(block_text.encode("utf-8")).hexdigest(),
            "bytes": len(block_text.encode("utf-8")),
            "lines": len(block_lines), "text": block_text}


def inspect_checkpoint(path: Path) -> dict:
    """Read only the checkpoint metadata/normal block; no story payload."""
    try:
        with path.open("rb") as stream:
            data = stream.read()
        text = decode_checkpoint_bytes(data)
        declaration = "var OTV_RESUME_CHECKPOINT" in text
        match = re.search(r"OTV_PREFIX_CHECKPOINT_META (.+)", text)
        if not match:
            return {"ok": False, "error": "meta_missing", "declaration": declaration,
                    "sha256": sha256_file(path), "bytes": path.stat().st_size}
        meta = parse_kv(match.group(1))
        block = extract_normal_block(text)
        normal_present = parse_int_token(meta.get("normal", "0"), 0)
        normal_engine = parse_int_token(meta.get("normal_engine", "0"), 0)
        normal_slots = parse_int_token(meta.get("normal_slots", "0"), 0)
        normal_chars = parse_int_token(meta.get("normal_chars", "0"), 0)
        normal_se = parse_int_token(meta.get("normal_se", "0"), 0)
        normal_se_active = parse_int_token(meta.get("normal_se_active", "-1"), -1)
        normal_se_paused = parse_int_token(meta.get("normal_se_paused", "-1"), -1)
        normal_bgm_status = str(meta.get("normal_bgm_status", "") or "")
        normal_bgm_paused = parse_int_token(meta.get("normal_bgm_paused", "-1"), -1)
        normal_bgm_position = parse_int_token(meta.get("normal_bgm_position_ms", "-1"), -1)
        normal_bgm_volume = parse_int_token(meta.get("normal_bgm_volume", "-1"), -1)
        normal_voice_status = str(meta.get("normal_voice_status", "") or "")
        normal_voice_paused = parse_int_token(meta.get("normal_voice_paused", "-1"), -1)
        normal_voice_position = parse_int_token(meta.get("normal_voice_position_ms", "-1"), -1)
        normal_voice_volume = parse_int_token(meta.get("normal_voice_volume", "-1"), -1)
        normal_audio_active = parse_int_token(meta.get("normal_audio_active", "-1"), -1)
        normal_schema = str(meta.get("normal_schema", "") or "")
        normal_waits = parse_int_token(meta.get("normal_waits", "0"), 0)
        normal_digest = parse_int_token(meta.get("normal_digest", "-1"), -1)
        scope = str(meta.get("scope", "") or "")
        normal_ok = True
        normal_errors = []
        if normal_present == 1:
            if not block["block_present"]:
                normal_ok = False; normal_errors.append("normal_block_missing")
            elif "normal_entry: %[" not in block["text"]:
                normal_ok = False; normal_errors.append("normal_entry_null")
            if normal_engine != 1:
                normal_ok = False; normal_errors.append("normal_engine_absent")
            if normal_schema != "otv-normal-entry-state/2":
                normal_ok = False; normal_errors.append("normal_schema")
            if normal_slots != 11:
                normal_ok = False; normal_errors.append("normal_slots")
            if normal_chars < 0:
                normal_ok = False; normal_errors.append("normal_chars")
            if normal_se != 12:
                normal_ok = False; normal_errors.append("normal_se")
            if normal_se_active < 0 or normal_se_active > 12:
                normal_ok = False; normal_errors.append("normal_se_active")
            if normal_se_paused < 0 or normal_se_paused > 12:
                normal_ok = False; normal_errors.append("normal_se_paused")
            if normal_bgm_status not in {"play", "stop", "unload"}:
                normal_ok = False; normal_errors.append("normal_bgm_status")
            if normal_voice_status not in {"play", "stop", "unload"}:
                normal_ok = False; normal_errors.append("normal_voice_status")
            if normal_bgm_paused not in {0, 1} or normal_voice_paused not in {0, 1}:
                normal_ok = False; normal_errors.append("normal_paused")
            if normal_bgm_position < 0 or normal_voice_position < 0:
                normal_ok = False; normal_errors.append("normal_audio_position")
            if not (0 <= normal_bgm_volume <= 100000
                    and 0 <= normal_voice_volume <= 100000):
                normal_ok = False; normal_errors.append("normal_audio_volume")
            if normal_audio_active not in {0, 1}:
                normal_ok = False; normal_errors.append("normal_audio_active")
            expected_active = int(normal_bgm_status == "play"
                                  or normal_voice_status == "play"
                                  or normal_se_active > 0)
            if normal_audio_active != expected_active:
                normal_ok = False; normal_errors.append("normal_audio_active_mismatch")
            if normal_waits != 0:
                normal_ok = False; normal_errors.append("normal_waits")
            if normal_digest < 0:
                normal_ok = False; normal_errors.append("normal_digest")
            if scope != "normal_entry":
                normal_ok = False; normal_errors.append("normal_scope")
        else:
            if scope == "normal_entry":
                normal_ok = False; normal_errors.append("normal_scope_without_payload")
        normal = {
            "present": normal_present,
            "engine": normal_engine,
            "schema": normal_schema,
            "slots": normal_slots,
            "chars": normal_chars,
            "se": normal_se,
            "audio": {
                "active": normal_audio_active,
                "bgm_status": normal_bgm_status,
                "bgm_paused": normal_bgm_paused,
                "bgm_position_ms": normal_bgm_position,
                "bgm_volume": normal_bgm_volume,
                "se_active": normal_se_active,
                "se_paused": normal_se_paused,
                "voice_status": normal_voice_status,
                "voice_paused": normal_voice_paused,
                "voice_position_ms": normal_voice_position,
                "voice_volume": normal_voice_volume,
            },
            "waits": normal_waits,
            "digest": normal_digest,
            "scope": scope,
            "block_sha256": block["sha256"],
            "block_bytes": block["bytes"],
            "block_lines": block["lines"],
            "block_present": block["block_present"],
            "ok": normal_ok,
            "errors": normal_errors,
        }
        return {"ok": bool(normal_ok),
                "error": "" if normal_ok else "normal_entry_invalid",
                "meta": meta, "normal": normal,
                "declaration": declaration,
                "sha256": sha256_file(path), "bytes": path.stat().st_size}
    except (OSError, ValueError) as exc:
        return {"ok": False, "error": str(exc)[:200]}


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8", newline="\n")


def is_within(path: Path, root: Path) -> bool:
    try:
        resolved_path = os.path.normcase(str(path.resolve()))
        resolved_root = os.path.normcase(str(root.resolve()))
        return os.path.commonpath([resolved_path, resolved_root]) == resolved_root
    except (OSError, ValueError):
        return False


def inspect_resource_contract(candidate: Path) -> dict:
    """Resolve the builder's existing resource contract; do not invent a task root."""
    game = candidate / "game"
    adapter = game / "otv_resource_demand_adapter.tjs"
    if not adapter.is_file():
        return {"configured": False, "ok": True, "status": "not_configured"}

    manifest_path = candidate / "candidate_manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        resource = manifest.get("resource_demand")
        if not isinstance(resource, dict):
            raise ValueError("candidate manifest has no resource_demand contract")
        service = resource.get("service") or {}
        adapter_pin = resource.get("adapter") or {}
        task_root_raw = str(resource.get("task_root") or "").strip()
        config_meta = resource.get("config") or {}
        config_name = str(config_meta.get("name") or "")
        if not task_root_raw:
            raise ValueError("resource_demand.task_root is empty")
        if config_name != "otv_resource_task_root.tjs":
            raise ValueError("resource task-root config name is not the generated contract")

        service_path = Path(str(service.get("path") or "")).resolve()
        config_path = game / config_name
        expected_service = Path(__file__).resolve().with_name("otv_resource_demand_service.py")
        task_root = Path(task_root_raw).resolve()
        if not service_path.is_file():
            raise ValueError("resource demand service is missing")
        if os.path.normcase(str(service_path)) != os.path.normcase(str(expected_service)):
            raise ValueError("resource demand service is not the project-owned service")
        project_root = Path(__file__).resolve().parents[4]
        borrow_root = Path(r"D:\E盘暂存\codex借用")
        if not (is_within(task_root, project_root) or is_within(task_root, borrow_root)):
            raise ValueError("resource task root is outside the project and authorized D borrow root")
        if not config_path.is_file():
            raise ValueError("candidate resource task-root config is missing")
        if not adapter_pin.get("sha256") or sha256_file(adapter) != adapter_pin["sha256"]:
            raise ValueError("candidate resource adapter does not match its manifest pin")
        if not service.get("sha256") or sha256_file(service_path) != service["sha256"]:
            raise ValueError("resource demand service does not match its manifest pin")
        if not config_meta.get("sha256") or sha256_file(config_path) != config_meta["sha256"]:
            raise ValueError("candidate resource task-root config does not match its manifest pin")

        config_text = config_path.read_text(encoding="utf-8")
        match = re.search(r'(?m)^\s*var\s+OTV_RES_TASK_ROOT\s*=\s*"([^"]+)"\s*;',
                          config_text)
        if not match:
            raise ValueError("candidate resource task-root config has no OTV_RES_TASK_ROOT")
        manifest_root = str(task_root).replace("\\", "/").casefold().rstrip("/")
        config_root = str(Path(match.group(1)).resolve()).replace("\\", "/").casefold().rstrip("/")
        if manifest_root != config_root:
            raise ValueError("manifest and candidate resource task roots differ")
        return {
            "configured": True,
            "ok": True,
            "status": "contract_ready",
            "service": str(service_path),
            "service_sha256": service["sha256"],
            "adapter_sha256": adapter_pin["sha256"],
            "task_root": str(task_root),
            "config_sha256": config_meta["sha256"],
        }
    except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        return {"configured": True, "ok": False, "status": "contract_invalid",
                "error": str(exc)[:300]}


def run_resource_preflight(contract: dict) -> dict:
    """Run the existing service preflight for the task root embedded by the builder."""
    command = [sys.executable, "-B", "-X", "utf8", contract["service"],
               "--preflight", "--task-root", contract["task_root"],
               "--write-sentinel", "--json"]
    try:
        completed = subprocess.run(command, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=120,
                                   creationflags=CREATE_NO_WINDOW)
        try:
            payload = json.loads(completed.stdout)
        except json.JSONDecodeError:
            payload = {}
        checks = payload.get("checks") if isinstance(payload, dict) else []
        checks = checks if isinstance(checks, list) else []
        failed = [str(item.get("name", "unknown")) for item in checks
                  if isinstance(item, dict) and item.get("ok") != 1]
        ok = completed.returncode == 0 and isinstance(payload, dict) and payload.get("ok") == 1
        return {
            "configured": True,
            "ok": bool(ok),
            "status": "ready" if ok else "blocked",
            "returncode": completed.returncode,
            "task_root": contract["task_root"],
            "sentinel_path": str(payload.get("sentinel_path") or "")
                             if isinstance(payload, dict) else "",
            "checks_passed": sum(1 for item in checks
                                  if isinstance(item, dict) and item.get("ok") == 1),
            "checks_total": len(checks),
            "failed_checks": failed,
            "service_result": payload if isinstance(payload, dict) else {},
            "stderr": completed.stderr[-800:],
        }
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"configured": True, "ok": False, "status": "failed",
                "task_root": contract["task_root"], "error": str(exc)[:300]}


def parse_selection(raw: str) -> dict:
    parts = raw.split(":")
    if len(parts) != 3:
        raise argparse.ArgumentTypeError("selection must be SCENE:TASK:CHOICE")
    scene, task, choice = parts[0], parts[1], parts[2]
    if not scene or not task.isdigit() or not choice.isdigit():
        raise argparse.ArgumentTypeError("selection must be SCENE:TASK:CHOICE")
    return {"scene": scene, "task": int(task), "choice": int(choice)}


def build_prefix_fast_summary(prefix_fast: dict, monitor: dict) -> dict:
    """Classify a prefix-fast run from the runner's parsed console events.

    This is deliberately a pure function over the monitor so the receipt
    contract can be checked offline with real scene counts.  A pass requires
    all of: READY seen, boundary exit at the configured scene, zero clicks in
    the boundary scene, boundary scene loaded, at least one click in the
    prefix, every configured prefix scene observed as done and clicked, and no
    choice event inside the prefix.
    """
    events = monitor.get("prefix_fast") or {}
    ready_rows = [parse_event_kv(item) for item in events.get("ready", [])]
    exit_rows = [parse_event_kv(item) for item in events.get("exit", [])]
    stop_rows = [parse_event_kv(item) for item in events.get("stop", [])]
    last_exit = exit_rows[-1] if exit_rows else {}
    until = str(prefix_fast.get("until", ""))
    scene_list = list(prefix_fast.get("scene_list") or [])
    until_clicks = parse_int_token(
        last_exit.get("until_clicks", last_exit.get("c_clicks", "-1")), -1)
    prefix_clicks = parse_int_token(
        last_exit.get("prefix_clicks", last_exit.get("clicks", "-1")), -1)
    scene_clicks = parse_scene_clicks(last_exit.get("scene_clicks", ""))
    boundary = (str(last_exit.get("scene", "")) == until
                and str(last_exit.get("reason", "")) == "until_scene")
    ready_seen = bool(ready_rows)
    until_loaded = any(row.get("to") == until
                       for row in (monitor.get("scene_switches") or []))
    prefix_dones = {row["id"]: int(row.get("executed", -1))
                    for row in (monitor.get("scene_dones") or [])
                    if row.get("id") in scene_list}
    missing_dones = [scene for scene in scene_list if scene not in prefix_dones]
    missing_clicks = [scene for scene in scene_list
                      if int(scene_clicks.get(scene, 0)) <= 0]
    prefix_choice_events = [
        row for row in (monitor.get("choices") or [])
        if str(row.get("scene", "")) in scene_list]
    if (boundary and ready_seen and until_clicks == 0 and until_loaded
            and prefix_clicks > 0 and not missing_clicks and not missing_dones
            and not prefix_choice_events):
        fast_status = "pass_boundary"
    elif prefix_choice_events and boundary:
        fast_status = "choice_event_in_prefix"
    elif boundary:
        fast_status = "boundary_incomplete"
    elif exit_rows:
        fast_status = "stopped_" + str(last_exit.get("reason", "unknown"))
    else:
        fast_status = "inconclusive_no_exit_event"
    return {
        **prefix_fast,
        "ready": ready_rows,
        "exit": exit_rows,
        "stop": stop_rows,
        "ready_seen": ready_seen,
        "progress_count": len(events.get("progress", [])),
        "exit_seen": bool(exit_rows),
        "boundary_exit_seen": boundary,
        "until": until,
        "scene_list": scene_list,
        "until_scene_loaded": until_loaded,
        "until_clicks": until_clicks,
        "c_clicks": until_clicks,
        "scene_clicks": scene_clicks,
        "clicks_in_prefix_total": prefix_clicks,
        "prefix_scene_dones": prefix_dones,
        "missing_prefix_scene_dones": missing_dones,
        "missing_prefix_scene_clicks": missing_clicks,
        "choice_events_in_prefix": len(prefix_choice_events),
        "status": fast_status,
    }


def build_fast_input_summary(fast_input: dict, monitor: dict) -> dict:
    """Report only machine normal-Advance activity, not story or AV success."""
    events = monitor.get("fast_input") or {}
    ready_rows = [parse_event_kv(item) for item in events.get("ready", [])]
    stop_rows = [parse_event_kv(item) for item in events.get("stop", [])]
    progress_rows = [parse_event_kv(item) for item in events.get("progress", [])]
    input_errors = list(monitor.get("input_errors") or [])
    latest = progress_rows[-1] if progress_rows else (ready_rows[-1] if ready_rows else {})
    clicks = parse_int_token(latest.get("clicks", "0"), 0)
    message_clicks = parse_int_token(latest.get("message_clicks", "0"), 0)
    eye_clicks = parse_int_token(latest.get("eye_clicks", "0"), 0)
    ok = bool(ready_rows) and not stop_rows and not input_errors
    return {
        **fast_input,
        "ready": ready_rows,
        "stop": stop_rows,
        "progress": progress_rows,
        "ready_seen": bool(ready_rows),
        "ok": ok,
        "progress_count": len(progress_rows),
        "input_error_count": len(input_errors),
        "advance_calls_observed": clicks,
        "message_advance_calls_observed": message_clicks,
        "eye_advance_calls_observed": eye_clicks,
        "scene_clicks": parse_scene_clicks(latest.get("scene_clicks", "")),
        "status": ("input_error" if input_errors else
                   "module_stop_error" if ready_rows and stop_rows else
                   "configured_calls_observed" if clicks > 0 else
                   "configured_no_eligible_wait_observed" if ready_rows else
                   "module_not_started"),
    }


def selection_plan_sha256(selections: list[dict]) -> str:
    """Pin the exact normalized ordered selection map delivered to the VM."""
    selections = selections or []
    payload = "\n".join("%s:%d:%d" % (str(item["scene"]), int(item["task"]),
                                       int(item["choice"])) for item in selections)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def driver_text(selections: list[dict], start_index: int = 0,
                prefix: dict | None = None,
                prefix_fast: dict | None = None,
                fast_input: dict | None = None) -> str:
    selection_plan_hash = selection_plan_sha256(selections)
    rows = []
    for item in selections:
        rows.append('\t\t%%[ scene: "%s", task: %d, choice: %d ]'
                    % (item["scene"].replace('"', '\\"'), item["task"], item["choice"]))
    body = ",\n".join(rows)
    if body:
        body = "\n" + body + "\n\t"
    extra = ""
    if prefix:
        fields = []
        for key, value in prefix.items():
            if key == "mode":
                continue
            if isinstance(value, str):
                fields.append('\t%s: "%s",'
                              % (key, value.replace("\\", "\\\\").replace('"', '\\"')))
            elif isinstance(value, (list, tuple)):
                fields.append("\t%s: [%s]," % (key, ", ".join('"%s"' % str(v)
                                                           for v in value)))
            else:
                fields.append("\t%s: %d," % (key, int(value)))
        extra = "\n".join(fields) + "\n"
    fast = ""
    if prefix_fast:
        fast = ("Scripts.execStorage(\"%s\");\n"
                "OtvPrefixFastInstall(\"%s\", \"%s\", %d);\n"
                % (PREFIX_FAST_MODULE_NAME, prefix_fast["until"],
                   ",".join(prefix_fast["scene_list"]),
                   int(prefix_fast["clicks_per_tick"])))
    elif fast_input:
        fast = ("Scripts.execStorage(\"%s\");\n"
                "OtvFastInputInstall(%d);\n"
                % (PREFIX_FAST_MODULE_NAME, int(fast_input["clicks_per_tick"])))
    return ("OTV_TEST_DRIVE = %%[\n"
            "\tmode: \"%s\",\n"
            "\tstart_index: %d,\n"
            "\tselection_plan_sha256: \"%s\",\n"
            "\tselections: [%s],\n"
            "%s"
            "\tstop: \"none\",\n"
            "\tnojump: %d,\n"
            "\tcontinue_after_body: 1\n"
            "];\n"
            "%s" % ((prefix or {}).get("mode", "natural"), start_index,
                    selection_plan_hash, body, extra,
                   0 if prefix_fast else 1, fast))


def owned_process_alive(owned: dict) -> bool:
    """Check the known PID and exact creation time without scanning all apps."""
    handle = kernel32.OpenProcess(0x1000 | 0x100000, False, int(owned["pid"]))
    if not handle:
        return False
    try:
        if kernel32.WaitForSingleObject(handle, 0) != 0x102:  # WAIT_TIMEOUT: still running
            return False
        creation, exit_time, kernel, user = FILETIME(), FILETIME(), FILETIME(), FILETIME()
        if not kernel32.GetProcessTimes(handle, ctypes.byref(creation), ctypes.byref(exit_time),
                                        ctypes.byref(kernel), ctypes.byref(user)):
            return False
        raw = (int(creation.dwHighDateTime) << 32) | int(creation.dwLowDateTime)
        return str(raw) == str(owned["creation_filetime_exact"])
    finally:
        kernel32.CloseHandle(handle)


def process_rows() -> list[dict]:
    rows = []
    for proc in psutil.process_iter(["pid", "name"]):
        try:
            info = proc.info
            name = (info.get("name") or "").casefold()
            if name not in ("tvpwin32.exe", "tvpwin64.exe"):
                continue
            pid = int(info["pid"])
            handle = kernel32.OpenProcess(0x1000, False, pid)
            if not handle:
                continue
            creation, exit_time, kernel, user = FILETIME(), FILETIME(), FILETIME(), FILETIME()
            if not kernel32.GetProcessTimes(handle, ctypes.byref(creation), ctypes.byref(exit_time),
                                            ctypes.byref(kernel), ctypes.byref(user)):
                kernel32.CloseHandle(handle)
                continue
            raw = (int(creation.dwHighDateTime) << 32) | int(creation.dwLowDateTime)
            kernel32.CloseHandle(handle)
            rows.append({
                "pid": pid,
                "creation_filetime_exact": str(raw),
                "exe": str(proc.exe() or ""),
                "argv": [str(x) for x in (proc.cmdline() or [])],
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
    return rows


def find_owned(pid_hint: int, game: Path, savedata: Path, logs: Path) -> dict | None:
    game_s = str(game).casefold()
    savedata_s = str(savedata).casefold()
    logs_s = str(logs).casefold()
    for row in process_rows():
        argv = [a.casefold() for a in row["argv"]]
        if row["pid"] == pid_hint and game_s in argv and any(
                a.startswith("-datapath=") and savedata_s in a for a in argv):
            return row
    for row in process_rows():
        argv = [a.casefold() for a in row["argv"]]
        if game_s in argv and any(a.startswith("-datapath=") and savedata_s in a for a in argv) \
                and any(a.startswith("-logdir=") and logs_s in a for a in argv):
            return row
    return None


def parse_ordered_int_list(raw: str) -> list[int] | None:
    """Parse an explicit ordered comma list; reject blanks/non-integers."""
    parts = [part.strip() for part in str(raw or "").split(",")]
    if not parts or any(not part for part in parts):
        return None
    values = [parse_int_token(part, -1) for part in parts]
    return values if all(value >= 0 for value in values) else None


def flags_present(game: Path) -> list[str]:
    return [name for name in FLAGS if (game / name).exists()]


def disk_free_gib(anchor: str | Path) -> float:
    path = Path(anchor)
    root = path.anchor or str(path)
    return round(shutil.disk_usage(root).free / (1024 ** 3), 3)


def capacity(start_gib: float, run_gib: float) -> dict:
    free = psutil.virtual_memory().available
    rows = process_rows()
    return {
        "free_gib": round(free / (1024 ** 3), 3),
        "start_floor_gib": start_gib,
        "run_floor_gib": run_gib,
        "tvp_count": len(rows),
        "start_ok": free >= int(start_gib * (1024 ** 3)) and len(rows) <= 1,
        "run_ok": free >= int(run_gib * (1024 ** 3)),
        "tvp": rows,
    }


def read_log_text(path: Path) -> str:
    """Read the whole TVP console log with one BOM-based encoding decision.

    The old per-chunk reader decoded only the first chunk as UTF-16 and every
    later chunk as UTF-8, so scene events after the first poll were lost.  The
    file is small (a few MB), so re-reading it and slicing by character offset
    is both simpler and correct for growing/truncated logs.
    """
    if not path.is_file():
        return ""
    data = path.read_bytes()
    if data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff"):
        return data.decode("utf-16", errors="replace")
    return data.decode("utf-8", errors="replace")




# ---------------------------------------------------------------------------
# Entry recipe consumer (thread 142; pinned data, no second parser/scheduler)
# ---------------------------------------------------------------------------
ENTRY_RECIPES_SCHEMA = "otv-entry-recipes/1"
ENTRY_RECIPES_PIN = "0818cc287d05b01ca787c60db99acafe62b08b729a171e19db890a1b8b94eb42"
ENTRY_READY_STATES = {"on_demand_ready", "on_demand_ready_pending_runtime"}
ENTRY_ALLOWED_PRECONDITIONS = {"skip_dialog_nojump", "run_expansion_s04_03e"}
ENTRY_DEMAND_RE = re.compile(r'id:\s*"([^"]+)"')


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_entry_recipes(path: Path, expected_sha: str = "") -> dict:
    path = Path(path)
    raw = path.read_bytes()
    got = hashlib.sha256(raw).hexdigest()
    if expected_sha and got.lower() != expected_sha.lower():
        raise ValueError("entry recipes SHA mismatch: %s != %s" % (got, expected_sha))
    data = json.loads(raw.decode("utf-8"))
    if data.get("schema") != ENTRY_RECIPES_SCHEMA:
        raise ValueError("entry recipes schema: " + str(data.get("schema")))
    entries = data.get("entries")
    if not isinstance(entries, dict) or not entries:
        raise ValueError("entry recipes entries missing")
    if int(data.get("count", -1)) not in (-1, len(entries)):
        raise ValueError("entry recipes count mismatch")
    return data


def entry_recipe(entries: dict, scene_id: str) -> dict:
    raw = entries.get(scene_id)
    if not isinstance(raw, dict):
        raise ValueError("entry recipe unknown: " + scene_id)
    path = [str(x) for x in (raw.get("path_scenes") or [])]
    choices = []
    for row in raw.get("choices") or []:
        choices.append({
            "scene": str(row.get("scene") or ""),
            "task": int(row.get("task", -1)),
            "choice": int(row.get("choice", -1)),
            "tag": str(row.get("tag") or ""),
        })
    start = raw.get("start") or {}
    return {
        "scene_id": scene_id,
        "status": str(raw.get("status") or ""),
        "entry_class": str(raw.get("entry_class") or ""),
        "execution": str(raw.get("execution") or ""),
        "state_source": str(raw.get("state_source") or ""),
        "start": {
            "scene": str(start.get("scene") or ""),
            "mode": str(start.get("mode") or ""),
            "start_index": int(start.get("start_index", -1)),
            "proof": int(start.get("proof", -1)),
            "component": int(start.get("component", -1)),
        },
        "path_scenes": path,
        "path_edges": int(raw.get("path_edges", -1)),
        "choices": choices,
        "dialog_policy": str(raw.get("dialog_policy") or ""),
        "dialog_count": int(raw.get("dialog_count", 0)),
        "preconditions": [str(x) for x in (raw.get("preconditions") or [])],
        "checkpoint_compatible": bool(raw.get("checkpoint_compatible")),
        "checkpoint_blocker": str(raw.get("checkpoint_blocker") or ""),
        "body_completion": bool(raw.get("body_completion")),
        "body_blockers": [str(x) for x in (raw.get("body_blockers") or [])],
        "state_sha256": str((raw.get("evidence") or {}).get("state_sha256") or ""),
        "route_sha256": str((raw.get("evidence") or {}).get("route_sha256") or ""),
    }


def select_entry_recipes(data: dict, scenes: list[str] | None = None,
                         classes: list[str] | None = None) -> list[dict]:
    entries = data["entries"]
    want_scenes = [str(x) for x in (scenes or [])]
    want_classes = [str(x) for x in (classes or [])]
    if not want_scenes and not want_classes:
        raise ValueError("entry selection needs --entry or --entry-class")
    out = []
    seen = set()
    for scene_id in want_scenes:
        rec = entry_recipe(entries, scene_id)
        if scene_id not in seen:
            out.append(rec)
            seen.add(scene_id)
    if want_classes:
        for scene_id, raw in entries.items():
            if str(raw.get("entry_class") or "") not in want_classes:
                continue
            if scene_id in seen:
                continue
            out.append(entry_recipe(entries, scene_id))
            seen.add(scene_id)
    if not out:
        raise ValueError("entry selection matched no recipe")
    return out


def load_entry_index(path: Path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    scenes = data.get("scenes")
    if not isinstance(scenes, list) or len(scenes) != 463:
        raise ValueError("runtime index must carry 463 scenes")
    edges = data.get("edges")
    if not isinstance(edges, list):
        raise ValueError("runtime index edges missing")
    return {
        "scenes": {str(s.get("id")): s for s in scenes if isinstance(s, dict)},
        "edges": {(str(e.get("from")), str(e.get("to")))
                  for e in edges if isinstance(e, dict) and e.get("supported") is True},
    }


def candidate_demand_ids(candidate: Path) -> set[str] | None:
    """Read only the generated on-demand table's scene ids; None when absent."""
    path = Path(candidate) / "game" / "otv_scene_on_demand.tjs"
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8", errors="replace")
    if "var OTV_SCENE_DEMAND" not in text:
        return None
    return set(ENTRY_DEMAND_RE.findall(text))


def candidate_supplement_ids(candidate: Path) -> set[str]:
    path = Path(candidate) / "game" / "otv_scene_overlay" / "scene_library" / "index_supplement.tjs"
    if not path.is_file():
        return set()
    return set(ENTRY_DEMAND_RE.findall(path.read_text(encoding="utf-8", errors="replace")))


def validate_entry_recipe(rec: dict, index: dict, demand_ids: set[str] | None,
                          supplement_ids: set[str], resume_scene: str = "") -> dict:
    errors = []
    pending = []
    path = rec["path_scenes"]
    start = rec["start"]
    scenes = index["scenes"]
    edges = index["edges"]
    if not path:
        errors.append("path_empty")
    if start["mode"] == "natural":
        if start["start_index"] != 0 or start["proof"] != 1:
            errors.append("natural_start_contract")
        if path and path[0] != start["scene"]:
            errors.append("natural_start_scene")
    elif start["mode"] == "alternate":
        if start["start_index"] not in (1, 2, 3, 4) or start["proof"] != 2:
            errors.append("alternate_start_contract")
        if path and path[0] != start["scene"]:
            errors.append("alternate_start_scene")
    else:
        errors.append("start_mode")
    for scene_id in path:
        if scene_id not in scenes:
            errors.append("unknown_scene:" + scene_id)
    if len(path) != len(set(path)):
        errors.append("path_duplicate")
    for left, right in zip(path, path[1:]):
        if (left, right) not in edges:
            errors.append("edge_unsupported:%s->%s" % (left, right))
    if rec["path_edges"] >= 0 and rec["path_edges"] != max(0, len(path) - 1):
        errors.append("path_edges_count:%d!=%d" % (rec["path_edges"], max(0, len(path) - 1)))
    choice_pairs = set()
    for choice in rec["choices"]:
        if choice["scene"] not in path:
            errors.append("choice_scene_outside_path:" + choice["scene"])
        if choice["task"] < 0 or choice["choice"] < 0 or not choice["tag"]:
            errors.append("choice_contract:" + choice["scene"])
        key = (choice["scene"], choice["task"])
        if key in choice_pairs:
            errors.append("choice_duplicate:%s:%d" % key)
        choice_pairs.add(key)
    if rec["state_source"] == "caller_post_clear_globals":
        pending.append("post_clear_globals")
    elif rec["state_source"] != "cold_boot_source_defaults":
        pending.append("state_source:" + rec["state_source"])
    for precondition in rec["preconditions"]:
        if precondition.startswith("post_clear_globals:"):
            pending.append("post_clear_globals")
        elif precondition not in ENTRY_ALLOWED_PRECONDITIONS:
            pending.append("precondition:" + precondition)
    if not rec["checkpoint_compatible"] or rec["checkpoint_blocker"]:
        pending.append("checkpoint:" + (rec["checkpoint_blocker"] or "incompatible"))
    if not rec["body_completion"] or rec["body_blockers"]:
        pending.append("body_incomplete")
    if resume_scene:
        if resume_scene not in path:
            errors.append("resume_scene_outside_path:" + resume_scene)
        elif path.index(resume_scene) == 0:
            errors.append("resume_at_start")
    admission = {}
    for scene_id in path:
        row = scenes.get(scene_id) or {}
        if row.get("loadable") or row.get("entry_loadable"):
            admission[scene_id] = "loadable"
            continue
        if scene_id in supplement_ids:
            admission[scene_id] = "supplement"
            continue
        state = str(row.get("consumer_state") or "")
        if demand_ids is not None:
            if scene_id in demand_ids:
                admission[scene_id] = "candidate_on_demand"
                continue
        elif state in ENTRY_READY_STATES:
            # No candidate table was supplied: this is a planning projection,
            # not a runtime admission.  A run still needs the generated table.
            admission[scene_id] = "index_" + state
            continue
        if row.get("inout_type8"):
            pending.append("type8:" + scene_id)
        elif any("missing" in str(x) for x in (row.get("blocked_reasons") or [])):
            pending.append("missing:" + scene_id)
        elif any("semantic" in str(x) for x in (row.get("blocked_reasons") or [])):
            pending.append("semantic:" + scene_id)
        elif demand_ids is not None:
            pending.append("candidate_table_missing:" + scene_id)
        else:
            pending.append("not_admitted:" + scene_id)
    status = "ready" if not errors and not pending else (
        "invalid" if errors else "pending")
    return {
        "status": status,
        "errors": errors,
        "pending": sorted(set(pending)),
        "admission": admission,
        "resume_scene": resume_scene,
    }


def entry_driver_fields(rec: dict, resume_scene: str = "") -> dict:
    start_index = int(rec["start"]["start_index"])
    selections = [
        {"scene": c["scene"], "task": c["task"], "choice": c["choice"]}
        for c in rec["choices"]
    ]
    if resume_scene and resume_scene in rec["path_scenes"]:
        boundary = rec["path_scenes"].index(resume_scene)
        selections = [c for c in selections
                      if rec["path_scenes"].index(c["scene"]) >= boundary]
    return {
        "start_index": start_index,
        "stop_scene": rec["scene_id"],
        "selection": selections,
        "expected_scenes": list(rec["path_scenes"]),
        "resume_scene": resume_scene,
    }


def entry_observed(rec: dict, monitor: dict, resume_scene: str = "") -> dict:
    path = list(rec["path_scenes"])
    start_at = 0
    if resume_scene and resume_scene in path:
        start_at = path.index(resume_scene)
        path = path[start_at:]
    observed = [str(row.get("id") or "") for row in (monitor.get("scene_dones") or [])]
    cursor = 0
    missing_path = []
    for scene_id in path:
        found = -1
        for index in range(cursor, len(observed)):
            if observed[index] == scene_id:
                found = index
                break
        if found < 0:
            missing_path.append(scene_id)
        else:
            cursor = found + 1
    target_done = rec["scene_id"] in observed
    results = monitor.get("choice_results") or []
    choice_missing = []
    choice_mismatch = []
    for choice in rec["choices"]:
        if resume_scene and rec["path_scenes"].index(choice["scene"]) < start_at:
            continue
        hit = None
        for row in results:
            if int(row.get("task", -1)) == choice["task"]:
                hit = row
                break
        if hit is None:
            choice_missing.append("%s:%d" % (choice["scene"], choice["task"]))
            continue
        if int(hit.get("choice", -1)) != choice["choice"] or str(hit.get("tag") or "") != choice["tag"]:
            choice_mismatch.append("%s:%d" % (choice["scene"], choice["task"]))
    unsupported = [row for row in (monitor.get("test_stops") or [])
                   if str(row.get("reason") or "") == "unsupported_choice"]
    ok = target_done and not missing_path and not choice_missing and not choice_mismatch
    return {
        "status": "pass" if ok else ("partial" if target_done else "unmet"),
        "ok": bool(ok),
        "target_scene": rec["scene_id"],
        "target_done": bool(target_done),
        "observed_scene_dones": observed,
        "missing_path": missing_path,
        "choice_missing": choice_missing,
        "choice_mismatch": choice_mismatch,
        "unsupported_choice_events": len(unsupported),
        "resume_scene": resume_scene,
        "expected_path": list(rec["path_scenes"]),
    }


def entry_plan_summary(recipes: list[dict], index: dict, demand_ids: set[str] | None,
                       supplement_ids: set[str]) -> dict:
    groups = {}
    for rec in recipes:
        result = validate_entry_recipe(rec, index, demand_ids, supplement_ids)
        key = (rec["start"]["mode"], rec["start"]["start_index"])
        group = groups.setdefault(key, {"start": list(key), "total": 0,
                                        "ready": 0, "pending": 0, "invalid": 0,
                                        "pending_reasons": {}, "targets": []})
        group["total"] += 1
        group[result["status"] if result["status"] in ("ready", "pending", "invalid") else "invalid"] += 1
        for reason in result["pending"]:
            label = reason.split(":", 1)[0]
            group["pending_reasons"][label] = group["pending_reasons"].get(label, 0) + 1
        if result["status"] == "ready":
            group["targets"].append(rec["scene_id"])
    return {
        "schema": "otv-entry-plan-summary/1",
        "groups": [groups[key] for key in sorted(groups)],
        "total": len(recipes),
        "ready": sum(g["ready"] for g in groups.values()),
        "pending": sum(g["pending"] for g in groups.values()),
        "invalid": sum(g["invalid"] for g in groups.values()),
        "note": "ready means the recipe path passes the pinned index/edge/choice and current candidate admission gates; it is not a run or AV claim",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--candidate", required=True, help="prepared candidate root containing game/ and runtime/")
    parser.add_argument("--output", required=True, help="new/empty run output root")
    parser.add_argument("--stop-scene", default="", help="host-side stop scene id, e.g. SCENE_ID; empty = process exit")
    parser.add_argument("--audio", choices=("on", "off"), default="on",
                        help="on preserves candidate audio; off writes only the per-run mute flag")
    parser.add_argument("--auto", choices=("on", "off"), default="on",
                        help="on writes legacy otv_auto.txt; off omits it so waits require normal input")
    parser.add_argument("--canonical-tool-root", default="",
                        help="compatibility argument accepted by the shared wrapper; unused here")
    parser.add_argument("--start-disk-floor-gib", type=float, default=10.0)
    parser.add_argument("--run-disk-floor-gib", type=float, default=5.0)
    parser.add_argument("--max-disk-growth-gib", type=float, default=9.8)
    parser.add_argument("--selection", action="append", type=parse_selection, default=[],
                        metavar="SCENE:TASK:CHOICE", help="explicit choice (repeatable); none = no auto-select")
    parser.add_argument("--start-index", type=int, default=0,
                        help="test-drive legal entry: 0 natural S01_01; 1..4 alternate StartScene index "
                             "(P03/P01/P02/P04); only written to the per-run drive flag")
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--start-memory-gib", type=float, default=3.2)
    parser.add_argument("--run-memory-gib", type=float, default=1.5)
    parser.add_argument("--check", action="store_true",
                        help="validate candidate/parameters and its resource preflight; no game start")
    parser.add_argument("--print-driver", action="store_true", help="include the generated driver in check output")
    parser.add_argument("--scene-set", type=Path, default=None,
                        help="batch expectation: readiness JSON, {expected_scene_ids:[...]}, "
                             "legacy runtime index, or a scene-id list; sets stop-scene to the last expected scene")
    parser.add_argument("--scene-set-stop", default="",
                        help="trim the scene set at this scene id (inclusive)")
    parser.add_argument("--component-test", default="",
                        help="explicit otv_component_test.tjs fixture to copy into this run only; "
                             "consumed only together with the generated test-drive flag")
    parser.add_argument("--entry-recipes", default="",
                        help="pinned entry-recipes.json consumed by this runner; requires --entry or --entry-class")
    parser.add_argument("--entry-recipes-sha256", default=ENTRY_RECIPES_PIN,
                        help="expected entry-recipes SHA-256; default is the pinned thread-120 file")
    parser.add_argument("--entry", action="append", default=[], metavar="SCENE",
                        help="entry recipe target scene id (repeatable)")
    parser.add_argument("--entry-class", action="append", default=[], metavar="CLASS",
                        help="entry recipe class (repeatable)")
    parser.add_argument("--entry-index", default="",
                        help="runtime_scene_index.json for path/edge/admission validation; default is the public OTV index")
    parser.add_argument("--entry-plan-out", default="",
                        help="write the recipe validation/plan summary and exit; no game start")
    parser.add_argument("--prefix-capture-scene", default="",
                        help="capture a real scene-entry checkpoint at this scene id (natural or combined resume)")
    parser.add_argument("--prefix-capture-scenes", default="",
                        help="ordered comma-separated multi-capture target scenes (combined resume)")
    parser.add_argument("--prefix-capture-proofs", default="",
                        help="ordered expected proof values for multi-capture")
    parser.add_argument("--prefix-capture-carries", default="",
                        help="ordered expected carry values for multi-capture")
    parser.add_argument("--prefix-capture-components", default="",
                        help="ordered expected component values for multi-capture")
    parser.add_argument("--prefix-capture-start-indices", default="",
                        help="ordered expected start_index values for multi-capture")
    parser.add_argument("--prefix-capture-helper-sha256", default="",
                        help="required SHA-256 of the candidate multi-capture helper")
    parser.add_argument("--prefix-checkpoint-out", default="",
                        help="output path for a single captured checkpoint; copied after the run")
    parser.add_argument("--prefix-resume", default="",
                        help="thread-160 checkpoint file to resume from; requires the public "
                             "otv_prefix_resume.tjs helper and fails closed without it")
    parser.add_argument("--prefix-resume-sha256", default="",
                        help="optional expected SHA-256 of --prefix-resume")
    parser.add_argument("--require-normal-entry", action="store_true",
                        help="fail closed unless the engine-owned normal_entry payload is captured, "
                             "validated and restored")
    parser.add_argument("--stop-on-lib-block", action="store_true",
                        help="stop at the first LIB_BLOCK event (default waits for DONE)")
    parser.add_argument("--stop-on-boundary", action="store_true",
                        help="stop at the explicit BOUNDARY event instead of the wall")
    parser.add_argument("--prefix-fast", action="store_true",
                        help="thread-168 private legal fast input: consume normal Advance on an "
                             "explicit verified prefix scene set for P03/P01 alternate entries; "
                             "stop before the new segment; P02/P04 stay natural")
    parser.add_argument("--prefix-fast-until", default="",
                        help="boundary/new-segment scene id; required for non-P03 entries "
                             "(default P03_01C)")
    parser.add_argument("--prefix-fast-scenes", default="",
                        help="comma-separated verified prefix scene ids; required for non-P03 "
                             "entries (default P03_01A,P03_01B)")
    parser.add_argument("--prefix-fast-clicks", type=int, default=None,
                        help="normal Advance calls per 8ms tick, 1..2 (default 2)")
    parser.add_argument("--prefix-fast-module", default="",
                        help="optional path to otv_prefix_fastinput.tjs; default is the public OTV source root")
    parser.add_argument("--stop-on-prefix-fast-exit", action="store_true",
                        help="host-side stop when the module reports reason=until_scene at "
                             "--prefix-fast-until; omit to let the new segment continue normally")
    parser.add_argument("--fast-input", action="store_true",
                        help="consume only normal Message/Eye waits through otvOnClick across the run; "
                             "choices, movies, timed and unknown waits are left to existing behavior")
    parser.add_argument("--fast-input-clicks", type=int, default=None,
                        help="normal Advance calls per 8ms tick for --fast-input, 1..2 (default 2)")
    parser.add_argument("--fast-input-module", default="",
                        help="optional path to otv_prefix_fastinput.tjs; default is the public OTV source root")
    args = parser.parse_args()

    candidate = Path(args.candidate).resolve()
    output = Path(args.output).resolve()
    game = candidate / "game"
    runtime = candidate / "runtime"
    exe = runtime / "tvpwin32.exe"
    if not exe.is_file():
        alternate = runtime / "tvpwin64.exe"
        if alternate.is_file():
            exe = alternate
    static_ok = True
    errors = []
    if not game.is_dir():
        static_ok = False
        errors.append("candidate/game missing")
    if not exe.is_file():
        static_ok = False
        errors.append("candidate/runtime/tvpwin32.exe or tvpwin64.exe missing")
    if not (game / "startup.tjs").is_file():
        static_ok = False
        errors.append("candidate/game/startup.tjs missing")
    present = flags_present(game) if game.is_dir() else []
    if present:
        static_ok = False
        errors.append("candidate already has per-run flags: " + ", ".join(present))
    if output.exists() and any(output.iterdir()):
        static_ok = False
        errors.append("output is not empty: " + str(output))
    if args.timeout <= 0:
        static_ok = False
        errors.append("timeout must be positive")
    if args.start_memory_gib < args.run_memory_gib:
        static_ok = False
        errors.append("start memory floor must be >= run floor")
    if args.start_disk_floor_gib < args.run_disk_floor_gib:
        static_ok = False
        errors.append("start disk floor must be >= run disk floor")
    if args.max_disk_growth_gib <= 0:
        static_ok = False
        errors.append("max disk growth must be positive")
    disk_start = (disk_free_gib(output.anchor or candidate.anchor)
                  if game.is_dir() else None)
    if disk_start is not None and disk_start < args.start_disk_floor_gib:
        static_ok = False
        errors.append("disk free %.3f GiB below start floor %.3f GiB"
                      % (disk_start, args.start_disk_floor_gib))
    if args.start_index < 0 or args.start_index > 4:
        static_ok = False
        errors.append("start-index must be 0..4")
    component_test = Path(args.component_test).resolve() if args.component_test else None
    if component_test is not None and not component_test.is_file():
        static_ok = False
        errors.append("component test fixture missing: " + str(component_test))

    prefix_capture_scene = args.prefix_capture_scene.strip()
    prefix_resume = Path(args.prefix_resume).resolve() if args.prefix_resume else None
    prefix_checkpoint_out = (Path(args.prefix_checkpoint_out).resolve()
                             if args.prefix_checkpoint_out else None)
    multi_capture_scenes = [p.strip() for p in args.prefix_capture_scenes.split(",") if p.strip()]
    multi_capture_enabled = bool(multi_capture_scenes)
    prefix_mode = ("capture" if (prefix_capture_scene or multi_capture_enabled) else
                   ("resume" if prefix_resume is not None else "none"))
    require_normal = bool(args.require_normal_entry)
    prefix_info: dict = {}
    resume_scene = ""
    prefix: dict | None = None
    if require_normal and prefix_mode == "none":
        static_ok = False
        errors.append("--require-normal-entry needs a prefix capture or resume")
    combined_capture = bool(prefix_capture_scene and prefix_resume is not None)
    if prefix_capture_scene and prefix_checkpoint_out is None:
        static_ok = False
        errors.append("prefix capture requires --prefix-checkpoint-out")
    if prefix_resume is not None:
        if not prefix_resume.is_file():
            static_ok = False
            errors.append("prefix resume checkpoint missing: " + str(prefix_resume))
        else:
            prefix_info = inspect_checkpoint(prefix_resume)
            if not prefix_info.get("ok"):
                static_ok = False
                errors.append("prefix resume checkpoint metadata: "
                              + str(prefix_info.get("error", "unknown")))
            else:
                meta = prefix_info.get("meta") or {}
                resume_scene = str(meta.get("scene") or "")
                if not resume_scene:
                    static_ok = False
                    errors.append("prefix resume checkpoint has no scene")
                if args.prefix_resume_sha256 and (
                        str(prefix_info.get("sha256", "")).casefold()
                        != args.prefix_resume_sha256.casefold()):
                    static_ok = False
                    errors.append("prefix resume checkpoint SHA mismatch")
                if not prefix_info.get("declaration"):
                    static_ok = False
                    errors.append("prefix resume checkpoint has no OTV_RESUME_CHECKPOINT declaration")
                prefix = {"mode": "resume", "prefix_resume": 1,
                          "prefix_resume_scene": resume_scene,
                          "prefix_resume_sha256": str(prefix_info.get("sha256", "")),
                          "prefix_require_normal_entry": 1 if require_normal else 0}
                normal = prefix_info.get("normal") or {}
                if normal and not normal.get("ok", True):
                    static_ok = False
                    errors.append("prefix resume normal_entry invalid: "
                                  + ",".join(normal.get("errors", [])))
                if require_normal and int(normal.get("present", 0)) != 1:
                    static_ok = False
                    errors.append("normal_entry required but checkpoint has no normal payload")
                if prefix_capture_scene:
                    prefix.update({"prefix_capture_scene": prefix_capture_scene,
                                   "prefix_capture_stop": 1})
                    if not require_normal:
                        static_ok = False
                        errors.append("combined resume/capture requires --require-normal-entry")
                    if not args.prefix_resume_sha256:
                        static_ok = False
                        errors.append("combined resume/capture requires --prefix-resume-sha256")
                    if args.stop_scene:
                        static_ok = False
                        errors.append("combined resume/capture requires no --stop-scene")
                    if resume_scene and resume_scene == prefix_capture_scene:
                        static_ok = False
                        errors.append("combined resume/capture target must advance beyond input scene")
                elif prefix_checkpoint_out is not None:
                    static_ok = False
                    errors.append("prefix resume does not accept --prefix-checkpoint-out")
    elif prefix_capture_scene:
        prefix = {"mode": "natural", "prefix_capture_scene": prefix_capture_scene,
                  "prefix_capture_stop": 1,
                  "prefix_require_normal_entry": 1 if require_normal else 0}
    if multi_capture_enabled:
        if prefix_capture_scene:
            static_ok = False
            errors.append("single and multi prefix capture are mutually exclusive")
        if prefix_resume is None or not prefix_resume.is_file():
            static_ok = False
            errors.append("multi capture requires a readable --prefix-resume")
        if args.prefix_checkpoint_out:
            static_ok = False
            errors.append("multi capture writes per-target checkpoints; omit --prefix-checkpoint-out")
        if args.stop_scene:
            static_ok = False
            errors.append("multi capture requires no --stop-scene")
        if not require_normal:
            static_ok = False
            errors.append("multi capture requires --require-normal-entry")
        if not args.prefix_resume_sha256:
            static_ok = False
            errors.append("multi capture requires --prefix-resume-sha256")
        if len(multi_capture_scenes) != len(set(multi_capture_scenes)):
            static_ok = False
            errors.append("multi capture targets must be unique")
        if resume_scene and resume_scene in multi_capture_scenes:
            static_ok = False
            errors.append("multi capture target must advance beyond input scene")
        helper = game / "otv_prefix_resume.tjs"
        if not helper.is_file():
            static_ok = False
            errors.append("multi capture helper missing")
        elif args.prefix_capture_helper_sha256.strip():
            if sha256_file(helper).casefold() != args.prefix_capture_helper_sha256.strip().casefold():
                static_ok = False
                errors.append("multi capture helper SHA mismatch")
            helper_text = helper.read_text(encoding="utf-8", errors="replace")
            for token in ("prefix_capture_scenes", "capture_multi=1", "otv_prefix_checkpoint_multi_"):
                if token not in helper_text:
                    static_ok = False
                    errors.append("multi capture helper contract missing: " + token)
        if prefix is None:
            prefix = {"mode": "resume", "prefix_resume": 1,
                      "prefix_resume_scene": resume_scene,
                      "prefix_resume_sha256": str(prefix_info.get("sha256", "")),
                      "prefix_require_normal_entry": 1}
        prefix["prefix_capture_scenes"] = list(multi_capture_scenes)
        prefix["prefix_capture_proofs"] = parse_ordered_int_list(args.prefix_capture_proofs) or []
        prefix["prefix_capture_carries"] = parse_ordered_int_list(args.prefix_capture_carries) or []
        prefix["prefix_capture_components"] = parse_ordered_int_list(args.prefix_capture_components) or []
        prefix["prefix_capture_start_indices"] = parse_ordered_int_list(args.prefix_capture_start_indices) or []
    if prefix_mode != "none":
        prefix_module = game / "otv_prefix_resume.tjs"
        if not prefix_module.is_file():
            static_ok = False
            errors.append("prefix module missing: " + str(prefix_module))
        else:
            prefix_text = prefix_module.read_text(encoding="utf-8", errors="replace")
            if "OtvPrefixResumeBoot" not in prefix_text:
                static_ok = False
                errors.append("prefix helper has no OtvPrefixResumeBoot entry")
        startup_path = game / "startup.tjs"
        startup_text = startup_path.read_text(encoding="utf-8", errors="replace") \
            if startup_path.is_file() else ""
        if 'Scripts.execStorage("otv_prefix_resume.tjs")' not in startup_text:
            static_ok = False
            errors.append("prefix module is not wired in game/startup.tjs")
        if "OtvPrefixResumeBoot" not in startup_text:
            static_ok = False
            errors.append("prefix resume hook is not wired in game/startup.tjs")
        if "OtvPrefixResumeAfterSceneEntry" not in startup_text:
            static_ok = False
            errors.append("prefix capture hook is not wired in game/startup.tjs")
        if require_normal:
            for function_name in ("OtvNormalEntryStateCapture",
                                  "OtvNormalEntryStateValidate",
                                  "OtvNormalEntryStateRestore"):
                if function_name not in startup_text:
                    static_ok = False
                    errors.append("normal_entry engine function missing in startup.tjs: "
                                  + function_name)

    prefix_fast = None
    prefix_fast_module = None
    fast_input = None
    fast_input_module = None
    explicit_fast_args = bool(args.prefix_fast_until or args.prefix_fast_scenes
                              or args.prefix_fast_clicks is not None)
    explicit_fast_input_args = bool(args.fast_input_clicks is not None
                                    or args.fast_input_module)
    if args.stop_on_prefix_fast_exit and not args.prefix_fast:
        static_ok = False
        errors.append("--stop-on-prefix-fast-exit requires --prefix-fast")
    if explicit_fast_args and not args.prefix_fast:
        static_ok = False
        errors.append("--prefix-fast-until/--prefix-fast-scenes/--prefix-fast-clicks "
                      "require --prefix-fast")
    if explicit_fast_input_args and not args.fast_input:
        static_ok = False
        errors.append("--fast-input-clicks/--fast-input-module require --fast-input")
    if args.fast_input and args.prefix_fast:
        static_ok = False
        errors.append("--fast-input and --prefix-fast are mutually exclusive")
    if args.prefix_fast:
        if args.start_index not in PREFIX_FAST_ENTRY_PREFIX:
            static_ok = False
            errors.append("prefix fast supports --start-index 1 (P03), 2 (P01) and 4 (P04) only; "
                          "P02 stays natural until separately proven")
        if args.prefix_resume or prefix_capture_scene:
            static_ok = False
            errors.append("prefix fast cannot be combined with prefix capture/resume")
        until = args.prefix_fast_until.strip()
        scenes_raw = args.prefix_fast_scenes.strip()
        clicks = PREFIX_FAST_CLICKS if args.prefix_fast_clicks is None else args.prefix_fast_clicks
        if args.start_index == 1:
            if not until:
                until = PREFIX_FAST_UNTIL
            if not scenes_raw:
                scenes_raw = PREFIX_FAST_SCENES
        if not until or not scenes_raw:
            static_ok = False
            errors.append("prefix fast for --start-index %d requires explicit "
                          "--prefix-fast-until and --prefix-fast-scenes" % args.start_index)
        entry_prefix = PREFIX_FAST_ENTRY_PREFIX.get(args.start_index, "")
        scene_list = []
        for token in scenes_raw.split(","):
            name = token.strip()
            if not name:
                continue
            if not SCENE_ID_RE.match(name):
                static_ok = False
                errors.append("prefix fast scene id invalid: " + name)
            if name in scene_list:
                static_ok = False
                errors.append("prefix fast scene duplicated: " + name)
            else:
                scene_list.append(name)
        if not scene_list:
            static_ok = False
            errors.append("prefix fast has no prefix scene")
        if until:
            if not SCENE_ID_RE.match(until):
                static_ok = False
                errors.append("prefix fast until id invalid: " + until)
            if until in scene_list:
                static_ok = False
                errors.append("prefix fast until is inside prefix: " + until)
        if clicks < 1 or clicks > 2:
            static_ok = False
            errors.append("prefix fast clicks must be 1..2")
        if entry_prefix:
            for scene in scene_list + ([until] if until else []):
                if scene and not scene.startswith(entry_prefix + "_"):
                    static_ok = False
                    errors.append("prefix fast scene %s is outside --start-index %d entry %s_"
                                  % (scene, args.start_index, entry_prefix))
        startup_path = game / "startup.tjs"
        startup_text = startup_path.read_text(encoding="utf-8", errors="replace") \
            if startup_path.is_file() else ""
        for token in ("function otvOnClick(",
                      'Scripts.execStorage("otv_test_drive.tjs")'):
            if token not in startup_text:
                static_ok = False
                errors.append("prefix fast frontend hook missing: " + token)
        module_path = Path(args.prefix_fast_module).resolve() if args.prefix_fast_module else (
            Path(__file__).resolve().parents[1] / "原作忠实层" / "OTV" / PREFIX_FAST_MODULE_NAME)
        module_info = {"sha256": "", "ok": False, "error": "module missing"}
        if not module_path.is_file():
            static_ok = False
            errors.append("prefix fast module missing: " + str(module_path))
        else:
            module_info = inspect_prefix_fast_module(module_path)
            if not module_info.get("ok"):
                static_ok = False
                errors.append("prefix fast module policy: " + str(module_info.get("error")))
        prefix_fast = {
            "enabled": True,
            "start_index": args.start_index,
            "entry_prefix": entry_prefix,
            "until": until,
            "scenes": ",".join(scene_list),
            "scene_list": scene_list,
            "clicks_per_tick": clicks,
            "module": str(module_path),
            "module_sha256": str(module_info.get("sha256", "")),
            "policy_ok": bool(module_info.get("ok")),
        }
        prefix_fast_module = module_path

    if args.fast_input:
        clicks = 2 if args.fast_input_clicks is None else args.fast_input_clicks
        if clicks < 1 or clicks > 2:
            static_ok = False
            errors.append("fast input clicks must be 1..2")
        module_path = Path(args.fast_input_module).resolve() if args.fast_input_module else (
            Path(__file__).resolve().parents[1] / "原作忠实层" / "OTV" / PREFIX_FAST_MODULE_NAME)
        module_info = {"sha256": "", "ok": False, "error": "module missing"}
        if not module_path.is_file():
            static_ok = False
            errors.append("fast input module missing: " + str(module_path))
        else:
            module_info = inspect_prefix_fast_module(module_path, mode="fast-input")
            if not module_info.get("ok"):
                static_ok = False
                errors.append("fast input module policy: " + str(module_info.get("error")))
        startup_path = game / "startup.tjs"
        startup_text = startup_path.read_text(encoding="utf-8", errors="replace") \
            if startup_path.is_file() else ""
        for token in ("function otvOnClick(",
                      'Scripts.execStorage("otv_test_drive.tjs")'):
            if token not in startup_text:
                static_ok = False
                errors.append("fast input frontend hook missing: " + token)
        fast_input = {
            "enabled": True,
            "mode": "normal_advance_message_eye_only",
            "clicks_per_tick": clicks,
            "interval_ms": 8,
            "module": str(module_path),
            "module_sha256": str(module_info.get("sha256", "")),
            "policy_ok": bool(module_info.get("ok")),
        }
        fast_input_module = module_path

    expected_scenes = []
    if args.scene_set:
        if not args.scene_set.is_file():
            static_ok = False
            errors.append("scene set missing: " + str(args.scene_set))
        else:
            index = json.loads(args.scene_set.read_text(encoding="utf-8"))
            if isinstance(index, list):
                expected_scenes = [str(s) for s in index]
            elif isinstance(index, dict) and isinstance(index.get("expected_scene_ids"), list):
                expected_scenes = [str(s) for s in index.get("expected_scene_ids")]
            elif isinstance(index, dict):
                members = index.get("scenes") or []
                if any(isinstance(s, dict) and "scene_id" in s for s in members):
                    # Current readiness report: structurally present,
                    # capability-consumable, resource-requestable scenes with
                    # no unresolved control edge.
                    expected_scenes = [
                        s["scene_id"] for s in members
                        if isinstance(s, dict)
                        and (s.get("structural") or {}).get("status") == "present"
                        and (s.get("capability") or {}).get("status") in (
                            "supported", "supported_pending_consumption")
                        and (s.get("resource") or {}).get("status") == "requestable"
                        and "CONTROL_EDGE_UNRESOLVED" not in (s.get("root_causes") or [])
                    ]
                else:
                    # Legacy runtime_scene_index.json: loadable main component.
                    expected_scenes = [s["id"] for s in members
                                       if isinstance(s, dict) and s.get("loadable")
                                       and s.get("component") == 0]
            expected_scenes = list(dict.fromkeys(expected_scenes))
            if args.scene_set_stop:
                if args.scene_set_stop not in expected_scenes:
                    static_ok = False
                    errors.append("scene set stop not in expected set: " + args.scene_set_stop)
                else:
                    expected_scenes = expected_scenes[:expected_scenes.index(args.scene_set_stop) + 1]
            if not expected_scenes:
                static_ok = False
                errors.append("scene set has no expected scenes")
            for scene_id in expected_scenes:
                if not (game / "scene_library" / "scenes" / (scene_id + ".tjs")).is_file():
                    static_ok = False
                    errors.append("scene set member missing: " + scene_id)
            if expected_scenes and not args.stop_scene:
                args.stop_scene = expected_scenes[-1]

    entry_info = None
    entry_run_recipe = None
    entry_resume_scene = str((prefix_info.get("meta") or {}).get("scene") or "")
    if args.entry_recipes or args.entry or args.entry_class:
        if not args.entry_recipes:
            static_ok = False
            errors.append("--entry/--entry-class require --entry-recipes")
        else:
            try:
                entry_path = Path(args.entry_recipes).resolve()
                entry_data = load_entry_recipes(entry_path, args.entry_recipes_sha256)
                entry_index_path = (Path(args.entry_index).resolve() if args.entry_index else
                                    Path(__file__).resolve().parents[1] / "原作忠实层" / "OTV"
                                    / "runtime_scene_index.json")
                entry_index = load_entry_index(entry_index_path)
                entry_demand = candidate_demand_ids(candidate)
                entry_supplement = candidate_supplement_ids(candidate)
                entry_selected = select_entry_recipes(entry_data, args.entry, args.entry_class)
                entry_validations = []
                for entry_recipe_row in entry_selected:
                    check = validate_entry_recipe(entry_recipe_row, entry_index,
                                                  entry_demand, entry_supplement,
                                                  entry_resume_scene)
                    entry_validations.append({"scene": entry_recipe_row["scene_id"], **check})
                if args.entry_plan_out:
                    plan_path = Path(args.entry_plan_out).resolve()
                    plan = entry_plan_summary(entry_selected, entry_index, entry_demand,
                                              entry_supplement)
                    plan["recipes"] = entry_validations
                    plan["entry_recipes"] = {"path": str(entry_path),
                                             "sha256": sha256_file(entry_path)}
                    plan["entry_index"] = {"path": str(entry_index_path),
                                           "sha256": sha256_file(entry_index_path)}
                    plan["candidate_on_demand"] = (sorted(entry_demand)
                                                   if entry_demand is not None else None)
                    plan["candidate_supplement"] = sorted(entry_supplement)
                    write_json(plan_path, plan)
                    entry_info = {"mode": "plan", "path": str(plan_path),
                                  "plan": {k: plan[k] for k in
                                           ("total", "ready", "pending", "invalid", "groups")},
                                  "validations": entry_validations}
                    if any(row["status"] == "invalid" for row in entry_validations):
                        static_ok = False
                        errors.append("entry plan has invalid recipes")
                else:
                    if len(entry_selected) != 1:
                        static_ok = False
                        errors.append("entry run needs exactly one recipe; use --entry-plan-out for groups")
                    else:
                        entry_run_recipe = entry_selected[0]
                        check = entry_validations[0]
                        entry_info = {
                            "mode": "run",
                            "recipe": {k: entry_run_recipe[k] for k in
                                       ("scene_id", "status", "entry_class", "execution",
                                        "state_source", "start", "path_scenes", "choices",
                                        "dialog_count", "preconditions", "state_sha256",
                                        "route_sha256")},
                            "validation": check,
                            "driver": entry_driver_fields(entry_run_recipe, entry_resume_scene),
                            "entry_recipes": {"path": str(entry_path),
                                              "sha256": sha256_file(entry_path)},
                            "entry_index": {"path": str(entry_index_path),
                                            "sha256": sha256_file(entry_index_path)},
                            "candidate_on_demand_count": (len(entry_demand)
                                                          if entry_demand is not None else -1),
                        }
                        if check["status"] != "ready":
                            static_ok = False
                            errors.append("entry " + check["status"] + ": "
                                          + ",".join(check["errors"] + check["pending"]))
                        else:
                            fields = entry_driver_fields(entry_run_recipe, entry_resume_scene)
                            if args.selection:
                                existing = {(row["scene"], row["task"], row["choice"])
                                            for row in args.selection}
                                wanted = {(row["scene"], row["task"], row["choice"])
                                          for row in fields["selection"]}
                                if existing != wanted:
                                    static_ok = False
                                    errors.append("--selection conflicts with the entry recipe")
                            if args.start_index != fields["start_index"]:
                                static_ok = False
                                errors.append("--start-index conflicts with the entry recipe")
                            if args.stop_scene and args.stop_scene != fields["stop_scene"]:
                                static_ok = False
                                errors.append("--stop-scene conflicts with the entry recipe")
                            if prefix_capture_scene:
                                static_ok = False
                                errors.append("--entry cannot be combined with --prefix-capture-scene")
                            args.start_index = fields["start_index"]
                            args.stop_scene = fields["stop_scene"]
                            args.selection = fields["selection"]
            except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
                static_ok = False
                errors.append("entry: " + str(exc)[:300])

    resource_contract = inspect_resource_contract(candidate)
    resource_preflight = {"configured": False, "ok": True, "status": "not_configured"}
    if not resource_contract.get("ok"):
        static_ok = False
        errors.append("resource contract invalid: " + str(resource_contract.get("error", "unknown")))
        resource_preflight = resource_contract
    elif resource_contract.get("configured") and static_ok:
        resource_preflight = run_resource_preflight(resource_contract)
        if not resource_preflight.get("ok"):
            static_ok = False
            failed = ",".join(resource_preflight.get("failed_checks", []))
            errors.append("resource preflight failed" + (": " + failed if failed else ""))

    text = driver_text(args.selection, args.start_index, prefix, prefix_fast, fast_input)
    driver_sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
    cap = capacity(args.start_memory_gib, args.run_memory_gib) if game.is_dir() else {}
    result = {
        "schema": "otv-continuous-scene-check/1",
        "ok": static_ok,
        "mode": "check",
        "candidate": str(candidate),
        "output": str(output),
        "exe": str(exe) if exe.is_file() else "",
        "stop_scene": args.stop_scene,
        "audio": args.audio,
        "auto": args.auto,
        "mute_flag": "otv_audio_test_mute.txt" if args.audio == "off" else "",
        "auto_flag": "otv_auto.txt" if args.auto == "on" else "",
        "disk": {
            "start_free_gib": disk_start,
            "start_floor_gib": args.start_disk_floor_gib,
            "run_floor_gib": args.run_disk_floor_gib,
            "max_growth_gib": args.max_disk_growth_gib,
        },
        "selection": args.selection,
        "start_index": args.start_index,
        "stop_on_prefix_fast_exit": bool(args.stop_on_prefix_fast_exit),
        "stop_on_lib_block": bool(args.stop_on_lib_block),
        "stop_on_boundary": bool(args.stop_on_boundary),
        "require_normal_entry": require_normal,
        "driver_sha256": driver_sha,
        "flags_present": present,
        "capacity": cap,
        "start_capacity_ok": bool(cap.get("start_ok")),
        "scene_set": {"path": str(args.scene_set) if args.scene_set else "",
                      "expected": expected_scenes},
        "entry": entry_info or {"enabled": False},
        "component_test": str(component_test) if component_test else "",
        "prefix_fast": prefix_fast or {"enabled": False},
        "fast_input": fast_input or {"enabled": False},
        "prefix": {
            "mode": prefix_mode,
            "capture_scene": prefix_capture_scene,
            "checkpoint_out": str(prefix_checkpoint_out) if prefix_checkpoint_out else "",
            "resume_source": str(prefix_resume) if prefix_resume else "",
            "resume_scene": resume_scene,
            "resume_sha256": str(prefix_info.get("sha256", "")) if prefix_resume else "",
            "resume_meta": prefix_info.get("meta", {}) if prefix_resume else {},
            "normal": prefix_info.get("normal", {}) if prefix_resume else {},
            "require_normal_entry": require_normal,
            "driver_fields": prefix or {},
        },
        "resource_contract": resource_contract,
        "resource_preflight": resource_preflight,
        "errors": errors,
    }
    if static_ok and args.print_driver:
        result["driver_text"] = text
    if args.check:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if static_ok else 1

    if not static_ok:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1
    if not cap.get("start_ok"):
        result["status"] = "not_started_capacity"
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 1

    instance = output / "instance"
    savedata = instance / "savedata"
    logs = instance / "logs"
    temp = instance / "temp"
    for path in (instance, savedata, logs, temp, output / "config"):
        path.mkdir(parents=True, exist_ok=True)
    driver_path = output / "config" / "otv_test_drive.tjs"
    driver_path.write_text(text, encoding="utf-8", newline="\n")
    write_json(output / "preflight.json", result)
    created_flags = []

    def cleanup_flags() -> list[str]:
        for name in created_flags:
            path = game / name
            try:
                if path.is_file() or path.is_symlink():
                    path.unlink()
            except OSError:
                pass
        return flags_present(game)

    owned = None
    proc = None
    stop_reason = ""
    stop_detail = {}
    started = now_local()
    ram_min = cap["free_gib"]
    ram_min_detail = None
    disk_min = disk_start
    resource_peaks = ResourcePeaks()
    monitor = {
        "scene_switches": [], "scene_dones": [], "choices": [], "choice_results": [],
        "test_stops": [], "blocks": [], "errors": [], "audio": {"voice": 0, "bgm": 0, "se": 0},
        "prefix_fast": {"ready": [], "exit": [], "stop": [], "progress": []},
        "fast_input": {"ready": [], "stop": [], "progress": []},
        "input_errors": [],
        "scenes_loaded": [], "prefix_checkpoints": [], "prefix_multi_captures": [], "prefix_resumes": [],
        "prefix_loads": [], "prefix_starts": [], "normal_restores": [],
        "scene_entry_checks": [], "entry_demand_checks": [], "cgflags": [],
        "scene_demand_checks": [], "lib_demand_blocks": [],
        "global_flag_errors": [],
        "boundaries": [], "lib_blocks": [], "done": [],
    }
    current_scene = ""
    selected_keys = {(item["scene"], item["task"]) for item in args.selection}
    selected_tasks = {item["task"] for item in args.selection}
    exit_code = 1
    batch_result = None
    try:
        driver_flag = game / "otv_test_drive.tjs"
        auto_flag = game / "otv_auto.txt"
        shutil.copy2(driver_path, driver_flag)
        created_flags.append("otv_test_drive.tjs")
        if args.auto == "on":
            auto_flag.write_text("auto\n", encoding="utf-8", newline="\n")
            created_flags.append("otv_auto.txt")
        if args.audio == "off":
            mute = game / "otv_audio_test_mute.txt"
            mute.write_text("mute\n", encoding="utf-8", newline="\n")
            created_flags.append("otv_audio_test_mute.txt")
        if prefix_resume is not None:
            shutil.copy2(prefix_resume, game / "otv_resume_state.tjs")
            created_flags.append("otv_resume_state.tjs")
        if component_test is not None:
            shutil.copy2(component_test, game / "otv_component_test.tjs")
            created_flags.append("otv_component_test.tjs")
        if prefix_fast_module is not None:
            shutil.copy2(prefix_fast_module, game / PREFIX_FAST_MODULE_NAME)
            created_flags.append(PREFIX_FAST_MODULE_NAME)
        if fast_input_module is not None:
            shutil.copy2(fast_input_module, game / PREFIX_FAST_MODULE_NAME)
            created_flags.append(PREFIX_FAST_MODULE_NAME)
        env = os.environ.copy()
        env["OTV_RUN_SAVEDATA"] = str(savedata)
        env["OTV_RUN_LOGS"] = str(logs)
        env["TEMP"] = str(temp)
        env["TMP"] = str(temp)
        command = [str(exe), str(game), "-datapath=" + str(savedata),
                   "-logdir=" + str(logs), "-userconf=no"]
        stdout_path = instance / "launcher.stdout.log"
        stderr_path = instance / "launcher.stderr.log"
        with stdout_path.open("w", encoding="utf-8", newline="\n") as out, \
                stderr_path.open("w", encoding="utf-8", newline="\n") as err:
            proc = subprocess.Popen(command, cwd=str(candidate), env=env, stdout=out,
                                    stderr=err, creationflags=CREATE_NO_WINDOW)
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            owned = find_owned(proc.pid, game, savedata, logs)
            if owned:
                break
            if proc.poll() is not None:
                break
            time.sleep(0.2)
        if not owned:
            stop_reason = "tvp_process_not_found"
            write_json(output / "run-receipt.json", {
                "schema": "otv-continuous-scene-run/1", "status": stop_reason,
                "candidate": str(candidate), "output": str(output), "started_local": started,
                "ended_local": now_local(), "owned_process": None,
                "flags_after": cleanup_flags(), "audio": args.audio,
                "auto": args.auto,
            })
            return 1
        owned_record = {
            "pid": int(owned["pid"]),
            "creation_filetime_exact": str(owned["creation_filetime_exact"]),
            "creation_time": str(owned["creation_filetime_exact"]),
            "actual_exe": str(owned.get("exe", "")),
            "argv": owned.get("argv", []),
            "game": str(game), "savedata": str(savedata), "logdir": str(logs),
            "run_id": str(output.name), "owned": True, "started_local": now_local(),
        }
        write_json(output / "owned_process.json", {
            "schema": "otv-continuous-scene-owned-process/1", "owned_process": owned_record,
        })
        log_path = savedata / "krkr.console.log"
        console_tail = ConsoleTail(log_path)
        deadline = time.monotonic() + args.timeout
        loop_start = time.monotonic()
        while True:
            if time.monotonic() >= deadline:
                stop_reason = "timeout"
                break
            alive = owned_process_alive(owned_record)
            if not alive:
                stop_reason = "game_exited"
                break
            free = round(resource_peaks.sample(int(owned_record["pid"])) / (1024 ** 3), 3)
            if free < ram_min:
                ram_min = free
                detail = {"t": round(time.monotonic() - loop_start, 3), "free_gib": free}
                try:
                    mi = psutil.Process(int(owned_record["pid"])).memory_info()
                    detail["game_rss_mib"] = int(mi.rss // (1024 * 1024))
                    detail["game_commit_mib"] = int(getattr(mi, "private", mi.pagefile) // (1024 * 1024))
                except Exception:
                    pass
                ram_min_detail = detail
            if free < args.run_memory_gib:
                stop_reason = "ram_guard"
                break
            disk_free = disk_free_gib(output.anchor or candidate.anchor)
            if disk_min is None or disk_free < disk_min:
                disk_min = disk_free
            if disk_free < args.run_disk_floor_gib:
                stop_reason = "disk_guard"
                stop_detail = {"disk_free_gib": disk_free,
                               "run_floor_gib": args.run_disk_floor_gib}
                break
            if (disk_start is not None
                    and disk_start - disk_free > args.max_disk_growth_gib):
                stop_reason = "disk_guard"
                stop_detail = {"disk_free_gib": disk_free,
                               "start_free_gib": disk_start,
                               "max_growth_gib": args.max_disk_growth_gib}
                break
            lines = console_tail.read_lines()
            if lines:
                for line in lines:
                    m = SCENE_SWITCH.search(line)
                    if m:
                        source, target = m.group(1), m.group(2)
                        current_scene = target
                        monitor["scene_switches"].append({"from": source, "to": target})
                        if args.stop_scene and source == args.stop_scene:
                            stop_reason = "stop_scene_reached"
                            stop_detail = {"from": source, "to": target}
                    m = SCENE_DONE.search(line)
                    if m:
                        monitor["scene_dones"].append({
                            "id": m.group(1), "next": m.group(2),
                            "executed": int(m.group(3)) if m.group(3) else -1})
                        if args.stop_scene and m.group(1) == args.stop_scene:
                            stop_reason = "stop_scene_reached"
                            stop_detail = {"scene_done": m.group(1), "next": m.group(2)}
                    m = CHOICE_OPEN.search(line)
                    if m:
                        task = int(m.group(1))
                        monitor["choices"].append({"scene": current_scene, "task": task,
                                                   "count": int(m.group(2))})
                        if task not in selected_tasks or (
                                current_scene and (current_scene, task) not in selected_keys):
                            stop_reason = "unsupported_choice"
                            stop_detail = {"scene": current_scene, "task": task}
                    m = CHOICE_RESULT.search(line)
                    if m:
                        monitor["choice_results"].append({
                            "task": int(m.group(1)), "choice": int(m.group(2)), "tag": m.group(3)})
                    m = TEST_STOP.search(line)
                    if m:
                        monitor["test_stops"].append({"reason": m.group(1)})
                        if stop_reason:
                            stop_detail["test_stop"] = {"reason": m.group(1)}
                        else:
                            stop_reason = "test_stop"
                            stop_detail = {"reason": m.group(1)}
                    m = TEST_BLOCK.search(line)
                    if m:
                        monitor["blocks"].append({"scene": m.group(1)})
                        if stop_reason == "runtime_block":
                            stop_detail["test_block"] = {"scene": m.group(1)}
                        elif not stop_reason:
                            stop_reason = "test_block"
                            stop_detail = {"scene": m.group(1)}
                    m = GLOBAL_FLAG_ERROR.search(line)
                    if m:
                        monitor["global_flag_errors"].append({
                            "scene": m.group(1), "task": int(m.group(2)),
                            "source_line": int(m.group(3)), "flag": m.group(4),
                            "field": m.group(5), "type": m.group(6),
                            "phase": m.group(7), "code": m.group(8),
                            "value": m.group(9).rstrip("\r\n")})
                    m = ERROR_CODE.search(line)
                    if m:
                        code = m.group(1)
                        monitor["errors"].append({"code": code})
                        ctx = (monitor["global_flag_errors"][-1]
                               if monitor["global_flag_errors"] else {})
                        if not stop_reason:
                            stop_reason = "runtime_block"
                            stop_detail = {"code": code, "context": ctx}
                        elif stop_reason == "runtime_block":
                            stop_detail["code"] = code
                            stop_detail["context"] = ctx
                    m = INPUT_ERROR.search(line)
                    if m:
                        input_error = {"tick": int(m.group(1))}
                        monitor["input_errors"].append(input_error)
                        if fast_input is not None and not stop_reason:
                            stop_reason = "fast_input_error"
                            stop_detail = input_error
                    m = AUDIO_KIND.search(line)
                    if m:
                        kind = m.group(1)
                        if kind in monitor["audio"]:
                            monitor["audio"][kind] += 1
                    m = SCENE_LOADED.search(line)
                    if m:
                        monitor["scenes_loaded"].append(m.group(1))
                    m = PREFIX_CHECKPOINT.search(line)
                    if m:
                        fields = parse_kv(m.group(1))
                        monitor["prefix_checkpoints"].append(fields)
                        if multi_capture_enabled and fields.get("capture_multi") == "1":
                            index = parse_int_token(fields.get("target_index", "-1"), -1)
                            if index < 0 or index >= len(multi_capture_scenes):
                                stop_reason = "prefix_capture_invalid"
                                stop_detail = {"reason": "target_index_out_of_range", "fields": fields}
                            else:
                                expected_scene = multi_capture_scenes[index]
                                producer = str(fields.get("file", ""))
                                source = None
                                for root in (logs, savedata, game, candidate):
                                    if producer and (root / producer).is_file():
                                        source = root / producer
                                        break
                                dest = output / "checkpoint" / "multi" / (
                                    "otv-prefix-checkpoint-multi-%03d-%s.tjs" % (index, expected_scene))
                                if source is None:
                                    stop_reason = "prefix_capture_invalid"
                                    stop_detail = {"reason": "producer_missing", "fields": fields}
                                elif str(fields.get("scene", "")) != expected_scene:
                                    stop_reason = "prefix_capture_invalid"
                                    stop_detail = {"reason": "scene_mismatch", "fields": fields}
                                elif dest.exists():
                                    stop_reason = "prefix_capture_invalid"
                                    stop_detail = {"reason": "destination_exists", "dest": str(dest)}
                                else:
                                    dest.parent.mkdir(parents=True, exist_ok=True)
                                    shutil.copy2(source, dest)
                                    info = inspect_checkpoint(dest)
                                    normal = info.get("normal") or {}
                                    ok = bool(info.get("ok") and normal.get("present") == 1
                                              and normal.get("ok"))
                                    monitor["prefix_multi_captures"].append({
                                        "target_index": index, "scene": expected_scene,
                                        "path": str(dest), "sha256": sha256_file(dest),
                                        "source": str(source), "meta": info.get("meta", {}),
                                        "normal": normal, "ok": ok})
                                    if not ok:
                                        stop_reason = "prefix_capture_invalid"
                                        stop_detail = {"reason": "checkpoint_invalid", "scene": expected_scene}
                                    elif index + 1 == len(multi_capture_scenes):
                                        stop_reason = "prefix_multi_final_capture"
                                        stop_detail = {"reason": "all_targets_captured",
                                                       "scene": expected_scene,
                                                       "count": len(multi_capture_scenes)}
                        elif prefix_mode == "capture":
                            stop_reason = "prefix_checkpoint"
                            stop_detail = dict(fields)
                    m = PREFIX_RESUME_ENTRY.search(line)
                    if m:
                        monitor["prefix_resumes"].append(parse_kv(m.group(1)))
                    m = PREFIX_RESUME_LOAD.search(line)
                    if m:
                        monitor["prefix_loads"].append(parse_kv(m.group(1)))
                    m = PREFIX_RESUME_START.search(line)
                    if m:
                        monitor["prefix_starts"].append(parse_kv(m.group(1)))
                    m = NORMAL_ENTRY_RESTORED.search(line)
                    if m:
                        monitor["normal_restores"].append(parse_kv(m.group(1)))
                    m = SCENE_ENTRY_CHECK.search(line)
                    if m:
                        monitor["scene_entry_checks"].append({
                            "id": m.group(1), "from": m.group(2),
                            "component": int(m.group(3)), "tasks": int(m.group(4)),
                            "demand": int(m.group(5)), "cleared": int(m.group(6)),
                            "gaps": int(m.group(7)), "action": m.group(8)})
                    m = ENTRY_DEMAND_CHECK.search(line)
                    if m:
                        monitor["entry_demand_checks"].append({
                            "id": m.group(1), "tasks": int(m.group(2)),
                            "demand": int(m.group(3)), "cleared": int(m.group(4)),
                            "gaps": int(m.group(5)), "action": m.group(6)})
                    m = SCENE_DEMAND_CHECK.search(line)
                    if m:
                        monitor["scene_demand_checks"].append({
                            "id": m.group(1), "from": m.group(2),
                            "edge": int(m.group(3)), "tasks": int(m.group(4)),
                            "demand": int(m.group(5)), "cleared": int(m.group(6)),
                            "gaps": int(m.group(7)), "action": m.group(8)})
                    m = LIB_DEMAND_BLOCK.search(line)
                    if m:
                        monitor["lib_demand_blocks"].append({
                            "id": m.group(1), "reason": m.group(2),
                            "demand": int(m.group(3)), "gaps": int(m.group(4))})
                    m = CGFLAGS.search(line)
                    if m:
                        monitor["cgflags"].append({
                            "set": m.group(1), "count": int(m.group(2))})
                    m = LIB_BLOCK.search(line)
                    if m:
                        block = {"id": m.group(1), "reason": m.group(2)}
                        monitor["lib_blocks"].append(block)
                        if args.stop_on_lib_block:
                            stop_reason = "semantic_block"
                            stop_detail = dict(block)
                    m = BOUNDARY.search(line)
                    if m:
                        boundary = {"scene": m.group(1), "task": int(m.group(2)),
                                    "next": m.group(3)}
                        monitor["boundaries"].append(boundary)
                        if args.stop_on_boundary and not stop_reason:
                            stop_reason = "boundary"
                            stop_detail = dict(boundary)
                    m = DONE_LINE.search(line)
                    if m:
                        done = {
                            "status": m.group(1), "executed": int(m.group(2)),
                            "blocked": int(m.group(3)), "scenes": int(m.group(4))}
                        monitor["done"].append(done)
                        # TVP holds the window after the frontend's controlled
                        # exit.  A library-blocked DONE is already a semantic
                        # terminal; stop now instead of waiting for game_exited.
                        if "library_scene_blocked" in done["status"]:
                            boundary = monitor["boundaries"][-1] if monitor["boundaries"] else {}
                            block = monitor["lib_blocks"][-1] if monitor["lib_blocks"] else {}
                            demand_block = monitor["lib_demand_blocks"][-1] if monitor["lib_demand_blocks"] else {}
                            source_scene = str(boundary.get("scene") or current_scene)
                            next_scene = str(boundary.get("next") or block.get("id") or "")
                            c_scene_done = any(row.get("id") == source_scene
                                               for row in monitor["scene_dones"])
                            d_loaded = any(row.get("to") == next_scene
                                           for row in monitor["scene_switches"])
                            stop_reason = "library_scene_blocked"
                            stop_detail = {
                                **done, "boundary": boundary, "lib_block": block,
                                "demand_block": demand_block,
                                "source_scene": source_scene, "next_scene": next_scene,
                                "c_scene_done": c_scene_done, "c_done_event": True,
                                "d_loaded": d_loaded,
                            }
                        elif done["status"] in ("end", "end_of_list"):
                            boundary = monitor["boundaries"][-1] if monitor["boundaries"] else {}
                            source_scene = str(boundary.get("scene") or current_scene)
                            c_scene_done = any(row.get("id") == source_scene
                                               for row in monitor["scene_dones"])
                            d_loaded = any(row.get("to") == source_scene
                                           for row in monitor["scene_switches"])
                            stop_reason = "scene_end"
                            stop_detail = {
                                **done, "boundary": boundary,
                                "source_scene": source_scene,
                                "c_scene_done": c_scene_done, "c_done_event": False,
                                "d_loaded": d_loaded,
                            }
                        elif done["status"] == "blocked":
                            if not stop_reason:
                                stop_reason = "runtime_block"
                                stop_detail = dict(done)
                            elif stop_reason == "runtime_block":
                                stop_detail["done"] = done
                    m = PREFIX_FAST_READY.search(line)
                    if m: monitor["prefix_fast"]["ready"].append(m.group(1))
                    m = PREFIX_FAST_EXIT.search(line)
                    if m:
                        payload = m.group(1)
                        monitor["prefix_fast"]["exit"].append(payload)
                        row = parse_event_kv(payload)
                        if prefix_fast is not None and str(row.get("reason", "")) in (
                                "choice_boundary", "outside_prefix"):
                            stop_reason = "prefix_fast_" + str(row.get("reason", "unknown"))
                            stop_detail = row
                        if args.stop_on_prefix_fast_exit and str(row.get("reason", "")) == "until_scene":
                            stop_reason = "prefix_fast_until_scene"
                            stop_detail = row
                    m = PREFIX_FAST_STOP.search(line)
                    if m: monitor["prefix_fast"]["stop"].append(m.group(1))
                    m = PREFIX_FAST_PROGRESS.search(line)
                    if m: monitor["prefix_fast"]["progress"].append(m.group(1))
                    m = FAST_INPUT_READY.search(line)
                    if m: monitor["fast_input"]["ready"].append(m.group(1))
                    m = FAST_INPUT_STOP.search(line)
                    if m: monitor["fast_input"]["stop"].append(m.group(1))
                    m = FAST_INPUT_PROGRESS.search(line)
                    if m: monitor["fast_input"]["progress"].append(m.group(1))
                    # A runtime error is followed by DONE/TEST_BLOCK in the
                    # same chunk; keep parsing so the receipt has the real
                    # terminal and test-block context instead of an empty one.
                    if stop_reason and stop_reason != "runtime_block":
                        break
            if stop_reason:
                break
            time.sleep(1.0)
    finally:
        if owned:
            try:
                proc_obj = psutil.Process(int(owned["pid"]))
                if str(owned["creation_filetime_exact"]) in {
                        str(r["creation_filetime_exact"]) for r in process_rows()
                        if int(r["pid"]) == int(owned["pid"])}:
                    proc_obj.terminate()
                    try:
                        proc_obj.wait(timeout=10)
                    except psutil.TimeoutExpired:
                        proc_obj.kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        flags_after = cleanup_flags()
        if owned:
            rows = process_rows()
            owned_stopped = not any(int(r["pid"]) == int(owned["pid"])
                                    and str(r["creation_filetime_exact"]) == str(owned["creation_filetime_exact"])
                                    for r in rows)
        else:
            owned_stopped = True
        if expected_scenes:
            observed = [row["id"] for row in monitor["scene_dones"]]
            missing = [scene_id for scene_id in expected_scenes if scene_id not in observed]
            unexpected = [scene_id for scene_id in observed if scene_id not in expected_scenes]
            batch_result = {
                "schema": "otv-batch-scene-result/1",
                "expected": expected_scenes,
                "observed": observed,
                "missing": missing,
                "unexpected": unexpected,
                "status": "pass" if not missing else "incomplete",
            }
        prefix_fast_summary = (build_prefix_fast_summary(prefix_fast, monitor)
                               if prefix_fast is not None else None)
        fast_input_summary = (build_fast_input_summary(fast_input, monitor)
                              if fast_input is not None else None)
        prefix_result = {
            "mode": prefix_mode,
            "capture_scene": prefix_capture_scene,
            "capture_events": monitor["prefix_checkpoints"],
            "resume_events": monitor["prefix_resumes"],
            "resume_start_events": monitor["prefix_starts"],
            "normal_restore_events": monitor["normal_restores"],
            "prefix_replay": {"a_scenes": 0, "b_scenes": 0, "a_tasks": 0, "b_tasks": 0},
        }
        if multi_capture_enabled:
            captures = monitor["prefix_multi_captures"]
            prefix_result.update({
                "capture_scenes": list(multi_capture_scenes),
                "multi_captures": captures,
                "status": ("captured" if len(captures) == len(multi_capture_scenes)
                           and all(row.get("ok") for row in captures) else "incomplete"),
            })
            if prefix_resume is not None:
                refresh = monitor["prefix_resumes"][-1] if monitor["prefix_resumes"] else {}
                prefix_result.update({
                    "resume_source": str(prefix_resume),
                    "resume_sha256": str(prefix_info.get("sha256", "")),
                    "resume_bytes": int(prefix_info.get("bytes", 0)),
                    "resume_scene": resume_scene,
                    "resume_meta": prefix_info.get("meta", {}),
                    "normal": prefix_info.get("normal", {}),
                    "resume_event": refresh,
                    "digest_match": int(refresh.get("digest_match", 0) or 0),
                    "saved_digest": str(refresh.get("saved_digest", "")),
                    "restored_digest": str(refresh.get("restored_digest", "")),
                })
        elif prefix_mode == "capture":
            if prefix_resume is not None:
                refresh = monitor["prefix_resumes"][-1] if monitor["prefix_resumes"] else {}
                prefix_result.update({
                    "resume_source": str(prefix_resume),
                    "resume_sha256": str(prefix_info.get("sha256", "")),
                    "resume_bytes": int(prefix_info.get("bytes", 0)),
                    "resume_scene": resume_scene,
                    "resume_meta": prefix_info.get("meta", {}),
                    "normal": prefix_info.get("normal", {}),
                    "resume_event": refresh,
                    "digest_match": int(refresh.get("digest_match", 0) or 0),
                    "saved_digest": str(refresh.get("saved_digest", "")),
                    "restored_digest": str(refresh.get("restored_digest", "")),
                })
            candidates = []
            for event in monitor["prefix_checkpoints"]:
                where = str(event.get("where", ""))
                if where == "savedata":
                    candidates.append(savedata / "otv_prefix_checkpoint.tjs")
                elif where == "game":
                    candidates.append(game / "otv_prefix_checkpoint.tjs")
            candidates.extend([savedata / "otv_prefix_checkpoint.tjs",
                               game / "otv_prefix_checkpoint.tjs",
                               candidate / "otv_prefix_checkpoint.tjs"])
            found = next((p for p in candidates if p.is_file()), None)
            if found is not None:
                dest_dir = output / "checkpoint"
                dest_dir.mkdir(parents=True, exist_ok=True)
                dest = dest_dir / "otv-prefix-checkpoint.tjs"
                shutil.copy2(found, dest)
                info = inspect_checkpoint(dest)
                normal_info = info.get("normal") or {}
                normal_capture_ok = (not require_normal or
                                     (normal_info.get("present") == 1
                                      and bool(normal_info.get("ok"))))
                prefix_result.update({
                    "status": "captured" if info.get("ok") and normal_capture_ok
                              else "captured_meta_invalid",
                    "checkpoint_path": str(dest),
                    "checkpoint_sha256": str(info.get("sha256", "")),
                    "checkpoint_bytes": int(info.get("bytes", 0)),
                    "checkpoint_meta": info.get("meta", {}),
                    "normal": normal_info,
                    "checkpoint_source": ("savedata" if found.parent == savedata else
                                          "game" if found.parent == game else "candidate"),
                })
                if found.parent != savedata:
                    try:
                        found.unlink()
                    except OSError:
                        created_flags.append(found.name)
            else:
                prefix_result["status"] = "missing"
        elif prefix_mode == "resume":
            refresh = monitor["prefix_resumes"][-1] if monitor["prefix_resumes"] else {}
            prefix_result.update({
                "status": "resumed" if refresh else "no_resume_event",
                "resume_source": str(prefix_resume) if prefix_resume else "",
                "resume_sha256": str(prefix_info.get("sha256", "")),
                "resume_bytes": int(prefix_info.get("bytes", 0)),
                "resume_scene": resume_scene,
                "resume_meta": prefix_info.get("meta", {}),
                "normal": prefix_info.get("normal", {}),
                "resume_event": refresh,
                "digest_match": int(refresh.get("digest_match", 0) or 0),
                "saved_digest": str(refresh.get("saved_digest", "")),
                "restored_digest": str(refresh.get("restored_digest", "")),
            })
        entry_result = None
        if entry_info is not None and entry_info.get("mode") == "run" and entry_run_recipe is not None:
            entry_result = entry_observed(entry_run_recipe, monitor, entry_resume_scene)
            entry_result["recipe"] = entry_info.get("recipe")
            entry_result["validation"] = entry_info.get("validation")
            entry_result["driver"] = entry_info.get("driver")
            entry_result["entry_recipes"] = entry_info.get("entry_recipes")
            entry_result["entry_index"] = entry_info.get("entry_index")
            if not entry_result.get("ok"):
                errors.append("entry " + str(entry_result.get("status")))
        done_rows = monitor["scene_dones"]
        if prefix_mode == "resume":
            prefix_result["prefix_replay"] = {
                "a_scenes": 0, "b_scenes": 0, "a_tasks": 0, "b_tasks": 0,
                "resumed_at": resume_scene, "resumed_task_index": 0,
            }
        elif prefix_mode == "capture":
            ab = [row for row in done_rows if row["id"] in ("P03_01A", "P03_01B")]
            prefix_result["prefix_replay"] = {
                "a_scenes": sum(1 for row in ab if row["id"] == "P03_01A"),
                "b_scenes": sum(1 for row in ab if row["id"] == "P03_01B"),
                "a_tasks": next((row["executed"] for row in ab if row["id"] == "P03_01A"), -1),
                "b_tasks": next((row["executed"] for row in ab if row["id"] == "P03_01B"), -1),
            }
        if prefix_mode == "capture":
            normal = prefix_result.get("normal") or {}
            prefix_ok = (bool(prefix_result.get("checkpoint_sha256"))
                         and prefix_result.get("status") == "captured"
                         and (not require_normal or
                              (normal.get("present") == 1 and bool(normal.get("ok")))))
        elif prefix_mode == "resume":
            prefix_ok = (bool(prefix_result.get("resume_sha256"))
                         and int(prefix_result.get("digest_match", 0)) == 1)
            if require_normal:
                normal = prefix_result.get("normal") or {}
                restore_events = prefix_result.get("normal_restore_events") or []
                restored_log = any(int(event.get("ok", 0) or 0) == 1
                                   for event in restore_events)
                resume_event = prefix_result.get("resume_event") or {}
                prefix_ok = (prefix_ok and normal.get("present") == 1
                             and bool(normal.get("ok")) and restored_log
                             and int(resume_event.get("normal_entry_restored", 0) or 0) == 1)
        else:
            prefix_ok = True
        if entry_info is not None and entry_info.get("mode") == "run":
            prefix_ok = prefix_ok and bool((entry_result or {}).get("ok"))
        allowed_stop = {"stop_scene_reached", "prefix_checkpoint",
                        "semantic_block", "boundary", "library_scene_blocked",
                        "scene_end", "prefix_fast_until_scene"}
        stop_ok = (stop_reason in allowed_stop
                   or (stop_reason == "game_exited" and not args.stop_scene))
        last_boundary = monitor["boundaries"][-1] if monitor["boundaries"] else {}
        last_block = monitor["lib_blocks"][-1] if monitor["lib_blocks"] else {}
        loaded_targets = [row.get("to", "") for row in monitor["scene_switches"]]
        scenes_loaded = list(monitor["scenes_loaded"])
        last_loaded = (loaded_targets[-1] if loaded_targets else
                       (scenes_loaded[-1] if scenes_loaded else ""))
        source_scene = str(last_boundary.get("scene") or stop_detail.get("source_scene")
                           or last_loaded or "")
        next_scene = str(last_boundary.get("next") or last_block.get("id")
                         or stop_detail.get("next_scene") or "")
        d_loaded = bool(stop_detail.get("d_loaded"))
        if (not d_loaded and prefix_mode == "resume" and last_loaded
                and last_loaded != resume_scene and last_loaded in loaded_targets):
            d_loaded = True
        terminal = {
            "boundary": last_boundary,
            "lib_block": last_block,
            "demand_block": monitor["lib_demand_blocks"][-1] if monitor["lib_demand_blocks"] else {},
            "test_block": monitor["blocks"][-1] if monitor["blocks"] else {},
            "done": monitor["done"][-1] if monitor["done"] else {},
            "source_scene": source_scene,
            "next_scene": next_scene,
            "loaded_scenes": loaded_targets,
            "scenes_loaded": scenes_loaded,
            "last_loaded_scene": last_loaded,
            "scene_done_event": bool(source_scene) and any(
                row.get("id") == source_scene for row in monitor["scene_dones"]),
            "d_loaded": d_loaded,
        }
        if stop_reason == "game_exited" and not stop_detail:
            stop_detail = {
                "reason": "game_exited",
                "last_scene": current_scene,
                "boundary": last_boundary,
                "lib_block": last_block,
                "done": monitor["done"][-1] if monitor["done"] else {},
            }
        receipt = {
            "schema": "otv-continuous-scene-run/1",
            "status": stop_reason or "unknown",
            "candidate": str(candidate), "output": str(output),
            "started_local": started, "ended_local": now_local(),
            "stop_scene": args.stop_scene, "audio": args.audio,
            "auto": args.auto,
            "auto_flag": "otv_auto.txt" if args.auto == "on" else "",
            "selection": args.selection,
            "start_index": args.start_index,
            "stop_on_prefix_fast_exit": bool(args.stop_on_prefix_fast_exit),
            "stop_on_lib_block": bool(args.stop_on_lib_block),
            "stop_on_boundary": bool(args.stop_on_boundary),
            "require_normal_entry": require_normal,
            "driver_sha256": driver_sha,
            "owned_process": owned_record if owned else None,
            "owned_process_stopped": owned_stopped,
            "flags_before": present, "flags_after": flags_after,
            "memory": {"free_before_gib": cap.get("free_gib"), "min_gib": ram_min,
                       "run_floor_gib": args.run_memory_gib,
                       "min_detail": ram_min_detail},
            "disk": {"start_free_gib": disk_start, "min_free_gib": disk_min,
                     "start_floor_gib": args.start_disk_floor_gib,
                     "run_floor_gib": args.run_disk_floor_gib,
                     "max_growth_gib": args.max_disk_growth_gib},
            "resource_peaks": resource_peaks.data,
            "stop_detail": stop_detail,
            "counts": monitor,
            "prefix": prefix_result,
            "entry": entry_result,
            "prefix_fast": prefix_fast_summary,
            "fast_input": fast_input_summary,
            "terminal": terminal,
            "classification": ("fast_normal_input" if (
                                   fast_input is not None
                                   and (fast_input_summary or {}).get("ready_seen")
                               ) else "fast_input_incomplete" if fast_input is not None else
                               "verified_prefix_fast_input" if (
                                   prefix_fast is not None
                                   and (prefix_fast_summary or {}).get("status") == "pass_boundary")
                               else "prefix_fast_incomplete" if prefix_fast is not None else
                               "normal_entry_checkpoint_capture" if
                               prefix_mode == "capture" and require_normal else
                               "capture_checkpoint" if prefix_mode == "capture" else
                               "normal_entry_state_continuation" if
                               prefix_mode == "resume" and require_normal else
                               "diagnostic_resume_state_continuation" if
                               prefix_mode == "resume" else "normal"),
            "normal_av": False if (prefix_mode != "none" or prefix_fast is not None
                                   or fast_input is not None) else None,
            "story_pass": False,
            "batch": batch_result,
            "exit_code": 0 if (prefix_ok and stop_ok
                               and (prefix_fast is None or
                                    (prefix_fast_summary or {}).get("status") == "pass_boundary")
                               and (fast_input is None or
                                    (fast_input_summary or {}).get("ok"))
                               and (batch_result is None or batch_result["status"] == "pass")) else 1,
        }
        write_json(output / "run-receipt.json", receipt)
        exit_code = int(receipt["exit_code"])

    print(json.dumps({"status": receipt["status"], "output": str(output),
                      "owned_process_stopped": owned_stopped,
                      "flags_after": flags_after, "audio": args.audio,
                      "auto": args.auto,
                      "prefix": prefix_result, "terminal": terminal,
                      "prefix_fast": prefix_fast_summary,
                      "fast_input": fast_input_summary,
                      "batch": batch_result},
                     ensure_ascii=False, indent=2))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
