"""Recheck fixed inputs, cue order and QA metadata. No pictures, audio, saves or manuscript."""
from pathlib import Path
import sys,json,hashlib,re,runpy,contextlib,io,collections
sys.dont_write_bytecode=True
A=Path(__file__).resolve().parent
if A.name.startswith('slot') and (A.parent/'slot03.json').is_file():A=A.parent
ROOT=next(p for p in A.parents if (p/'Galgame.md').is_file())
F=ROOT/'成品/我们没有翅膀 重制版/formal_data'
U=ROOT/'临时/Wingless-Jump211-20261220'
V=sys.argv[1]
def j(p):return json.loads(p.read_bytes())
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def readqa(tag):
    f=next((U/'qa'/tag).glob('*/result.json'))
    d=j(f)
    assert d['ok'] and not d.get('errors'),tag
    report['qa'][tag]=dict(file=f.relative_to(U).as_posix(),sha256=h(f),base=d['pin'])
    return d
def scene(prefix,name):
    p=F/f'presentation-ot-{prefix}-v1.json'
    report['data'][p.name]=h(p)
    top=j(p)
    return next(x for x in top.get('scenes',top.get('rows',[])) if x['scene']==name)
def flat(group):return [r for slot in group['before'] for r in slot['actions']]
def pc(r):return r['origin']['site']['offset']
n0,n,n2='s01_14j1.sob','s01_14k.sob','s01_14l.sob'
report={'version':V,'manifest':h(A/(V+'.json')),'qa':{},'data':{}}
b=io.StringIO()
with contextlib.redirect_stdout(b):
    runpy.run_path(str(A/V/'build.py'),run_name='__main__')
assert json.loads(b.getvalue())==j(A/(V+'.json'))
proj=A/V/'project/formal'
assert set(p.name for p in proj.glob('*'))=={'session.gd','session_cues.gd','session_cue_catalog.gd','presentation.gd','presentation_optional_inputs.gd'}
sc=(proj/'session_cues.gd').read_text(encoding='utf8')
assert 'a.command not in ["ot.stage_cg_shot","ot.stage_cg_wait"]' in sc and 'active_inputs[spans] = writes' in sc
assert 'active_inputs.remove_at(spans)' not in sc and 'cues.sort_custom(_compare_cues)' in sc
alt=scene('inherited-owner-upgrades',n0)['alternate_overlay']
shots=scene('stage-cg-span-cues',n0)
assert h(F/'presentation-ot-stage-cg-span-cues-v1.json') in sc
prog=scene('inherited-owner-program',n0)
rows={q['id']:q for q in prog['actions']}
authored=flat(shots)
assert len(authored)==9 and len(shots['span_suppress'])==3 and not shots['suppress']
kept=[x for x in authored if x['command'] not in ['ot.stage_cg_shot','ot.stage_cg_wait']]
assert len(kept)==3 and all(x['command']=='ot.cg_flag_write' for x in kept)
basewrites=flat(scene('cg-state-only',n0))+kept
ui=flat(scene('ui-cues',n0))
check=[]
for i,(a,b,c) in enumerate([(21940,21964,21992),(22884,22908,22936),(24564,24588,24616),(27072,27096,27124)]):
    anchor=f'g08:ot_s01_14j1:stage[{36+i}]'
    slot=next(slot for slot in alt['before'] if slot['anchor']==anchor)
    shot,wait=slot['actions']
    assert (pc(shot),pc(wait))==(a,c) and wait['approx_chain']==[shot['id']]
    for cue in [shot,wait]:
        r=rows[cue['id']]
        assert r['origin_site']==cue['origin']['site'] and r['args']==cue['args'] and r['wait']==cue['wait']
    assert [r['span_id'] for r in alt['approx_suppress'] if r['id']==anchor]==[wait['id']]
    w=[r for r in basewrites if pc(r)==b]
    assert len(w)==1 and w[0]['args']=={'flag':35+i,'value':1}
    if i:
        assert next(slot['anchor'] for slot in shots['before'] if w[0] in slot['actions'])==anchor
    else:
        assert set(r['id'] for r in alt['approx_reanchor'] if r['to_anchor']==anchor)=={w[0]['id'],next(q['id'] for q in ui if pc(q)==21876)}
    check.append({'anchor':anchor,'ordered_sites':list(map(pc,sorted([shot,w[0],wait],key=pc))),'flag':35+i})
report['stage210']=check
report['data']['age-rating-r01.json']=h(F/'age-rating-r01.json')
age=j(F/'age-rating-r01.json')['scenes']
assert 'OT:'+n0 not in age
interval=age['OT:'+n]['ranges'][0]
assert interval['start']=='g08:ot_s01_14k:bg[0]' and interval['resume'].endswith('33668:jump:OT:'+n2)
p211=scene('whole-owner-program',n)
assert report['data']['presentation-ot-whole-owner-program-v1.json']=='46446dcb3add4eac0a5a00cdb7ad846af6a513ba6b79bb58e494cb373cd341d3'
assert len(p211['actions'])==28
assert all('ot-approx:'+n+':'+str(x) in interval['steps'] for x in [724,788,840,5044,5096,7644,7696,13844,13896])
gate=scene('source-visual-program',n2)['actions'][:2]
assert [r['origin_site']['offset'] for r in gate]==[576,616]
assert all(r['args']['source_gates']==[{'flag':905,'equals':0},{'flag':864,'not_equals':0}] for r in gate)
assert all(r['origin_site']['callee'] in [106396,105816] for r in gate)
scope=U/'coverage/scope-r02.json'
s=j(scope)
eligible=[x for x in s['views'] if x['passes_tail'] and x['owner']=='whole' and x['independent']]
assert len(eligible)==19 and len(set((x['source'],x['target']) for x in eligible))==16
report['edge_scan']={'sha256':h(scope),'views':len(s['views']),'independent':len(eligible),'unique_edges':16,'inherited_policy':'unchanged'}
report['edge_variants']=[{k:x[k] for k in ('source','target','predecessor_view','phase_ms','rating_entry','needs_actual_disabled_tail')}for x in eligible]
assert 'slot != Stage.FADE_SLOT' in (proj/'presentation.gd').read_text(encoding='utf8')
assert 'selected_plan == _cues.whole_plan' in (proj/'session.gd').read_text(encoding='utf8')
report['protected_overlap_block']='protected_age_reference(ref).is_empty()' in (proj/'session.gd').read_text(encoding='utf8')
quick=readqa('origin02')
slow=readqa('origin01')
direct=readqa('direct02')
assert quick['records']['settled']['solid']==0 and not quick['records']['opening']['whole_live']
assert 'fade' in quick['records']['before']['tweens']
for d in [slow,direct]:
    assert d['records']['settled']['whole_live'] and d['records']['settled']['bg_file']=='9c6fefa2a378'
for d in [quick,slow,direct]:
    assert not any(d['records']['opening'][key] for key in ['player_age','session_age','age_locked'])
age_run=readqa('age02')
assert age_run['records']['edge']['kind']=='age_intermission' and age_run['records']['edge']['session_age']
assert age_run['records']['resumed']['loc'][1]==n2
flow=readqa('jump02')
delta=[r for r in flow['writes'] if 'flag' in r]
assert [r['flag'] for r in delta]==[35,36,37,38]
assert [r['story'] for r in delta]==[[1]*i+[0]*(4-i) for i in range(1,5)]
report['progress']=[{k:r[k] for k in ('story','profile','flag')}for r in delta]
live=[x for x in flow['receipts'] if x['scene']=='OT:'+n and x['cmd']=='ot.stage_approx']
assert {x['step'] for x in live}=={x['id'] for x in p211['actions']} and len(live)==28
assert all(x['reply']['status']=='ot_stage_approx_complete' for x in live)
report['stage211']={r['step'].rsplit(':',1)[-1]:[r['snap']['bg_file'],r['snap']['solid']]for r in live}
assert flow['records']['opening']['bg_file']==flow['records']['initial_bookmark_restored']['bg_file']=='9c6fefa2a378'
assert flow['records']['middle']['bg_file']==flow['records']['middle_bookmark_restored']['bg_file']=='3f16c5b5689f'
assert flow['records']['later']['loc']==['OT',n2,'line-18']
if V.startswith("slot"):
    assert report['protected_overlap_block']
    old=readqa('oldbook01')
    assert old['records']['initial_bookmark_restored']['solid']==0
    recovered=readqa('oldbook04')
    assert all(recovered['reject'][k] for k in ['other_scene','active','replay','empty'])
    assert recovered['fixture']['denied'] and recovered['fixture']['restored_gate']
    assert recovered['initial_bookmark']['prior']['spare']=='73319793d750'
    for name,digest in [('initial_bookmark_restored','9c6fefa2a378'),('line-104','b27753ff7334'),('line-161','3f16c5b5689f'),('line-296','e30275d51021'),('line-374','9bfe056ef1cf')]:
        row=recovered['records'][name]
        assert row['bg_file']==digest and row['bg_tex'] and not row['whole_live']
        if name in ['line-104','line-161','line-296']:
            assert recovered['records']['saved_'+name.split('-')[1]+'_restored']['bg_file']==digest
    assert [r['reply']['status'] for r in recovered['receipts'] if r['step'].startswith('ot-span:s01_14k.sob:')]==['ot_stage_cg_shot_complete','ot_stage_cg_span_complete']*3
    s=(proj/'presentation.gd').read_text(encoding='utf8')
    frames=json.loads(re.search(r'var frames: Dictionary = (\{[^\n]+\})',s[s.index('func _jump_saved_view'):])[1])
    assert len(frames)==175 and set(frames.values())=={788,5044,7644,13844}
    assert set(frames).issubset(interval['steps'])
    report['old_projection']={'ranges':dict(collections.Counter(frames.values())),'rejections':recovered['reject']}
    personal=readqa('personal02')
    assert personal['checks']['deny'] and personal['checks']['intermission'] and personal['checks']['separate']
    assert personal['records']['edge']['kind']=='age_intermission' and personal['records']['edge']['session_age']
    assert personal['records']['resumed']['loc']==['OT',n2,'line-8']
    target=[[1]*i+[0]*(4-i) for i in range(5)]
    for visit in [1,2]:
        states=[r for r in personal['states'] if r['pass']==visit]
        assert [r.get('story')for r in states]==target
        assert [r.get('profile')for r in states]==(target if visit==1 else [[1,1,1,1]]*5)
        assert [r['id'].split(':')[-1] for r in states if 'id'in r]==['21964','22908','24588','27096']
    report['story_flags']={'first':target,'second':[[1,1,1,1]]*5}
    # A real inherited owner requires a separate witnessed ledger. The
    # front and spare screenshots cannot stand in for that history.
    report['inherited']=[]
    for name in ['s01_04b1.sob','s01_04i.sob','s04_08c.sob']:
        t=scene('inherited-owner-tail-seals',name)
        mode=t['required_predecessor_mode']
        prev=t['previous_scene']
        program={'default':'source-visual-program','alternate_independent':'whole-owner-program','alternate_inherited':'inherited-owner-program'}[mode]
        lookup={r['id']:r for r in scene(program,prev)['actions']}
        tail=[lookup[i]for i in t['required_actual_complete_ids']]
        assert [r['origin_site']['callee']for r in tail]==[109848,105816,106396,105816,105064]
        assert tail[0]['operations'][0]['args']['spec']['raw_stack'][3]==300 and tail[2]['operations'][0]['args']['spec']['raw_stack']==[1200]
        matched=[r for r in j(scope)['views'] if r['source']==prev and r['target']==name and r['passes_tail']]
        assert matched and all(r['phase_ms']==[600,600]and not r['independent']for r in matched)
        report['inherited'].append({'target':name,'previous':prev,'mode':mode,'tail':t['required_actual_complete_ids'],'missing':matched[0]['missing_prefixes']})
if V=='slot03':
    oldfast=readqa('oldfast01')
    quickread=readqa('oldfast02')
    assert oldfast['pin']==j(A/'slot03.json')['base']
    assert oldfast['records']['initial_bookmark_restored']['solid']==0
    assert quickread['fixture']['denied'] and quickread['fixture']['restored_gate']
    immediate=quickread['initial_bookmark']['immediate']
    assert immediate['fade']==quickread['snap']['fade'] and immediate['tweens']==['fade']
    assert immediate['bg_file']=='9c6fefa2a378' and immediate['bg_tex'] and not immediate['whole_live']
    assert set(quickread['reject'])=={'active','empty','other_scene','replay','bad_alpha','short'} and all(quickread['reject'].values())
    for qa in [oldfast,quickread]:
        meta=qa['snap']
        assert meta['valid'] and len(meta['phases'])==1 and meta['phases'][0]['alpha']==0
        assert 0<meta['fade']<1 and abs(meta['fade']-meta['phases'][0]['duration']/1.2)<0.0001
    for point in ['initial_bookmark_restored','line-104','line-161','line-296','line-374','saved_104_restored','saved_161_restored','saved_296_restored']:
        assert quickread['records'][point]['bg_file']==recovered['records'][point]['bg_file']
    assert quickread['records']['saved_374_restored']['bg_file']=='9bfe056ef1cf'
    report['old_quick']={'before':oldfast['snap'],'after':quickread['snap'],'alpha_on_restore':immediate['fade'],'reject':quickread['reject']}
    # The candidate used by the probe must carry these exact bytes.
    from pck40 import parse
    pck=U/'release/preview06/Wingless.pck'
    assert h(pck)==quickread['pin']
    actual=parse(pck.read_bytes())
    for path,row in j(A/'slot03.json')['files'].items():
        assert hashlib.sha256(actual[path]).hexdigest()==row['after']
    report['measured_package']=h(pck)
report['verified']=True
print(json.dumps(report,indent=2))
