"""Exercise the production preferences scene and detached Player owners in isolation."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / "Galgame.md").is_file())
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / "release"))
from pck40 import parse, encode

WORK = ROOT / "临时/Wingless-Settings-20261220/impl"
GODOT = ROOT / "工具/Godot便携/4.7.2-stable/Godot_v4.7.2-stable_win64_console.exe"
PACK = Path(sys.argv[1]).resolve() if len(sys.argv)>1 else ROOT / "成品/我们没有翅膀 重制版/Wingless.pck"
data = PACK.read_bytes()
base = parse(data)
assert len(base) == 655
project = HERE.parent / "project"
delta = {p.relative_to(project).as_posix(): p.read_bytes() for p in project.rglob("*.gd")}
assert set(delta) == {"formal/ui/player_ui.gd","formal/player.gd","formal/smoke_driver.gd","system/settings.gd","system/hub.gd"}
for key, chunk in {**base, **delta}.items():
    if key.endswith(".gd"):
        assert all(token not in chunk.decode("utf8") for token in (
            "剧情与窗口","Preferences/Advanced","Card/CreditsPresentation","NPSettings",
            "_reference_effect_skip_toggle","_continue_voice_setting","_style_advanced")), key
WORK.mkdir(parents=True, exist_ok=True)
run = WORK / ("settings-" + uuid.uuid4().hex[:12])
run.mkdir()
sources = [PACK]
if hashlib.sha256(data).hexdigest()=="7492da1cce59e504a4e4fa16b60c4f0aec98f749b0186db62a5cb421306841e5":
    sources.append(run / "delta.pck")
    sources[-1].write_bytes(encode(data[:112],delta))
else:
    assert all(base[k]==v for k,v in delta.items()), "Pass either the original baseline or a matching merged pack."
(run/"project.godot").write_text('config_version=5\n[application]\nconfig/name="WinglessSettingsProbe"\n',encoding="utf8")
(run/"settings_probe.gd").write_bytes((HERE/"settings_probe.gd").read_bytes())
env = {**os.environ, **dict.fromkeys(("APPDATA","LOCALAPPDATA","TMP","TEMP"),str(run))}
args = [GODOT, "--headless", "--path", run, "--log-file", run/"probe.log",
        "--quit-after", "100", "--script", "res://settings_probe.gd", "--", *sources]
result = subprocess.run(args,env=env,cwd=run,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                        encoding="utf8",timeout=90,creationflags=subprocess.CREATE_NO_WINDOW)
print(run, result.stdout)
assert "ERROR:" not in result.stdout and "WARNING:" not in result.stdout
report = json.loads(next(line for line in result.stdout.splitlines() if line.startswith("{")))
assert report["checks"] == 251 and not report["failures"] and result.returncode == 0
report.update(pack=hashlib.sha256(data).hexdigest(),changes={k:hashlib.sha256(v).hexdigest() for k,v in delta.items()})
(run/"report.json").write_text(json.dumps(report,indent=2),encoding="utf8")

