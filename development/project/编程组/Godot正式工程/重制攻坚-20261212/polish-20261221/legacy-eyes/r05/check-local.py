"""Compare the final three local mask changes against r04 on the isolated eye captures."""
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
previous=js(P.parent/'r04/manifest.json')
assert [a['path']for a,b in zip(check['files'],previous['files'])if a!=b]==['motion/events/basic.gdshader','motion/events/custom.gdshader']
hits={}
for x,y,lo,hi in [(478.5,177.5,-54.,46.),(221.5,158.5,-44.,45.),(470.32058,151.03448,-142.,137.2)]:
 roots=[(r['label'],r['i']+1)for r in rows if math.dist(r['eye']['origin'],[x,y])<.07 and abs(r['eye']['lo']-lo)<.06 and abs(r['eye']['hi']-hi)<.06]
 assert len(roots)==1
 (n,i),=roots
 hits[f'{n}-eye{i:02d}']=[x,y,lo,hi]
assert set(hits)=={'XX_67-eye03','HIY14-eye02','HIY71-eye02'}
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
aa,_=load('dense13',previous);bb,pin=load(tag,check)
key='AI_07-eye02';assert key in bb
zero=[];changed={}
for n,(k,ph,b,v)in bb.items():
 old=aa[n];assert old[:3]==(k,ph,b)
 d=np.abs(old[3]-v).max(3)
 if d.any():
  _,y,x=d.nonzero();changed[n]=[int(x.min()),int(y.min()),int(x.max()),int(y.max())]
 else:zero.append(n)
assert len(zero)==23 and set(changed)==set(hits) and all(np.array_equal(aa[k][3][0],bb[k][3][0])for k in hits)
def lines(data):
 x=data['XX_67-eye03'][3][9,66:101,110:133,:]
 a=data['HIY14-eye02'][3][9,96:101,49:57,:]
 b=data['HIY14-eye02'][3][9,62:77,25:31,:]
 d=data['HIY71-eye02'][3][9,48:61,168:204,:]
 return dict(outer_cool=int(((x[:,:,0]-x[:,:,2])<16).sum()),dot_min_g=int(a[:,:,1].min()),corner_g_lt175=int((b[:,:,1]<175).sum()),pale_gt236=int((d[:,:,1]>236).sum()))
report=dict(match=hits,case=tag,pin=pin,changed=changed,same=sorted(zero),before=lines(aa),after=lines(bb))
if len(sys.argv)>2:
 edge=sys.argv[2]
 cc,pin2=load(edge,check)
 assert pin2==pin and len(cc)==14
 hist=runedge(edge);assert set(hist)==set(cc)
 report['edge']=[max(x[0]for x in hist.values())]+np.sum(list(hist.values()),0)[1:].tolist()
 assert report['edge'][1]==0
print(json.dumps(report,indent=1))
