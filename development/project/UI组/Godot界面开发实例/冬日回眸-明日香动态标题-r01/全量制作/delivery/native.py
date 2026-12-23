"""Exercise the installed EXE without a sample driver or an input desktop."""
from compose import *
from seat import guard,launch_private,validate_base
from types import SimpleNamespace
from retain import verify
import numpy as np
import math
from PIL import Image
from movie import audio

# Real keys will only be posted to the PID and HWND created on the private desktop by the guard.
ACTIONS=['1.60:key=0x4c','1.60:key=0x48','0.60:key=0x52','12.40:key=0x20','0.55:key=0x09']
ACTIONS+=['0.31:key=0xbe']*9
ACTIONS+=['0.63:key=0x20','0.64:key=0x09','2.40:key=0x56','0.85:key=0x1b','0.75:key=0x55',
          '0.75:key=0x0d','0.97:key=0x1b','1.00:mark','0.30:close']

def validate(mode):
    assert mode=='native'
    verify()
    assert (T/'installation.json').is_file() and guard.app_idle()
    installation=read(T/'installation.json')
    assert installation['inputs']==guard.source() and guard.PROJECT==SRC
    assert installation['windows']=={p.name:sha(p) for p in WIN.iterdir()}
    assert not (WIN/'override.cfg').exists() and not (SRC/'override.cfg').exists()
    guard.BASELINE={'project/'+k:v for k,v in installation['inputs'].items()}
    validate_base(mode)

def launch(cmd,cwd,env,**kw):
    assert env['ASUKA_CASE']=='native' and cwd==WIN and cmd[0]==str(WIN/'AsukaMotion.exe')
    assert '--script' not in cmd and '--path' not in cmd and 'Dummy' in cmd and 'WINGS_EDITOR_INPUTS' not in env
    out=Path(env['ASUKA_OUTPUT'])
    stills=out/'stills'
    stills.mkdir()
    actual=cmd+['--write-movie',str(stills/'view.png'),'--resolution','960x720','--fixed-fps','60','--max-fps','60']
    dump(out/'actual.json',dict(cmd=actual,guard=sha(S/'工具/十四景运行.py'),launcher=sha(Path(__file__)),
        case='native',receipt=sha(T/'installation.json')))
    return launch_private(actual,cwd,env,**kw)

def run(label):
    guard.PROJECT=SRC
    guard.validate_base=validate
    guard.LAUNCH['run_private_observed']=launch
    guard.run(SimpleNamespace(mode='native',label=label,actions=ACTIONS,capture=False,frames=0,scenes='',cases='native',
        timeout=150,verified='',script=''))
    result=read(T/label/'result.json')
    assert result['source_unchanged'] and result['package']==read(T/'installation.json')['windows']
    assert len(result['events'])==len(ACTIONS) and all(e['action']==q.split(':',1)[1] for e,q in zip(result['events'],ACTIONS))

def meter(x):
    return np.sqrt(np.mean(x[:len(x)//441*441].reshape(-1,441)**2,axis=1))

def inspect(label):
    d=T/label
    stills=d/'stills'
    result=read(d/'result.json')
    ev=result['events']
    ids=[int(re.search(r'MovieWriter: Frame (\d+)',e['window']['title'])[1]) for e in ev]
    paths=sorted(stills.glob('view*.png'))
    assert all(p.name==f'view{n:08d}.png' for n,p in enumerate(paths))
    print('total',len(paths),'keys',list(zip([e['action'] for e in ev],ids)))
    assert len(paths)>=ids[-1] and len({e['window']['hwnd'] for e in ev})==1
    records=[]
    last=None
    for n,p in enumerate(paths):
        data=np.asarray(Image.open(p).convert('RGB'),dtype=np.int16)
        h,w=data.shape[:2]
        region=data[h//3:h*9//10,w//4:w*3//4]
        diff=float(np.mean(abs(region-last))) if last is not None else 0.0
        records.append([n,round(diff,5),sha(p)])
        last=region
    native_wav=stills/'view.wav'
    clip=audio(native_wav)
    original=audio(PROJ/'motion/voices/ai.ogg')
    # Use the first replay up to the pause. The first two frames may contain leftover samples.
    start=ids[2]
    stop=ids[3]
    assert stop-start>=50
    selected=meter(clip[:round(stop/60*44100)])
    ref=meter(original)
    fits=[]
    for i in range(round(start*100/60)-12,round(start*100/60)+13):
        data=selected[i:]
        n=min(len(data),len(ref))
        if n>70 and data[:n].std()>0 and ref[:n].std()>0:
            fits.append((float(np.corrcoef(data[3:n],ref[3:n])[0,1]),10*i))
    corr,offset=max(fits)
    pause=clip[round((ids[3]/60+.11)*44100):round((ids[14]/60-.03)*44100)]
    mute=clip[round((ids[16]/60+.11)*44100):]
    fit=dict(correlation=corr,delay_ms=offset-1000*start/60,source=sha(PROJ/'motion/voices/ai.ogg'),
        peak=float(np.abs(clip).max()),wav=sha(native_wav),pause_peak=float(np.abs(pause).max()),
        silence_peak=float(np.abs(mute).max()),sample_rate=44100,samples=len(clip),duration=len(clip)/44100)
    paused_cut=[i for i,delta,_ in records if ids[4]+1<=i<ids[14] and delta>8.0]
    live_cut=[i for i,delta,_ in records if ids[15]+1<=i<ids[16] and delta>8.0]
    dump(d/'native-pixels.json',dict(events=ids,rows=records,fit=fit,paused=paused_cut,realtime=live_cut))
    print('fit',fit,'largest',[(x[0],x[1]) for x in records if x[1]>5.0][:35])
    assert corr>.87 and abs(fit['delay_ms'])<55 and fit['pause_peak']<0.0001 and fit['silence_peak']<0.0001
    assert len(paused_cut)==len(live_cut)==1
    assert ids[12]<paused_cut[0] and abs(paused_cut[0]-ids[13])<=2
    assert 8<=live_cut[0]-ids[15]<=10

if __name__=='__main__':
    a=sys.argv
    assert len(a)==3 and a[1] in ('run','inspect') and re.fullmatch('[a-z0-9][-a-z0-9_]{0,48}',a[2])
    if a[1]=='run':run(a[2])
    inspect(a[2])

