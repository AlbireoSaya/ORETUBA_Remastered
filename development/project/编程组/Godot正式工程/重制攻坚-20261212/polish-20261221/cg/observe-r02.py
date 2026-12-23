"""Check on-screen iris stability, intermediate lash movement, and reopen parity from 04's signed captures."""
from pathlib import Path
W=Path(__file__).resolve().parent
exec(compile((W/'build-r02.py').read_text(encoding='utf8').split('def pieces(s):')[0],str(W/'build-r02.py'),'exec'),globals())
def inspect_observation(V,run):
 root=Temp.parent/'qa'/run;qr=read(root/'lids/result.json');rec=read(root/'complete.json')
 assert qr['ok']and qr['all_ages']and not qr['errors']
 assert rec['receipt']['result.json']==sha(root/'lids/result.json')
 live=read(W/V/'project/motion/events/links.json');cards=read(W/V/'project/motion/events/lids.json')
 data={}
 for label,z in qr['samples'].items():
  if z['name']not in cards or not cards[z['name']].get('paired'):continue
  q=cards[z['name']];eg=live['gallery'][z['id']]
  assert eg['id']==z['name']and label==q['group']
  assert z['return']==z['open']and z['r68']==z['p68']and z['r17']==z['p17']
  u,v,sw,sh,W0,H0=z['geometry']
  assert q['size']==[W0,H0]
  ids=[e for p in q['people']for e in p['eyes']]
  assert len(ids)==len(z['eyes'])
  checks=[]
  for n,(e,sample)in enumerate(zip(ids,z['eyes'])):
   photo=root/'lids'/(label+'-eye%02d.png'%(n+1))
   assert sha(photo)==rec['receipt'][photo.name]
   x0,y0,w,h=sample['box'];op=np.asarray(Image.open(photo).convert('RGB'),np.int16)
   assert op.shape==(h*3,w*4,3)
   ims=op.reshape(3,h,4,w,3).transpose(0,2,1,3,4).reshape(12,h,w,3)
   assert np.array_equal(ims[5],ims[10])and np.array_equal(ims[2],ims[11])
   X,Y,C,D=eg['rect'];yy,xx=np.mgrid[y0:y0+h,x0:x0+w]
   a,b=e['origin'];rx,ry=e.get('metric',[1,1])
   dx=((xx+.5-u)/sw*C+X-a)*rx;dy=((yy+.5-v)/sh*D+Y-b)*ry
   co=math.cos(e['angle']);si=math.sin(e['angle']);x=dx*co+dy*si;y=dy*co-dx*si
   top,line,bottom,tip=[np.interp(x,e['knots'],c)for c in zip(*e['line'])]
   ink=e['weight'];f=ims.astype(float).mean(-1)
   # Identify isolated dark or light points using both endpoints as the known
   # high-frequency detail envelope. The metric is diagnostic, never a substitute for sight.
   dc=np.minimum.reduce([np.roll(np.roll(f,j,1),k,2)for j,k in [(1,0),(-1,0),(0,-1),(0,1)]])
   spark=np.maximum(0,dc-f)
   interior=[];trace=[];noise=[]
   for j,phase in enumerate([0,.08,.17,.32,.5,.68,.8,.89,.95,1]):
    moving=top+(line-top)*phase;yy1=bottom+(line-bottom)*phase**2
    mid=(y>=moving+ink*1.55)&(y<=yy1-ink*.60)&(tip>ink*1.30)
    if j in (1,2,3,4) and mid.any():
     d=abs(ims[j][mid]-ims[0][mid]).max(-1)
     interior.append([int(mid.sum()),int((d>2).sum()),int(d.max())])
    band=(abs(y-moving)<ink*.70)&(tip>ink*.76)
    if band.any():trace.append(round(float(np.mean(f[j][band]<136)),3))
    foot=(y>moving+ink*.7)&(y<line+2.6*ink)&(tip>-.75*ink)
    noise.append(int(np.sum(foot & (spark[j]>62) & (spark[0]<20) & (spark[9]<20))))
   checks.append(dict(photo=photo.name,sha=sha(photo),opening_pixels=interior,ink_fraction=trace,single_pixel_dark_points=noise,repeat_equal=True))
  data[label]=checks
 return dict(version=V,source=run,receipt=sha(root/'complete.json'),data=data)

target=W/'r02'
def candidate(v):
 return read(W/v/'project/motion/events/lids.json'),read(W/v/'project/motion/events/links.json'),(W/v/'project/motion/events/lids.bin').read_bytes()
def raw_lookup(blob,q):
 return blob[q['offset']:q['offset']+q['bytes']]
cards,active,blob=candidate('r02')
latest={}
observations=[]
for label,run in [('r02','finish02')]:
 if not (Temp.parent/'qa'/run/'complete.json').exists():continue
 events=inspect_observation(label,run)
 q0,s0,b0=candidate(label)
 observations.append(dict(version=label,run=run,receipt=events['receipt']))
 for key,eyes in events['data'].items():
  ids=[i for i,rec in cards.items() if rec['group']==key and 'paired'in rec]
  if not ids:continue
  assert len(ids)==1
  sid=ids[0]
  if sid not in q0:continue
  if cards[sid]!=q0[sid] or raw_lookup(blob,cards[sid]['paired'])!=raw_lookup(b0,q0[sid]['paired']):continue
  if sha(W/label/'project/motion/events/paired.gdshader')!=sha(target/'project/motion/events/paired.gdshader'):
   raise AssertionError('paired shader changed after capture')
  latest[key]=dict(source=run,eyes=eyes)
assert set(latest)=={x['group']for x in cards.values()if x.get('paired')}
q=[e for x in latest.values() for e in x['eyes']]
values=[v for e in q for v in e['opening_pixels']]
stats=dict(plates=len(latest),eyes=len(q),aperture_samples=sum(t[0]for t in values),delta_above_two=sum(t[1]for t in values),largest_delta=max(t[2]for t in values),new_dark_points=sum(sum(e['single_pixel_dark_points'])for e in q),reopen_matches=all(e['repeat_equal']for e in q))
def similar_host(v):
 def surface(path):
  tx=(W/path/'project/motion/events/surface.gd').read_text(encoding='utf8')
  return re.sub(r'[0-9a-f]{64}','',tx)
 assert surface(v)==surface('r02')
 for path in ('motion/events.gd','motion/events/soft_lids.gdshader'):
  assert sha(W/v/'project'/path)==sha(target/'project'/path)
capture={}
baseline={}
sources={}
for version,folder,run in [('preview12','sample12','dense12'),('preview13','sample13','dense13'),('r02','polish02','finish02')]:
 qr=Temp.parent/'qa'/run
 ob=read(qr/'lids/result.json')
 receipt=read(qr/'complete.json')
 session=read(qr/'run.json')
 rel=Temp.parent/'release'/folder
 assert session['pack']==sha(rel/'Wingless.pck') and session['delta']==sha(rel/'delta.json')
 pck=parse((rel/'Wingless.pck').read_bytes())
 for filename,sign in read(W/version/'manifest.json')['delta'].items():
  assert digest(pck[filename])==sign['new']
 del pck
 assert ob['all_ages'] and ob['ok'] and not ob['errors']
 assert receipt['run']==sha(qr/'run.json') and receipt['receipt']['result.json']==sha(qr/'lids/result.json') and receipt['exit']==0
 a0,a1,b1=candidate(version)
 similar_host(version)
 sources[run]=dict(complete=sha(qr/'complete.json'),manifest=sha(W/version/'manifest.json'),version=version,pack=session['pack'],file_count=len(ob['samples']))
 for key,z in ob['samples'].items():
  sid=z['name'];item=z['id']
  if sid not in cards:
   if version!='r02':continue
   assert sid in idx and sid==active['gallery'][item]['id'] and active['gallery'][item]['mode']=='motion'
  elif not cards[sid].get('finish') or a0.get(sid)!=cards[sid]:continue
  elif version!='r02' and not cards[sid].get('soft'):continue
  assert sid==active['gallery'][item]['id'] and active['gallery'][item]==a1['gallery'][item]
  assert z['open']==z['return']and z['r68']==z['p68']and z['r17']==z['p17']
  assert z['motion_changes']and ob['checks'][key]
  if sid in cards:assert len(z['eyes'])==len(cards[sid]['finish'])
  for n,eye in enumerate(z['eyes'],1):
   fn=key+'-eye%02d.png'%n
   assert receipt['receipt'][fn]==sha(qr/'lids'/fn)
   assert eye['changed'] and len(eye['sha'])==12 and eye['sha'][5]==eye['sha'][10] and eye['sha'][2]==eye['sha'][11]
  (capture if sid in cards else baseline)[key]=dict(run=run,eyes=len(z['eyes']),same_card=True)
expected={q['group']for q in cards.values()if q['finish']}
assert set(capture)==expected,expected-set(capture)
stats.update(all_added_plates=len(capture),all_added_eyes=sum(v['eyes']for v in capture.values()),legacy_sample=len(baseline),legacy_eyes=sum(v['eyes']for v in baseline.values()),all_return_equal=True,provenance=dict(collections.Counter(u['run']for u in capture.values())))
print(stats)
put(target/'observed.json',payload(dict(summary=stats,proof=sources,items=latest,legacy=baseline,added=capture)))
