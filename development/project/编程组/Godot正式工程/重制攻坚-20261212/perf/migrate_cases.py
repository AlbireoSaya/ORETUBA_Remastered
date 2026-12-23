"""Exercise candidate import under a private temporary roaming directory."""
import json,os,re,sys,tempfile,subprocess,shutil,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"release"))
from light import LIVE,T,isolated,reuse,require,save,digest
STORE=HERE.parent/"system/project/formal/player_storage.gd"
IMPORTER=HERE/"project/formal/personal_progress_import.gd"
def source_overlay(host):
    # Test only: use precisely the current r03 Storage and importer
    # against a frozen release template. Modify only script routing.
    storage="res://formal/player_storage.gd"
    filename="res://test_storage.gd"
    shutil.copyfile(STORE,host/"test_storage.gd")
    (host/"test_import.gd").write_text(IMPORTER.read_text(encoding="utf8").replace(storage,filename),encoding="utf8",newline="\n")
    for probe in ("migration.gd","read.gd"):
        p=host/probe
        if p.is_file():p.write_text(p.read_text(encoding="utf8").replace(storage,filename),encoding="utf8",newline="\n")
    with (host/"override.cfg").open("a",encoding="utf8") as f:
        f.write('[autoload]\nPersonalProgressImport="*res://test_import.gd"\n')

def run_suite():
    game=Path(sys.argv[1]).resolve()
    overlay="--source-overlay" in sys.argv
    out=Path(tempfile.mkdtemp(prefix="imports-r03-",dir=T/"perf"))
    print(out,flush=True)
    report={"candidate":digest(game/"Wingless.pck"),"baseline":digest(LIVE/"Wingless.pck"),
        "overlays":{"storage":digest(STORE),"import":digest(IMPORTER)} if overlay else {},
        "tests":{n:digest(HERE/n) for n in ("migrate_cases.py","read.gd")},"cases":{}}
    def host(origin,source,label):
        folder=out/label
        folder.mkdir()
        for src in [origin/"Wingless.exe",origin/"Wingless.pck",*origin.glob("*.dll")]:reuse(src,folder/src.name)
        (folder/"override.cfg").write_text('[application]\nrun/main_scene="res://read.tscn"\n',encoding="utf8")
        shutil.copyfile(HERE/"read.gd",folder/"read.gd")
        (folder/"read.tscn").write_text('[gd_scene load_steps=2 format=3]\n[ext_resource type="Script" path="res://read.gd" id="1"]\n[node name="Test" type="Node"]\nscript = ExtResource("1")\n',encoding="utf8")
        if not source and overlay:source_overlay(folder)
        return folder
    old=host(LIVE,True,"old")
    new=host(game,False,"new")
    def bootstrap(tag):
        env=isolated(out/tag)
        base=Path(env["APPDATA"])/"Wingless"
        base.mkdir()
        (base/"BENCH").touch()
        return base,env
    def execute(label,app,env,opt=False,hook=None):
        log=out/(label+".log")
        cmd=[str(app/"Wingless.exe"),"--headless","--audio-driver","Dummy","--log-file",str(log),"--quit-after","70","--"]
        if opt:cmd.append("--import-personal-progress")
        with (out/(label+"-console.log")).open("wb") as f:
            proc=subprocess.Popen(cmd,cwd=app,env=env,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                if hook:hook(proc)
                proc.wait(35)
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
        text=log.read_text(encoding="utf8",errors="replace")
        require("SCRIPT ERROR:" not in text,label+" script error")
        got=[line for line in text.splitlines() if line.startswith("IMPORT-CHECK ")]
        return {"code":proc.returncode,"read":json.loads(got[-1][13:]) if got else {},
            "messages":[s for s in text.splitlines() if "WARNING:" in s or "已承接" in s]}
    base,env=bootstrap("fixture")
    src=base/"Formal-Windows-Player"
    r=execute("seed",old,env)
    require(r["code"]==0 and r["read"]["slot-01"]==2,"Old fixture")
    fixture=src/"formal-saves"
    a,b,other=[(fixture/f).read_bytes() for f in ("slot-01.a.save","slot-01.b.save","slot-02.a.save")]
    corrupt=lambda v:v[:-1]+bytes([v[-1]^1])
    def snapshot(folder):
        return {p.relative_to(folder).as_posix():digest(p) for p in folder.rglob("*") if p.is_file()}
    def check(label,expect="",marks=None,copies=None,domain=None,candidate=None,archive=False,try_again=False,
              busy=False,mutate=None,confirmed=None,settings=False,no_opt=False):
        base,env=bootstrap(label)
        target=base/"Candidate-20261212"
        current=base/"Formal-Windows-Player"
        slots=current/"formal-saves"
        slots.mkdir(parents=True)
        for leaf,data in (copies if copies is not None else {"slot-01.a.save":a,"slot-01.b.save":b}).items():
            (slots/leaf).write_bytes(data)
        marker=slots/"slot-01.marks.cfg"
        if marks is not None:marker.write_text('[slot]\nmarks={'+marks+'}\n',encoding="utf8")
        if archive:
            originals=slots/"before-row-history-v4/slot-01"
            originals.mkdir(parents=True)
            (originals/"slot-01.a.save").write_bytes(a)
            shutil.copyfile(src/"complete.fixture",originals/"complete")
        if domain:
            second=base/"Formal-r07/formal-saves"
            second.mkdir(parents=True)
            record=second/"slot-02.a.save"
            record.write_bytes(other)
            stamp=int(time.time())-80 if domain=="older" else int((slots/"slot-01.a.save").stat().st_mtime)
            os.utime(record,(stamp,stamp))
        final=target/"formal-saves"
        marker_root=target/".personal-import-v1"
        done=marker_root/"done"
        if candidate:
            final.mkdir(parents=True)
            (final/"slot-02.a.save").write_bytes(other)
        if settings:
            target.mkdir(exist_ok=True)
            (target/"settings.cfg").write_text("[local]\nkeep=1\n",encoding="utf8")
            (current/"settings.cfg").write_text("[other]\nkeep=0\n",encoding="utf8")
        if busy:(slots/".write-lock").mkdir()
        if mutate:
            for i in range(2,121):(slots/f"slot-{i:02d}.a.save").write_bytes(other)
            (slots/"slot-120.marks.cfg").write_text('[slot]\nmarks={"revision":1,"protected":true}\n',encoding="utf8")
        before=snapshot(current)
        def race(proc):
            start=time.monotonic()
            while time.monotonic()-start<20 and proc.poll() is None:
                if marker_root.is_dir() and any(marker_root.glob("stage-*/slot-120.marks.cfg")):
                    if mutate=="lock":(slots/".write-lock").mkdir()
                    else:
                        temp=slots/"pending.tmp"
                        temp.write_text('[slot]\nmarks={'+mutate+'}\n',encoding="utf8")
                        temp.replace(marker)
                        before[marker.relative_to(current).as_posix()]=digest(marker)
                    return
                time.sleep(.001)
            raise RuntimeError("race condition did not occur")
        result=execute(label,new,env,not no_opt,race if mutate else None)
        result["origin"]=done.read_text(encoding="utf8").strip() if done.is_file() else None
        result["unchanged"]=before==snapshot(current)
        report["cases"][label]=result
        print(label,result["code"],result["origin"],flush=True)
        require(result["unchanged"],"legacy write")
        require(not list(marker_root.glob("stage-*")),label+" partial staging")
        if settings:require((target/"settings.cfg").read_text(encoding="utf8")=="[local]\nkeep=1\n","Settings overwritten")
        if expect:
            require(result["origin"]=="Formal-Windows-Player" and result["code"]==0,label)
            view=result["read"]["slot-01"]
            require(view["read"]==expect.replace("removed",""),label+" selected revision")
            if confirmed:require(confirmed(view),label+" marker state")
            require(all((final/f).is_file() and digest(final/f)==digest(slots/f) for f in snapshot(slots)),label+" family changed")
        else:
            require(not done.exists() and not any("已承接" in m for m in result["messages"]),label+" false receipt")
            if candidate:
                require(snapshot(final)=={"slot-02.a.save":digest(fixture/"slot-02.a.save")},label+" target overwritten")
            else:
                require(not final.exists() and not (target/"settings.cfg").exists(),label+" leaked content")
                if not no_opt:
                    require(result["code"]!=0 and any("未导入" in m for m in result["messages"]),label+" no warning")
        if try_again:
            marker.write_text('[slot]\nmarks={"revision":2,"protected":true}\n',encoding="utf8")
            retry=execute(label+"-retry",new,env,True)
            require(retry["code"]==0 and done.is_file() and retry["read"]["slot-01"]["marks"].get("protected"),label+" retry")
            report["cases"][label+"-retry"]=retry
    check("protected","slot-01-2",'"revision":2,"protected":true',settings=True,confirmed=lambda x:x["marks"].get("protected"))
    check("protected-note","slot-01-2",'"revision":2,"protected":true,"starred":true,"memo":"my note"',confirmed=lambda x:x["marks"].get("memo")=="my note" and x["marks"].get("starred"))
    check("clear-old","slot-01-2",'"removed":1',archive=True)
    check("deleted","removed",'"removed":2',{"slot-01.a.save":a,"slot-01.b.save":b,"slot-02.a.save":other},archive=True)
    check("negative",marks='"removed":-1',try_again=True)
    check("empty",marks='')
    check("zero",marks='"removed":0')
    check("wrong-type",marks='"removed":true')
    check("wrong-field",marks='"revision":1,"protection":true')
    check("no-revision",marks='"protected":true')
    check("watermark",marks='"removed":2,"revision":2,"protected":true')
    check("unknown-header","slot-01-1",copies={"slot-01.a.save":a,"slot-01.b.save":b[:4]},confirmed=lambda x:x["damaged"] and not x["backup"])
    check("bad-payload","slot-01-1",copies={"slot-01.a.save":a,"slot-01.b.save":corrupt(b)},confirmed=lambda x:x["backup"] and not x["damaged"])
    check("dual-bad",copies={"slot-01.a.save":corrupt(a),"slot-01.b.save":corrupt(b),"slot-02.a.save":other})
    check("archive-good","slot-01-1",copies={"slot-01.a.save":corrupt(a),"slot-01.b.save":corrupt(b)},archive=True,confirmed=lambda x:x["backup"])
    check("archive-cleared",marks='"removed":1',copies={"slot-01.a.save":a},archive=True)
    check("same-order-conflict",copies={"slot-01.a.save":a,"slot-01.b.save":other})
    check("mixed-deleted",marks='"removed":2',domain="older")
    check("mixed-good","slot-01-2",domain="older")
    check("tie",copies={"slot-01.a.save":a},domain="tie")
    check("existing",candidate=True)
    check("no-option",no_opt=True)
    check("busy",busy=True)
    check("add-delete",mutate='"removed":2',try_again=True)
    check("add-protect",mutate='"revision":2,"protected":true',try_again=True)
    check("replace",marks='"revision":2,"protected":false',mutate='"revision":2,"protected":true')
    check("late-lock",mutate="lock")
    # Synthetic only. The files open under each case's isolated APPDATA.
    def preferences(label,stage):
        import _winapi
        base,env=bootstrap(label)
        target=base/"Candidate-20261212"
        current=base/"Formal-Windows-Player"
        slots=current/"formal-saves"
        slots.mkdir(parents=True)
        target.mkdir()
        ours=b"[local]\r\nvol=57\r\n; preserve exact bytes\r\n"
        theirs=b"[old]\nvol=20\n"
        destination=target/"settings.cfg"
        (current/"settings.cfg").write_bytes(theirs)
        (slots/"slot-01.a.save").write_bytes(a)
        (slots/"slot-01.b.save").write_bytes(b)
        final=target/"formal-saves"
        marker_root=target/".personal-import-v1"
        done=marker_root/"done"
        note=final/".personal-import-source"
        pending=final/".personal-import-settings.cfg"
        receipt=final/".personal-import-receipt"
        origin=b"Formal-Windows-Player\n"
        late=stage in ("during-copy","late-file","late-dir","late-junction")
        if late:
            for i in range(2,121):(slots/f"slot-{i:02d}.a.save").write_bytes(other)
        if stage=="before":destination.write_bytes(ours)
        if stage=="early-dir":destination.mkdir()
        if stage=="existing":
            final.mkdir()
            (final/"slot-01.a.save").write_bytes(other)
            destination.write_bytes(ours)
        if stage.startswith("replay-"):
            final.mkdir()
            (final/"slot-01.a.save").write_bytes(other)
            note.write_bytes(origin)
            if stage in ("replay-done","replay-conflict"):
                marker_root.mkdir()
                done.write_bytes(b"Formal-r07\n" if stage=="replay-conflict" else origin)
            else:receipt.write_bytes(origin)
            if stage!="replay-sealed":pending.write_bytes(theirs)
            if stage!="replay-empty":destination.write_bytes(ours)
        changed=[]
        def inject(proc):
            pattern="stage-*/slot-01.a.save" if stage=="during-copy" else "stage-*/.personal-import-settings.cfg"
            start=time.monotonic()
            while time.monotonic()-start<20 and proc.poll() is None:
                if marker_root.is_dir() and any(marker_root.glob(pattern)):
                    if stage=="late-dir":destination.mkdir()
                    elif stage=="late-junction":
                        keep=target/"external"
                        keep.mkdir()
                        (keep/"sentinel").write_bytes(ours)
                        _winapi.CreateJunction(str(keep),str(destination))
                    else:destination.write_bytes(ours)
                    require(not final.exists(),label+" missed the publish window")
                    changed.append(pattern)
                    return
                time.sleep(.001)
            raise RuntimeError(label+" injection missed")
        before=snapshot(current)
        results=[]
        def run(tag,opt=True,race=False):
            r=execute(label+"-"+tag,new,env,opt,inject if race else None)
            require(snapshot(current)==before,label+" source changed")
            require(not any(marker_root.glob("stage-*")),label+" stage left")
            r.update(done=done.read_text(encoding="utf8").strip() if done.is_file() else None,
                pending=pending.is_file(),receipt=receipt.is_file(),published=final.is_dir(),
                settings=digest(destination) if destination.is_file() else None,legacy_unchanged=True)
            results.append(r)
            return r
        result=run("first",race=late)
        if late:require(len(changed)==1,label+" race not observed")
        if stage=="existing":
            require(result["code"]==0 and not done.exists() and destination.read_bytes()==ours and
                snapshot(final)=={"slot-01.a.save":digest(fixture/"slot-02.a.save")},label+" existing candidate replaced")
        elif stage=="early-dir":
            require(result["code"]!=0 and not done.exists() and not final.exists() and destination.is_dir(),label)
        elif stage=="replay-conflict":
            require(result["code"]!=0 and done.read_bytes()==b"Formal-r07\n" and pending.read_bytes()==theirs and destination.read_bytes()==ours,label)
        else:
            if stage in ("late-dir","late-junction"):
                require(result["code"]!=0 and not done.exists() and pending.read_bytes()==theirs and receipt.read_bytes()==origin,label+" false receipt")
                require((final/"slot-01.a.save").read_bytes()==a,label+" failed batch")
                if stage=="late-junction":
                    require(destination.is_junction() and (target/"external/sentinel").read_bytes()==ours,label+" junction modified")
                    destination.rmdir()
                else:
                    require(destination.is_dir(),label+" obstruction lost")
                    destination.rename(target/"kept-obstruction")
                destination.write_bytes(ours)
                # The user has progressed on the candidate before retry.
                (final/"slot-02.a.save").write_bytes(a)
                keep=snapshot(final)
                passive=run("passive",False)
                require(passive["code"]==0 and snapshot(final)==keep and not done.exists() and destination.read_bytes()==ours,label+" passive mutation")
                result=run("resume")
                require((final/"slot-02.a.save").read_bytes()==a,label+" resumed progress lost")
            expected=theirs if stage=="replay-empty" else ours
            require(result["code"]==0 and done.read_bytes()==origin and not receipt.exists() and not pending.exists(),label+" incomplete finish")
            require(destination.read_bytes()==expected and note.read_bytes()==origin,label+" local preference changed")
            if stage.startswith("replay-"):
                require((final/"slot-01.a.save").read_bytes()==other,label+" existing slot changed")
            after=snapshot(final)
            again=run("again")
            require(again["code"]==0 and destination.read_bytes()==expected and snapshot(final)==after,label+" second run")
            destination.rename(target/"saved-settings.cfg")
            without=run("no-settings")
            require(without["code"]==0 and not destination.exists() and snapshot(final)==after,label+" old settings resurrected")
        report["cases"][label]={"injected_before_publish":changed,"runs":results}
        print(label,[(r["code"],r["done"]) for r in results],flush=True)
    for phase in ("before","during-copy","late-file","early-dir","late-dir","late-junction","existing",
                  "replay-file","replay-empty","replay-sealed","replay-done","replay-conflict"):
        preferences("settings-"+phase,phase)
    save(out/"accepted.json",report)
    print("PASS",len(report["cases"]))
if __name__=="__main__":run_suite()
