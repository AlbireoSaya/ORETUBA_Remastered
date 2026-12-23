"""Owned source-order Wave/BackF consumer. No game is launched by prepare."""
from pathlib import Path
import hashlib,importlib.util,json,re,sys
HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if(p/'Galgame.md').is_file())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def storage(p):
 s=Path(p).resolve().as_posix();return 'file://./'+s[0].lower()+s[2:]
def prepare(run_dir,request):
 run_dir=Path(run_dir).resolve();run_dir.mkdir(parents=True,exist_ok=True)
 if request.get('scenario')!='source_wave_family' or request.get('semanticWord66')!=1:raise ValueError('explicit controlled WORD66=1/source-wave-family required')
 pins=json.loads((HERE/'wave-files-r03.json').read_text(encoding='utf-8'))
 for row in pins['files']:
  if sha(HERE/row['path'])!=row['sha256']:raise ValueError('NP wave source drift: '+row['path'])
 exe=Path(request['backendExe']).resolve()
 if sha(exe)!=request['backendSha256']:raise ValueError('NP wave binary pin mismatch')
 run_id=request.get('runId',run_dir.name)
 if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',run_id):raise ValueError('safe runId required')
 parent=run_dir/'retained';parent.mkdir();(parent/'inbox').mkdir()
 pythonw=Path(sys.executable).with_name('pythonw.exe')
 if not pythonw.is_file():raise FileNotFoundError(pythonw)
 bootstrap=HERE/'backend/runtime-input-bootstrap-r02.json'
 values={'attempt_id':run_id,'backend_exe':exe.as_posix(),'python_exe':pythonw.as_posix(),'client_script':(HERE/'transport/io_client.py').as_posix(),'session_parent':parent.as_posix(),'inbox_dir':(parent/'inbox').as_posix(),'bootstrap_pin':bootstrap.as_posix(),'bootstrap_pin_sha256':sha(bootstrap),'startup_timeout_ms':45000,'call_timeout_ms':20000,'close_timeout_ms':15000,'semantic_services':True,'semantic_byte66':1}
 config=run_dir/'np_wave_config.tjs'
 with config.open('x',encoding='utf-8')as f:f.write('global.NPRetainedBackendConfig = %[\n'+',\n'.join(json.dumps(k,ensure_ascii=False)+' => '+json.dumps(v,ensure_ascii=False)for k,v in values.items())+'\n];\n')
 spec=importlib.util.spec_from_file_location('np_wave_stdio',HERE/'transport/stdio_host.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
 sidecar=module.RetainedStdioHostR05(parent,exe,bootstrap,sha(bootstrap),semantic_services=True)
 return {'request':dict(request,runId=run_id,backendConfig=storage(config)),'resourceRoots':{'npRuntime':storage(HERE/'runtime')},'width':1280,'height':720,'timeoutMs':70000,'sidecar':sidecar}
def sidecar_result(sidecar):return sidecar.summary()
