"""Revalidate the collected host receipts. Case counts are physical measurements, without version deduplication."""
from pathlib import Path
from collections import Counter
import sys,re,json
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from baseline import W,T,N,P0,sha,read,collect,publish
def catalogue(v):
    assert re.fullmatch('[0-9]{2}',v) and int(v)>0
    pins={P0:'blink05'}
    release={}
    expected_jobs=set()
    for i in range(1,int(v)+1):
        stamp=f'{i:02}'
        folder=T/'release'/('sweep'+stamp)
        label=folder.name
        delivery=read(folder/'delta.json')
        plan=T/'release'/(label+'.plan.json')
        assert sha(plan)==delivery['plan_sha256'] and delivery['base']==P0
        assert delivery['label']==label and delivery['pck']==sha(folder/'Wingless.pck')
        diff=read(N/'integration'/('r'+stamp)/'delta.json',delivery['integration_delta'])
        read(N/'integration'/('r'+stamp)/'manifest.json',delivery['manifest'])
        pins[delivery['pck']]=label
        release[label]=dict(pck=delivery['pck'],manifest=delivery['manifest'],plan=sha(plan),delta=sha(folder/'delta.json'))
        for k in ('gallery','story'):
            if diff['incremental'][k]:expected_jobs.add(k+stamp)
    results={}
    for root in sorted(W.iterdir()):
        if not root.is_dir() or not (root/'complete.json').exists():continue
        name=root.name
        if not re.fullmatch('[a-z][a-z0-9_-]{0,37}',name):continue
        meta=read(root/'run.json')
        if meta['pack'] not in pins:continue
        assert meta['witness']==sha(W/'spec'/(name+'.json'))
        spec=read(W/'spec'/(name+'.json'))
        values,proof=collect('sweep',name)
        assert spec['pck']==meta['pack']==proof['pack']
        assert set(values)==set(spec['tags'].values())
        label=pins[meta['pack']]
        if label!='blink05':assert meta['delta']==release[label]['delta']
        proof=proof|dict(revision=label,kind=meta['kind'],witness=meta['witness'],samples=len(values),eyes=sum(len(x) for x in spec['eyes'].values()))
        if 'story' in spec:proof['requests']=sum(1+len(x['aliases']) for x in spec['story'].values())
        if meta['kind'] in ('natural','natural-story'):
            data=read(root/'timeline.json')
            assert data['complete']==proof['receipt'] and data['pck']==proof['pack'] and data['timeline']==sha(root/'timeline.tsv')
            assert len(data['segments'])==sum(len(x['blinks']) for x in values.values())
            proof.update(timeline=sha(root/'timeline.json'),frames=data['frames'],sequences=data['sequences'],skipped=data['skipped'])
        elif meta['kind']=='quality' or name.startswith('dense'):
            assert read(root/'verification.json')['receipt']['receipt']==proof['receipt']
            proof['verification']=sha(root/'verification.json')
        else:
            audit=read(root/'audit.json')
            assert audit['complete']==proof['receipt'] and not audit['review'] and audit['pack']==proof['pack']
            proof['audit']=sha(root/'audit.json')
            if name.startswith(('fixed','cold','warm')):
                assert read(root/'verification.json')['receipt']['receipt']==proof['receipt']
                proof['verification']=sha(root/'verification.json')
        results[name]=proof
    assert not expected_jobs-set(results),sorted(expected_jobs-set(results))
    ledger=read(W/'baseline.json','0735e0062d984bb3ca964a381ce4e51431a6989b710467fe3b42a5567d5b50dc')
    assert sha(W/'baseline.tsv')==ledger['table'] and not ledger['missing_story']
    out=W/('receipts'+v+'.json')
    summary=dict(through='sweep'+v,base=P0,baseline=sha(W/'baseline.json'),releases=release,measurements=results)
    pin=publish(out,(json.dumps(summary,ensure_ascii=False,indent=1)+'\n').encode())
    print(out,pin,len(results),dict(Counter(x['kind'] for x in results.values())))
if __name__=='__main__':catalogue(sys.argv[1])
