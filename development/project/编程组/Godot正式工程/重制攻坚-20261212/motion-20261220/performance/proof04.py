"""Offline baseline, predicted queue bounds and guarded engine evidence.
No image reads. The queue model is a metadata upper bound, never a timing.
"""
from __future__ import annotations
import copy, hashlib, json, re, sys
from pathlib import Path
from diagnose import BASE, F, HERE, I, sha
from evidence import R903, IMAGES, SCENE, checked
from validator_chains import audit, overlay

BASE_PIN='ca3d7d5b1466e8d70f179641ac23208af5a32fd5b2a3215b4088bc0069722dc0'
PINS={
    'experiment01':'7d0e7a2167ccadc41acf437d20331dd9f9213085d68ffb0e4813a560c89d2228',
    'experiment02':'4bc978c189cb5bea1f84b9cc3de56dfc6fb9fcad6ff96923384cb152f4805adb',
    'experiment03':'75a85959683006c22f157d6fcc7584aa8648b73d6ea9bfc1c8b9ce297a7fe600',
    'experiment04':'f053600b976cb2da78a2ae3bf5ac6a4d15c226b43ad78f694d837a68cdeb4fc2',
}
MIB=1024*1024

def load(path):
    return json.loads(path.read_bytes())

def gate_logic(label, experiment, count, ok):
    folder=HERE/label
    launch=load(folder/'launch.json')
    checks=load(folder/'logical.json')
    verdict=load(folder/'verdict.json')
    seat=load(folder/'seat.json')
    expected=launch['expected']
    assert checks['ok'] is ok and verdict['ok'] is ok
    assert sorted(expected)==sorted(checks['checks']) and len(expected)==count==verdict['total']
    assert [key for key in expected if not checks['checks'][key]] == verdict['failed']
    assert verdict['errors']==0 and launch['pack']==PINS[experiment]
    assert not seat['faults']
    assert sha((folder/'host/qa_logic.gd').read_bytes())==launch['inputs']['qa_logic.gd']
    keys=['launch.json','logical.json','verdict.json','seat.json','game.log']
    return {'pck':launch['pack'],'verdict':verdict,'receipts':{k:sha((folder/k).read_bytes()) for k in keys}}


def method(src,name):
    exp=r'(?ms)^(?:static )?func '+re.escape(name)+r'\(.*?(?=^\S|\Z)'
    block=re.findall(exp,src)
    assert len(block)==1,(name,len(block))
    return block[0].rstrip()


def check_candidates():
    pins={r['path']:r['sha256'] for r in map(json.loads,(I/'base/members.jsonl').read_text('utf8').splitlines())}
    paths={}
    for exp,expected in PINS.items():
        folder=HERE/exp
        delta=load(folder/'diagnostic/delta.json')
        assert delta['base']==BASE_PIN and delta['pck']==expected
        assert sha((folder/'diagnostic/Wingless.pck').read_bytes())==expected
        paths[exp]=overlay(exp)
        for name in paths[exp]:
            assert sha((BASE/name).read_bytes())==pins[name]
    chains=audit(paths)
    missed={k for k,v in chains.items() if not v['experiments']['experiment02']['match']}
    assert missed=={'formal/ot_approx_scene_catalog.gd','formal/presentation_optional_inputs.gd'}
    assert all(v['experiments'][name]['match'] for v in chains.values() for name in ('experiment01','experiment03','experiment04'))
    assert not set(paths['experiment03'])&set(paths['experiment04'])
    raw=lambda trial,path:(HERE/trial/'project'/path).read_text('utf8')
    base=lambda path:(BASE/path).read_text('utf8')
    unchanged={}
    def same(trial,path,names):
        for method_name in names:
            block=method(raw(trial,path),method_name)
            assert block==method(base(path),method_name),method_name
            unchanged[path+'::'+method_name]=sha(block.encode('utf8'))
    player='formal/player.gd'
    assert raw('experiment03',player)==base(player).replace('func _restore_slot(key: String, read: Dictionary) -> bool:',
            (HERE/'experiment03/bridge_trial.txt').read_text('utf8'))
    final=F.parent/'bridge/project'/player
    existing=final.read_text('utf8')
    if 'func _restore_slot_checked(' not in existing:
        assert method(existing,'_restore_slot')==method(base(player),'_restore_slot')
    same('experiment03',player,['_valid_bookmark','_restore_bookmark','_apply_loaded_slot'])
    session='formal/session.gd'
    same('experiment03',session,['validate_snapshot','restore','_saved_source_route','_snapshot_uses_pre_r17','_seek','_prepare'])
    old=method(base(session),'_load_target_scene')
    new=method(raw('experiment03',session),'_load_target_scene')
    assert old==new.replace('var projection := _project_for_slot(scene, whole, addition) if _slot_projection != null else _cues.apply(scene, whole, addition)',
            'var projection := _cues.apply(scene, whole, addition)')
    stage='formal/presentation.gd'
    changed=base(stage)
    patches=load(HERE/'experiment04/bridge_trial.json')
    assert len(patches)==4 and changed.count('.preflight_inherited(')==4
    for before,after in patches:
        assert before in changed
        changed=changed.replace(before,after,1)
    assert changed==raw('experiment04',stage)
    pictures='formal/unified_picture_store.gd'
    same('experiment04',pictures,['request_key','_site_key','selection','texture_for','_locate_object','_verified','_single',
                 '_composed','_remember','_existing','_retained_texture_bytes','_image','checkpoint_background_job'])
    before=method(base(pictures),'preflight_ot_selection')
    after=method(raw('experiment04',pictures),'preflight_ot_selection')
    start=after.index('\t# Fail closed on the same checks')
    end=after.index('\tif texture_for(row) == null:',start)
    assert before==(after[:start]+after[end:]).replace('verified_paths: Dictionary, jobs := {}','verified_paths: Dictionary')
    catalog='formal/presentation_catalog.gd'
    same('experiment04',catalog,['open','_pc_picture_request','picture_selection','texture','picture_requests_at','picture_selection_available'])
    stock=method(base(catalog),'preflight_ot_picture')
    entry=method(raw('experiment04',catalog),'preflight_ot_picture')
    assert entry.startswith(stock.split('\treturn not selected.is_empty()')[0])
    assert '\tif selected.is_empty():\n\t\treturn false' in entry
    assert entry.count('_pictures.preflight_ot_selection(selected, verified_paths')==3
    assert '_catalog.preflight_inherited(' in changed
    assert 'program.preflight_inherited(scene, pin, flags, self)' in raw('experiment04',catalog)
    reduced={name:{label:d['match'] for label,d in v['experiments'].items()} for name,v in chains.items()}
    return {'paths':paths,'witnesses':reduced,'intact_functions':unchanged}


def hint(row,warm=False):
    # This is only a shape/size filter on the additional candidate work.
    # The actual call still goes through selection and preflight in Godot.
    recipe=row.get('rendition',{})
    if (warm or row.get('gate_policy',{}).get('kind')!='exact_original_dispatch'
        or recipe.get('operation')!='file' or recipe.get('binding_provider') not in ('r09','exact-source-art-gap-r01')
        or any(k in row for k in ('platform_native_view','cross_name_native_view','solid_source_view'))):
        return None
    parts=recipe.get('parts',[])
    if len(parts)!=1 or parts[0].get('role')!='main':
        return None
    part=parts[0]
    digest=part.get('sha256','')
    size=part.get('bytes',0)
    if not re.fullmatch('[0-9a-f]{64}',digest) or not 65536<=size<=8*MIB or part.get('path')!=f'objects/{digest[:2]}/{digest}.png':
        return None
    w,h=part['raster_size']
    if not all(z==int(z) and 0<z<=4096 for z in (w,h)):
        return None
    return digest,int(4*w*h),int(size)


def batches(rows,cpu,max_pool=-1,warm=False):
    workers=0 if cpu<3 or max_pool in (0,1) else min(cpu-2,2)
    assert 0<=workers<=2
    queue={}
    if workers:
        for row in rows:
            job=hint(row,warm)
            if job:
                queue.setdefault(job[0],job)
                if len(queue)>=64:
                    break
    work=list(queue.values())
    groups=[]
    pos=0
    while pos<len(work):
        count=memory=source=0
        while pos<len(work) and count<workers+1:
            key,size,n=work[pos]
            if size+memory>48*MIB:
                break
            count+=1;pos+=1;memory+=size;source+=n
        if count<2:
            if count==0:
                break
            continue
        assert count<=3 and memory<=48*MIB and source<=24*MIB
        groups.append((count,memory,source))
    return {'eligible_unique':len(work),'groups':len(groups),'jobs':sum(g[0] for g in groups),
            'peak_raster_bytes':max((g[1] for g in groups),default=0),'peak_file_bytes':max((g[2] for g in groups),default=0)}


def metadata():
    sample=[v[3] for v in load(next(R903.glob('details-*.json')))]
    assert len(sample)==107 and all(v['request']['scene']==SCENE for v in sample)
    expected=batches(sample,4)
    assert expected['groups']>0
    assert not batches(sample,2)['jobs'] and not batches(sample,1)['jobs'] and not batches(sample,4,1)['jobs']
    assert not batches(sample,8,warm=True)['jobs']
    original=next(v for v in sample if hint(v))
    changes=[('row','gate_policy',{'kind':'unavailable'}),('row','platform_native_view',{}),('row','cross_name_native_view',{}),
         ('row','solid_source_view',{}),('rendition','operation','replace_rgba'),('rendition','binding_provider','unknown'),
         ('part','bytes',65535),('part','bytes',8*MIB+1),('part','path','objects/other.png'),('part','sha256','invalid'),
         ('part','raster_size',[4097,1]),('part','raster_size',[1,4097]),('part','role','patch')]
    for owner,k,x in changes:
        obj=copy.deepcopy(original)
        {'row':obj,'rendition':obj['rendition'],'part':obj['rendition']['parts'][0]}[owner][k]=x
        assert hint(obj) is None
    source=(IMAGES/'index.json').read_bytes()
    assert sha(source)==load(I/'base/data.json')['formal_data/image-library/index.json']['sha256']
    scenes=0
    highest={}
    for pin in json.loads(source)['scenes']:
        if pin['source']!='OT':
            continue
        # The file table includes non-executable, composite and gated rows.
        # It is used only to bound hypothetical eligible metadata groups.
        info=json.loads(checked(IMAGES,pin))
        assert info['source']=='OT' and info['scene']==pin['scene']
        records=[v for v in info['selections'] if v.get('status') in ('admitted_rendition','approved_original_only') and isinstance(v.get('rendition'),dict)]
        for cpu in (1,2,3,4,8):
            stats=batches(records,cpu)
            for name,num in stats.items():
                highest[name]=max(highest.get(name,0),num)
        scenes+=1
    return {'metadata_scenes':scenes,'upper_bounds':highest,'recorded_107_cold_bound':expected,'negative_input_filters':len(changes),
            'recorded_107_warm_bound':batches(sample,4,warm=True),'fallback_cases':['single','dual','pool_capped','all_decoded']}


def main(label):
    assert __debug__ and re.fullmatch(r'proof[0-9]+',label)
    proofs=check_candidates()
    proofs['model_only']=metadata()
    proofs['engine']={k:gate_logic(k,n,count,ok) for k,n,count,ok in (
        ('logic-a02','experiment01',45,False),('logic-a03','experiment01',46,True),('logic-b01','experiment02',61,True),
        ('logic-c01','experiment03',36,True),('logic-d01','experiment04',43,True))}
    raw=(json.dumps(proofs,indent=2,ensure_ascii=False)+'\n').encode('utf8')
    with (HERE/(label+'.json')).open('xb') as stream:
        stream.write(raw)
    print(label,sha(raw),len(proofs['intact_functions']),proofs['model_only'])


if __name__=='__main__':
    main(sys.argv[1])
