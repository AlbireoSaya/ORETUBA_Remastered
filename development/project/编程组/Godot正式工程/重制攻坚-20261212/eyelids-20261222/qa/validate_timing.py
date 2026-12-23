"""Offline validation of the four Windows smoke runs for blink05. Does not launch a game."""
import sys,json
from pathlib import Path
if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode):
    raise SystemExit('Use python -B -I -X utf8')
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from replay import read,sha,evidence,W,T
from timeline import record
PCK='f61cef88f72b51373cf7bd7b14ffaad3a6be51e232466ce3bcecf31cb30ed06f'

def policy():
    root=W/'quality05'
    meta=read(root/'run.json')
    receipt=read(root/'complete.json','77ddef91a349f87417f0334849c7b812d798ca0f9d9f07484cf703c82ce90f34')
    assert meta['kind']=='policy-test' and meta['pack']==PCK
    assert sha(root/'run.json')==receipt['run'] and receipt['exit']==0
    assert sha(root/'probe.gd')==meta['probe'] and sha(Q/'quality05.json')==meta['witness']
    for name,pin in receipt['receipt'].items():
        assert Path(name).name==name and sha(root/'lids'/name)==pin
    seat=read(root/'lids/seat.json')
    state=seat['terminal']
    assert state['desktop_mode']=='private' and not state['timed_out'] and state['cleanup_ok'] and not seat['faults']
    z=read(root/'lids/result.json')
    assert z['pin']==PCK and z['ok'] and all(z['checks'].values()) and z['all_ages'] and z['profile']=='cleared' and not z['errors']
    assert list(z['samples'])==['NAR01A']
    card=z['samples']['NAR01A']
    assert card['original_setting']=='auto' and card['restored']
    trials=card['trials']
    assert [(t['setting'],t['action']) for t in trials]==[('low','natural'),('auto','natural'),('high','natural'),
        ('high','pause'),('high','lock'),('off','original'),('auto','restored')]
    report=[]
    for r in trials:
        action=r['action']
        if action=='original':
            assert r['actual']=='static' and r['view']=='disabled' and r['unbound'] and not r['frames']
            report.append(dict(action=action,unbound=True,mode=r['actual']))
            continue
        expected={'auto':'standard','low':'low','high':'high'}[r['setting']]
        hz={'standard':24,'low':12,'high':30}[expected]
        assert r['view']=='playing' and r['actual']==r['policy']['mode']==expected
        assert r['sample_lids']==(expected!='low') and r['policy']['ambient_hz']==hz and abs(r['period']-1/hz)<1e-10
        item=dict(action=action,mode=expected,hz=hz)
        report.append(item)
        if action=='restored':continue
        frames=r['frames']
        assert all(len(x)==7 and 0<=x[5]<=1 and 0<=x[6]<=1 for x in frames)
        assert frames[0][5]==frames[-1][5]==0 and r['returned']
        assert max(x[5] for x in frames)==r['peak']==(0 if action=='lock' else 1)
        pairs=list(zip(frames,frames[1:]))
        assert all(x[0]<y[0] and x[1]<y[1] and x[2]<=y[2] and x[3]<=y[3] for x,y in pairs)
        held=[(x,y) for x,y in pairs if x[3]==y[3]]
        changed=sum(x[5]!=y[5] for x,y in held)
        assert held and all(x[6]==y[6] for x,y in held)
        if action=='natural':assert bool(changed)==(expected!='low')
        item.update(frames=len(frames),body_held=len(held),eyes_updated=changed,no_eyes_updated=0,peak=r['peak'],last=frames[-1][5])
        if action=='pause':
            pause=r['pause']
            assert len(pause)==6
            start=pause[0][0]
            before=next(x for x in frames if x[1]==start-1)
            assert 0<before[5]<1 and all(x==[start+i,before[2],before[3],before[5],False,False] for i,x in enumerate(pause))
            assert any(x[1]>pause[-1][0] and x[5]==1 for x in frames)
            item.update(frozen=[start,pause[-1][0]],paused_closure=before[5])
        else:
            assert not r['pause'] and all(x[1]+1==y[1] for x,y in pairs)
    return dict(receipt=sha(root/'complete.json'),result=receipt['receipt']['result.json'],trials=report)

def phases():
    ref={'NAR01A':'gallery01','AI_38':'gallery02','ASU68':'gallery03','MIS72':'gallery03'}
    proof,cards=evidence('fixed05',PCK)
    assert set(cards)==set(ref)
    rows={}
    for tag,label in ref.items():
        pack=read(T/'release'/('blink'+label[-2:])/'delta.json')['pck']
        old=evidence(label,pack)[1][tag]
        new=cards[tag]
        phases=new['phases_expected']
        assert len(phases)==13 and phases==old['phases_expected']
        assert all(new[k]==old[k] for k,_ in phases)
        assert new['mode_off']=='original' and new['mode_again']=='playing' and new['unbound']
        assert len(new['eyes'])==len(old['eyes'])==2
        assert all(a['sha']==b['sha'] for a,b in zip(old['eyes'],new['eyes']))
        rows[tag]=dict(reference=label,matching_frames=len(phases),matching_eyes=len(new['eyes']))
    return dict(proof=proof,cards=rows)

def main():
    report=dict(pack=PCK,quality=policy(),fixed=phases(),clocks={})
    for tag,pin in [('ticks03b','035230c5493313e548fd3b393e84baf9144966c84e94e720e51c465e393b7905'),
                    ('ticks05','3b421b65a40ce28d544b0c96d1c02d200733ae70de8f97bc88e19db30af2a2d8')]:
        j=read(W/tag/'clocks.json',pin)
        assert j['receipt']==sha(W/tag/'complete.json') and j['table']==sha(W/tag/'clocks.tsv')
        if tag=='ticks05':assert j['pck']==PCK
        report['clocks'][tag]=dict(pin=pin,**{k:sum(x[k] for x in j['samples'].values()) for k in ('frames','body_held','eyes_updated_without_body')})
    p=read(W/'replay05.json','589d2be9edbea57cc4e810486a9b057c338a64981958009702064df90c5bbd9e')
    assert p['pack']==PCK and p['counts']==dict(frames=228,sequences=10)
    assert len(p['diagnostic_pairs'])==5 and all(all(d['phases'].values()) and all(d['eyes']) for d in p['diagnostic_pairs'].values())
    report.update(natural=p['counts'],replay=sha(W/'replay05.json'))
    output=W/'validation05.json'
    record(output,(json.dumps(report,ensure_ascii=False,indent=2)+'\n').encode())
    print(output,sha(output))
if __name__=='__main__':main()
