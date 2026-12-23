"""Compare repeated lossless renders, independent of process IDs and boot time."""
from take_evidence import rows
from paths import *
from stream import FF
import numpy as np,subprocess,re
def load(f):return json.loads(f.read_bytes())
def pcm(f):
    raw=subprocess.check_output([str(FF),'-v','error','-threads','1','-i',str(f/'master.mkv'),
      '-vn','-acodec','pcm_s32le','-f','s32le','-'],creationflags=subprocess.CREATE_NO_WINDOW)
    assert sha(raw)==load(f/'master.json')['pcm']['sha256']
    return np.frombuffer(raw,'<i4').reshape(-1,2)
def correlate(a,b,span=1300):
    # Compare strong signal windows every second, bipolar lag via FFT.
    # Positive lag means the test voice is later than the reference.
    z=[]
    for off in range(0,min(len(a),len(b))-48000,48000):
        x=a[off:off+48000,0].astype(float)
        y=b[off:off+48000,0].astype(float)
        if min(np.std(x),np.std(y))<2e5:continue
        c=np.fft.irfft(np.conjugate(np.fft.rfft(x,131072))*np.fft.rfft(y,131072),131072)
        lag=int(np.r_[c[-span:],c[:span+1]].argmax())-span
        if lag<0:x,y=x[-lag:],y[:lag]
        elif lag>0:x,y=x[:-lag],y[lag:]
        z.append([off//48000,lag,round(float(np.corrcoef(x,y)[0,1]),7)])
    return z
def check(name,assertions=False):
    assert re.fullmatch('[a-z0-9_-]+',name)
    base=LAB/'并发录制'/name
    release=None
    records=[]
    refs={}
    for f in sorted(base.glob('[0-9][0-9][0-9]')):
        receipt=load(f/'receipt.json')
        job=load(f/'job.json')
        if release is None:release=receipt['package']
        assert receipt['package']==release and digest(f/'timeline.jsonl')==receipt['timeline_sha256']
        key=job['entry']['chapter_id']
        del job['job_id']
        meta=load(f/'master.json')
        assert meta['native_pcm_exact'] and meta['native_rgb_exact']
        assert digest(f/'master.mkv')==meta['sha256']
        events=rows(f/'timeline.jsonl')
        sync=[r for r in events if r['event']=='mixer_boundary']
        start=meta['first_index']
        timeline=[[r['event'],r['frame']-start]for r in events if r['event']in
             ('audio_start','audio_end','dialogue','dialogue_fully_visible','line_complete','voice_playing','chapter_card')]
        if key not in refs:refs[key]=(job,f,meta,timeline)
        original,g,ref,refseq=refs[key]
        assert original==job
        exact=ref['pcm']==meta['pcm']
        visual=ref['rgb24_sha256']==meta['rgb24_sha256']
        timing=refseq==timeline
        rec={'take':f.name,'ref':g.name,'chapter':key,'frames':meta['frames'],'phase':start%16,
            'sync':sync,'rgb':visual,'pcm':exact,'events':timing,'timeline':timeline,
            'lags':[]if exact else correlate(pcm(g),pcm(f))}
        records.append(rec)
        print(f.name,meta['frames'],start%16,exact,visual,timing,rec['lags'][:2],flush=True)
    assert refs and len(records)>=len(refs)*2
    passed=all(r['rgb'] and r['pcm'] and r['events'] and len(r['sync'])==1 and r['sync'][0]['phase']==0 and
           0<=r['sync'][0]['waited']<=16 for r in records)
    save_json(QA/'repeat'/(name+'.json'),{'package':release,'tests':records,'pass':passed})
    if assertions:assert passed
if __name__=='__main__':check(sys.argv[1],'--strict'in sys.argv[2:])
