"""Only the assigned operator may use --handoff. Inspect and check do not start a process."""
from prior import ROOT,I,HERE,OUT,read,need,sha,emit
from pathlib import Path
import argparse,hashlib,json,os,re,shutil,sys,threading,time
import _winapi
import psutil

F=HERE.parents[1]
M=F/"metrics"
sys.path.insert(0,str(M))
import seat

APP="Wingless/Candidate-20261212-RC02"
DONOR=ROOT/"临时/Wingless-Settings-20261220/qa/host"
GAME=ROOT/"成品/我们没有翅膀 重制版"
FIXTURES={
    "pair":("临时/翼重制后端-20261216/exec/r10-extra-personal-quick","s01_02a.sob","line-938"),
    "intro":("临时/r40native/release/last8-save","s01_01a.sob","line-13")}
BASE="ca3d7d5b1466e8d70f179641ac23208af5a32fd5b2a3215b4088bc0069722dc0"
RESOURCE="resources:r01:f86057175848b98ffcaa3ad97c33c1d199b8fccfd5cecd833636ebd25b29d107"
KEYS=["formal/player.gd","motion/actors.gd","motion/bridge.gd","motion/resources.gd","motion/asset_io.gd",
      "motion/resources/index.json","motion/title.gd","motion/title/painting.gd","motion/identity.gd",
      "motion/voice.gd","motion/events.gd","motion/endings.gd"]
CASES={"pair-low":("pair","low",150),"pair-off":("pair","off",150),"intro-low":("intro","low",235)}
LOCKS={"seat.py":"38af6836a85d95f4fe63be8756d1265444a0aed0d1c646bbce2a08360a2829ae",
       "fixtures.json":"9d697b153da20c1a2c43ab32215e3bb13dadf5a3cb809e71c40abd2303babd81"}
def fixed(p,pin):
    need(p.is_file() and p.resolve(strict=True)==p and sha(p)==pin,"file drift "+str(p))
    return p

def seed(which):
    base,scene,line=FIXTURES[which]
    source=seat.confined(ROOT/base/"roaming"/APP,ROOT/"临时")
    pins=read(fixed(M/"fixtures.json",LOCKS["fixtures.json"]))[which]
    for key,pin in pins.items():
        path=fixed(source/key,pin)
        need(path.is_relative_to(source),key)
        if key=="content-rating.cfg":
            need(path.read_text("utf8").splitlines()==["[content]","all_ages=true"],"rating")
        elif "/slot-" in key:
            with path.open("rb") as fp: head=fp.read(800)
            need(head[:4]==b"\x02FSW" and scene.encode() in head and line.encode() in head,"slot")
    return source,pins

def identity(revision,pin,delta,diagnostic=False):
    need(sys.dont_write_bytecode and ROOT.drive.upper()=="X:" and seat.I==I,"python -B on X")
    seat.confined(OUT)
    for k in ["TEMP","TMP","TMPDIR"]:
        need(Path(os.environ[k]).resolve()==OUT,"set temporary folder to endurance")
    need(re.fullmatch("[a-z][a-z0-9_-]{1,40}",revision),"revision")
    path=seat.confined(I/"release"/revision,I/"release")
    ledger=read(fixed(path/"delta.json",delta))
    pack=fixed(path/"Wingless.pck",pin)
    need(ledger["base"]==BASE and ledger["pck"]==pin and ledger["label"]==revision and
         ledger["bytes"]==pack.stat().st_size and not pack.samefile(GAME/"Wingless.pck"),"revision identity")
    if diagnostic:
        need(ledger.get("diagnostic") is True and ledger.get("publishable") is False,"inspection only")
    else:
        need(ledger["format"]=="wingless-motion-candidate/1" and not ledger.get("diagnostic") and
             not ledger.get("diagnostic_marker") and ledger.get("publishable",True),"candidate required")
    modules={s.split(":")[0] for s in ledger["modules"]}
    need(RESOURCE in ledger['modules'] and set("actors bridge endings events identity options resources title voice".split())<=modules,
         "missing owners")
    runtime={k:ledger["overlay"][k]["sha256"] for k in KEYS}
    side={}
    for key,r in ledger['sidecars'].items():
        need(re.fullmatch(r"Wingless[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+",key),key)
        v=fixed(ROOT/r["source"],r["sha256"])
        need(v.is_relative_to(I) and not v.is_relative_to(I/"base") and v.stat().st_size==r["bytes"],"asset source")
        side[key]=v
    need(side["WinglessMotion.assets"]==I/"resources/WinglessMotion.assets","sidecar")
    base=read(I/"base/root.json")
    fixed(GAME/"Wingless.pck",BASE)
    for name,row in read(I/"base/data.json").items(): fixed(GAME/name,row["sha256"])
    files={"Wingless.pck":pack,**side}
    for key,r in base.items():
        if key.endswith((".exe",".dll")): where=DONOR
        elif key.startswith("wingless_display") or key=="override.cfg": where=I/"base/backup"
        else: continue
        files[key]=fixed(where/key,r["sha256"])
        need(not files[key].samefile(GAME/key),"isolated "+key)
    pins={k:seed(k)[1] for k in FIXTURES}
    for key,h in LOCKS.items():fixed(M/key,h)
    tools={k:sha(HERE/k) for k in ("probe.gd","prior.py","suite.py","report.py")}
    spec=dict(pck=pin,revision=revision,delta=delta,diagnostic=diagnostic,pins=pins,runtime=runtime,
              tools=tools,locks=LOCKS,files={k:sha(v) for k,v in files.items()},cases=CASES,loops=8)
    key=hashlib.sha256(json.dumps(spec,sort_keys=True).encode()).hexdigest()
    return key,spec,files

def prepare(case,folder,spec,files):
    folder.mkdir()
    host=folder/"host"
    host.mkdir()
    env={}
    for k,name in (("APPDATA","roaming"),("LOCALAPPDATA","local"),("USERPROFILE","home"),("TEMP","temp"),("TMP","temp"),("TMPDIR","temp")):
        d=folder/name
        d.mkdir(exist_ok=True)
        env[k]=str(seat.confined(d,folder))
    for key in ("formal_data","np-media","prelude-source"):
        target=GAME/key
        need(target.resolve(strict=True)==target and target.is_dir(),key)
        _winapi.CreateJunction(str(target),str(host/key))
        need((host/key).resolve(strict=True)==target,"media")
    for key,src in files.items():
        if key=="override.cfg":
            with (host/key).open("xb") as f: f.write(src.read_bytes()+b'\nEnduranceMonitor="*res://endurance_observe.gd"\n')
        elif key.startswith("wingless_display"): shutil.copyfile(src,host/key)
        else: os.link(src,host/key)
    shutil.copyfile(HERE/"probe.gd",host/"endurance_observe.gd")
    profile=folder/"roaming"/APP
    profile.mkdir(parents=True)
    fixture,mode,timeout=CASES[case]
    source,pins=seed(fixture)
    for key,pin in pins.items():
        dest=profile/key
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source/key,dest)
        fixed(dest,pin)
    dst=profile if fixture=="pair" else profile/"formal-saves-cleared"
    title="auto" if fixture=="pair" else "asu21"
    with (dst/"settings.cfg").open("x",encoding="utf8",newline="\n") as f:
        f.write(f'[formal_ui]\nmotion_quality="{mode}"\nmotion_title="{title}"\n')
    env.update(ENDURANCE_ROOT=str(folder),ENDURANCE_CASE=case,ENDURANCE_COUNT=str(spec["loops"]),
               ENDURANCE_SECONDS=str(timeout-8),ENDURANCE_PINS=json.dumps(spec["runtime"]))
    snap={p.name:sha(p) for p in host.iterdir() if p.is_file()}
    need(snap.pop("endurance_observe.gd")==spec["tools"]["probe.gd"],"probe")
    override=snap.pop("override.cfg")
    need(snap=={k:v for k,v in spec["files"].items() if k!="override.cfg"},"host")
    emit(folder/"inputs.json",dict(case=case,fixture=fixture,hashes=pins,settings=sha(dst/"settings.cfg"),override=override,files=snap))
    return env,host,timeout

def observe(folder,stop,records,errors):
    # Read only the pid from this private probe, never enumerate users' processes.
    marker=folder/"pid.txt"
    try:
        while not marker.is_file():
            if stop.wait(.20): return
        if stop.wait(.1):return
        pid=int(marker.read_text("ascii"))
        p=psutil.Process(pid)
        need(Path(p.exe())==folder/"host/Wingless.exe","wrong process")
        origin=p.create_time()
        while not stop.is_set() and p.is_running():
            with p.oneshot():
                mem=p.memory_info()
                records.append([time.time_ns(),pid,p.num_threads(),p.num_handles(),mem.rss,mem.private,int(origin*1e9)])
            stop.wait(.2)
    except psutil.NoSuchProcess: pass
    except Exception as exc: errors.append(type(exc).__name__)

def execute(case,folder,spec,files):
    env,host,timeout=prepare(case,folder,spec,files)
    before={p.name:sha(p) for p in host.iterdir() if p.is_file()}
    cmd=[host/"Wingless.exe","--audio-driver","Dummy","--log-file",folder/"game.log"]
    samples,errors,stop=[],[],threading.Event()
    watcher=threading.Thread(target=observe,args=(folder,stop,samples,errors),daemon=True)
    watcher.start()
    try:
        end=seat.run(cmd,host,env,folder,timeout)
    finally:
        stop.set()
        watcher.join(2)
        emit(folder/"process.json",dict(fields=["unix_ns","pid","threads","handles","rss_B","private_B","origin_ns"],
                                       samples=samples,errors=errors))
    need(before=={p.name:sha(p) for p in host.iterdir() if p.is_file()},"host modified")
    result=read(folder/"result.json")
    need(end["returncode"]==0 and result["pid"]==end["pid"] and result["ok"],result.get("error",case))
    need(not errors and not watcher.is_alive() and samples and samples[-1][1]==end["pid"],"sampling")
    log=(folder/"game.log").read_text("utf8",errors="replace")
    need("ERROR:" not in log and "SCRIPT ERROR" not in log,"runtime errors")
    print(case,"completed",len(samples),flush=True)

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("action",choices=("inspect","check","run"))
    cli.add_argument("revision")
    cli.add_argument("sha256")
    cli.add_argument("delta")
    cli.add_argument("--handoff")
    cli.add_argument("--batch")
    cli.add_argument("--case",action="append",choices=CASES)
    args=cli.parse_args()
    pin,spec,files=identity(args.revision,args.sha256,args.delta,args.action=="inspect")
    if args.action!="run":
        print("offline",args.action,pin,"cases",list(CASES),"loops",spec["loops"])
        sys.exit()
    need(args.handoff==pin and re.fullmatch("[a-z][a-z0-9_-]{1,30}",args.batch or ""),"assigned seat and exact offline pin required")
    cases=args.case or list(CASES)
    need(len(set(cases))==len(cases),"duplicate case")
    batch=OUT/args.batch
    batch.mkdir()
    seat.confined(batch,OUT)
    emit(batch/"suite.json",dict(spec=spec,handoff=pin,cases=cases))
    for case in cases:
        execute(case,batch/case,spec,files)
    from report import audit
    audit(batch,True)
