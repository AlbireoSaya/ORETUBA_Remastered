#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Run a profile-pinned OTV runner without copying the runner per test.

The product runner remains the only scene scheduler. This shared wrapper uses
the existing private-desktop process helper to launch the profile-pinned runner,
so its TVP child inherits the private desktop. It does not send input. The
candidate's explicit normal-callback helper is the only input seam used by
prefix-fast capture/resume runs.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from runtime_probe_support import ConsoleTail, ResourcePeaks


RUNNER_TIMEOUT_SECONDS = 1800
POLL_SECONDS = 0.5
START_MEMORY_GIB = 3.2
RUN_MEMORY_GIB = 1.5
START_DISK_FLOOR_GIB = 10.0
RUN_DISK_FLOOR_GIB = 5.0
MAX_DISK_GROWTH_GIB = 9.8
SELECTIONS = (
    "S01_02C:239:0", "S01_02E:332:1", "S01_03B:160:0",
    "S01_04E:191:0", "S01_04L:264:1", "S02_03B:496:0",
    "S02_03G:1013:0", "S02_05A:203:1", "S02_05E:400:0",
    "S02_06B:196:0", "S02_06F:355:0", "S02_09C:218:0",
    "S03C_01D:165:1", "S04_03E:339:0", "S01_08C0:250:0",
    "S01_08D0:504:0", "S01_08D4:791:0", "S01_09C0:481:2",
)
SEAM_MARKER = "ENTRY_STATE seam from=S01_14J2 to=M01_01 carry=1"
TYPE5_START = re.compile(r"\[OTV\]\[InOut_Act\] START id=(\d+) type=5(?:\s|$)")


def workspace_root() -> Path:
    here = Path(__file__).resolve()
    for parent in (here.parent, *here.parents):
        if (parent / "AGENTS.md").is_file() and (parent / "Galgame.md").is_file():
            return parent
    raise OSError("workspace root was not found")


def load_module(path: Path, module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, str(path))
    if spec is None or spec.loader is None:
        raise OSError("module could not be loaded: %s" % path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def invoke_capture(capture_tool: Path, desktop_name: str, game: dict,
                   output: Path, stage: str) -> dict:
    exe = Path(str(game.get("actual_exe") or ""))
    if not exe.is_file():
        return {"stage": stage, "status": "blocked", "reason": "owned_exe_missing"}
    capture_dir = output / "window-captures"
    capture_dir.mkdir(parents=True, exist_ok=True)
    image_name = stage + ".png"
    receipt_name = stage + ".json"
    command = [
        sys.executable, "-Xutf8", "-B", str(capture_tool),
        "--desktop", "private", "--desktop-name", desktop_name,
        "--pid", str(int(game["pid"])),
        "--creation-filetime", str(game["creation_filetime_exact"]),
        "--window-class", "TVPMainWindow", "--expected-exe", str(exe),
        "--expected-exe-path-sha256",
        hashlib.sha256(str(exe).casefold().encode("utf-16le")).hexdigest(),
        "--scope", "client", "--method", "auto",
        "--run-dir", str(capture_dir), "--out-name", image_name,
        "--receipt-name", receipt_name,
    ]
    try:
        result = subprocess.run(
            command, cwd=str(workspace_root()), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=40,
            creationflags=0x08000000,
        )
        receipt_path = capture_dir / receipt_name
        receipt = None
        if receipt_path.is_file():
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
        image_path = capture_dir / image_name
        return {
            "stage": stage,
            "status": (receipt or {}).get("status", "receipt_missing"),
            "capture_exit_code": result.returncode,
            "desktop_name": desktop_name,
            "pid": int(game["pid"]),
            "creation_filetime_exact": str(game["creation_filetime_exact"]),
            "hwnd": (receipt or {}).get("hwnd"),
            "receipt_path": str(receipt_path),
            "receipt_sha256": sha256_file(receipt_path) if receipt_path.is_file() else None,
            "image_path": str(image_path) if image_path.is_file() else None,
            "image_sha256": sha256_file(image_path) if image_path.is_file() else None,
            "error": (receipt or {}).get("error"),
        }
    except Exception as exc:
        return {"stage": stage, "status": "capture_exception",
                "error": "%s: %s" % (type(exc).__name__, exc)}


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def resolve_stop_scene(stop_scene: str | None, prefix_fast: bool,
                       prefix_capture_scene: str, prefix_capture_scenes: str,
                       prefix_resume: str) -> str:
    """Let a capture/resume prefix boundary own its terminal stop."""
    if prefix_capture_scenes:
        if stop_scene not in (None, ""):
            raise ValueError("multi-capture owns its final checkpoint stop; omit --stop-scene")
        return ""
    if prefix_fast and (prefix_capture_scene or prefix_resume):
        if stop_scene not in (None, ""):
            raise ValueError("prefix-fast capture/resume owns the stop boundary; omit --stop-scene")
        return ""
    return stop_scene or "M01_01"


def runner_diagnostic_fields(output: Path) -> dict:
    fields = {}
    for key, name in (("terminal", "runner-terminal.json"),
                      ("exception", "runner-exception.json")):
        path = output / name
        fields[key] = {
            "path": str(path),
            "present": path.is_file(),
            "sha256": sha256_file(path) if path.is_file() else None,
            "bytes": path.stat().st_size if path.is_file() else 0,
        }
    receipt = output / "run-receipt.json"
    fields["run_receipt_present"] = receipt.is_file()
    return fields


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-profile", required=True, help="fixed baseline paths and hashes; no runner copy")
    parser.add_argument("--check-profile", action="store_true", help="validate inputs only; no process or output directory")
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--start-index", type=int, default=0)
    parser.add_argument("--stop-scene", default=None,
                        help="ordinary run stop scene; prefix-fast capture/resume stops at its until scene")
    parser.add_argument("--audio", choices=("on", "off"), default="on")
    parser.add_argument("--auto", choices=("on", "off"), default="on",
                        help="on preserves legacy otv_auto.txt; off omits it for normal-input runs")
    parser.add_argument("--timeout", type=int, default=RUNNER_TIMEOUT_SECONDS)
    parser.add_argument("--start-memory-gib", type=float, default=START_MEMORY_GIB)
    parser.add_argument("--run-memory-gib", type=float, default=RUN_MEMORY_GIB)
    parser.add_argument("--start-disk-floor-gib", type=float, default=START_DISK_FLOOR_GIB)
    parser.add_argument("--run-disk-floor-gib", type=float, default=RUN_DISK_FLOOR_GIB)
    parser.add_argument("--max-disk-growth-gib", type=float, default=MAX_DISK_GROWTH_GIB)
    parser.add_argument("--selection", action="append", default=None,
                        help="explicit scene:task:choice; defaults to the fixed 18-choice route")
    parser.add_argument("--stop-on-lib-block", action="store_true",
                        help="stop the product runner at its first actual LIB_BLOCK")
    parser.add_argument("--require-normal-entry", action="store_true")
    parser.add_argument("--prefix-capture-scene", default="")
    parser.add_argument("--prefix-capture-scenes", default="",
                        help="ordered comma-separated multi-capture targets for the pinned helper")
    parser.add_argument("--prefix-capture-proofs", default="",
                        help="ordered expected proof values, one per target")
    parser.add_argument("--prefix-capture-carries", default="",
                        help="ordered expected carry values (0/1), one per target")
    parser.add_argument("--prefix-capture-components", default="",
                        help="ordered expected component values, one per target")
    parser.add_argument("--prefix-capture-start-indices", default="",
                        help="ordered expected start_index values, one per target")
    parser.add_argument("--prefix-capture-input-scene", default="")
    parser.add_argument("--prefix-capture-input-proof", type=int, default=None)
    parser.add_argument("--prefix-capture-input-carry", type=int, default=None)
    parser.add_argument("--prefix-capture-input-component", type=int, default=None)
    parser.add_argument("--prefix-capture-input-start-index", type=int, default=None)
    parser.add_argument("--prefix-capture-helper-sha256", default="",
                        help="exact H-pinned selection-cursor helper SHA-256")
    parser.add_argument("--prefix-resume", default="")
    parser.add_argument("--prefix-resume-sha256", default="")
    parser.add_argument("--rolling-capture-contract", default="")
    parser.add_argument("--rolling-capture-contract-sha256", default="")
    parser.add_argument("--resume-latest", default="")
    parser.add_argument("--resume-latest-sha256", default="")
    parser.add_argument("--stop-after-capture-scene", default="",
                        help="exit this process after the named rolling target is validated")
    parser.add_argument("--prefix-fast", action="store_true")
    parser.add_argument("--prefix-fast-until", default="")
    parser.add_argument("--prefix-fast-scenes", default="")
    parser.add_argument("--prefix-fast-clicks", type=int, default=None)
    parser.add_argument("--prefix-fast-module", default="",
                        help="defaults to the pinned thread1131 safe helper")
    parser.add_argument("--fast-input", action="store_true",
                        help="consume only normal Message/Eye waits through pinned otvOnClick module")
    parser.add_argument("--fast-input-clicks", type=int, default=None)
    parser.add_argument("--fast-input-module", default="")
    args = parser.parse_args()
    profile_path = Path(args.run_profile).resolve()
    profile = json.loads(profile_path.read_text(encoding="utf-8-sig"))

    if args.rolling_capture_contract:
        if not args.rolling_capture_contract_sha256:
            raise ValueError("--rolling-capture-contract requires its SHA-256 pin")
        audio_explicit = any(token == "--audio" or token.startswith("--audio=")
                             for token in sys.argv[1:])
        if audio_explicit and args.audio != "off":
            raise ValueError("rolling capture contract requires --audio off")
        args.audio = "off"
        if bool(args.resume_latest) != bool(args.resume_latest_sha256):
            raise ValueError("--resume-latest and --resume-latest-sha256 must be supplied together")
    elif args.resume_latest or args.resume_latest_sha256:
        raise ValueError("--resume-latest requires --rolling-capture-contract")
    if args.stop_after_capture_scene and not args.rolling_capture_contract:
        raise ValueError("--stop-after-capture-scene requires --rolling-capture-contract")

    if args.timeout <= 0 or args.timeout > RUNNER_TIMEOUT_SECONDS:
        raise ValueError("--timeout must be within the existing bounded runner maximum")
    if (args.start_disk_floor_gib != START_DISK_FLOOR_GIB
            or args.run_disk_floor_gib != RUN_DISK_FLOOR_GIB
            or args.max_disk_growth_gib != MAX_DISK_GROWTH_GIB):
        raise ValueError("E2703 cumulative task budget is pinned to 10/5 GiB floors and 9.8 GiB remaining growth")
    raw_multi_scenes = args.prefix_capture_scenes.strip()
    multi_scenes = ([part.strip() for part in raw_multi_scenes.split(",")]
                    if raw_multi_scenes else [])
    if any(not part for part in multi_scenes):
        raise ValueError("multi-capture target list contains an empty item")
    if args.prefix_capture_scene and multi_scenes:
        raise ValueError("single and multi prefix capture options are mutually exclusive")
    if args.require_normal_entry and not (args.prefix_capture_scene or multi_scenes or args.prefix_resume or args.resume_latest):
        raise ValueError("--require-normal-entry requires prefix capture or resume")
    if args.prefix_resume_sha256 and not args.prefix_resume:
        raise ValueError("--prefix-resume-sha256 requires --prefix-resume")
    if (args.prefix_fast_until or args.prefix_fast_scenes or args.prefix_fast_clicks is not None
            or args.prefix_fast_module) and not args.prefix_fast:
        raise ValueError("prefix-fast options require --prefix-fast")
    explicit_fast_input_args = args.fast_input_clicks is not None or bool(args.fast_input_module)
    if explicit_fast_input_args and not args.fast_input:
        raise ValueError("--fast-input-clicks/--fast-input-module require --fast-input")
    if args.fast_input and args.prefix_fast:
        raise ValueError("--fast-input and --prefix-fast are mutually exclusive")
    if multi_scenes and not args.rolling_capture_contract:
        if len(multi_scenes) < 1 or len(multi_scenes) != len(set(multi_scenes)):
            raise ValueError("multi-capture requires at least one unique ordered scene")
        if not args.prefix_resume or not args.prefix_resume_sha256:
            raise ValueError("multi-capture requires a SHA-pinned --prefix-resume")
        if not args.require_normal_entry:
            raise ValueError("multi-capture requires --require-normal-entry")
        if not args.prefix_capture_helper_sha256:
            raise ValueError("multi-capture requires --prefix-capture-helper-sha256")
        if args.prefix_capture_helper_sha256.casefold() != profile["prefix_capture_helper_sha256"].casefold():
            raise ValueError("multi-capture helper SHA must pin the H selection-cursor helper")
        arrays = (args.prefix_capture_proofs, args.prefix_capture_carries,
                  args.prefix_capture_components, args.prefix_capture_start_indices)
        if any(not value or len(value.split(",")) != len(multi_scenes) for value in arrays):
            raise ValueError("multi-capture requires proof/carry/component/start-index values for every target")
        try:
            parsed_carries = [int(value.strip()) for value in args.prefix_capture_carries.split(",")]
            for value in (args.prefix_capture_proofs, args.prefix_capture_components,
                          args.prefix_capture_start_indices):
                if any(int(item.strip()) < 0 for item in value.split(",")):
                    raise ValueError("multi-capture integer contract values must be non-negative")
        except ValueError as exc:
            raise ValueError("multi-capture contract arrays must contain non-negative integers") from exc
        if any(value not in (0, 1) for value in parsed_carries):
            raise ValueError("multi-capture carry values must be 0 or 1")
        if (not args.prefix_capture_input_scene.strip()
                or args.prefix_capture_input_proof is None
                or args.prefix_capture_input_carry not in (0, 1)
                or args.prefix_capture_input_component is None
                or args.prefix_capture_input_start_index is None):
            raise ValueError("multi-capture requires the complete expected resume checkpoint header")
    runner_stop_scene = ("" if args.rolling_capture_contract else resolve_stop_scene(
        args.stop_scene, args.prefix_fast, args.prefix_capture_scene,
        ",".join(multi_scenes), args.prefix_resume))

    root = workspace_root()
    fast_input_module = None
    if args.fast_input:
        clicks = 2 if args.fast_input_clicks is None else args.fast_input_clicks
        if clicks != 2:
            raise ValueError("E2703 fast-input is pinned to two normal-Advance calls per tick")
        fast_input_module = Path(profile["fast_input_module"]).resolve()
        requested_module = (Path(args.fast_input_module).resolve()
                            if args.fast_input_module else fast_input_module)
        if os.path.normcase(str(requested_module)) != os.path.normcase(str(fast_input_module)):
            raise ValueError("fast-input module must be the pinned OTV normal-Advance module")
        if not fast_input_module.is_file() or sha256_file(fast_input_module).casefold() != profile["fast_input_module_sha256"].casefold():
            raise ValueError("pinned OTV fast-input module SHA mismatch")
    candidate = Path(args.candidate).resolve()
    output = Path(args.output).resolve()
    expected_candidate = Path(profile["candidate"]).resolve()
    if os.path.normcase(str(candidate)) != os.path.normcase(str(expected_candidate)):
        raise ValueError("candidate must match the run profile")
    allowed_output_roots = (Path(profile["output_root"]).resolve(),)
    output_is_allowed = False
    for allowed_root in allowed_output_roots:
        try:
            output.relative_to(allowed_root)
            output_is_allowed = True
            break
        except ValueError:
            continue
    if not output_is_allowed:
        raise ValueError("output must remain inside the profile output root")
    if not candidate.is_dir():
        raise FileNotFoundError("candidate root is missing: %s" % candidate)
    manifest_path = candidate / "candidate_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    resource_root = Path(str((manifest.get("resource_demand") or {}).get("task_root") or "")).resolve()
    if os.path.normcase(str(resource_root)) != os.path.normcase(str(Path(profile["resource_task_root"]).resolve())):
        raise ValueError("candidate resource task root must match the run profile")
    if output.exists() and any(output.iterdir()):
        raise FileExistsError("output directory is not empty: %s" % output)

    code_root = root / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组"
    tool_root = code_root / "工具"
    runner = Path(profile["runner"]).resolve()
    capture_tool = root / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "工具" / "capture_owned_game_window.py"
    private_helper = root / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "工具" / "r_private_desktop_process.py"
    for path in (runner, capture_tool, private_helper):
        if not path.is_file():
            raise FileNotFoundError("required existing tool is missing: %s" % path)
    if sha256_file(runner).casefold() != profile["runner_sha256"].casefold():
        raise ValueError("runner SHA does not match the run profile")

    if args.check_profile:
        print(json.dumps({"status": "profile_valid", "runner": str(runner), "candidate": str(candidate),
                          "profile_sha256": sha256_file(profile_path), "game_started": False}))
        return 0
    output.mkdir(parents=True, exist_ok=True)

    selections = (tuple(args.selection) if args.selection is not None else
                  (() if (multi_scenes or args.rolling_capture_contract) else SELECTIONS))
    runner_command = [
        sys.executable, "-Xutf8", "-B", str(runner),
        "--candidate", str(candidate), "--output", str(output),
        "--canonical-tool-root", str(tool_root),
        "--start-index", str(args.start_index),
        "--stop-scene", runner_stop_scene, "--audio", args.audio,
        "--auto", args.auto,
        "--timeout", str(args.timeout),
        "--start-memory-gib", str(args.start_memory_gib),
        "--run-memory-gib", str(args.run_memory_gib),
        "--start-disk-floor-gib", str(args.start_disk_floor_gib),
        "--run-disk-floor-gib", str(args.run_disk_floor_gib),
        "--max-disk-growth-gib", str(args.max_disk_growth_gib),
    ]
    if args.stop_on_lib_block:
        runner_command.append("--stop-on-lib-block")
    if args.prefix_fast and (args.prefix_capture_scene or args.prefix_resume):
        runner_command.append("--stop-on-prefix-fast-exit")
    if args.require_normal_entry:
        runner_command.append("--require-normal-entry")
    if args.prefix_capture_scene:
        runner_command.extend(("--prefix-capture-scene", args.prefix_capture_scene,
                               "--prefix-checkpoint-out",
                               str(output / "checkpoint" / "otv-prefix-checkpoint.tjs")))
    if multi_scenes:
        runner_command.extend(("--prefix-capture-scenes", ",".join(multi_scenes),
                               "--prefix-capture-proofs", args.prefix_capture_proofs,
                               "--prefix-capture-carries", args.prefix_capture_carries,
                               "--prefix-capture-components", args.prefix_capture_components,
                               "--prefix-capture-start-indices", args.prefix_capture_start_indices,
                               "--prefix-capture-input-scene", args.prefix_capture_input_scene,
                               "--prefix-capture-input-proof", str(args.prefix_capture_input_proof),
                               "--prefix-capture-input-carry", str(args.prefix_capture_input_carry),
                               "--prefix-capture-input-component", str(args.prefix_capture_input_component),
                               "--prefix-capture-input-start-index", str(args.prefix_capture_input_start_index),
                               "--prefix-capture-helper-sha256",
                               args.prefix_capture_helper_sha256))
    if args.prefix_resume:
        runner_command.extend(("--prefix-resume", str(Path(args.prefix_resume).resolve())))
        if args.prefix_resume_sha256:
            runner_command.extend(("--prefix-resume-sha256", args.prefix_resume_sha256))
    if args.rolling_capture_contract:
        runner_command.extend(("--rolling-capture-contract",
                               str(Path(args.rolling_capture_contract).resolve()),
                               "--rolling-capture-contract-sha256",
                               args.rolling_capture_contract_sha256))
        if args.resume_latest:
            runner_command.extend(("--resume-latest",
                                   str(Path(args.resume_latest).resolve()),
                                   "--resume-latest-sha256", args.resume_latest_sha256))
        if args.stop_after_capture_scene:
            runner_command.extend(("--stop-after-capture-scene",
                                   args.stop_after_capture_scene))
    if args.prefix_fast:
        runner_command.append("--prefix-fast")
        if args.prefix_fast_until:
            runner_command.extend(("--prefix-fast-until", args.prefix_fast_until))
        if args.prefix_fast_scenes:
            runner_command.extend(("--prefix-fast-scenes", args.prefix_fast_scenes))
        if args.prefix_fast_clicks is not None:
            runner_command.extend(("--prefix-fast-clicks", str(args.prefix_fast_clicks)))
        module_path = (Path(args.prefix_fast_module).resolve() if args.prefix_fast_module else
                       root / "子代理工作区" / "ISSUE-20261011-02" / "v3-20261111"
                       / "otv-unique" / "thread1131-control" / "prefix_reuse-01"
                       / "otv_prefix_fastinput_safe.tjs")
        runner_command.extend(("--prefix-fast-module", str(module_path)))
    if args.fast_input:
        runner_command.extend(("--fast-input", "--fast-input-clicks", "2",
                               "--fast-input-module", str(fast_input_module)))
    for selection in selections:
        runner_command.extend(("--selection", selection))

    helper = load_module(private_helper, "thread1121_private_desktop")
    state = {
        "console": ConsoleTail(output / "instance" / "savedata" / "krkr.console.log"),
        "game": None,
        "desktop_name": None,
        "seam_seen": False,
        "active_type5": None,
        "capture_start": False,
        "capture_end": False,
        "captures": [],
        "observer_errors": [],
    }

    resource_peaks = ResourcePeaks()

    def observe(sample: dict) -> None:
        state["desktop_name"] = sample.get("desktop_name")
        if state["game"] is None:
            owned_path = output / "owned_process.json"
            if owned_path.is_file():
                try:
                    payload = json.loads(owned_path.read_text(encoding="utf-8"))
                    state["game"] = payload.get("owned_process")
                except Exception as exc:
                    state["observer_errors"].append("owned_process: %s: %s" % (type(exc).__name__, exc))
        resource_peaks.sample((state["game"] or {}).get("pid"))
        try:
            for line in state["console"].read_lines():
                if SEAM_MARKER in line:
                    state["seam_seen"] = True
                if state["seam_seen"]:
                    start = TYPE5_START.search(line)
                    if start and state["active_type5"] is None:
                        state["active_type5"] = start.group(1)
                        if state["game"] and not state["capture_start"]:
                            state["captures"].append(invoke_capture(
                                capture_tool, str(state["desktop_name"]), state["game"],
                                output, "m01_01_type5_start"))
                            state["capture_start"] = True
                active_id = state["active_type5"]
                if active_id and not state["capture_end"] and state["game"]:
                    if re.search(r"\[OTV\]\[InOut_Act\] END id=" + re.escape(active_id) + r" type=5(?:\s|$)", line):
                        state["captures"].append(invoke_capture(
                            capture_tool, str(state["desktop_name"]), state["game"],
                            output, "m01_01_type5_end"))
                        state["capture_end"] = True
        except Exception as exc:
            state["observer_errors"].append("observer: %s: %s" % (type(exc).__name__, exc))

    env = os.environ.copy()
    started = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    result = helper.run_private_observed(
        runner_command, cwd=root, env=env, timeout=args.timeout + 60.0,
        observer=observe, poll_interval=POLL_SECONDS,
    )
    receipt = {
        "schema": "thread1121-otv-private-run/1",
        "started_local": started,
        "ended_local": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "run_profile": str(profile_path),
        "run_profile_sha256": sha256_file(profile_path),
        "resource_peaks": resource_peaks.data,
        "wrapper_path": str(Path(__file__).resolve()),
        "wrapper_sha256": sha256_file(Path(__file__).resolve()),
        "candidate": str(candidate),
        "candidate_manifest_sha256": sha256_file(candidate / "candidate_manifest.json")
        if (candidate / "candidate_manifest.json").is_file() else None,
        "output": str(output),
        "runner_path": str(runner),
        "runner_sha256": sha256_file(runner),
        "canonical_tool_root": str(tool_root),
        "capture_tool_sha256": sha256_file(capture_tool),
        "private_helper_sha256": sha256_file(private_helper),
        "runner_args": runner_command[3:],
        "private_desktop_process": result,
        "private_desktop_name": result.get("desktop_name"),
        "runner_process_pid": result.get("pid"),
        "runner_process_creation_filetime": result.get("creation_time"),
        "game_owned_process": state["game"],
        "proof3_seam_observed": state["seam_seen"],
        "type5_observed_id": state["active_type5"],
        "window_captures": state["captures"],
        "observer_errors": state["observer_errors"],
        "runner_receipt": str(output / "run-receipt.json"),
        "runner_receipt_sha256": sha256_file(output / "run-receipt.json")
        if (output / "run-receipt.json").is_file() else None,
        "runner_diagnostics": runner_diagnostic_fields(output),
        "console_log": str(state["console"].path),
        "console_log_sha256": sha256_file(state["console"].path)
        if state["console"].path.is_file() else None,
        "no_global_input": True,
        "desktop_switched": False,
    }
    write_json(output / "private-desktop-runner.json", receipt)
    print(json.dumps({
        "status": "finished" if result.get("cleanup_ok") else "runner_cleanup_failed",
        "private_desktop_name": result.get("desktop_name"),
        "runner_pid": result.get("pid"),
        "game_pid": (state["game"] or {}).get("pid"),
        "runner_receipt": receipt["runner_receipt"],
        "private_receipt": str(output / "private-desktop-runner.json"),
    }, ensure_ascii=False))
    return 0 if result.get("cleanup_ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
