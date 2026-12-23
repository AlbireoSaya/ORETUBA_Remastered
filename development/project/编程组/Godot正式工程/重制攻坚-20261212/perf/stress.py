"""Headless startup race harness. No real user directory or visible window."""
import os,sys,tempfile,shutil,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"release"))
from light import T,isolated,reuse,require,save,digest

game=Path(sys.argv[1]).resolve()
out=Path(tempfile.mkdtemp(prefix="stress-",dir=T/"perf"))
print(out,flush=True)
host=out/"host"
host.mkdir()
for p in [game/"Wingless.exe",game/"Wingless.pck",*game.glob("*.dll")]:reuse(p,host/p.name)
(host/"override.cfg").write_text('[autoload]\nWinglessStress="*res://stress.gd"\n',encoding="utf8")
stress=(HERE/"stress.gd").read_text(encoding="utf8")
overlay="--startup-overlay" in sys.argv[2:]
if overlay:
    sys.argv.remove("--startup-overlay")
    scene=game.parent/"project/formal/title_startup.tscn"
    text=scene.read_text(encoding="utf8").replace("res://formal/title_startup.gd","res://tested-startup.gd")
    (host/"test.tscn").write_text(text,encoding="utf8")
    shutil.copyfile(HERE/"project/formal/title_startup.gd",host/"tested-startup.gd")
    stress=stress.replace("res://formal/title_startup.tscn","res://test.tscn")
(host/"stress.gd").write_text(stress,encoding="utf8",newline="\n")
report={"pck":digest(game/"Wingless.pck"),"scripts":{n:digest(HERE/n) for n in ("stress.py","stress.gd","admission.gd")},"cases":{}}
if overlay:report["startup_overlay"]=digest(host/"tested-startup.gd")
for mode in sys.argv[2:] or ("close","play","load","quit","routes","admission"):
    require(mode in {"notification","normal-frame","same-frame-quit","close","play","load","quit","routes","admission"},"Unexpected case")
    if mode=="admission":
        (host/"override.cfg").write_text('[application]\nrun/main_scene="res://check.tscn"\n',encoding="utf8")
        (host/"check.tscn").write_text('[gd_scene load_steps=2 format=3]\n[ext_resource type="Script" path="res://admission.gd" id="1"]\n[node name="Test" type="Node"]\nscript = ExtResource("1")\n',encoding="utf8")
        shutil.copyfile(HERE/"admission.gd",host/"admission.gd")
    else:
        start='[application]\nrun/main_scene="res://test.tscn"\n' if overlay else ''
        (host/"override.cfg").write_text(start+'[autoload]\nWinglessStress="*res://stress.gd"\n',encoding="utf8")
    log=out/(mode+".log")
    cmd=[str(host/"Wingless.exe"),"--headless","--audio-driver","Dummy","--verbose",
        "--quit-after","4500","--log-file",str(log),"--","--formal-data-root="+str(game/"formal_data"),
        "--np-r10-media-root="+str(game/"np-media")]
    if mode=="normal-frame":cmd[1:1]=["--max-fps","30"]
    proc=subprocess.run(cmd,cwd=host,env=dict(isolated(out/mode),PERF_SCENARIO=mode,PERF_GUARD=str(host/"stress.gd")),stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,timeout=45,creationflags=subprocess.CREATE_NO_WINDOW)
    (out/(mode+"-console.log")).write_bytes(proc.stdout)
    result=log.read_text("utf8",errors="replace")+"\n"+proc.stdout.decode("utf8",errors="replace")
    summary=[line for line in result.splitlines() if any(k in line for k in ("STRESS ","Opened ","ERROR:","WARNING:","Leaked instance"))]
    print([s for s in summary if "Leaked instance" not in s][:6],flush=True)
    require(not proc.returncode and "ERROR:" not in result and '"errors":[]' in result and "STRESS " in result,"Probe failed")
    report["cases"][mode]=summary
save(out/"accepted.json",report)
