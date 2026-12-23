"""Validate and publish only the qualified PCK. The active profile is never opened."""
import os, sys, json, re, datetime
from pathlib import Path
from build import HERE, BASE, pk, v
import publish as pub

PREVIOUS='51697c8b3cc89b69283b07907fd9529066af2d39cb28826130d3a18de7432076'
CURRENT='f8b88f22ab329bb3b33a87967bd8245470ed9953b1e14ab7b0e4a0c287e3c77d'
SAVE=v.ROOT/'备份/我们没有翅膀 重制版/ui-r40-c01'/v.PACK
TARGET=v.GAME/v.PACK
def read(path):
    return json.loads(path.read_bytes())

def prove():
    src,base=v.candidate('c01')
    old,prior=v.candidate('fast08')
    new,pin=v.candidate('fast09')
    assert (base,prior,pin)==(BASE,PREVIOUS,CURRENT)
    before=pk.parse(src.read_bytes())
    tested=pk.parse(old.read_bytes())
    after=pk.parse(new.read_bytes())
    assert before.keys()==tested.keys()==after.keys()
    overlay=read(new.parent/'delta.json')['overlay']
    assert len(after)==631 and len(overlay)==12
    assert {k:v.sha(x) for k,x in after.items() if x!=before[k]}==overlay
    assert all(v.digest(HERE/'project'/k)==h for k,h in overlay.items())
    assert [k for k in after if tested[k]!=after[k]]==['formal/ui/player_ui.gd']
    assert pk.verify_refs(after)>0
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
    pins=prove()
    matrix=read(v.RUNS/'last8-matrix.json')
    assert matrix['pck']==PREVIOUS and matrix['ok']
    assert set(matrix['cases'])=={'last8-'+k for k in 'save load continue legacy options restart menus'.split()}
    summary={'delta':'only the pending title button cancellation changed after fast08','pins':pins,'cases':{}}
    for prefix,pin,cases in [('v8',PREVIOUS,'qualify handoff normal immediate early change cancel quit enabled natural'),
                             ('v9',CURRENT,'logo handoff normal immediate early quit')]:
        for case in cases.split():
            tag=prefix+'-'+case
            folder=v.RUNS/tag
            l=read(folder/'launch.json')
            t=read(folder/'terminal.json')
            assert l['case']==case and l['pck']==t['pck']==pin and l['probe']==v.digest(folder/'probe.gd')
            assert t['returncode']==0 and t['desktop_closed'] and t['cleanup_ok'] and not t['timed_out'] and not t['errors'] and not t['observer_errors']
            r=read(folder/'result.json')
            assert r['ok']
            if case=='qualify':
                assert r['index']['scenes']==383 and r['index']['inputs']==385 and len(r['fields'])==19
                assert r['stage_inputs']==199 and r['optional_inputs']==19 and sum(r['optional_scenes'].values())==34
                assert r['cues']['matches']==r['cues']['scenes']==419 and r['cues']['inputs']==29
                assert r['cues']['plans']==[[21,21],[12,12],[1,1]]
            item={'result':v.digest(folder/'result.json'),'terminal':v.digest(folder/'terminal.json')}
            for k in ['ready','click','peak','poem','first_text','steps','frames_played','op_ms']:
                if k in r:item[k]=r[k]
            if r.get('poem'):item['click_to_poem']=r['poem']-r['click']
            summary['cases'][tag]=item
    return summary

def deploy(action):
    assert action in ('install','rollback')
    restore=action=='rollback'
    prior,current=(CURRENT,BASE) if restore else (BASE,CURRENT)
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
    assert v.digest(SAVE)==BASE and not SAVE.samefile(TARGET)
    source=SAVE if restore else v.candidate('fast09')[0]
    stage=pub.stage_file(source,current)
    pub.backend['closed']()
    assert pub.facts(TARGET)==initial and v.digest(stage)==current and v.digest(SAVE)==BASE
    os.replace(stage,TARGET)
    pub.backend['verify'](current)
    final=pub.facts(TARGET)
    assert final['links']==1 and final['sha256']==current and not source.samefile(TARGET)
    stamp=datetime.datetime.now().astimezone()
    report={'time':stamp.isoformat(),'action':action,'before':initial,'after':final,
            'backup':str(SAVE.relative_to(v.ROOT)),'proof':proof}
    v.emit(v.RUNS/'fast09'/(action+stamp.strftime('-%Y%m%d-%H%M%S')+'.json'),report)
    print(action,initial,final)

if __name__=='__main__':
    if sys.argv[1]=='check':print(prove())
    elif sys.argv[1]=='proof':print(evidence()['pins'])
    else:deploy(sys.argv[1])
