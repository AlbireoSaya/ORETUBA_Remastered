"""Check normal startup, both explicit import modes, and a populated RC02 destination.
All source and target player profiles are generated under B2/release. No real user state.
"""
from b2_build import OUTPUT,RC01,NEW,PROFILE,PROFILE2,HERE,job_for,read,require,digest,save,heavy
from common import W
from pathlib import Path
from light import reuse,isolated
from b2_windows import inventory,seed_host
import shutil,subprocess,sys,tempfile

def main():
    job=job_for(sys.argv[1])
    game=NEW if (job/"installed.json").exists() else job/"test-host"
    require(read(job/"verified.json")["sha256"]==digest(game/"Wingless.pck"),"Wrong PCK")
    out=Path(tempfile.mkdtemp(prefix="migration-test-",dir=job))
    env=isolated(out)
    old=out/"roaming"/PROFILE
    new=out/"roaming"/PROFILE2
    old.parent.mkdir()
    (old.parent/"BENCH").touch()
    template=(W/"perf/migration.gd").read_text("utf-8")
    src=template.replace('"Formal-Windows-Player" if mode == "seed" else "Candidate-20261212"',
            '"Candidate-20261212" if mode == "seed" else "Candidate-20261212-RC02"')
    require(template!=src,"Unexpected migration template")
    # An explicit search with no eligible source may create a staging root.
    # Reject a successful receipt or personal progress in that case.
    src=src.replace('elif mode == "read":', 'elif mode == "empty":\n\t\tif DirAccess.dir_exists_absolute("user://formal-saves") or FileAccess.file_exists("user://.personal-import-v1/done"):\n\t\t\terrors.append("unexpected import")\n\telif mode == "read":')
    with (out/"executed.gd").open("x",encoding="utf-8",newline="\n") as f:
        f.write(src)
    reports={}
    def launch(case,host,mode,*args):
        cmd=[str(host/"Wingless.exe"),"--headless","--audio-driver","Dummy","--log-file",str(out/(case+".log")),"--quit-after","180","--",*args]
        result=subprocess.run(cmd,cwd=host,env=dict(env,PERF_MODE=mode),creationflags=subprocess.CREATE_NO_WINDOW,timeout=40,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        log=(out/(case+".log")).read_text("utf-8",errors="replace")
        require(result.returncode==0 and "ERROR:" not in log and '"keys":138' in log and '"errors":[]' in log,f"{case} failed: "+log[-600:])
        reports[case]=digest(out/(case+".log"))
    def host_for(source,host):
        host.mkdir()
        for p in [source/"Wingless.exe",source/"Wingless.pck",*source.glob("*.dll")]:
            reuse(p,host/p.name)
        (host/"override.cfg").write_text('[application]\nrun/main_scene="res://test.tscn"\n',encoding="utf-8")
        (host/"test.tscn").write_text('[gd_scene load_steps=2 format=3]\n[ext_resource type="Script" path="res://migration.gd" id="1"]\n[node name="Test" type="Node"]\nscript = ExtResource("1")\n',encoding="utf-8")
        shutil.copyfile(out/"executed.gd",host/"migration.gd")
    def state(path):
        return {k:h for k,h in inventory(path).items() if k.endswith((".cfg",".save"))}
    with heavy(), tempfile.TemporaryDirectory(dir=out) as scratch:
        old_host=Path(scratch)/"seed"
        new_host=Path(scratch)/"read"
        host_for(seed_host(),old_host)
        host_for(game,new_host)
        launch("seed",old_host,"seed")
        for name,mark in (("slot-119",'"removed": 1'),("slot-120",'"revision": 1, "protected": true')):
            (old/"formal-saves"/(name+".marks.cfg")).write_text('[slot]\nmarks={'+mark+'}\n',encoding="utf8")
        before=state(old)
        require(len(before)==141,"Incomplete fixture")
        launch("normal",new_host,"default")
        launch("ambiguous",new_host,"default","--import-personal-progress","--import-rc01-progress")
        launch("legacy_only",new_host,"empty","--import-personal-progress")
        require(not state(new),"Unexpected import")
        launch("explicit",new_host,"read","--import-rc01-progress")
        require(state(new)==before==state(old),"Migration drift")
        (new/"settings.cfg").write_text("[formal_ui]\nbrightness=0.77\n",encoding="utf-8")
        user=state(new)
        launch("populated",new_host,"read","--import-rc01-progress")
        require(user==state(new) and state(old)==before,"Existing progress changed")
    save(out/"accepted.json",{"seed":digest(RC01/"Wingless.pck"),"candidate":digest(game/"Wingless.pck"),"cases":reports,"script":digest(out/"executed.gd"),"source":before,"after":user})
    print("Migration verified",len(before),"files",len(reports),"cases",digest(out/"accepted.json"))

if __name__=="__main__":
    main()


