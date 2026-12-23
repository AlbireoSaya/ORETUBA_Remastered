"""Keep the active batch handoff current while receipts are arriving. Stops after an idle period."""
import time
from pathlib import Path
import subprocess
import sys
base=Path(__file__).resolve().parent
lanes=("背景","事件甲","事件乙","立绘","切入")
paths=[base/lane/name for lane in lanes for name in ("receipts.jsonl","failures.jsonl")]
paths.append(base/"裁剪/成品回执.jsonl")

def stamp(p):
    try:
        s=p.stat()
        return s.st_size,s.st_mtime_ns
    except FileNotFoundError:
        return None

last=None
changed=time.monotonic()
while time.monotonic()-changed<3600:
    current=tuple(stamp(p) for p in paths)
    if current!=last:
        result=subprocess.run([sys.executable,"-B","-X","utf8",str(base/"汇总.py")],capture_output=True)
        if result.returncode:
            (base/"汇总异常.txt").write_bytes(result.stderr[-5000:])
        else:
            last=current
            changed=time.monotonic()
    time.sleep(30)
