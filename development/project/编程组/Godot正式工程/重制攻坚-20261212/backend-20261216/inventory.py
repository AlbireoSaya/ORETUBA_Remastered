"""Inventory the real source bindings for the replay guard. No game or user data is opened."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
import json,re,sys
HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'Galgame.md').is_file())
DATA=ROOT/'成品/我们没有翅膀 重制版/formal_data'
WORK=ROOT/'临时/翼重制后端-20261216/exec'
def load(path):
    return json.loads(path.read_bytes())
def rule(step):
    args=step['args']
    if step['command']=='stage.fade':
        assert step.get('wait')=='none' and args.get('mode')=='black_pulse'
        assert len(args['phase_ms'])==2 and min(args['phase_ms'])>0
        return 'pulse'
    if step['command']=='stage.sprite_remove':
        assert args['duration_ms']==0 and isinstance(args['all'],bool)
        if args['all']:return 'remove-all'
        assert int(args['slot'])==args['slot'] and 0<=args['slot']<6
        return 'remove-slot'
    assert step['command']=='stage.sprite_show' and args['operation']=='chr_add'
    assert args.get('duration_ms',0)==0 and isinstance(step.get('media'),dict)
    assert args['canvas']==[1920,1080] and len(args['rect'])==4
    return 'add-actor'
def run(rev):
    assert re.fullmatch(r'r[0-9]+',rev) and __debug__
    paths={}
    for f in (DATA/'执行稿/r07/scenes').glob('OT-*.json'):
        paths[load(f)['scene']]=f
    info={'pck':load(WORK/rev/'delta.json')['pck'],'inputs':{},'details':[]}
    totals=Counter()
    for domain in ['whole','inherited','opening']:
        manifest=DATA/('presentation-ot-'+domain+'-owner-upgrades-v1.json')
        info['inputs'][manifest.name]=sha256(manifest.read_bytes()).hexdigest()
        pins=load(manifest)['rows']
        program=DATA/('presentation-ot-'+domain+'-owner-program-v1.json')
        info['inputs'][program.name]=sha256(program.read_bytes()).hexdigest()
        scenes={row['scene']:row for row in load(program)['scenes']}
        assert len(pins)==len(scenes)
        for pin in pins:
            scene=pin['scene']
            file=paths[scene]
            assert sha256(file.read_bytes()).hexdigest()==pin['scene_sha256']
            steps=load(file)['steps']
            actions=scenes[scene]['actions']
            residuals=pin['alternate_legacy_residual_ids']
            assert set(residuals)==set(scenes[scene]['legacy_residual_ids'])
            totals['plans']+=1
            totals['with_residuals']+=bool(residuals)
            for key in residuals:
                i=next(i for i,item in enumerate(steps) if item['id']==key)
                form=rule(steps[i])
                line=next(item for item in steps[i+1:] if item['kind']=='line')
                pc=line['origin']['site']['source_address']
                following=sorted(op['origin_site']['offset'] for op in actions if op['origin_site']['offset']>pc)
                totals[form]+=1
                info['details'].append({'plan':domain,'scene':scene,'command':key,'form':form,'line':line['id'],
                    'pc':pc,'later':len(following),'first':following[0] if following else None})
    assert totals==dict(plans=34,with_residuals=31,pulse=29,**{'remove-all':3,'remove-slot':1,'add-actor':9}),totals
    info['counts']=dict(totals)
    with (WORK/rev/'residuals.json').open('x',encoding='utf8') as f:json.dump(info,f,ensure_ascii=False,indent=2)
    print(totals)
if __name__=='__main__':run(sys.argv[1])
