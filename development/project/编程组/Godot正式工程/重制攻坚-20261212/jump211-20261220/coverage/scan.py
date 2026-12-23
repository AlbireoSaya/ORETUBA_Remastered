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
import compression.zstd as zs
class Variant:
 def __init__(self,b):self.b=b;self.i=0
 def consume(self,n):
  p=self.b[self.i:self.i+n];self.i+=n;assert len(p)==n;return p
 def u(self):return int.from_bytes(self.consume(4),'little')
 def block(self):
  n=self.u();assert n<len(self.b);return self.consume((n+3)//4*4)[:n]
 def read(self):
  head=self.u();typ=head&255;big=(head>>16)&1
  if typ==0:return None
  if typ==1:return bool(self.u())
  if typ==2:return int.from_bytes(self.consume(4<<big),'little',signed=True)
  if typ==3:return struct.unpack('<d'if big else '<f',self.consume(4<<big))[0]
  if typ in (4,21):return self.block().decode('utf-8')
  if typ in (5,6,7,8,9,10,12,13,20):return self.consume(({5:2,6:2,7:4,8:4,9:3,10:3,12:4,13:4,20:4}[typ])*(4<<big))
  if typ in (27,28):
   for x in ([head>>16&3,head>>18&3]if typ==27 else [head>>16&3]):
    if x==1:self.u()
    if x in (2,3):self.block()
   n=self.u()&0x7fffffff
   if typ==27:return {self.read():self.read()for j in range(n)}
   return [self.read()for j in range(n)]
  if typ==29:return self.block()
  if typ==34:return [self.block().decode()for j in range(self.u())]
  if typ in (30,31,32,33,35,36,37,38):return self.consume(self.u()*{30:4,31:8,32:4,33:8,35:8,36:12,37:16,38:16}[typ])
  raise ValueError((self.i,len(self.b),head))
bankfile=fd/'chapter-entry/chapter-entry-r01.bin'
vb=Variant(bankfile.read_bytes());assert vb.u()==len(vb.b)-4
bank=vb.read()['entries'];assert vb.i==len(vb.b)
def decode(key):
 row=bank[key];b=zs.decompress(row['data']);assert len(b)==row['size'];vb=Variant(b);r=vb.read();assert vb.i==len(b);return r
atlas=read(flow/'route-atlas-r01.json');ranges=atlas['main_reachability'];chapters=ranges['chapters'];states=ranges['states'];books=collections.defaultdict(list);maps=collections.defaultdict(list)
for view in atlas['views']:
 for sec in view['sections']:
  for row in sec['nodes']:books[row['node_id']].append((view['id'],sec['id'],row['number']))
  for e in sec['edges']:maps[(str(e.get('from')),str(e.get('to')))].append((view['id'],sec['id']))
state_edges=collections.defaultdict(list);reach=set();q=list(ranges['roots'])
while q:
 i=q.pop()
 if i in reach:continue
 reach.add(i);a,mask,row=states[i]
 for j,menu,idx in row:
  state_edges[chapters[a],chapters[states[j][0]]].append((i,j,menu,idx));q.append(j)
media={r['source']+':'+r['scene']:r for r in read(fd/'presentation-media-index-visual-v2.json')['scenes']}
idx={o['sha256']:o for o in read(fd/'image-library/index.json')['objects']}; COV={};dflt={}
for leaf in ('visual-chapter01-v2','ot-stage-v1','ot-stage-entry-cues-v1','ot-stage-span-cues-v1','ot-stage-cg-span-cues-v1','ot-approx-cues-v1'):
 for scene in read(fd/('presentation-'+leaf+'.json'))['scenes']:
  for field in ('suppress','approx_suppress','span_suppress'):
   for z in scene.get(field,[]):COV[z if type(z)==str else z['id']]=leaf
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
def short_handoff(a,b,kind,c,k,x):
 if not(b.startswith('OT:')and b[3:]in owners):return {}
 typ,o=owners[b[3:]];pa,pp=owners.get(a[3:],('normal',{}))
 pulse=next((n for n in range(len(x)-1,-1,-1)if x[n].get('command')=='stage.fade'),None)
 f=x[pulse] if pulse!=None else {}
 args=f.get('args',{});anchor=f.get('id')
 prior=[q['id']for q in x[pulse+1:]]if anchor else []
 return dict(previous=a,target=b,exit=kind,exit_id=c,target_step=k,owner=typ,previous_owner=pa,
     wait=f.get('wait'),mode=args.get('mode'),fade_id=anchor,phase_ms=args.get('phase_ms'),duration_ms=args.get('duration_ms'),
     after_fade=prior,default_suppress=COV.get(anchor),alternate_suppress=(anchor in altretires(pp))if pp else None,
     alternate_residual=(anchor in pp.get('alternate_legacy_residual_ids',[]))if pp else None,
     disabled_prelude_actual_tail='disabled_prelude_actual_tail'in o['initial_source_route'],entry_match=k==o['entry_step'])

def frozen(path,obj):
 raw=(json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
 if '--freeze' in sys.argv and not path.exists():path.open('xb').write(raw)
 assert path.read_bytes()==raw,path
 return rh(raw)
def tally(items):return dict(collections.Counter(items))
def rated(key,item):
 policy=meta['scenes'].get(key,{})
 intervals=policy.get('ranges',[])
 return bool(policy.get('full') and not intervals or any(item==r['start']or item in r.get('steps',[])for r in intervals))
def keyname(k):return k.split(':',1)[0]
def background_tag(asset):
 if not isinstance(asset,dict)or not asset:return 'empty'
 if 'solid_color'in asset:return 'script_solid'
 if asset.get('files',{}).get('main'):return 'file_ref'
 return 'other'
def inspect_entry(key):
 basic=chap['chapters'][key];raw=bank.get(key)
 result={'slots':books.get(key,[]),'entry':basic['entry_step'],'rating_scene':key in meta['scenes'],'rating_entry':rated(key,basic['entry_step']),'bank_position':raw and raw['position'],'bank_step':raw and raw['step'],'rating_bank':rated(key,raw['step'])if raw else None,'layout_role':'card'if key in books else 'internal'}
 if not raw:return result
 data=decode(key)
 stage=data.get('presentation',{}).get('stage',data.get('stage',{}));rt=data.get('runtime',{})
 if key.startswith('OT:'):
  bg=stage.get('background',{}).get('asset',{});main=bg.get('files',{}).get('main','')
  result['direct']={'normal_marker':'normal_source_history_v1'in rt,'lighting_marker':'lighting_state_v1'in rt,'whole_marker':'whole_upgrade_visit_v1'in rt,'whole_live_saved':rt.get('whole_upgrade_live',False),'host_saved':'ot_approx_stage'in stage,'background_kind':background_tag(bg),'black_alpha':stage.get('black_alpha'),'asset_id':Path(main).stem[:12]if main else None,'reference_location':inspect_call(bg).split(':')[0]if main else None}
 return result
pin='0f5996d164ab80943573959dece47dbe8762ad03c327dfc7ee7d73c300ec09eb'
assert sha(PRE/'stage01/Wingless.pck')==pin and sha(bankfile)in src('chapter_entry/bookmark_bank')
assert len(reach)==len(states)==3302 and len(state_edges)==498 and set(state_edges)<=set(maps)
assert len(chap['chapters'])==699 and len(books)==689 and set(bank)<=set(books)and len(bank)==680
assert all(k in books for pair in maps for k in pair)
r07=collections.defaultdict(list);endings={};tagged=[]
for a,b,kind,c,k,x in edges():
 handoff=short_handoff(a,b,kind,c,k,x)
 if handoff:tagged.append(handoff)
 r07[a,b].append({'kind':kind,'id':c,'target_step':k})
assert tagged==read(OUT/'owner-edges-r01.json')
assert len(tagged)==36 and len(owners)==34 and all((z['previous'],z['target'])in state_edges and z['entry_match'] for z in tagged)
assert {(a,b)for a,b in state_edges if b.startswith('OT:')and b[3:]in owners}=={(z['previous'],z['target'])for z in tagged}
assert {r['id']for r in atlas['views']}=={r['id']for r in chap['views']}
entries={k:inspect_entry(k)for k in chap['chapters']}
used=collections.defaultdict(list);outstanding=[]
all_backgrounds=collections.Counter();seen=collections.Counter();cross_status=collections.Counter()
aliases={r['old_uri']for r in read(fd/'image-library/restore-aliases.json')['aliases']}
for key,row in mm.items():
 f=execdir/row['file'];assert sha(f)==row['sha256'];doc=read(f)
 assert doc['source']+':'+doc['scene']==key
 calls0=calls(key);events=doc['steps'];pre=next((i for i,z in enumerate(events)if z['kind']=='line'),len(events))
 source=row['source'];scene=row['scene'];hasowner=source=='OT'and scene in owners
 layer=owners[scene][1]if hasowner else {}
 alt=altretires(layer)
 scene_fades=[];secondary=[];records=read(fd/media[key]['file'])if key in media else []
 for i,s in enumerate(events):
  cmd=s.get('command');sid=s['id'];covered=COV.get(sid) if source=='OT' else None
  if cmd=='stage.fade':
   args=s['args'];seen[(source,args.get('mode'),s.get('wait'),bool(covered))]+=1
   scene_fades.append(dict(step=sid,position=i,phase_ms=args.get('phase_ms'),mode=args.get('mode'),wait=s.get('wait'),default_suppress=covered,alternate_suppress=sid in alt if hasowner else None))
  if cmd in ['stage.sprite_move','stage.sprite_remove','stage.sprite_show','stage.sprite_place','background.prepare','transition.cross','stage.eye']and not covered:
   if s.get('wait')!='complete'and(s.get('args',{}).get('duration_ms')or cmd in ['background.prepare','transition.cross','stage.eye']):secondary.append((sid,cmd,i))
  if cmd!='stage.background':continue
  rec=calls0.get(sid,{});main=rec.get('files',{}).get('main','');ref=inspect_call(rec).split(':')[0]
  all_backgrounds[source,ref]+=1
  if source!='OT':continue
  early=i<pre
  opname=s['media'].get('product_asset','')
  z={'step':sid,'index':i,'before_first_line':early,'id':Path(main).stem[:12],'ext':Path(main).suffix,'location':ref,'alias_registered':main in aliases,'default_suppress':covered,'alternate_suppress':sid in alt if hasowner else None,'black_asset':opname.endswith('/bg__bg_black.jpg'),'only_if_blank':bool(s.get('args',{}).get('if_background_blank')),'rating_hit':rated(key,sid)}
  used[key].append(z)
  if ref=='absent'and not covered and main.endswith('.jpg')and main not in aliases:
   match=[r for r in records if r.get('kind')=='image'and r.get('reference',{}).get('step_id')==sid and r['status']=='staged']
   z['same_step_other_media']=sum(u.get('reason')!='explicit_product_fallback'for u in match)
   z['no_direct_file']=True
   outstanding.append((key,z))
 if scene_fades:
  tail=scene_fades[-1]
  tail['following_dialogue_count']=sum(s.get('kind')=='line' for s in events[tail['position']+1:])
  tail['after_visual_count']=sum(s.get('command','').startswith(('stage.','background.','transition.'))for s in events[tail['position']+1:])
 endings[key]={'fade':scene_fades[-1]if scene_fades else None,'fade_count':len(scene_fades),'other_async':[(sid,cmd,len(events)-1-i)for sid,cmd,i in secondary],'native_control_rows':len(doc.get('native_controls',[]))}
 if key in entries:
  entries[key]['r07_backgrounds']=used.get(key,[])if source=='OT' else None
  entries[key]['r07_tail']=endings[key]
assert sum(seen.values())==349 and all(z[0]=='OT'and z[1]=='black_pulse' and z[2]=='none'for z in seen)
assert not any(k[3:]not in owners for k,z in outstanding if z['before_first_line'])
handoffs={}
li=fd/'image-library';ims={row['source']+':'+row['scene']:row for row in read(li/'index.json')['scenes']}
program=shot('whole-owner-program');normal=shot('source-visual-program')
for item in tagged:
 a,b=item['previous'],item['target'];target=entries[b];tag,recipe=owners[b[3:]]
 acts=recipe['initial_source_route'];old=[v for v in used[b]if v.get('no_direct_file')]
 early=[v for v in old if v['before_first_line']]
 pulse=item['mode']=='black_pulse' and not item['default_suppress'] and item['wait']=='none'
 d=item.copy()
 d.update(rating_entry=target['rating_entry'],rating_direct=target['rating_bank'],rating_source_exit=rated(a,item['exit_id']),before_first_line=len(early),later_missing=len(old)-len(early),missing_head=[v['id'] for v in early],missing_head_replaced=sum(bool(v['alternate_suppress'])for v in early),source_previous_async=endings[a]['other_async'],whole_live_saved=target['direct']['whole_live_saved'],source_bound_locations=books[a],target_bound_locations=books[b],reachable_state_edges=len(state_edges[a,b]))
 if tag=='whole':
  seed=acts['seed'];pc=seed['origin_site']['offset'];spec=seed['operations'][0]['args']['spec']
  assert acts['independent_target_clear_group1']and spec['prepare_asset_key']
  scene_doc=li/ims[b]['file'];assert sha(scene_doc)==ims[b]['sha256']
  rows=[v for v in read(scene_doc)['selections']if v['request'].get('asset_key')==spec['prepare_asset_key']and v['request'].get('site')==pc]
  assert len(rows)==1
  part=rows[0]['rendition']['parts'][0]
  found=part['sha256']in idx and (li/idx[part['sha256']]['path']).is_file()
  assert any(act['id']==seed['id']for act in program[b[3:]]['actions'])
  d.update(seed_pc=pc,seed_helper=spec['helper'],seed_wait_pc=acts['seed_wait']['origin_site']['offset'],default_has_seed=any(act['id']==seed['id']for act in normal.get(b[3:],{}).get('actions',[])),use_id=rows[0]['request']['use_id'],native_file_present=found,first_file=part['sha256'][:12],later_transitions=[x['origin_site']['offset'] for x in program[b[3:]]['actions']if any(op.get('method')=='transition'for op in x['operations'])][:8])
 d['classification']=('pulse_whole_missing'if pulse and tag=='whole'and early else 'pulse_whole_other'if pulse and tag=='whole'else 'pulse_inherited'if pulse else 'suppressed'if item['default_suppress']else 'no_pulse')
 if pulse:
  assert not item['alternate_suppress']and len(item['after_fade'])==1
  assert all(x[2]>2 for x in d['source_previous_async'])
 handoffs[a,b]=d
written=[]
for a,b in sorted(set(maps)|set(state_edges)|set(r07)):
 if (a,b)in handoffs:scope=handoffs[a,b]['classification']
 elif not b.startswith('OT:'):scope='other_source'
 elif (a,b)not in state_edges:scope='r07_not_in_main_atlas'
 else:scope='OT_no_optional_target'
 written.append(dict(previous=a,target=b,scope=scope,atlas=maps.get((a,b),[]),state_transitions=state_edges.get((a,b),[]),r07=r07.get((a,b),[]),active_fade=endings.get(a,{}).get('fade')))
def count_by_src(entries):return tally(keyname(x)for x in entries)
def edge_type(t):return tally(keyname(a)+'->'+keyname(b)for a,b in t)
summary={'baseline':pin,'chapter_directory':len(entries),'card_slots':sum(len(v)for v in books.values()),'cards':len(books),'cards_by_source':count_by_src(books),'bank':len(bank),'bank_by_source':count_by_src(bank),'positions':tally(raw['position']for raw in bank.values()),'no_bank':sorted(set(books)-set(bank)),'hidden':sorted(set(entries)-set(books)),'atlas':dict(views=len(atlas['views']),section_edges=sum(map(len,maps.values())),unique_edges=len(maps),sources=edge_type(maps),root_states=len(ranges['roots']),states=len(reach),transitions=sum(map(len,state_edges.values())),edge_types=edge_type(state_edges),pairs=len(state_edges),r07_pairs=len(r07),r07_rows=sum(map(len,r07.values())),extra_main_edges=[list(z)for z in sorted(set(state_edges)-set(r07))]),'r07':count_by_src(mm),'age':dict(scene_ranges=count_by_src(meta['scenes']),bank_hits=tally(keyname(k)for k,v in entries.items()if v['rating_bank']),entry_hits=tally(keyname(k)for k,v in entries.items()if v['rating_entry'])),'backgrounds':{'/'.join(k):v for k,v in all_backgrounds.items()},'fade_rows':{'/'.join(map(str,k)):v for k,v in seen.items()},'outstanding':dict(scenes=len(set(a for a,b in outstanding)),calls=len(outstanding),early_calls=sum(v['before_first_line']for k,v in outstanding),early_scenes=len(set(k for k,v in outstanding if v['before_first_line'])),later_only_outside_owners=tally(k for k,v in outstanding if k[3:]not in owners),other_media=sum(v['same_step_other_media']for k,v in outstanding)),'owners':tally(tag for tag,row in owners.values()),'handoff_edges':len(handoffs),'conditions':tally(x['classification']for x in handoffs.values()),'entry_modes':tally(x['owner']for x in handoffs.values()if x['before_first_line']),'observed_or_possible':sorted([[a,b]for(a,b),d in handoffs.items()if d['classification']=='pulse_whole_missing']),'non_owner_async':tally(b['scope'] for b in written if b['active_fade'] and not b['active_fade']['default_suppress'] and b['state_transitions'])}
files={'chapters':entries,'edges':written,'handoffs':list(handoffs.values())}


# The inspection runs against the frozen original pack even if the live PCK changes.
inputs=[bankfile,flow/'chapter-directory-r01.json',flow/'route-atlas-r01.json',execdir/'manifest.json',fd/'age-rating-r01.json',fd/'presentation-media-index-visual-v2.json',li/'index.json',li/'restore-aliases.json']
inputs+=[fd/('presentation-'+k+'.json')for k in ('visual-chapter01-v2','ot-stage-v1','ot-stage-entry-cues-v1','ot-stage-span-cues-v1','ot-stage-cg-span-cues-v1','ot-approx-cues-v1','ot-whole-owner-upgrades-v1','ot-inherited-owner-upgrades-v1','ot-opening-owner-upgrades-v1','ot-whole-owner-program-v1','ot-source-visual-program-v1','ot-stage-carry-v1')]
summary['metadata']={p.relative_to(fd).as_posix():sha(p)for p in inputs}
summary['members']={k:rh(now[k])for k in ['formal/'+v+'.gd'for v in ('age_rating','player','session','session_cues','presentation','presentation_stage','presentation_catalog','cleared_chapter_select','chapter_entry/bookmark_bank','flow_route_reachability','gallery_recall','ot_stage_carry')]}
summary['media_table_tree']=rh(''.join(sha(fd/media[k]['file'])for k in sorted(set(mm)&set(media))).encode())
summary['program_seeds']=dict(references=sum(x['owner']=='whole'for x in handoffs.values()),present=sum(x.get('native_file_present',False)for x in handoffs.values()),unique_uses=len({x['use_id']for x in handoffs.values() if 'use_id'in x}))
summary['owner_rows']=sha(OUT/'owner-edges-r01.json')
summary['route_hold']=dict(special_mode_after_fade=sum(bool(d['disabled_prelude_actual_tail'])for d in handoffs.values()if d['classification'].startswith('pulse_whole_')),tail_pulse_enforced_on_alternate=sum(bool(d['alternate_residual'])for d in handoffs.values()if d['classification'].startswith('pulse_')))
summary['seed_not_present_on_default']=sorted(k[1]for k,x in handoffs.items() if x['classification']=='pulse_whole_missing'and not x.get('default_has_seed'))
summary['rating_hits_owners']={key:{k:data[k]for k in ['rating_scene','rating_entry','rating_bank']}for key,data in entries.items() if key[3:]in owners and data['rating_scene']}
def check_run(label):
 loc=U/'qa'/label;pin0=read(loc/'run.json');q=loc/pin0['case'];receipt=read(loc/'complete.json');d=read(q/'result.json')
 assert pin0['pack']==pin==d['pin'] and pin0['policy']==sha(fd/'age-rating-r01.json') and pin0['probe']==sha(loc/'probe.gd')
 assert d['ok']and not d['errors']and d['all_ages']==False and d['profile']=='cleared' and receipt['exit']==0 and receipt['run']==sha(loc/'run.json')
 assert all(sha(q/n)==v for n,v in receipt['receipt'].items() if n in ('result.json','seat.json','seed.json'))
 assert not d['mask']['visible'] and 'solid substitute'in d['mask']['graphics']and d['mask']['audio']=='dummy muted'
 out={'result':sha(q/'result.json'),'complete':sha(loc/'complete.json'),'mode':d['mask']['graphics'],'target':d['navigation']['target'],'count':len(d['records']),'records':{}}
 for k,v in d['records'].items():
  assert not v['player_age'] and not v['session_age']and not v['ages']
  if k not in ('before','entry','opening','settled','after','continuation'):continue
  out['records'][k]={s:v.get(s) for s in ('loc','player_age','session_age','whole','whole_live','host','scope_matches','fade','bg_file','masked')}
 return out
summary['qa']={k:check_run(k)for k in ('flow01','direct01','direct02','quick01','wait01','wait02','origin01')}
assert all(x['records']['opening']['loc']==['OT','s01_14k.sob','line-11']for x in summary['qa'].values())
assert all(summary['qa'][i]['records']['settled']['whole']==(i not in ('flow01','quick01'))for i in summary['qa'])
summary['files']={name:frozen(R/(name+'-r01.json'),obj) for name,obj in files.items()}
print(frozen(OUT/'summary-r01.json',summary))
for part in ('conditions','entry_modes','seed_not_present_on_default','program_seeds','rating_hits_owners','route_hold'):print(part,summary[part])
