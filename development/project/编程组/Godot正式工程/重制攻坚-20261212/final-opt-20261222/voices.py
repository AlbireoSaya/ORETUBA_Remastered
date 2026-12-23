"""Pack only already dubbed OTV VOICE.AWB. Music and SFX keep exact PCM loop points."""
from paths import *
from collections import defaultdict,Counter
from concurrent.futures import ThreadPoolExecutor
import numpy as np, subprocess, struct, time
FF=shutil.which('ffmpeg')
def codec(data,args):
    return subprocess.run([FF,'-nostdin','-v','error','-threads','1','-i','pipe:0','-map_metadata','-1',
                           '-threads','1',*args,'pipe:1'],input=data,check=True,stdout=subprocess.PIPE,
                          creationflags=subprocess.CREATE_NO_WINDOW).stdout

def process(k):
    data=(SRC/k).read_bytes()
    pin=sha(data)
    assert pin==Path(k).stem
    assert data[:4]==b'RIFF' and data[8:16]==b'WAVEfmt ' and data[36:40]==b'data'
    fmt,ch,hz=struct.unpack_from('<HHI',data,20)
    if (fmt,ch,hz)!=(1,1,22050) or data[34]!=32:return k,{'keep':'layout'}
    x=np.frombuffer(data[44:],'<i4').astype('float64')/2147483648.0
    raw=codec(data,['-bitexact','-c:a','libvorbis','-q:a','10','-f','ogg'])
    pcm=codec(raw,['-f','f32le'])
    y=np.frombuffer(pcm,'<f4').astype('float64')
    frames=x.size
    info={'frames':frames,'rate':hz,'original':len(data),'encoded':len(raw),'decoded':y.size}
    pos=raw.rfind(b'OggS')
    if pos<0 or struct.unpack_from('<q',raw,pos+6)[0]!=frames or y.size!=frames or not np.isfinite(y).all():
        return k,dict(info,keep='samples')
    energy=(x*x).sum()
    if energy<1e-10:return k,dict(info,keep='silent')
    err=((x-y)**2).sum()
    snr=float(10*np.log10(energy/max(1e-20,err)))
    corr=float(np.corrcoef(x,y)[0,1])
    gain=float(10*np.log10((y*y).sum()/energy))
    peak=float(max(abs(y.min()),abs(y.max())))
    clip=int(np.count_nonzero(np.abs(y)>1.0))
    info.update(snr=snr,corr=corr,gain=gain,peak=peak,clip=clip)
    if not (snr>=30 and corr>=.9995 and abs(gain)<.1 and peak<=1.015 and clip<=max(1,frames//10000)
            and len(raw)<len(data)*.35):
        return k,dict(info,keep='quality')
    out=(GAME/k).with_suffix('.ogg')
    assert not (SRC/Path(k).with_suffix('.ogg')).exists()
    safe_write(out,raw)
    return k,dict(info,sha=sha(raw))

def main():
    check_root()
    lower_priority()
    assert FF
    aliases=defaultdict(set)
    records=json.loads((SRC/'formal_data/media-resources.json').read_bytes())['assets']
    for a in records:
        f=a.get('files',{}).get('main','')
        if f.endswith('.wav'):
            assert f.startswith('res://media/') and '..' not in f
            aliases['formal_data/'+f[6:]].add((a['reference']['source'],a['reference']['asset_key'].split('::')[0]))
    source=json.loads((QA/'source.json').read_bytes())
    assert set(aliases)=={k for k in source if k.endswith('.wav')}
    candidates=sorted(k for k,v in aliases.items() if v=={('OTV','VOICE.AWB')})
    assert len(candidates)==1386
    log=QA/'voices.ndjson'
    done={}
    if log.exists():
        done=dict(json.loads(line) for line in log.read_bytes().splitlines())
        for k,r in done.items():
            if 'sha' in r: assert digest((GAME/k).with_suffix('.ogg'))==r['sha']
    with log.open('a',encoding='utf8') as f,ThreadPoolExecutor(2) as ex:
        for k,rec in ex.map(process,[k for k in candidates if k not in done],buffersize=8):
            f.write(json.dumps([k,rec],allow_nan=False,separators=(',',':'))+'\n')
            f.flush()
            done[k]=rec
            if len(done)%250==0:print(len(done),Counter(v.get('keep','vorbis') for v in done.values()),flush=True)
    assert set(done)==set(candidates)
    print(Counter(v.get('keep','vorbis') for v in done.values()),sum(v['original']-v['encoded']for v in done.values() if 'sha' in v))
    save_json(QA/'voices.json',done)

if __name__=='__main__': main()
