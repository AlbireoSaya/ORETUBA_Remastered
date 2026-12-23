"""Make earlier observations auditable without crediting them as runs of the new PCK."""
from evidence import *
from matrix import actors

def connect(stage,labels):
    reference=read(U/stage/'staged.json')
    expected=reference['source']
    rows={}
    for label in labels:
        d=U/label
        row=run(label,set())
        inputs=read(d/'result.json')['after']
        actual=read(d/'actual.json')
        row['isolated_trial']=bool(actual.get('overlay',{}).get('trial'))
        row['other_inputs']={k:[inputs.get(k),expected.get(k)]for k in sorted(inputs.keys()|expected.keys())if inputs.get(k)!=expected.get(k)}
        assert row['other_inputs'].keys()<=ALLOWED|SIDE|EXTRA
        row['statement']='prior_or_isolated_measurement' if row['other_inputs'] or row['isolated_trial'] else 'source_equivalent'
        rows[label]=row
    return rows

def compare_full(prior,current):
    a=U/prior
    b=U/current
    ref=actors()
    assert read(a/'probe.json')['details']['landmarks']['count']==read(b/'probe.json')['details']['landmarks']['count']==len(ref)
    def records(path):
        with path.open(encoding='utf8')as f:
            for line in f:yield json.loads(line)
    left=records(a/'landmarks.jsonl')
    right=records(b/'landmarks.jsonl')
    count=0
    changed={}
    body_outside={}
    with (a/'eyes.rgb').open('rb')as old,(b/'eyes.rgb').open('rb')as new:
        for p,q in zip(left,right,strict=True):
            count+=1
            assert p['t']==q['t'] and p['id']==q['id'] and p['sha256']==q['sha256']
            assert p['parts']==q['parts'] and p['recipe_id']==q['recipe_id']
            assert p['body']['sha']==q['body']['sha'] and p['body']['group_id']==q['body']['group_id'],(q['id'],q['t'])
            if p['body'].get('body_pixels')!=q['body'].get('body_pixels'):
                body_outside.setdefault(p['id'],[]).append(q['t'])
            x,y=p['eyes'],q['eyes']
            if q['t']>=5:continue
            assert x['bytes']==y['bytes'] and x['roi']==y['roi'] and x['offset']==old.tell() and y['offset']==new.tell()
            if old.read(x['bytes'])!=new.read(y['bytes']):
                changed.setdefault(q['id'],[]).append(q['t'])
        assert not old.read(1) and not new.read(1)
    assert count==len(ref)*6
    return dict(source=prior,packed=current,rechecked=len(ref),samples=count,unchanged_geometry=count,
         eye_changes=changed,other_pixels=body_outside)

def compile_report(stage,tests,history,labels):
    manifest=read(U/stage/'staged.json')
    assert manifest['pack']==sha(NEXT)
    import cohort
    mapping=cohort.connect(manifest)
    for label in tests:
        record=read(U/label/'actual.json')
        assert 'packed' in record['case'].split(',') and '--main-pack' in record['cmd']
        assert read(U/label/'result.json')['after']==cohort.origin(label,manifest,mapping)['source']
    previous=connect(stage,history)
    reports={q.relative_to(U).as_posix():sha(q)for q in sorted((U/'reports').glob('*.json'))}
    assert isinstance(labels,dict) and set(labels)=={'faces','song','loop','classic','arms'}
    return dict(previous=previous,screen_labels=labels,reports=reports,temporary=U.relative_to(R).as_posix())

