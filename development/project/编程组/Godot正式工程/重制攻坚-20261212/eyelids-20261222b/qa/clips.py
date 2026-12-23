"""Bind timed samples to a target package, retaining superseded samples separately."""
from pathlib import Path
import json, sys, re
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from baseline import W,T,N,P0,sha,read,publish

def report(version):
    assert __debug__ and re.fullmatch('[0-9]{2}',version)
    ledger=W/('receipts'+version+'.json')
    data=read(ledger)
    assert data['through']=='sweep'+version and data['base']==P0
    revisions={}
    for name,artifact in data['releases'].items():
        package=read(T/'release'/name/'delta.json',artifact['delta'])
        assert package['pck']==artifact['pck'] and package['manifest']==artifact['manifest']
        revisions[name]=read(N/'integration'/('r'+name[-2:])/'delta.json',package['integration_delta'])
    final=revisions[data['through']]
    base=read(N/'integration/baseline.json','1330b323c281b912df67a461058b245b389390b2e0b8d406ababe3e7430acead')
    def signature(scope,r):
        s=scope['signatures']
        return dict(atlas=s['atlas'].get(r['card']),**{p:s[p].get(str(r['slot']))for p in r['programs']})
    groups={'gallery':{},'story':{},'quality':{}}
    replaced=[]
    for job,proof in sorted(data['measurements'].items()):
        if proof['kind'] not in ('natural','natural-story','quality'): continue
        folder=W/job
        results=read(folder/'lids/result.json',proof['result'])
        assert proof['pack']==results['pin']
        mode={'natural':'gallery','natural-story':'story','quality':'quality'}[proof['kind']]
        rev=proof['revision']
        scope=revisions[rev]
        key='story' if mode=='story' else 'gallery'
        if mode!='quality':
            clock=read(folder/'timeline.json',proof['timeline'])
            assert clock['complete']==proof['receipt'] and clock['pck']==proof['pack']
            assert clock['timeline']==sha(folder/'timeline.tsv')
        else:
            check=read(folder/'verification.json',proof['verification'])
            assert check['receipt']['receipt']==proof['receipt']
        for tag,x in results['samples'].items():
            rows=[r for r in base[key] if (r['use_id']==int(x['uid']) if key=='story' else r['picture_id']==x['id'])]
            assert len(rows)==1
            r=rows[0]
            slot=r['slot']
            assert r in final[key]
            before=signature(scope,r)
            after=signature(final,r)
            later=[name for name,a in revisions.items() if name>rev and r in a['incremental'][key]]
            item=dict(job=job,tag=tag,slot=slot,uid=r.get('use_id'),receipt=proof['receipt'],pack=proof['pack'],
                      signatures=before,later_changes=later,signature_matches=before==after)
            if mode=='quality':
                item.update(verification=proof['verification'],trials=check['trials'])
            else:
                assert Path(x['shader']).stem in r['programs']
                segments=[s for s in clock['segments'] if s['tag']==tag]
                count=sum(len(b['frames'])for b in x['blinks'])
                assert len(segments)==len(x['blinks']) and count==sum(s['frames']for s in segments)
                assert len(segments)==2*len(set(x['owners']))
                assert all(s['source']==x['source'] and s['shader']==x['shader'] for s in segments)
                steps=[];gaps=[]
                for b in x['blinks']:
                    f=b['frames']
                    assert f[0][5]==f[-1][5]==0 and max(y[5]for y in f)==1
                    assert all(v[3]==v[4] for v in f)
                    for a,z in zip(f,f[1:]):
                        assert z[1:3]==[a[1]+1,a[2]+1] and z[0]>a[0] and z[3]>a[3]
                        steps.append(abs(z[5]-a[5])*100)
                        gaps.append((z[0]-a[0])/1000)
                item.update(sequences=len(segments),frames=count,skipped=len(x['skipped']),timeline=proof['timeline'],
                            shader=Path(x['shader']).stem,actors=sorted(set(x['owners'])),
                            max_closure_step_pp=max(steps),max_draw_gap_ms=max(gaps))
                if mode=='gallery':
                    control='fixed'+rev[-2:]
                    witness=data['measurements'][control]
                    assert witness['pack']==proof['pack']
                    checks=read(W/control/'verification.json',witness['verification'])
                    assert checks['receipt']['receipt']==witness['receipt']
                    c=checks['cards'][tag]
                    assert c['matching']==13 and c['eyes']==r['eyes'] and c['toggle']
                    item.update(control=control,control_verification=witness['verification'],reference=c['reference'])
            if later or before!=after:
                item['reason']='superseded branch or patch'
                replaced.append(item)
                continue
            if slot in groups[mode]:
                prev=groups[mode][slot]
                assert prev['job'][-2:]<job[-2:]
                prev['reason']='newer representative'
                replaced.append(prev)
            groups[mode][slot]=item
    assert {180,480,495,552,579}<=set(groups['gallery'])
    assert {490,859}<=set(groups['story']) and 653 in groups['quality']
    current=[]
    sums={}
    for k in ('gallery','story','total','superseded'):
        if k=='total':pool=current
        elif k=='superseded':pool=[x for x in replaced if 'sequences'in x]
        else:
            pool=list(groups[k].values())
            current.extend(pool)
        sums[k]={name:sum(x[name]for x in pool)for name in ('sequences','frames','skipped')}
        sums[k].update({name:max((x[name]for x in pool),default=None)for name in ('max_closure_step_pp','max_draw_gap_ms')})
    payload=dict(package=data['through'],pck=data['releases'][data['through']]['pck'],ledger=sha(ledger),
                 active=groups,superseded=replaced,summary=sums)
    dest=W/('clips'+version+'.json')
    digest=publish(dest,(json.dumps(payload,ensure_ascii=False,indent=1)+'\n').encode())
    print(dest,digest,sums)
if __name__=='__main__':report(sys.argv[1])
