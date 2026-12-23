"""Build04. Only the signed facial registration delta may extend build03.
This code checks provenance. It never transfers approval to an installed package.
"""
import collections, hashlib, json, re
from pathlib import Path
from overlay import (U, WIN, SD, NEXT, BASE_PACK, ASSET_PIN, PACKAGE_GROUP, COMBO, guard, physical,
                     sha, read, put, project_source, dump, PACK_PIN)
from eye_release import difference, approved_plan as plan03, PLAN_PIN as PIN03, PLAN_PATH as PATH03
from cohort import FIRST, STAGE, INVENTORY

B3='99334ae38bf4ed497cd74d59cfa8fb9ffd69bede6617786bb0dfea512312fe32'
S3='90095bc760c168d79cd68a3fc7749d627d9c6067070e39792550cc76566cdcdc'
I3='161c3db76c63ece9110984dfac2f9c320ed0ab88cfd4bc1d03ce549030bf78ad'
P3=U/'Windows-build03/AsukaMotion.pck'
D3=U/'build03'
PIN04='31086a61d0958ae3d57a189616c323cdec3be7a677ebd2792c7f01e7639123be'
PATH04=U/'selections/build04.inputs.json'
AUTHORIZED={'motion/faces/face.gd','motion/faces/portrait.gdshader'}
BATCHES={'blinkpatch04':'landmarks,naturaleyes,target,packed',
         'partspatch04':'landmarks,alignment,target,packed','setpatch04':'visible,target,packed'}
PAIR='setpatchbase03'
EXTRA_PAIR='setpatchmore03'
HOSTS={
 'tests/opening.gd':'6c0a3255555798953511f0e4236a45b2fcfdeb05149adee369e6330ca3377cbd',
 'inspection/menu/menu_probe.gd':'7cf3109960caa52fad76d32f0eac409e6480520914b9db919449c93bf9234508',
 'inspection/body/cohort.gd':'cce30624bb5c706fe09332587196e461a5dd5b38cd2a1520160f2e18875ca29a',
 'inspection/body/families.gd':'8935f75cc9aff62ff8a466804af8f1116afdeaccb6be661e9661ebee746c1cd5'}
TRACE='inspection/body/retire.gd'
FIXED_REPORTS={
 'build03-before-films':'2bf427bd0761c0e96d4d1361e64e5160d9a4b40dc8731a8d82b4bf59687b5933',
 'build03-eye-moving':'6bc1d9af63b9d4935a8f94e4af6a0255e6dfed05f7edb8917ba014e3bb8d1a6b',
 'build03-eye-alignment':'a6c48e1998832828fb5403fae794c27a0d36563f987f662997eb57251d1b2d6e',
 'build03-lineage':'7e137f6b21b88bbc2d4947cc20fc654bae5cbbdf5574e089983288821bfb82f7',
 'build03-mouth-supplement':'55f9eb8844716b161726f0f7cf6dfa791ba212c3728e64ec3b54e6ec153aae8f',
 'build03-retire-supplement':'79675776a38afb14cde29aeab8c1044a2c3bed1d41f43ded367128ffb11d33b4',
 'build03-title-windows':'67e302bcbfc92e8aa3736375c3a7a4b65fddd8323378686d28439155495dad76'}
RUN_META=('actual.json','launch.json','result.json','probe.json','pack-read.json','godot.log')
def exact(p,h=None):
    assert physical(p) and p.resolve()==p
    value=sha(p)
    assert h is None or value==h,p
    return value

def source_path(k):
    f=U.parent/k
    assert f.is_relative_to(U.parent) and f.resolve()==f and f.relative_to(U.parent).as_posix()==k
    return f

def frozen03():
    exact(D3/'staged.json',S3);exact(D3/'inventory.json',I3);exact(P3,B3)
    st=read(D3/'staged.json')
    assert st['tag']=='build03' and st['pack']==B3 and st['test']=='lock03'
    return st

def pair_sig(d):
    pins={k:exact(d/k) for k in RUN_META}
    if d.name in (PAIR,EXTRA_PAIR):
        pins.update({k:exact(d/k)for k in ('target.json','mouth.rgb','mouth.jsonl')})
    return pins

def history():
    for k,h in FIXED_REPORTS.items():exact(U/'reports'/(k+'.json'),h)
    earlier=read(U/'reports/build03-before-films.json')['records']
    assert len(earlier)==35 and sum(x['pack']==B3 for x in earlier.values())==25
    result={}
    for name,item in earlier.items():
        assert re.fullmatch('[a-z0-9_-]+',name)
        d=U/name
        assert item['log']==exact(d/'result.json') and item['probe']==exact(d/'probe.json')
        assert item['pack']==read(d/'pack-read.json')['sha256'] and item['case']==read(d/'actual.json')['case']
        result[name]=dict(case=item['case'],pack=item['pack'],pins=pair_sig(d))
    for name in ['retire03','retire03trace']:
        assert read(U/name/'result.json')['terminal']['returncode']==3
        assert len(read(U/name/'probe.json')['errors'])==1
    return result

def selected(plan):
    changed,controls=plan['affected'],plan['controls']
    assert changed and controls and type(changed)==type(controls)==list
    ids=changed+controls
    assert len(set(ids))==len(ids)
    assert all(re.fullmatch('portrait:[a-z0-9_]+',k) for k in ids)
    return ids

UNION='renderer/eyes/wide84/union77-79.json'
UNION_PIN='49f8aa66a5cac73d2283fa22cb2daa51fd93d912016c8ef08beef5756d2ea535'
PAIR_PIN='9593d616f311e50f1338559964059f87cffd298667e97c32c7e5012c2a910db4'
VISIBILITY='d235f83a0aff033c6214479fdff3a4fb00da9c8ca8a907ae254052a88b3f7290'
TRACE_PIN='39085901df3806bb557c7e4b0b7854a6515ef65555058c17d07876ecbd31a83e'
def pair_ids(ids):
    exact(U.parent/UNION,UNION_PIN)
    union=read(U.parent/UNION)
    assert union['selection']==selected(union) and set(union['selection'])<=set(ids)
    assert len(union['affected'])==62 and len(union['controls'])==26
    earlier=read(U/'setdelta03/target.json')
    assert set(earlier)&set(union['selection'])=={'portrait:kob03d'}
    return [k for k in union['selection'] if k not in earlier]

EXT='release/reports/build03-seven-extension.json'
EXT_PIN='08c03f4801f009e698884dd0e8e2514f6d36bb3c1c0748706b451e05b9d29691'
MORE_KEYS='eac893d331b157080df7dfdbf3ea9826a4801dd58b6181e35be103d0e602da08'
MORE_RESULT='df8ef5f14f63d0158807d24da189a58425e8a1f36a7d3377f61b24087263b448'
def ext_record():
    exact(U.parent/EXT,EXT_PIN)
    e=read(U.parent/EXT)
    assert e['targets_sha256']==MORE_KEYS and e['result']==MORE_RESULT and e['old']==B3
    return e
def extra_ids(ids):
    measured=set(pair_ids(ids))|set(read(U/'setdelta03/target.json'))
    need=set(ids)-measured
    if not need:return []
    fresh=ext_record()['newly_sampled']
    assert len(fresh)==len(need) and set(fresh)==need
    return fresh

def check_reclassification(plan):
    x=ext_record()
    ids=selected(plan)
    assert set(x['affected'])<=set(plan['affected'])
    assert set(x['selection'])<=set(ids)
    assert set(x['prior_controls_now_changed'])<=set(plan['affected'])
    assert len(x['prior_controls_now_changed'])==7
    assert len(set(x['active']))==213 and x['active']==expanded(ids)
    assert plan['evidence'][EXT]==EXT_PIN
    return x


def pair_names(plan):
    return [PAIR,'setdelta03']+([EXTRA_PAIR] if extra_ids(selected(plan)) else [])

def pair_cases(plan):
    return {key:BATCHES['setpatch04'] for key in pair_names(plan)if key!='setdelta03'}


# Original branch 79 was superseded on the effective path, but remains mandatory
# history. Do not confuse the historical roster with selected current witnesses.
ROOTS={'77':'03','78':'77','79':'78','80':'78','81':'80'}
SERIES81='renderer/eyes/wide86/union77-81.json'
SERIES81_PIN='c83ef9d949f5f1e45fb609c398031474d73ce63df68fdf5d656521400594d9b6'

def verify_paths(table):
    trials=table['trials'];links=table['predecessors']
    assert set(trials)==set(links) and ROOTS.items()<=links.items()
    assert all(re.fullmatch(r'7[789]|8[0-9]',v) for v in links)
    chain=sorted(links)
    assert chain==[str(n) for n in range(77,77+len(chain))]
    assert all(parent in links and 81<=int(parent)<int(n) for n,parent in links.items() if n not in ROOTS)
    chosen=[]
    here=chain[-1]
    while here!='03':
        chosen.append(here);here=links[here]
    assert '79' not in chosen and {'77','78','80','81'}<=set(chosen)
    return chain,set(chosen)

def effective_refs(table):
    chain,path=verify_paths(table)
    all_owners=collections.defaultdict(list)
    hits={};controls={}
    for n in chain:
        r=table['trials'][n]
        assert r['affected'] and len(set(r['affected']+r['negative']))==len(r['affected'])+len(r['negative'])
        for k in r['affected']:all_owners[k].append('blinkwide'+n)
        if n not in path:continue
        for k in r['affected']:hits[k]=int(n)
        for k in r['negative']:controls[k]=int(n)
    controls={k:n for k,n in controls.items() if k not in hits}
    assert hits==table['positive_owner'] and controls==table['last_control']
    assert set(table['affected'])==set(hits)==set(all_owners)
    assert set(table['controls'])==set(controls)
    groups=table['positive_groups']
    assert set(groups)==set(chain)
    for n,entries in groups.items():
        assert len(entries)==len(set(entries))
        assert set(entries)=={k for k,num in hits.items() if str(num)==n}
    return dict(all_owners),{k:'blinkwide'+str(n)for k,n in (hits|controls).items()}

def series_evidence(table):
    chain,_=verify_paths(table)
    files=[SERIES81]
    for n in chain:
        label='blinkwide'+n
        files+=['renderer/eyes/wide'+str(int(n)+5)+'/preflight.json','release/reports/'+label+'-matrix.json']
        files+=['release/'+label+'/'+name for name in ('target.json','launch.json','actual.json','probe.json','result.json','godot.log')]
    return files

def verify_series(plan,table,deep=False):
    # Every rehearsal, including a branch with zero final claims, is checked
    # against its own launch, input order, preflight parents, and matrix.
    chain,path=verify_paths(table)
    assert plan['evidence'][SERIES81]==SERIES81_PIN
    exact(U.parent/SERIES81,SERIES81_PIN)
    baseline=read(U.parent/SERIES81)
    assert baseline['trials'].items()<=table['trials'].items()
    assert table['pack03']==B3 and table['selection']==selected(plan)
    assert set(table['selection'])==set(ext_record()['selection'])
    assert len(plan['affected'])==135 and len(plan['controls'])==21
    owners,refs=effective_refs(table)
    assert owners==plan['owners'] and refs==plan['references']
    src=frozen03()['source']
    inputs=AUTHORIZED|{'motion/faces/joins.json'}
    assert table['final']==table['trials'][chain[-1]]['source_sha256']
    assert table['final']=={k:plan['approved'].get(k,src[k]) for k in inputs}
    for key in series_evidence(table):
        exact(source_path(key),plan['evidence'][key])
    for n in chain:
        test=table['trials'][n];parent=table['predecessors'][n]
        name='blinkwide'+n;d=U/name
        pre=U.parent/'renderer/eyes'/('wide'+str(int(n)+5))/'preflight.json'
        stamp=U/'reports'/(name+'-matrix.json')
        exact(pre,test['preflight']);exact(stamp,test['matrix'])
        exact(d/'target.json',test['ordered_ids']);exact(d/'result.json',test['result'])
        scope=read(pre);matrix=read(stamp)
        assert scope['predecessor']==({k:src[k]for k in inputs} if parent=='03' else table['trials'][parent]['preflight'])
        ids=test['affected']+test['negative']
        assert scope['affected']==test['affected'] and scope['sample_negative']==test['negative']
        assert ids==read(d/'target.json') and set(ids)<=set(table['selection'])
        actual=scope['source_sha256']
        assert set(actual)==inputs and actual==test['source_sha256']
        assert actual['motion/faces/joins.json']==src['motion/faces/joins.json']
        result=read(d/'result.json');terminal=result['terminal']
        assert result['after']==read(d/'launch.json')['before']==(src|actual)
        assert result['source_unchanged'] and not result['errors']
        assert terminal['returncode']==0 and terminal['cleanup_ok'] and terminal['desktop_closed']
        assert not terminal['timed_out'] and not terminal['errors'] and not terminal['observer_errors']
        assert terminal['desktop_owned'] and terminal['desktop_mode']=='private'
        assert read(d/'actual.json')['case']=='landmarks,naturaleyes,target'
        assert matrix['tag']==name and matrix['selection']==test['ordered_ids']
        assert matrix['items']==len(ids) and matrix['records']==matrix['gpu']==30*len(ids)
        for f in ('landmarks.jsonl','eyes.rgb'):
            assert physical(d/f) and (d/f).stat().st_size>0
        if deep:
            from evidence import run
            from matrix import eyes
            assert not run(name,{'landmarks','naturaleyes','target'})['packed']
            assert json.loads(json.dumps(eyes(name,True)))==matrix
    return refs

def check_scope(plan):
    from eye_delta import master
    assert plan['evidence'][UNION]==UNION_PIN
    group=read(U.parent/UNION)
    assert group['pack03']==B3
    extension=check_reclassification(plan)
    assert set(extension['prior_controls_now_changed'])==set(group['controls']) & set(extension['affected'])
    assert set(group['affected'])<=set(plan['affected'])
    assert set(group['selection'])<=set(selected(plan))
    assert set(group['negative'])==set(master())-set(group['affected'])
    assert len(group['negative'])==921
    assert set(plan['negative'])==set(master())-set(plan['affected'])
    assert len(plan['negative'])+len(plan['affected'])==983 and set(plan['controls'])<=set(plan['negative'])
    assert set(plan['owners'])==set(plan['affected'])
    assert plan['trace']==TRACE_PIN
    for num,test in group['trials'].items():
        name='blinkwide'+num
        assert plan['evidence'][f'release/{name}/target.json']==test['ordered_ids']
        assert plan['evidence'][f'release/reports/{name}-matrix.json']==test['matrix']
        assert plan['evidence'][f'release/{name}/result.json']==test['result']
        assert plan['evidence'][f'renderer/eyes/wide{int(num)+5}/preflight.json']==test['preflight']
    assert plan['dependencies']['unchanged'] in plan['evidence']
    last=read(source_path(plan['dependencies']['unchanged']))
    assert last['affected']==plan['affected'] and last['controls']==plan['controls'] and last['negative']==plan['negative']
    verify_series(plan,last)
    assert set(plan['dependencies'])=={'code_review','unchanged','shader_gate','movement','utterances'}
    assert all(k in plan['evidence']for k in plan['dependencies'].values())

def expanded(ids):
    earlier=U/'setdelta03/target.json'
    exact(earlier,plan03()['targets']['setdelta03']['sha256'])
    saved=read(earlier)
    assert len(set(saved))==len(saved)==60
    return pair_ids(ids)+saved+extra_ids(ids)

def validate(plan):
    from eye_delta import master
    assert plan['tag']=='build04' and plan['previous']==S3 and plan['previous_inputs']==PIN03
    assert plan['parent_pack']==B3 and plan['parent_inventory']==I3
    assert set(plan['approved'])==AUTHORIZED
    old_source=frozen03()['source']
    for key,h in plan['approved'].items():
        assert re.fullmatch('[0-9a-f]{64}',h) and old_source[key]!=h
    assert plan['parents']==history()
    assert plan['prechecks']==FIXED_REPORTS
    assert plan['evidence'] and plan['trace']==plan['evidence']['inspection/body/retire04/trace.gd']
    assert set(plan['targets'])==set(BATCHES)
    for k,h in plan['evidence'].items():
        assert re.fullmatch('[0-9a-f]{64}',h)
        exact(source_path(k),h)
    ids=selected(plan)
    assert set(ids)<=set(master())
    assert set(plan['owners'])==set(plan['affected']) and set(plan['references'])==set(ids)
    for k in ids:
        origin=plan['references'][k]
        assert re.fullmatch('blinkwide(7[789]|8[0-9])',origin)
        assert 'release/'+origin+'/target.json' in plan['evidence']
        assert 'release/reports/'+origin+'-matrix.json' in plan['evidence']
        assert k in read(U/origin/'target.json')
    check_scope(plan)
    anchor=U/PAIR
    assert plan['base_pair']==check_03_pair(pair_ids(ids))
    assert plan['extra_pair']==(check_03_pair(extra_ids(ids),EXTRA_PAIR)if extra_ids(ids) else {})
    assert read(anchor/'pack-read.json')['sha256']==B3 and read(anchor/'pack-read.json')['receipt']==S3
    assert read(anchor/'actual.json')['case']==BATCHES['setpatch04']
    assert read(anchor/'target.json')==pair_ids(ids)
    assert plan['base_pair']['target.json']==PAIR_PIN
    assert plan['trace']=='39085901df3806bb557c7e4b0b7854a6515ef65555058c17d07876ecbd31a83e'
    assert 'inspection/body/retire04/trace.gd' in plan['evidence']
    for name,item in plan['targets'].items():
        target=U/'selections'/(name+'.json')
        exact(target,item['sha256'])
        expected=expanded(ids) if name=='setpatch04' else ids
        assert read(target)==expected and item['count']==len(expected)
    replacements=plan['retested']
    assert replacements['retire03']=='retire04'
    assert {'daily01','rapidfinal','media01'}<=set(replacements)
    assert len(plan['references'])==len(ids)
    old=set(plan['parents'])
    assert set(replacements)<=old|{'retire03'}
    assert not set(replacements.values())&old and len(set(replacements.values()))==len(replacements)
    assert all(re.fullmatch('[a-z0-9_-]+',v) for v in replacements.values())
    assert not set(replacements)&set(plan03()['targets'])
    assert not set(replacements.values())&(set(BATCHES)|{PAIR,EXTRA_PAIR,'retire03trace','show02','study01'})
    return plan
def approved():
    assert PIN04 and re.fullmatch('[0-9a-f]{64}',PIN04)
    exact(PATH04,PIN04)
    return validate(read(PATH04))

def sources(source):
    parent=frozen03()
    chosen=approved()['approved']
    assert all(source[k]==v for k,v in chosen.items())
    return difference(parent['source'],source,chosen)

def compare_compiled(parent,stage,before,after,changes):
    assert stage['audio']==parent['audio'] and len(parent['audio'])==34
    assert stage['assets']==parent['assets']==ASSET_PIN and stage['exe']==parent['exe']
    assert len(stage['source'])==345 and len(after)==322
    scripts={k for k in changes if k.endswith('.gd')}
    binary={k+('c' if k in scripts else '') for k in changes}
    diffs=difference(before,after,binary)
    compiled=difference(parent['scripts'],stage['scripts'],scripts)
    for k,row in changes.items():
        name=k+'c' if k in scripts else k
        assert (compiled[k] if k in scripts else row)=={q:diffs[name][q]['sha256'] for q in ('before','after')}
    return dict(changed_inputs=changes,changed_compiled=diffs,changed_scripts=compiled,
                unchanged_inputs=345-len(changes),unchanged_files=322-len(diffs))
def connect(stage,prior):
    from cohort import package_for
    assert prior['target_pack']==B3 and prior['second_update']['current_stage']==S3
    assert prior['source_approval']==PIN03
    new=package_for(stage,PACKAGE_GROUP,NEXT,BASE_PACK)
    old=frozen03()
    assert stage['tag']=='build04' and stage['test']=='lock04' and stage==read(U/'build04/staged.json')
    assert stage['pack'] not in (FIRST,prior['first_update']['target_pack'],B3)
    inventory=read(U/'build04/inventory.json')
    guard.PROJECT=COMBO
    assert guard.inventory(new)==inventory
    changes=sources(stage['source'])
    delta=compare_compiled(old,stage,read(D3/'inventory.json'),inventory,changes)
    return prior|dict(target_pack=stage['pack'],third_update=dict(delta,parent_pack=B3,parent_stage=S3,
                     current_pack=stage['pack'],current_stage=exact(U/'build04/staged.json'),
                     current_inventory=exact(U/'build04/inventory.json')),
                     supplement_pin=PIN04,previous=prior,patch_targets=approved()['targets'])
def inherited(name,stage,proof):
    from cohort import origin
    assert stage['tag']=='build04' and proof['supplement_pin']==PIN04 and proof['target_pack']==stage['pack']
    plan=approved()
    assert name not in plan['retested']
    if name in (PAIR,EXTRA_PAIR):
        assert name in pair_cases(plan)
        expected=plan['base_pair' if name==PAIR else 'extra_pair']
        assert expected and expected==pair_sig(U/name)
        pack=B3
        meta=read(U/name/'pack-read.json')
        assert meta['sha256']==B3 and meta['receipt']==S3 and meta['assets']==ASSET_PIN
        assert read(U/name/'target.json')==(pair_ids if name==PAIR else extra_ids)(selected(plan))
        record=read(U/name/'actual.json')
        assert record['case']==BATCHES['setpatch04'] and record['cmd'][record['cmd'].index('--main-pack')+1]==str(P3)
    else:
        item=plan['parents'][name];expected=item['pins'];pack=item['pack']
        assert pair_sig(U/name)==expected
    prior=origin(name,frozen03(),proof['previous'])
    assert prior['pack']==pack and read(U/name/'result.json')['after']==prior['source']
    return prior

def check_03_pair(ids,name=PAIR):
    from evidence import run
    from measure import roi
    assert name in (PAIR,EXTRA_PAIR) and ids and len(set(ids))==len(ids)
    stage=frozen03()
    arm=run(name,{'visible','target','packed'},stage)
    assert arm['cases']==BATCHES['setpatch04'] and arm['packed']
    assert read(U/name/'pack-read.json')['receipt']==S3
    a=read(U/name/'actual.json')
    assert a['cmd'][a['cmd'].index('--main-pack')+1]==str(P3)
    assert a['helpers']['tests/visibility.gd']==VISIBILITY and a['helpers']['tests/opening.gd']==HOSTS['tests/opening.gd']
    assert read(U/name/'target.json')==list(roi(name))==ids
    if name==PAIR:
        exact(U/PAIR/'result.json','47d956219e56bf6579c14502a3cc2cd07a08168dc88908af699a62189733e49f')
        exact(U/PAIR/'target.json',PAIR_PIN)
    else:
        exact(U/EXTRA_PAIR/'target.json',MORE_KEYS)
        exact(U/EXTRA_PAIR/'result.json',MORE_RESULT)
    return pair_sig(U/name)

def make(request):
    """Only after the sample list and scoped sources have been explicitly approved."""
    from eye_delta import master,fixed
    assert guard.app_idle() and not PATH04.exists() and PIN04 is None
    stage=frozen03()
    keys=selected(request)
    assert set(keys)<=set(master())
    live=project_source(SD/'project')
    changed=difference(stage['source'],stage['source']|live,request['approved'])
    assert set(changed)<=AUTHORIZED and {k:v['after'] for k,v in changed.items()}==request['approved']
    evidence=dict(request['evidence'])
    evidence[UNION]=UNION_PIN
    evidence[EXT]=EXT_PIN
    series=read(source_path(request['dependencies']['unchanged']))
    for key in series_evidence(series):
        path=source_path(key)
        old=evidence.setdefault(key,exact(path))
        exact(path,old)
    pair=check_03_pair(pair_ids(keys))
    extra=check_03_pair(extra_ids(keys),EXTRA_PAIR) if extra_ids(keys) else {}
    targets={}
    # The first two targets are byte-for-byte the old sample list. Seven states append only new keys from the 60 monitored subjects.
    for label in BATCHES:
        out=U/'selections'/(label+'.json')
        assert out.resolve()==out
        ordered=expanded(keys) if label=='setpatch04' else keys
        if not out.exists():dump(out,ordered)
        assert read(out)==ordered
        targets[label]=dict(count=len(ordered),sha256=exact(out))
    proposal=request|dict(tag='build04',previous=S3,previous_inputs=PIN03,parent_pack=B3,
        parent_inventory=I3,parents=history(),base_pair=pair,extra_pair=extra,prechecks=FIXED_REPORTS,targets=targets,evidence=evidence)
    validate(proposal)
    verify_series(proposal,series,deep=True)
    return fixed(PATH04,proposal)

def private_hosts(root):
    assert root==U/'retire04' and root.resolve()==root and PACKAGE_GROUP=='build04'
    branch=approved()['trace']
    assert branch=='39085901df3806bb557c7e4b0b7854a6515ef65555058c17d07876ecbd31a83e'
    helpers=HOSTS|{TRACE:branch}
    for name,h in helpers.items():
        f=SD/name if name!=TRACE else U.parent/'inspection/body/retire04/trace.gd'
        exact(f,h)
        target=root/name
        assert target.resolve()==target and not target.exists()
        put(target,f.read_bytes())
        exact(target,h)
        archive=U/'scripts'/(h+'.gd')
        if not archive.exists():put(archive,f.read_bytes())
        exact(archive,h)
    return helpers

def archive(root):
    plan=approved()
    extras=[D3/'staged.json',D3/'inventory.json',PATH04]
    extras.extend(U/'reports'/(k+'.json') for k in FIXED_REPORTS)
    extras.extend(U.parent/k for k in plan['evidence'])
    extras.extend(U/label/k for label in ('retire03','retire03trace') for k in RUN_META)
    for f in extras:
        h=exact(f)
        dest=root/'build04-inputs'/(h+f.suffix)
        assert dest.resolve()==dest
        if not dest.exists():put(dest,f.read_bytes())
        exact(dest,h)

def old_targets(proof):
    assert proof['third_update']['parent_pack']==B3
    return {k:v for k,v in plan03()['targets'].items()}

def check_archive(runs,review_path,bound_file,proof):
    assert proof['supplement_pin']==PIN04
    plan=approved()
    verify_series(plan,read(source_path(plan['dependencies']['unchanged'])),deep=True)
    required=(set(plan['parents'])-set(plan['retested']))|set(plan['retested'].values())|set(BATCHES)|set(pair_cases(plan))
    assert required<=set(runs)
    assert (set(runs)&set(plan['retested']))==set()
    shots=review_path/'画面清单.json';bound_file(shots)
    picture=read(shots)
    assert picture['pack']==proof['target_pack'] and len(picture['images'])==36
    for name,entry in picture['images'].items():
        assert Path(name).name==name and name.endswith('.png')
        label=entry['batch']
        assert entry['captured_pack']==runs[label]['tested_pack']
        assert entry['target_pack']==proof['target_pack']
        assert exact(U/label/name)==entry['sha256']==read(U/label/'probe.json')['records'][entry['record']]['png']
        if entry['record'].startswith('arm-'):
            assert label==plan['retested']['rapidfinal'] and runs[label]['tested_pack']==proof['target_pack']
    files=[D3/'staged.json',D3/'inventory.json',PATH04]
    files.extend(U/'reports'/(k+'.json')for k in FIXED_REPORTS)
    files.extend(U.parent/k for k in plan['evidence'])
    files.extend(U/label/k for label in ('retire03','retire03trace') for k in RUN_META)
    for p in files:
        h=exact(p)
        dest=review_path/'build04-inputs'/(h+p.suffix)
        bound_file(dest)
        exact(dest,h)
    for key,flags in BATCHES.items():
        assert runs[key]['cases']==flags and runs[key]['tested_pack']==proof['target_pack']
        target=review_path/'测量'/key/'target.json'
        bound_file(target)
        exact(target,plan['targets'][key]['sha256'])
    base=review_path/'测量'/PAIR/'target.json'
    bound_file(base)
    exact(base,plan['base_pair']['target.json'])
    assert runs[PAIR]['tested_pack']==B3 and runs[PAIR]['cases']==BATCHES['setpatch04']
    if plan['extra_pair']:
        assert runs[EXTRA_PAIR]['tested_pack']==B3 and runs[EXTRA_PAIR]['cases']==BATCHES['setpatch04']
        f=review_path/'测量'/EXTRA_PAIR/'target.json'
        bound_file(f);exact(f,plan['extra_pair']['target.json'])
    else:assert EXTRA_PAIR not in runs
    assert not {'retire03','retire03trace'}&set(runs)
    cases=plan['parents']|{'retire03':dict(case='menu,retire,cohort,families,packed')}
    for old,new in plan['retested'].items():
        assert runs[new]['cases']==cases[old]['case'] and runs[new]['tested_pack']==proof['target_pack']
    for filename in ('build04-eye-moving','build04-eye-alignment','build04-lineage','build04-title-windows',
                     'build04-retire','build04-suite','build04-integration'):
        f=review_path/'复核'/(filename+'.json')
        bound_file(f)
        exact(f,exact(U/'reports'/f.name))
        doc=read(f)
        assert doc.get('pack',doc.get('final',doc.get('actual')))==proof['target_pack']
        if filename.endswith(('-eye-moving','-eye-alignment')):
            assert doc['old']==B3 and not doc['control_differences'] and doc['observed']==len(selected(plan))
            assert doc['approved']==PIN04 and not doc['trial_differences']
            assert {key for key,value in doc['rows'].items() if value['resampled']}==set(selected(plan))
            if filename.endswith('-eye-moving'): assert set(doc['changed'])==set(plan['affected'])
        if filename=='build04-lineage':
            assert doc['approved']==PIN04 and doc['passes'] is True and not doc['exceptions']
        if filename=='build04-retire':
            assert doc['passes'] is True and doc['trace']==plan['trace']
            from patch04_check import validate_chain
            assert validate_chain(read(review_path/'测量/retire04/probe.json')['details']['retire'])==doc['qa']
        if filename=='build04-suite':
            indexed={q['label']:q for q in doc['verified'].values()}
            assert required<=indexed.keys()==runs.keys()
            for label,kind in [('study01','legacy,archive,movie,packed'),('show02','video,packed')]:
                measured=doc['verified'][label]['label']
                assert runs[measured]['cases']==kind and runs[measured]['tested_pack']==proof['target_pack']
            assert all(runs[k]['tested_pack']==v['pack'] and runs[k]['hashes']['probe.json']==v['probe']for k,v in indexed.items())
    d=review_path/'测量/retire04'
    for k,h in (HOSTS|{TRACE:plan['trace']}).items():
        bound_file(d/k)
        exact(d/k,h)
    for f in read(d/'probe.json')['details']['retire']['fields_trace']:
        name=f['image']
        assert Path(name).name==name and name.endswith('.png')
        bound_file(d/name);exact(d/name,exact(U/'retire04'/name))
