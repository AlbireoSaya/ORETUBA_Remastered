"""Reconcile the full R16 run with R18's six line adjustments and the three disjoint timing probes."""
from measure import *
import re

def event_coverage():
    root=SD/'inspection/event/revisions'
    history={i:read(U/f'eventtrial{i}/result.json')['after'] for i in [15,16,18,19,20]}
    final=history[20]
    files=['motion/cg/surface.gd','motion/cg/paper.gdshader']
    for i,inputs in history.items():
        assert all(inputs[k]==final[k] for k in final if k!='motion/cg/surface.gd' and k.startswith(('motion/cg/','motion/asset','motion/catalog/','routes/eyes/')))
        for k in files:
            if i!=20:assert inputs[k]==sha(root/str(i)/Path(k).name)
            assert final[k]==sha(SD/'project'/k)
    assert history[15][files[0]]==history[16][files[0]]
    assert history[18][files[0]]==history[19][files[0]]==final[files[0]]
    a=(root/'16/surface.gd').read_text().splitlines()
    b=(root/'18/surface.gd').read_text().splitlines()
    changed=[]
    for l,r in zip(a,b,strict=True):
        if l==r: continue
        key=re.fullmatch(r'\s*"([a-f\d]{64})":\s*(\{.*\}),?',l)
        val=re.fullmatch(r'\s*"([a-f\d]{64})":\s*(\{.*\}),?',r)
        assert key and val and key[1]==val[1]
        x,y=json.loads(key[2]),json.loads(val[2])
        assert x.keys()==y.keys() and sum(x[k]!=y[k] for k in x)==1
        changed.append(key[1])
    assert len(set(changed))==len(changed)==6
    origin={r['n']:r for r in lines(U/'eventtrial16/event.jsonl')}
    delta={r['n']:r for r in lines(U/'eventtrial18/event.jsonl')}
    assert set(origin)==set(range(1,243)) and len(delta)==10
    resolved={k for k,v in origin.items() if v['sha256'] in changed}
    assert resolved=={5,6,20,39,58,185}<=delta.keys()
    for k,v in delta.items():
        old=origin[k]
        assert old['id']==v['id'] and old['sha256']==v['sha256']
        for field,p in old['frames'].items():
            if k in resolved and field in ('half','shut'):continue
            assert p['rgb']==v['frames'][field]['rgb'],(k,field)
    latest=origin|delta
    eyes={(n,s['person']) for n,row in latest.items()for s in row['natural']}
    assert len(eyes)==221
    samples=sum(len(s['peaks']) for row in latest.values() for s in row['natural'])
    assert samples==442
    seen=set()
    actual={}
    for i in [15,19,20]:
        tag=f'eventtrial{i}'
        groups=lines(U/tag/'event.jsonl')
        people={(r['n'],s['person']) for r in groups for s in r['film']}
        assert not seen & people and people<=eyes
        if i==15:assert all(n not in resolved for n,p in people)
        if i==19:assert {n for n,p in people}==resolved
        seen.update(people)
        stats=read(U/'reports'/(tag+'-cross.json'))
        assert stats['windows']==len(people)*(3 if i==20 else 30)
        actual[tag]={'people':len(people),'windows':stats['windows'],'functions':files,'sequence':sha(U/tag/'event.jsonl')}
    assert seen==eyes
    return dict(entries=242,dynamic=236,static=6,checksum_unchanged={str(i):sha(U/f'eventtrial{i}/event.jsonl') for i in history},
                active_views=len(eyes),natural_peaks=samples,r16_retained=len(origin)-len(delta),r18_tested=len(delta),
                six_adjustments=sorted(resolved),timing=actual,r18={k:final[k] for k in files})
if __name__=='__main__':
    result=event_coverage()
    persist('events-r18-join',result)

