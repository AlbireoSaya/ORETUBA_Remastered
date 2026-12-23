import hashlib
import json
import os
import sys
from pathlib import Path

import psutil

root = Path(sys.argv[1])
work = Path(sys.argv[2])
ui = Path(sys.argv[3])
out = root / "test_evidence/storage-pagination-r01"
sys.path.insert(0, str(work / "编程组/统一运行底座/tools/vendor"))
sys.path.insert(0, str(work / "编程组/工具"))
from dev_pipeline_v2 import heavy_slot
from r_private_desktop_process import run_private_observed

env = dict(os.environ)
for name, folder in (("APPDATA", "Roaming"), ("LOCALAPPDATA", "Local"), ("TEMP", "Temp"), ("TMP", "Temp")):
    path = out / "private-capture" / folder
    path.mkdir(parents=True, exist_ok=True)
    env[name] = str(path)
exe = ui / "Godot编辑器/Godot_v4.7.2-stable_win64.exe"
argv = [str(exe), "--path", str(root), "--windowed", "--resolution", "1280x960", "--audio-driver", "Dummy",
        "--script", "res://tests/storage_smoke.gd", "--log-file", str(out / "render.log"), "--", "--capture"]
free = psutil.virtual_memory().available
memory = {"physical_before": free, "min_free": free, "rss_peak": 0}

def observe(runtime):
    memory["min_free"] = min(memory["min_free"], psutil.virtual_memory().available)
    try:
        memory["rss_peak"] = max(memory["rss_peak"], psutil.Process(runtime["pid"]).memory_info().rss)
    except psutil.NoSuchProcess:
        pass

with heavy_slot() as admitted:
    result = run_private_observed(argv, root, env, timeout=30, observer=observe, poll_interval=.2) if admitted else {
        "terminal_status": "guard_busy", "returncode": 124
    }

images = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in out.glob("*-page-02.png")}
with (out / "private-capture-receipt.json").open("x", encoding="utf8") as stream:
    json.dump({"process": result, "memory": memory, "images": images}, stream, indent=2)
print(json.dumps({"status": result["terminal_status"], "code": result["returncode"], "images": images, "memory": memory}, indent=2))
sys.exit(0 if result["returncode"] == 0 and len(images) == 2 else 1)
