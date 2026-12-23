"""Recheck the user-facing controls and old classroom in a fixed installed-data candidate."""
from evidence import *
from posture import cohorts, cuts
from measure import voice
def data(label):
    obj=read(U/label/'probe.json')
    assert not obj['errors']
    return obj['details']
def stage(label):
    latest=data(label)['stage']
    old=data('stage01')['stage']
    known=data('fringetitle03')['stage']
    assert latest['ok'] and not latest['failures'] and latest['checks']==known['checks']==140
    assert known['titles']==latest['titles']
    assert old['classroom']==known['classroom']==latest['classroom']
    assert len(latest['titles'])==15 and len(latest['classroom']['frames'])==14
    diff={k:sorted(j for j in v if v[j]!=old['titles'][k][j])for k,v in latest['titles'].items()if v!=old['titles'][k]}
    assert diff=={k:['blink','closed'] for k in ['mis74a','mis76']}
    assert all(set(t)=={'blink','breath','clear','closed','hair','neutral','title','modules'}for t in latest['titles'].values())
    return dict(reference='stage01',intermediate='fringetitle03',tag=label,checks=latest['checks'],
                title_pictures=15*7,changed=diff,classroom_raw=len(known['classroom']['frames']),voice_pairs=len(known['classroom'])-1)
def integration(bundle,labels):
    pack=read(U/bundle/'staged.json')
    import cohort
    mapping=cohort.connect(pack)
    sources={k:cohort.origin(v,pack,mapping) for k,v in labels.items()}
    receipts={k:run(v,{'packed'},sources[k]) for k,v in labels.items()}
    views={k:data(v)for k,v in labels.items()}
    ready=views['keys']
    controls=ready['controls']
    assert ready['unlocks']['masks']==128 and controls['ok'] and controls['checks']==222
    assert ready['unlocks']==data('keys02')['unlocks']
    speakers=views['tracks']
    measured=voice(labels['tracks'])
    assert len(speakers['tracks']['entries'])==35 and len(measured)>=34
    speaker_open={k:q['change']['pixels']for k,q in measured.items() if 'change'in q}
    assert len(speaker_open)==34 and min(speaker_open.values())>0
    assert all(measured[k]['id']=='portrait:'+k+'01' for k in ['dai','mit'])
    assert set(speaker_open)==set(read(SRC/'motion/voices/index.json'))
    pending=views['pending']['pending']
    expected=read(T/'packed07/probe.json')['details']['pending']
    assert [p['name']for p in pending]==[p['name']for p in expected]
    legacy=views['legacy']
    old=read(T/'packed05/probe.json')['details']
    assert legacy['alias05']==old['alias05'] and legacy['classic']==old['classic']==views['title']['stage']['classroom']['frames']
    assert len(legacy['classic'])==14
    media=views['media']
    first=read(T/'packed04/probe.json')['details']
    b=media['boundary']
    assert b==first['boundary'] and b['uses_external'] and b['stored']==1932
    ex=media['exercise']
    assert ex['ok'] and not ex['errors'] and ex['components']['available']==135
    assert len(ex['components']['samples'])==25 and all(x['all_bytes'] for x in ex['components']['samples'].values())
    assert len(media['cuts']['pairs'])==20
    assert set(media['voices'])==set(speaker_open) and not media['silent']['playing'] and not media['silent']['available']
    for k,row in media['voices'].items():
        assert row['before']['playing'] and row['opened']>.05 and not row['after']['playing'] and not row['after']['active']
    ctl=views['bridge']
    assert ctl['loop']['ok'] and ctl['transit']['ok'] and ctl['bridge']['ok']
    assert ctl['loop']['checks']>=121 and ctl['transit']['checks']>=165
    assert len(ctl['bridge']['weights'])==35 and ctl['bridge']['hiy_pause_pixels_changed']
    menu=views['family']['menu']
    assert menu['ok'] and not menu['failures'] and menu['checks']==1968
    return dict(pack=pack['pack'],labels=labels,captured_packages={k:v['pack'] for k,v in sources.items()},probes={k:v['hashes']['probe.json']for k,v in receipts.items()},
        aliases=legacy['alias05']['matches'],teacher=stage(labels['title']),switches=cuts(labels['cuts']),
        actor_pairs=cohorts(labels['family']),temporal_samples=len(pending),mouth_change_pixels=speaker_open,
        menu=menu['checks'],source_count=b['stored'],seek_checks=len(b['checks']),assembly=len(ex['components']['samples']),
        unlocks=ready['unlocks'],keys=controls['checks'],loop=ctl['loop']['checks'],speech=ctl['transit']['checks'])
if __name__=='__main__':
    stage_tag=sys.argv[1]
    result=integration(stage_tag,dict(arg.split('=',1)for arg in sys.argv[2:]))
    persist(stage_tag+'-integration',result)

