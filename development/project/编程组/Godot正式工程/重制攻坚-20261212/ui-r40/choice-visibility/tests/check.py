"""Run with python -B check.py [path/to/parasol02/Wingless.pck] using Godot's dummy driver."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "Galgame.md").is_file())
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "release"))
from pck40 import parse

KEY = "dialogue/dialogue_controls.gd"
WORK = ROOT / "临时/Wingless-Choice-20261220/impl"
GODOT = ROOT / "工具/Godot便携/4.7.2-stable/Godot_v4.7.2-stable_win64_console.exe"
PACK = Path(sys.argv[1]).resolve() if len(sys.argv)>1 else ROOT / "成品/我们没有翅膀 重制版/Wingless.pck"
data = PACK.read_bytes()
assert hashlib.sha256(data).hexdigest()=="d00e84b15aaef9853e543d1be7e42574fdeec38aace1434e2ab8d50091175bd8"
WORK.mkdir(parents=True, exist_ok=True)
(WORK/"project.godot").write_text('config_version=5\n[application]\nconfig/name="WinglessChoiceVisibilityProbe"\n',encoding="utf8")
(WORK/"visibility.gd").write_bytes((HERE/"visibility.gd").read_bytes())
env = {**os.environ, **dict.fromkeys(("APPDATA","LOCALAPPDATA","TMP","TEMP"),str(WORK))}
for label, code in [("baseline",parse(data)[KEY]),("candidate",(HERE.parent/"project"/KEY).read_bytes())]:
    (WORK/(label+".gd")).write_bytes(code)
    args = [GODOT, "--headless", "--path", WORK, "--log-file", WORK/(label+".log"),
            "--quit-after", "50", "--script", "res://visibility.gd", "--", PACK, f"res://{label}.gd"]
    result = subprocess.run(args,env=env,cwd=WORK,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                            encoding="utf8",timeout=30,creationflags=subprocess.CREATE_NO_WINDOW)
    print(label,hashlib.sha256(code).hexdigest(),result.stdout)
    assert "ERROR:" not in result.stdout and "WARNING:" not in result.stdout
    report = json.loads(next(line for line in result.stdout.splitlines() if line.startswith("{")))
    assert report["checks"]==37
    if label=="baseline":
        assert result.returncode==1 and "action hold after dialogue closes/PreviousChoice" in report["failed"]
        assert "hover over hidden actions/NextChoice" in report["failed"]
    else:
        assert result.returncode==0 and not report["failed"]
