"""Prove exactly which inputs and compiled resources changed after the event rendering update."""
from overlay import *
B2='7ed9062034198fcbd7bd8d43540a5513ce163e8e721c10b40b811c3486cbd968'
S2='9782cbb8642b22bc1b62cac14f138617fb34d9f526335fda773ddb710f21654d'
I2='64b1abd65ede6ecff7345c14bc20cea43248c1ae20e5a161ef5811cf17fa0d03'
D2=U/'build02'
P2=U/'Windows-build02/AsukaMotion.pck'
EYES={f'motion/faces/{name}' for name in ('face.gd','portrait.gdshader','eyes.gdshaderinc','joins.json','lids.json')}
BASE_RUNS={'labelspack2':'menulabels,displaylabels,packed','keys03':'legacy,archive,smoke,controls,navigation,packed'}

def frozen2():
    for file,pin in [(D2/'staged.json',S2),(D2/'inventory.json',I2),(P2,B2)]:
        assert physical(file) and file==file.resolve() and sha(file)==pin
    stage=read(D2/'staged.json')
    assert stage['tag']=='build02' and stage['pack']==B2 and len(stage['source'])==345
    return stage

def difference(first,second,allowed):
    assert first.keys()==second.keys()
    changed={k for k in second if first[k]!=second[k]}
    assert changed==set(allowed),(changed,allowed)
    return {k:{'before':first[k],'after':second[k]}for k in sorted(changed)}

def source_delta(source,approved):
    stage=frozen2()
    assert 0<len(approved)<=len(EYES) and set(approved)<=EYES
    assert all(source[k]==v for k,v in approved.items())
    return difference(stage['source'],source,approved)

def check_package(stage,approved):
    from cohort import package_for
    parent=frozen2()
    assert stage['tag']=='build03' and stage['test']=='lock03' and stage['pack']!=B2
    guard.PROJECT=COMBO
    if PACKAGE_GROUP=='build04':
        from patch04 import frozen03,P3
        assert stage==frozen03()
        target=P3
    else:
        target=package_for(stage,PACKAGE_GROUP,NEXT,BASE_PACK)
    assert read(U/'build03/staged.json')==stage
    assert stage['audio']==parent['audio'] and len(stage['audio'])==34
    assert stage['assets']==parent['assets']==ASSET_PIN and stage['exe']==parent['exe']
    before=read(D2/'inventory.json')
    after=read(U/'build03/inventory.json')
    assert guard.inventory(P2)==before and guard.inventory(target)==after and len(after)==322
    source=source_delta(stage['source'],approved)
    scripts={k for k in source if k.endswith('.gd')}
    compiled={k+('c' if k in scripts else '')for k in source}
    files=difference(before,after,compiled)
    code=difference(parent['scripts'],stage['scripts'],scripts)
    for k,v in source.items():
        if k in scripts:
            assert code[k]=={q:files[k+'c'][q]['sha256'] for q in ('before','after')}
        else:
            assert v=={q:files[k][q]['sha256']for q in ('before','after')}
    return dict(parent_pack=B2,parent_stage=S2,parent_inventory=I2,current_pack=stage['pack'],
                current_stage=sha(U/'build03/staged.json'),current_inventory=sha(U/'build03/inventory.json'),
                changed_inputs=source,changed_compiled=files,changed_scripts=code,
                verified_common_inputs=len(stage['source'])-len(source),verified_common_files=len(after)-len(files))
# This separate pin is filled only when the reviewed list of affected IDs and controls is fixed.
PLAN_PIN='75f910d1d77c90969f16c8f11839a7d880932e087ab9580b1701ac47e590a5b4'
PLAN_PATH=U/'selections/build03.inputs.json'
def approved_plan():
    assert PLAN_PIN and PLAN_PATH.resolve()==PLAN_PATH and physical(PLAN_PATH) and sha(PLAN_PATH)==PLAN_PIN
    plan=read(PLAN_PATH)
    assert plan['previous']==S2 and plan['tag']=='build03'
    assert plan['approved'] and plan['approved'].keys()<=EYES
    assert plan['evidence'] and plan['targets']
    for k,v in plan['evidence'].items():
        path=U.parent/k
        assert path.is_relative_to(U.parent) and physical(path) and path.resolve()==path and sha(path)==v
    for key,item in plan['targets'].items():
        assert re.fullmatch(r'(blinkwidefinal|partsdelta|setdelta)[0-9]+',key)
        selection=U/'selections'/(key+'.json')
        assert physical(selection) and selection.resolve()==selection and sha(selection)==item['sha256']
        keys=read(selection)
        assert len(keys)==item['count']==len(set(keys)) and keys
    return plan

def third(final,previous):
    plan=approved_plan()
    assert previous['target_pack']==B2 and previous['target_stage']==S2
    current=check_package(final,plan['approved'])
    return dict(reference_pack=previous['reference_pack'],target_pack=final['pack'],
        source_approval=PLAN_PIN,first_update=previous,second_update=current,
        historical_runs=BASE_RUNS.copy(),targets=plan['targets'])

def old_group(label,proof,meta):
    assert proof['second_update']['parent_pack']==B2 and proof['source_approval']==PLAN_PIN
    assert meta['receipt']==S2 and meta['sha256']==B2 and meta['assets']==ASSET_PIN
    actual=read(U/label/'actual.json')
    assert label in BASE_RUNS and actual['case']==BASE_RUNS[label]
    args=actual['cmd']
    assert args[args.index('--main-pack')+1]==str(P2)
    return read(D2/'staged.json')

def extra_cases(proof):
    if not proof or 'second_update' not in proof:return {}
    assert proof['source_approval']==PLAN_PIN
    return {name:('landmarks,naturaleyes,target,packed' if name.startswith('blinkwidefinal') else
                  'landmarks,alignment,target,packed' if name.startswith('partsdelta') else
                  'visible,target,packed') for name in proof['targets']}

