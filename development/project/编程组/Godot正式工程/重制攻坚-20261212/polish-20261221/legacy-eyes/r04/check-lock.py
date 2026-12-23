"""Check the affected lock only, with the earlier dense11 eye captures as controls."""
from pathlib import Path
import sys
P=Path(__file__).resolve().parent
def setup():
 ns={'__file__':str(P.parent/'verify.py')}
 exec(compile((P.parent/'verify.py').read_text('utf8').split('def audit(case):')[0],ns['__file__'],'exec'),ns)
 return ns
globals().update({k:v for k,v in setup().items() if not k.startswith('__')})
tag=sys.argv[1]
check=js(P/'manifest.json')
previous=js(P.parent/'r03/manifest.json')
assert [a['path']for a,b in zip(check['files'],previous['files'])if a!=b]==['motion/events/basic.gdshader']
hits=[(r['label'],r['i']+1,j+1)for r in rows if math.dist(r['eye']['origin'],[246.,195.])<.05
 for j,f in enumerate(r['eye'].get('fringe',[]))if max(abs(a-b)for a,b in zip(f,[47.48,77.52,77.52,32.856]))<.06]
assert hits==[('AI_07',2,1)]
def load(case,manifest):
 d=base/case;res=js(d/'lids/result.json')
 assert res['ok'] and res['all_ages']and all(res['checks'].values())
 f=d/'host/Wingless.pck';assert sha(f)==res['pin']
 live=code(f)
 for m in manifest['files']:
  assert hashlib.sha256(live[m['path']].encode()).hexdigest()==m['sha']
  assert m['sha']in live['motion/events/contract' if 'paper' in m['path']else 'motion/events/surface']
 assert hashlib.sha256(live['motion/events/surface'].encode()).hexdigest() in live['motion/events/contract']
 out={}
 for n in allowed.intersection(res['samples']):
  a=res['samples'][n];assert a['open']==a['return']and a['motion_changes']
  for i,r in enumerate(a['eyes']):
   u,v,w,h=r['box'];name=f'{n}-eye{i+1:02d}'
   p=np.asarray(Image.open(d/'lids'/(name+'.png')).convert('RGBA'),dtype=np.uint8)
   t=p.reshape(3,h,4,w,4).transpose(0,2,1,3,4).reshape(12,h,w,4)
   assert [hashlib.sha256(x.tobytes()).hexdigest()for x in t]==r['sha']
   out[name]=(a['id'],a['phases_expected'],r['box'],t[:,:,:,:3].astype(np.int16))
 return out,res['pin']
aa,_=load('dense11',previous);bb,pin=load(tag,check)
key='AI_07-eye02';assert key in bb
zero=[];changed={}
for n,(k,ph,b,v)in bb.items():
 old=aa[n];assert old[:3]==(k,ph,b)
 d=np.abs(old[3]-v).max(3)
 if d.any():
  _,y,x=d.nonzero();changed[n]=[int(x.min()),int(y.min()),int(x.max()),int(y.max())]
 else:zero.append(n)
assert list(changed)==[key]and np.array_equal(aa[key][3][0],bb[key][3][0])
def ripples(x):
 # Adjacent opposite-sign returns of at least 12 luminance levels on both sides.
 a=x[9,37:77,137:175].mean(2)
 d=np.diff(a,axis=1)
 return [int(((d[:,1:]*d[:,:-1]<0)&(np.minimum(abs(d[:,1:]),abs(d[:,:-1]))>=s)).sum())for s in (12,24,40)]
print(json.dumps(dict(match=hits,case=tag,pin=pin,changed=changed,same=sorted(zero),before=ripples(aa[key][3]),after=ripples(bb[key][3])),indent=1))
