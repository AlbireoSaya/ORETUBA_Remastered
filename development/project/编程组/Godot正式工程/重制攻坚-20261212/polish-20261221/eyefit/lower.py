"""Read only the approved runtime crop strips, without raster output.

Count surviving *dark* lower-stroke pixels in the central 84% of the original
eye on the projected gallery plate. This is a diagnostic for gross residuals,
not a substitute for judging skin, fringe, tears or eyelash shape by eye.
"""
from pathlib import Path
import hashlib,sys,json,math
import numpy as np
from PIL import Image

root=next(q for q in Path(__file__).resolve().parents if (q/'Galgame.md').is_file())
cg=Path(__file__).resolve().parents[1]/'cg'
q=root/'临时/Wingless-Polish-20261221/qa'/sys.argv[1]/'lids'
source=cg/'soft-input.json'
assert hashlib.sha256(source.read_bytes()).hexdigest()=='e81d565837f6f6a01f2521c2962e56bfba3fc97bc31a2aa6338449ed699142d4'
read=lambda f:json.loads(f.read_bytes())
input_eyes={r['id']:[e for p in r['people']for e in p.get('eyes',[])]for r in read(source)}
result=read(q/'result.json')
events=read(cg/sys.argv[2]/'project/motion/events/lids.json')
rows=[]
for lab,r in result['samples'].items():
 if r['id'] not in input_eyes:continue
 c=events[r['name']];assert c['sha256']==r['source'] and c.get('soft') and lab==c['group']
 k=0
 for p in c['people']:
  for e in p['eyes']:
   raw=input_eyes[r['id']][k];assert abs(math.dist(*raw['corners'])-(e['hi']-e['lo']))<4.
   x0,y0,w,h=r['eyes'][k]['box']
   f=q/(lab+'-eye%02d.png'%(k+1));data=np.asarray(Image.open(f).convert('RGB'))
   assert data.shape==(h,4*w,3)
   opened,almost,half,closed=np.split(data,4,axis=1)
   sx,sy,sw,sh,cw,ch=r['geometry']
   y,x=np.mgrid[0:h,0:w].astype(float)
   center=np.array(raw['corners']).mean(axis=0)
   x=(x+.5+x0-sx)*cw/sw-center[0];y=(y+.5+y0-sy)*ch/sh-center[1]
   cs=np.cos(e['angle']);sn=np.sin(e['angle'])
   x,y=x*cs+y*sn,y*cs-x*sn
   u=2.*(x-e['lo'])/(e['hi']-e['lo'])-1
   high=np.interp(x,e['knots'],np.array(e['line'])[:,2])
   arc=c['finish'][str(k)]['brush']
   z=(u-.028*arc[3])/.957
   lower=arc[0]+z*(arc[1]-arc[2]*z)
   zone=(abs(u)<.84)&(y>lower+.91*e['weight'])&(y>high-1.2*e['weight'])&(y<high+.52*e['weight'])
   stroke=zone&(opened[:,:,0]<160)
   remains=stroke&(closed[:,:,0]<160)
   # Large second differences on what should have become a skin gradient
   # pick up a faint antialiasing echo which a dark-pixel count misses.
   laplacian=np.abs(np.diff(closed.astype(float),2,axis=0)[...,1][...,1:-1])+np.abs(np.diff(closed.astype(float),2,axis=1)[...,1][1:-1])
   halo=int(((laplacian>12.0)&zone[1:-1,1:-1]).sum())
   rows.append(dict(label=lab,index=k+1,stroke=int(stroke.sum()),dark=int(remains.sum()),rough=halo))
   k+=1
print(json.dumps(dict(eyes=len(rows),dark=sum(z['dark']for z in rows),stroke=sum(z['stroke']for z in rows),rough=sum(z['rough']for z in rows),details=rows),ensure_ascii=False))
