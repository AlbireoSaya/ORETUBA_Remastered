"""Audit the per-call registry, eye-only bytes, and disposition of every assessed picture."""
from pathlib import Path
ROOT=Path(__file__).resolve().parent
version='r03'
builder=ROOT/('build-'+version+'.py')
exec(compile(builder.read_bytes(),str(builder),'exec'), dict(__file__=str(builder)))
exec(compile(builder.read_text(encoding='utf8').split('def pieces(s):')[0],str(builder),'exec'),globals())
out=W/version
m=read(out/'manifest.json'); c=out/'project/motion/events'
assert m['base']==sha(pack)
for p,h in m['sources'].items():assert sha(R/p)==h
assert len(m['delta'])==11
for p,d in m['delta'].items():
 assert (digest(base[p]) if p in base else None)==d['old'] and sha(out/'project'/p)==d['new']
 assert (out/'project'/p).stat().st_size==d['size']
cards=read(c/'lids.json'); live=read(c/'links.json')
pixels=(c/'lids.bin').read_bytes()
g0=links['gallery'];g=live['gallery'];s0=links['story'];s=live['story']
assert set(g)==set(live['gallery_scope'])<=set(catalog)
assert len(cards)==sum(i not in g0 or g0[i]!=g[i] for i in g)
assert set(cards)=={x['id']for x in g.values() if x['id'].startswith('ordinary:')}
assert all((t not in g or t not in block) for t in pic)
assert set(g0)<=set(g) and set(s0)<=set(s)
assert all(g[k]==v for k,v in g0.items() if v['mode']=='motion')
assert all(s[k]==v for k,v in s0.items() if v['mode']=='motion')
contract=(c/'contract.gd').read_text(encoding='utf8');surface=(c/'surface.gd').read_text(encoding='utf8')
for filename in ['surface.gd','lids.json','links.json']:assert sha(c/filename)in contract
assert sha(c/'paper.gdshader') in contract
for filename in ['basic.gdshader','custom.gdshader','paired.gdshader','soft_lids.gdshader']:assert sha(c/filename)in surface
assert set(re.findall(r'(\d+):true',contract.split('const USES := ')[1]))==set(s)
assert all(len(q.read_bytes())<1048576 for q in (c/'lids.json',c/'links.json'))
gallery_meta={}
for k,r in g.items():
 if r==g0.get(k):continue
 a=pic[k]
 assert all(live['gallery_scope'][k][key]==a[key]for key in ('label','routes','sources','visits','gates'))
 assert r['image']==a['image'] and r['kind']==a['kind']
 assert r['id']=='ordinary:'+a['image']['sha256']
 q=cards[r['id']]
 assert q['size']==a['image']['size'] and q['sha256']==a['image']['sha256']
 if k in g0:
  assert q['legacy']==g0[k]['id']and q['legacy_sha']==idx[q['legacy']]['sha256']
  assert len(q['people'])==len(idx[q['legacy']]['people'])
  for p1,p2 in zip(q['people'],idx[q['legacy']]['people']):
   assert {u:v for u,v in p1.items() if u!='eyes'}=={u:v for u,v in p2.items() if u!='eyes'}
 count=sum(len(p['eyes'])for p in q['people'])
 assert count==len(q['finish']) and (count>0)==(r['mode']=='motion')
 assert bool(q.get('paired'))+bool(q.get('soft'))==int(count>0)
 gallery_meta[k]=dict(label=a['label'],eye_count=count,people=[j for j,p in enumerate(q['people'])if p.get('eyes')],coat=any(p.get('coat') for p in q['people']),engine='paired' if q.get('paired') else 'soft' if q.get('soft') else 'breath')
pairs_seen=[];spans=[];opaque=0
for i,j in m['items'].items():
 if not j.get('donor'):continue
 v=j['donor'];d=v['id'];e=cards[g[i]['id']]['paired']
 assert d in catalog and i in catalog and pic[i]['image']['sha256']==v['current_sha'] and pic[d]['image']['sha256']==v['source_sha']
 assert d!=i and i not in block and d not in block and d in age['all_ages_gallery_entries']
 assert d not in json.dumps(cards) and v['source_sha'] not in json.dumps(e)
 pos=e['offset'];n=e['bytes'];x,y,w,h=e['region'];spans.append((pos,pos+n))
 raw=pixels[pos:pos+n];assert len(raw)==w*h*4==n and digest(raw)==e['digest']
 arr=np.frombuffer(raw,dtype=np.uint8).reshape((h,w,4));mask=arr[:,:,3]>0
 approved=np.asarray(gallery(d))[y:y+h,x:x+w]
 assert np.array_equal(arr[mask,:3],approved[mask]) and not np.any(arr[~mask,:3])
 area=np.zeros((h,w),bool);yy,xx=np.mgrid[y:y+h,x:x+w]
 for face in v['region']:
  poly=face['polygon'];inside=np.zeros_like(area)
  for (a1,b1),(a2,b2)in zip(poly,poly[1:]+poly[:1]):
   if b1!=b2:inside^=((b1>yy+.5)!=(b2>yy+.5))&(xx+.5<a1+(yy+.5-b1)*(a2-a1)/(b2-b1))
  area|=inside
 assert not np.any(mask & ~area)
 n=int(mask.sum());opaque+=n
 pairs_seen.append(dict(label=pic[i]['label'],ordinary=i,official_sha=pic[i]['image']['sha256'],part_source=d,donor_label=pic[d]['label'],donor_sha=v['source_sha'],retained_pixels=n,part_sha=e['digest'],both_all_ages=True,prior_gate_hold=ng.get(i,{}).get('eye')=='explicit_hold'))
spans.sort();assert spans[0][0]==0 and spans[-1][1]==len(pixels) and all(z[1]==r[0]for z,r in zip(spans,spans[1:]))
by_use={};story_seen=[]
for i,row in catalog.items():
 for q in row['calls']:
  key=q['request']['use_id']
  if key is not None and str(key)in s and s[str(key)]!=s0.get(str(key)):
   assert str(key)not in by_use;by_use[str(key)]=(i,q)
for k,r in s.items():
 if r==s0.get(k):continue
 i,q=by_use[k];req=q['request'];dest=original_call(q,i)
 assert isinstance(dest,Path)and not q['rated_script'] and q['native']==i
 assert str(req['use_id'])==k and req==r['request'] and q['raster']==r['size']and sha(dest)==q['part']==r['sha']
 assert g[i]['id']==r['id'] or (i in g0 and r['id']==g0[i]['id'])
 story_seen.append(dict(use_id=k,picture=i,label=pic[i]['label'],before=s0.get(k,{}).get('mode','still'),after=r['mode'],source=req['source'],scene=req['scene'],role=req['role'],part=r['sha']))
assert len(story_seen)==len(by_use)
def modes(sheet,original):
 return {before+'>'+after:count for (before,after),count in collections.Counter((original.get(k,{}).get('mode','still'),r['mode'])for k,r in sheet.items()).items()}
def table(name,rows):
 f=io.StringIO();wr=csv.DictWriter(f,fieldnames=rows[0].keys(),delimiter='\t',lineterminator='\n');wr.writeheader();wr.writerows(rows);put(out/name,f.getvalue().encode('utf-8-sig'))
table('普通调用变更.tsv',story_seen)
table('同构图眼区来源.tsv',pairs_seen)

SOFT="r09"
def records(folder,names):
 return [W.parent/folder/(n+'.json')for n in names.split()]
inputs=records('cg01','01 02 03 04 05 legacy')+records('cg02','02 03 04 05 legacy')+records('cg04','01 02 03 05 06 07')+[W/'focal.json',W/'prior.json']
entries={q['id']:q for path in inputs for q in read(path)}
c0=W.parent/'reviews/c0/普通CG缺口初审.tsv'
byid={t['鉴赏身份']:t for t in tsv(c0)};assert len(byid)==204 and set(byid)==set(catalog)-set(g0)
held02=W.parent/'cg02/候选与保留.tsv';notes={t['图库键']:t['资格说明']for t in tsv(held02)}
notes.update({i:q.get('note','')for i,q in entries.items()})
specific={'ASU64':'仅第一人双眼，另一人眼角接近发丝，保持原眼。','YY_08':'单眼外侧与发丝重叠，鉴赏维持原呼吸，剧情旧动效保留。','KOB28':'同位眼睑根部在过渡中出现单独暗片，维持旧呼吸。','ASU53':'前景原闭，后景小脸上睑与刘海交叠，过渡有重边，保留服饰轻动。','ASU08A':'闭合外侧紧贴头发的睫尾无法干净收束，保留原眼，仅动白袖。','AI_34':'左上亚衣双眼，右下人物仅保留衣料轻动，避免外眼角截发。','HIY03':'原图眯眼、睑缝短，保留原眼态。','XX_61':'群像身份待核，维持原图。','XX_66':'身份待核且外眼角与泪痕重合，维持原图。','NAR25':'现有闭眼差分附加情绪线，不用于眨眼，沿用原呼吸。'}
oldstatus={k['id']:k for k in read(out/'stock-evidence.json')}
extra=[]
def classify(q):
 key=q['request']['use_id']
 if str(key) in s:return s[str(key)]['mode']
 if q['rated_script']:return 'rated_context'
 if q['request']['source']=='Prelude':return 'prelude'
 return 'still'
def summary(i,why,group):
 row=catalog[i];a=g.get(i,{});meta=gallery_meta.get(i,{})
 calls=row['calls'];cnt=collections.Counter(classify(q) for q in calls)
 label=pic[i]['label'];tag=meta.get('engine','')
 ids=' '.join([str(q['request']['use_id'])for q in calls if str(q['request']['use_id'])in s])
 return dict(分类=group,零基=byid.get(i,{}).get('零基',''),图号=label,鉴赏身份=i,鉴赏原动作=g0.get(i,{}).get('mode','still'),鉴赏现动作=a.get('mode','still'),新增方案=tag,可动眼数=meta.get('eye_count',0),保留呼吸=bool(meta.get('coat')) or a.get('mode')=='breath',剧情总调用=len(calls),剧情挂眼=cnt['motion'],剧情仅呼吸=cnt['breath'],仅前奏未接=cnt['prelude'],分级段未接=cnt['rated_context'],其他保留=cnt['still'],剧情已挂ID=ids,依据=specific.get(label,why))
for i,q in byid.items():
 assert q['图号']==pic[i]['label']and q['成品SHA256']==pic[i]['image']['sha256']
 extra.append(summary(i,notes.get(i) or q['原由'],q['复核分类']))
priority=[r for r in extra if r['分类']=='可见眼候选'];assert len(priority)==41
table('正脸41.tsv',priority);table('新增候选204.tsv',extra)
olds=[];stock=[]
for i,covrow in ng.items():
 key=pic[i]['label'];status=covrow['eye']
 if i in oldstatus:
  record=oldstatus[i];key0=g0[i]['id']
  past=[k for k,v in s0.items() if v['id']==key0 and v['mode']=='motion']
  if record['prior_review']:reason='身份仍有待核，不新增动作。'
  elif not record['gallery_preview']:reason='历史同源母版数值证据，未取得本幅实拍确认，不新增动作。'
  elif g[i]['mode']=='breath':reason='旧实拍中局部发丝、肤色或边缘覆盖不自然，保留原呼吸。'
  else:reason='按同一母版眼区复核，保留经实拍的人物，其他人沿用原眼态。'
  stock.append(dict(图号=key,鉴赏身份=i,母版审计=record['approved_master'],原图预览=record['gallery_preview'],历史路径=record['receipt'],未确认出镜人=bool(record['prior_review']),原剧情已有眼动ID=' '.join(past),原剧情已有眼动=bool(past),原图已采过渡帧=key in stock_set,现鉴赏=g[i]['mode'],保留人物索引=','.join(map(str,gallery_meta.get(i,{}).get('people',[]))),说明=reason))
 elif status=='sd_fixed':reason='低分辨率构图登记为固定表情，保持旧呼吸。'
 elif status=='explicit_hold' and g[i]['mode']=='motion':reason='同级原画眼区离线核准。未引用旧辅助图，见同构图眼区来源表。'
 else:reason=notes.get(i,'保留原动作。')
 olds.append(summary(i,reason,status))
assert len(olds)==101 and len(stock)==39
table('原无眨眼101.tsv',olds);table('原眼区39.tsv',stock)
snapshot={k:dict(collections.Counter(x['mode']for x in live[k].values())) for k in ['story','gallery']}
assert snapshot==m['summary']
sources={p.relative_to(R).as_posix():sha(p) for p in [builder,c0,held02,out/'manifest.json',out/'stock.json',out/'boxes.json',out/'stock-boxes.json',out/'stock-evidence.json']}
def split_stats(links):
 scenarios=links['story']
 result=collections.Counter();calls=collections.Counter();scope=collections.Counter()
 for i,rec in catalog.items():
  if not rec['calls']:continue
  modes=[scenarios.get(str(v['request']['use_id']),{}).get('mode','still')for v in rec['calls']]
  result['motion' if 'motion'in modes else 'breath'if 'breath'in modes else 'still']+=1
  calls.update(modes)
  scope['none'if all(v=='still'for v in modes)else 'partial'if 'still'in modes else 'full']+=1
 assert sum(result.values())==432 and sum(calls.values())==913
 return dict(story_by_picture=dict(result),story_by_use=dict(calls),coverage=dict(scope))
def by_group(rows):
 return dict(count=len(rows),gallery=dict(collections.Counter(q['鉴赏现动作']for q in rows)),story_active_pictures=sum(q['剧情挂眼']+q['剧情仅呼吸']>0 for q in rows),story_eye_pictures=sum(q['剧情挂眼']>0 for q in rows),story_eye_uses=sum(q['剧情挂眼']for q in rows),story_breath_uses=sum(q['剧情仅呼吸']for q in rows))
aggregate={'before':split_stats(links),'after':split_stats(live),'c0_41':by_group(priority),'legacy_101':by_group(olds),'outside_204':by_group(extra)}
for key in ('registered','aliases'):
 assert key in read(out/'stock.json')
for root,shaders in [('legacy-eyes/r05',['basic','custom','paper']),('eyefit/'+SOFT,['soft_lids'])]:
 for shader in shaders:
  file='motion/events/'+shader+'.gdshader'
  assert sha(W.parent/root/'project'/file)==sha(out/'project'/file)
for key in ['basic.gdshader','custom.gdshader','paper.gdshader','paired.gdshader','soft_lids.gdshader']:
 source=(c/key).read_text(encoding='utf8')
 baseline=txt(key if key in ['basic.gdshader','custom.gdshader','paper.gdshader'] else 'basic.gdshader')
 # Compare the vertex body, not the fragment shader responsible for blinking.
 vert=lambda s:s.split('void vertex()',1)[1].split('\n}',1)[0]
 assert vert(source)==vert(baseline),key
metrics=dict(aggregate=aggregate,formal_scope='candidate, not installed',base=sha(pack),sources=sources,registered=snapshot,changes={key:modes(live[key],links[key])for key in ['gallery','story']},pictures=gallery_meta,priority_modes=dict(collections.Counter(q['鉴赏现动作'] for q in priority)),priority_in_story=sum(bool(q['剧情挂眼']+q['剧情仅呼吸'])for q in priority),extra_in_story=sum(bool(q['剧情挂眼']+q['剧情仅呼吸'])for q in extra),prior_unphotographed=dict(collections.Counter((str(q['未确认出镜人'])+':'+str(q['原剧情已有眼动'])) for q in stock if not q['原图预览'])),paired_count=len(pairs_seen),paired_opaque=opaque,paired_raw_length=len(pixels),rechecked_calls=len(story_seen),old_active_unchanged=True,photo_sources='See the documented test versions separately')
put(out/'selftest.json',payload(metrics))
print(metrics['changes'],metrics['priority_modes'],metrics['priority_in_story'],metrics['extra_in_story'],len(pairs_seen),opaque,metrics['prior_unphotographed'])

a0=read(W/'r02/project/motion/events/lids.json')
assert read(W/'r02/project/motion/events/links.json')==live
assert {q['group']for k,q in cards.items()if a0[k]!=q}=={'AI_06A','MIY05'}
for sid,q in cards.items():
 if a0[sid]!=q:
  a=copy.deepcopy(q);a['paired']['digest']=a0[sid]['paired']['digest']
  assert a0[sid]==a
assert {q['group']for q in cards.values()if q.get('paired') for p in q['people'] for e in p['eyes'] if e['shade'][0]<-.20}=={'KOB71A'}
