"""Screen-space checks for the open eye of Asuka 19, both personnel in 17 and their baseline artwork."""
import hashlib,json,math,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from views import *
import numpy as np
version,kind=sys.argv[1:3]
load=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
folder=W/version;root=folder/'project/motion/events'

assert kind in ('gallery','story')
story_capture=kind=='story'
qa=T.parent/'qa'
proof=qa/(kind+version[1:]+'.json')
chain=load(proof)
delta=load(T.parent/'release'/('eyelids'+version[1:])/'delta.json')
assert chain['kind']==kind and chain['pack']==delta['pck'] and delta['manifest']==sha(folder/'manifest.json')
idx=load(root/'index.json')['items']|load(root/'lids.json')
L=load(root/'links.json')
details={}
samples={}
for label,use in [('ASU07',9285),('ASU07A',9287),('ASU07B',9309),('ASU09',11527)]:
 name=label+'_'+str(use) if story_capture else label
 row=next(r for r in data if r['row']['label']==label and r['target'])
 key=str(use)if story_capture else row['row']['id']
 q=chain['records'][key]
 assert q['tag']==name and q['label']==label and q['mode']=='motion'
 job=q['job']
 d=qa/job/'lids'
 pack=load(d/'result.json')
 guard=load(d.parent/'complete.json')
 assert pack['profile']=='cleared'and pack['all_ages']and pack['ok']and not pack['errors']and all(pack['checks'].values())
 assert sha(d.parent/'complete.json')==chain['jobs'][job]['receipt']and guard['receipt']['result.json']==sha(d/'result.json')
 assert chain['jobs'][job]['pack']==pack['pin']==load(W.parent/'qa'/(job+'.json'))['pck']
 a=pack['samples'][name]
 assert a['id']==row['row']['id']and q['owners']==a['owners']and q['sha']==a['source']
 samples[name]=dict(job=job,pack=pack['pin'],receipt=chain['jobs'][job]['receipt'],reuse=q['evidence'])

 entry=L['story'][str(use)]if story_capture else L['gallery'][a['id']]
 assert a['source']==(entry['sha']if story_capture else entry['image']['sha256'])
 assert a['name']==entry['id'] and a['mode']=='motion' and a['owners']==([0,1]if label=='ASU09' else [0,0,1,1])
 assert a['open']==a['return'] and len({a['open'],a['half'],a['closed']})==3
 assert len(a['solo'])==2 and all(all(t['matches'])for t in a['solo'])
 actor=idx[entry['id']]
 eyes=[e for p in actor['people']for e in p['eyes']]
 assert len(a['eyes'])==len(eyes)
 x0,y0,sw,sh,iw,ih=a['geometry'];rx,ry,rw,rh=entry['rect']
 tests=[]
 for i,(e,t) in enumerate(zip(eyes,a['eyes'])):
  file=d/f'{name}-eye{i+1:02d}.png'
  assert guard['receipt'][file.name]==sha(file)
  arr=np.asarray(Image.open(file).convert('RGB'))
  x,y,w,h=t['box'];tiles=arr.reshape(3,h,4,w,3).transpose(0,2,1,3,4).reshape(12,h,w,3)
  assert np.array_equal(tiles[10],tiles[5]) and np.array_equal(tiles[11],tiles[2])
  Y,X=np.mgrid[y:y+h,x:x+w]+.5
  xx=(rx+(X-x0)/sw*rw-e['origin'][0])*e['metric'][0]/e['factor']
  yy=(ry+(Y-y0)/sh*rh-e['origin'][1])*e['metric'][1]/e['factor']
  sa=math.sin(e['angle']);ca=math.cos(e['angle']);u=xx*ca+yy*sa;v=yy*ca-xx*sa
  b=np.asarray(e['line']);knots=e['knots']
  a0,a1,a2,a3=[np.interp(u,knots,b[:,j]) for j in range(4)]
  center=(e['lo']+e['hi'])*.5;half=(e['hi']-e['lo'])*.5
  middle=(abs(u-center)<half*.29)
  depth=(v-a0)/np.maximum(a2-a0,1)
  metrics=[]
  for j,low,hi in [(1,.37,.74),(2,.39,.71),(3,.41,.63),(4,.44,.51)]:
   sel=middle&(depth>low)&(depth<hi)
   diff=np.any(tiles[j]!=tiles[0],axis=-1)
   metrics.append([int(sel.sum()),int(np.sum(sel&diff))])
  assert all(q>0 and r==0 for q,r in metrics), (name,i,metrics)
  print(name,i,metrics)
  tests.append(dict(file=file.name,sha=sha(file),sample_count_and_differences=metrics))
 details[name]=dict(owners=a['owners'],solo=a['solo'],eyes=tests)

out=dict(pack=chain['pack'],coverage=sha(proof),sources=samples,details=details)
print(kind,'stationary',sum(x[0] for v in details.values()for z in v['eyes']for x in z['sample_count_and_differences']),sorted(set(v['job']for v in samples.values())))
if '--emit'in sys.argv:
 dest=folder/('asuka-'+kind+'-coverage.json')
 if not dest.exists():
  with dest.open('x',encoding='utf8')as f:json.dump(out,f,ensure_ascii=False,indent=1)
 assert load(dest)==out
