"""Tie a wall-clock input to its gallery transition and to the running audio bus."""
from checks import *
import wave

def analyze(tag,final=True):
    rec=receipt(tag,False)
    timing=rec['details']['daily']
    assert rec['mode']=='perf' and 'archive' in rec['launch']['case'].split(',')
    assert timing['dropped']==0 and timing['mix_rate']==44100
    # Only the two eye tables can evolve after this test. Bind all three poses
    # and their closed-eye donors individually, and all executable dependencies.
    prior=read(T/tag/'result.json')['after']
    now=guard.source() if final else prior
    assert set(prior)==set(now)
    keys=['portrait:asu02','portrait:asu02a','portrait:asu02b']
    exceptions={}
    for key in sorted(now):
        if prior[key]==now[key]:continue
        assert key in ['motion/portraits/index.json','motion/cg/index.json'],key
        from delta import saved
        a=read(saved(prior[key],key))
        b=read(PROJ/key)
        if 'portraits' in key:
            donors=read(PROJ/'motion/faces/lids.json')
            required=set(keys)|{donors[k][0] for k in keys if k in donors}
            choose=lambda values:{r['id']:r for r in values['portraits'] if r['id'] in required}
            assert choose(a)==choose(b) and choose(a).keys()==required
        exceptions[key]=dict(before=prior[key],after=now[key])
    trace=timing['trace']
    assert all(x['audio']['voice_id']=='ASU1159' and x['audio']['playing'] and x['audio']['active'] for x in trace)
    assert all(abs(x['audio']['elapsed']-x['t'])<=1e-6 and abs(x['audio']['mouth']-x['mouth'])<=1e-6 for x in trace)
    assert all(p['t']<q['t'] and p['mix_frames']<=q['mix_frames'] for p,q in zip(trace,trace[1:]))
    goal=[i for i in range(1,len(trace)) if trace[i-1]['goal']!=trace[i]['goal']]
    cut=[i for i in range(1,len(trace)) if trace[i-1]['shown']!=trace[i]['shown']]
    assert len(goal)==len(cut)==2
    manual,auto=timing['events']
    assert manual['key']=='Tab' and auto['key']=='A' and auto['auto'] and manual['wait']==.15
    steps=[]
    for j,(g,k) in enumerate(zip(goal,cut)):
        prev=trace[g-1]
        start=trace[g]
        end=trace[k]
        assert not prev['wait'] and start['goal']==keys[j+1] and end['shown']==keys[j+1]
        assert all(x['shown']==keys[j] and x['wait']>0 for x in trace[g:k])
        assert all(x['goal']==keys[j+1] for x in trace[g:k+1])
        t0=manual['t'] if j==0 else start['t']
        if j: assert start['t']-auto['t']>=4 and prev['t']-auto['t']<4
        assert trace[k-1]['t']-t0<.15 and end['t']-t0>=.149999
        assert all(abs((x['t']-t0)+x['wait']-.15)<1e-5 for x in trace[g:k])
        steps.append(dict(key='Auto' if j else 'Tab',prior=keys[j],goal=keys[j+1],pending_frame=g,target_frame=k,
            manual_dispatch_us=manual['input_us'] if not j else None,dispatch_frame_us=start['us']-prev['us'],
            elapsed_motion_ms=(end['t']-t0)*1e3,last_old_ms=(trace[k-1]['t']-t0)*1e3,
            wall_us=end['us']-(prev['us'] if j else manual['us']),mouth=[x['mouth'] for x in trace[g:k+1]]))
    src=PROJ/'actor/voice/asuka.wav'
    with wave.open(str(src),'rb') as f:
        assert (f.getnchannels(),f.getframerate(),f.getsampwidth())==(1,44100,2)
        original=np.frombuffer(f.readframes(f.getnframes()),'<i2')/32768.
    capture=T/tag/'master.f32'
    wave_data=np.fromfile(capture,'<f4').reshape(-1,2).mean(axis=1)
    assert len(wave_data)==trace[-1]['mix_frames']
    def level(x):
        return np.sqrt(np.mean(x[:len(x)//441*441].reshape(-1,441)**2,axis=1))
    r,s=level(original),level(wave_data)
    fits=[]
    for a,end in [(30,825),(160,255),(733,841)]:
        b=min(end,len(s)-15)
        assert b-a>=40
        score,offset=max((float(np.corrcoef(s[a+i:b+i],r[a:b])[0,1]),i*10) for i in range(-15,15))
        assert score>.99 and abs(offset)<=10
        fits.append(dict(range_ms=[10*a,10*b],block_ms=10,best_ms=offset,rms_correlation=score,full_range=b==end))
    drift=len(wave_data)/44100-trace[-1]['t']
    complete=all(f['full_range'] for f in fits) and abs(drift)<0.1
    assert prior['actor/voice/asuka.wav']==sha(src)
    return dict(tag=tag,checked_against_final=final,other_data=exceptions,mix=sha(capture),reference=sha(src),samples=len(wave_data),
        checks=fits,changes=steps,frames=len(trace),dropped=timing['dropped'],last_t=trace[-1]['t'],
        end_drift_seconds=drift,complete_timing=complete)

if __name__=='__main__':
    print(analyze(sys.argv[1]))
