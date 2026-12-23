#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OT verified-prefix legal fast replay (Apeiria thread 189).

Purpose
-------
Replay the already-proven OT prefix ``s01_01a -> s01_02a`` with normal Advance
at a high cadence, stop before the first ``s01_02b`` wait, and hand ``s01_02b``
back to the existing voice-aware ``OTPaceTick`` contract.

This tool does not implement a player, VM, decoder, checkpoint, or second
scheduler.  It only:

* stages a private candidate from the pinned D59 candidate (game scripts are
  copied, ``assets`` stays a junction, the runtime is a small private copy),
* appends one explicit ``Scripts.execStorage("ot_verified_prefix_input.tjs")``
  line to the staged ``startup.tjs`` (the pinned base bytes are otherwise
  unchanged),
* runs the existing thread-153 private-desktop runner on that staged candidate,
* parses that runner's own receipt/console into a prefix/natural report.

No game process is started by ``stage``/``check``/``plan``.  ``run`` is the only
mode that can start a game and is never invoked automatically.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

THREAD = "Apeiria thread 189"
ISSUE = "ISSUE-20261011-02-original-fidelity"
SCHEMA = "apeiria.ot189.verified-prefix/1"

TOOL_PATH = Path(__file__).resolve()
PROGRAM_ROOT = TOOL_PATH.parents[1]                 # ...\编程组
OT_SOURCE = PROGRAM_ROOT / "原作忠实层" / "OT"
DEFAULT_MODULE = OT_SOURCE / "ot_verified_prefix_input.tjs"
GALGAME_ROOT = TOOL_PATH.parents[4]                 # E:\...\Galgame

DEFAULT_WORK = Path(
    r"D:\E盘暂存\codex借用\ISSUE-20261011-02"
    r"\dispatch-20261103-thread189-ot-verified-prefix")
DEFAULT_BASE = Path(
    r"D:\E盘暂存\codex借用\临时\bulk-source-library-production-20261101-59"
    r"\candidate\ot")
DEFAULT_RUNNER = Path(
    r"E:\ZCode Workspace\Galgame\子代理工作区\ISSUE-20261011-02"
    r"\dispatch-20261103-thread153-ot-continuous-choice"
    r"\run_ot_continuous_153.py")
DEFAULT_WMI = DEFAULT_RUNNER.with_name("wmi_start_153.py")
DEFAULT_LAUNCHER = DEFAULT_RUNNER.with_name("launch_153_wmi.ps1")

BASE_STARTUP_SHA = "7fcfabb78a541205dd970b2f0451ef2f60b9e82b8ebd8e98e44755cb67415480"
BASE_PINS = {
    "ot_scene_bridge.tjs":
        "4736a3c55f0b6426922c59c4e317c30cbfa8c3463f0b66b628b10bbbc99011ac",
    "ot_demand_asset_catalog.tjs":
        "2a051252bdfa34a634c23eeb5e5ba34a2877626c423ae1209df3fbf87223c8db",
    "ot_bgm_catalog.tjs":
        "309c1c3e3d4fcb37fed80854ab78bd4e5fb69c341f825fb87864589585480a31",
    "ot_resource_assets.tjs":
        "e1e30671a303f5d117d8322b077b52955e9481d57d7bc56d29bb902b67f7ca2d",
    "ot_dynamic_background_native.tjs":
        "5ee03b1a0bc77d220fb9abfeca9efd4405fe1440470b2d54e7d61807f6afa5cc",
    "ot_resource_presentation.tjs":
        "3ef3264d083c435eadf2c10b987f6f3100ed8afed65e4e78a97360b92d770231",
}
RUNNER_SHA = "f02cac84272bb07ee8a2750fd8495298c4661f52c859719522ee69753c4e55ef"
WMI_SHA = "c26830be122f8a812c84c0e8a0e79c405038453ed291620ecbb6c4e8dcb865d9"

FAST_MODULES = ("s01_01a.sob", "s01_02a.sob")
NATURAL_MODULE = "s01_02b.sob"
INJECTION = (
    'try { Scripts.execStorage("ot_verified_prefix_input.tjs"); } '
    'catch (eOVP) { Debug.message("[OTK10] OVP_LOAD " + eOVP.message); }\n'
)
PRIOR_PREFIX = {
    "run_id": "live-153-09",
    "s01_01a.sob": {"lines": 52, "advances": 52, "steps": 21307},
    "s01_02a.sob": {"lines": 365, "advances": 389, "steps": 436340},
    "s01_02b.sob": {"entry": "natural", "body_wait_step": 3108},
}
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
RUN_ID_RE = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
MODULE_RE = re.compile(r"s\d{2}_[A-Za-z0-9_]+\.sob")


def now_local() -> str:
    return datetime.now().astimezone().isoformat()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8", newline="\n")
    os.replace(temporary, path)


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def resolved_under(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def require_work_root(path: Path) -> Path:
    if not resolved_under(path, DEFAULT_WORK):
        raise SystemExit("write root must stay under " + str(DEFAULT_WORK))
    path.mkdir(parents=True, exist_ok=True)
    return path


def link_target(path: Path) -> Path:
    target = os.readlink(path)
    if target.startswith("\\\\?\\"):
        target = target[4:]
    return Path(target).resolve()


def make_junction(destination: Path, target: Path) -> None:
    if destination.exists() or destination.is_symlink():
        raise SystemExit("junction destination exists: " + str(destination))
    completed = subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(destination), str(target)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        creationflags=CREATE_NO_WINDOW)
    if completed.returncode != 0:
        raise SystemExit("mklink failed: " + completed.stdout + completed.stderr)
    if not destination.is_dir():
        raise SystemExit("junction missing after mklink: " + str(destination))


def copy_tree(source: Path, destination: Path) -> int:
    count = 0
    shutil.copytree(source, destination)
    for item in destination.rglob("*"):
        if item.is_file():
            count += 1
    return count


def tjs_code(text: str) -> str:
    """Return code with TJS line/block comments removed; strings are untouched."""
    output = []
    index = 0
    length = len(text)
    while index < length:
        char = text[index]
        if char == "/" and index + 1 < length and text[index + 1] == "/":
            index += 2
            while index < length and text[index] not in "\r\n":
                index += 1
            continue
        if char == "/" and index + 1 < length and text[index + 1] == "*":
            end = text.find("*/", index + 2)
            index = length if end < 0 else end + 2
            continue
        output.append(char)
        index += 1
    return "".join(output)


def tjs_balance(text: str) -> dict:
    code = tjs_code(text)
    braces = 0
    parens = 0
    square = 0
    quote = ""
    escaped = False
    index = 0
    while index < len(code):
        char = code[index]
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = ""
            index += 1
            continue
        if char in ("'", '"'):
            quote = char
        elif char == "{":
            braces += 1
        elif char == "}":
            braces -= 1
        elif char == "(":
            parens += 1
        elif char == ")":
            parens -= 1
        elif char == "[":
            square += 1
        elif char == "]":
            square -= 1
        if braces < 0 or parens < 0 or square < 0:
            break
        index += 1
    return {"braces": braces, "parens": parens, "square": square,
            "quote_open": bool(quote)}


def inspect_module(path: Path) -> dict:
    info = {"path": str(path), "exists": path.is_file(),
            "sha256": "", "bytes": 0, "ok": False, "checks": [],
            "forbidden": [], "modules": [], "error": ""}
    if not path.is_file():
        info["error"] = "module missing"
        return info
    text = path.read_text(encoding="utf-8", errors="replace")
    code = tjs_code(text)
    info["sha256"] = sha256_file(path)
    info["bytes"] = path.stat().st_size
    required = [
        "OTVP_Install", "OTK10RequestAdvance(\"verified-prefix-fast\")",
        "OTK10ChoiceActive", "OTK10SeamProviderMissing",
        "OTPaceTick", "OTPaceSceneBegin", "PACE_ADVANCE",
        "VERIFIED_PREFIX_READY", "VERIFIED_PREFIX_NATURAL",
        "s01_01a.sob", "s01_02a.sob", "s01_02b.sob",
        "OTVP_NaturalAtBoundary", "OTVP_NaturalAtScene",
    ]
    for token in required:
        ok = token in code
        info["checks"].append({"name": "token:" + token, "ok": ok})
        if not ok:
            info["error"] = "missing token: " + token
    forbidden = [
        "OTK10Write32", "OTK10Context", "OTK10Resume(",
        "OTK10LoadCatalogScene", "OTK10SourceRequestStart",
        "OTK10SourceRequestContinue", "OTK10SeamRestore",
        "OTK10SeamCapture", "OTK10Install(", "OTK10Run(",
        "OTK10AutoMode = 1", "System.exit", "Application.exit",
        "PostMessage", "SendInput", "mouse_event", "SetCursorPos",
        "keybd_event", "Storages.open", "TextStream", "new File(",
        "while (", "bank[", "heap[",
    ]
    for token in forbidden:
        if token in code:
            info["forbidden"].append(token)
    if info["forbidden"]:
        info["error"] = "forbidden tokens: " + ",".join(info["forbidden"])
    balance = tjs_balance(text)
    info["balance"] = balance
    if any(balance[key] != 0 for key in ("braces", "parens", "square")) or balance["quote_open"]:
        info["error"] = "unbalanced TJS delimiters: " + json.dumps(balance)
    modules = sorted(set(MODULE_RE.findall(code)))
    info["modules"] = modules
    if modules != list(FAST_MODULES) + [NATURAL_MODULE]:
        info["error"] = "unexpected module set: " + ",".join(modules)
    defined = set(re.findall(r"function\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(", code))
    called = set(re.findall(r"\b(OTVP_[A-Za-z0-9_]+)\s*\(", code))
    missing = sorted(called - defined)
    info["checks"].append({"name": "otvp_functions_defined",
                           "ok": not missing})
    if missing:
        info["error"] = "undefined OTVP function(s): " + ",".join(missing)
    info["checks"].append({"name": "otvp_install_call",
                           "ok": "OTVP_Install();" in code})
    for token in ("OTVP_INTERVAL_MS = 8", "typeof otPaceEnabled",
                  "OTK10AutoMode = 0"):
        info["checks"].append({"name": "policy:" + token, "ok": token in code})
    info["ok"] = not info["error"] and all(row["ok"] for row in info["checks"])
    return info


def inspect_base(base: Path) -> dict:
    checks = []
    result = {"base": str(base), "ok": False, "checks": checks,
              "startup_sha": "", "pins": {}, "module": {}, "error": ""}
    game = base / "game"
    runtime = base / "runtime"
    startup = game / "startup.tjs"

    def check(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)})

    check("base_game", game.is_dir(), game)
    check("base_runtime", runtime.is_dir(), runtime)
    check("base_startup", startup.is_file(), startup)
    check("base_auto_flag", (game / "ot_auto.txt").is_file(), game / "ot_auto.txt")
    check("base_assets", (game / "assets").is_dir(), game / "assets")
    check("base_cache_voice", (game / "cache" / "voice").is_dir(), game / "cache" / "voice")
    check("base_exe", (runtime / "tvpwin32.exe").is_file(), runtime / "tvpwin32.exe")
    if startup.is_file():
        result["startup_sha"] = sha256_file(startup)
        check("startup_sha", result["startup_sha"] == BASE_STARTUP_SHA,
              result["startup_sha"])
        text = startup.read_text(encoding="utf-8", errors="replace")
        check("startup_ot_pace_tick", "function OTPaceTick()" in text, "OTPaceTick")
        check("startup_ot_pace_begin", "function OTPaceSceneBegin(" in text,
              "OTPaceSceneBegin")
        check("startup_auto_gate", 'Storages.isExistentStorage("ot_auto.txt")' in text,
              "ot_auto gate")
    for name, expected in BASE_PINS.items():
        path = game / name
        actual = sha256_file(path) if path.is_file() else ""
        result["pins"][name] = actual
        check("pin:" + name, actual == expected, actual)
    bridge = game / "ot_scene_bridge.tjs"
    if bridge.is_file():
        text = bridge.read_text(encoding="utf-8", errors="replace")
        check("bridge_request_advance", "function OTK10RequestAdvance(kind)" in text,
              "normal Advance entry")
    assets = game / "assets"
    if assets.is_dir():
        try:
            target = link_target(assets)
            result["assets_target"] = str(target)
            check("assets_junction_target", target.is_dir(), target)
        except OSError as exc:
            check("assets_junction_target", False, repr(exc))
    result["ok"] = all(row["ok"] for row in checks)
    if not result["ok"]:
        result["error"] = "base pin/check failure"
    return result


def inspect_runner(runner: Path, expected_sha: str) -> dict:
    result = {"path": str(runner), "sha256": "", "ok": False,
              "checks": [], "error": ""}
    checks = result["checks"]

    def check(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)})

    check("runner_exists", runner.is_file(), runner)
    if runner.is_file():
        result["sha256"] = sha256_file(runner)
        check("runner_sha", result["sha256"] == expected_sha,
              result["sha256"])
        text = runner.read_text(encoding="utf-8", errors="replace")
        for token in ("--candidate", "--scene-capture-dir", "--stop-module",
                      "--receipt-out", "PACE_SCENE_BEGIN", "PACE_ADVANCE",
                      "OTK10"):
            check("runner_token:" + token, token in text, token)
    result["ok"] = all(row["ok"] for row in checks)
    if not result["ok"]:
        result["error"] = "runner pin/check failure"
    return result


def stage_candidate(work: Path, base: Path, module: Path, restage: bool) -> dict:
    staged = work / "staged" / "candidate"
    if staged.exists():
        manifest_path = staged / "staged-manifest.json"
        reusable = False
        if not restage and manifest_path.is_file():
            try:
                existing = read_json(manifest_path)
                staged_startup = staged / "game" / "startup.tjs"
                base_startup = base / "game" / "startup.tjs"
                reusable = (
                    existing.get("module_sha256") == sha256_file(module) and
                    existing.get("base_startup_sha256") ==
                    sha256_file(base_startup) and
                    staged_startup.is_file() and
                    staged_startup.read_bytes().startswith(base_startup.read_bytes()) and
                    (staged / "game" / "ot_verified_prefix_input.tjs").is_file()
                )
            except (OSError, ValueError):
                reusable = False
        if reusable:
            return existing | {"reused": True}
        if not resolved_under(staged, work) or staged.name != "candidate":
            raise SystemExit("refusing to remove unexpected staged path: " + str(staged))
        shutil.rmtree(staged)
    game_source = base / "game"
    runtime_source = base / "runtime"
    if not (game_source / "startup.tjs").is_file():
        raise SystemExit("base startup missing: " + str(game_source / "startup.tjs"))
    if not (base / "game" / "assets").is_dir():
        raise SystemExit("base assets missing")
    staged.mkdir(parents=True)
    game = staged / "game"
    game.mkdir()
    copied = 0
    for item in sorted(game_source.iterdir(), key=lambda p: p.name.casefold()):
        if item.name == "startup.tjs":
            continue
        if item.name == "assets":
            continue
        destination = game / item.name
        if item.is_dir():
            if item.name == "cache":
                copy_tree(item, destination)
            else:
                copy_tree(item, destination)
        else:
            shutil.copy2(item, destination)
        copied += 1
    assets_target = link_target(game_source / "assets")
    if not assets_target.is_dir():
        raise SystemExit("assets junction target missing: " + str(assets_target))
    make_junction(game / "assets", assets_target)

    runtime = staged / "runtime"
    runtime.mkdir()
    for name in ("tvpwin32.exe", "license.txt"):
        source = runtime_source / name
        if source.is_file():
            shutil.copy2(source, runtime / name)
    plugin_source = runtime_source / "plugin"
    if plugin_source.is_dir():
        copy_tree(plugin_source, runtime / "plugin")
    (runtime / "savedata").mkdir()

    module_source = module
    if not module_source.is_file():
        raise SystemExit("module missing: " + str(module_source))
    shutil.copy2(module_source, game / "ot_verified_prefix_input.tjs")

    base_bytes = (game_source / "startup.tjs").read_bytes()
    base_text = base_bytes.decode("utf-8", errors="strict")
    newline = "\r\n" if b"\r\n" in base_bytes else "\n"
    injection = INJECTION if INJECTION.endswith(newline) else INJECTION.rstrip("\r\n") + newline
    staged_bytes = base_bytes + injection.encode("utf-8")
    staged_text = staged_bytes.decode("utf-8", errors="strict")
    (game / "startup.tjs").write_bytes(staged_bytes)
    manifest = {
        "schema": SCHEMA + "/staged-candidate",
        "thread": THREAD,
        "issue": ISSUE,
        "created_local": now_local(),
        "base_candidate": str(base),
        "staged_candidate": str(staged),
        "base_startup_sha256": sha256_bytes(base_bytes),
        "staged_startup_sha256": sha256_bytes(staged_bytes),
        "base_startup_bytes": len(base_bytes),
        "staged_startup_bytes": len(staged_bytes),
        "module_source": str(module_source),
        "module_sha256": sha256_file(module_source),
        "injection": injection.strip(),
        "injection_count": staged_text.count(injection.strip()),
        "staged_prefix_is_base": staged_bytes.startswith(base_bytes),
        "assets_junction": str(assets_target),
        "runtime_exe_sha256": sha256_file(runtime / "tvpwin32.exe"),
        "runtime_file_count": sum(1 for p in runtime.rglob("*") if p.is_file()),
        "copied_game_top_entries": copied,
        "game_entry_count": sum(1 for p in game.iterdir()),
        "flags": {
            "ot_auto.txt": (game / "ot_auto.txt").is_file(),
            "ot_auto2.txt": (game / "ot_auto2.txt").exists(),
            "ot_mute.txt": (game / "ot_mute.txt").exists(),
            "ot_probe_soft.txt": (game / "ot_probe_soft.txt").exists(),
        },
        "game_started": False,
        "tvp_started": False,
    }
    write_json(staged / "staged-manifest.json", manifest)
    return manifest | {"reused": False}


def inspect_staged(work: Path, staged_manifest: dict, module_info: dict) -> dict:
    staged = work / "staged" / "candidate"
    game = staged / "game"
    runtime = staged / "runtime"
    checks = []

    def check(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)})

    check("staged_dir", staged.is_dir(), staged)
    check("staged_startup", (game / "startup.tjs").is_file(), game / "startup.tjs")
    check("staged_module", (game / "ot_verified_prefix_input.tjs").is_file(),
          game / "ot_verified_prefix_input.tjs")
    check("staged_auto", (game / "ot_auto.txt").is_file(), game / "ot_auto.txt")
    check("staged_assets", (game / "assets").is_dir(), game / "assets")
    check("staged_exe", (runtime / "tvpwin32.exe").is_file(),
          runtime / "tvpwin32.exe")
    if (game / "startup.tjs").is_file():
        staged_text = (game / "startup.tjs").read_text(
            encoding="utf-8", errors="strict")
        check("injection_count", staged_text.count(INJECTION.strip()) == 1,
              staged_text.count(INJECTION.strip()))
        check("injection_last", staged_text.rstrip().endswith(INJECTION.strip()),
              "appended after base startup")
        check("injection_after_pace",
              staged_text.find(INJECTION.strip()) >
              staged_text.rfind("otPaceTimer = new Timer(OTPaceTick"),
              "injection follows the existing PACE timer block")
        base_startup = Path(staged_manifest["base_candidate"], "game", "startup.tjs")
        if base_startup.is_file():
            base_bytes = base_startup.read_bytes()
            base = base_bytes.decode("utf-8", errors="strict")
            check("base_prefix_intact",
                  (game / "startup.tjs").read_bytes().startswith(base_bytes),
                  "byte-identical base startup prefix")
            check("no_extra_exec", staged_text.count('Scripts.execStorage(') ==
                  base.count('Scripts.execStorage(') + 1,
                  "one added execStorage")
        else:
            check("base_prefix_intact", False, str(base_startup))
            check("no_extra_exec", False, "base startup missing")
    if (game / "ot_verified_prefix_input.tjs").is_file():
        check("module_sha", sha256_file(game / "ot_verified_prefix_input.tjs") ==
              module_info["sha256"], module_info["sha256"])
    if (runtime / "tvpwin32.exe").is_file():
        expected = sha256_file(Path(staged_manifest["base_candidate"],
                                    "runtime", "tvpwin32.exe"))
        check("runtime_exe_sha", sha256_file(runtime / "tvpwin32.exe") == expected,
              expected)
    if (game / "assets").is_dir():
        try:
            check("assets_link", str(link_target(game / "assets")) ==
                  staged_manifest["assets_junction"],
                  staged_manifest["assets_junction"])
        except OSError as exc:
            check("assets_link", False, repr(exc))
    for name in ("ot_auto2.txt", "ot_mute.txt", "ot_probe_soft.txt"):
        check("flag_absent:" + name, not (game / name).exists(), name)
    return {"ok": all(row["ok"] for row in checks), "checks": checks}


def check_command(args) -> dict:
    work = require_work_root(Path(args.work_root))
    base = Path(args.base_candidate).resolve()
    module_info = inspect_module(Path(args.module).resolve())
    base_info = inspect_base(base)
    runner_info = inspect_runner(Path(args.runner).resolve(), args.runner_sha)
    staged_manifest = stage_candidate(work, base, Path(args.module).resolve(),
                                      args.restage) if module_info["ok"] and base_info["ok"] else {}
    staged_info = inspect_staged(work, staged_manifest, module_info) if staged_manifest else {
        "ok": False, "checks": [{"name": "staged_skipped", "ok": False,
                                 "detail": "base/module failed"}]}
    subchecks = []
    for row in module_info.get("checks", []):
        subchecks.append({"name": "module/" + row["name"], "ok": row["ok"],
                          "detail": ""})
    for row in base_info.get("checks", []):
        subchecks.append({"name": "base/" + row["name"], "ok": row["ok"],
                          "detail": row.get("detail", "")})
    for row in runner_info.get("checks", []):
        subchecks.append({"name": "runner/" + row["name"], "ok": row["ok"],
                          "detail": row.get("detail", "")})
    for row in staged_info.get("checks", []):
        subchecks.append({"name": "staged/" + row["name"], "ok": row["ok"],
                          "detail": row.get("detail", "")})
    failed = [row for row in subchecks if not row["ok"]]
    all_ok = (not failed and module_info["ok"] and base_info["ok"] and
              runner_info["ok"] and staged_info["ok"])
    report = {
        "schema": SCHEMA + "/offline-selfcheck",
        "thread": THREAD,
        "issue": ISSUE,
        "created_local": now_local(),
        "all_checks_ok": all_ok,
        "game_started": False,
        "tvp_started": False,
        "counts": {
            "module": len(module_info.get("checks", [])),
            "base": len(base_info.get("checks", [])),
            "runner": len(runner_info.get("checks", [])),
            "staged": len(staged_info.get("checks", [])),
        },
        "failed": failed,
        "module": {
            "path": module_info["path"],
            "sha256": module_info["sha256"],
            "bytes": module_info["bytes"],
            "ok": module_info["ok"],
            "modules": module_info["modules"],
            "forbidden": module_info["forbidden"],
        },
        "base": {
            "base": base_info["base"],
            "startup_sha": base_info["startup_sha"],
            "ok": base_info["ok"],
            "pins": base_info["pins"],
            "assets_target": base_info.get("assets_target", ""),
        },
        "runner": {
            "path": runner_info["path"],
            "sha256": runner_info["sha256"],
            "ok": runner_info["ok"],
        },
        "staged": staged_manifest,
        "prior_prefix": PRIOR_PREFIX,
        "limits": [
            "Offline only: no game/TVP/GUI/input was started.",
            "Fast-prefix runtime speed, s01_02b voice restoration and AV are pending a node3 representative slot.",
            "The fast prefix is not original-speed presentation and is never an AV pass.",
        ],
    }
    write_json(work / "offline-selfcheck.json", report)
    write_json(work / "manifest.json", {
        "schema": SCHEMA + "/manifest",
        "thread": THREAD,
        "issue": ISSUE,
        "created_local": now_local(),
        "tool": {
            "path": str(TOOL_PATH),
            "sha256": sha256_file(TOOL_PATH),
            "bytes": TOOL_PATH.stat().st_size,
        },
        "module": {k: module_info[k] for k in ("path", "sha256", "bytes", "ok")},
        "base": {k: base_info[k] for k in ("base", "startup_sha", "ok", "pins")},
        "runner": {k: runner_info[k] for k in ("path", "sha256", "ok")},
        "staged": staged_manifest,
        "offline_selfcheck": str(work / "offline-selfcheck.json"),
        "game_started": False,
    })
    return report


def print_summary(report: dict) -> None:
    print(json.dumps({
        "schema": report["schema"],
        "all_checks_ok": report["all_checks_ok"],
        "game_started": report["game_started"],
        "module_sha256": report["module"]["sha256"],
        "base_startup_sha256": report["base"]["startup_sha"],
        "runner_sha256": report["runner"]["sha256"],
        "staged_candidate": report["staged"].get("staged_candidate", ""),
        "staged_startup_sha256": report["staged"].get("staged_startup_sha256", ""),
        "failed": report["failed"],
    }, ensure_ascii=False, indent=2, sort_keys=True))


def build_runner_command(args, staged: Path, run_dir: Path) -> list:
    command = [
        sys.executable, "-B", "-X", "utf8", str(Path(args.runner).resolve()),
        "--candidate", str(staged),
        "--timeout", str(args.timeout),
        "--done-is-scene-progress",
        "--scene-capture-dir", str(run_dir / "frames" / "scene"),
        "--stop-module", args.stop_module,
        "--stop-grace", "5",
        "--receipt-out", str(run_dir / "receipt.json"),
        "--timeline-out", str(run_dir / "timeline.json"),
        "--artifact-dir", str(run_dir / "logs"),
        "--out", str(run_dir / "private_run.json"),
        "--ram-floor-mib", "1536",
    ]
    if args.runner_choice_click:
        command += ["--choice-click", "--choice-y", str(args.choice_y),
                    "--choice-capture-dir", str(run_dir / "frames" / "choice")]
    return command


def run_command(args) -> dict:
    work = require_work_root(Path(args.work_root))
    if not RUN_ID_RE.match(args.run_id):
        raise SystemExit("invalid --run-id")
    if args.dry_run:
        run_dir = work / "plan" / args.run_id
        run_dir.mkdir(parents=True, exist_ok=True)
    else:
        run_dir = work / "runs" / args.run_id
        if run_dir.exists():
            raise SystemExit("run directory already exists: " + str(run_dir))
        if not args.no_check:
            report = check_command(args)
            if not report["all_checks_ok"]:
                raise SystemExit("offline checks failed; run not started")
        run_dir.mkdir(parents=True)
    staged = work / "staged" / "candidate"
    command = build_runner_command(args, staged, run_dir)
    write_json(run_dir / "run-command.json", {
        "schema": SCHEMA + "/run-command",
        "thread": THREAD,
        "run_id": args.run_id,
        "command": command,
        "cwd": str(staged),
        "game_started": False,
        "created_local": now_local(),
    })
    if args.dry_run:
        print(json.dumps({"dry_run": True, "run_id": args.run_id,
                          "command": command, "run_dir": str(run_dir)},
                         ensure_ascii=False, indent=2))
        return {"dry_run": True, "run_id": args.run_id, "command": command}
    stdout_path = run_dir / "outer.stdout.log"
    stderr_path = run_dir / "outer.stderr.log"
    started = now_local()
    with stdout_path.open("wb") as stdout, stderr_path.open("wb") as stderr:
        process = subprocess.Popen(
            command, cwd=str(staged), stdin=subprocess.DEVNULL,
            stdout=stdout, stderr=stderr, creationflags=CREATE_NO_WINDOW)
        try:
            return_code = process.wait(timeout=args.timeout + 180)
            outer_timeout = False
        except subprocess.TimeoutExpired:
            process.kill()
            return_code = process.wait(timeout=30)
            outer_timeout = True
    result = {
        "schema": SCHEMA + "/run-launch",
        "thread": THREAD,
        "run_id": args.run_id,
        "started_local": started,
        "finished_local": now_local(),
        "command": command,
        "return_code": return_code,
        "outer_timeout": outer_timeout,
        "stdout": str(stdout_path),
        "stderr": str(stderr_path),
        "game_started": True,
        "receipt": str(run_dir / "receipt.json"),
    }
    write_json(run_dir / "run-launch.json", result)
    if (run_dir / "receipt.json").is_file():
        result["prefix_report"] = str(write_prefix_report(run_dir, args))
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return result


def parse_events(text: str) -> dict:
    events = {
        "ready": [], "fast_scenes": [], "fast_advances": [],
        "fast_boundaries": [], "natural": [], "natural_scene_begins": [],
        "natural_advances": [], "natural_voice_ends": [], "pace_end": [],
        "stops": [], "choices": 0, "errors": [], "done": [],
        "pace_boundaries": [], "waits": 0,
    }
    for line in text.splitlines():
        if "VERIFIED_PREFIX_READY" in line:
            events["ready"].append(line.strip())
        match = re.search(r"PACE_SCENE_BEGIN scene=(\d+) module=(\S+)", line)
        if match:
            row = {"scene": int(match.group(1)), "module": match.group(2),
                   "fast": "mode=verified-prefix-fast" in line,
                   "natural": match.group(2) == NATURAL_MODULE}
            if row["fast"]:
                events["fast_scenes"].append(row)
            if row["natural"]:
                events["natural_scene_begins"].append(row)
        match = re.search(r"PACE_SCENE_BOUNDARY scene=(\d+) module=(\S+)", line)
        if match:
            row = {"scene": int(match.group(1)), "module": match.group(2)}
            for key in ("lines", "advances", "steps"):
                found = re.search(key + r"=(\d+)", line)
                if found:
                    row[key] = int(found.group(1))
            events["pace_boundaries"].append(row)
        if "VERIFIED_PREFIX_BOUNDARY" in line:
            row = {"raw": line.strip()}
            for key in ("scene", "lines", "advances", "steps"):
                found = re.search(key + r"=(\d+)", line)
                if found:
                    row[key] = int(found.group(1))
            module = re.search(r"module=(\S+)", line)
            if module:
                row["module"] = module.group(1)
            events["fast_boundaries"].append(row)
        if "VERIFIED_PREFIX_NATURAL" in line:
            events["natural"].append(line.strip())
        if "PACE_ADVANCE" in line:
            if "mode=verified-prefix-fast" in line:
                events["fast_advances"].append(line.strip())
            else:
                match = re.search(r"scene=(\d+)", line)
                if match and int(match.group(1)) == 3:
                    events["natural_advances"].append(line.strip())
        if "PACE_VOICE_END" in line:
            match = re.search(r"scene=(\d+)", line)
            if match and int(match.group(1)) == 3:
                events["natural_voice_ends"].append(line.strip())
        if "PACE_END" in line:
            events["pace_end"].append(line.strip())
        if "VERIFIED_PREFIX_STOP" in line:
            events["stops"].append(line.strip())
        if "H491_CHOICE_SET" in line:
            events["choices"] += 1
        if re.search(r"\[OTK10\] (RUN_ERROR|VM_ERROR|FIRST_BLOCK|STEP_BUDGET)\b", line):
            events["errors"].append(line.strip())
        if re.search(r"\[OTK10\] DONE(?:\s|$)", line):
            events["done"].append(line.strip())
        if "WAIT_INPUT" in line:
            events["waits"] += 1
    return events


def write_prefix_report(run_dir: Path, args) -> Path:
    receipt_path = run_dir / "receipt.json"
    receipt = read_json(receipt_path) if receipt_path.is_file() else {}
    console_candidates = [
        run_dir / "logs" / "console.stdout.txt",
        run_dir / "console.stdout.txt",
        Path(receipt.get("stdout", "")) if receipt.get("stdout") else Path(),
    ]
    console_path = next((p for p in console_candidates if str(p) and p.is_file()),
                        None)
    text = console_path.read_text(encoding="utf-8", errors="replace") if console_path else ""
    events = parse_events(text)
    fast_by_module = {}
    for row in events["fast_boundaries"]:
        module = row.get("module", "")
        fast_by_module[module] = {
            "scene": row.get("scene"),
            "lines": row.get("lines"),
            "advances": row.get("advances"),
            "steps": row.get("steps"),
        }
    fast_scene_modules = [row["module"] for row in events["fast_scenes"]]
    natural = bool(events["natural"])
    natural_begin = bool(events["natural_scene_begins"])
    natural_advances = len([row for row in events["natural_advances"]])
    natural_voice = len([row for row in events["natural_voice_ends"]])
    expected_match = {}
    for module, expected in (("s01_01a.sob", PRIOR_PREFIX["s01_01a.sob"]),
                             ("s01_02a.sob", PRIOR_PREFIX["s01_02a.sob"])):
        observed = fast_by_module.get(module, {})
        expected_match[module] = {
            "expected": expected,
            "observed": observed,
            "lines_exact": observed.get("lines") == expected["lines"],
            "advances_exact": observed.get("advances") == expected["advances"],
        }
    report = {
        "schema": SCHEMA + "/prefix-report",
        "thread": THREAD,
        "issue": ISSUE,
        "created_local": now_local(),
        "run_id": run_dir.name,
        "run_dir": str(run_dir),
        "receipt": str(receipt_path) if receipt_path.is_file() else "",
        "console": str(console_path) if console_path else "",
        "terminal": {
            key: receipt.get(key) for key in (
                "terminal_reason", "run_status", "target_reached",
                "last_scene", "last_scene_module", "duration_sec",
                "wait_input_count", "pace_advance_count",
                "pace_voice_end_count", "choice_sets", "clicked_choices",
                "run_error_seen", "done_marker_count")
        },
        "fast": {
            "ready": bool(events["ready"]),
            "scenes": fast_scene_modules,
            "scene_begin_count": len(events["fast_scenes"]),
            "advance_count": len(events["fast_advances"]),
            "boundaries": fast_by_module,
            "choice_seen": events["choices"] > 0,
            "stop_reason": events["stops"][-1] if events["stops"] else "",
            "unexpected_module": any(
                "unexpected_module" in row for row in events["stops"]),
        },
        "natural": {
            "entered": natural,
            "scene_begin": natural_begin,
            "advance_count": natural_advances,
            "voice_end_count": natural_voice,
            "contract": "OTPaceTick: voice_finished+900ms or 1600ms without voice",
        },
        "expected_prefix": PRIOR_PREFIX,
        "expected_match": expected_match,
        "claims": {
            "fast_replay_prefix": bool(events["ready"] and
                                       len(events["fast_advances"]) >= 1),
            "prefix_scope_exact": set(fast_scene_modules) == set(FAST_MODULES),
            "natural_restored": bool(natural and natural_begin and
                                     natural_advances >= 1),
            "performance_verified": False,
            "source_state_verified": False,
            "av_pass": False,
            "original_speed_prefix": False,
            "prefix_av_evidence": False,
        },
        "unknowns": [
            "wall-clock speedup of the fast prefix (pending slot)",
            "source state after s01_02b natural entry (pending slot)",
            "voice/effect tail audibility and visual body (not AV)",
            "choice after s01_02b (no automatic choice in this module)",
        ],
        "events": {
            "ready": events["ready"],
            "natural": events["natural"],
            "pace_end": events["pace_end"],
            "stops": events["stops"],
            "errors": events["errors"],
            "done": events["done"],
        },
    }
    path = run_dir / "prefix-report.json"
    write_json(path, report)
    return path


def plan_command(args) -> dict:
    work = require_work_root(Path(args.work_root))
    report = check_command(args)
    staged = work / "staged" / "candidate"
    dry_run_dir = work / "runs" / "live-189-01"
    command = build_runner_command(args, staged, dry_run_dir)
    plan = {
        "schema": SCHEMA + "/run-plan",
        "thread": THREAD,
        "issue": ISSUE,
        "created_local": now_local(),
        "status": "ready_not_started" if report["all_checks_ok"] else "blocked",
        "offline_selfcheck": str(work / "offline-selfcheck.json"),
        "staged_candidate": str(staged),
        "module": str(Path(args.module).resolve()),
        "base_candidate": str(Path(args.base_candidate).resolve()),
        "runner": str(Path(args.runner).resolve()),
        "slot": {
            "requested": 1,
            "representative_window_sec": 600,
            "min_free_mib": 2304,
            "runtime_floor_mib": 1536,
            "private_desktop": True,
            "new_gui_for_user": False,
            "dsh_job": False,
            "do_not_share_with": "A155p600s",
            "note": "one unique node3 window; this plan does not reserve or start it",
        },
        "input_expectation": {
            "speed": "normal Advance at 8 ms cadence, not original-speed",
            "prefix": ["s01_01a.sob (52 lines / 52 advances, live-153-09)", "s01_02a.sob (365 lines / 389 advances, live-153-09)"],
            "natural": "s01_02b.sob first wait is never clicked by this module; OTPaceTick takes over",
            "choice": "OTK10ChoiceActive stops fast input; no automatic choice",
            "long_waits": "only waiting_input is advanced; pending state=2/system requests are held",
        },
        "command_foreground": command,
        "command_check": [sys.executable, "-B", "-X", "utf8",
                          str(TOOL_PATH), "check",
                          "--work-root", str(work)],
        "command_report": [sys.executable, "-B", "-X", "utf8",
                           str(TOOL_PATH), "report",
                           "--work-root", str(work),
                           "--run-id", "live-189-01"],
        "outputs": [
            "runs/<run-id>/receipt.json (thread-153 runner)",
            "runs/<run-id>/timeline.json",
            "runs/<run-id>/logs/console.stdout.txt",
            "runs/<run-id>/prefix-report.json",
        ],
        "claims": {
            "offline_checks": report["all_checks_ok"],
            "runtime_speed": False,
            "natural_voice_restored": False,
            "av_pass": False,
        },
        "wiring_hunk_153": [
            "In launch_153_wmi.ps1 add optional params:",
            "[string]$Candidate = 'D:\\E盘暂存\\codex借用\\临时\\bulk-source-library-production-20261101-59\\candidate\\ot',",
            "[string]$StartupExpected = '7fcfabb78a541205dd970b2f0451ef2f60b9e82b8ebd8e98e44755cb67415480',",
            "then replace the two hardcoded $Candidate/$StartupExpected uses with those params.",
            "No other 153 core/runner/input line changes are needed for this module.",
        ],
    }
    write_json(work / "run-plan.json", plan)
    write_json(work / "slot-request.json", {
        "schema": SCHEMA + "/slot-request",
        "thread": THREAD,
        "issue": ISSUE,
        "status": plan["status"],
        **plan["slot"],
        "run_plan": str(work / "run-plan.json"),
    })
    return plan


def report_command(args) -> dict:
    work = require_work_root(Path(args.work_root))
    run_dir = work / "runs" / args.run_id
    if not run_dir.is_dir():
        raise SystemExit("run directory missing: " + str(run_dir))
    if not (run_dir / "receipt.json").is_file():
        raise SystemExit("receipt missing: " + str(run_dir / "receipt.json"))
    path = write_prefix_report(run_dir, args)
    report = read_json(path)
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--work-root", default=str(DEFAULT_WORK))
    parser.add_argument("--base-candidate", default=str(DEFAULT_BASE))
    parser.add_argument("--module", default=str(DEFAULT_MODULE))
    parser.add_argument("--runner", default=str(DEFAULT_RUNNER))
    parser.add_argument("--runner-sha", default=RUNNER_SHA)
    parser.add_argument("--restage", action="store_true")
    parser.add_argument("--timeout", type=int, default=600)
    parser.add_argument("--stop-module", default="s01_03a.sob")
    parser.add_argument("--runner-choice-click", action="store_true")
    parser.add_argument("--choice-y", type=int, default=280)
    parser.add_argument("--run-id", default="")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--no-check", action="store_true")
    parser.add_argument("command", nargs="?", default="plan",
                        choices=("stage", "check", "plan", "run", "report"))
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    if args.command in ("stage", "check", "plan"):
        report = check_command(args) if args.command != "plan" else plan_command(args)
        if args.command == "plan":
            print(json.dumps(report, ensure_ascii=False, indent=2,
                             sort_keys=True))
        else:
            print_summary(report)
        return 0 if (report.get("all_checks_ok") if args.command != "plan"
                     else report["status"] == "ready_not_started") else 1
    if args.command == "run":
        if not args.run_id:
            parser.error("--run-id is required for run")
        result = run_command(args)
        return 0 if not result.get("outer_timeout") else 1
    if args.command == "report":
        if not args.run_id:
            parser.error("--run-id is required for report")
        report_command(args)
        return 0
    parser.error("unknown command")
    return 2


if __name__ == "__main__":
    sys.exit(main())
