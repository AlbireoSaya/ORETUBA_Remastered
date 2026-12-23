
from __future__ import annotations

import argparse
from hashlib import file_digest
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import psutil


HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parents[5]
TOOL_ROOT = WORKSPACE / "工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组"
OLD = WORKSPACE / "临时/六源高清素材统一/九页正式流程图接线-r01"
ENGINE = HERE.parents[1] / "Godot编辑器/Godot_v4.7.2-stable_win64.exe"


def digest(path: Path) -> str:
    with path.open("rb") as handle:
        return file_digest(handle, "sha256").hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the pinned visual mirror on an isolated private desktop.")
    parser.add_argument("mirror", type=Path)
    parser.add_argument("case", choices=("prelude-0", "prelude-matrix", "legacy-ota", "legacy-np"))
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--fullscreen", action="store_true")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--probe", type=Path, default=HERE / "qa_candidate_player.gd")
    args = parser.parse_args()
    if args.fullscreen and args.headless:
        parser.error("Actual fullscreen requires a window on the private desktop")
    mirror = args.mirror.resolve(strict=True)
    out = args.run_dir.resolve()
    if HERE not in out.parents or not mirror.is_relative_to(HERE.parent / "runtime"):
        raise ValueError("The run must use the prepared local mirror and a fresh QA evidence directory")
    staged = json.loads((mirror.parent / "prepared.json").read_text(encoding="utf-8-sig"))
    assert Path(staged["project"]).resolve() == mirror
    for relative, expected in staged["pins"]["visual_files"].items():
        assert digest(mirror / relative) == expected, relative
    probe = args.probe.resolve(strict=True)
    if HERE not in probe.parents:
        raise ValueError("The probe must come from the local QA directory")
    reference = Path(staged["reference_package"]).resolve(strict=True)
    out.mkdir(parents=True)
    env = {key: os.environ[key] for key in (
        "SystemRoot", "WINDIR", "COMSPEC", "PATH", "PATHEXT", "ProgramFiles", "USERPROFILE"
    ) if key in os.environ}
    for key, subdir in (("APPDATA", "roaming"), ("LOCALAPPDATA", "local"),
                        ("TEMP", "temp"), ("TMP", "temp")):
        target = out / subdir
        target.mkdir(exist_ok=True)
        env[key] = str(target)
    env["SYS_UI_REVIEW_APPDATA"] = env["APPDATA"]
    flags = ["--flow-case=" + args.case, "--flow-mouse=cross-frame"]
    if args.case.startswith("legacy-"):
        manifest = json.loads((OLD / "static-receipt-r01.json").read_text(encoding="utf-8"))
        old = manifest["old_slot_references"][args.case]
        archive = WORKSPACE / old["path"]
        assert digest(archive) == old["sha256"]
        destination = Path(env["APPDATA"]) / "Wingless/Formal-r07/formal-saves/slot-01.a.save"
        destination.parent.mkdir(parents=True)
        shutil.copyfile(archive, destination)
        flags.append("--flow-step=" + ("line-11" if args.case == "legacy-ota" else "line-3"))
    if args.fullscreen:
        flags.append("--flow-fullscreen=yes")
    flags.extend([
        "--formal-data-root=" + (reference / "formal_data").as_posix(),
        "--np-r10-media-root=" + (reference / "np-media").as_posix(),
        "--prelude-candidate-root=" + (reference / "prelude-source").as_posix(),
        "--flow-result=" + (out / "flow.json").as_posix(),
    ])
    argv = [
        str(ENGINE), "--path", str(mirror), "--script", str(probe), "--windowed", "--resolution", "1280x960",
        "--rendering-method", "gl_compatibility", "--audio-driver", "Dummy", "--max-fps", "100",
        "--log-file", str(out / "engine.log"), "--", *flags,
    ]
    sys.path.insert(0, str(TOOL_ROOT / "统一运行底座/tools/vendor"))
    sys.path.insert(0, str(TOOL_ROOT / "工具"))
    from dev_pipeline_v2 import heavy_slot
    from r_private_desktop_process import run_private_observed

    memory = {"physical_before": 0, "physical_min": 0, "process_rss_peak": 0, "guard_stop": None}

    def observe(owned: dict) -> None:
        avail = psutil.virtual_memory().available
        memory["physical_min"] = min(avail, memory["physical_min"])
        try:
            process = psutil.Process(owned["pid"])
            rss = process.memory_info().rss
            if not args.headless and avail < 1.35 * (1 << 30) and Path(process.exe()) == ENGINE.resolve():
                memory["guard_stop"] = "physical_memory_floor"
                process.terminate()
        except psutil.NoSuchProcess:
            return
        memory["process_rss_peak"] = max(memory["process_rss_peak"], rss)

    with heavy_slot() as held:
        free = psutil.virtual_memory().available
        if not held or (not args.headless and free < (3 << 30)):
            print(json.dumps({"guard_allowed": held, "free_mib": free // (1 << 20), "launched": False}))
            return 124
        memory["physical_before"] = memory["physical_min"] = free
        timeout = 235 if args.case == "prelude-matrix" else 140
        if args.headless:
            argv.insert(1, "--headless")
            with (out / "console.log").open("wb") as output:
                process = subprocess.Popen(argv, cwd=mirror, env=env, stdout=output, stderr=subprocess.STDOUT,
                                           creationflags=subprocess.CREATE_NO_WINDOW)
                deadline = time.monotonic() + timeout
                stop_reason = None
                while process.poll() is None:
                    observe({"pid": process.pid})
                    if memory["physical_min"] < 1.35 * (1 << 30):
                        stop_reason = "physical_memory_floor"
                    elif time.monotonic() >= deadline:
                        stop_reason = "timeout"
                    if stop_reason:
                        process.terminate()
                        break
                    time.sleep(0.25)
                returncode = process.wait(timeout=10)
                run = {"mode": "headless", "returncode": returncode, "terminal_status": stop_reason or "exited"}
        else:
            run = run_private_observed(argv, mirror, env, timeout=timeout, observer=observe, poll_interval=0.25)
    observation = out / "flow.json"
    result = json.loads(observation.read_text(encoding="utf-8")) if observation.exists() else {}
    receipt = {
        "mirror": staged["version"],
        "argv": argv,
        "probe_sha": digest(probe),
        "case": args.case,
        "memory": memory,
        "process": run,
        "result_sha": digest(observation) if result else None,
        "observation": result,
    }
    (out / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"mirror": staged["version"], "state": run.get("terminal_status"),
                      "code": run.get("returncode"), "failure": result.get("failure"),
                      "receipt": str(out / "receipt.json")}, ensure_ascii=False))
    return 0 if run.get("returncode") == 0 and result and result.get("failure") == "" else 2


if __name__ == "__main__":
    raise SystemExit(main())
