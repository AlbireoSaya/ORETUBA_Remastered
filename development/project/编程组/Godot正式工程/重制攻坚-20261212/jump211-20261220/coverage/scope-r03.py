"""J3. Metadata-only cross-entry census. Python 3.14+, no image, audio, manuscript or player-profile I/O."""
from pathlib import Path
import sys,json,struct,hashlib,collections,re
ROOT=next(p for p in Path(__file__).resolve().parents if (p/'Galgame.md').is_file())
C=ROOT/'工程/我们没有翅膀——格雷塔迦露德与柳木原/编程组/Godot正式工程/重制攻坚-20261212/stage210-20261220'
T=ROOT/'临时/Wingless-Stage210-20261220'
J=C.parent/'jump211-20261220';U=ROOT/'临时/Wingless-Jump211-20261220';R=U/'coverage';OUT=J/'coverage'
PRE=T/'release'
G=ROOT/'成品/我们没有翅膀 重制版'
read=lambda p:json.loads(p.read_bytes())
rh=lambda b:hashlib.sha256(b).hexdigest()
sha=lambda p:rh(p.read_bytes())

def pack(file):
 b=file.read_bytes()
 assert b[:4]==b'GDPC' and struct.unpack_from('<5IQ',b,4)==(4,4,7,2,2,112)
 i=struct.unpack_from('<Q',b,32)[0]
 n=struct.unpack_from('<I',b,i)[0];pos=i+4;index={};con=112
 for k in range(n):
  s=struct.unpack_from('<I',b,pos)[0];pos+=4
  key=b[pos:pos+s].rstrip(b'\x00').decode();pos+=s
  off,size,md,flags=struct.unpack_from('<QQ16sI',b,pos);pos+=36
  assert 0<s<4096 and s%4==0 and off+112==con and not flags and key not in index and not key.startswith('/') and '..' not in key.split('/')
  end=con+size;payload=b[con:end]
  assert hashlib.md5(payload).digest()==md
  index[key]=payload;con=((end+15)//16)*16
  assert b[end:con]==bytes(con-end)
 assert con==i and pos==len(b) and sorted(index)==list(index)
 return index

fd=G/'formal_data';flow=fd/'流程图';now=pack(PRE/'stage01/Wingless.pck')
def src(s):return now['formal/'+s+'.gd'].decode()
chap=read(flow/'chapter-directory-r01.json')
execdir=fd/'执行稿/r07';man=read(execdir/'manifest.json');mm={s['source']+':'+s['scene']:s for s in man['scenes']};meta=read(fd/'age-rating-r01.json')
def steps(name):return read(execdir/mm[name]['file'])['steps']
def ot(tag):return read(fd/f'presentation-ot-{tag}-v1.json')
def shot(name):return {r['scene']:r for r in ot(name)['scenes']}
def only(r,names):return {k:r.get(k)for k in names}
media={r['source']+':'+r['scene']:r for r in read(fd/'presentation-media-index-visual-v2.json')['scenes']}
idx={o['sha256']:o for o in read(fd/'image-library/index.json')['objects']}; COV={};dflt={};TYPE={}
for leaf in ('visual-chapter01-v2','ot-stage-v1','ot-stage-entry-cues-v1','ot-stage-span-cues-v1','ot-stage-cg-span-cues-v1','ot-approx-cues-v1'):
 for scene in read(fd/('presentation-'+leaf+'.json'))['scenes']:
  for field in ('suppress','approx_suppress','span_suppress'):
   for z in scene.get(field,[]):
    key=z if type(z)==str else z['id'];COV[key]=leaf;TYPE[key]=field
  for z in scene.get('before',[]):dflt.setdefault((scene['scene'],z['anchor']),[]).extend(z.get('actions',[]))
owners={z['scene']:(tag,z)for tag in ('whole','inherited','opening')for z in ot(tag+'-owner-upgrades')['rows']}
def calls(key):
 return {r['reference']['step_id']:r for r in read(fd/media[key]['file']) if r.get('kind')=='image' and r.get('reason')=='explicit_product_fallback'} if key in media else {}
def inspect_call(row):
 path=row.get('files',{}).get('main','');sha=Path(path).stem
 return ('local' if path and (fd/path.removeprefix('res://')).is_file() else 'index' if sha in idx and (fd/'image-library'/idx[sha]['path']).is_file()else 'absent' if path else 'noref')+':'+sha[:5]

def edges():
 for key,row in mm.items():
  doc=read(execdir/row['file'])
  for ix,s in enumerate(doc['steps']):
   if s['kind']not in ('jump','dispatch','return'):continue
   for target in [s['target']]if s.get('kind')=='jump'else s.get('candidates',[]):
    if not isinstance(target,dict) or not target.get('source'):continue
    name=target['source']+':'+target['scene']
    yield (key,name,s['kind'],s.get('id'),target.get('step'),doc['steps'][:ix])
def altretires(o):
 return {z['id'] for z in o.get('alternate_overlay',{}).get('approx_suppress',[])}|{z if type(z)==str else z['id']for z in o.get('alternate_overlay',{}).get('suppress',[])}

from collections import Counter,defaultdict
pins=read(R/'handoffs-r01.json')
aliases={r['old_uri']for r in read(fd/'image-library/restore-aliases.json')['aliases']}
source=src('session_cues')
raw=re.search('(?m)^const FILES := .+$',source)[0]
files=re.findall(r'"(presentation-[^"]+\.json)"',raw)+['presentation-ot-source-dialogue-v1.json']
files=[k for k in files if 'ota-'not in k]
codes={};patches=defaultdict(list);NAMES=set(owners)|{p['previous'][3:]for p in pins}
for f in files:
 path=fd/f
 if not path.is_file():continue
 codes[f]=sha(path)
 for rec in read(path)['scenes']:
  if rec['source']=='OT'and rec['scene']in NAMES:patches[rec['scene']].append((f,rec))
# Only the structural IDs and anchors of additional cues are used.
supp=fd/'manuscript-r01/supplement.json';codes['manuscript-r01/supplement.json']=sha(supp)
for name,row in read(supp)['scenes'].items():
 if name in NAMES:patches[name].append(('supplement',row))
def siteorder(action):
 site=action.get('origin',{}).get('site',{})
 return (site.get('offset',site.get('start',-1)),site.get('order',0))
reanchors={}
def cues(scene,variant):
 pin=owners[scene][1] if variant else {}
 retire=set(pin.get('retire_cue_ids',[]))
 def movekey(leaf,z): return leaf,z['id'],z['from_anchor'],z['to_anchor']
 stale={movekey(w['leaf'],w) for w in pin.get('retire_reanchors',[])}
 anchors=defaultdict(list);moves=[];removed=set();moved=set()
 # ot_whole_owner_plan.gd 94-149 filters old inputs before appending the new overlay.
 views=[(leaf,p,True)for leaf,p in patches[scene]]
 if variant:views.append(('presentation-ot-approx-cues-v1.json',pin['alternate_overlay'],False))
 for leaf,p,old in views:
  for z in p.get('approx_reanchor',[]):
   key=movekey(leaf,z)
   if old and key in stale:moved.add(key)
   else:moves.append(key)
  for group in p.get('before',[]):
   for action in group.get('actions',[]):
    if old and action['id'] in retire:removed.add(action['id'])
    else:anchors[group['anchor']].append(action)
 assert removed==retire and moved==stale,(scene,len(removed),len(retire),len(moved),len(stale))
 relocated=set()
 for leaf,ids,base,target in moves:
  match=[x for x in anchors[base] if x['id']==ids]
  assert len(match)==1 and ids not in relocated,(scene,ids,base,target)
  relocated.add(ids)
  anchors[base].remove(match[0]);anchors[target].append(match[0])
 if variant:
  reanchors[scene]=dict(retired=len(stale),new=pin['alternate_overlay'].get('approx_reanchor',[]),applied=moves,retired_reused=len({a['id'] for g in pin['alternate_overlay']['before']for a in g['actions']}&retire))
 for group in anchors.values():group.sort(key=siteorder)
 return anchors
tail_seals=ot('inherited-owner-tail-seals')['rows']
def tailcase(r,variant):
 a=r['previous'][3:];b=r['target'][3:];cmds=steps(r['previous']);by=cues(a,variant)
 fade=cmds[-3];line=cmds[-2];exit=cmds[-1]
 skip=r['alternate_suppress'] if variant else bool(r['default_suppress'])
 insert=[*by[line['id']],*by[exit['id']]]
 guided=all(t['kind']=='action'for t in insert)
 phases=fade.get('args',{}).get('phase_ms',[])
 shape=fade.get('command')=='stage.fade'and fade.get('wait')=='none'and fade['args'].get('mode')=='black_pulse'and fade['args'].get('direction')=='out'and len(phases)==2 and min(phases)>0 and sum(phases)==fade['args']['duration_ms'] and line['kind']=='line'and exit['kind']==r['exit']and exit['id']==r['exit_id']
 resolved=shape and guided and not skip
 independent=owners[b][1]['initial_source_route'].get('independent_target_clear_group1',False)
 t=dict(source=a,target=b,owner=r['owner'],predecessor_view=owners[a][0]if variant else 'default',variant=variant,tail_shape=shape,late_slots=len(insert),inserted_kinds=dict(Counter(x['kind']for x in insert)),tail_action_only=guided,suppressed=skip,passes_tail=resolved,independent=independent,eligible=resolved and r['owner']=='whole' and independent,needs_actual_disabled_tail=r['disabled_prelude_actual_tail'])
 if r['owner']=='inherited'and resolved:
  z=next(p for p in tail_seals if p['scene']==b and p['previous_scene']==a)
  expected=z['required_predecessor_mode'];mode={'normal':'default','inherited':'alternate_inherited','whole':'alternate_independent'}.get(r['previous_owner'],'opening')if variant else'default'
  ids=z['required_actual_complete_ids'];off=[q['id']for q in by[exit['id']]if q.get('command')=='ot.stage_approx'and q['origin']['site'].get('callee')not in (29824,30496,32968,33216)]
  t['receipt']={'required':expected,'view':mode,'actual_order_possible':ids==off and mode==expected,'required_ids':ids,'after_line':off,'required_skips':z['allowed_guard_skip_ids']}
 # A receipt is a necessary condition only. No runtime acceptance is inferred.
 t.update(fade_id=r['fade_id'],phase_ms=r['phase_ms'],line=r['after_fade'],exit_id=r['exit_id'],default_type=TYPE.get(r['fade_id']),residual=r['alternate_residual'],rating_entry=r['rating_entry'],rating_direct=r['rating_direct'],missing_prefixes=r['missing_head'],line_ids=[x['id']for x in by[line['id']]],exit_ids=[x['id']for x in by[exit['id']]],action_ids=[x['id']for x in insert])
 return t
rows=[tailcase(r,v)for r in pins for v in ([False,True]if r['previous_owner']!='normal'else [False])]

def nonui(action):
 return action.get('command')=='ot.stage_approx'and action['origin']['site'].get('callee')not in (29824,30496,32968,33216)
def for_scene(scene):
 key='OT:'+scene;z=steps(key);records=calls(key);anch=cues(scene,False);events=[]
 for ix,k in enumerate(z):
  sid=k['id'];step=anch[sid]
  for q in step:
   cmd=q.get('command','')
   if nonui(q):events.append(('origin',q['id'],sid))
   if cmd in ['ot.stage_span','ot.stage_cg_shot']:events.append(('span',q.get('args',{}).get('span_id',q['id']),sid))
  cmd=k.get('command','')
  if cmd.startswith(('stage.','background.','transition.')):
   if sid in COV:continue
   asset=records.get(sid,{});path=asset.get('files',{}).get('main','')
   dead=cmd in ['stage.background','stage.sprite_show','background.draw','background.prepare','stage.layer_show','stage.cutin']and path and path not in aliases and inspect_call(asset).startswith('absent:')
   events.append(('missing'if dead else'legacy',sid,cmd))
 return events
spans=[]
for group in ('stage-spans','stage-cg-spans'):
 for entry in ot(group)['scenes']:
  name=entry['scene'];kind,pin=owners[name];ev=for_scene(name)
  for row in entry['spans']:
   ptr=next((i for i,z in enumerate(ev)if z[0]=='span'and z[1]==row['id']),None)
   assert ptr!=None,row['id']
   keep=next((i for i in range(ptr-1,-1,-1)if ev[i][0]in ['legacy','origin']),-1)
   since=ev[keep:ptr]if keep>=0 else ev[:ptr];led=ev[keep] if keep>=0 else ('unseen',None,None)
   gaps=[s[1]for s in since if s[0]=='missing'];other=[s[1]for s in since if s[0]=='span']
   prior=row.get('prior',{}).get('legacy_step_id')
   changes=[(v['id'],v['span_id'])for v in pin['alternate_overlay']['approx_suppress']if v['id']in gaps or v['id']in row['fallback_ids']]
   refs=calls('OT:'+name)
   spans.append(dict(scene=name,shot=row['shot']['origin_site']['offset'],wait=row['wait']['origin_site']['offset'],alternate_supersedes=changes,missing_files={i:Path(refs[i]['files']['main']).stem[:12] for i in gaps},span=row['id'],group=group,owner=kind,required_prior=prior,fallback=row['fallback_ids'],last=led,intervening_missing=gaps,intervening_spans=other))

def frozen(path,obj):
 raw=(json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
 if '--freeze' in sys.argv and not path.exists():path.open('xb').write(raw)
 assert path.read_bytes()==raw,path
 return rh(raw)

assert sha(PRE/'stage01/Wingless.pck')=='0f5996d164ab80943573959dece47dbe8762ad03c327dfc7ee7d73c300ec09eb'
assert sha(OUT/'summary-r01.json')=='25cf9016f0eeba0f109b6b1fc337f9c4ff35c6be548b2fb0b167b5bcbd3d8aab'
assert len(rows)==44 and len(spans)==49
suppress=Counter()
for name in mm:
 if not name.startswith('OT:'):continue
 for s in steps(name):
  if s.get('command')=='stage.fade'and s.get('wait')=='none' and s['args'].get('mode')=='black_pulse':suppress[TYPE.get(s['id'],'none')]+=1
chapters=read(R/'chapters-r01.json')
sus=[s for s in spans if s['last'][0]=='origin'and s['intervening_missing']]
assert len(sus)==23 and all(set(s['intervening_missing']+s['fallback'])=={q[0]for q in s['alternate_supersedes']}for s in sus)
summary=dict(suppress_types=dict(suppress),default_suppress=dict(Counter(r['default_type']for r in rows if not r['variant']and r['suppressed'])),combinations=len(rows),unique_edges=len(pins),pulse_edges=len({(r['source'],r['target'])for r in rows if r['passes_tail']}),independent_edges=len({(r['source'],r['target'])for r in rows if r['eligible']}),pass_by_kind=dict(Counter(r['owner']for r in rows if r['passes_tail'])),receipt_shape_matches=sum(r.get('receipt',{}).get('actual_order_possible',False)for r in rows),span_total=len(spans),previous=dict(Counter(r['last'][0] for r in spans)),origin_gaps=dict(Counter(r['group']for r in sus)),origin_gap_scenes=dict(Counter(r['scene'] for r in sus)),owner_direct_no_marker=[k for k in sorted(owners) if not chapters['OT:'+k]['direct']['whole_marker']])
print(summary)
obj={'reanchors':reanchors,'counts':summary,'bindings':codes,'pin':sha(R/'handoffs-r01.json'),'chapters':sha(R/'chapters-r01.json'),'views':rows,'default_spans':spans}
old=read(R/'scope-r02.json')
assert old['counts']==obj['counts'] and json.loads(json.dumps(spans))==old['default_spans']
delta=[(a['source'],b['late_slots'],a['late_slots']) for a,b in zip(rows,old['views']) if sorted(a['action_ids'])!=sorted(b['action_ids'])]
assert delta==[('s01_04g.sob',5,10),('s01_14j1.sob',6,11),('s04_26b.sob',5,10)]
assert all(r['tail_action_only']for r in rows if r['passes_tail'])
obj['old_set_changes']=delta
print(frozen(R/'scope-r03.json',obj))