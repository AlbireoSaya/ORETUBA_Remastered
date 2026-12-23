"""Launch via the existing single-seat private desktop, with a passive observer.
Run from the project root. Set PERF_HEADLESS=1 only for logic diagnostics.
"""
import subprocess,shutil,runpy,sys,re,os,json,time,psutil,hashlib
from pathlib import Path
if len(sys.argv) not in (3,4,6) or (len(sys.argv)==6 and sys.argv[4]!="--host-root") or not all(re.fullmatch(r"[a-zA-Z0-9_-]{1,50}",arg) for arg in sys.argv[1:3]):
    raise SystemExit("bench.py CASE PROFILE [PACKAGE [--host-root ISOLATED-DIRECTORY]]")
ROOT=Path.cwd()
HERE=Path(__file__).resolve().parent
RUN=ROOT/'临时/翼重制攻坚-20261212/perf'/sys.argv[1]
PROFILE=RUN.parent/sys.argv[2]
GAME=Path(sys.argv[3]).resolve() if len(sys.argv)>3 else ROOT/'成品/我们没有翅膀_Godot试玩'
m=runpy.run_path(str(ROOT/'临时/Godot-Win64冷启动-20261203-win_cold_baseline/measure.py'))
if PROFILE==RUN or PROFILE.is_junction() or PROFILE.is_symlink() or PROFILE.resolve().parent!=RUN.parent.resolve():
    raise ValueError("Unexpected profile path")
if PROFILE.is_dir() and any(t.is_junction() or t.is_symlink() for t in PROFILE.rglob("*")):
    raise ValueError("Linked profile")
RUN.mkdir()
env={'PERF_OUT':str(RUN),'PERF_DELAY':os.environ.get('PERF_DELAY','0')}
for key in ['APPDATA','LOCALAPPDATA','TEMP','TMP','USERPROFILE']:
    target=PROFILE/key
    target.mkdir(parents=True,exist_ok=True)
    env[key]=str(target)
appdata=PROFILE/'APPDATA'
before=[str(t.relative_to(appdata)) for t in appdata.rglob('*') if t.is_file()]
folders=[str(t.relative_to(appdata)) for t in appdata.rglob('*') if t.is_dir()]
host_root=RUN.parent
if len(sys.argv)==6:
    # Optional E: counterpart, created by the release owner outside the game.
    host_root=Path(sys.argv[5])
    if not host_root.is_dir() or host_root.resolve()!=Path(r"E:\Wingless-20261212\perf-probes") or host_root.is_junction() or host_root.is_symlink() or host_root.resolve().is_relative_to(GAME):
        raise ValueError("Expected the dedicated release probe directory")
host=host_root/('host-'+hashlib.sha256((HERE/'observe.gd').read_bytes()+str(GAME).encode('utf8')+str((GAME/'Wingless.pck').stat().st_mtime_ns).encode()).hexdigest()[:15])
if host.is_symlink() or host.is_junction() or host.resolve().parent!=host_root.resolve():
    raise ValueError("Linked host")
host.mkdir(exist_ok=True)
for src in [GAME/'Wingless.exe',GAME/'Wingless.pck',*GAME.glob('*.dll')]:
    if (host/src.name).is_file():
        if not src.samefile(host/src.name) and hashlib.sha256(src.read_bytes()).digest()!=hashlib.sha256((host/src.name).read_bytes()).digest():raise ValueError(src)
        continue
    if (host/src.name).is_symlink() or (host/src.name).is_junction():
        raise ValueError("Linked library or executable")
    if len(sys.argv)==6:
        shutil.copyfile(src,host/src.name)
        continue
    try:os.link(src,host/src.name)
    except OSError as e:
        if e.winerror not in {17,1142}:raise
        shutil.copyfile(src,host/src.name)
for name in ["override.cfg","observe.gd"]:
    if (host/name).is_symlink() or (host/name).is_junction() or ((host/name).exists() and (host/name).stat().st_nlink!=1):
        raise ValueError("Invalid observer destination")
(host/'override.cfg').write_text('[autoload]\nWinglessMeasure="*res://observe.gd"\n',encoding='utf8')
shutil.copyfile(HERE/'observe.gd',host/'observe.gd')
cmd=[str(host/'Wingless.exe'),'--audio-driver','Dummy','--log-file',str(RUN/'game.log'),'--','--formal-data-root='+str(GAME/'formal_data'),'--np-r10-media-root='+str(GAME/'np-media')]
if os.environ.get('PERF_PROBE'):cmd.append('--formal-opening-probe='+os.environ.get('PERF_PROBE'))
if os.environ.get('PERF_HEADLESS')=='1':
    cmd[1:1]=['--headless','--quit-after','5000']
    proc=subprocess.run(cmd,cwd=host,env=dict(os.environ,**env),creationflags=subprocess.CREATE_NO_WINDOW,timeout=55,capture_output=True)
    print(proc.returncode,proc.stdout[-500:],proc.stderr[-500:])
    print((RUN/'game.log').read_text(encoding='utf8',errors='replace')[-1200:])
    if (RUN/'events.jsonl').is_file():print((RUN/'events.jsonl').read_text(encoding='utf8')[:2000])
    ok=(RUN/'events.jsonl').is_file() and '"key":"advanced"' in (RUN/'events.jsonl').read_text(encoding='utf8')
    sys.exit(proc.returncode or (0 if ok else 7))
probe=m['Probe'](RUN,False,False,GAME,False,False,False,False)
probe.bind_launcher(True)
samples=[]
psutil.cpu_percent()
def observe(sample):
    if not sample["desktop_name"].startswith("d77_private_"):raise RuntimeError("Unexpected desktop")
    try:
        p=psutil.Process(sample['pid'])
        mem=p.memory_info()
        samples.append([time.perf_counter()-probe.launch_start,mem.rss,mem.private,psutil.virtual_memory().available,psutil.cpu_percent(),sum(p.cpu_times()[:2])])
    except psutil.NoSuchProcess:
        pass
with m['SLOT']['heavy_slot']() as admitted:
    if not admitted: raise RuntimeError("Host occupied")
    result=m['LAUNCH']['run_private_observed'](cmd,host,env,timeout=65,observer=observe,poll_interval=0.05)
result.update(folders=folders,delay=env["PERF_DELAY"],host=str(host),observer=hashlib.sha256((host/"observe.gd").read_bytes()).hexdigest(),before=before,samples=samples,profile=str(PROFILE),exe=str(GAME/'Wingless.exe'),pck=hashlib.sha256((GAME/'Wingless.pck').read_bytes()).hexdigest())
(RUN/'receipt.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
print({k:v for k,v in result.items() if k not in ('before','samples','profile','exe')})
if (RUN/'events.jsonl').is_file():
    for line in (RUN/'events.jsonl').read_text(encoding='utf8').splitlines():
        x=json.loads(line)
        print(x['key'],round((x['time']-(result['creation_time']/1e7-11644473600))*1000),x.get('steps',''),x.get('kind',''),x.get('ms',''))
if (RUN/'game.log').is_file(): print((RUN/'game.log').read_text(encoding='utf8',errors='replace')[-1000:])

from summarize import measure
print(measure(RUN))
