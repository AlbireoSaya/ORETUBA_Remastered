"""Verify the actual master bus, MovieWriter and the single multiplexed preview."""
import json,re,subprocess,wave
import numpy as np
from PIL import Image
from 立绘实机 import E, T, WAV, PROJECT, digest, write

RATE=44100
BLOCK=441  # non-overlapping 10 ms RMS windows

def source():
    with wave.open(str(WAV),'rb') as fp:
        assert (fp.getnframes(),fp.getnchannels(),fp.getframerate(),fp.getsampwidth())==(551250,1,RATE,2)
        return np.frombuffer(fp.readframes(551250),'<i2').astype(float)/32768.

def decode(file,channels=1):
    cmd=['ffmpeg','-hide_banner','-v','error','-i',str(file),'-map','0:a:0','-ac',str(channels),'-ar',str(RATE),'-f','f32le','pipe:1']
    arr=subprocess.check_output(cmd,creationflags=subprocess.CREATE_NO_WINDOW)
    return np.frombuffer(arr,dtype='<f4').astype(float).reshape(-1,channels).mean(axis=1)

def rms(x):
    v=x[:len(x)//BLOCK*BLOCK].reshape(-1,BLOCK)
    return np.sqrt(np.mean(v*v,axis=1))

def fit(render,ref,lo,hi):
    # A Pearson coefficient measures the time course even if the mixer scales
    # amplitude or converts channel layout. Only compare overlapping samples.
    aa,bb=rms(render),rms(ref)
    def score(i):
        a=aa[max(i,0):]
        b=bb[max(0,-i):]
        n=min(len(a),len(b))
        if n<80 or a[:n].std()==0 or b[:n].std()==0:return -1
        return float(np.corrcoef(a[:n],b[:n])[0,1])
    strength,offset=max((score(i),i) for i in range(lo,hi+1))
    return {'offset_ms':10*offset,'correlation':strength}

def verify_bus(folder,d):
    assert d['mix_rate']==RATE and d['dropped']==0 and d['voice_cached_active']
    assert not d['voice_cached_before'] and not d['voice_cached_after'] and d['foreground_freed']
    rendered=folder/'master.f32'
    arr=np.fromfile(rendered,dtype='<f4').reshape(-1,2)
    mono=arr.mean(axis=1,dtype=float)
    assert np.isfinite(mono).all() and np.max(np.abs(mono))>0.02
    source_pcm=source()
    start,exit_frame=int(d['replay_frame']),int(d['exit_frame'])
    result=fit(mono[:start],source_pcm,0,170)
    log=np.array(d['voice_log'])
    t=log[:,0]
    active=log[:,4].astype(bool)&(t>0.7)&(t<10.4)
    clock_skew=log[active,5]/RATE-t[active]
    mix_skew=log[active,2]-log[active,1]
    offset_s=result['offset_ms']/1000
    quiet=mono[round((offset_s+12.6)*RATE):start]
    last=mono[exit_frame+int(0.22*RATE):]
    restart=mono[start:exit_frame]
    assert len(quiet)>RATE and len(last)>RATE*.12
    result.update(capture_sha256=digest(rendered),duration_s=len(mono)/RATE,format='f32le stereo',sample_rate=RATE,
        master_peak=float(np.max(np.abs(mono))),after_loop_peak=float(np.max(np.abs(quiet))),
        on_replay_peak=float(np.max(np.abs(restart))),after_exit_peak=float(np.max(np.abs(last))),
        after_exit_duration_s=len(last)/RATE,audio_samples=len(mono),first_pass_silent_span_s=len(quiet)/RATE,
        timeline_offset_ms=float(np.median(clock_skew)*1000),
        audio_vs_timeline_ms=float((offset_s-np.median(clock_skew))*1000),
        position_p95_ms=float(np.quantile(abs(mix_skew),.95)*1000),
        energy_10ms=np.round(rms(mono),6).tolist())
    print('Master bus',{k:v for k,v in result.items() if k!='energy_10ms'})
    assert result['correlation']>.88 and result['on_replay_peak']>.005
    assert result['after_loop_peak']<1e-5 and result['after_exit_peak']<1e-5
    write(E/'引擎声音.json',result)

def verify_native(folder,events):
    raw=folder/'stills/view.wav'
    # MovieWriter supplies stereo PCM. Average L/R explicitly to avoid the
    # sqrt(2) gain of the default stereo-to-mono downmix.
    mono=decode(raw,2)
    def frame(index):
        return int(re.search(r'MovieWriter: Frame (\d+)',events[index]['window']['title'])[1])
    enter=frame(0)/12
    mute=frame(8)/12
    resume=frame(10)/12
    leave=frame(12)/12
    tail=mono[int((leave+.22)*RATE):]
    assert len(tail)>RATE*.1
    stats=fit(mono[:int(mute*RATE)],source(),round((enter-.3)*100),round((enter+.3)*100))
    paused=mono[round((mute+.22)*RATE):round(resume*RATE)]
    replay=mono[round(resume*RATE):round(leave*RATE)]
    assert len(paused)>RATE*.1 and len(replay)>RATE*1.2
    stats.update(frame_enter=frame(0),frame_leave=frame(12),peak=float(max(abs(mono))),sha256=digest(raw),
        mute_frame=frame(8),resume_frame=frame(10),mute_peak=float(max(abs(paused))),replay_peak=float(max(abs(replay))),
        post_exit_peak=float(max(abs(tail))),duration_s=len(mono)/RATE,energy_10ms=np.round(rms(mono),6).tolist())
    print('MovieWriter wav',{k:v for k,v in stats.items() if k!='energy_10ms'})
    assert stats['correlation']>.80 and stats['peak']>.01 and stats['post_exit_peak']<.0001
    assert stats['mute_peak']<.0001 and stats['replay_peak']>.005
    write(E/'实包声音.json',stats)

def compare_speech(folder,speech,hashes,base,file):
    def rgb(n):
        with Image.open(folder/(n+'.png')) as p:return np.asarray(p.convert('RGB'))
    curve=(PROJECT/'actor/voice/asuka_curve.gd').read_text('utf8')
    levels=np.array([float(k) for k in re.findall(r'\d+\.\d+',curve)])
    assert len(levels)==1251 and len(speech)==750
    expected=np.interp(np.arange(750)/60,np.arange(len(levels))/100,levels)
    mouth=np.array([row[1] for row in speech])
    err=float(np.max(abs(expected-mouth)))
    assert err<0.0001,err
    assert [n for n in range(750) if hashes[n]!=base[n]]==np.flatnonzero(mouth>1e-6).tolist()
    matches=[]
    for p in sorted(folder.glob('voice-*.png')):
        f=int(p.stem[6:])
        label='%04d'%f
        enabled=rgb(p.stem)
        disabled=rgb(('frame-' if 300<=f<=330 or 600<=f<=630 else 'quiet-')+label)
        import hashlib
        assert hashlib.sha256(enabled).hexdigest()==hashes[f],f
        assert hashlib.sha256(disabled).hexdigest()==base[f],f
        diff=np.any(enabled!=disabled,axis=2)
        y,x=np.where(diff)
        if len(x):
            assert x.min()>=645 and x.max()<797 and y.min()>=315 and y.max()<395
        assert not len(x) or mouth[f]>0
        matches.append(dict(frame=f,mouth=mouth[f],different=int(diff.sum()),bounds_xyxy=None if not len(x)
            else [int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)]))
    assert len(matches)==19 and sum(bool(row['different']) for row in matches)>=9
    expressions={}
    for exp in range(3):
        samples=[rgb('mouth-%d-%d'%(exp,k)) for k in (0,50,100)]
        deltas=[np.any(a!=b,axis=2) for a,b in zip(samples,samples[1:])]
        changes=[int(q.sum()) for q in deltas]
        assert min(changes)>10
        for q in deltas:
            q[315:395,645:797]=False
            assert not q.any()
        expressions[exp]=changes
    ref=source()
    audio=decode(file)
    assert abs(len(audio)/RATE-12.5)<.04
    stats=fit(audio[:len(ref)],ref,-30,30)
    assert stats['correlation']>.99 and abs(stats['offset_ms'])<=10,stats
    write(E/'口型核对.json',dict(expected_hz=100,max_aperture_error=err,frames=len(mouth),
        active=int((mouth>1e-6).sum()),epsilon=1e-6,samples=matches,forced_levels=[0,.5,1],expression_deltas=expressions,
        preview_audio=stats,decoded_audio_samples=len(audio)))

