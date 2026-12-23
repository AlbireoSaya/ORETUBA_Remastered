"""Extend only measured missing coverage along the original paired crease.
Use exact original donor texels at the very same coordinates, never painted fills.
"""
import numpy as np
import inventory as b
from pair_tracks import get,smooth
from PIL import Image
donor={1:2,180:183,181:183,182:183,209:212,210:212,211:212,583:584,613:614,616:617,627:628,676:678,
       769:770,771:770,772:770,863:866,864:866,865:866,912:913,914:913,915:913,967:969,968:969,1073:1072}

def cover(out,cards,state,guides):
 initial=b.F[b.M+'lids.bin']
 binary=bytearray(initial)
 for slot,reference in donor.items():
  if slot==627:continue
  key=b.catalog[slot]['card']
  card=cards[key]
  evidence=card['paired']
  info=b.mapping[reference]['row']['image']
  assert b.sha((b.DATA/info['file']).read_bytes())==info['sha256']
  closed=np.asarray(Image.open(b.DATA/info['file']))[:,:,:3]
  _,_,origin,patch,source,_,_,_=get(slot,0)
  ox,oy=origin
  h,w=patch.shape[:2]
  native=closed[oy:oy+h,ox:ox+w,:]
  original=source[oy:oy+h,ox:ox+w,:]
  assert original.shape==native.shape and np.array_equal(native[patch[...,3]>230],patch[...,:3][patch[...,3]>230])
  rows=np.frombuffer(guides[key],'<f4').reshape((-1,4,65,4))
  yy,xx=np.mgrid[oy:oy+h,ox:ox+w]
  xx=xx+.5;yy=yy+.5
  cov=patch[...,3].astype(float)/255.
  for i,table in enumerate(rows):
   _,e,_,_,_,center,tangent,normal=get(slot,i)
   lo,hi=e['lo'],e['hi']
   dx=xx-center[0];dy=yy-center[1]
   x=dx*tangent[0]+dy*tangent[1]
   y=dx*normal[0]+dy*normal[1]
   hinge=np.array(e['line'])
   home=np.interp(x,e['knots'],hinge[:,0])
   d=np.interp(x,np.linspace(lo,hi,65),table[0,:,0])
   weight=e['weight']
   margin=np.interp(x,e['knots'],hinge[:,3])
   # Cover the warm skin and the same registered hair wherever the old
   # thin ink crosses it. Ignore the darker, displaced donor eyebrow.
   limit=smooth(margin,-2.31*weight,-.68*weight)*smooth(x,lo,lo+2)*(1.-smooth(x,hi-2,hi))
   radius=max(.55*weight,2.77)
   pilot=1.-smooth(np.abs(y-home+d),radius,1.65*radius)
   lighter=native.astype(float)-original.astype(float)
   neutral=smooth(lighter[...,1]+.21*lighter[...,0],-18,-2)
   widening=limit*pilot*neutral
   if slot==772:
    widening=limit*pilot
   cov=np.maximum(cov,widening)
  mask=np.rint(np.clip(cov,0,1)*255).astype('uint8')
  changed=(mask!=patch[...,3])
  if not changed.any():continue
  start=evidence['offset']
  result=np.frombuffer(binary,dtype=np.uint8,count=evidence['bytes'],offset=start).reshape(h,w,4)
  result[changed,3]=mask[changed]
  result[changed,:3]=native[changed]
  digest=b.sha(binary[start:start+evidence['bytes']])
  evidence['digest']=digest
  state[slot].append(('registered_mask',key,digest))
 out[b.M+'lids.bin']=bytes(binary)

