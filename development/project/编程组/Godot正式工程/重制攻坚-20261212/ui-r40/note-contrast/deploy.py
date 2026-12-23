"""Validate and publish only the qualified PCK. The active profile is never opened."""
import os, sys, json, re, datetime
from pathlib import Path
from build import HERE, BASE, pk, v
import publish as pub

PREVIOUS="487c5634e6070f87952a237f709917e6dd05dd537788f652676aa96b8312d84d"
CURRENT="bd3931450894688f8fdb2d2ac0e537cfa96db8c0e788df930cca94e0706d6827"
SAVE=v.ROOT/'备份/我们没有翅膀 重制版/ui-r40-note03'/v.PACK
TARGET=v.GAME/v.PACK
def read(path):
    return json.loads(path.read_bytes())

def prove():
    source,base=v.candidate('rings11')
    new,pin=v.candidate('note04')
    assert (base,pin)==(BASE,CURRENT)
    before=pk.parse(source.read_bytes())
    after=pk.parse(new.read_bytes())
    assert before.keys()==after.keys() and len(after)==631
    overlay=read(new.parent/'delta.json')['overlay']
    assert {k:v.sha(x) for k,x in after.items() if x!=before[k]}==overlay and len(overlay)==8
    assert all(v.digest(HERE/'project'/k)==h for k,h in overlay.items())
    assert pk.verify_refs(after)>0
    previous,old_pin=v.candidate('note03')
    assert old_pin==PREVIOUS
    prior=pk.parse(previous.read_bytes())
    assert prior.keys()==after.keys()
    assert {k for k in after if prior[k]!=after[k]}=={'formal/ui/h12_reading_note.gd','system/settings.gd','formal/ui/player_ui.gd'}
    pins={}
    for name,constant,groups in [
        ('main_opening_stage_witness','SOURCE_VALIDATORS_SHA256',['VALIDATORS','VALIDATOR_RESOURCES']),
        ('presentation_optional_inputs','SOURCE_CODE_SHA256',['CODE_SCRIPTS','CODE_RESOURCES']),
        ('ot_approx_scene_catalog','A1_RAW_SHA256',['VALIDATORS','A1_EXTRA']),
        ('session_cue_catalog','A1_RAW_SHA256',['VALIDATORS','A1_EXTRA'])]:
        s=after['formal/'+name+'.gd'].decode()
        hashes={}
        for group in groups:
            raw=re.search('const '+group+r' := \[(.*?)\]',s,re.S)[1]
            for k in re.findall(r'"([^"]+)"',raw):
                path=k[6:] if k.startswith('res://') else 'formal/'+k
                assert path not in hashes and path+'c' not in after and path+'.remap' not in after
                hashes[path]=v.sha(after[path])
        actual=v.sha('\n'.join(hashes.values()).encode('ascii'))
        assert re.search('const '+constant+r' := "([0-9a-f]{64})"',s)[1]==actual
        pins[name]=dict(sha=actual,count=len(hashes))
    return pins

def evidence():
    from PIL import Image
    import numpy as np
    pins=prove()
    reports=[]
    shots=[]
    for label,pin in [('note-bold',PREVIOUS),('note-time',CURRENT)]:
        folder=v.RUNS/label
        launch=read(folder/'launch.json')
        terminal=read(folder/'terminal.json')
        result=read(folder/'result.json')
        assert launch['pck']==terminal['pck']==pin and v.digest(folder/'probe.gd')==launch['probe']
        assert terminal['returncode']==0 and terminal['cleanup_ok'] and terminal['desktop_closed']
        assert not terminal['timed_out'] and not terminal['errors'] and not terminal['observer_errors']
        assert result['ok'] and all(result['checks'].values()) and result['last']=='OT/s01_01a.sob/line-17'
        reports.append(result)
        shots.append(np.asarray(Image.open(folder/'detail.png'))[325:754,560:1360])
    assert len(reports[1]['checks'])==33 and reports[0]['panel']==reports[1]['panel']
    expected=reports[0]['layout']
    for page in expected[1]:
        assert page[-1]==3
        page[-1]=4
    assert expected==reports[1]['layout']
    timing=v.RUNS/'note-clocks2'
    assert read(timing/'terminal.json')['pck']==CURRENT and read(timing/'result.json')['ok']
    assert v.digest(timing/'probe.gd')==v.digest(HERE/'tests/timing.gd')
    ink=v.RUNS/'note-ink3'
    assert read(ink/'terminal.json')['pck']==CURRENT and read(ink/'result.json')['ok']
    assert v.digest(ink/'probe.gd')==v.digest(HERE/'tests/ink.gd')
    assert v.digest(folder/'probe.gd')==v.digest(HERE/'tests/bubble.gd')
    assert shots[0].shape[:2]==(429,800) and np.array_equal(*shots)
    return dict(pins=pins,checks=reports[1]['checks'],detail_pixels_equal=True,bubble_layout_equal=True)

def deploy(action):
    assert action in ('install','rollback')
    restore=action=='rollback'
    prior,current=(CURRENT,PREVIOUS) if restore else (PREVIOUS,CURRENT)
    assert v.GAME.resolve(strict=True)==v.GAME and TARGET.resolve(strict=True)==TARGET
    pub.backend['closed']()
    pub.backend['verify'](prior)
    initial=pub.facts(TARGET)
    assert initial['links']==1 and initial['sha256']==prior
    assert all(v.digest(v.GAME/k)==h for k,h in v.BASE.items() if k not in (v.PACK,pub.DOC))
    proof=None if restore else evidence()
    assert SAVE.resolve()==SAVE
    if not restore and not SAVE.exists():
        SAVE.parent.mkdir(parents=True,exist_ok=True)
        pub.copy_fresh(TARGET,SAVE)
    assert v.digest(SAVE)==PREVIOUS and not SAVE.samefile(TARGET)
    source=SAVE if restore else v.candidate('note04')[0]
    stage=pub.stage_file(source,current)
    pub.backend['closed']()
    assert pub.facts(TARGET)==initial and v.digest(stage)==current and v.digest(SAVE)==PREVIOUS
    os.replace(stage,TARGET)
    pub.backend['verify'](current)
    final=pub.facts(TARGET)
    assert final['links']==1 and final['sha256']==current and not source.samefile(TARGET)
    stamp=datetime.datetime.now().astimezone()
    report={'time':stamp.isoformat(),'action':action,'before':initial,'after':final,
            'backup':str(SAVE.relative_to(v.ROOT)),'proof':proof}
    v.emit(v.RUNS/'note04'/(action+stamp.strftime('-%Y%m%d-%H%M%S')+'.json'),report)
    print(action,initial,final)

if __name__=='__main__':
    if sys.argv[1]=='check':print(prove())
    elif sys.argv[1]=='proof':print(evidence()['pins'])
    else:deploy(sys.argv[1])
