"""Private Windows release-template test. Always use a fresh run name."""
import argparse,os,sys,re,shutil,runpy,time,json
from pathlib import Path
src=Path(__file__).resolve().parent
sys.path.insert(0,str(src.parents[1]/'release'))
import windows
from common import T,require,digest,heavy,save
from light import isolated
p=argparse.ArgumentParser()
p.add_argument('run')
p.add_argument('rev')
p.add_argument('mode',choices=['title'])
a=p.parse_args()
require(re.fullmatch(r'[a-z0-9-]+',a.run) and re.fullmatch('r[0-9]+',a.rev),'Case not pinned')
base=T/'B2/release/rc02b/test-host'
media=base
pck=T/'I9/pack'/a.rev/'Wingless.pck'
sha=digest(pck)
delta=json.loads((pck.parent/'delta.json').read_bytes())
expected='我们没有翅膀 重制版 / 测试中'
prior='9da50dd46afbd9ad0b8f58278e19bb089b6da62b02ba329eefd5f6d0e267db23'
require(delta['pck']==sha and delta['base']==prior and delta['changed']==['project.binary'] and delta['title']==expected,'Package drift')
require(all((media/k).is_dir() for k in ['formal_data','np-media']),'Missing sidecar')
out=T/'I9/tests'/a.run
out.mkdir()
game=out/'host'
game.mkdir()
for q in [pck,base/'Wingless.exe',*base.glob('*.dll')]:
    os.link(q,game/q.name)
shutil.copyfile(src/'observe.gd',game/'observe.gd')
shutil.copyfile(__file__,out/'executed.py')
(game/'override.cfg').write_text('[autoload]\nI9Test="*res://observe.gd"\n',encoding='utf8')
env=isolated(out)
env={k:env[k] for k in ['APPDATA','LOCALAPPDATA','TEMP','TMP','USERPROFILE','WINGLESS_FORMAL_TEST_PROFILE']}
env.update(I9_OUT=str(out),I9_MODE=a.mode,I9_REV=a.rev)
m=runpy.run_path(str(windows.PRIVATE))
# Keep the repository's original workspace_path checks when the retired
# run-editor-easy.py bridge is absent (same algorithm as Git HEAD).
import stat
ROOT=T.parents[1]
def workspace_path(value, *, file=False, directory=False):
    path=Path(os.path.abspath(value))
    path.relative_to(ROOT)
    for component in (path,*path.parents):
        try: info=component.lstat()
        except FileNotFoundError:continue
        require(not (stat.S_ISLNK(info.st_mode) or info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT),'Reparse point')
    resolved=path.resolve()
    require(resolved.is_relative_to(ROOT.resolve()),'Outside workspace')
    require(not file or resolved.is_file(),'Input missing')
    require(not directory or resolved.is_dir(),'Directory missing')
    return resolved
if not (ROOT/'.codex/agents/run-editor-easy.py').is_file():
    def bridge(root):
        require(root==ROOT,'Workspace mismatch')
        return workspace_path
    m['LAUNCH']['_load_base']().bridge_workspace_path=bridge
workspace_path(game,directory=True)
workspace_path(game/'Wingless.exe',file=True)
workspace_path(game/'Wingless.pck',file=True)
probe=m['Probe'](out,False,False,game,False,False,False,False)
probe.bind_launcher(True)
cmd=[str(game/'Wingless.exe'),'--audio-driver','Dummy','--log-file',str(out/'game.log'),'--','--formal-data-root='+str(media/'formal_data'),'--np-r10-media-root='+str(media/'np-media')]
ws=[]
samples=[]
def watch(s):
    require(s['desktop_name'].startswith('d77_private_'),'Wrong desktop')
    # Snapshot stage BEFORE GetWindowTextW, to avoid attributing an earlier sample to it.
    marker=out/'phase.txt'
    try:phase=marker.read_text('utf8') if marker.exists() else ''
    except OSError:phase=''
    owned=[w for w in m['owned_windows'](s['desktop_handle'],s['pid']) if w['visible'] and w['class']=='Engine' and tuple(w['client'])==(1280,960)]
    if not owned:return
    if not ws or ws[-1]!=owned:ws.append(owned)
    samples.append(dict(phase=phase,ms=round((time.perf_counter()-probe.launch_start)*1000),pid=s['pid'],windows=len(owned),title=owned[0]['title'],hwnd=owned[0]['hwnd']))
    if phase in ('splash','title','story','quit') and sum(a['phase']==phase for a in samples)==3:
        (out/(phase+'.seen')).write_text(str(len(samples)),encoding='ascii')
with heavy():
    res=m['LAUNCH']['run_private_observed'](cmd,game,env,timeout=145,observer=watch,poll_interval=.05)
log=(out/'game.log').read_text('utf8',errors='replace') if (out/'game.log').exists() else ''
report=json.loads((out/'result.json').read_bytes()) if (out/'result.json').exists() else {}
ok=bool(res['cleanup_ok'] and res['desktop_closed'] and not res['timed_out'] and not res['observer_errors'] and not res['launch_error']
    and ws and res['returncode']==0 and not re.search('(?:SCRIPT ERROR|ERROR):',log) and report.get('ok') and report.get('checks')
    and all(v is True for v in report['checks'].values()) and Path(report['user'])==out/'roaming/Wingless/Candidate-20261212-RC02'
    and digest(game/'Wingless.pck')==sha and any(list(w['client'])==report['size'] for collection in ws for w in collection))
counts={k:sum(v['phase']==k for v in samples) for k in ('splash','title','story','quit')}
profile=out/'roaming/Wingless/Candidate-20261212-RC02'
saves={v.name:v.stat().st_size for v in (profile/'formal-saves').glob('*.save') if v.is_file()}
first_text=next((ix for ix,v in enumerate(samples) if v['title']!=''),len(samples))
first_frame=next((ix for ix,v in enumerate(samples) if v['phase']=='notice_first_frame'),-1)
pre_display=all(v['phase']=='' and v['title']=='' for v in samples[:first_text])
wins_ok=(all(n>=3 for n in counts.values()) and 0<=first_text<=first_frame and pre_display
         and all(v['windows']==1 for v in samples) and all(v['title']==expected for v in samples[first_text:]))
res.update(first_caption=first_text,first_notice_sample=first_frame)
save_ok=all(any(n.startswith(k) and size>0 for n,size in saves.items()) for k in ('auto-','profile.'))
res.update(expected=expected,counts=counts,samples=samples,wins_ok=wins_ok,saves=saves,save_ok=save_ok)
ok=ok and wins_ok and save_ok
res.update(delta=delta,ok=ok,mode=a.mode,rev=a.rev,media=str(media),pck=sha,probe=digest(game/'observe.gd'),launcher=digest(out/'executed.py'),windows=ws,report=report)
save(out/'receipt.json',res)
print(a.run,ok,res['returncode'],res['launch_error'],res['observer_errors'],report.get('checks'),log[-1200:],flush=True)
raise SystemExit(0 if ok else 1)

