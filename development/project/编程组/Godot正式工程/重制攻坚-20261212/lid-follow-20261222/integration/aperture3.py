"""Register both very fine extra strokes at the two outer KOB71A corners."""
import numpy as np
from PIL import Image
import inventory as b
from aperture2 import cover as earlier
from pair_tracks import smooth
def cover(out,cards,state,refs):
 earlier(out,cards,state,refs)
 key=b.catalog[1073]['card']
 chart=cards[key]['paired']
 binary=bytearray(out[b.M+'lids.bin'])
 x,y,w,h=chart['region']
 yy,xx=np.mgrid[y:y+h,x:x+w]+.5
 start,count=chart['offset'],chart['bytes']
 patch=np.frombuffer(binary,dtype='u1',count=count,offset=start).reshape((h,w,4))
 cov=patch[...,3].astype(float)/255.
 for knots in [
   [(334.,255.7),(343.,250.82),(351.,246.9),(361.,243.9),(372.,242.8),(381.,241.2),(389.,241.42),(397.,242.06),(401.2,243.77)],
   [(487.21,230.61),(494.61,221.19),(500.,216.12),(511.,209.31),(522.,203.76),(533.,200.1),(546.,198.1),(555.,197.75),(565.,198.99),(578.,202.25),(585.,206.17)]
 ]:
  absc,ordn=zip(*knots)
  at=np.interp(xx,absc,ordn)
  span=smooth(xx,absc[0],absc[0]+3.4)*(1.-smooth(xx,absc[-1]-2.3,absc[-1]))
  band=1.-smooth(abs(yy-at-1.06),2.97,5.02)
  cov=np.maximum(cov,span*band)
 mask=np.rint(255*cov).astype('u1')
 changed=mask!=patch[...,3]
 img=b.mapping[1072]['row']['image']
 assert b.sha((b.DATA/img['file']).read_bytes())==img['sha256']
 ref=np.asarray(Image.open(b.DATA/img['file']))[y:y+h,x:x+w,:3]
 assert changed.any() and (mask>=patch[...,3]).all()
 patch[changed,:3]=ref[changed]
 patch[changed,3]=mask[changed]
 chart['digest']=b.sha(binary[start:start+count])
 state[1073].append(('paired_corners',key,chart['digest']))
 out[b.M+'lids.bin']=bytes(binary)
