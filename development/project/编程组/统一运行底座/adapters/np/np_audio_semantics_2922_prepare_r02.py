"""Same-U NP audio component + existing process-scoped WASAPI capture.
Reads shared original/catalog bytes; does not touch user settings or savedata.
"""
from pathlib import Path
import hashlib,importlib.util,json,subprocess,sys,time
HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if(p/'Galgame.md').is_file())
G=ROOT/'工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组'
ASSETS=G.parent/'资源组/krkr素材库/np'
ORIGINAL=ROOT/'工程/涅布＊普拉斯/游戏本体'
CAPTURE=G/'工具/capture_ot_process_audio.py'
ENGINE=ROOT/'工具/krkrz/krkrz_20171225/tvpwin32.exe'
PINS={
 'bgm/np_bgm53a.ogg':'09fdce0e9bc0e80fdaf7e10f79d244172423155141993d99d5320711ce62ca2b',
 'bgm/np_bgm53b.ogg':'015ba819734d9a4c21d9679e2edb3273a665c3f12f86b34eb10de9add97f46ff',
 'voice/np_hiy30001.ogg':'8e3a73614da000d6171a82ca1fcf9db03eb31de1fb4f36297843daf0b545165c'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def storage(p):
 value=Path(p).resolve().as_posix();return'file://./'+value[0].lower()+value[2:]+'/'
def load_capture():
 spec=importlib.util.spec_from_file_location('np2922_existing_process_capture',CAPTURE);m=importlib.util.module_from_spec(spec);sys.modules[spec.name]=m;spec.loader.exec_module(m);return m
class AudioCaptureSidecar:
 def __init__(self,run):self.run=run;self.created=time.time();self.calls={};self.identity=None;self.errors=[];self.module=None
 def owned_identity(self):
  if self.identity:return self.identity
  import psutil
  match=[]
  for p in psutil.process_iter(['pid','name','create_time']):
   if (p.info['name']or'').lower()!='tvpwin32.exe'or p.info['create_time']<self.created-2:continue
   try:
    if any(str(self.run/'unified-config.tjs').lower() in a.lower()for a in p.cmdline()):match.append(p.pid)
   except(psutil.NoSuchProcess,psutil.AccessDenied):pass
  if len(match)>1:raise RuntimeError('ambiguous owned U process')
  if not match:return None
  self.module=load_capture();self.identity=self.module.query_process_identity(match[0]);return self.identity
 def poll(self):
  for name,duration in [('bgm',17.5),('voice',5.2)]:
   if name not in self.calls and(self.run/(name+'-request.txt')).is_file():
    ident=self.owned_identity()
    if ident is None:continue
    dest=self.run/('pcm-'+name);dest.mkdir(exist_ok=False)
    argv=[sys.executable,'-B','-X','utf8',str(CAPTURE),'--pid',str(ident.pid),'--creation-filetime',str(ident.creation_filetime),'--expected-image',str(ENGINE),'--out',str(dest),'--duration',str(duration),'--label','np2922-'+name,'--quiet']
    log=(dest/'capture.log').open('xb')
    p=subprocess.Popen(argv,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
    self.calls[name]=dict(process=p,log=log,argv=argv,dest=dest,started=time.time(),returncode=None)
    (self.run/(name+'-ready.txt')).write_text(str(ident.pid),'ascii')
   if name in self.calls:
    row=self.calls[name];rc=row['process'].poll()
    if rc is not None and row['returncode']is None:
     row['returncode']=rc;row['log'].close()
     marker=name+'-done.txt'if rc==0 else'capture-failed.txt'
     (self.run/marker).write_text(str(rc),'ascii')
 def finish_after_source(self,grace_seconds=8):
  deadline=time.time()+grace_seconds
  while any(r['process'].poll()is None for r in self.calls.values())and time.time()<deadline:
   self.poll();time.sleep(.05)
  for r in self.calls.values():
   if r['process'].poll()is None:r['process'].terminate();r['process'].wait(timeout=3);self.errors.append('owned capture helper exceeded grace')
  self.poll()
 def summary(self):
  return dict(schema='np2922-owned-process-capture/1',identity=self.identity.to_dict()if self.identity else None,
   captures=[dict(kind=n,returncode=r['process'].returncode,argv=r['argv'],output=str(r['dest']),receipts=[str(p)for p in r['dest'].glob('receipt*.json')])for n,r in self.calls.items()],
   cleanup_ok=not self.errors and all(r['process'].poll()is not None for r in self.calls.values()),protocol_errors=self.errors,backend_processes=[],
   no_default_endpoint_capture=True,no_user_volume_or_settings_change=True)
def sidecar_result(sidecar):return sidecar.summary()
def prepare(fresh_runtime_dir,request):
 run=Path(fresh_runtime_dir);run.mkdir(parents=True,exist_ok=True)
 resources=[]
 for arc,offset,size,rel in [('data05100.arc',0x73a83b6,116908,'bgm/np_bgm53a.ogg'),('data05100.arc',0x73c4c62,1603056,'bgm/np_bgm53b.ogg'),('data04300.arc',0x890,17245,'voice/np_hiy30001.ogg')]:
  path=ASSETS/rel;assert sha(path)==PINS[rel]
  with(ORIGINAL/arc).open('rb')as f:f.seek(offset);raw=f.read(size)
  assert raw[64:68]==b'OggS'and hashlib.sha256(raw[64:]).hexdigest()==PINS[rel]
  resources.append(dict(path=str(path),sha256=PINS[rel],bytes=path.stat().st_size,original_archive=arc,offset=offset,raw_bytes=size,raw_header_removed_bytes=64,original_payload_identical=True))
 table=G/'原作忠实层/NP/source-adapter/np_audio_event_sources.json';events=json.loads(table.read_text('utf-8'))['events']
 sources={}
 for name,event in [('bgm','np-bgi-1539-asuka-audio-v1_np_a01_a0_000250'),('voice','np-bgi-1539-asuka-audio-v1_np_a03_a0_001410')]:
  e=next(x for x in events if x['event_id']==event);src=ROOT/'工程/涅布＊普拉斯/解包/data01100.arc'/e['source_id'].removeprefix('np_')
  assert sha(src)==e['source_ref']['source_sha'];raw=src.read_bytes();start=e['source_ref']['source_offset'];end=start+e['source_ref']['length']
  assert hashlib.sha256(raw[start:end]).hexdigest()==e['span_sha256']
  sources[name]=dict(event_id=event,source_ref=e['source_ref'],span_sha256=e['span_sha256'],args=e['source_payload']['source_argument_values'])
 assert sources['bgm']['args']==[0,'bgm53A','bgm53B',1,110,0]and sources['voice']['args']==[0,'HIY30001',128,-1]
 request.update(sources=sources,assets=dict(a='bgm/np_bgm53a.ogg',b='bgm/np_bgm53b.ogg',voice='voice/np_hiy30001.ogg'),controlledConfig=dict(
  scope='explicit controlled source-memory fixture, NOT original IPL defaults or actual user settings',
  bgm=dict(scope='controlled_sandbox',master=128,secondary=128),
  voice96=dict(scope='controlled_sandbox',enable=True,words=[128,128,96,128,128,128,128]),
  voice128=dict(scope='controlled_sandbox',enable=True,words=[128,128,128,128,128,128,128])))
 (run/'audio-resource-and-source-pins.json').write_text(json.dumps(dict(resources=resources,sources=sources,settings_scope=request['controlledConfig']['scope'],game_or_media_copied_bytes=0),ensure_ascii=False,indent=2),'utf-8')
 return dict(request=request,resourceRoots=dict(npAudioAssets=str(ASSETS),npAudioCode=str(HERE),npAudioRun=str(run)),width=1280,height=720,timeoutMs=35000,sidecar=AudioCaptureSidecar(run))
