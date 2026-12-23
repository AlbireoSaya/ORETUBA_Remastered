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
p.add_argument('mode',choices=['seed','fresh','migrate','cleared','reload','gate377','gate399','gate457','gatechain','note','pages','question','menu','menuold'])
p.add_argument('--from-run')
a=p.parse_args()
require(re.fullmatch(r'[a-z0-9-]+',a.run) and re.fullmatch('hf2|r[0-9a-z]+',a.rev),'Invalid case')
base=T/'B2/release/rc02b/test-host'
old=a.rev=='hf2'
pck=(T/'D4/pack/r05' if old else T/'E5/pack'/a.rev)/'Wingless.pck'
media=base if old else Path('E:/Wingless-20261213-HF3-stage')
require(pck.is_file() and all((media/k).is_dir() for k in ['formal_data','np-media']),'Missing package')
sha=digest(pck)
require(old or json.loads((pck.parent/'delta.json').read_bytes())['pck']==sha,'Package digest mismatch')
if old:require(sha=='579822814241dbb279c0bbdf2e6f21e47c6a9d400c735dd6cd5c15cf9952f139','HF2 changed')
out=T/'E5/tests'/a.run
out.mkdir()
game=out/'host'
game.mkdir()
for q in [pck,base/'Wingless.exe',*base.glob('*.dll')]:
    os.link(q,game/q.name)
shutil.copyfile(src/'observe.gd',game/'observe.gd')
shutil.copyfile(__file__,out/'executed.py')
if a.mode.startswith('menu'):
    extra=(src/'menu.gd').read_text('utf8')
    source=(game/'observe.gd').read_text('utf8')
    hook='func run():'
    require(source.count(hook)==1,'Probe hook changed')
    source=source.replace(hook,hook+'\n\tif mode.begins_with("menu"):\n\t\tawait menu()\n\t\tfinish()\n\t\treturn')
    (game/'observe.gd').write_text(source+'\n'+extra,'utf8')
(game/'override.cfg').write_text('[autoload]\nE5Test="*res://observe.gd"\n',encoding='utf8')
env=isolated(out)
env={k:env[k] for k in ['APPDATA','LOCALAPPDATA','TEMP','TMP','USERPROFILE','WINGLESS_FORMAL_TEST_PROFILE']}
env.update(E5_OUT=str(out),E5_MODE=a.mode,E5_REV=a.rev)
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
if a.mode in ('seed','fresh'):cmd.append('--formal-opening-probe=hold-until-handoff')
require(old==(a.mode=='seed'),'seed must use HF2')
legacy=json.loads((base/'formal_data/gallery-catalog/index.json').read_bytes())['recalls']
require(len(legacy)==26,'Wrong baseline')
save(out/'legacy.json',[r['id'] for r in legacy])
data_hash=digest(media/'formal_data/gallery-catalog/index.json')
prior={}
if a.mode in ('migrate','reload'):
    require(a.from_run and re.fullmatch('[a-z0-9-]+',a.from_run),'Need previous run')
    prev=workspace_path(out.parent/a.from_run,directory=True)
    receipt=json.loads((prev/'receipt.json').read_bytes())
    require(receipt['ok'] and receipt['mode']==('seed' if a.mode=='migrate' else 'migrate'),'Input not certified')
    srcroot=workspace_path(prev/'roaming/Wingless/Candidate-20261212-RC02',directory=True)
    for q in srcroot.rglob('*'):
        if not q.is_file() or "shader_cache" in q.parts:continue
        q=workspace_path(q,file=True)
        target=out/q.relative_to(prev)
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(q,target)
        prior[str(q.relative_to(prev))]=digest(target)
    require(prior and sum((out/k).stat().st_size for k in prior)<8000000,'Invalid seed size')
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
res.update(catalog=data_hash,from_run=a.from_run,prior=prior,ok=ok,mode=a.mode,rev=a.rev,media=str(media),pck=sha,probe=digest(game/'observe.gd'),launcher=digest(out/'executed.py'),windows=ws,report=report)
save(out/'receipt.json',res)
print(a.run,ok,res['returncode'],res['launch_error'],res['observer_errors'],report.get('checks'),log[-1200:],flush=True)
raise SystemExit(0 if ok else 1)




