"""Single-seat private desktop tests, isolated application data. No audio/video capture."""
from contextlib import contextmanager,nullcontext
from pathlib import Path
from hashlib import sha256
import argparse,ctypes,json,os,re,runpy,shutil,time,psutil
from common import HERE,W,STAGE,PIN,ROOT,PROFILE,LIVE,heavy,save,require,digest
from prepare import TARGET,receipt,plain
from light import isolated
TITLE="我们没有翅膀 重制版"
BRIDGE=b'[gd_scene load_steps=2 format=3]\n[ext_resource type="Script" path="res://a1_bridge.gd" id="1"]\n[node name="A1" type="Node"]\nscript = ExtResource("1")\n'
CONFIG=b'[application]\nrun/main_scene="res://a1_bridge.tscn"\n'
PRIVATE=ROOT/"临时/Godot-Win64冷启动-20261203-win_cold_baseline/measure.py"

@contextmanager
def instrument(game,script):
    files={"a1_probe.gd":script.read_bytes(),"a1_bridge.gd":(HERE/"bridge.gd").read_bytes(),"a1_bridge.tscn":BRIDGE,"override.cfg":CONFIG}
    own=[]
    try:
        for key,content in files.items():
            path=game/key
            with path.open("xb") as stream:
                stream.write(content)
            own.append((path,content))
        yield {k:sha256(v).hexdigest() for k,v in files.items()}
    finally:
        for path,content in reversed(own):
            require(path.parent.resolve()==game.resolve() and path.read_bytes()==content,f"Test overlay changed {path}")
            path.unlink()

def baseline_host():
    game=STAGE/"bridge-test"
    game.mkdir(exist_ok=True)
    for n,h in {**receipt()["windows_binaries"],"Wingless.pck":PIN}.items():
        path=game/n
        src=LIVE/n if n!="Wingless.pck" else STAGE/"baseline-proof-r02"/n
        if not path.exists():
            shutil.copyfile(src,path)
        require(digest(path)==h,"Diagnostic host drift")
    return game

def run(game,out,owner,size,timeout,plain_close=6,probe_name="window_probe.gd"):
    out.mkdir(parents=True)
    m=runpy.run_path(str(PRIVATE))
    probe=m["Probe"](out,False,False,game,False,False,False,False)
    probe.bind_launcher(True)
    env=isolated(out)
    env={k:env[k] for k in ["APPDATA","LOCALAPPDATA","TEMP","TMP","USERPROFILE","WINGLESS_FORMAL_TEST_PROFILE"]}
    env.update(A1_SIZE=size,A1_OUT=str(out))
    cmd=[str(game/"Wingless.exe"),"--audio-driver","Dummy","--log-file",str(out/"game.log")]
    if game==STAGE/'bridge-test':
        cmd+=["--","--formal-data-root="+str(TARGET/"formal_data"),"--np-r10-media-root="+str(TARGET/"np-media")]
    pck_hash=digest(game/"Wingless.pck")
    signals=[]
    observations=[]
    close=[]
    def sample(s):
        require(s["desktop_name"].startswith("d77_private_"),"Private desktop required")
        ts=time.perf_counter()-probe.launch_start
        try:
            p=psutil.Process(s["pid"])
            mem=p.memory_info()
            observations.append([round(ts,4),mem.rss,mem.private,psutil.virtual_memory().available])
        except psutil.NoSuchProcess:
            pass
        windows=[x for x in m["owned_windows"](s["desktop_handle"],s["pid"]) if x["visible"] and x["title"].startswith(TITLE)]
        if windows and (not signals or windows!=signals[-1][1]):
            signals.append([round(ts,4),windows])
        if owner=="plain" and windows and ts>=plain_close and not close:
            probe.send(windows[0]["hwnd"],16)
            close.append(ts)
    require(re.fullmatch("[a-z0-9_]+[.]gd",probe_name),"Unsafe probe name")
    if owner!="plain":
        plain(W/owner/probe_name)
        if owner=="runtime" and probe_name=="probe_03a.gd":
            from common11 import adapt
            adapt(W/owner/probe_name,out)
        else:
            shutil.copyfile(W/owner/probe_name,out/"executed.gd")
    with heavy():
        with instrument(game,out/"executed.gd") if owner!="plain" else nullcontext({}) as extra:
            result=m["LAUNCH"]["run_private_observed"](cmd,out,env,timeout=timeout,observer=sample,poll_interval=0.05)
    log=(out/"game.log").read_text("utf-8",errors="replace") if (out/"game.log").exists() else ""
    report=json.loads((out/"result.json").read_bytes()) if (out/"result.json").is_file() else {}
    expected=list(map(int,size.split("x")))
    ok=bool(result["cleanup_ok"] and result["returncode"]==0 and not result["timed_out"] and
        not result["observer_errors"] and result["desktop_closed"] and not result["launch_error"] and signals and
        log and not re.search(r"(?:SCRIPT ERROR|ERROR):",log))
    if owner=="plain":
        ok=bool(ok and close and not (game/"override.cfg").exists())
    else:
        ok=bool(ok and report.get("ok") and report.get("checks") and all(v is True for v in report["checks"].values()) and
            report.get("size")==expected and any(expected==list(w["client"]) for _,ws in signals for w in ws))
    profile=PROFILE if game!=STAGE/'bridge-test' else "Wingless/Formal-Windows-Player"
    ok=bool(ok and (out/"roaming"/profile).is_dir())
    result.update(ok=ok,pck=pck_hash,probe=owner,temporary_files=extra,window_events=signals,
        package=str(game),close_requested=close,profile=profile,observations=observations,report=report)
    save(out/"receipt.json",result)
    print(out.name,ok,result["terminal_status"],len(signals),result["returncode"],flush=True)
    if not ok:
        print("Diagnostics",log[-800:],str(report)[:350],result["observer_errors"],flush=True)
    return ok

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("test")
    p.add_argument("owners",nargs="+",choices=["plain","release","core","flow","system","finale","runtime","chapters"])
    p.add_argument("--sizes",nargs="+",default=["1280x960","1600x900"])
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--baseline",action="store_true")
    mode.add_argument("--joint")
    p.add_argument("--script-name",default="window_probe.gd")
    p.add_argument("--timeout",type=int,default=120)
    a=p.parse_args()
    require(re.fullmatch("[a-z0-9-]+",a.test),"Invalid test")
    game=baseline_host() if a.baseline else TARGET
    if a.joint:
        require(re.fullmatch("joint-[a-z0-9-]+",a.joint),"Bad joint id")
        job=STAGE/a.joint
        game=job/"test-host"
        require(digest(game/"Wingless.pck")==json.loads((job/"verified.json").read_bytes())["sha256"],"Wrong PCK")
    plain(game,True)
    run_dir=STAGE/a.test
    run_dir.mkdir()
    outcomes=[]
    for owner in a.owners:
        for size in (a.sizes[:1] if owner=="plain" else a.sizes):
            require(re.fullmatch(r"[1-9]\d{2,3}x[1-9]\d{2,3}",size),"Invalid size")
            outcomes.append(run(game,run_dir/(owner+"-"+size),owner,size,a.timeout,probe_name=a.script_name))
    raise SystemExit(0 if all(outcomes) else 1)
