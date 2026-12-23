"""Reconcile signed voice length and packed full-line captures.

The curve clock is retained. For every speaker, the playback duration is the
single-precision length returned by the audio stream, computed independently
from its sample count. The original decimal comparison remains in the ledger.
"""
from packed_once import *
from types import FunctionType
import struct, wave
PIN='bf3639e0d9fdc5247c369684658cdffe7bde23d5fff5a3d411d293e8beae04af'
HAR='b5b1647dbb2d1caa12a68cdacef46b704477d24f99327ffbad984fccbb78bda7'
VOICE='44fdc325bb1fadbccad9b8f256ecd7df8a44dc7b4bc18ae8be149daee61eae33'
PRE='45f65feacddd438ef3a33a522569858956fa6fce84334da3a7a120d4641e8f41'
def fp32(x):return struct.unpack('<f',struct.pack('<f',x))[0]
def size(path):
    if path.suffix=='.wav':
        with wave.open(str(path),'rb')as f:
            return f.getnframes(),f.getframerate(),0
    assert path.suffix=='.ogg'
    data=path.read_bytes();pos=0;seq=0;end=None
    while pos<len(data):
        assert data[pos:pos+5]==b'OggS\0'
        n=int(data[pos+26]);k=pos+27+n;body=sum(data[pos+27:k]);finish=k+body
        flags=data[pos+5]
        assert int.from_bytes(data[pos+18:pos+22],'little')==seq
        if not seq:
            serial=data[pos+14:pos+18]
            assert flags&2 and data[k:k+7]==b'\x01vorbis'
            rate=int.from_bytes(data[k+12:k+16],'little')
        assert data[pos+14:pos+18]==serial and finish<=len(data)
        if flags&4:
            suffix=len(data)-finish
            assert suffix in (0,14) and b'OggS' not in data[finish:]
            end=int.from_bytes(data[pos+6:pos+14],'little')
            pos=finish
            break
        seq+=1;pos=finish
    assert end and rate>0 and pos+suffix==len(data)
    return end,rate,suffix

def duration_check():
    board=C.planned(RUN);stage=load(BUILD/'staged.json')
    assert sha(F.BASE/'faces/voice.gd')==stage['source']['motion/faces/voice.gd']==VOICE
    assert sha(RELEASE/'reports/tracks05-har.json')==HAR
    assert set(load(RELEASE/'reports/tracks05-har.json'))==set(board['ids'])
    counts={};curves={}
    for uid in board['ids']:
        row=board['details'][uid];actor=row['actor'];voice=F.VOICES[actor]
        path=F.BASE.parent/voice['audio'].removeprefix('res://')
        assert sha(path)==row['audio_hash']
        samples,hz,suffix=size(path)
        exact=samples/hz;duration=fp32(exact)
        assert abs(exact-row['length'])<1e-12 and row['length']==voice['duration']
        counts[actor]=dict(samples=samples,hz=hz,eos_trailer=suffix,index=row['length'],length=duration,hash=row['audio_hash'])
        curves[actor]=load(F.BASE/voice['curve'].removeprefix('res://motion/'))
    assert len(counts)==len(F.VOICES)==34
    def playback(t,voice,curve):
        return C.expected(t,dict(voice,duration=fp32(voice['duration'])),curve)
    modified=[];nominal=actual=0.;total=0
    with (RELEASE/FULL/'har.jsonl').open('rb')as stream:
        for line in stream:
            sample=json.loads(line);uid=sample['id'];row=board['details'][uid]
            actor=row['actor'];voice=F.VOICES[actor];curve=curves[actor]
            tick=sample['frame'];t=tick/60.
            assert total==row['start']+tick and abs(t-sample['t'])<1.e-6
            was,oq,ow=C.expected(t,voice,curve)
            on,q,w=playback(t,voice,curve)
            assert sample['playing']==sample['active']==on
            assert abs(q-sample['expected'])<1.1e-5 and abs(q-sample['mouth'])<1.1e-5
            assert abs(w-sample['speech'])<1.1e-5 and abs(ow-sample['speech'])<1.1e-5
            assert abs(oq-sample['expected'])<1.1e-5
            if was!=on:
                assert abs(t-voice['duration'])<1e-12 and q==oq==0 and sample['mouth']==0
                modified.append(dict(id=uid,frame=tick,t=t,index_active=was,stream_active=on,open=q,
                        weight=sample['speech'],expected=w,length=counts[actor]['length']))
            nominal=max(nominal,abs(ow-sample['speech']))
            actual=max(actual,abs(w-sample['speech']))
            total+=1
    assert total==board['frames']
    proof=dict(raw=HAR,index=VOICE_SHA,logic=VOICE,durations=counts,expected_frames=total,
            comparison=modified,max_nominal_error=nominal,max_stream_error=actual,
            code=sha(Path(__file__)),programs=FIXED,entry=sha(HERE/'packed_once.py'))
    return playback,proof

def verify(script_check):
    assert sha(HERE/'packed_once.py')==PRE
    proof,final=plan()
    assert sha(TMP/'package-build01/plan.json')==digest(serial(proof))
    cert=admission(FULL);base=admission(LABEL)
    assert cert['pack']==base['pack']and P.overlay(FULL)==P.overlay(LABEL)
    assert sha(RUN_DIR(LABEL)/'package.json')=='743cac06dde6888fda79a694102de567df477dd25179f74954cf002cbc79a672'
    out=RUN_DIR(FULL)
    if not (out/'manifest.json').is_file():
        assert not script_check
        report,records,extra=T.sample(FULL,LABEL,BUNDLE,RUN,False)
        assert extra is None
        table=jsonl(records);report['tracks_sha']=digest(table)
        persist(out,{'tracks.jsonl':table,'manifest.json':serial(report)})
    assert sha(out/'manifest.json')==PIN
    report=load(out/'manifest.json')
    assert report['tracks_sha']==sha(out/'tracks.jsonl')and report['pack_read']==cert
    assert report['paired']==34 and len(report['no_meter'])==1
    assert all(sha(HERE/k)==v for k,v in report['tools'].items())
    playback,clock=duration_check()
    # Run the original signed sampling, phase and image checks in full, binding
    # only the audio length function in a private globals dictionary.
    runtime=FunctionType(C.run.__code__,dict(C.run.__globals__,expected=playback),
                 C.run.__name__,C.run.__defaults__,C.run.__closure__)
    meta,raw=runtime(FULL,LABEL,RUN,True)
    meta['stream_clock']=digest(serial(clock))
    assert meta['frames']==proof['ticks']and meta['voices']==34
    persist(out/'lines',{'frames.jsonl':raw,'summary.json':serial(meta),'clock.json':serial(clock)},script_check)
    phase=L.analyse(FULL,RUN,False)
    assert phase['frames']==proof['ticks']and phase['lines']==proof['lines']and phase['voices']==34
    persist(out/'lines',{'timing02.json':serial(phase)},script_check)
    summary=dict(pack=PACK,base=sha(RUN_DIR(LABEL)/'package.json'),main=PIN,timing=digest(serial(phase)),
         prior=digest(serial(proof)),frames=phase['frames'],voices=phase['voices'],utterances=phase['lines'],
         direction=phase['direction'],best=phase['zero_best'],flags=report['flags'],clock=meta['stream_clock'],
         summary=digest(serial(meta)),boundaries=clock['comparison'])
    persist(out,{'package.json':serial(summary)},script_check)
    print(digest(serial(summary)),phase['direction'],phase['zero_best'],meta['strong_steps'])
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__);cli.add_argument('--check',action='store_true')
    verify(cli.parse_args().check)

