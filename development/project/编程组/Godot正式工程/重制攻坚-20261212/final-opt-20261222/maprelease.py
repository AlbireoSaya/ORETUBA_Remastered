"""One in-place UI revision; keep only the displaced scripts and bindings."""
from paths import *
from mapguide import PIN_BEFORE,install
from deploy import idle,managed,deploy,STATE
from description import guide,TITLE
from take_evidence import issued,load,regular

PIN_AFTER='613fff78d5d32174b8939b40dc02256e9bf24dd84effcea95520779a51c9862f'
ALLOWED={folder+'/'+k+'.gd' for folder,names in {
   'flowchart':'flow_canvas flow_cards flow_library flow_screen flow_sheets',
   'formal':'flow_guide_run flow_guide_state flow_route_atlas navigation player',
   'fast':'map_route map_paint','system':'help hub'
}.items() for k in names.split()}
BASE=QA/'map'/'prior-flow'
def fingerprint():
    return {name:digest(regular(GAME/name,GAME))for name in ('Wingless.exe',PCK,'WinglessRaster.dll','override.cfg')}
def inspect():
    idle()
    assert not (GAME/'private_probe.gd').exists()
    active=fingerprint()
    assert active[PCK]==PIN_BEFORE
    issued(active)
    pk,head,_=pck()
    prev=pk.parse((GAME/PCK).read_bytes())
    assert sha(pk.encode(head,prev))==PIN_BEFORE
    current={}
    install(prev,current)
    assert set(current)==ALLOWED and all(prev.get(k)!=v for k,v in current.items())
    assert pk.parse(regular(QA/'map/preview06.pck',QA).read_bytes())==current
    updated=prev|current
    assert sha(pk.encode(head,updated))==PIN_AFTER
    pk.verify_refs(updated)
    assert load(STATE)[TITLE]==digest(regular(GAME/TITLE,GAME))
    assert load(QA/'assembly.json')['pack']==PIN_BEFORE
    for k in ['assembly.json','owned.json']:
        safe_write(BASE/k,regular(QA/k,QA).read_bytes())
    safe_write(BASE/TITLE,(GAME/TITLE).read_bytes())
    old={k:prev[k] for k in current if k in prev}
    assert len(old)==12
    assert set(current)-set(old)=={'fast/map_paint.gd','fast/map_route.gd'}
    for k,v in old.items():safe_write(BASE/'scripts'/k,v)
    proof={'old':active,'after':active|{PCK:PIN_AFTER},'original':PIN,
       'updated':{k:sha(v) for k,v in current.items()},
       'previous':{k:sha(v) for k,v in old.items()},'prior_size':sum(len(x) for x in old.values()),
       'previous_guide':digest(BASE/TITLE),'new_guide':sha(guide())}
    save_json(BASE/'delta.json',proof)
    print('Frozen delta',PIN_BEFORE[:12],PIN_AFTER[:12],len(current),proof['prior_size'])
def verify():
    idle()
    d=load(BASE/'delta.json')
    assert d['old'][PCK]==PIN_BEFORE and d['after'][PCK]==PIN_AFTER
    assert d['after']==d['old']|{PCK:PIN_AFTER} and d['after']==fingerprint()
    a,b=issued(d['old']),issued(d['after'])
    assert a['inputs']==b['inputs'] and a.get('mix_period')==b.get('mix_period')==16
    assert digest(GAME/TITLE)==d['new_guide']==sha(guide()) and digest(BASE/TITLE)==d['previous_guide']
    assert digest(GAME/PCK)==load(STATE)[PCK]==load(QA/'assembly.json')['pack']==PIN_AFTER
    pk,head,_=pck()
    current=pk.parse((GAME/PCK).read_bytes())
    assert d['updated']=={k:sha(current[k]) for k in ALLOWED}
    old=current.copy()
    for k in ALLOWED:
        old.pop(k)
        if k in d['previous']:
            record=regular(BASE/'scripts'/k,BASE).read_bytes()
            assert sha(record)==d['previous'][k]
            old[k]=record
    assert sha(pk.encode(head,old))==PIN_BEFORE
    changes={}
    install(old,changes)
    assert current==old|changes
    print('Exact delta',len(changes),'of',len(current),'verified',digest(BASE/'delta.json'))
if __name__=='__main__':
    if sys.argv[1]=='publish':
        inspect()
        deploy()
        managed(TITLE,guide())
        verify()
    elif sys.argv[1]=='check':verify()
    elif sys.argv[1]=='prepare':inspect()
    else:raise ValueError(sys.argv[1])
