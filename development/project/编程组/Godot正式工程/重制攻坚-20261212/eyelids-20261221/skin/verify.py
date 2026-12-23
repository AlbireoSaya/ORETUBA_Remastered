"""Validate the emitted raw crops and their mapping in the merged overlay.
No graphics engine is started here. Observations in observe.py come from the
separate, guarded game run. Usage: python -B verify.py r06 r05
"""
from atlas import *
from build import gen
from collections import Counter

def read(path):return json.loads(path.read_bytes())
def digest(data):return hashlib.sha256(data).hexdigest()
def verify(package,merged):
 local=D/package;whole=D.parent/'integration'/merged
 m=read(local/'manifest.json')
 events='project/motion/events'
 a=local/events;b=whole/events
 for path in [local/'patch.json',*a.glob('*')]:
  assert digest(path.read_bytes())==m[path.name]
 for key in ['basic','custom','paper']:
  filename=key+'.gdshader'
  assert gen(key)==(a/filename).read_bytes()==(b/filename).read_bytes()
 maps=read(local/'patch.json')
 cards=read(b/'index.json')['items']|read(b/'lids.json')
 blob=(a/'iris.bin').read_bytes();integrated=(b/'iris.bin').read_bytes()
 report=[]
 actual=list(cases())
 assert {r['card']for r in actual}==set(maps)
 active=0
 for r in actual:
  s=r['slot'];k=r['card'];q=maps[k];target=cards[k]
  assert target['iris_slot']==s
  v=target['iris_patch']
  for z in ('bytes','digest','rect','region','size'):assert v[z]==q[z]
  part=blob[q['offset']:q['offset']+q['bytes']]
  assert part==integrated[v['offset']:v['offset']+v['bytes']]
  assert len(part)==q['bytes'] and digest(part)==q['digest']
  x,y,w,h=q['region'];width,height=q['size']
  assert width>0 and height>0 and w*h*4==q['bytes']
  if s in (491,492):
   assert h%2==0
   h//=2
  assert 0<=x<x+w<=width and 0<=y<y+h<=height
  patch=np.frombuffer(part,'uint8')[:w*h*4].reshape(h,w,4)
  alpha=patch[:,:,3]
  assert np.isin(alpha,[0,255]).all()
  count=int(np.count_nonzero(alpha))
  assert count>0
  active+=count
  sizes=[]
  for e in eyes(r):
   l,t,sw,sh=box(r,e)
   u=max(l-x,0);v=max(t-y,0)
   n=int(np.count_nonzero(alpha[v:min(h,t+sh-y),u:min(w,l+sw-x)]))
   assert n>0
   sizes.append(n)
  report.append(dict(slot=s,card=k,story_override='story'in r,eyes=len(sizes),active=count,per_eye=sizes,digest=q['digest']))
 summary=dict(local=package,merged=merged,iris_sha256=m['iris.bin'],full_sha256=digest(integrated),cards=len(report),distinct=len({r['digest']for r in report}),eye_bindings=sum(r['eyes']for r in report),nonzero=active,bytes=len(blob))
 out=D/('verified-'+package+'-'+merged+'.json')
 encoded=json.dumps(dict(summary=summary,entries=report),ensure_ascii=False,indent=1)
 if out.exists():assert out.read_text('utf8')==encoded
 else:out.write_text(encoded,encoding='utf8')
 print(summary)
if __name__=='__main__':verify(*sys.argv[1:])
