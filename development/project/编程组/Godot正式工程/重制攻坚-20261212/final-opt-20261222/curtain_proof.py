"""Verify the installed package, current screenshots, timing and recording receipts."""
from statistics import median
from paths import *
from curtain_release import BASE,BEFORE,AFTER,CLIP,verify
from curtain_names import reviewed
from voice_support import PORT,TABLE,TEST,voice_port
from branchproof import recorded,evidence
from take_evidence import load,regular,can_continue
from common_jobs import Targets
from record import seeds_for

WORK=QA/'audit/curtainfinal'
WIN=QA/'windows'

def continuation():
    delta=load(BASE/'delta.json')
    current=delta['after']
    last=load(QA/'map/icons-continue.json')
    earlier=load(QA/'map/branches-continue.json')
    assert last['actual_package']==delta['old'] and current[PCK]==AFTER
    for prev in (last['actual_package'],earlier['actual_package'],earlier['original'],earlier['chart']):
        assert can_continue(prev,current) and not can_continue(current,prev)
        assert not can_continue(prev,current|{'WinglessRaster.dll':'0'*64})
    assert not can_continue(current|{PCK:PIN},current)
    graph=Targets(['common-004'],current,['finalnext'])
    assert graph.reuse==last['prior'] and set(graph.reuse)=={'common-002','common-003'}
    job=graph.bind('common-004')
    files=seeds_for(job,graph.files,current)
    hashes=[entry['sha256']for entry in files]
    assert files and hashes==last['seeds']
    return dict(actual_package=current,prior=graph.reuse,job=job['job_id'],seeds=hashes)

def times(cases):
    location=['OT','s01_01a.sob','line-13']
    previous={}
    baseline=digest(QA/'map/ctn06.pck')
    for tag in ('ctnBase06','ctnBase06b','ctnBase06c'):
        root=WIN/tag/'map'
        y=load(root/'result.json')
        m=load(root/'monitor.json')
        assert y['change']==baseline and y['ok'] and y['pin']==m['pck']==BEFORE
        assert not m['errors'] and not y['errors'] and m['probe']==digest(root/'test.gd')
        assert y['place']==location and y['checks']['steady'] and y['profile']=='personal'
        previous[tag]=dict(ready_us=y['media'],result=digest(root/'result.json'),probe=m['probe'])
    now={}
    for tag in ('Entry','Start','Play'):
        t=cases[tag]
        assert t['place']==location and t['profile']=='personal'
        assert t['reserve'][:2]==[40,38] and t['used']==38 and t['retained']==[0,False,0]
        assert t['title_ms']<=t['reserve'][3]<t['top']
        assert t['timeline'][-1][1]>=13.8
        now[tag]=dict(ready_us=t['media'],logo_ms=t['start'][0],loaded_before_title_ms=t['top']-t['reserve'][3])
    before=median(d['ready_us'] for d in previous.values())
    after=median(d['ready_us'] for d in now.values())
    assert cases['Skip']['warm'][3]==5 and cases['Skip']['retained']==[0,False,0]
    for k in ('Now','First'):
        assert cases[k]['place']==location and cases[k]['checks']['accepted']
    return dict(previous=previous,installed=now,previous_median_us=before,installed_median_us=after,
        reduction=1-after/before,immediate_us=cases['First']['media'],early_skip_us=cases['Now']['media'],
        skip_after_load_us=cases['Skip']['media'])

def features():
    cases={}
    metrics={}
    for key in 'Entry Start Play Skip Now First Open Fast Names Fresh Saved Six Voice All Ed Fin'.split():
        cases[key],metrics[key]=evidence('cur'+key,AFTER)
    result=times(cases)
    assert cases['Open']['checks']['two-fades'] and set(cases['Open']['screens'])=={'rolling','navel','to_title','title'}
    fast=cases['Fast']
    assert len(fast['hits'])==12 and len({(row[0],row[1]) for row in fast['hits']})==12
    assert all(row[2]==row[3] and not row[4] for row in fast['hits']) and fast['checks']['ctrl-stop']
    assert cases['All']['story']==[True,'cancelled','player_skip',True,True]
    assert set(cases['All']['endings'])=={'asuka','kyo','hiyoko','naru','ai','kobato','misaki'}
    for k in ('Ed','Fin'):
        out=cases[k]['out_alpha']
        enter=cases[k]['in_alpha']
        assert out[-1][2]>=.96 and enter[0][1]>.9 and enter[-1][1]<.10
        assert all(x[2]<=y[2] for x,y in zip(out,out[1:]))
        assert all(x[1]>=y[1] for x,y in zip(enter,enter[1:]))
        assert (max(x[1] for x in out)>120)==(k=='Fin')
    rows=cases['Six']['volumes']
    assert [s[0] for s in rows]==[5,4,3,2,1,0] and all(s[4][1]=='line' and s[4][2]==s[0] for s in rows)
    assert not cases['Fresh']['prechoices']
    pre=cases['Names']['prechoices']
    assert len(pre)==4 and sum(row[1] for q in pre.values() for row in q)==9
    assert all(abs(row[3]-row[4])<=4 for row in cases['Names']['alignment'])
    original,prev=evidence('ctnPrior06',BEFORE)
    assert original['menu']==['汰架示','小鹰志','迦楼罗']
    assert cases['Names']['ota']==cases['Saved']['menu']==['鹰志','小鹰志','迦楼罗']
    for key,pin in original['marks'].items():
        assert key in ('menu','speaker','mention') and pin==digest(WIN/'ctnPrior06/map'/(key+'.bin'))
    roles={k[5:] for k in cases['Voice']['checks'] if k.startswith('role-')}
    assert roles==set(voice_port.ROLES) and not (GAME/'VoicePatch').exists()
    assert digest(PORT/'男主配音接口说明.md')==digest(HERE/'voice_port.md') and digest(PORT/'voice_port.py')==digest(HERE/'voice_port.py')
    lookup=voice_port.catalog(TABLE)
    assert voice_port.prepare(TEST,lookup)==(TEST/'index.json').read_bytes()
    assert len(reviewed()[0])==146
    return dict(checks=metrics,prior_save=prev,measurements=result,locations=len(lookup),
                voice={p.name:digest(p) for p in PORT.iterdir() if p.is_file()})

def check():
    verify()
    delta=load(BASE/'delta.json')
    report=load(WORK/'report.json')
    assert report['pack']==AFTER and report['manifest']==digest(WORK/'files.json')
    earlier=QA/'audit/iconsedition'
    prior=load(earlier/'report.json')
    assert prior['pack']==BEFORE and prior['manifest']==digest(earlier/'files.json')
    old=load(earlier/'files.json')
    new=load(WORK/'files.json')
    assert new.keys()==old.keys()|{CLIP} and {k for k in old if old[k]!=new[k]}=={PCK,'成品说明.md'}
    assert not any((GAME/k).exists() for k in ('private_probe.gd','private_mount.tscn','VoicePatch'))
    run=load(WIN/'curclean/result.json')
    assert run['ok'] and not run['issues'] and run['package']==delta['after']
    proof=dict(pack=AFTER,previous=BEFORE,delta=digest(BASE/'delta.json'),manifest=report['manifest'],
               bytes=report['release_bytes'],increase=report['release_bytes']-prior['release_bytes'],
               clean=digest(WIN/'curclean/result.json'),handoff=continuation(),
               recording=recorded(delta['after'],'curduo'),**features())
    save_json(WORK/'curtain.json',proof)
    print('Verified',len(new),proof['bytes'],proof['increase'],sum(x['checks'] for x in proof['checks'].values()),
          proof['measurements']['installed_median_us'],digest(WORK/'curtain.json'))

if __name__=='__main__':
    if sys.argv[1:]==['continuation']:print(continuation()['job'])
    elif len(sys.argv)==1:check()
    else:raise ValueError(sys.argv[1:])
