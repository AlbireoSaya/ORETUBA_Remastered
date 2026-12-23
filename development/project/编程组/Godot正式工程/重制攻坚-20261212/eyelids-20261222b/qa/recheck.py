"""Replay selected registered diagnostics, including equal clocks and distinct gallery/story materials."""
import sys,csv,re,json
from pathlib import Path
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from baseline import collect,read,checked,W,T,P0,ORDER,publish,sha,table
def sample(job):
    z,proof=collect('sweep',job)
    if proof['pack']!=P0:
        version=job[-2:] if job[-2:].isdigit() else job[-3:-1]
        assert re.fullmatch('[0-9]{2}',version),job
        assert read(T/'release'/('sweep'+version)/'delta.json')['pck']==proof['pack']
    assert read(W/job/'run.json')['witness']==sha(W/'spec'/(job+'.json'))
    return z,proof
def switches(d):
    assert d['mode_off']=='original' and d['mode_again']=='playing' and d['unbound']
def material(job):
    # coldg covers an independently mounted gallery variant. cold<slot> is the story texture.
    m=re.fullmatch('(coldg|cold|warm)([0-9]+)v([0-9]{2})',job)
    assert m
    probe,receipt=sample(job)
    source=('gallery' if m[1]=='coldg' else 'story')+m[3]
    regular,normal=sample(source)
    assert normal['pack']==receipt['pack']
    checks={}
    for key,x in probe.items():
        y=regular[key]
        assert all(x[q]==y[q] for q in ['id','source','name','owners','geometry','pose_time','phases_expected'])
        assert all(x[k]==y[k] for k in ORDER)
        assert len(x['eyes'])==len(y['eyes']) and all(a['sha']==b['sha'] for a,b in zip(x['eyes'],y['eyes']))
        if m[1]=='coldg':switches(x)
        if x['shader']==y['shader']:
            assert job=='warm490v02' and key=='KOB04B_49093'
            continue
        pair=[Path(v['shader']).stem for v in (x,y)]
        assert set(pair)=={'custom','paper'}
        checks[key]=dict(materials=pair,eyes=len(x['eyes']),phases=len(ORDER))
    assert len(checks)==1
    return dict(receipt=receipt,standard=normal,compared=source,cards=checks)
def dense(job):
    assert re.fullmatch('dense[0-9]{2}x?',job)
    probe,receipt=sample(job)
    tags=list(probe)
    before=list(csv.DictReader(checked(W/'baseline.tsv','3042a1664ba5953f6d95ff697c73fef1c3cfcd545471e2c5b941c3b945be36aa').open(encoding='utf-8-sig'),delimiter='\t'))
    prior={r['tag']:r for r in before if r['kind']=='gallery'}
    slots=[0,.14,.17,.20,.23,.26,.29,.32,.35,.50,1,.17,0]
    comparisons={}
    for tag,x in probe.items():
        assert [v for k,v in x['phases_expected']]==slots
        assert len(x['phases'])==len(slots)
        assert all(abs(state[who]['closure']-slots[i])<.002 for i,state in enumerate(x['phases']) for who in x['owners'])
        assert x['open']==x['return'] and x['p17']==x['r17'] and x['motion_changes']
        if receipt['pack']==P0:
            base=prior[tag]
            y=collect(base['family'],base['job'])[0][tag]
            ref=base['job']
        else:
            ref='gallery'+job[5:7]
            y=sample(ref)[0][tag]
        checked_names=[k for k,v in x['phases_expected'] if k in ORDER]
        assert len(checked_names)==7 and all(x[k]==y[k] for k in checked_names)
        assert x['source']==y['source'] and x['owners']==y['owners']
        assert all(x['eyes'][i]['sha'][a]==y['eyes'][i]['sha'][b] for i in range(len(x['eyes'])) for a,b in [(0,0),(2,2),(7,3),(9,4),(10,9),(11,11)])
        comparisons[tag]=dict(eyes=len(x['eyes']),source=ref,matching=checked_names)
    return dict(receipt=receipt,cards=comparisons)
def fixed(job):
    z,receipt=sample(job)
    checks={}
    for tag,v in z.items():
        switches(v)
        assert [x[0] for x in v['phases_expected']]==ORDER and v['open']==v['return']
        for idx in range(int(job[5:7]),0,-1):
            name=f'gallery{idx:02}'
            if not (W/name/'complete.json').is_file():continue
            src=sample(name)[0].get(tag)
            if not src:continue
            assert all(src[k]==v[k] for k in ORDER)
            assert src['eyes']==v['eyes'] and src['source']==v['source']
            checks[tag]=dict(reference=name,matching=len(ORDER),eyes=len(v['eyes']),toggle=True)
            break
    assert checks.keys()==z.keys()
    return dict(receipt=receipt,cards=checks)
def quality(job):
    z,proof=sample(job)
    card=z['NAR01A']
    assert len(z)==1 and card['restored'] and card['original_setting']=='auto'
    trials=card['trials']
    assert [(r['setting'],r['action']) for r in trials]==[('low','natural'),('auto','natural'),('high','natural'),
        ('high','pause'),('high','lock'),('off','original'),('auto','restored')]
    reports=[]
    for r in trials:
        action=r['action'];mode=r['actual']
        report=dict(action=action,mode=mode);reports.append(report)
        if action=='original':
            assert mode=='static' and r['view']=='disabled' and r['unbound'] and not r['frames']
            continue
        hz={'low':12,'standard':24,'high':30}[mode]
        assert mode==r['policy']['mode']==('standard' if r['setting']=='auto' else r['setting'])
        assert r['view']=='playing' and r['sample_lids']==(mode!='low')
        assert hz==r['policy']['ambient_hz'] and abs(r['period']-1/hz)<1e-10
        if action=='restored':continue
        rows=r['frames']
        assert r['returned'] and rows[0][5]==rows[-1][5]==0
        assert max(x[5] for x in rows)==r['peak']==(0 if action=='lock' else 1)
        pairs=list(zip(rows,rows[1:]))
        assert all(x[0]<y[0] and x[1]<y[1] and x[2]<=y[2] and x[3]<=y[3] for x,y in pairs)
        held=[(x,y) for x,y in pairs if x[3]==y[3]]
        assert all(x[6]==y[6] for x,y in held)
        changes=sum(x[5]!=y[5] for x,y in held)
        if mode=='low':assert changes==0
        if mode=='standard':assert changes>0
        report.update(hz=hz,frames=len(rows),held=len(held),eyes_only=changes,peak=r['peak'],returned=r['returned'])
        if action=='pause':
            stop=r['pause']
            assert len(stop)==6
            start=stop[0][0]
            before=next(x for x in rows if x[1]==start-1)
            assert 0<before[5]<1 and all(x==[start+i,before[2],before[3],before[5],False,False] for i,x in enumerate(stop))
            assert any(x[1]>stop[-1][0] and x[5]==1 for x in rows)
            report.update(frozen=[start,stop[-1][0]],pause_value=before[5])
        else:assert not r['pause'] and all(x[1]+1==y[1] for x,y in pairs)
    return dict(receipt=proof,trials=reports)
def main():
    for job in sys.argv[1:]:
        method=next((f for prefix,f in (('dense',dense),('cold',material),('warm',material),('fixed',fixed),('quality',quality)) if job.startswith(prefix)),None)
        assert method
        result=method(job)
        pin=publish(W/job/'verification.json',(json.dumps(result,ensure_ascii=False,indent=1)+'\n').encode())
        print(job,pin,list(result.get('cards',{})))
if __name__=='__main__':main()
