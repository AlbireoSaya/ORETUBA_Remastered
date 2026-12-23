from pathlib import Path
import runpy,os,sys,shutil,json,hashlib,traceback
NEW=Path(__file__).resolve().parent
ROOT=next(d for d in NEW.parents if (d/'Galgame.md').is_file())
HERE=ROOT/'临时/翼重制后端-20261218'
R=ROOT/'工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/Godot正式工程/重制攻坚-20261212'
sys.path.insert(0,str(ROOT/'临时/翼重制攻坚-20261212/display1440-r02'))
import verify_private as v
private=runpy.run_path(str(R/'agent-checks/desktop.py'))['private']
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def emit(path,data):path.open('x',encoding='utf8').write(json.dumps(data,ensure_ascii=False,indent=2))
def launch(d):
 env={}
 for k,leaf in {'APPDATA':'roaming','LOCALAPPDATA':'local','TEMP':'tmp','TMP':'tmp','USERPROFILE':'home'}.items():
  path=d/leaf;path.mkdir(exist_ok=True);env[k]=str(path)
 env['QA_ROOT']=str(d)
 cmd=[sys.executable,'-B','-X','utf8',str(NEW/'module_test.py'),sys.argv[1],'inside',d.name]
 rec=v.BASE['LAUNCH']['run_private_observed'](cmd,ROOT,env,timeout=170)
 emit(d/'outer.json',rec)
 assert rec['desktop_name'].startswith("d77_private_") and rec['desktop_closed'] and rec['cleanup_ok'] and rec['returncode']==0 and not rec['observer_errors'] and not rec['timed_out']
def worker(d):
 desktop=private()
 assert os.environ['QA_ROOT']==str(d)
 candidate=ROOT/'临时/翼重制后端-20261216/exec'/sys.argv[1]/'Wingless.pck'
 assert sha(candidate)==json.loads((NEW/(sys.argv[1]+'.json')).read_bytes())['delta']['pck']
 game=v.GAME
 binary=d/'host';binary.mkdir()
 for file in [game/'Wingless.exe',*game.glob('*.dll')]:
  dest=binary/file.name
  if (HERE/'runtime'/file.name).is_file():
   orig=HERE/'runtime'/file.name
   assert sha(orig)==sha(file)
  else:
   orig=HERE/'runtime'/file.name
   orig.parent.mkdir(exist_ok=True)
   shutil.copyfile(file,orig)
  os.link(orig,dest)
 assert not candidate.samefile(game/'Wingless.pck')
 os.link(candidate,binary/'Wingless.pck')
 script=(NEW/'storage.gd').read_text('utf8')+'\n'+(NEW/'pictures.gd').read_text('utf8')
 (binary/'probe.gd').write_text(script,'utf8',newline='\n')
 (binary/'bootstrap.tscn').write_text('[gd_scene load_steps=2 format=3]\n[ext_resource type="Script" path="res://probe.gd" id="1"]\n[node name="Private" type="Node"]\nscript = ExtResource("1")\n','utf8')
 (binary/'override.cfg').write_text('[application]\nrun/main_scene="res://bootstrap.tscn"\n','utf8')
 seed=ROOT/'临时/翼重制后端-20261216/exec/base03/roaming'/v.PROFILE/'formal-saves-cleared/auto-02.a.save'
 profile=d/'roaming'/v.PROFILE/'formal-saves'
 profile.mkdir(parents=True)
 shutil.copyfile(seed,profile/'slot-20.a.save')
 cmd=[str(binary/'Wingless.exe'),'--headless','--audio-driver','Dummy','--log-file',str(d/'engine.log'),'--quit-after','650','--','private-backend']
 env={key:os.environ[key] for key in ['APPDATA','LOCALAPPDATA','TEMP','TMP','USERPROFILE','QA_ROOT']}
 with v.BASE['SLOT']['heavy_slot']() as seat:
  if not seat:raise RuntimeError("Windows seat unavailable")
  rec=v.BASE['LAUNCH']['run_private_observed'](cmd,binary,env,timeout=60)
 rec.update(pck=sha(candidate),probe=sha(binary/'probe.gd'),seed=sha(seed),launcher=desktop)
 emit(d/'terminal.json',rec)
 assert rec['desktop_name'].startswith('d77_private_') and rec['desktop_closed'] and rec['cleanup_ok'] and rec['returncode']==0 and not rec['observer_errors'] and not rec['timed_out']
 assert (d/'report.json').is_file()
 assert 'ERROR' not in (d/'engine.log').read_text('utf8',errors='replace')
if __name__=='__main__':
 import re
 assert __debug__ and re.fullmatch(r'r[0-9]+',sys.argv[1]) and re.fullmatch(r'[a-z][a-z0-9-]+',sys.argv[-1])
 folder=HERE/sys.argv[-1]
 if sys.argv[2]=='inside':
  try:worker(folder)
  except Exception:
   (folder/'error.txt').write_text(traceback.format_exc(),'utf8');raise
 else:
  folder.mkdir()
  launch(folder)
  current=json.loads((folder/'report.json').read_bytes())
  print(current['pictures'],flush=True)
  assert all(current['pictures'].values()) and len(current['pictures'])==9
  stable=json.loads((HERE/'candidate03/report.json').read_bytes())
  for item in ['single_scan_us']:
   assert len(current[item])==8
   del current[item],stable[item]
  del current['pictures']
  assert current==stable
