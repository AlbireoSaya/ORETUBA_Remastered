"""After activation only: exercise the private new HWND, use the signed r2 readback."""
from review import *
import subprocess
import native
import numpy as np

# Delays are real seconds for MovieWriter's PNG output. Check the actual
# simulated frame numbers and the WAV independently after the run.
ACTIONS=['1.6:key=0x4c','1.6:key=0x48','0.6:key=0x52','26.0:key=0x20','0.60:key=0x09']
ACTIONS+=['0.36:key=0xbe']*9
ACTIONS+=['0.7:key=0x20','0.7:key=0x09','6.9:key=0x56','2.9:key=0x1b','1.8:key=0x55',
          '1.8:key=0x0d','1.8:key=0x1b','1.8:mark','0.30:close']
def validate(mode):
    assert mode=='native' and guard.app_idle() and not sys.flags.optimize
    details=read(U/'installation.json')
    assert guard.PROJECT==SRC and guard.source()==details['inputs']
    assert details['windows']=={p.name:sha(p) for p in WIN.iterdir()}
    assert sha(M/'冻结清单.sha256')==details['runtime'] and details['package']==sha(BASE_PACK)
    assert details['previous']==PACK_PIN and sha(BASE_ASSETS)==ASSET_PIN
    assert not (WIN/'override.cfg').exists() and not (SRC/'override.cfg').exists()
    guard.BASELINE={'project/'+k:v for k,v in details['inputs'].items()}
    validate_base(mode)
def launch(cmd,cwd,env,**kw):
    assert env['ASUKA_CASE']=='native' and cwd==WIN and cmd[0]==str(WIN/'AsukaMotion.exe')
    assert '--script' not in cmd and '--path' not in cmd and 'Dummy' in cmd and 'WINGS_EDITOR_INPUTS' not in env
    out=Path(env['ASUKA_OUTPUT'])
    assert out.parent==U and out.resolve()==out
    stills=out/'stills'
    stills.mkdir()
    actual=cmd+['--write-movie',str(stills/'view.png'),'--resolution','1080x810','--fixed-fps','60','--max-fps','60']
    dump(out/'actual.json',dict(cmd=actual,guard=sha(S/'工具/十四景运行.py'),launcher=sha(Path(__file__)),actions=ACTIONS,
         case='native',receipt=sha(U/'installation.json'),inspector=sha(Path(native.__file__))))
    return launch_private(actual,cwd,env,**kw)
def run(label):
    assert re.fullmatch(r'native[0-9]+',label) and not (U/label).exists()
    assert sha(Path(native.__file__))==manifest_rows(C/'验证清单.sha256')['全量制作/delivery/native.py']
    assert guard.app_idle()
    guard.PROJECT=SRC
    guard.TEMP=U
    guard.HOST=U/'sdk'
    guard.validate_base=validate
    guard.LAUNCH['run_private_observed']=launch
    guard.run(SimpleNamespace(mode='native',label=label,actions=ACTIONS,capture=False,frames=0,scenes='',cases='native',
        timeout=180,verified='',script=''))
    d=U/label
    result=read(d/'result.json')
    assert not result['errors'] and result['source_unchanged'] and result['package']==read(U/'installation.json')['windows']
    assert len(result['events'])==len(ACTIONS) and all(e['action']==q.split(':',1)[1] for e,q in zip(result['events'],ACTIONS))
    assert all(x['window']['client']==[1080,810] for x in result['events'])
    native.T=U
    native.PROJ=SRC
    native.inspect(label)
    ff=native.audio.__globals__['FF']
    wav=d/'stills/view.wav'
    stream=subprocess.check_output([ff,'-loglevel','error','-i',str(wav),'-map','0:a:0','-f','f32le','-'],creationflags=subprocess.CREATE_NO_WINDOW)
    channels=np.frombuffer(stream,dtype='<f4').reshape(-1,2)
    assert len(channels)>44100 and np.isfinite(channels).all() and np.abs(channels).max()<=1.0
    dump(d/'channels.json',dict(file=sha(wav),frames=len(channels),peaks=np.abs(channels).max(axis=0).tolist(),
        difference=float(np.abs(channels[:,0]-channels[:,1]).max()),inspector=sha(d/'native-pixels.json')))
if __name__=='__main__':run(sys.argv[1])

