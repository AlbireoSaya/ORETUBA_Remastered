"""Narrow certification for the settings update, ending removal and recording compatibility."""
from paths import *
from remake_release import BASE,BEFORE,AFTER,verify
from take_evidence import load,can_continue
from branchproof import recorded,evidence
from common_jobs import Targets
from record import seeds_for
from remake_zip import AUDIT as WORK

WIN=QA/'windows'
PREVIOUS=QA/'audit'/'curtainfinal'
def continuation():
    delta=load(BASE/'delta.json')
    current=delta['after']
    last=load(PREVIOUS/'curtain.json')['handoff']
    icons=load(QA/'map/icons-continue.json')
    earlier=load(QA/'map/branches-continue.json')
    assert last['actual_package']==delta['old'] and current[PCK]==AFTER
    for prev in (last['actual_package'],icons['actual_package'],earlier['actual_package'],earlier['original'],earlier['chart']):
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


def features():
    outputs={}
    proofs={}
    for tag in ('remTitle','remPersonal','remShelf','remFinish','remArt','remCG','remBoot','remSeven'):
        d,p=evidence(tag,AFTER)
        assert d['profile']==('personal' if tag in ('remPersonal','remFinish') else 'cleared')
        outputs[tag],proofs[tag]=d,p
    for tag,tests in {
        'remTitle':['auto-gate','auto-map','hints-return','saved','loaded','escape-return','on','off'],
        'remPersonal':['auto-gate','reset','title'],
        'remFinish':['personal-still','seven-no-extra','new-profile','legacy-safe','normal-results'],
        'remArt':['story-guide','story-back','starts-static','animates-on','original','animates-resume','title-unaffected'],
        'remCG':['release','quality-auto','assist','search-hit','reduced','matching-art','still-locked-off'],
        'remBoot':['startup-saved','restored-low','switch-state','live-restored','still-locked-boot'],
        'remSeven':['film-list-back','story-policy','story-other-input','story-cleanup','op-still-interactive']
    }.items():
        assert all(outputs[tag]['checks'][key] for key in tests)
    people=['asuka','kyo','misaki','hiyoko','naru','ai','kobato']
    for tag in ['remShelf','remFinish']:
        s=outputs[tag]
        assert s['checks']['only-seven'] and s['checks']['old-entry-blocked']
        assert s['rail']==[[key,182+n*96,277+n*96] for n,key in enumerate(people)]
    stills=outputs['remCG']['states']|outputs['remBoot']['states']
    assert len({v[0][2] for v in stills.values()})==1
    for k in ('initial','off','boot','restored'):
        assert stills[k][1:]==(['disabled',0] if k in ('off','boot') else ['playing',1])
    films=outputs['remSeven']['endings']
    assert sorted(films)==sorted(people)
    return dict(checks=proofs,artwork=stills,endings=films)

def check():
    verify()
    delta=load(BASE/'delta.json')
    report=load(WORK/'report.json')
    assert report['pack']==AFTER and report['manifest']==digest(WORK/'files.json')
    earlier=PREVIOUS
    prior=load(earlier/'report.json')
    assert prior['pack']==BEFORE and prior['manifest']==digest(earlier/'files.json')
    old=load(earlier/'files.json')
    new=load(WORK/'files.json')
    assert new.keys()==old.keys() and {k for k in old if old[k]!=new[k]}=={PCK,'成品说明.md'}
    assert not any((GAME/k).exists() for k in ('private_probe.gd','private_mount.tscn','VoicePatch'))
    run=load(WIN/'remclean/result.json')
    assert run['ok'] and not run['issues'] and run['package']==delta['after']
    proof=dict(pack=AFTER,previous=BEFORE,delta=digest(BASE/'delta.json'),manifest=report['manifest'],
               bytes=report['release_bytes'],increase=report['release_bytes']-prior['release_bytes'],
               clean=digest(WIN/'remclean/result.json'),handoff=continuation(),
               recording=recorded(delta['after'],'remduo'),**features())
    save_json(WORK/'remake.json',proof)
    print('Verified',len(new),proof['bytes'],proof['increase'],sum(x['checks'] for x in proof['checks'].values()),
          proof['endings'],digest(WORK/'remake.json'))

if __name__=='__main__':
    if sys.argv[1:]==['continuation']:print(continuation()['job'])
    elif len(sys.argv)==1:check()
    else:raise ValueError(sys.argv[1:])
