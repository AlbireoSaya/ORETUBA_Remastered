"""Compare the new data pack with the sealed r2 tests. No page-cache resets."""
from overlay import *
import checks,daily,numpy as np
from measure import persist
def stats(a):
    values=np.asarray(a)
    return dict(n=len(a),over_s=int((values>1000000).sum()),us=np.percentile(values,[0,50,95,100]).tolist())
def rerun(name):
    d=U/name
    before=E/'装载补测'
    plan=read(before/'latency-r2/tests/plan.json')
    old=read(before/'latency-r2/timings.json')
    assert old['order']==plan['order']
    controls=plan['control']
    walks={}
    first=[]
    repeat=[]
    run=read(d/'probe.json')
    assert not run['errors'] and run['details']['binary']
    assert sha(before/'latency-r2/tests/plan.json')==old['plan']
    assert all(sha(before/'latency-r2/tests'/k)==h for k,h in read(d/'reference.json')['files'].items())
    orig=read(before/'slow01/result.json')
    result=read(d/'result.json')
    assert result['source_unchanged'] and not result['errors']
    assert sha(COMBO/'motion/faces/speech.json')==result['after']['motion/faces/speech.json']
    voices=read(COMBO/'motion/faces/speech.json')
    for i,order in enumerate(plan['order']):
        ref=run['details']['samples'][i]
        table=d/('pass'+str(i))/'screen.jsonl'
        assert ref['freed'] and not ref['failures'] and ref['screen_sha256']==sha(table)
        rows=list(lines(table)); previous=list(lines(before/'slow01'/('pass'+str(i))/'screen.jsonl'))
        assert [k['id']for k in rows]==[k['id']for k in previous]==order
        for x,prior in zip(rows,previous):
            k=x['id']
            assert not x['failure'] and not x['error'] and x['geometry']['ok']
            if k==controls: continue
            if k not in walks:walks[k]=dict(earlier=old['rows'][k]['tests_us'],current=[],change=[],donor=voices.get(k,{}).get('donor',''),
                earlier_peak=old['rows'][k]['original_us'],frames=[x['first'],x['second']],parts=x['assembled'])
            pair=walks[k]
            assert pair['frames']==[x['first'],x['second']]
            pair['current'].append(x['load_us'])
            pair['change'].append([phase for phase in ('first','second') if prior[phase]!=x[phase]])
            (repeat if i else first).append(x['load_us'])
    assert len(walks)==20 and len(first)==20 and len(repeat)==40
    groups={}
    for donor in [True,False]:
        subset=[a for a in walks.values()if bool(a['donor'])==donor]
        if not subset:continue
        groups['with_source' if donor else 'without_source']={k:stats([v for rec in subset for v in rec[k]])for k in ['current','earlier']}
    return dict(past=old['stats'],first=stats(first),repeat=stats(repeat),groups=groups,rows=walks,
        previous=orig['metrics'],metrics=result['metrics'],plan=old['plan'],sha256=sha(d/'probe.json'),
        hashes=[sha(d/('pass'+str(i))/'screen.jsonl') for i in range(3)],pack=read(d/'pack-read.json')['sha256'])
def continuous(tag):
    assert sha(P/'delivery/daily.py')==manifest_rows(C/'验证清单.sha256')['全量制作/delivery/daily.py']
    assert sha(P/'delivery/checks.py')==manifest_rows(C/'验证清单.sha256')['全量制作/delivery/checks.py']
    checks.T=U
    daily.T=U
    daily.PROJ=COMBO
    guard.PROJECT=COMBO
    summary=daily.analyze(tag)
    d=U/tag
    report=read(d/'probe.json')['details']
    summary['metrics']=read(d/'result.json')['metrics']
    summary['source']=sha(d/'probe.json')
    if 'perf' in report:
        perf=report['perf']
        assert all(c['gallery_freed'] and c['stage_freed'] and c['state_cleared'] for c in perf['cycles'])
        assert len(perf['cycles'])==3 and not perf['end']['orphan_nodes']
        summary['cycles']=perf['cycles']
        summary['sections']=perf['sections']
        summary['changes_perf']=[{k:v for k,v in row.items()if k!='path'} for row in perf['changes']]
        summary['r2']=dict(metrics=read(T/'perf04/result.json')['metrics'],source=sha(T/'perf04/probe.json'),sections=read(T/'perf04/probe.json')['details']['perf']['sections'])
    return summary
if __name__=='__main__':
    action,label=sys.argv[1:3]
    assert action in ['latency','daily']
    item=rerun(label)if action=='latency'else continuous(label)
    persist(label+'-timing',item)
    print({k:item[k]for k in ('first','repeat')if k in item},item['metrics'])

