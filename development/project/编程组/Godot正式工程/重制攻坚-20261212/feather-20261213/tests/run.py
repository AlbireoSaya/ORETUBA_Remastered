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
p.add_argument('mode',choices=['school','ui','launch','menus','otv'])
p.add_argument('--base-media',action='store_true')
a=p.parse_args()
require(re.fullmatch(r'[a-z0-9-]+',a.run) and re.fullmatch('hf1|r[0-9a-z]+',a.rev),'Invalid case')
base=T/'B2/release/rc02b/test-host'
old=a.rev=='hf1'
pck=(T/'C3/pack/r02' if old else T/'D4/pack'/a.rev)/'Wingless.pck'
media=base if old or a.base_media else Path('E:/Wingless-20261213-HF2-stage')
require(pck.is_file() and all((media/k).is_dir() for k in ['formal_data','np-media']),'Missing package')
sha=digest(pck)
require(old or json.loads((pck.parent/'delta.json').read_bytes())['pck']==sha,'Package digest mismatch')
if old:require(sha=='a14d4d6839b2f8a25b814e33dbba5e3d49793e3fcb673b595c5ab83c394ea246','HF1 changed')
out=T/'D4/tests'/a.run
out.mkdir()
game=out/'host'
game.mkdir()
for q in [pck,base/'Wingless.exe',*base.glob('*.dll')]:
    os.link(q,game/q.name)
shutil.copyfile(src/'observe.gd',game/'observe.gd')
shutil.copyfile(__file__,out/'executed.py')
(game/'override.cfg').write_text('[autoload]\nD4Test="*res://observe.gd"\n',encoding='utf8')
env=isolated(out)
env={k:env[k] for k in ['APPDATA','LOCALAPPDATA','TEMP','TMP','USERPROFILE','WINGLESS_FORMAL_TEST_PROFILE']}
env.update(D4_OUT=str(out),D4_MODE=a.mode,D4_REV=a.rev)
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
def watch(s):
    require(s['desktop_name'].startswith('d77_private_'),'Wrong desktop')
    owned=[w for w in m['owned_windows'](s['desktop_handle'],s['pid']) if w['visible'] and w['title'].startswith(windows.TITLE)]
    if owned and (not ws or ws[-1]!=owned):ws.append(owned)
with heavy():
    res=m['LAUNCH']['run_private_observed'](cmd,game,env,timeout=130,observer=watch,poll_interval=.05)
log=(out/'game.log').read_text('utf8',errors='replace') if (out/'game.log').exists() else ''
report=json.loads((out/'result.json').read_bytes()) if (out/'result.json').exists() else {}
ok=bool(res['cleanup_ok'] and res['desktop_closed'] and not res['timed_out'] and not res['observer_errors'] and not res['launch_error']
    and ws and res['returncode']==0 and not re.search('(?:SCRIPT ERROR|ERROR):',log) and report.get('ok') and report.get('checks')
    and all(v is True for v in report['checks'].values()) and Path(report['user'])==out/'roaming/Wingless/Candidate-20261212-RC02'
    and digest(game/'Wingless.pck')==sha and any(list(w['client'])==report['size'] for collection in ws for w in collection))
res.update(ok=ok,mode=a.mode,rev=a.rev,media=str(media),pck=sha,probe=digest(game/'observe.gd'),launcher=digest(out/'executed.py'),windows=ws,report=report)
save(out/'receipt.json',res)
print(a.run,ok,res['returncode'],res['launch_error'],res['observer_errors'],report.get('checks'),log[-1200:],flush=True)
raise SystemExit(0 if ok else 1)




