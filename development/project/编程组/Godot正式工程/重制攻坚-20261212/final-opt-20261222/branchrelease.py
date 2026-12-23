"""Build and verify one in-place guide update from the already deployed map."""
from paths import *
from maprelease import ALLOWED as V1_KEYS, PIN_AFTER as BEFORE, PIN_BEFORE as FIRST
from maprelease import BASE as V1, fingerprint, install
from deploy import idle,managed,deploy,STATE
from description import guide,TITLE
from take_evidence import issued,load,regular
import re

AFTER='ef03eb1105d71d5d954d54fa22837084b42817f4575b177edc1d3b678bbc9ef3'
PREVIEW='branch01'
ALLOWED={file+'.gd' for file in (
  'fast/map_paint','formal/flow_guide_state','formal/flow_guide_cg','formal/ui/story_choice_style',
  'flowchart/flow_canvas','formal/navigation','formal/player','flowchart/flow_library',
  'flowchart/flow_screen','flowchart/flow_sheets','system/help')}
BASE=QA/'map/prior-branches'
def previous(pk,head,now):
    # Reconstruct only in memory from the 12 displaced members, in order
    # to run the same source assembly as build.prepare exactly once.
    old=now.copy()
    hist=load(V1/'delta.json')
    assert hist['after'][PCK]==BEFORE and set(hist['updated'])==V1_KEYS
    for k in V1_KEYS:
        assert sha(old.pop(k))==hist['updated'][k]
        if k in hist['previous']:
            old[k]=regular(V1/'scripts'/k,V1).read_bytes()
            assert sha(old[k])==hist['previous'][k]
    assert sha(pk.encode(head,old))==FIRST
    return old
def changes(pk,head,now):
    assert sha(pk.encode(head,now))==BEFORE
    old=previous(pk,head,now)
    new={}
    install(old,new)
    assert old.keys()|new.keys()==now.keys()
    diff={k:v for k,v in new.items() if v!=now[k]}
    assert set(diff)==ALLOWED
    assert (now|diff)==(old|new)
    return diff
def prepare(label,freeze=False):
    idle()
    assert re.fullmatch('[a-zA-Z0-9_-]+',label) and not (GAME/'private_probe.gd').exists()
    active=fingerprint()
    assert active==load(V1/'delta.json')['after']
    issued(active)
    pk,head,_=pck()
    prev=pk.parse((GAME/PCK).read_bytes())
    diff=changes(pk,head,prev)
    refs=pk.verify_refs(prev|diff)
    pin=sha(pk.encode(head,prev|diff))
    path=QA/'map'/(label+'.pck')
    if not freeze:safe_write(path,pk.encode(head,diff))
    assert pk.parse(regular(path,QA).read_bytes())==diff
    print('Verified',label,pin,len(diff),refs,flush=True)
    if not freeze:return
    assert label==PREVIEW and pin==AFTER and load(STATE)[TITLE]==digest(GAME/TITLE)
    assert load(QA/'assembly.json')['pack']==BEFORE
    for k in ('assembly.json','owned.json'):
        safe_write(BASE/k,regular(QA/k,QA).read_bytes())
    safe_write(BASE/TITLE,regular(GAME/TITLE,GAME).read_bytes())
    for k in ALLOWED:safe_write(BASE/'scripts'/k,prev[k])
    proof={'old':active,'after':active|{PCK:AFTER},'original':PIN,'previous_delta':digest(V1/'delta.json'),
           'preview':digest(path),'updated':{k:sha(diff[k])for k in sorted(diff)},'previous':{k:sha(prev[k])for k in sorted(diff)},
           'prior_size':sum(len(prev[k])for k in ALLOWED),'previous_guide':digest(BASE/TITLE),'new_guide':sha(guide())}
    save_json(BASE/'delta.json',proof)
def verify():
    idle()
    d=load(BASE/'delta.json')
    assert d['after']==fingerprint()==d['old']|{PCK:AFTER} and d['old']==load(V1/'delta.json')['after']
    assert d['previous_delta']==digest(V1/'delta.json')
    a,b=issued(d['old']),issued(d['after'])
    assert a['inputs']==b['inputs'] and a.get('mix_period')==b.get('mix_period')==16
    assert digest(GAME/TITLE)==d['new_guide']==sha(guide()) and digest(BASE/TITLE)==d['previous_guide']
    assert digest(GAME/PCK)==load(STATE)[PCK]==load(QA/'assembly.json')['pack']==AFTER
    pk,head,_=pck()
    current=pk.parse(regular(GAME/PCK,GAME).read_bytes())
    assert d['updated']=={k:sha(current[k]) for k in ALLOWED}
    prev=current.copy()
    for k in ALLOWED:
        prev[k]=regular(BASE/'scripts'/k,BASE).read_bytes()
        assert sha(prev[k])==d['previous'][k]
    diff=changes(pk,head,prev)
    assert current==prev|diff and d['preview']==digest(QA/'map'/(PREVIEW+'.pck'))
    assert sha(pk.encode(head,diff))==d['preview'] and sha(pk.encode(head,current))==AFTER
    print('Matched current, previous and original optimized package.',len(diff),len(current),digest(BASE/'delta.json'))
if __name__=='__main__':
    if sys.argv[1]=='preview':prepare(sys.argv[2])
    elif sys.argv[1]=='publish':
        prepare(PREVIEW,True)
        deploy(expected_pin=AFTER)
        managed(TITLE,guide())
        verify()
    elif sys.argv[1]=='check':verify()
    else:raise ValueError(sys.argv[1])
