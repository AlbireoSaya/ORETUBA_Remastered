"""Inspect the bright pixels newly visible near the original top line. Diagnostic only."""
from pathlib import Path
import json,sys,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from views import *
import numpy as np
targets={195,196,197,201,464,469,470,476,477,491,492,537,546,547,550,552,575,576,579,1071}
lookup={r['row']['id']:r['slot']for r in data}
load=lambda p:json.loads(p.read_bytes())
def inspect(version,job):
 root=W/version/'project/motion/events'
 cards=load(root/'index.json')['items']|load(root/'lids.json')
 gallery=load(root/'links.json')['gallery']
 d=T.parent/'qa'/job/'lids'
 pack=load(d/'result.json')
 assert pack['all_ages'] and pack['pin']==load(W.parent/'qa'/(job+'.json'))['pck']
 result={}
 for name,a in pack['samples'].items():
  slot=lookup.get(a['id'])
  if slot not in targets or a['mode']!='motion':continue
  link=gallery[a['id']];card=cards[link['id']]
  eyes=[e for p in card['people']for e in p['eyes']]
  x0,y0,sw,sh,iw,ih=a['geometry'];rx,ry,rw,rh=link['rect']
  for i,(e,t) in enumerate(zip(eyes,a['eyes'])):
   if 'line' not in e:continue
   f=d/f'{name}-eye{i+1:02d}.png'
   arr=np.asarray(Image.open(f).convert('RGB'))
   x,y,w,h=t['box'];tiles=arr.reshape(3,h,4,w,3).transpose(0,2,1,3,4).reshape(12,h,w,3)
   Y,X=np.mgrid[y:y+h,x:x+w]+.5
   xx=(rx+(X-x0)/sw*rw-e['origin'][0])*e['metric'][0]/e['factor']
   yy=(ry+(Y-y0)/sh*rh-e['origin'][1])*e['metric'][1]/e['factor']
   sa=math.sin(e['angle']);ca=math.cos(e['angle']);u=xx*ca+yy*sa;v=yy*ca-xx*sa
   b=np.asarray(e['line']);knots=e['knots']
   a0,a1,a2,a3=[np.interp(u,knots,b[:,j]) for j in range(4)]
   center=(e['lo']+e['hi'])*.5;half=(e['hi']-e['lo'])*.5
   middle=(abs(u-center)<half*.92)
   ydelta=(v-a0)/np.maximum(a1-a0,1)
   # Original dark forelock / lash pixels only, across the upper edge and its blend.
   g=tiles[...,1].astype(np.int16)
   region=middle&(ydelta>-.55)&(ydelta<.68)&(g[0]<100)
   values=g[:,region]-g[0,region]
   result[(slot,i+1)]=(int(region.sum()),*[int((v>105).sum())for v in values[[1,2,3,4,9]]])
 return result
if __name__=='__main__':
 variants=[inspect(*sys.argv[j:j+2])for j in range(1,len(sys.argv),2)]
 for key in sorted(set.intersection(*(set(r)for r in variants))):
  print(*key,' '.join(str(r[key])for r in variants))
