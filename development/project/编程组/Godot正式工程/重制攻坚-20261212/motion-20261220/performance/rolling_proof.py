"""Independent queue replay and source/receipt checks for experiment05.

Inputs are approved metadata and existing QA receipts. No game artwork,
dialogue, accounts or user saves are opened. No engine is launched.
"""
from __future__ import annotations
import json, re, sys
from diagnose import HERE, I, BASE, F, sha
from proof04 import load, hint, checked, IMAGES, R903, method, MIB, BASE_PIN
from validator_chains import audit, overlay

EXPERIMENT='experiment05'
PIN='147092b56d982ea760a6eaf4d44db73345db0d1392259e6d954ccc930f69f16c'
PROBE='1eade4517c17da4c5bf75caa789e59c040114b87f93079ce8439ddd947933084'
RUNNER='99175a3bd605917ffddeae313b53982013cd18c629a46ffbafe8ed44b2219116'
TRIAL=HERE/EXPERIMENT
PIC='formal/unified_picture_store.gd'
CAT='formal/presentation_catalog.gd'
BRIDGE='formal/presentation.gd'


def check_sources():
    original={r['path']:r['sha256'] for r in map(json.loads,(I/'base/members.jsonl').read_text('utf8').splitlines())}
    delta=load(TRIAL/'diagnostic/delta.json')
    assert delta['base']==BASE_PIN and delta['pck']==PIN and delta['diagnostic'] and not delta['publishable']
    assert sha((TRIAL/'diagnostic/Wingless.pck').read_bytes())==PIN
    pins=overlay(EXPERIMENT)
    assert set(pins)=={PIC,CAT,BRIDGE}
    assert all(sha((BASE/k).read_bytes())==original[k] for k in pins)
    chains=audit({EXPERIMENT:pins})
    assert chains==load(TRIAL/'witnesses.json')
    assert all(v['experiments'][EXPERIMENT]['match'] and k not in pins for k,v in chains.items())
    prior=overlay('experiment04')
    def body(folder,key):
        return (folder/key).read_text('utf8')
    stamps={}
    for name,funcs in {
        CAT:['open','_pc_picture_request','picture_selection','texture','picture_requests_at','picture_selection_available'],
        PIC:['request_key', '_site_key','selection','texture_for','_locate_object','_verified','_single',
             '_decoded_part','_composition_source','_composed','_remember','_existing','_retained_texture_bytes','_image','checkpoint_background_job']}.items():
        for fn in funcs:
            old=method(body(BASE,name),fn)
            new=method(body(TRIAL/'project',name),fn)
            assert old==new
            stamps[name+'::'+fn]=sha(new.encode('utf8'))
    for key,fn in [(PIC,'preflight_job'),(CAT,'_batch_order')]:
        assert prior[key]==sha((HERE/'experiment04/project'/key).read_bytes())
        old=method(body(HERE/'experiment04/project',key),fn)
        assert old==method(body(TRIAL/'project',key),fn)
        stamps['04::'+fn]=sha(old.encode('utf8'))
    store=body(TRIAL/'project',PIC)
    before=method(body(BASE,PIC),'preflight_ot_selection')
    after=method(store,'preflight_ot_selection')
    begin=after.index('\t# Fail closed on the same checks')
    end=after.index('\tif texture_for(row) == null:',begin)
    kept=(after[:begin]+after[end:]).replace(', window: RasterWindow = null','')
    assert before==kept
    assert after.index('FileAccess.get_sha256') < after.index('_preflight_decoded.has') < after.index('window.claim(') < end
    window=store.split('class RasterWindow extends RefCounted:')[1].split('\nfunc preflight_ot_selection')[0]
    assert window.count('WorkerThreadPool.add_task(')==1
    assert window.count('WorkerThreadPool.wait_for_task_completion(')==2
    assert 'NOTIFICATION_PREDELETE' in window and 'if what == NOTIFICATION_PREDELETE' in window
    assert '48 * 1024 * 1024' in window and '24 * 1024 * 1024' in window
    assert window.index('var status := WorkerThreadPool.wait_for_task_completion(task)')<window.index('job.image == null')
    assert not any(q in window for q in ['get_tree(', 'ImageTexture.', 'SceneTree', '_recent', 'FileAccess.', 'await '])
    assert 'queue[at] = null' in window and 'ids[0] = -1' in window
    assert 'if workers < 1 or at >= queue.size() or queue[at].sha != sha:' in window
    scope=method(body(TRIAL/'project',CAT),'preflight_inherited')
    assert scope.index('program.preflight_inherited(')<scope.index('scope.window.close()')<scope.index('_active_batch = previous')
    stage=body(TRIAL/'project',BRIDGE)
    rev=load(TRIAL/'bridge_trial.json')
    assert len(rev)==4
    for left,right in rev:
        assert right.endswith(' if _catalog is Catalog else '+left+')') and right in stage
        stage=stage.replace(right,left,1)
    assert stage==body(BASE,BRIDGE)
    assert sha((F/'check_rolling02.py').read_bytes())==RUNNER
    import check_rolling02, check_batch
    suite=check_rolling02.suite()
    assert sha(suite.encode('utf8'))==PROBE
    labels=check_rolling02.labels(suite)
    old=check_rolling02.labels(check_batch.suite())
    assert len(old)==43 and set(old)<=set(labels) and len(labels)==len(set(labels))==65
    return {'changes':pins, 'pck':PIN,'unchanged_methods':stamps,
            'validators':{k:{'n':x['chain_size'],'digest':x['expected_raw']} for k,x in chains.items()},
            'old_checks':len(old),'new_checks':sorted(set(labels)-set(old)),'qa':PROBE,'runner':RUNNER}


def schedule(jobs, cpu, pool=-1, abort_at=None):
    # Two one-shot tasks, FIFO adoption, and no slot reuse before the owner
    # releases the previous result. Model a stop both before and after claim.
    limit=0 if cpu<3 or pool in (0,1) else min(2,cpu-2)
    inflight=[]
    joined=set()
    at=0
    peak_img=peak_src=peak_n=0
    claimed=[]
    def release(j):
        assert j not in joined
        joined.add(j)
    if limit:
        while True:
            while len(inflight)<limit and at<len(jobs):
                new=inflight+[at]
                img=sum(jobs[j][1] for j in new)
                src=sum(jobs[j][2] for j in new)
                if img>48*MIB or src>24*MIB:
                    break
                peak_img=max(peak_img,img)
                peak_src=max(peak_src,src)
                peak_n=max(peak_n,len(new))
                inflight.append(at)
                at+=1
            if not inflight:
                break
            k=inflight[0]
            if abort_at==(k,'before'):
                break
            release(inflight.pop(0))
            if abort_at==(k,'after'):
                break
            claimed.append(k)
    for j in inflight:
        release(j)
    assert joined==set(range(at))
    assert claimed==list(range(len(claimed))) and peak_n<=limit
    assert peak_img<=48*MIB and peak_src<=24*MIB
    return {'started':at,'claimed':len(claimed),'joined':len(joined),'inflight':peak_n,'raster_B':peak_img,'source_B':peak_src}


def unique(rows):
    accepted={}
    for row in rows:
        job=hint(row)
        if job:
            accepted.setdefault(job[0],job)
        if len(accepted)==64:break
    return list(accepted.values())


def budgets():
    index=(IMAGES/'index.json').read_bytes()
    assert sha(index)==load(I/'base/data.json')['formal_data/image-library/index.json']['sha256']
    highest={}
    scenes=dual=stops=0
    for pin in json.loads(index)['scenes']:
        if pin['source']!='OT':continue
        info=json.loads(checked(IMAGES,pin))
        assert info['source']=='OT' and info['scene']==pin['scene']
        jobs=unique(v for v in info['selections'] if v.get('status') in ('admitted_rendition','approved_original_only') and isinstance(v.get('rendition'),dict))
        for cpu,pool in [(1,-1),(2,-1),(3,-1),(4,-1),(8,-1),(12,0),(12,1)]:
            result=schedule(jobs,cpu,pool)
            if cpu<=2 or pool in (0,1):
                assert not result['started']
                dual+=1
            for key,num in result.items():
                highest[key]=max(highest.get(key,0),num)
        for k in range(len(jobs)):
            for phase in ('before','after'):
                row=schedule(jobs,12,abort_at=(k,phase))
                assert row['claimed']<=k
                stops+=1
        scenes+=1
    sample=[r[3] for r in load(next(R903.glob('details-*.json')))]
    assert len(sample)==107
    observed_order=unique(sample)
    cold=schedule(observed_order,12)
    assert cold['started']==cold['claimed']==cold['joined']==23
    return {'scenes':scenes,'zero_worker_cases':dual,'failure_positions':stops,
            'model_peak':highest,'sample_cold':cold,'sample_dual_cpu':schedule(observed_order,2),
            'empty':schedule([],12),'note':'Hypothetical admitted rows. Owned buffers only. Excludes internal codec and GPU memory.'}


def check_engine(label):
    assert re.fullmatch('logic-e[0-9]+',label)
    path=HERE/label
    docs={n:load(path/(n+'.json')) for n in ('launch','logical','seat','verdict')}
    run=docs['launch'];out=docs['logical'];verdict=docs['verdict']
    assert run['pack']==PIN and run['runner']==RUNNER and run['inputs']['qa_logic.gd']==PROBE
    assert sha((path/'host/qa_logic.gd').read_bytes())==PROBE
    assert out['ok'] and verdict['ok'] and not verdict['errors'] and not docs['seat']['faults']
    assert set(out['checks'])==set(run['expected']) and len(run['expected'])==verdict['total']==65
    assert all(item is True for item in out['checks'].values())
    return {'label':label,'verdict':verdict,'logs':{n:sha((path/n).read_bytes()) for n in ['launch.json','logical.json','seat.json','verdict.json','game.log']}}


if __name__=='__main__':
    assert __debug__ and sys.dont_write_bytecode and re.fullmatch('rolling[0-9]+',sys.argv[1])
    result={'source':check_sources(),'model':budgets()}
    if len(sys.argv)>2:
        result['engine']=check_engine(sys.argv[2])
    raw=(json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode('utf8')
    with (HERE/(sys.argv[1]+'.json')).open('xb') as out:out.write(raw)
    print(sha(raw),result['model'],result.get('engine',{}).get('verdict'))
