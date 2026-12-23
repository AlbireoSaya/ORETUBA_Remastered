"""Check released preview timing from independently decoded frames and waveform.
Only tests require NumPy. No screenshots or raw audio retained.
"""
from segments import *
import numpy as np

def audio(path):
    data=tool('-threads','1','-i',path,'-map','0:a:0','-c:a','pcm_f32le','-f','f32le','-',timeout=420)
    return np.frombuffer(data,'<f4').reshape((-1,2))

def luma(path):
    # Decode sequentially without seeking and compare each chapter against that timeline.
    filt='scale=64:48:flags=area:out_range=full:out_color_matrix=bt709,format=gray'
    data=tool('-threads','3','-i',path,'-map','0:v:0','-vf',filt,'-c:v','rawvideo','-pix_fmt','gray',
              '-threads','1','-fps_mode','passthrough','-f','rawvideo','-',timeout=950)
    return np.frombuffer(data,'u1').reshape((-1,48,64))

def correlate(a,b):
    qa=a[:,0];qb=b[:,0]
    size=2**((len(qa)*2-1).bit_length())
    a64=qa.astype('f8');b64=qb.astype('f8')
    xy=np.fft.irfft(np.fft.rfft(a64,n=size)*np.conj(np.fft.rfft(b64,n=size)),n=size)
    idx=np.argmax(np.concatenate([xy[-2000:],xy[:2001]]))
    return int(idx-2000),round(float(xy[0]/(np.linalg.norm(a64)*np.linalg.norm(b64))),6)

def compare_mix(raw,mix):
    n=len(raw)
    assert abs(len(mix)-n)<=1024
    samples=min(n,len(mix))
    offsets=[]
    for lo in range(0,samples-48000,48000*4):
        hi=min(lo+48000*3,samples)
        a=raw[lo:hi];b=mix[lo:hi]
        if np.mean(a[:,0]**2)<1e-6:continue
        offsets.append(correlate(a,b))
    if not offsets:raise ValueError('No active audio windows')
    return {'padding':len(mix)-n,'windows':len(offsets),'max_gap':max(abs(t[0]) for t in offsets),
        'median_gap':float(np.median([t[0] for t in offsets])),
        'min_correlation':min(t[1] for t in offsets),
        'median_correlation':float(np.median([t[1] for t in offsets]))}

def compare_views(raw,preview):
    assert len(raw)==len(preview)
    delta=np.zeros(len(raw)-1)
    for i in range(0,len(delta),256):
        j=min(i+256,len(delta))
        delta[i:j]=np.mean(np.abs(raw[i+1:j+1].astype('i2')-raw[i:j]),axis=(1,2))
    centers=np.arange(2,len(raw)-2)
    motion=np.maximum(delta[centers-1],delta[centers])
    idx=centers[np.argsort(motion)[-min(400,len(centers)):]]
    err=[round(float(np.mean(np.abs(raw[idx+i].astype('i2')-preview[idx]))),5) for i in range(-2,3)]
    return {'frames':len(raw),'mae_at_shifts':err,'best_frame_lag':int(np.argmin(err))-2,
        'first_mae':round(float(np.mean(np.abs(raw[0].astype('i2')-preview[0]))),5),
        'last_mae':round(float(np.mean(np.abs(raw[-1].astype('i2')-preview[-1]))),5)}

def audit(tag,folder):
    lower_priority()
    doc=load(folder/'chapters/chapters.json')
    master=regular(folder/'master.mkv',folder)
    assert digest(master)==doc['master']
    raw=audio(master); frames=luma(master)
    assert len(frames)==doc['frames'] and len(raw)==len(frames)*800
    results=[]
    for seg in doc['segments']:
        f=regular(folder/'chapters'/seg['file'],folder)
        assert digest(f)==seg['sha256']
        start,end=seg['relative_frames']
        stat={'span':[start,end],'audio':compare_mix(raw[start*800:end*800],audio(f)),
              'video':compare_views(frames[start:end],luma(f))}
        print(stat,flush=True)
        results.append(stat)
    save_json(QA/(tag+'.alignment.json'),{'master':doc['master'],'segments':results})
    for row in results:
        assert row['audio']['max_gap']<=3 and row['audio']['median_correlation']>.99
        assert row['video']['best_frame_lag']==0
if __name__=='__main__':audit(sys.argv[1],LAB/'并发录制'/sys.argv[2])
