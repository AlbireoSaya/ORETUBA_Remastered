"""Combine three independent samplings of the same signed pack without duplicating a pixel buffer."""
from measure import *
import math

TICKS=(52,64,65,66)
def verify(parent,continuous,candidate='',extra='blinkextra'):
    p,q=U/parent,U/continuous
    e=U/extra
    x=p/'intermediate'
    dp,ap=read(p/'result.json'),read(p/'actual.json')
    for d in (q,e):
        dq,aq=read(d/'result.json'),read(d/'actual.json')
        assert dp['after']==dq['after'] and not dp['errors'] and not dq['errors']
        assert ap['assets']==aq['assets'] and 'packed' in ap['case'] and 'packed' in aq['case']
        assert read(p/'pack-read.json')['sha256']==read(d/'pack-read.json')['sha256']
    both=read(q/'target.json')+read(e/'target.json')
    assert read(x/'reuse.json')==both and len(both)==len(set(both))==185
    assert read(x/'probe.json')['details']['naturaleyes']==read(p/'probe.json')['details']['intermediate']
    def rows(d):
        with (d/'landmarks.jsonl').open(encoding='utf8') as h:
            for n,line in enumerate(h):yield n,json.loads(line)
    enabled={}
    for n,r in rows(p):
        if r['t']!=.85 or r['eyes']['blink_eyes']<1:continue
        assert r['eyes']['ok'] and r['ready']
        assert r['id'] not in enabled
        enabled[r['id']]=r
    assert len(enabled)==973
    available=[k for k in both if k in enabled]
    fresh=read(x/'target.json')
    assert set(available).isdisjoint(fresh)
    assert fresh==[k for k in enabled if k not in available]
    # The master JSONL remains a separate six-state record as before.
    index={'frames':list(TICKS),'source':{},'items':[],'master':parent,'reused':available}
    samples={}
    replay={}
    for d,target in [(k,[j for j in read(k/'target.json') if j in enabled]) for k in (q,e)]+[(x,fresh)]:
        tag=d.relative_to(U).as_posix()
        info=d if d!=x else p
        source={k:sha(info/(k+'.json')) for k in ('actual','launch','result')}
        source.update(marks=sha(d/'landmarks.jsonl'),rgb=sha(d/'eyes.rgb'))
        meta=read(d/'probe.json')['details']['naturaleyes']
        assert meta['ok'] and not meta['failures'] and source['marks']==meta['marks']
        if d==x:assert meta['rgb']==source['rgb']
        index['source'][tag]=source
        subjects=set(target)
        previous_end=0
        with (p/'eyes.rgb').open('rb') as regular,(d/'eyes.rgb').open('rb') as pictures:
            for line0,r in rows(d):
                key=r['id']
                eye=r['eyes']
                assert eye['offset']==previous_end and eye['bytes']==eye['h']*eye['w']*3
                previous_end+=eye['bytes']
                if key not in subjects:continue
                assert r['ready'] and eye['ok'] and eye['available'] and eye['blink_eyes']>0
                assert r['sha256']==enabled[key]['sha256'] and r['parts']==enabled[key]['parts'] and r['recipe_id']==enabled[key]['recipe_id']
                tick=round(60*r['t'])
                assert abs(tick/60-r['t'])<1e-7
                offset,length=eye['offset'],eye['bytes']
                if d!=x and tick==51:
                    v=enabled[key]['eyes']
                    assert v['roi']==eye['roi'] and v['bytes']==length
                    regular.seek(v['offset'])
                    pictures.seek(offset)
                    data=regular.read(length)
                    assert len(data)==length and pictures.read(length)==data
                    replay[key]=hashlib.sha256(data).hexdigest()
                if tick in TICKS:
                    record=samples.setdefault(key,dict(id=key,tag=tag,rows=[]))
                    assert record['tag']==tag
                    record['rows'].append([tick,line0,offset,length])
            assert previous_end==(d/'eyes.rgb').stat().st_size
        assert all([r[0] for r in samples[k]['rows']]==list(TICKS) for k in target)
    assert set(samples)==set(enabled) and set(replay)==set(available)
    index['items']=[samples[k] for k in enabled]
    index['same_t0850']=replay
    path=x/'index.json'
    if not path.exists():dump(path,index)
    assert read(path)==index
    changes={}
    if candidate:
        d=U/candidate
        assert read(d/'target.json')==list(enabled)
        assert read(d/'probe.json')['details']['naturaleyes']['ok']
        assert read(d/'probe.json')['details']['naturaleyes']['marks']==sha(d/'landmarks.jsonl')
        count=0
        reads=rows(d)
        from contextlib import ExitStack
        with (d/'eyes.rgb').open('rb') as ref,ExitStack() as stack:
            sources={k:stack.enter_context((U/k/'eyes.rgb').open('rb')) for k in index['source']}
            for item in index['items']:
                key=item['id']
                f=sources[item['tag']]
                for tick,line0,offset,length in item['rows']:
                    _,row=next(reads)
                    v=row['eyes']
                    assert row['id']==key and abs(row['t']-tick/60)<1e-7 and v['ok']
                    assert v['offset']==ref.tell()
                    f.seek(offset)
                    if ref.read(v['bytes'])!=f.read(length):changes.setdefault(key,[]).append(tick)
                    count+=1
            assert next(reads,None) is None and not ref.read(1) and count==len(enabled)*4
    return dict(master=parent,index=sha(path),reused=len(available),fresh=len(fresh),count=len(enabled)*4,source=candidate,differences=changes,masters=index['source'])

if __name__=='__main__':
    result=verify(*sys.argv[1:])
    persist(sys.argv[1]+'-intermediate',result)
    print(result['index'],result['count'],sorted(result['differences'])[:8])

