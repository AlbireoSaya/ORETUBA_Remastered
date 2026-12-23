"""Read-only G3 v2 evidence verifier. Run in Python with -B -I -X utf8."""
import hashlib, json, sys
from pathlib import Path
from collections import Counter
assert __debug__ and sys.dont_write_bytecode
V = Path(__file__).resolve().parent
Q = V.parent
sys.path.insert(0, str(Q))
from pin_backgrounds import ROOT, D, I, load, idx, table, sha, read
T = ROOT/'临时/Wingless-Gallery-20261220'
W = T/'recall'
BASE = '95bf49de2aab279d98bfa649040407098a46a64bc289067433157b4239b7c53b'
PACKS = {0: BASE}
result = {'sources': {}, 'runs': {}, 'cases': {}, 'special': {}, 'controls': {}}
for n, folder in [(4, Q), (8, Q), (10, V)]:
    release = T/f'release/preview{n:02}'
    delta = read(release/'delta.json')
    assert delta['base'] == BASE and delta['pck'] == sha(release/'Wingless.pck')
    PACKS[n] = delta['pck']
    found = {f'formal/{p.name}':sha(p) for p in (folder/'project/formal').glob('*.gd')}
    assert len(found) == 3 and found == {k:v['sha256'] for k,v in delta['overlay'].items() if v['owner']=='recall'}
    result['sources'][n] = {'pack':PACKS[n], 'delta':sha(release/'delta.json'), 'changes':found}
pins = table()
assert len(pins) == 136
for directory in [Q,V]:
    code = (directory/'project/formal/gallery_recall.gd').read_text('utf8')
    rows = code.split('const REPLAY_BACKGROUNDS := {',1)[1].split('\n}',1)[0].strip().rstrip(',')
    assert json.loads('{'+rows+'}') == pins
result['backgrounds'] = dict(Counter(k.split(':')[1] for k in pins))
index = idx(I,'index.json')
for scene_record in read(D/'presentation-ot-stage-cg-spans-v1.json')['scenes']:
    scene = scene_record['scene']
    if scene not in ['s01_14k.sob','s03_15g.sob']:
        continue
    seen = []
    library = load(I,index[scene])
    for span in scene_record['spans']:
        prior = span['prior']
        key,pc,use,legacy = pins[prior['legacy_step_id']]
        req = {'source':'OT','scene':scene,'site':pc,'use_id':use,'asset_key':f'OT:PIC.LPK/{key}.elg','role':'named_cg_or_overlay'}
        selected, = [v for v in library['selections'] if v['request']==req]
        part, = selected['rendition']['parts']
        source = prior['source_descriptor']
        assert source['geometry']['native_size']==[800,600] and source['geometry']['native_origin']==[0,0]
        assert prior['legacy_product_asset']==f'legacy_game:story_assets/bg__{key}.jpg'
        old = Path(source['files']['main']).stem
        if use == 42027:
            assert old == '9d1ed2ed5e1d31bfc01c8f4cfb9e09ac670fc00bf9f453b7d3665f1bd7dc2054'
            assert selected['evidence']['historical_2x']['preserve_native_geometry'] and part['raster_size']==[1600,1200]
            assert part['sha256']=='d93c1eaab1af914bb5b687dc23a0b469273728623d72191f5f5347617bc1b43f'
        else:
            assert part['sha256']==old and part['raster_size']==source['geometry']['raster_size']
        seen.append({'id':span['id'],'use_id':use,'site':pc,'part':part['sha256'],'prior':old})
    result['special'][scene] = seen
runs = {}
for tag,n in [('otbase01',0),('rule13base01',0),('sidebase01',0),('otfix01',4),('longot01',4),
              ('longside01',8),('denial02',8),('special02',10),('prior01',10)]:
    root = W/tag
    run = read(root/'run.json')
    job = root/'recall'
    done = read(root/'complete.json')
    assert sha(root/'run.json') == done['run'] and done['exit']==0 and run['label']==tag
    assert run['probe']==sha(root/'probe.gd') and run['pack']==PACKS[n]==run['files']['Wingless.pck']
    assert run['runner'] in (sha(Q/'run.py'),sha(Q/'extended_run.py'))
    assert run['guard']=='38af6836a85d95f4fe63be8756d1265444a0aed0d1c646bbce2a08360a2829ae'
    assert run['seed']==sha(job/'seed.json')==sha(W/'otbase01/recall/seed.json')
    assert set(done['receipt'])=={'seat.json','seed.json','game.log','result.json'}
    for file,digest in done['receipt'].items():
        assert sha(job/file)==digest
    terminal = read(job/'seat.json')['terminal']
    assert terminal['desktop_mode']=='private' and terminal['desktop_closed'] and terminal['cleanup_ok'] and terminal['returncode']==0
    r = read(job/'result.json')
    assert r['pin']==PACKS[n] and r['ok'] and not r['errors'] and r['profile']=='cleared' and not r['all_ages']
    assert r['recall']['masked'] and r['recall']['silenced']
    runs[tag] = r
    result['runs'][tag] = {'pack':n,'result':sha(job/'result.json'),'complete':sha(root/'complete.json'),'probe':run['probe']}
def case(tag,k):
    return runs[tag]['recall']['cases'][str(k)]
for k in [2,9]:
    assert not case('otbase01',k)['open']['key'] and not case('otbase01',k)['last']['key']
    assert any('cg_span_exact_prior_unproved' in row for row in case('otfix01',k)['issues'])
    control = case('prior01',k)['control']
    a,b = control['original'],control['mutated']
    assert len(a)==len(b) and sum(x!=y for x,y in zip(a,b))==1 and a[-5]!=b[-5]
    assert control['front'] and control['valid'] and control['valid_again'] and not control['incorrect'] and not control['base']
    # Calling the previous implementation via super probes only its legacy JPG.
    # prior01 does this four times on the same valid front (three subclass + one base).
    v = case('prior01',k)
    first_sha = pins[control['first']][3][:12]
    assert runs['prior01']['recall']['errors'][v['from_error']:v['to_error']]==[first_sha]*4
    old = ['542f8e26ba8b'] if k==2 else ['fd5794a01922','d5ecacfad99e','8f4d3bdd1b9f']
    v = case('special02',k)
    assert runs['special02']['recall']['errors'][v['from_error']:v['to_error']]==old
    result['controls'][k] = dict(control,legacy_jpg_probes=old)
    row = case('special02',k)
    pairs = result['special'][row['id'].split(':',2)[2]]
    assert len(pairs)==(3 if k==2 else 10) and not row['pending'] and not row['issues']
    assert row['spans']==[[event,pair['id'],''] for pair in pairs for event in ['ot_stage_cg_shot_complete','ot_stage_cg_span_complete']]
    # The state_changed observer samples after the new front has replaced the prior.
    assert len(row['prior'])==len(pairs) and all(v['live'] and v['other_ignored'] and v['front'] and v['visible'] for v in row['prior'])
actors = dict(case('special02',8)['actors'])
for line in ['line-127-stable','line-129-stable','line-131-stable']:
    assert actors[line][0][1:5]==['OT:CHR.LPK/hiy06l.elg',True,True,1.0]
assert actors['line-139-stable']==[]
assert not [v for v in load(I,index['s04_25b.sob'])['selections'] if v['request']['asset_key'].startswith('OT:CHR.LPK/')]
assert case('otbase01',3)['open']['key']=='70c1dcd94e0f'
assert case('otfix01',4)['open']['solid']==16777215
assert any(s['solid']==16777215 for s in case('longot01',13)['distinct'])
assert any(s['solid']=='ffffffff' for s in case('longside01',17)['distinct'])
for k in range(1,28):
    tag = ('special02' if k in (2,8,9) else 'longot01' if k in (3,5,6,7,11,12,13) else
           'otfix01' if k<=13 else 'longside01' if k<=26 else 'sidebase01')
    v = case(tag,k)
    assert all(runs[tag]['checks'][f'{phase}-{k}'] for phase in ['allowed','card','confirm','opened','exit','returned'])
    assert v['profile_restored'] and v.get('before')==v.get('after') and len(v['lines'])>=2
    for phase in ['open','last']:
        s = v[phase]
        assert s['visible'] and s['key'] and s['kind']=='line' and s['active'] and not s['age'] and s['text']>0
        assert s['opacity']==1 and not s['previous'] and (s['fade']=='hidden' or s['fade'].endswith('00'))
        assert not s.get('flash') or s['flash'].endswith('00')
        assert not any(c[1]=='ffffffff' and not c[3] for c in v['covers_'+phase])
    changed = [s['key'] for s in v['distinct'] if s['key'] and s['key']!='solid-or-other' and s['key']!=v['open']['key']]
    if k!=27: assert changed, k
    expected = {8:1,12:10}.get(k,0)
    assert len(v['issues'])==expected and all(x[1:]==['visual_unavailable','explicit_product_fallback'] for x in v['issues'])
    result['cases'][k] = {'run':tag,'id':v['id'],'lines':len(v['lines']),'start':v['open']['key'],
        'change':changed[0] if changed else None,'last':v['last']['key'],'legacy_actor_warnings':len(v['issues'])}
for tag in ['denial02','special02']:
    r = runs[tag]
    assert all(r['checks'][k] for k in ['switch-to-personal','locked-card','locked-no-replay','all-ages-denied','normal-new-game','normal-home'])
    assert r['ordinary']['calls']>0 and r['ordinary']['leaked']==0 and r['ordinary']['scene']=='OT:s01_01a.sob' and r['ordinary']['age']
    result['controls'][tag]=r['ordinary']
negative = runs['denial02']['negatives']
assert all(negative['legacy'][f] for f in ['no_ticket','wrong_asset','wrong_epoch'])
assert all(negative['prefix'][f] for f in ['wrong_source','wrong_ticket','wrong_visit'])
assert read(W/'denial01/recall/result.json')['errors']==['normal-new-game']
result['controls']['denial01_failed']=sha(W/'denial01/recall/result.json')
result['controls']['rejection']=negative
result['controls']['scope']='Private seeded cleared mode only. No production or original saves. Neutral images, muted audio, no frame export.'
result['controls']['verifier']=sha(Path(__file__))
print(json.dumps(result,ensure_ascii=False,indent=2))
