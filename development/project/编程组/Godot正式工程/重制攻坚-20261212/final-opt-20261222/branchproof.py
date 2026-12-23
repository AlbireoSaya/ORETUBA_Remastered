"""Verify the two progress modes, branch markers, and the continuation chain."""
from branchrelease import BASE, V1, FIRST, BEFORE, AFTER, ALLOWED, verify
from paths import *
from take_evidence import regular,load,issued,can_continue
from common_jobs import Targets
from record import seeds_for
import sys

WORK=QA/'audit/branchedition'
WIN=QA/'windows'
HANDOFF=QA/'map/branches-continue.json'

def continuation():
    delta=load(BASE/'delta.json')
    current=delta['after']
    first=load(V1/'delta.json')['old']
    prior=delta['old']
    assert [k[PCK]for k in (first,prior,current)]==[FIRST,BEFORE,AFTER]
    for previous in (first,prior):
        assert can_continue(previous,current)
        assert not can_continue(current,previous)
        assert not can_continue(previous,current|{'WinglessRaster.dll':'0'*64})
    assert not can_continue(current|{PCK:PIN},current)
    graph=Targets(['common-004'],current,['finalnext'])
    expected=load(QA/'map/continuation.json')
    assert graph.reuse==expected['prior'] and set(graph.reuse)=={'common-002','common-003'}
    job=graph.bind('common-004')
    files=seeds_for(job,graph.files,current)
    hashes=[entry['sha256']for entry in files]
    assert files and hashes==expected['seeds']
    proof=dict(actual_package=current,original=first,chart=prior,prior=graph.reuse,job=job['job_id'],seeds=hashes)
    save_json(HANDOFF,proof)
    print('Prior takes verified, forward only',len(graph.reuse),len(files),job['job_id'])

def evidence(tag,pin=AFTER):
    root=WIN/tag/'map'
    file=regular(root/'result.json',root)
    data=load(file)
    info=load(regular(root/'monitor.json',root))
    assert data['pin']==info['pck']==pin and data['ok'] and data['all_ages'] and not data.get('change'),tag
    assert info['probe']==digest(regular(root/'test.gd',root)) and not info['errors'] and not data['errors']
    assert data['checks'] and all(value is True for value in data['checks'].values()),tag
    screens={}
    for group in ('screens','panels'):
        for label,(w,h,image) in data.get(group,{}).items():
            assert label.replace('-','_').isidentifier() and label not in screens and w>800 and h>360
            assert digest(regular(root/(label+'.png'),root))==image
            screens[label]=image
    return data,dict(folder=str(root.relative_to(QA)),result=digest(file),probe=info['probe'],checks=len(data['checks']),screens=screens)

def recorded(identity,batch='branchduo'):
    assert batch in ('branchduo','iconsduo','curduo','remduo')
    root=LAB/'并发录制'/batch
    assert load(root/'plan.json')['package']==identity
    info=load(root/'batch.json')
    assert info['ok'] and info['lanes']==info['overlapping_video']==2
    items=[]
    for k in ('001','002'):
        folder=root/k
        take=load(folder/'receipt.json')
        master=load(folder/'master.json')
        assert take['closed'] and take['package']==identity and take['media']==master
        assert master['native_pcm_exact'] and master['native_rgb_exact']
        assert digest(regular(folder/'master.mkv',folder))==master['sha256']
        assert digest(regular(folder/'view.mp4',folder))==master['mp4']['sha256']
        assert take['terminal']['code']==0 and take['terminal']['all_ages']
        items.append(dict(frames=master['frames'],master=master['sha256'],view=master['mp4']['sha256'],pid=take['pid']))
    assert items[0]['pid']!=items[1]['pid']
    return dict(lanes=2,seconds=info['total_s'],overlap=info['overlapping_video'],takes=items)

def check():
    verify()
    delta=load(BASE/'delta.json')
    assert set(delta['updated'])==ALLOWED and len(ALLOWED)==11
    assert load(HANDOFF)['actual_package']==delta['after']
    report=load(WORK/'report.json')
    assert report['pack']==AFTER and digest(WORK/'files.json')==report['manifest']
    old=QA/'audit/chartedition'
    oldreport=load(old/'report.json')
    assert oldreport['pack']==BEFORE and oldreport['manifest']==digest(old/'files.json')
    files=load(WORK/'files.json')
    earlier=load(old/'files.json')
    assert files.keys()==earlier.keys() and {k for k in files if files[k]!=earlier[k]}=={PCK,'成品说明.md'}
    stand=load(WIN/'goldclean/result.json')
    assert stand['ok'] and not stand['issues'] and stand['package']==delta['after']
    tests={}
    metrics={}
    previous={}
    for key in ['Eight','EightP','Toggle','Pages','Chart','Reload','Personal','Truth','TruthP','Layout','Dual','Joint']:
        tests[key],metrics[key]=evidence('gold'+key)
    for suffix,mode in [('','cleared'),('P','personal')]:
        baseline,previous[suffix or 'C']=evidence('branchPrior'+suffix,BEFORE)
        truth=tests['Truth'+suffix]
        ui=tests['Eight'+suffix]
        assert baseline['profile']==truth['profile']==ui['profile']==mode
        assert baseline['stats']==truth['stats'] and truth['light']==baseline['light']
        assert baseline['collection']==truth['collection']==[True,True,True,False]
        assert baseline['restored'] and truth['restored']
        assert not baseline['auto_before'] and truth['auto_before']==(mode=='cleared')
        assert sorted([int(item[2][0][1]) for item in truth['stats']])==[42,43]
        assert all(x[1] and x[4] for x in truth['stats'])
        assert baseline['old_predicate']==truth['old_predicate']==(mode=='personal')
        desired='cg' if mode=='personal' else 'branch_cg'
        for menu in baseline['unfiltered']:
            assert menu[1][3]==('cg' if mode=='personal' else '')
        for menu in truth['unfiltered']:
            assert menu[1][3]==desired and not menu[1][4] and not menu[0][3]
        for key in ['filtered','permitted','filtered-again']:
            sample=ui['cases'][key]
            assert sample['rating']==(key!='permitted')
            assert sample['mark']==(desired if key=='permitted' else '') and not sample['recommended']
            assert sample['beacon']==('cg' if key=='permitted' else '')
        assert all(ui['motion']) and ui['motion'][0]!=ui['motion'][1]
        assert set(ui['panels'])=={'chapter8','selected8','first8'} and ui['checks']['other-selected']
    switch=tests['Toggle']
    assert [row[:2] for row in switch['switches']]==[['cleared',0],['personal',0],['cleared',0]]
    assert [row[-1]for row in switch['switches']]==[False,False,True]
    assert switch['plan']['hero']=='asuka' and switch['plan']['node_id']=='OT:s01_14j1.sob'
    assert tests['Pages']['phase']==[0,0] and len(tests['Pages']['pages'])==7
    for key in ('Chart','Reload','Personal'):
        data=tests[key]
        assert data['guide_phase']==([2,2]if key=='Personal' else [0,0])
        assert data['final']['scene']=='OTR:s03c_06a.tob' and data['final']['step']=='line-2'
        assert data['checks']['player-choice'] and data['checks']['back'] and data['checks']['no-direct']
    assert tests['Personal']['checks']['lock-at-arrival'] and tests['Personal']['checks']['locked-before']
    assert tests['Joint']['summary']['phase']==[0,1,2] and tests['Joint']['checks']['resume-original']
    for name,hashes in tests['Dual']['frames'].items():
        assert all(hashes) and (hashes[0]!=hashes[1])==(name in ('light','spark'))
    layout=tests['Layout']
    assert layout['live']==[410,85,24] and len(layout['sizes'])==95
    assert {60,90,120}.issubset(x[6]for x in layout['sizes'])
    assert all(0<row[0]<=row[1] and row[3]<=row[4]+.1 and row[5]>0 for row in layout['sizes'])
    output=dict(pack=AFTER,delta=digest(BASE/'delta.json'),manifest=report['manifest'],size=report['release_bytes'],
        growth=report['release_bytes']-oldreport['release_bytes'],windows=metrics,old=previous,
        total_checks=sum(i['checks']for i in metrics.values()),standalone=stand,history=switch['switches'],
        chosen=tests['Eight']['cases'],unlocked=tests['EightP']['cases'],collection=tests['TruthP']['collection'],
        continuation=digest(HANDOFF),layout=layout['live'],stress=[60,90,120],recording=recorded(delta['after']))
    save_json(WORK/'hints.json',output)
    print({k:output[k]for k in ['pack','size','growth','total_checks']},'frames',[i['frames']for i in output['recording']['takes']])
if __name__=='__main__':
    if sys.argv[1:] == ['prepare-recording']:continuation()
    elif sys.argv[1:]==[]:check()
    else:raise ValueError(sys.argv[1:])
