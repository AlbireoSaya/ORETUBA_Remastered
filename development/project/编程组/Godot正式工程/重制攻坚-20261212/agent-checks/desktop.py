"""Private Win32 child for this work's offline checks. No default desktop fallback."""
from __future__ import annotations

import ctypes
import json
import os
import runpy
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = HERE.parents[2]
ROOT = TOOLS.parents[2]
RUNS = ROOT / "临时/翼重制文本消融-20261216/checks"
HOST = HERE.parent / "capture-20261213/take/runtime_host.py"


def private() -> str:
    user = ctypes.windll.user32
    kernel = ctypes.windll.kernel32
    user.GetThreadDesktop.restype = ctypes.c_void_p
    desktop = user.GetThreadDesktop(kernel.GetCurrentThreadId())
    name = ctypes.create_unicode_buffer(256)
    if not user.GetUserObjectInformationW(ctypes.c_void_p(desktop), 2, name, ctypes.sizeof(name), None):
        raise OSError("Cannot identify worker desktop")
    if not name.value.startswith("d77_private_"):
        raise RuntimeError("Refusing to inspect files outside the private desktop")
    kernel.SetPriorityClass(kernel.GetCurrentProcess(), 0x4000)
    return name.value


def launch(script: Path, arguments: list[str]) -> int:
    if not __debug__ or os.name != "nt":
        raise SystemExit("Requires Windows and Python without -O")
    engine = runpy.run_path(str(TOOLS / "工具/r_private_desktop_process.py"))
    guard = runpy.run_path(str(HOST))["workspace_path"]
    if not (ROOT / ".codex/agents/run-editor-easy.py").exists():
        def bridge(workspace):
            if workspace != ROOT:
                raise RuntimeError("Wrong workspace")
            return guard
        engine["_load_base"]().bridge_workspace_path = bridge
    folder = guard(RUNS / uuid.uuid4().hex)
    folder.mkdir(parents=True)
    env = {"PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
    for key, leaf in (("APPDATA", "roaming"), ("LOCALAPPDATA", "local"), ("TEMP", "temp"),
                      ("TMP", "temp"), ("USERPROFILE", "home")):
        (folder / leaf).mkdir(exist_ok=True)
        env[key] = str(folder / leaf)
    command = [sys.executable, "-B", "-E", "-X", "utf8", str(script), str(folder), *arguments]
    receipt = engine["run_private_observed"](command, ROOT, env, observer=None, timeout=900)
    with (folder / "desktop.json").open("x", encoding="utf8") as f:
        json.dump(receipt, f, indent=2)
    print(folder.relative_to(ROOT))
    report = folder / "report.json"
    if (not receipt["desktop_owned"] or not receipt["desktop_closed"] or not receipt["cleanup_ok"]
            or receipt["desktop_mode"] != "private" or receipt["observer_errors"]
            or receipt["timed_out"] or receipt["launch_error"] or not report.is_file()):
        print("Worker failed; see desktop.json", file=sys.stderr)
        return 2
    result = json.loads(report.read_bytes())
    if result["desktop"] != receipt["desktop_name"]:
        raise RuntimeError("Desktop receipt mismatch")
    print(json.dumps(result.get("summary"), ensure_ascii=False))
    for item in result.get("problems", [])[:10]:
        print(json.dumps(item, ensure_ascii=False))
    return int(receipt["returncode"])
