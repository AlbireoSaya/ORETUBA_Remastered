"""Assemble from the unchanged input. Keep only the changed scripts for rollback."""
from paths import *
from curtain import CLIP,CLIP_SHA,FILM,CUE,CUE_SHA
from readerrelease import AFTER as BEFORE, BASE as PREV, fingerprint
from deploy import deploy,managed,idle,STATE
from take_evidence import load,regular,issued
from description import TITLE,guide
from build import prepare
import re

QA_STAGE=QA/'curtain'
BASE=QA_STAGE/'prior'
AFTER='caca413de37b11c1599b23593c2488f78eebde75948b2dea30c5566bcf9da99a'
LABEL='ctn09'

def snapshot():
    idle()
    state=load(PREV/'delta.json')
    assert state['after']==fingerprint() and state['after'][PCK]==BEFORE==load(QA/'assembly.json')['pack']
    assert state['new_guide']==digest(GAME/TITLE)==load(STATE)[TITLE]
    issued(state['after'])
    for k in ['assembly.json','owned.json']:
        if not (BASE/k).exists():
            assert CLIP not in load(STATE) and not (GAME/CLIP).exists()
            safe_write(BASE/k,regular(QA/k,QA).read_bytes())
    safe_write(BASE/TITLE,regular(GAME/TITLE,GAME).read_bytes())
    assert digest(FILM)==CLIP_SHA and digest(CUE)==CUE_SHA
    managed(CLIP,FILM.read_bytes())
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
    assert set(prev)<=set(whole) and all(k.endswith('.gd')or k=='fast/maker.bin' for k in diff)
    assert sha(pk.encode(head,prev))==BEFORE
    pin=sha(pk.encode(head,whole))
    path=QA/'map'/(label+'.pck')
    if not final:safe_write(path,pk.encode(head,diff))
    assert pk.parse(regular(path,QA).read_bytes())==diff and whole==prev|diff
    print(label,pin,len(diff),pk.verify_refs(whole),digest(path),list(diff),flush=True)
    if not final:return
    assert label==LABEL and pin==AFTER and set(diff)==ALLOWED
    for k in diff.keys()&prev.keys():safe_write(BASE/'scripts'/k,prev[k])
    save_json(BASE/'delta.json',{'old':fingerprint(),'after':fingerprint()|{PCK:pin},'base':PIN,
        'prior_delta':digest(PREV/'delta.json'),'preview':digest(path),'clip':digest(GAME/CLIP),'se':sha(diff['fast/maker.bin']),
        'updated':{k:sha(diff[k])for k in sorted(diff)},'previous':{k:sha(prev[k])for k in sorted(diff)if k in prev},
        'prior_size':sum(len(prev[k])for k in diff if k in prev),'previous_guide':digest(BASE/TITLE),'new_guide':sha(guide())})
def verify():
    idle()
    d=load(BASE/'delta.json')
    assert d['after']==fingerprint()==d['old']|{PCK:AFTER} and d['old']==load(PREV/'delta.json')['after']
    assert d['prior_delta']==digest(PREV/'delta.json')
    assert d['clip']==digest(GAME/CLIP)==CLIP_SHA==digest(FILM) and d['se']==CUE_SHA==digest(CUE)
    assert d['new_guide']==sha(guide())==digest(GAME/TITLE)
    assert digest(BASE/TITLE)==d['previous_guide'] and load(BASE/'owned.json')[PCK]==BEFORE
    assert load(STATE)[PCK]==load(QA/'assembly.json')['pack']==AFTER
    a,b=issued(d['old']),issued(d['after'])
    assert a['inputs']==b['inputs'] and a.get('mix_period')==b.get('mix_period')==16
    pk,head,_=pck()
    whole=pk.parse(regular(GAME/PCK,GAME).read_bytes())
    assert d['updated']=={k:sha(whole[k])for k in ALLOWED}
    old=whole.copy()
    for k in ALLOWED:
        old.pop(k)
        if k in d['previous']:
            old[k]=regular(BASE/'scripts'/k,BASE).read_bytes()
            assert sha(old[k])==d['previous'][k]
    assert sha(pk.encode(head,old))==BEFORE
    diff=pk.parse(regular(QA/'map'/(LABEL+'.pck'),QA).read_bytes())
    assert old|diff==whole and d['preview']==digest(QA/'map'/(LABEL+'.pck')) and diff.keys()==ALLOWED
    print('Verified installed release and prior version.',AFTER,len(diff),pk.verify_refs(whole))
ALLOWED={
    "fast/extra_voice.gd",
    "fast/last_frame.gd",
    "fast/maker.bin",
    "fast/maker.gd",
    "fast/title_buffer.gd",
    "flowchart/flow_screen.gd",
    "formal/flow_route_choices.gd",
    "formal/manuscript.gd",
    "formal/ot_opening_movie.gd",
    "formal/ot_opening_source_wait.gd",
    "formal/ota_menu_boundary.gd",
    "formal/player.gd",
    "formal/presentation_movie.gd",
    "formal/title_startup.gd",
    "formal/ui/ending/film.gd",
    "formal/ui/ending/photo.gd",
    "formal/ui/h12_chapter_picker.gd",
    "formal/ui/h12_reader.gd",
    "formal/ui/player_ui.gd",
    "system/help.gd",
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
