"""Validate and publish only the qualified PCK. The active profile is never opened."""
import os, sys, json, re, datetime
from pathlib import Path
from build import HERE, BASE, pk, v
import publish as pub

LABEL = 'rings11'
CURRENT = '34904fb60a7881350b0ae272f09907656e26186d080de6f368179004f97364fb'
TARGET = v.GAME/v.PACK
SAVE = v.ROOT/'备份/我们没有翅膀 重制版/ui-r40-fast09'
DOC_OLD = 'e2315ff0ff6d91d9ed26b68ee209d7bb1f0e078f54125d98fc316eefc933d1a5'
DOC_NEW = 'a338114fb1177231a255c8c649d3186f8075bfa2deed01dd82d8d13011dbbd66'

def read(path):
    return json.loads(path.read_bytes())

def prove():
    src,base=v.candidate('fast09')
    new,pin=v.candidate(LABEL)
    assert (base,pin)==(BASE,CURRENT)
    before=pk.parse(src.read_bytes())
    after=pk.parse(new.read_bytes())
    assert before.keys()==after.keys()
    overlay=read(new.parent/'delta.json')['overlay']
    assert len(after)==631 and len(overlay)==9
    assert {k:v.sha(x) for k,x in after.items() if x!=before[k]}==overlay
    assert all(v.digest(HERE/'project'/k)==h for k,h in overlay.items())
    assert {p.relative_to(HERE/'project').as_posix() for p in (HERE/'project').rglob('*.gd')}==set(overlay)
    assert not any(b'startup_notice' in data or '建议佩戴耳机'.encode() in data for k,data in after.items() if k.endswith('.gd'))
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
    proof={'pins':prove(),'cases':{}}
    matrix=read(v.RUNS/'ring11m-matrix.json')
    assert matrix['ok'] and matrix['pck']==CURRENT
    assert set(matrix['cases'])=={'ring11m-'+k for k in 'save load continue legacy options restart menus'.split()}
    for tag in list(matrix['cases'])+['ring11-'+k for k in 'damaged immediate normal empty saved early enabled staged logo handoff cancel change quit natural'.split()]:
        folder=v.RUNS/tag
        terminal=read(folder/'terminal.json')
        launch=read(folder/'launch.json')
        r=read(folder/'result.json')
        assert terminal['returncode']==0 and terminal['desktop_closed'] and terminal['cleanup_ok'] and not terminal['timed_out']
        assert not terminal['errors'] and not terminal['observer_errors']
        assert launch['pck']==terminal['pck']==CURRENT and launch['probe']==v.digest(folder/'probe.gd') and r['ok']
        item={'result':v.digest(folder/'result.json'),'terminal':v.digest(folder/'terminal.json')}
        if tag.startswith('ring11-'):
            for k in ['ready','click','peak','poem','first_text','steps','frames_played','op_ms','timeline','disabled','promoted']:
                if k in r:item[k]=r[k]
            if r.get('poem'):item['click_to_poem']=r['poem']-r['click']
        proof['cases'][tag]=item
    assert read(v.RUNS/'ring11-damaged/result.json')['warning']
    motion=read(v.RUNS/LABEL/'motion.json')
    assert set(motion)=={'empty','saved'} and all(len(value)==2 for value in motion.values())
    for k in ('empty','saved'):
        case=proof['cases']['ring11-'+k]
        assert case['disabled']==(k=='empty')
        for i in ('0','1'):
            ts=[case['timeline'][event+i] for event in ['fade-in-','full-','resolved-','fade-out-','hidden-']]
            assert ts==sorted(ts)
    assert proof['cases']['ring11-empty']['timeline']['hidden-1']<proof['cases']['ring11-empty']['timeline']['resolved-0']
    natural=proof['cases']['ring11-natural']
    assert natural['promoted'] and natural['steps']==40 and natural['frames_played']>300
    return proof

def deploy(action):
    assert action in ('install','rollback')
    undo=action=='rollback'
    prior,current=(CURRENT,BASE) if undo else (BASE,CURRENT)
    previous,new=(DOC_NEW,DOC_OLD) if undo else (DOC_OLD,DOC_NEW)
    assert v.GAME.resolve(strict=True)==v.GAME and SAVE.resolve()==SAVE
    pub.backend['closed']()
    pub.backend['verify'](prior)
    doc=v.GAME/pub.DOC
    initial=pub.facts(TARGET)
    old_doc=pub.facts(doc)
    assert initial['links']==old_doc['links']==1 and initial['sha256']==prior and old_doc['sha256']==previous
    assert all(v.digest(v.GAME/k)==h for k,h in v.BASE.items() if k not in (v.PACK,pub.DOC))
    proof=None if undo else evidence()
    if not undo:
        SAVE.mkdir(parents=True,exist_ok=True)
        for p in [doc,TARGET]:
            if not (SAVE/p.name).exists():pub.copy_fresh(p,SAVE/p.name)
    assert v.digest(SAVE/v.PACK)==BASE and v.digest(SAVE/pub.DOC)==DOC_OLD
    source=SAVE/v.PACK if undo else v.candidate(LABEL)[0]
    notes=(SAVE if undo else HERE)/pub.DOC
    back=(HERE if undo else SAVE)/pub.DOC
    stage=pub.stage_file(source,current)
    extra=pub.stage_file(notes,new)
    pub.backend['closed']()
    assert pub.facts(TARGET)==initial and pub.facts(doc)==old_doc and v.digest(back)==previous
    os.replace(extra,doc)
    try:
        os.replace(stage,TARGET)
    except BaseException:
        if v.digest(doc)==new:os.replace(pub.stage_file(back,previous),doc)
        raise
    pub.backend['verify'](current)
    final=pub.facts(TARGET)
    assert final['links']==1 and final['sha256']==current and not source.samefile(TARGET) and v.digest(doc)==new
    stamp=datetime.datetime.now().astimezone()
    report={'time':stamp.isoformat(),'action':action,'before':initial,'after':final,'doc':pub.facts(doc),
            'backup':str(SAVE.relative_to(v.ROOT)),'proof':proof}
    v.emit(v.RUNS/LABEL/(action+stamp.strftime('-%Y%m%d-%H%M%S')+'.json'),report)
    print(action,initial,final)
if __name__=='__main__':
    if sys.argv[1]=='check':print(prove())
    elif sys.argv[1]=='proof':print(evidence()['pins'])
    else:deploy(sys.argv[1])
