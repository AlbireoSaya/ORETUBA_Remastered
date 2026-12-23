"""Cross-check real gallery breath captures against the signed motion lattice."""
import sys,hashlib,math,csv,io
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from views import *
import numpy as np
from collections import Counter
load=lambda p:json.loads(p.read_bytes())
L=load(P/'cg/r03/project/motion/events/links.json')
I=load(T/'index.json')['items']|load(P/'cg/r03/project/motion/events/lids.json')
captures=T.parent/'qa/breath/lids'
meta=load(captures/'result.json')
assert meta['ok'] and meta['all_ages'] and not meta['errors'] and all(meta['checks'].values())
assert meta['pin']=='99b4395f9d87953b50d47e4ba94818846b1002738d086edcd49bd54ffe4d249d'
by_id={v['id']:(key,v)for key,v in meta['samples'].items()}
assert by_id.keys()==L['gallery'].keys() and len(by_id)==280
def smooth(lo,hi,v):
 f=np.clip((v-lo)/(hi-lo),0.,1.);return f*f*(3.-2.*f)
def pair(x,y):
 return np.stack(np.broadcast_arrays(x,y),-1)
def mul(u,w):return u*w[...,None]
def evaluate(entry):
 card=I[entry['id']];o=np.array(entry['rect'][:2]);size=np.array(entry['rect'][2:])
 u,v=np.meshgrid(np.linspace(0,1,161),np.linspace(0,1,121));uv=pair(u,v);p=o+uv*size
 delta=np.zeros_like(p)
 for actor in card['people']:
  assert actor['period']>0 and math.isfinite(actor['phase']) and actor['gain']>=0
  if actor['gain']==0:continue
  up=np.array(actor['axis'],float);up/=np.linalg.norm(up);side=np.array([-up[1],up[0]])
  weights=[];hair=np.zeros_like(p)
  for part in ['head','coat','arm','lock','pin']:
   w=np.zeros_like(u)
   for x,y,rx,ry,angle,g,f in actor.get(part,[]):
    assert rx>0 and ry>0 and f<1
    a=math.radians(angle);c=math.cos(a);s=math.sin(a)
    b=(p[...,0]-x)*c+(p[...,1]-y)*s;q=-(p[...,0]-x)*s+(p[...,1]-y)*c
    wt=g*(1.-smooth(f,1.,np.hypot(b/rx,q/ry)))
    if part=='lock':
     n=np.array([s,-c]);n*=(-1 if n[0]<-.0001 else 1)
     hair[wt>w]=mul(-.34*n,wt)[wt>w]
    w=np.maximum(w,wt)
   weights.append(w)
  h,coat,arm,lock,pin=weights;free=1-pin
  for a,b,z,w in actor.get('cuts',[]):free*=smooth(z,z+w,p[...,0]*a+p[...,1]*b)
  spread=np.clip(((p-np.array(actor['neck']))*side).sum(-1)/133,-1.,1.)
  lift=mul(up,3.52+actor['bias']*spread)+mul(side,spread*1.02)
  neck=up*2.65+side*.78*actor['bias'];hand=up*1.86+side*.27*actor['bias']
  body=mul(lift,coat*(1-h)*(1-arm))+mul(neck,h)+mul(hand,arm*(1-h))
  delta+=mul(body+hair,free*actor['gain'])
 delta*=smooth(0.,np.array([63.,65.]),np.minimum(uv,1-uv)*size)*.15
 lengths=np.linalg.norm(delta,axis=-1)
 peak=lengths.max()
 assert np.isfinite(peak)
 grads=[np.linalg.norm(np.diff(delta,axis=j),axis=2).max()/(size[1-j]/[120,160][j]) for j in (0,1)]
 assert max(grads)<.5
 return dict(max_displacement=round(float(peak),5),largest_step_ratio=round(float(max(grads)),5),moving_vertices=int((lengths>.001).sum()))
by_key={};checks=[];story_count=0
for r in data:
 if not r['card']:continue
 i=r['row']['id'];g=L['gallery'][i];name,m=by_id[i];d=r['detail']
 assert m['name']==g['id'] and m['mode']==g['mode'] and m['source']==g['image']['sha256']==r['row']['image']['sha256']
 assert meta['titles'][i]==r['title']
 assert m['changed']==(m['frames'][0]['digest']!=m['frames'][1]['digest'])
 if m['mode']=='breath':assert m['fixed'] and m['lock0']==m['lock1']
 for k,frame in enumerate(m['frames']):
  assert len(frame['channels'])==len(d['people'])
  assert all(ch['closure']==0 and ch['shoulder']==ch['arm']==ch['neck']==2*k-1 for ch in frame['channels'])
 def measure(a):
  key=(a['id'],tuple(a['rect']))
  if key not in by_key:by_key[key]=evaluate(a)
  return by_key[key]
 q=measure(g)
 assert m['changed']==(q['moving_vertices']>0),(name,q)
 calls=[]
 for c in r['calls']:
  a=c['active']
  if not a:continue
  uid=c['request']['use_id'];story_count+=1
  assert L['story'][str(uid)]==a and a['request']==c['request']
  assert (a['sha']==c['part']and a['size']==c['raster']) or uid==82595
  s=measure(a)
  calls.append(dict(uid=uid,mode=a['mode'],same_geometry=g['id']==a['id'] and g['rect']==a['rect'],**s))
 checks.append(dict(slot=r['slot'],title=r['title'],label=name,picture=i,mode=g['mode'],eyes=sum(len(p['eyes'])for p in d['people']),test=m['changed'],**q,calls=calls))
assert story_count==510
print('registered',len(checks),'calls',story_count,'unique geometry',len(by_key),'changed',sum(c['test']for c in checks),'fixed',sum(c['mode']=='breath' for c in checks))
print('peak',max(c['max_displacement']for c in by_key.values()),'step',max(c['largest_step_ratio']for c in by_key.values()))
print('still',[(c['slot'],c['label'])for c in checks if not c['test']])
print('by mode',Counter((c['mode'],c['test'])for c in checks))
payload=dict(pin=meta['pin'],source=hashlib.sha256((captures/'result.json').read_bytes()).hexdigest(),geometry=len(by_key),story=story_count,checks=checks)
output=W/'breathing.json'
blob=(json.dumps(payload,ensure_ascii=False,indent=1)+'\n').encode()
if '--emit'in sys.argv and not output.exists():output.write_bytes(blob)
assert output.read_bytes()==blob

