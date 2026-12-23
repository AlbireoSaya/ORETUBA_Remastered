"""Read sealed tracks with sample-accurate stream lengths and explicit accounting for a fractional endpoint.

The old nominal clock and 12 fully inactive samples test are reported as exceptions
when the first silent sample is still on. All original samples and weights are retained.
"""
from packed_audio import *
from continuous import TAGS,count,number
import numpy as np
from collections import Counter
AUDIO='5c9e9ae40a365d9967fe40c0f928f5c9fc03364d72c4b73a76e57b607d11ccde'

def boundary_metrics(samples,measured):
    # Same calculations as continuous.summary, with the original active mask.
    distances,count10,same,warm,visual=measured
    q=np.asarray([z["q"]for z in samples])
    speech=np.asarray([z["weight"]for z in samples])
    active=np.asarray([z["active"]for z in samples])
    core=active&(speech>=.999)
    rest=core&(q<=.08)
    high=core&(q>=.70)
    change=np.abs(np.diff(q,prepend=q[0]))
    big=core&np.roll(core,1)&(change>=.15)
    def med(a,mask):return number(np.median(a[mask]))if mask.any()else None
    def corr(a,b):
        if a.size<2 or np.std(a)<1.e-7 or np.std(b)<1.e-7:return None
        return number(np.corrcoef(a,b)[0,1])
    def details(mask):
        return dict(n=count(mask),q=med(q,mask),visual=med(visual,mask),warm=med(warm,mask),
            rest=med(distances[:,0],mask),peak=med(distances[:,3],mask),end=med(distances[:,4],mask))
    dist=np.where(core,np.abs(visual-q),-1)
    worst=np.argsort(-dist,kind="stable")[:3]
    return dict(steady=count(core),strong_step=count(big),strong_exact_repeat=np.flatnonzero(big&same).tolist(),
        strong_below11=np.flatnonzero(big&(count10==0)).tolist(),
        opening_correlation=corr(q[core],visual[core]),pigment_correlation=corr(q[core],warm[core]),
        rest=details(rest),strong=details(high),tail=details(~active),largest_score_offsets=worst.tolist(),
        closest=Counter(TAGS[j]for j in np.argmin(distances[core,:4],axis=1)))

def checked_summary(samples,measured):
    active=np.asarray([z["active"]for z in samples])
    stopped=int((~active).sum())
    assert stopped in (11,12) and np.all(~active[-stopped:]) and np.all(active[:-stopped])
    assert all(z['q']==0 and abs(z['weight'])<2e-12 for z in samples[-12:])
    assert all(z['weight']==0 for z in samples[-stopped:])
    if stopped==12:
        result=C.summary(samples,measured)
        assert result==boundary_metrics(samples,measured)
    else:
        row=C.planned(RUN)['details'][samples[0]['id']]
        t=(len(samples)-12)/60.
        assert t==row['length']<fp32(t)<t+1/60 and samples[-12]['active']
        assert abs(samples[-12]['weight'])>0
        result=boundary_metrics(samples,measured)
    result.update(index_tail_quiet=12,inactive_frames=stopped,strict_inactive_last12=stopped==12)
    return result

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
    # The two adapters are local to this invocation. All measured frames and flags are retained.
    assert sha(HERE/"packed_audio.py")==AUDIO
    runtime=FunctionType(C.run.__code__,dict(C.run.__globals__,expected=playback,summary=checked_summary),
                 C.run.__name__,C.run.__defaults__,C.run.__closure__)
    meta,raw=runtime(FULL,LABEL,RUN,True)
    exceptions={k:z['inactive_frames'] for k,z in meta['metrics'].items() if not z['strict_inactive_last12']}
    assert len(exceptions)==len(clock['comparison'])==1
    assert exceptions=={clock['comparison'][0]['id']:11}
    clock.update(strict_tail_exceptions=exceptions,adapter=sha(Path(__file__)),silent_frames=len(meta['metrics'])*12)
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

