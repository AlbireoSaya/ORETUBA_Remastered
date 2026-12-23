"""Join complementary natural-time windows with a full 242-id runtime observation."""
from cross import sequences
from event_delta import check
from measure import *
import hashlib

TICKS=(6,7,8,17,18)
def note(label,ticks):
    r=sequences(label,tuple(ticks))
    persist(label+'-cross',r)
    return r

def coverage(full,*sets):
    expected={}
    receipt=check(full,True)
    persist(full+'-delta',receipt)
    assert receipt['art_unchanged']==242 and receipt['modes']=={'dynamic':236,'static':6}
    assert receipt['frames']==1936 and receipt['peaks']==442
    frames=lines(U/full/'event.jsonl')
    for row in frames:
        for p in row['natural']:
            person=(row['n'],p['person'])
            assert person not in expected
            expected[person]=row['id']
    assert len(expected)==221
    used={}
    observations={}
    repeats=[]
    runtime=read(U/full/'result.json')['after']
    identity={k:v for k,v in runtime.items() if k.startswith(('motion/cg/','motion/asset','motion/catalog/', 'routes/eyes/'))}
    reports={full:sha(U/'reports'/(full+'-delta.json'))}
    for label in sets:
        src=read(U/label/'result.json')['after']
        assert identity.items()<=src.items()
        doc=read(U/'reports'/(label+'-cross.json'))
        reports[label]=sha(U/'reports'/(label+'-cross.json'))
        assert sha(U/label/'event.jsonl')==doc['receipt']['hashes']['event.jsonl']
        refs=0
        for row in lines(U/label/'event.jsonl'):
            for film in row['film']:
                key=row['n'],film['person']
                assert expected[key]==row['id']
                seq=film['samples']
                ticks=tuple(s['tick'] for s in seq)
                assert ticks in [TICKS,tuple(range(30))]
                if len(seq)==30:
                    assert max(s['closure']for s in seq)==1 and min(s['closure']for s in seq)==0
                refs+=len(seq)
                frames={int(s['tick']):s for s in seq}
                if key in used:
                    prev=observations[key]
                    assert {len(prev),len(frames)}=={30,5}
                    assert prev.keys()&frames.keys()==set(TICKS)
                    for tick in TICKS:
                        a,b=prev[tick],frames[tick]
                        assert abs(a['t']-b['t'])<1e-7 and abs(a['closure']-b['closure'])<1e-7
                        assert a['rect']==b['rect'] and a['rgb']==b['rgb'],(key,tick)
                    repeats.append([*key,used[key][0],label])
                    if len(frames)<len(prev):continue
                observations[key]=frames
                used[key]=(label,len(seq))
        assert doc['windows']==refs
    assert expected.keys()==used.keys()
    assert sum(k[1]==30 for k in used.values())==18
    assert sum(k[1]==5 for k in used.values())==203
    return dict(binding=identity,rights=reports,figures=len(used),
        ticks=list(TICKS),frames=sum(n for label,n in used.values()),rechecked=repeats,
        sources=[[n,k,expected[n,k],*used[n,k]] for n,k in sorted(used)])
if __name__=='__main__':
    action,label,*rest=sys.argv[1:]
    if action=='critical':note(label,TICKS)
    elif action=='continuous':note(label,range(30))
    elif action=='assemble':persist(label+'-join',coverage(label,*rest))
    else:raise ValueError(action)

