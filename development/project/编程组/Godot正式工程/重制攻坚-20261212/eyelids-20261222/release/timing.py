"""Admit only exact controller changes on the signed blink04 visual revision."""
from pathlib import Path
import sys,json,re,hashlib,functools
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
prior=HERE/'blink_v2.py'
if prior.resolve(strict=True)!=prior or hashlib.sha256(prior.read_bytes()).hexdigest()!='a910b82caea6c42ed9bac2227d78c298fefe83079532013d737515be24a10082':
    raise SystemExit('builder drift')
import blink_v2 as plates
from blink_v2 import v1,e,g,h,require,pinned,plain,sha,digest,canonical,OUT,PRE,PACK,BASELINE,BASE,PARENT,ROOT,GAME,E
BUILDER=digest(HERE/'timing.py')
A='motion/events.gd'
B=E+'surface.gd'
C=E+'contract.gd'
ALLOWED={A,B,C}
ART='eeb2a5356b210dd34303a928f03ec21389eb4bd2d78bf4d4d1a8b8ac9988b87d'
ART_DELTA='31535fa467a39ccbd9ccec3246509474558c0f9e96a81bed8c77756b5455ab79'
ART_PLAN='98901ba0d9c3a0ba82e2eddb59d765c86d652852b27554be5606e1516b929afd'
ART_MANIFEST='2c9909797468738bd8b4fbdc8566a10bf628b80786f6f6a103ff027633215610'
ART_INTEGRATION='e6cfad4e5f34e465ae3f306c2d0e5f48bae53bdbf708fa330e4a965a3f4fd2f1'
@functools.lru_cache(maxsize=1)
def artwork():
    d=json.loads(pinned(OUT/'blink04/delta.json',ART_DELTA))
    spec=json.loads(pinned(OUT/'blink04.plan.json',ART_PLAN))
    require(d['pck']==ART and d['plan_sha256']==ART_PLAN and spec['manifest']==ART_MANIFEST and
        spec['integration_delta']==ART_INTEGRATION and d['overlay']==spec['overlay'] and d['builder']==digest(prior),'visual baseline proof')
    data=v1.pk.parse(pinned(OUT/'blink04'/PACK,ART,shared=True))
    require(len(data)==887 and all(sha(data[k])==v['sha256'] for k,v in d['overlay'].items()),'visual baseline members')
    return {k:data[k] for k in d['overlay']}
def validate(old,current):
    visual=old|artwork()
    require(visual.keys()==current.keys() and {k for k in current if current[k]!=visual[k]}==ALLOWED,'visuals or unrelated files changed')
    a=sha(visual[B]).encode()
    require(visual[C].count(a)==1 and visual[C].replace(a,sha(current[B]).encode())==current[C],'unrelated contract edit')
    expected={A:'74d772d8cfe8627343af6475e818d4462ee9d1ed8dc6ad89c2b8841d980476c8',
              B:'7c4a5564497364a059960960cae8b99744bef7945f628965f76da80e053c5ea4',
              C:'800f509baa8efef5e1c9ff69a36346a7a1fef3128a1c235ada4e48a7f6b4148b'}
    require(all(sha(current[k])==v for k,v in expected.items()),'unexpected timing revision')
    a=current[A]
    for line in (b'var _sample_lids := false',b'\t_sample_lids = _enabled and policy.get("mode") in ["standard","high"]',
                 b'\t\t\t\tif _sample_lids and record.entry.mode=="motion" and not record.state.has("closure") and not record.state.get("original",false):',
                 b'\t\t\t\t\tlayer.sample_lids(record.time)'):
        require(a.count(line+b'\n')==1,'event gate drift')
        a=a.replace(line+b'\n',b'')
    require(a==visual[A],'unrelated runtime change')
    idx=current[B].index(b'# Between ambient ticks')
    end=current[B].index(b'func details()',idx)
    require(current[B][:idx]+current[B][end:]==visual[B],'non-local surface edit')
    require(b'_period = 1.0 / clampi(int(policy.get("ambient_hz",24)),12,30)' in current[A],'global rate policy drift')
    return {key:dict(before=sha(visual[key]),after=sha(current[key])) for key in sorted(ALLOWED)}
def signatures(old,new):
    validate(old,new)
    return plates.signatures(old,old|artwork())
def plan(label,pin,old):
    require(label=='blink05' and pin=='ea50d6224dd6e93f86c3829d0e64484488ac973095261fee7a067c84e15cff55','unexpected timing plan')
    spec,changes=plates.plan(label,pin,old)
    data=json.loads(pinned(v1.B/'integration'/('r'+label[-2:])/'delta.json',spec['integration_delta']))
    base=json.loads(pinned(v1.B/'integration/r04/delta.json',ART_INTEGRATION))
    require(data['previous_manifest']==ART_MANIFEST and data['previous']=='r04' and all(
        data[k]==base[k] for k in ('slots','cards','story_cards','gallery','story','uses','signatures','panels')),'artwork mismatch')
    require(not any(data['incremental'][k] for k in ('slots','gallery','story','uses')),'unexpected image delta')
    diff=validate(old,old|changes)
    timing=data['timing']
    require(timing['base_release_delta']==ART_DELTA and timing['files']==diff and timing['base_pck']==ART,'unsigned timing changes')
    return spec|{'visual_pck':ART,'visual_delta':ART_DELTA,'timing_members':diff,'panel_builder':digest(prior)},changes
def archived(args):
    obj=v1.archived(args)
    require(obj['visual_pck']==ART and obj['visual_delta']==ART_DELTA and
            all(obj['timing_members'][k]['after']==obj['overlay'][k]['sha256'] for k in ALLOWED),'timing archive')
    return obj
v1.ALLOWED.add(A)
v1.plan=plan
v1.signatures=signatures
v1.BUILDER=BUILDER
h.archived=archived
if __name__=='__main__':v1.main()

