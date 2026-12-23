"""Assemble from the unchanged input. Keep only the changed scripts for rollback."""
from paths import *
from remake import RETIRED,RETIRE_PIN
from curtain_release import AFTER as BEFORE, BASE as PREV, fingerprint
from deploy import deploy,managed,idle,STATE
from take_evidence import load,regular,issued
from description import TITLE,guide
from build import prepare
import re

BASE=QA/'remake'/'prior'
AFTER='dd4f882e3f1b14f219bc33f5a3f0c0672ca0e0b188c78f85412ab0772c178609'
LABEL='rem02'

def snapshot():
    idle()
    state=load(PREV/'delta.json')
    assert state['after']==fingerprint() and state['after'][PCK]==BEFORE==load(QA/'assembly.json')['pack']
    assert state['new_guide']==digest(GAME/TITLE)==load(STATE)[TITLE]
    issued(state['after'])
    for k in ['assembly.json','owned.json']:
        safe_write(BASE/k,regular(QA/k,QA).read_bytes())
    safe_write(BASE/TITLE,regular(GAME/TITLE,GAME).read_bytes())

def write_diff(label,final=False):
    assert re.fullmatch('[a-zA-Z0-9_-]+',label)
    snapshot()
    import extra_tables
    pk,head,src,new,tables,paths=prepare(False,{})
    prev=pk.parse((GAME/PCK).read_bytes())
    whole=src|new
    for k in extra_tables.embedded(src):whole.pop(k)
    for k in src:
        if k.startswith('portrait-reuse/') and k.endswith('.png'):whole.pop(k)
    diff={k:v for k,v in whole.items()if prev.get(k)!=v}
    removed=set(prev)-set(whole)
    assert removed=={RETIRED} and sha(prev[RETIRED])==RETIRE_PIN
    assert diff.keys()==ALLOWED and set(whole)<=set(prev)
    assert sha(pk.encode(head,prev))==BEFORE
    pin=sha(pk.encode(head,whole))
    path=QA/'map'/(label+'.pck')
    original=prev.copy()
    del original[RETIRED]
    if not final:safe_write(path,pk.encode(head,diff))
    assert pk.parse(regular(path,QA).read_bytes())==diff and whole==original|diff
    print(label,pin,len(diff),pk.verify_refs(whole),digest(path),list(diff),flush=True)
    if not final:return
    assert label==LABEL and pin==AFTER and set(diff)==ALLOWED
    for k in sorted(ALLOWED|removed):safe_write(BASE/'scripts'/k,prev[k])
    save_json(BASE/'delta.json',{'old':fingerprint(),'after':fingerprint()|{PCK:pin},'base':PIN,
        'prior_delta':digest(PREV/'delta.json'),'preview':digest(path),'removed':{RETIRED:RETIRE_PIN},
        'updated':{k:sha(diff[k])for k in sorted(diff)},'previous':{k:sha(prev[k])for k in sorted(ALLOWED|removed)},
        'prior_size':sum(len(prev[k])for k in ALLOWED|removed),'previous_guide':digest(BASE/TITLE),'new_guide':sha(guide())})
def verify():
    idle()
    d=load(BASE/'delta.json')
    assert d['after']==fingerprint()==d['old']|{PCK:AFTER} and d['old']==load(PREV/'delta.json')['after']
    assert d['prior_delta']==digest(PREV/'delta.json')
    assert d['removed']=={RETIRED:RETIRE_PIN}
    assert d['new_guide']==sha(guide())==digest(GAME/TITLE)
    assert digest(BASE/TITLE)==d['previous_guide'] and load(BASE/'owned.json')[PCK]==BEFORE
    assert load(STATE)[PCK]==load(QA/'assembly.json')['pack']==AFTER
    a,b=issued(d['old']),issued(d['after'])
    assert a['inputs']==b['inputs'] and a.get('mix_period')==b.get('mix_period')==16
    pk,head,_=pck()
    whole=pk.parse(regular(GAME/PCK,GAME).read_bytes())
    assert d['updated']=={k:sha(whole[k])for k in ALLOWED}
    assert RETIRED not in whole
    assert not [k for k,v in whole.items() if k.endswith('.gd') and any(txt.encode() in v for txt in ('七线全通','七 线 全 通','AllClear','全通画面','全通纪念','_grand','FX.cue("all")'))]
    old=whole.copy()
    for k in ALLOWED|{RETIRED}:
        if k in d['previous']:
            old[k]=regular(BASE/'scripts'/k,BASE).read_bytes()
            assert sha(old[k])==d['previous'][k]
    assert sha(pk.encode(head,old))==BEFORE
    diff=pk.parse(regular(QA/'map'/(LABEL+'.pck'),QA).read_bytes())
    assert sha(old.pop(RETIRED))==RETIRE_PIN
    assert old|diff==whole and d['preview']==digest(QA/'map'/(LABEL+'.pck')) and diff.keys()==ALLOWED
    print('Verified installed release and prior version.',AFTER,len(diff),pk.verify_refs(whole))
ALLOWED={
    "system/settings.gd","formal/ui/preferences.gd","flowchart/flow_sheets.gd",
    "motion/bridge.gd","formal/title_startup.gd","gallery/gallery.gd",
    "formal/ui/ending/library.gd","formal/ui/ending/photo.gd","formal/ui/story_completion.gd",
    "formal/ui/interface_audio.gd","system/help.gd","gallery/viewer.gd",
}
if __name__=='__main__':
    if sys.argv[1]=='preview':write_diff(sys.argv[2])
    elif sys.argv[1]=='publish':
        write_diff(LABEL,True)
        deploy(expected_pin=AFTER)
        managed(TITLE,guide())
        verify()
    elif sys.argv[1]=='check':verify()
    else:raise ValueError(sys.argv[1])
