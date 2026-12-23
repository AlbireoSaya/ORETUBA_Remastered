"""Bind the reviewed changed-eye domain to the independent, unmodified build01 measurements."""
import hashlib
from eye_release import *
from matrix import eyes,actors,roi,persist
from evidence import run
from cohort import FIRST,STAGE,INVENTORY
SOURCE_COURSES=('blinkfinal','blinkextra','blinkcourse01','blinkcourse02')
ART='portrait:aki01k'
MASTER_PIN='d4e12cee8f11846cf9d831779a137669576e881048e42540545ac08fe674e3c0'
OLD_SEVEN='d62e6eddd5a9164040b8b13d3333ace3c68a46d4bb1d8972a87d472aa03c6fa7'

def master():
    basis=U/'selections/all-eyes.inputs.json'
    assert physical(basis) and sha(basis)==MASTER_PIN
    origin=read(basis)['courses']
    assert set(SOURCE_COURSES)==set(origin)
    ids=[]
    for label in SOURCE_COURSES:
        d=U/label
        assert read(d/'pack-read.json')['sha256']==FIRST
        assert sha(d/'target.json')==origin[label]['sha256']
        ids.extend(read(d/'target.json'))
    assert len(ids)==len(set(ids))==983 and ART in ids
    return ids

def mouth_controls(extra):
    # Every voiced subject, targeted small mouths, all muted/no-audio cases, and approved exceptions.
    d=U/'selections'
    report=U/'reports/set08-matrix.json'
    assert sha(d/'all-lines.json')=='f9c3dd9dd77fee2b9f7c37c2a9abaf5ac5ac2217d4e38acbb6d91d265ee44f3b'
    assert sha(report)==OLD_SEVEN and sha(d/'small03.json')==sha(U/'small03/target.json')
    rows=read(d/'all-lines.json')['ids']+read(d/'small03.json')
    silent=read(report)['no_audio']+read(report)['unseen']
    assert len(silent)==14 and len(set(read(d/'all-lines.json')['ids']))==35
    return list(dict.fromkeys(rows+silent+['portrait:extra_hiy_003_v167']+list(extra)))

def fixed(path,payload):
    assert path.resolve()==path and path.parent==U/'selections'
    if not path.exists():dump(path,payload)
    assert physical(path) and read(path)==payload
    return sha(path)

def prepare_delta(request):
    assert guard.app_idle() and sha(U/'build01/staged.json')==STAGE
    frozen=frozen2()
    old=frozen['source']
    live=project_source(SD/'project')
    assert live.keys()==read(U/'build02/actual.json')['overlay']['overlay'].keys()
    approved=request['approved']
    source_delta(old|live,approved)
    assert all(k in live for k in approved)
    roster=master()
    changes=set(request['affected'])
    static=set(request.get('static_affected',[]))
    negative=set(request['control'])
    assert changes and negative and not changes&negative and not changes&static
    assert changes<=set(roster)-{ART} and not static&(set(roster)-{ART})
    assert (static|negative)<=actors().keys()
    target=changes|static|negative
    picked=[k for k in roster if k in target]
    assert changes<=set(picked) and len(picked)<=983
    # Preserve the original four capture ranges even when a filtered range is shorter.
    parts=[k for k in actors() if k in target]
    assert len(parts)==len(target)
    batches={'partsdelta03':parts,'setdelta03':mouth_controls(request['mouth_controls'])}
    assert set(batches['setdelta03'])<=actors().keys()
    natural=[]
    for index,label in enumerate(SOURCE_COURSES,1):
        chosen=[k for k in read(U/label/'target.json') if k in target]
        if chosen:batches[f'blinkwidefinal{index:02d}']=chosen
        natural.extend(chosen)
    assert natural==picked
    assert request['evidence']
    for key,fp in request['evidence'].items():
        p=U.parent/key
        assert p.resolve()==p and p.is_relative_to(U.parent) and physical(p) and sha(p)==fp
    manifests={}
    for code,ids in batches.items():
        assert ids and len(set(ids))==len(ids)
        path=U/'selections'/(code+'.json')
        manifests[code]=dict(sha256=fixed(path,ids),count=len(ids))
    return fixed(PLAN_PATH,dict(tag='build03',previous=S2,older=STAGE,all_eyes=MASTER_PIN,seven=OLD_SEVEN,
        approved=approved,targets=manifests,affected=sorted(changes),static_affected=sorted(static),
        controls=sorted(negative),evidence=request['evidence']))

def records(d):
    # The resolver uses the observed byte ranges. Do not reconstruct or write synthetic frames.
    with (d/'landmarks.jsonl').open(encoding='utf8')as f,(d/'eyes.rgb').open('rb')as raw:
        for n,line in enumerate(f):
            row=json.loads(line)
            z=row['eyes']
            count=z['bytes']
            assert z['offset']==raw.tell() if count else z['offset']==-1
            buf=raw.read(count)
            assert len(buf)==count
            yield (row['id'],round(row['t'],8)),(n,z['offset'],count,hashlib.sha256(buf).hexdigest())
        assert not raw.read(1)

def scan_series(final,plan,cases,kind,names,old_groups,phase_count):
    changed,origin,table={}, {}, {}
    new_ids=[]
    for name in names:
        d=U/name
        run(name,set(cases[name].split(',')),final)
        assert sha(d/'target.json')==plan['targets'][name]['sha256']
        status=eyes(name,kind=='moving')
        persist(name+'-matrix',status)
        ids=read(d/'target.json')
        new_ids+=ids
        assert status['records']==len(ids)*phase_count
        origin[name]={'pack':final['pack'],'probe':sha(d/'probe.json'),'result':sha(d/'result.json'),
                      'rgb':status['rgb'],'log':status['marks'],'count':len(ids)}
        for key,row in records(d):
            assert key not in table
            table[key]=(name,row)
    assert len(set(new_ids))==len(new_ids)
    expected=set(plan['affected'])|set(plan['static_affected'])|set(plan['controls'])
    if kind=='moving':expected &= set(master())
    assert set(new_ids)==expected
    untouched={}
    for name in old_groups:
        d=U/name
        assert read(d/'pack-read.json')['sha256']==FIRST
        status=read(d/'probe.json')['details']['naturaleyes' if kind=='moving' else 'landmarks']
        assert sha(d/'landmarks.jsonl')==status['marks']
        assert read(d/'result.json')['after']==read(U/'build01/staged.json')['source']
        origin[name]={'pack':FIRST,'probe':sha(d/'probe.json'),'result':sha(d/'result.json'),
                      'rgb':sha(d/'eyes.rgb'),'log':status['marks'],'count':status['count']}
        active=None
        for (identity,t),(line,off,n,h) in records(d):
            if identity!=active:
                active=identity
                assert identity not in untouched
                untouched[identity]={'old':[name,line],'current':[name,line]}
            if identity in expected:
                current,(j,offset,count,digest)=table.pop((identity,t))
                assert count==n,(name,identity,t)
                item=untouched[identity]
                if line==item['old'][1]:item['current']=[current,j]
                assert item['current']==[current,j-line+item['old'][1]]
                if h!=digest:changed.setdefault(identity,[]).append(t)
    assert not table
    assert untouched.keys()==(set(master())if kind=='moving'else actors().keys())
    negative_changes=set(plan['controls'])&changed.keys()
    report=dict(kind=kind,phases=phase_count,observed=len(new_ids),previous_only=len(untouched)-len(new_ids),
        old=FIRST,final=final['pack'],origin=origin,rows=untouched,changed=changed,control_differences=sorted(negative_changes))
    persist('build03-eye-'+kind,report)
    assert not negative_changes,sorted(negative_changes)
    return report

def compare_delta():
    from cohort import connect
    final=read(U/'build03/staged.json')
    link=connect(final)
    plan=approved_plan()
    all_cases=extra_cases(link)
    lids=[k for k in sorted(all_cases)if k.startswith('blinkwidefinal')]
    natural=scan_series(final,plan,all_cases,'moving',lids,SOURCE_COURSES,30)
    fixed=scan_series(final,plan,all_cases,'alignment',['partsdelta03'],['parts04'],6)
    run('setdelta03',set(all_cases['setdelta03'].split(',')),final)
    a,b=roi('set08'),roi('setdelta03')
    assert list(b)==read(U/'setdelta03/target.json') and sha(U/'setdelta03/target.json')==plan['targets']['setdelta03']['sha256']
    diff={k:[x for x,v in r.items() if a[k][x]!=v] for k,r in b.items() if a[k]!=r}
    assert set(read(U/'selections/all-lines.json')['ids'])<=b.keys()
    result=dict(approved=sha(PLAN_PATH),actual=final['pack'],mouth_origins=[FIRST,final['pack']],
        rechecked_mouths=len(b),changed_mouths=diff,includes_geometry=True,
        natural_sha=sha(U/'reports/build03-eye-moving.json'),alignment_sha=sha(U/'reports/build03-eye-alignment.json'),
        rerun_natural=natural['observed'],rerun_alignment=fixed['observed'])
    persist('build03-lineage',result)
    assert not diff,diff
    return result

