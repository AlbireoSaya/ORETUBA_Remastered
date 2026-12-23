import hashlib
import json
import os
import sys
from pathlib import Path

import psutil

root = Path(sys.argv[1]).resolve()
interface = root.parent
project = root.parents[2]
out = root / "test_evidence/storage-pagination-entry-r01"
sys.path.insert(0, str(project / "编程组/统一运行底座/tools/vendor"))
sys.path.insert(0, str(project / "编程组/工具"))
from dev_pipeline_v2 import heavy_slot
from r_private_desktop_process import run_private_observed

env = dict(os.environ)
for key, name in (("APPDATA", "Roaming"), ("LOCALAPPDATA", "Local"), ("TEMP", "Temp"), ("TMP", "Temp")):
    path = out / "private-capture" / name
    path.mkdir(parents=True, exist_ok=True)
    env[key] = str(path)

exe = interface / "Godot编辑器/Godot_v4.7.2-stable_win64.exe"
argv = [
    str(exe), "--path", str(root), "--windowed", "--resolution", "1280x960", "--audio-driver", "Dummy",
    "--script", "res://tests/storage_pagination_entry_smoke.gd", "--log-file", str(out / "private-capture.log"),
    "--", "--capture-storage", f"--system-test-id=page_capture_{os.getpid()}",
]
free = psutil.virtual_memory().available
memory = {"physical_before": free, "min_free": free, "rss_peak": 0}

def observe(runtime):
    memory["min_free"] = min(memory["min_free"], psutil.virtual_memory().available)
    try:
        rss = psutil.Process(runtime["pid"]).memory_info().rss
    except psutil.NoSuchProcess:
        return
    memory["rss_peak"] = max(memory["rss_peak"], rss)

with heavy_slot() as admitted:
    result = run_private_observed(argv, root, env, timeout=35, observer=observe, poll_interval=0.2) if admitted else {
        "terminal_status": "guard_busy", "returncode": 124
    }

png = out / "load-page-20.png"
receipt = {"process": result, "memory": memory}
if png.is_file():
    receipt["png_sha256"] = hashlib.sha256(png.read_bytes()).hexdigest()
with (out / "private-capture-receipt.json").open("x", encoding="utf8") as stream:
    json.dump(receipt, stream, indent=2)
print(result["terminal_status"], result["returncode"], receipt.get("png_sha256", ""))
sys.exit(0 if result["returncode"] == 0 and png.is_file() else 1)

