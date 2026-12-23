"""Expand the head window only on measured, opaque same-pose art. Outputs data, not rasters."""
from pathlib import Path
import sys
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]/'all-cast'))
from measure import *
tmp=z.parent/'runtime2'
ev=j(tmp/'np-proof.json')
plans=j(tmp/'np.json')
for op in plans:
 key=op['asset_key'];e=ev[key];p=op['parts'][0]
 if e['full']:continue
 c=e['candidate'];target=hist[c['name'].removesuffix('.png')]
 L=image(certified(target),orig.get(('NP',target['asset_key']),{}).get('rgba_sha256'))
 raw=image(npfile({'原始资源键':key}),orig['NP',key]['rgba_sha256'])
 sc,tx,ty=c['tr'];dx,dy=c['shift'];tx+=sc*dx;ty+=sc*dy
 x,y,w,h=e['dst']
 for over in [[67,112,67,68],[49,80,49,45],[30,35,30,35],[18,18,18,18],[0,0,0,0]]:
  left,above,right,below=over
  l=max(x-left,math.ceil((1-tx)/sc));t=max(y-above,math.ceil((1-ty)/sc));r=min(x+w+right,math.floor((1279-tx)/sc));b=min(y+h+below,math.floor((719-ty)/sc))
  src=[2*(l*sc+tx),2*(t*sc+ty),2*(r-l)*sc,2*(b-t)*sc]
  xx,yy=npy.meshgrid(npy.arange(l,r),npy.arange(t,b));av=raw[t:b,l:r].reshape([-1,4])
  bv=sample(L,(xx.ravel()+.5)*sc+tx,(yy.ravel()+.5)*sc+ty)
  both=(av[:,3]>=249)&(bv[:,3]>=249)
  delta=npy.abs(bv[both,:3]-av[both,:3])
  err=delta.mean();tail=npy.mean(delta.mean(axis=1)>40)
  if err<=6.7 and tail<.015:break
 if (err>6.7 or tail>=.015):raise RuntimeError((key,err,tail))
 bands=[min(40,x-l+6),min(40,y-t+6),min(40,r-x-w+6),min(46,b-y-h+6)]
 assert min(bands)>=4
 e['extension']=dict(over=over,bands=bands,mae=round(float(err),4),over40=round(float(tail),5),interior=int(both.sum()))
 p.update(dst=[l,t,r-l,b-t],src=[round(v,5)for v in src],bands=bands,solid_only=True,feather=min(bands))
print(Counter(tuple(e['extension']['over'])for e in ev.values()if not e['full']))
for path,payload in [(tmp/'np-finish.json',plans),(tmp/'np-evidence.json',ev)]:path.write_text(compact(payload),encoding='utf8')
