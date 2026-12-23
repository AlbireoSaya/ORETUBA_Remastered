"""Stage210 S7 v1. Read-only file and metadata comparison, no decoding or gameplay."""
from pathlib import Path
from collections import Counter,defaultdict
import hashlib,json,struct,sys,io,csv
assert sys.dont_write_bytecode and __debug__ and sys.flags.isolated
HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'Galgame.md').is_file())
PR=ROOT/'工程/我们没有翅膀——格雷塔迦露德与柳木原'
D=ROOT/'成品/我们没有翅膀 重制版/formal_data'
P=ROOT/'临时/Wingless-CGBreath-20261220/release/breath01/Wingless.pck'
I=ROOT/'临时/Wingless-FullMotion-20261219/formal/identity'
X=ROOT/'工具/五源素材索引/图片总目录'
U=PR/'资源组/美术统一'
H=U/'五源立绘超分前清点_20261125'
E=U/'1080p批量超分/等比超分/立绘'
LIB=U.parent/'游戏资源库/美术/现行'
IL=D/'image-library'
pre_root=D/'prelude-image-admission'
read=lambda p:json.loads(p.read_bytes())
lines=lambda p:[json.loads(t) for t in p.read_bytes().splitlines()if t.strip()]
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
pins={}
def bind(p,h=None):
 value=sha(p)
 if h:assert value==h,p.name
 pins[p.relative_to(ROOT).as_posix()]=value
 return p
bind(P,'f483d94b663512c9415f2f26e34bdab879681396f5d1ac634d66f0d487f88221')
im=read(bind(IL/'index.json','0f17c30a466145d3c605b738487e63d7b6fdb126287b94b7cda88bf4103d861d'))
A=read(bind(D/'age-rating-r01.json','550d61a1c743da42509667893687a393e270c3f4b994c6d8942c223d32ca6bcf'))
pc=im['r16_pc_native_portrait_overlay']
active=read(bind(IL/pc['file'],pc['sha256']))
np=read(bind(D.parent/'np-media/np-original-expression.json',im['np_exact_original_expression_r09']['source_hash']))
for p in [I/'inventory.jsonl',H/'主图分组.jsonl',X/'picture-members.jsonl',LIB.parent/'索引.jsonl',E/'receipts.jsonl',E/'审阅/总体验证.json',LIB.parent/'立绘补块采用.jsonl',pre_root/'index.json']:bind(p)
assert sha(I/'inventory.jsonl')=='060d0386227b1edc323a20609e313a1d18e1f1d0099a3332a47ac341dc1f73f6'
def pck_json(pack):
 out={}
 with pack.open('rb')as f:
  h=f.read(112);assert h[:4]==b'GDPC' and struct.unpack_from('<5IQ',h,4)==(4,4,7,2,2,112)
  f.seek(struct.unpack_from('<Q',h,32)[0])
  for _ in range(struct.unpack('<I',f.read(4))[0]):
   name=f.read(struct.unpack('<I',f.read(4))[0]).rstrip(b'\0').decode()
   off,n,md,flag=struct.unpack('<QQ16sI',f.read(36))
   if name.endswith(('.json','.gd')):out[name]=(off+112,n,md)
 return out
index=pck_json(P)
def data(k):
 with P.open('rb')as f:
  off,n,md=index[k];f.seek(off);raw=f.read(n);assert hashlib.md5(raw).digest()==md
 return raw
idx=json.loads(data('motion/identity/index.json'))
sources={src0:json.loads(data('motion/identity/'+name+'.json')) for src0,name in idx['chapters'].items()}
profiles={y:v for k in index if k.startswith('motion/identity/profile-')for y,v in json.loads(data(k)).items()}
resource=json.loads(data('motion/resources/index.json'));joins=json.loads(data('motion/faces/joins.json'))
rr7=[]
roles7={'OT':{'portrait_pose','portrait_set'},'OTA':{'portrait_image','foreground_image'},'OTR':{'character_image'},'NP':{'bustshot','synchronized_face_crop','reused_bustshot_motion_source'},'OTV':{'character_pose','character_staged_pose','stage-sprite'},'Prelude':{'actor_pose_cross','actor_prepare'}}
for i,sm in enumerate(im['scenes']):
 z=IL/sm['file']
 assert sha(z)==sm['sha256']
 ss=read(z)['selections']
 for j,q in enumerate(ss):
  rr=q['request'];src=rr['source']
  if rr['role']in roles7[src]:
   rr7.append((i,j,q))
pre_root=D/'prelude-image-admission'; pre_map=read(pre_root/'index.json')
def loadpre():
 for scene in pre_map['scenes']:
  work=pre_root/scene['file'];assert sha(work)==scene['sha256']
  row=read(work)
  for i,m in row.get('calls',{}).items():
   for t in m.get('rows',[]):yield t
hm=lines(H/'主图分组.jsonl'); points={}
for card in hm:
 for vr in [card['proposed_master']]+card['reference_cards']:
  for cm in vr['original_members']:
   k=cm['source'],cm['key'];points[k]=(card,vr,cm)
foritems=(lambda d:[(s,scene,r,x['views'][r[3]])for s,x in d.items()for scene,rows in x['scenes'].items()for r in rows])
rows7=foritems(sources)
px=lambda r:(r['source'],r['scene'],r['asset_key'],json.dumps(r['site'],sort_keys=True))
wx=lambda s,z,r,v:(s,z,v[1],json.dumps(r[0],sort_keys=True))
meta7={px(q['request']):q for i,j,q in rr7}
hits7=[k for k in rows7 if wx(*k) in meta7]
new7={wx(*row):row for row in rows7}
lib7=[x for x in lines(LIB.parent/'索引.jsonl')if 'portrait' in str(x['category']) and x['status']=='selected']
by_sha=defaultdict(list)
by_asset=defaultdict(list)
for x in lib7:
 by_sha[x['sha256']].append(x)
 for pair in x['source_identities']:by_asset[pair['source'],pair.get('key',pair.get('asset_key'))].append(x)

pre={px(q['request']):q for q in loadpre() if q['request']['role']=='character_image'}
legacy=lines(I/'inventory.jsonl')
members={(q['source'],q['key']):q for q in lines(X/'picture-members.jsonl')if q['category']=='portrait'}
assert len(rows7)==len(hits7)==len(new7)==24715
assert len(meta7)==len(rr7)==26999
assert len(profiles)==1340 and len(active['rows'])==885
assert {k for k,q in profiles.items()if q.get('body')}=={x['id']for x in legacy if x['status']=='whole'}
gate={px(q['request']):q for q in active['rows']}
assert len(pre)==2916 and len(gate)==885
assert len(lib7)==1481 and Counter(q['representation']for q in lib7)==dict(portrait_master=327,runtime_sprite=327,component_texture=826,runtime_reprojected_base=1)
auth=lines(LIB.parent/'立绘补块采用.jsonl')
old=lines(E/'receipts.jsonl')
failed=read(E/'审阅/总体验证.json')['failures']
assert len(auth)==29 and {q['job_id']for q in failed} <= {q['job_id']for q in auth}
assert {q['job_id']:q['sha256']for q in lib7 if q['media_acceptance']=='user_visual_review_passed'}=={q['job_id']:q['texture']['sha256']for q in auth if q['status']=='passed'}
print('base',len(lib7),len(old),len(members))
files={}
omitted=defaultdict(set)
def part(x):
 if x['sha256'] in files:
  assert files[x['sha256']]==(IL/x['path'],x['bytes'])
  return x['sha256']
 f=IL/x['path']
 if not f.exists():
  omitted[x['sha256']].add((s,v[1],v[6]));return x['sha256']
 assert f.stat().st_size==x['bytes'] and f.stem==x['sha256']
 files[x['sha256']]=(f,x['bytes'])
 return x['sha256']
hero=read(bind(D/'presentation-otr-aya06-r01.json','ce2916752a1db21e2ef6c9a2583a15a8c41f27503f51026519fe33a003688dd9'))['scenes']
examples=[]
for sname,sg in hero.items():
 for frame_no,frame in enumerate(sg['frames']):
  for layer in frame['layers'].values():
   art=layer['asset'];q=art.get('image_selection_request',{})
   if q and px(q)in gate:
    examples.append((q['use_id'],frame_no,q['scene'],q['asset_key'],bool(art.get('aya06_tone')),frame['haze']))
bypass=set(e[0]for e in examples)
print('special',len(bypass))
chapter='s03c_06a.tob'
request660={66:699850,70:699760}
man=read(bind(D/'manuscript-r01/scenes/otr/s03c_06a.json'))
for lineno,uid in request660.items():
 l='line-'+str(lineno);t=man['steps'][l];frame=hero[chapter]['frames'][hero[chapter]['lines'][l]['frame']]
 assert t['site']=={66:'FILE:9756:65',70:'FILE:10191:69'}[lineno]
 assert not frame['haze'] and len(frame['layers'])==1
 lay=next(iter(frame['layers'].values()))
 assert lay['rect']==[172,59,473,541] and not lay['asset'].get('aya06_tone')
 assert lay['asset']['image_selection_request']['use_id']==uid
assert 699760 in bypass and 699850 not in bypass
assert b'picture_selection_texture(selected)' in data('formal/otr_aya06_runtime.gd')
assert b'admit_pc_portrait' not in data('formal/otr_aya06_runtime.gd')
assert b'node.texture = sprites[key]' in data('formal/otr_aya06_runtime.gd')
assert b'1280.0/maxf' in data('motion/actors/drawing.gd')
rows_out=[]
source_idx=Counter()
tags=defaultdict(set)
# Compare delivery and binding separately. The PC overlay is a possible path, not a claim every call takes it.
for s,z,r,v in rows7:
 key=wx(s,z,r,v); q=meta7[key];asset=v[1]
 assert q['request']['use_id']==r[1] and (s+':'+z)not in A['scenes']
 if s!='Prelude':
  assert q['request']['role']==r[2] and (s,asset)in points and (s,asset)in members
 if r[2]=='synchronized_face_crop':
  source_idx['face_only']+=1
  continue
 p=profiles[v[0]]
 assert p['body'] and p['id']==v[0]
 if s!='Prelude':
  assert points[(s,asset)][0]['character']==p['actor']
  family=points[(s,asset)][0]['number']
 else:family=''
 selection=q.get('selection_grade')
 side=v[6];pre_kind='';parts=[];extra=[]
 if s=='Prelude':
  w=pre[key]; assert w['stage_method']==q['request']['role']
  pre_kind=w['physical_family'];parts=[part(y)for y in w['parts'].values()]
  selection=pre_kind
 elif side=='np_sidecar':
  rec=np['rows'][str(r[1])];assert rec['request']['asset_key']==asset
  n=np['recipes'][rec['recipe']];parts=[part(n[x])for x in ('master','piece')]
 else:
  parts=[part(y)for y in q['rendition']['parts']]
 if side=='pc_r16':
  assert key in gate and gate[key]['recipe']==v[12] and gate[key]['original_sha256']==v[13]
  mc=active['views'][v[12]]
  extra=[part(e)for e in mc['parts']]
  extra.extend(part(e)for e in mc['fragments'].get(v[13],[]))
  assert mc['hd_size']==v[7]
  label='160专用未接' if r[1]in bypass else 'PC有条件'
 elif side=='np_sidecar':label='NP原表情'
 elif selection in ('selected_hd','full_master','component_recipe'):label='已选大图'
 elif selection=='same_original_approved_expression_recipe':label='同源表情'
 else:
  assert selection in ('native_texture','selected_original'),selection
  label='原图'
 native=v[4];area=v[8][2:];scale=min(area[i]/native[i] for i in [0,1])
 # Emit hash/geometry rather than assuming all 1080p canvas pixels belong to a person.
 factor={'OT':1.8,'OTA':1.8,'OTR':1.8,'Prelude':1.8,'NP':1.5,'OTV':1080/544}[s]
 normalized=float(scale/factor)
 scene_density='未按整框推算' if side in ('np_sidecar','vita_fragments','ota_atlas','vita_atlas') else ('近1:1' if abs(normalized-1)<0.02 else ('有余量'if normalized>=1 else '须放大'))
 exact_match=sorted({lib['job_id']for d in parts+extra for lib in by_sha.get(d,[])})
 possible=sorted({lib['job_id']for lib in by_asset.get((s,asset),[])if lib['job_id'] not in exact_match})
 settled=tuple(parts)
 entry={'person':p['actor'],'id':p['id'],'source':s,'asset':asset,'group':family,'mode':label,'route':side,'op':w['operation']if s=='Prelude' else 'NP'if side=='np_sidecar' else q['rendition']['operation'],'baseline':selection,'native':native,'base_raster':v[2],'carrier':v[7],'registered':v[8],'raster_per_native':round(scale,5),'screen_note':scene_density,'candidate_density':round(normalized,5),'source_hashes':parts,'overlay_hashes':extra,'matching_inventory':exact_match,'unverified_jobs':possible,'view':r[3]}
 rows_out.append((entry,z,r[1],r[0]))
 source_idx[s]+=1
 assert bool(p.get('body'))
 if label=='原图':tags[(s,p['actor'])].add(asset)
assert len(rows_out)==24456
assert list(omitted)==['f0744e92e6f069673ae94bba39a45fc398dabb62c16952e8c12b4e3d2c43be19']
assert list(omitted.values())==[{('OTA','ota:chr.lpk:ban01a.elg','pc_r16')}]
assert next(iter(omitted)).encode() in data('formal/ota_ban_native_policy.gd')
assert b'OtaBan.synthesize.bind' in data('formal/pc_native_portrait_store.gd')
assert len({x['id']for x,z,u,t in rows_out})==1283
live=[x for x,z,u,t in rows_out]
assert Counter(x['id'] for x in live)=={z['id']:sum(z['primary'].values())for z in legacy if z['primary']}
assert len(bypass)==10
side_keys={x['id']for x in legacy if x['status']=='whole' and not x['primary']}
assert len(side_keys)==27
modes=['已选大图','同源表情','PC有条件','160专用未接','NP原表情','原图']
def summarize(v):
 return {'requests':len(v),'ids':len({x['id']for x in v}),'keys':len({(x['source'],x['asset'])for x in v}),'raw':len({(x['source'],x['asset']) for x in v if x['mode']=='原图'}),'types':dict(Counter(x['mode']for x in v))}
def classify(x):
 label=x['mode']
 if label=='已选大图':return '保留，按原图集或补块规则'
 if label=='160专用未接':return '有逐请求凭据，专用通路需核验'
 if label=='PC有条件':return '有逐请求凭据，须核实际绘制器与着色条件'
 if label=='同源表情':return '同源表情例外，保留原配方'
 if label=='NP原表情':return 'NP高清底叠原表情，不可整幅替换'
 if x['unverified_jobs']:return '有相关美术任务，缺同条件直接替换凭据'
 return '缺同条件大图凭据，保留原图'
def grouped(entries):
 g=defaultdict(list)
 for e,z,u,t in entries:
  g[json.dumps(e,ensure_ascii=False,sort_keys=True)].append((z,u if u!=None else t['pc']))
 return [(json.loads(k),v)for k,v in sorted(g.items())]
unit=grouped(rows_out)
people=sorted({x['person']for x in live})
details={p:summarize([x for x in live if x['person']==p])for p in people}
primary={s:summarize([e for e in live if e['source']==s])for s in sources}
check=Counter((s,q['status'],s+':'+z in A['scenes']) for(s,z,k,t),q in meta7.items() if (s,k)in points and (s,z,k,t)not in new7)
assert sum(n for (s,state,rated),n in check.items() if rated)==664
assert {k for (s,z,k,t),q in meta7.items() if (s,k)in points and (s,z,k,t)not in new7 and s+':'+z not in A['scenes'] and q['status']=='admitted_rendition'}=={k for (s,z,k,t),q in meta7.items() if k.lower().startswith('ota:chr.lpk:f_mis') and (s,k) in points}
unknown_roles=Counter()
outside=defaultdict(Counter)
for key,q in meta7.items():
 s,z,k,t=key
 if key in new7:continue
 if (s,k)in points:
  name=points[(s,k)][0]['character']
  if s+':'+z in A['scenes']:tag='受管脚本另计'
  elif q['status']=='held_unresolved_source_media':tag='未准入'
  elif q['status']=='reuse_active_no_new_load':tag='复用不重载'
  else:tag='独立头像'
  outside[name][tag]+=1
 else:
  unknown_roles[(s,q['request']['role'],q['status'])]+=1
assert sum(unknown_roles.values())+sum(check.values())+len(new7)==len(meta7)
for p,v in details.items():
 v['extra']=dict(outside[p])
 v['only_backup']=len([x for x in legacy if x['id']in side_keys and x['actor']==p])
 v['five_source_groups']=len([h for h in hm if h['character']==p])
 v['active_sources']={s:len([x for x in live if x['source']==s and x['person']==p])for s in sources}
 v['actions']=dict(Counter(classify(x)for x in live if x['person']==p))
print('summary',summarize(live),'units',len(unit),'people',len(people))
print('keys',[(t,len({(x['source'],x['asset'])for x in live if x['mode']==t}))for t in modes])
print('outside',sum(unknown_roles.values()),sum(check.values()),sum(d['only_backup']for d in details.values()),len(side_keys))
print('raw options',[(label, len({(x['source'],x['asset'])for x in live if x['mode']=='原图' and bool(x['unverified_jobs'])==label}))for label in (True,False)])
print('only side',(set(t['actor']for t in legacy if t['id']in side_keys)-set(people)))
qa={}
for job in ('portrait01','portraitoff01','portrait02'):
 folder=ROOT/'临时/Wingless-Stage210-20261220/qa'/job
 header=read(bind(folder/'run.json'))
 receipt=read(bind(folder/'complete.json'))
 assert receipt['exit']==0 and receipt['run']==sha(folder/'run.json')
 rr=read(bind(folder/header['case']/'result.json',receipt['receipt']['result.json']))
 assert rr['ok'] and not rr['errors'] and rr['pin']==header['pack']
 if job!='portrait02':assert rr['pin']==sha(P)
 else:
  assert rr['pin']=='e830c92993e6b22ae93a4c1a35198ba0f32c151c553a4777dfbb340a9e52eb8a'
  bind(folder.parents[1]/'release/preview03/Wingless.pck',rr['pin'])
 qa[job]={'pack':rr['pin'],'result':receipt['receipt']['result.json']}
 for no in (66,70):
  trace=next(w for w in reversed(rr['traces'])if w['interval'].endswith('-'+str(no))and w['layers'])
  layer=trace['layers'][0];tex=rr['resources'][str(layer['texture'])]
  assert trace['step']=='line-'+str(no) and trace['default_filter']==1 and layer['filter']==0 and layer['pc_color_word']==0
  assert layer['bounds']=='[P: (549.4396, 106.2), S: (851.7327, 973.8)]'
  assert not tex['mipmaps'] and tex['size']==('(2365.0, 2705.0)'if no==66 else '(473.0, 541.0)')
  extra=job=='portrait02'and no==70
  assert bool(tex.get('tiles'))==extra
  result=dict(frame=trace['frame'],bounds=layer['bounds'],source=layer['source'],texture=tex)
  if job=='portraitoff01':
   assert not layer['parts'] and layer['alpha']==1
  else:
   part0=layer['parts'][0];draw=part0['drawings'][0]
   assert draw['composed']==extra and part0['alpha']==1 and draw['facial']
   assert draw['surface']==('(960, 805)'if no==66 else ('(632, 529)'if extra else '(186, 156)'))
   result['drawing']=draw
   result['actor']=part0['actor']['id']
   result['base']=rr['resources'][str(draw['base'])]
  qa[job][str(no)]=result
print('traces OK')
# Match by original decoded identity, not stem or actor. A same-origin foreign recipe is still conditional.
native_key={}
for s,z,r,v in rows7:
 if r[2]=='synchronized_face_crop':continue
 key=wx(s,z,r,v);d=meta7[key];vi=(s,v[1],r[3]);native=d.get('evidence',{}).get('native_identity','')
 if native and native.startswith('rgba8:'):
  native_key[vi]=native.split(':')[-1]
 elif (s,v[1])in points:
  native_key[vi]=points[(s,v[1])][2]['rgba_sha256']
 else:
  native_key[vi]=''
candidates=defaultdict(set)
for x in live:
 ident=native_key[x['source'],x['asset'],x['view']]
 if ident and x['mode']in ('已选大图','PC有条件'):
  candidates[ident].add(x['source']+'|'+x['asset'])
for x in live:
 ident=native_key[x['source'],x['asset'],x['view']]
 x['original_rgba']=ident
 x['exact_original_other']=sorted(candidates[ident]-{x['source']+'|'+x['asset']}) if x['mode']in ('原图','同源表情') and ident else []
unit=grouped(rows_out)

# Link candidate by exact original evidence as a screening aid. Do not infer actor pose from the filename.
work={x['job_id']:x for x in old}
selected=defaultdict(list)
for x in lib7:selected[x['job_id']].append(x)
assert all(x['id']in profiles for x in live)
raw_groups=defaultdict(list)
for x in live:
 if x['mode']=='原图':
  raw_groups[x['source'],x['asset']].append(x)
assert len(raw_groups)==106
options=[]
for (s,k),gg in sorted(raw_groups.items()):
 x=gg[0];actor=x['person']
 assert all(t['person']==actor and t['native']==t['base_raster'] for t in gg)
 orig={t['original_rgba']for t in gg}
 assert len(orig)==1
 for job in sorted({q for t in gg for q in t['unverified_jobs']}):
  w=work[job]
  cands=selected[job]
  direct=next((d for d in cands if d['representation']=='portrait_master'),None)
  native=next(iter(orig))
  source_match=w['source_rgba_sha256']==native
  option={'source':s,'asset':k,'count':len(gg),'person':actor,'job':job,'source_match':source_match,
     'raw_size':w['raw_size'],'master_size':w['master_size'],'native_size':x['native'],'registered_master':direct['sha256'] if direct else None,
     'registered_path':direct['path']if direct else None,'source_size':w['source_size'],'native_rgba':native,'relations':sorted({r['relation']for c in cands for r in c['source_identities']if r.get('asset_key')==k and r['source']==s})}
  options.append(option)

print('strict master overlap',len({q['source_rgba_sha256']for q in old if q['kind']=='portrait'}&{x['original_rgba']for x in live if x['mode']=='原图'}))
rawh={x['original_rgba']for x in live if x['mode']=='原图'}
assert len(rawh)==97
assert not rawh&{q['source_rgba_sha256']for q in old if q['kind']=='portrait'}
assert not any(x['exact_original_other']for x in live if x['mode']=='原图')
assert all(not rec['source_match'] for rec in options)
assert len(options)==16
def diskcheck(p,d):
 assert p.is_file() and p.resolve().is_relative_to(ROOT) and p.suffix.lower()=='.png',p
 assert sha(p)==d,p
for d,(path,n)in files.items():diskcheck(path,d)
print('formal disk',len(files))
for row in lib7:
 path=LIB.parent/row['path'];assert path.stat().st_size==row['bytes']
 diskcheck(path,row['sha256'])
print('art disk',len(lib7))
for q in old:diskcheck(Path(q['master_path']),q['master_sha256'])
print('old disk',len(old))
# Include only identifiers and numbers, not any bitmap, line, text or name from a rated scene.
raw_candidates=Counter()
for x in live:
 if x['mode']=='原图':
  raw_candidates[(x['person'],bool(x['unverified_jobs']))]+=1
assert all(q['runtime_binding']=='pending' for q in lib7 if q['representation']=='portrait_master')
t1={q['job_id']:q['raw_size']for q in old if q['kind']=='portrait'}
used_hashes={d for x in live for d in x['source_hashes']+x['overlay_hashes']}
stock_matches=Counter(rec['representation'] for rec in lib7 if rec['sha256']in used_hashes)
print('stock matches',stock_matches)
print('5g missing',sorted(set(q['character']for q in hm)-set(people)))
print('people',[(s,d['raw'],d['types'].get('原图',0))for s,d in details.items() if d['raw']])
print('all extras',[(s,dict(v))for s,v in outside.items()if s not in people])
print('raw candidate size',len({x['id'] for x in live if x['mode']=='原图'}))
print('ret',len({q['master_sha256']for q in old}),len({q['master_path']for q in old}))

assert len(people)==35 and sum(d['only_backup']for d in details.values())==27
assert all(x['native']==x['base_raster'] and x['raster_per_native']==1 and x['candidate_density']<1 for x in live if x['mode']=='原图')
assert all(x['mode']!='原图' or x['source']!='NP' for x in live)
assert all(x['mode']!='原图' or x['route']=='direct' for x in live)
assert len([x for x in live if x['mode']=='原图'and x['source']=='OTV'])==11
assert len([x for x in live if x['mode']=='原图'and x['source']!='OTV'])==879
assert len({x['id']for x in live if x['mode']=='原图'})==97
assert Counter(q['kind'] for q in old)=={'portrait':327,'component':826,'technical_base':9}
assert all(x['source_hashes']for x in live)
for n in ['formal/otv_full_stage_host.gd','formal/otv_character_stage.gd','prelude_stage_chapters_wide.gd','formal/ota_original_stage.gd','formal/otr_aya06_runtime.gd','motion/actors/drawing.gd','formal/pc_native_portrait_store.gd','formal/presentation_catalog.gd','formal/ota_ban_native_policy.gd']:
 pins['pck:'+n]=hashlib.sha256(data(n)).hexdigest()
def csv_bytes(header,rows):
 t=io.StringIO(newline='')
 w=csv.writer(t,delimiter='\t',lineterminator='\n')
 w.writerow(header)
 for row in rows:
  w.writerow([json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))if isinstance(x,(list,dict,tuple))else x for x in row])
 return t.getvalue().encode('utf-8-sig')
def packed(d):return (json.dumps(d,sort_keys=True,ensure_ascii=False,indent=2)+'\n').encode()
store={}
store['六源明细.tsv']=csv_bytes(['人物','来源','原始资源键','动作图号','视图序号','请求数','分组','元数据选择层','配方','图层操作','入口级别','原生尺寸','注册返回尺寸','物理画幅','标定映射xywh','映射像素每原生单位','标定每屏幕像素_1080p等比例无缩放','密度说明_有条件以配方成立为限','初始物件摘要','分层配方物件摘要','字节命中现行任务','相关但未同字节的任务','原始RGBA摘要','处置','场景与请求号_前奏为PC'],
 [[x['person'],x['source'],x['asset'],x['id'],x['view'],len(calls),x['group'],x['mode'],x['route'],x['op'],x['baseline'],x['native'],x['base_raster'],x['carrier'],x['registered'],x['raster_per_native'],x['candidate_density'] if x['screen_note']!='未按整框推算' else '',x['screen_note'],x['source_hashes'],x['overlay_hashes'],x['matching_inventory'],x['unverified_jobs'],x['original_rgba'],classify(x),calls]for x,calls in sorted(unit,key=lambda e:(e[0]['person'],e[0]['source'],e[0]['asset'],e[0]['mode']))])
store['原尺寸复查.tsv']=csv_bytes(['人物','来源','原图键','请求数','图号','原生宽高','每屏幕像素原图采样_默认1080p','旧任务','参考输入尺寸','参考母版尺寸','来源RGBA一致','参考位置_相对游戏资源库美术','结论'],
 [[grp[0]['person'],s,k,len(grp),sorted({x['id']for x in grp}),grp[0]['native'],grp[0]['candidate_density'],q.get('job',''),q.get('source_size',''),q.get('master_size',''),q.get('source_match',''),q.get('registered_path',''),classify(grp[0])]for (s,k),grp in sorted(raw_groups.items(),key=lambda e:(e[1][0]['person'],e[0]))for q in [next((x for x in options if x['source']==s and x['asset']==k),{})]])
store['接入待核.tsv']=csv_bytes(['人物','来源','资源键','图号','入口类型','原生尺寸','配方映射xywh','配方名称','被引用的物件摘要','调用次数','场景与请求号_前奏为PC'],
 [[x['person'],x['source'],x['asset'],x['id'],x['mode'],x['native'],x['registered'],sources[x['source']]['views'][x['view']][12] or x['route'],x['overlay_hashes']or x['source_hashes'],len(calls),calls]for x,calls in sorted(unit,key=lambda e:(e[0]['mode']!='160专用未接',e[0]['person'],e[0]['source'],e[0]['asset'])) if x['mode']not in ('原图','已选大图')])
store['备选与局部.tsv']=csv_bytes(['人物','登记图号','主请求以外的状态','旧媒体引用','脸部独立参考','旧供稿状态的参考用途'],
 [[r['actor'],r['id'],'只在旧引用'if r['id']in side_keys else ('只供局部'if r['id']in profiles and not profiles[r['id']].get('body')else '独立脸部引用'),r.get('fallback'),r.get('face_only'),r.get('status')]for r in legacy if r['id']in side_keys or (r['id']in profiles and not profiles[r['id']].get('body')) or r.get('status')=='secondary_only'])
store['物件与美术清单.tsv']=csv_bytes(['清单','用途','相对项目根路径','SHA-256','字节数','任务','是否在本次正式候选请求或有条件配方直接命中字节'],
 [['正式场景或有条件配方','image-library',path.relative_to(ROOT).as_posix(),d,n,'','是']for d,(path,n)in sorted(files.items())]+
 [['现行美术',x['representation'],(LIB.parent/x['path']).relative_to(ROOT).as_posix(),x['sha256'],x['bytes'],x['job_id'],'是' if x['sha256']in used_hashes else '否']for x in lib7]+
 [['历史等比回执',q['kind'],Path(q['master_path']).relative_to(ROOT).as_posix(),q['master_sha256'],Path(q['master_path']).stat().st_size,q['job_id'],'是'if q['master_sha256']in used_hashes else '否']for q in old])
store['chapter160.json']=packed({'qa':qa,'bypass':examples,'direct':active['views']['asu02i'],'candidates':[x for x,z,u,t in rows_out if u in (699850,699760)]})
raw_count={k:len({x[k]for x in live if x['mode']=='原图'})for k in ['person','id','original_rgba']}
param={'overall':summarize(live),'sources':primary,'actors':details,'count_actors':len(people),'count_units':len(unit),'face_only':source_idx['face_only'],'raw':raw_count,'candidates':options,
       'fallback_only':len(side_keys),'support_only':len([p for p in profiles.values()if not p.get('body')]),'all_role_rows':len(meta7),'extra_role_classes':dict((str(z),v)for z,v in sorted(check.items())),
       'unassigned_roles':dict((str(z),v)for z,v in sorted(unknown_roles.items())),'formal_files':len(files),'old_receipts':len(old),'old_distinct':len({r['master_sha256']for r in old}),'inventory':dict(Counter(x['representation']for x in lib7)),
       'matches':dict(stock_matches),'skipped_ban01a':list(omitted),'inputs':pins}
store['summary.json']=packed(param)
store['seal.json']=packed({'source':sha(Path(__file__)),'outputs':{k:hashlib.sha256(v).hexdigest()for k,v in store.items()}})
if sys.argv[1:]==['--trial']:print('dry',len(store))
else:
 for name,blob in store.items():
  file=HERE/name
  if sys.argv[1:]==['--create']:file.open('xb').write(blob)
  elif len(sys.argv)!=1:raise ValueError('unexpected argument')
  assert file.read_bytes()==blob
 print('verified',sha(HERE/'seal.json'))

