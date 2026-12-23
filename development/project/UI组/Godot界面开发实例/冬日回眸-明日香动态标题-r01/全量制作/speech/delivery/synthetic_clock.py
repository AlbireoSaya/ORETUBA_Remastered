"""Audio bus with the output cursor path explicitly simulated on Dummy, never a device test."""
from evidence import *
import numpy as np
import wave

def check(path,key):
    with wave.open(str(SRC/'actor/voice/asuka.wav'),'rb') as f:
        assert (f.getframerate(),f.getnchannels(),f.getsampwidth())==(44100,1,2)
        source=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2')
    assert len(source)==551250
    data=read(path/'probe.json')['details'][key]
    assert data['driver']=='Dummy' and data['live'] and data['latency']==.020 and data['mix_rate']==44100 and not data['dropped']
    audio=path/'master.f32'
    assert sha(audio)==data['sha256']
    pcm=np.fromfile(audio,'<f4').reshape(-1,2)
    rows=data['trace']
    assert len(pcm)==rows[-1]['mix_frames'] and np.isfinite(pcm).all()
    assert [r['us']for r in rows]==sorted(r['us']for r in rows)
    report={'frames':len(rows),'mix_samples':len(pcm),'pcm_sha256':sha(audio),'host':data['driver'],'live':True,'latency':data['latency']}
    errors={}
    for actor in {r['audio']['character_id'] for r in rows}:
        c=np.asarray(read(SRC/('motion/voices/'+actor+'.json')),np.float32)
        frames=[r for r in rows if r['audio']['character_id']==actor]
        assert all(abs(r['mouth']-r['audio']['mouth'])<1e-6 for r in frames)
        miss=[abs(float(np.interp(r['audio']['elapsed']*100,np.arange(len(c)),c))-r['mouth']) for r in frames if r['audio']['active']]
        assert max(miss)<1.1e-6,(actor,max(miss))
        assert all(r['mouth']==0 for r in frames if not r['audio']['active'])
        errors[actor]=[len(frames),max(miss)]
    report['mouth_error']=errors
    begin,end=0,len(pcm)
    if key=='clock_controls':
        m=data['marks']
        def at(k):return rows[m[k]]
        def between(i,j):return rows[m[i]:m[j]]
        for phase,next_phase in [('pause','held'),('mute','unmute')]:
            a,b=at(phase)['mix_frames'],at(next_phase)['mix_frames']
            nz=np.flatnonzero(np.any(pcm[a:b]!=0,axis=1))
            tail=int(nz[-1]+1) if len(nz) else 0
            assert tail<=512 and b-a-tail>8000,(phase,tail,b-a)
            report[phase+'_silence']={'tail':tail,'zero':b-a-tail}
        assert all(r['paused'] and not r['audio']['playing'] and r['audio']['elapsed']==at('pause')['audio']['elapsed']for r in between('pause','step'))
        assert all(not r['mouth'] and not r['audio']['playing']for r in between('mute','unmute'))
        assert not at('step')['audio']['playing'] and at('resume')['audio']['playing'] and at('unmute')['audio']['playing']
        assert abs(at('step')['audio']['elapsed']-at('pause')['audio']['elapsed']-1/60)<1e-6
        assert at('resume')['audio']['elapsed']==at('step')['audio']['elapsed']
        assert at('replay')['audio']['elapsed']==at('replay')['t']==0
        steps=between('input','mute')
        assert steps[0]['wait']==.15 and steps[0]['id']!=steps[0]['shown']
        n=next(i for i,r in enumerate(steps) if r['shown']==steps[0]['id'])
        edges=[steps[j]['t']-steps[0]['t'] for j in [n-1,n]]
        assert edges[0]<.15<=edges[1]
        assert all(r['audio']['playing'] and r['audio']['voice_id']=='ASU1159'for r in between('resume','mute'))
        play=between('auto','new_character')
        assert all(r['auto'] and r['id']==r['shown'] and r['audio']['voice_id']=='ASU1159' for r in play)
        assert np.diff([r['audio']['elapsed'] for r in play]).min()>=0
        assert at('new_character')['audio']['voice_id']=='BAN1002' and at('new_character')['shown']=='portrait:ban01'
        assert at('playing_next')['mouth']>0 and play[-1]['audio']['elapsed']>12.3
        begin,end=at('full_line')['mix_frames'],at('new_character')['mix_frames']
        report.update(pose_edges=edges,source=play[0]['id'],next=at('new_character')['shown'],last_seconds=play[-1]['audio']['elapsed'])
    else:
        assert rows[-1]['audio']['active']==False and rows[-1]['audio']['playing']==False
        assert np.diff([r['audio']['elapsed'] for r in rows]).min()>=0
        report.update(end_us=data['end_us'])
    actual=np.rint(pcm[begin:end]*32767).astype('<i2')
    needle=source[33400:47400].tobytes()
    pos=actual[:,0].tobytes().find(needle)
    assert pos>=0 and pos%2==0
    off=pos//2-33400
    assert off>=0 and len(actual)>=len(source)+off
    clip=actual[off:off+len(source)]
    mismatches=np.flatnonzero(np.any(clip!=source[:,None],axis=1))
    assert not len(mismatches) or (key=='clock_controls' and mismatches[-1]<512)
    assert not np.any(actual[off+len(source):])
    report.update(offset=off,compared=len(source),intro_overlap=int(len(mismatches)),mismatch_after_first_512=0)
    return report
def confirm(version,solo,control):
    build=read(U/version/'staged.json')
    out={}
    for k,label in [('clock_test',solo),('clock_controls',control)]:
        receipt=run(label,{'packed','legacy',k},build)
        assert '--fixed-fps' not in read(U/label/'actual.json')['cmd']
        out[k]=dict(receipt=receipt,analysis=check(U/label,k))
    persist(version+'-mix',out)
if __name__=='__main__':confirm(*sys.argv[1:])

