"""Per-image data provenance for build04. Reuse refers to signed observations, never inferred frame equality."""
from patch04 import *
import collections
from evidence import run
from measure import roi,persist
from matrix import eyes
from eye_delta import master,actors
from cohort import connect as lineage
from pathlib import Path

def packed(name,stage,flags):
    d=U/name
    r=run(name,set(flags.split(',')),stage)
    m=read(d/'pack-read.json')
    a=read(d/'actual.json')
    assert r['cases']==flags and r['packed'] and m['receipt']==exact(U/stage['tag']/'staged.json')
    assert m['assets']==ASSET_PIN
    assert a['cmd'][a['cmd'].index('--main-pack')+1]==str(U/('Windows-'+stage['tag'])/'AsukaMotion.pck')
    assert a['helpers']['tests/opening.gd']==HOSTS['tests/opening.gd']
    if 'landmarks' in flags:
        assert a['helpers']['inspection/eyes/inspector.gd']=='923d291111d4260453d3a9c8edd56aa24ab7fec0334959fdc231c30cca16d66a'
    return r

def signed_matrix(name,dest=False):
    d=U/name
    if dest:
        status=eyes(name,name=='blinkpatch04')
        persist(name+'-matrix',status)
    else:status=read(U/'reports'/(name+'-matrix.json'))
    assert status['tag']==name and status['items']==len(read(d/'target.json'))
    return dict(pack=read(d/'pack-read.json')['sha256'] if (d/'pack-read.json').is_file() else None,
                probe=exact(d/'probe.json'),result=exact(d/'result.json'),rgb=status['rgb'],log=status['marks'],count=status['items'])

def hfile(path):
    assert path.resolve()==path and physical(path)
    h=hashlib.sha256()
    with path.open('rb')as f:
        for buf in iter(lambda:f.read(1024*1024),b''):h.update(buf)
    return h.hexdigest()

def read_samples(name,locator,phases,pins):
    """Use fixed file, index and absolute byte offset, validating identity and frame order."""
    d=U/name
    exact(d/'probe.json',pins['probe']);exact(d/'result.json',pins['result'])
    exact(d/'landmarks.jsonl',pins['log'])
    assert pins['rgb']==hfile(d/'eyes.rgb')
    rows={}
    intervals={start+i:(key,i) for key,start in locator.items() for i in range(len(phases))}
    assert len(intervals)==len(locator)*len(phases) and min(intervals)>=0
    with (d/'landmarks.jsonl').open(encoding='utf8')as lines,(d/'eyes.rgb').open('rb')as rgb:
        for number,line in enumerate(lines):
            if number not in intervals:continue
            key,i=intervals.pop(number)
            r=json.loads(line)
            z=r['eyes'];amount=z['bytes']
            assert amount>=0 and r['id']==key==z['id'] and abs(r['t']-phases[i])<1e-8
            assert r['ready'] and z['ready'] and z['ok']
            if amount:
                assert z['offset']>=0 and amount==z['w']*z['h']*3
                rgb.seek(z['offset'])
                frame=rgb.read(amount)
                assert len(frame)==amount
                digest=hashlib.sha256(frame).hexdigest()
            else:
                assert z['offset']==-1 and phases[i]==5.5 and z['reason']=='info_only'
                digest=None
            context=[r[k] for k in ('id','mode','size','recipe_id','sha256','parts')]
            context+=[z.get(k)for k in ('source_size','roi','source_roi','scale','center','w','h','bytes','gaze','blink','anchors')]
            rows[key,i]=[context,digest]
    assert not intervals
    return rows

def prior_samples(old,ids,phases):
    loc=collections.defaultdict(dict);merged={}
    for k in ids:
        label,start=old['rows'][k]['current']
        assert old['origin'][label]['pack']==B3
        loc[label][k]=start
    for label,index in loc.items():
        merged.update(read_samples(label,index,phases,old['origin'][label]))
    return merged

def trial_samples(plan,phases):
    loc=collections.defaultdict(dict);out={}
    for k,ref in plan['references'].items():
        loc[ref][k]=read(U/ref/'target.json').index(k)*len(phases)
    for ref,tables in loc.items():
        status=signed_matrix(ref)
        assert status['pack'] is None
        checked=run(ref,{'landmarks','naturaleyes','target'})
        assert not checked['packed'] and checked['cases']=='landmarks,naturaleyes,target'
        out.update(read_samples(ref,tables,phases,status))
    return out

def compare_rows(ids,new,old,phases,kind):
    differences={}
    assert new.keys()==old.keys()=={(k,n)for k in ids for n in range(len(phases))}
    for key in ids:
        for i,t in enumerate(phases):
            before,digest=old[key,i]
            after,actual=new[key,i]
            assert before==after,(kind,'viewport or timing',key,i)
            if actual!=digest:differences.setdefault(key,[]).append(round(t,8))
    return differences

def compare_series(stage,plan,kind):
    moving=kind=='moving'
    assert moving or kind=='alignment'
    tag='blinkpatch04' if moving else 'partspatch04'
    ids=selected(plan)
    packed(tag,stage,BATCHES[tag])
    d=U/tag
    exact(d/'target.json',plan['targets'][tag]['sha256'])
    assert read(d/'target.json')==ids
    phases=[n/60 for n in range(46,76)]if moving else [.52,.85,.925,1.8,3.7,5.5]
    identity=signed_matrix(tag,True)
    current=read_samples(tag,{k:i*len(phases)for i,k in enumerate(ids)},phases,identity)
    anchor=U/'reports'/('build03-eye-'+kind+'.json')
    exact(anchor,FIXED_REPORTS[anchor.stem]);old=read(anchor)
    assert old['final']==B3 and old['phases']==len(phases)
    assert set(old['rows'])==(set(master()) if moving else set(actors()))
    before=prior_samples(old,ids,phases)
    changed=compare_rows(ids,current,before,phases,kind)
    trial_diff=compare_rows(ids,current,trial_samples(plan,phases),phases,kind) if moving else {}
    controls=sorted(set(changed)&set(plan['controls']))
    loc={k:[tag,i*len(phases)]for i,k in enumerate(ids)}
    index={k:dict(old=p['current'],current=loc.get(k,p['current']),resampled=k in loc)for k,p in old['rows'].items()}
    report=dict(old=B3,final=stage['pack'],approved=PIN04,kind=kind,rows=index,
             origin=old['origin']|{tag:identity},changed=changed,phases=len(phases),observed=len(ids),
             previous_only=len(index)-len(ids),control_differences=controls,trial_differences=trial_diff,
             sources=plan['references'] if moving else {},prior_index=exact(anchor))
    persist('build04-eye-'+kind,report)
    assert not controls and not trial_diff,(kind,controls,list(trial_diff))
    if moving:assert set(changed)==set(plan['affected'])
    return report

def mouth_differences(before,after):
    assert list(after)==list(before)
    assert all(set(before[k])==set(after[k])=={'art','end','rest','mute','weak','half','peak','geometry'} for k in before)
    return {k:[t for t in row if row[t]!=after[k][t]] for k,row in before.items() if row!=after[k]}

def check_mouth(stage,plan):
    group='setpatch04';keys=selected(plan)
    batches=pair_names(plan)+[group]
    coverage={};observations={};stamps={}
    for name in batches:
        d=U/name
        pack=stage if name==group else frozen03()
        packed(name,pack,BATCHES[group])
        assert read(d/'actual.json')['helpers']['tests/visibility.gd']==VISIBILITY
        observations[name]=roi(name)
        assert list(observations[name])==read(d/'target.json')
        stamps[name]=dict(pack=pack['pack'],log=exact(d/'mouth.jsonl'),rgb=exact(d/'mouth.rgb'),probe=exact(d/'probe.json'),result=exact(d/'result.json'))
        if name!=group:
            for i,k in enumerate(observations[name]):
                assert k not in coverage
                coverage[k]=[name,i]
    exact(U/group/'target.json',plan['targets'][group]['sha256'])
    assert list(coverage)==list(observations[group])==expanded(keys)
    compare={k:row for label in pair_names(plan) for k,row in observations[label].items()}
    errors=mouth_differences(compare,observations[group])
    return dict(old=B3,final=stage['pack'],approved=PIN04,observed=len(coverage),states=7,prior=coverage,
                hashes=stamps,passes=not errors,exceptions=errors)

NEG={'tip58','left','right','same','alpha','clock','full','bounded','bottom','restore','age','monotone','other','other_pixel'}
WHERE=[78,80,81,83,84,86]
AGES=[.352,.352,.896,.896,.216,.216]
def raw_reference():
    p=U/'retire03trace/probe.json'
    exact(p,'efa787b2c27886a20b72a859caab19f86d826c9e33ae0ca0be84599b4ad327ca')
    raw=read(p)['details']['safety']
    prior=U/'retire03/probe.json'
    exact(prior,'8b2fefe5b03d79aed079d66d29d0e50539f12c9a317853d60bb3268e3391cbc0')
    assert {k:v for k,v in raw.items()if k!='fields_trace'}==read(prior)['details']['retire']
    assert not raw['ok'] and len(raw['checks'])==124 and len(raw['errors'])==6 and len(raw['references'])==34
    return raw

def validate_chain(payload):
    raw=payload['raw'];qa=payload['qa']
    assert raw==raw_reference()
    assert all(payload[k]==raw[k]for k in raw if k not in ('ok','errors','failures'))
    assert payload['ok'] is True and payload['failures']==payload['errors']==[]
    assert qa['ok'] is True and qa['monotone'] is True and qa['raw_gate'] is True
    assert set(qa['negative'])==NEG and all(x is True for x in qa['negative'].values())
    assert len(qa['rows'])==6
    for j,v in enumerate(qa['rows']):
        assert v['idx']==WHERE[j] and v['age']==AGES[j] and v['expected']=='lr201d'
        assert v['code']==raw['checks'][v['idx']][1]
        assert v['clock_count']==v['clock_ok']==151 and v['full_count']==v['full_ok']==120
        assert all(v[key] is True for key in ('ok','tip58','first85','age_ok','left','right','same','alpha','bounded','bottom','restore'))
    return qa

def check_retire(stage,plan):
    from PIL import Image
    assert plan['trace']==TRACE_PIN
    d=U/'retire04'
    packed('retire04',stage,'menu,retire,cohort,families,packed')
    actual=read(d/'actual.json')
    assert actual['cmd'][actual['cmd'].index('--script')+1]==str(d/'tests/opening.gd')
    for key,h in (HOSTS|{TRACE:TRACE_PIN}).items():
        exact(d/key,h)
        assert actual['helpers'][key]==h
    p=read(d/'probe.json')['details']
    for part in ('menu','cohort','families'):
        assert p[part]['ok'] and not p[part]['failures']
    obs=p['retire']
    qa=validate_chain(obs);data={}
    for row in obs['fields_trace']:
        name=row['image']
        assert Path(name).name==name and name.endswith('.png') and name not in data
        with Image.open(d/name) as im,Image.open(U/'retire03trace'/name) as old:
            assert im.size==old.size==(1440,180) and im.mode==old.mode=='RGBA'
            assert im.tobytes()==old.tobytes()
            assert hashlib.sha256(im.crop((0,0,1440,92)).tobytes()).hexdigest()==row['top']
        data[name]=exact(d/name)
    assert len(data)==8
    return dict(pack=stage['pack'],passes=True,raw_rejected=True,original_checks=124,original_errors=obs['raw']['errors'],
                qa=qa,images=data,trace=plan['trace'],actual=exact(d/'actual.json'),receipt=exact(d/'result.json'))

def verify(mode):
    assert PACKAGE_GROUP=='build04' and guard.app_idle()
    stage=read(U/'build04/staged.json');plan=approved();lineage(stage)
    if mode=='retire':
        persist('build04-retire',check_retire(stage,plan))
    elif mode=='mouth':
        evidence=check_mouth(stage,plan)
        persist('build04-lineage',evidence)
        assert evidence['passes'],list(evidence['exceptions'])
    else:
        compare_series(stage,plan,mode)

if __name__=='__main__':
    import sys
    assert len(sys.argv)==2
    verify(sys.argv[1])
