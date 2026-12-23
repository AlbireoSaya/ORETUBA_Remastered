"""Partial compatibility check using only newly generated, disposable saves."""
import hashlib,json,os,shutil,subprocess,sys,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"release"))
from light import LIVE,T,isolated,reuse,require,save,digest
game=Path(sys.argv[1]).resolve()
out=Path(tempfile.mkdtemp(prefix="migration-",dir=T/"perf"))
print(out,flush=True)
env=isolated(out)
base=Path(env["APPDATA"])/"Wingless"
base.mkdir()
(base/"BENCH").touch()
old=base/"Formal-Windows-Player"
new=base/"Candidate-20261212"
def boot(label,mode,import_old=False):
    src=LIVE if mode=="seed" else game
    host=out/("original" if mode=="seed" else "candidate")
    if not host.exists():
        host.mkdir()
        for p in [src/"Wingless.exe",src/"Wingless.pck",*src.glob("*.dll")]:reuse(p,host/p.name)
        (host/"override.cfg").write_text('[application]\nrun/main_scene="res://test.tscn"\n',encoding="utf8")
        (host/"test.tscn").write_text('[gd_scene load_steps=2 format=3]\n[ext_resource type="Script" path="res://migration.gd" id="1"]\n[node name="Test" type="Node"]\nscript = ExtResource("1")\n',encoding="utf8")
        shutil.copyfile(HERE/"migration.gd",host/"migration.gd")
        if mode!="seed" and "--source-overlay" in sys.argv:
            from migrate_cases import source_overlay
            source_overlay(host)
    cmd=[str(host/"Wingless.exe"),"--headless","--audio-driver","Dummy","--log-file",str(out/(label+".log")),"--quit-after","120","--"]
    if import_old:cmd.append("--import-personal-progress")
    proc=subprocess.run(cmd,cwd=host,env=dict(env,PERF_MODE=mode),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,timeout=45)
    (out/(label+".txt")).write_bytes(proc.stdout)
    result=(out/(label+".log")).read_text(encoding="utf8",errors="replace")
    print(label,result[-450:],flush=True)
    require(not proc.returncode and "ERROR:" not in result and '"errors":[]' in result and '"keys":138' in result,"Migration probe failed")
def snapshot(folder):
    return {p.relative_to(folder).as_posix():digest(p) for p in folder.rglob("*") if p.is_file() and p.suffix in (".cfg",".save")}
boot("seed","seed")
for name,mark in (("slot-119",'"removed": 1'),("slot-120",'"revision": 1, "protected": true')):
    (old/"formal-saves"/(name+".marks.cfg")).write_text('[slot]\nmarks={'+mark+'}\n',encoding="utf8")
before=snapshot(old)
require(len(before)==141,"Incomplete fixture")
boot("passive","default")
require(not snapshot(new),"Default import")
boot("explicit","read",True)
after=snapshot(new)
require(before==after,"Published files differ")
boot("repeat","read",True)
require(before==snapshot(old) and after==snapshot(new),"Source or populated candidate mutated")
save(out/"accepted.json",{"old":digest(LIVE/"Wingless.pck"),"candidate":digest(game/"Wingless.pck"),
    "overlay": "--source-overlay" in sys.argv,
    "scripts":{n:digest(HERE/n) for n in ("migration.py","migration.gd","migrate_cases.py")},"sources":before,"published":after})
print("OK: 120 manual + 12 quick + 6 auto, marks and preferences, no writes to legacy")
