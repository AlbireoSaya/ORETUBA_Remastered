"""Cross-check the installed story icons, old save handoff and the raw player captures."""
from readerrelease import BASE,BEFORE,AFTER,ALLOWED,verify
from paths import *
from branchproof import evidence,recorded
from take_evidence import regular,load,can_continue
from common_jobs import Targets
from record import seeds_for

WORK=QA/'audit/iconsedition'
WIN=QA/'windows'
HANDOFF=QA/'map/icons-continue.json'

def continuation():
    delta=load(BASE/'delta.json')
    current=delta['after']
    last=load(QA/'map/branches-continue.json')
    assert last['actual_package']==delta['old']
    for previous in (last['original'],last['chart'],delta['old']):
        assert can_continue(previous,current)
        assert not can_continue(current,previous)
        assert not can_continue(previous,current|{'WinglessRaster.dll':'0'*64})
    assert not can_continue(current|{PCK:PIN},current)
    graph=Targets(['common-004'],current,['finalnext'])
    assert graph.reuse==last['prior'] and set(graph.reuse)=={'common-002','common-003'}
    job=graph.bind('common-004')
    files=seeds_for(job,graph.files,current)
    hashes=[entry['sha256']for entry in files]
    assert files and hashes==last['seeds']
    proof=dict(actual_package=current,prior=graph.reuse,job=job['job_id'],seeds=hashes)
    save_json(HANDOFF,proof)
    print('Two prior takes retained with their original identities. Bound',job['job_id'],len(files))

def check():
    verify()
    delta=load(BASE/'delta.json')
    assert set(delta['updated'])==ALLOWED and len(ALLOWED)==6
    assert load(HANDOFF)['actual_package']==delta['after']
    report=load(WORK/'report.json')
    assert report['pack']==AFTER and digest(WORK/'files.json')==report['manifest']
    old=QA/'audit/branchedition'
    oldreport=load(old/'report.json')
    assert oldreport['pack']==BEFORE and oldreport['manifest']==digest(old/'files.json')
    files=load(WORK/'files.json')
    earlier=load(old/'files.json')
    assert files.keys()==earlier.keys() and {k for k in files if files[k]!=earlier[k]}=={PCK,'成品说明.md'}
    stand=load(WIN/'iconsclean/result.json')
    assert stand['ok'] and not stand['issues'] and stand['package']==delta['after']
    tests={}
    metrics={}
    for key in ['Live','Fit','Eight','EightP','Chart']:
        tests[key],metrics[key]=evidence('icons'+key,AFTER)
    live=tests['Live']
    assert live['profile']=='cleared' and live['all_ages']
    assert all(w==1920 and h==1080 for w,h,_ in live['screens'].values())
    for name,index,gem,picture in [('wish',0,True,False),('amber',1,False,True),('twin',0,True,True)]:
        play=live['play'][name]
        assert play['clicks']>0 and play['menu'][0]==play['source'] and not any(r[4] for r in play['seen'])
        assert [(r[5],r[6])for r in play['seen']]==[(gem,picture) if i==index else (False,False) for i in (0,1)]
        assert name in metrics['Live']['screens']
        if not picture:continue
        assert live['chosen'][name][:2]==['row-'+str(index)]*2
        assert live['retained'][name][0]==live['retained'][name][1]
        a,b=live['movement'][name]
        assert a[0]!=b[0] and a[1:]==b[1:]
        assert live['still'][name][0]==live['still'][name][1]
        assert name+'_off' in live['screens'] and name+'_selected' in live['screens']
    assert live['play']['blue']['seen'][1][4] and len(live['play']['third']['seen'])==3
    for tag,route in [('wish_Diamond','渡来明日香线'),('twin_Diamond','山科京线')]:
        assert tag.split('_')[0]+'_hover' in live['screens'] and live['hover'][tag][0][:2]==['流程必选',route]
        assert live['checks']['hover-box-'+tag]
    for tag in ['twin_CG','amber_CG']:
        note,count,*_=live['hover'][tag]
        assert tag.split('_')[0]+'_hover' in live['screens'] and note[:2]==['回收CG','分支 CG'] and count>0 and (str(count)+' 张')in note[2]
        assert live['checks']['hover-box-'+tag]
    assert live['checks']['both-twin'] and all(live['checks']['off-row-'+k] and live['checks']['hover-body-'+k] for k in ['twin','amber','wish'])
    assert live['checks']['first-enable-twin']
    for key in ('twin_fresh','twin','amber'):
        assert live['checks']['off-state-'+key] and live['checks']['no-visit-'+key]
        assert key+'_no_guide' in live['screens'] and all(live['checks']['unassisted-'+key+str(i)] for i in (0,1))
    from PIL import Image
    original=regular(WIN/'readPrior1/map/blue.png',WIN)
    assert digest(original)=='f04a6f1bc86cc8f39d96c6a48449d9ca7763f3331a906b2e2140169dd5174e77'
    def rows(path):
        with Image.open(path) as im:
            assert im.mode=='RGBA' and im.size==(1920,1080)
            buf=im.tobytes()
        return b''.join(buf[(y*1920+609)*4:(y*1920+1311)*4] for y in range(458,623))
    pixels=rows(original)
    assert pixels==rows(WIN/'iconsLive/map/blue.png')
    fit=tests['Fit']['stats']
    assert fit['count']==(fit['unique']+2)*17 and fit['unique']>=85 and fit['min_gap']>=1. and fit['max']>2
    for mode,tag in [('cleared','Eight'),('personal','EightP')]:
        sample=tests[tag]
        assert sample['profile']==mode and sample['cases']['permitted']['mark']==('branch_cg' if mode=='cleared' else 'cg')
        assert all(not item['mark'] for item in sample['cases'].values() if item['rating'])
    proof=dict(pack=AFTER,previous=BEFORE,delta=digest(BASE/'delta.json'),bytes=report['release_bytes'],
               increase=report['release_bytes']-oldreport['release_bytes'],files=len(files),manifest=report['manifest'],
               checks=metrics,fit=fit,unchanged_buttons=sha(pixels),hover=live['hover'],
               clean=digest(WIN/'iconsclean/result.json'),handoff=digest(HANDOFF),
               recording=recorded(delta['after'],'iconsduo'))
    save_json(WORK/'icons.json',proof)
    print('Verified the sole installed game and original window captures.',len(files),proof['bytes'],proof['increase'],sum(x['checks'] for x in metrics.values()),digest(WORK/'icons.json'))
if __name__=='__main__':
    if sys.argv[1:]==['prepare-recording']:continuation()
    elif len(sys.argv)==1:check()
    else:raise ValueError(sys.argv[1:])
