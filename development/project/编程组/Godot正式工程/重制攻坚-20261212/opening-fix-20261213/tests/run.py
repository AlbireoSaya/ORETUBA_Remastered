"""Private Windows desktop test for the OT poem. Invoke from workspace root with -B."""
from pathlib import Path
from hashlib import sha256
import argparse,json,os,runpy,re,shutil,time

root=Path.cwd()
src=Path(__file__).resolve().parent
stage=root/'临时/翼重制攻坚-20261212'
base=stage/'B2/release/rc02b/test-host'
runs=stage/'C3/tests'
p=argparse.ArgumentParser()
p.add_argument("name")
p.add_argument("mode",choices=["early","poem","late","release","right","hold","postload","brief","video","natural","rule"])
p.add_argument("--pck",type=Path,default=base/"Wingless.pck")
p.add_argument("--read",action="store_true")
p.add_argument("--tap",action="store_true",help="Release second Ctrl after approximately one private desktop frame")
p.add_argument("--seed")
a=p.parse_args()
def require(b):
    if not b: raise RuntimeError("Unsafe run or unknown artifact")
def digest(s):
    with open(s,'rb') as f: return __import__('hashlib').file_digest(f,'sha256').hexdigest()
def case(name):
    require(re.fullmatch('[a-z0-9-]+',name) and (runs/name).resolve().parent==runs.resolve())
    return runs/name
out=case(a.name)
out.mkdir()
host=out/'host'
host.mkdir()
for s in [base/'Wingless.exe',*base.glob('*.dll'),a.pck]:
    d=host/s.name
    require(s.is_file() and (s.parent==base or s.resolve().is_relative_to((stage/'C3').resolve())))
    os.link(s,d)
require((host/'Wingless.pck').is_file())
shutil.copyfile(src/'observe.gd',host/'observe.gd')
(host/'override.cfg').write_text('[autoload]\nOpeningTest="*res://observe.gd"\n',encoding='utf8')
shutil.copyfile(__file__,out/'executed.py')
env=dict(CASE_DIR=str(out),CASE_MODE=a.mode)
for k in ['APPDATA','LOCALAPPDATA','TEMP','TMP','USERPROFILE']:
    (out/k).mkdir()
    env[k]=str(out/k)
env["WINGLESS_FORMAL_TEST_PROFILE"]=env["APPDATA"]
profile=Path("APPDATA/Wingless/Candidate-20261212-RC02")
if a.seed:
    seed=case(a.seed)/profile
    require(seed.resolve().is_relative_to(runs.resolve()) and all(not f.is_symlink() and not f.is_junction() for f in seed.rglob('*')))
    shutil.copytree(seed,out/profile)
if a.read:
    (out/profile).mkdir(parents=True,exist_ok=True)
    (out/profile/'settings.cfg').write_text('[formal_ui]\nskip_read_only=true\n',encoding='utf8')
m=runpy.run_path(str(root/'临时/Godot-Win64冷启动-20261203-win_cold_baseline/measure.py'))
probe=m['Probe'](out,False,False,host,False,False,False,False)
probe.bind_launcher(True)
cmd=[str(host/'Wingless.exe'),'--audio-driver','Dummy','--log-file',str(out/'game.log'),'--','--formal-data-root='+str(base/'formal_data'),'--np-r10-media-root='+str(base/'np-media')]
sent=[]
windows=[]
def observe(s):
    require(s['desktop_name'].startswith('d77_private_'))
    ws=[w for w in m['owned_windows'](s['desktop_handle'],s['pid']) if w['visible'] and w['title'].startswith('我们没有翅膀')]
    if not ws: return
    w=ws[0]
    if not windows or windows[-1]!=w: windows.append(w)
    for key in ['notice','start','down','up','down2','up2','poemskip','video','line1','line2','line3','line4']:
        f=out/'commands'/key
        if key not in sent and f.is_file() and f.stat().st_size:
            action=f.read_text(encoding='utf8').split()
            if not action:continue
            probe.t0=probe.launch_start
            if action[0] in ['down','up']:
                probe.send(w['hwnd'],0x100 if action[0]=='down' else 0x101,0x11,(0x1D0001 if action[0]=='down' else 0xC01D0001))
                probe.log("ctrl",key=key)
                if a.tap and key=="down2":
                    time.sleep(0.031)
                    probe.send(w['hwnd'],0x101,0x11,0xC01D0001)
                    probe.log("ctrl",key="up2")
                    sent.append("up2")
            else:
                probe.command(w,key,action)
            sent.append(key)
for retry in range(36):
    with m['SLOT']['heavy_slot']() as admitted:
        if admitted:
            result=m['LAUNCH']['run_private_observed'](cmd,host,env,timeout={'video':300,'natural':720,'rule':115}.get(a.mode,62),observer=observe,poll_interval=0.05)
            break
    time.sleep(2)
else:
    raise RuntimeError("Timed out waiting for heavy_slot")
log=(out/'game.log').read_text('utf8',errors='replace')
events=[json.loads(l) for l in (out/'events.jsonl').read_text('utf8').splitlines()] if (out/'events.jsonl').exists() else []
valid=bool(result['cleanup_ok'] and result['desktop_closed'] and not result['observer_errors'] and not result['timed_out'] and windows and not re.search('(?:SCRIPT ERROR|ERROR):',log) and events and Path(events[0]['user'])==out/profile)
result.update(valid=valid,pck=digest(host/'Wingless.pck'),probe=digest(host/'observe.gd'),launcher=digest(out/'executed.py'),sent=sent,windows=windows,mode=a.mode,seed=a.seed,read=a.read,events=events)
(out/'receipt.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
print("valid",valid,result['returncode'],result['observer_errors'],log[-650:])
for e in events:
    if e['key'] not in ['phase','receipt','white','pinned'] or e.get('ok')==False: print(e)
keys=[e['key'] for e in events]
ok=(valid and result["returncode"]==0 and all(key in keys for key in ["pressed","opening","movie_done","video_started","line","advanced"])
    and not any(e.get("ok")==False or e["key"] in ["blocked","timeout"] for e in events)
    and [e['step'] for e in events if e["key"] in ["line","advanced"]]==["line-13","line-15"]
    and any(e['key']=='line' and e['read_only']==a.read for e in events)
    and (a.mode in ['right','natural'] or ('held' in keys and 'released' in keys)))
print("flow",ok)
raise SystemExit(0 if ok else 1)

