"""Enlarge the registration at the measured source line, within its original ROI."""
import numpy as np
from PIL import Image
import inventory as b
from aperture import donor,cover as standard
from pair_tracks import smooth

def cover(out,cards,state,refs):
 standard(out,cards,state,refs)
 binary=bytearray(out[b.M+'lids.bin'])
 for slot in (209,210,211,613):
  key=b.catalog[slot]['card']; q=cards[key]['paired']
  x,y,w,h=q['region']
  yy,xx=np.mgrid[y:y+h,x:x+w]+.5
  if slot==613:
   z=xx-486.
   target=246.67+z*(.1158+z*(.007588+.00002971*z))
   window=smooth(xx,427.,434.)*(1.-smooth(xx,527.,533.))
   stroke=(1.-smooth(abs(yy-target-1.),5.2,7.8))*window
  else:
   z=xx-418.
   target=176.27+z*(.32838+z*(.009299+.00004647*z))
   window=smooth(xx,360.,367.)*(1.-smooth(xx,465.,470.))
   stroke=(1.-smooth(abs(yy-target),5.45,7.55))*window
  start=q['offset'];count=q['bytes']
  patch=np.frombuffer(binary,dtype='u1',count=count,offset=start).reshape(h,w,4)
  mask=np.rint(np.maximum(stroke*255.,patch[...,3])).astype('u1')
  changed=mask!=patch[...,3]
  if not changed.any():continue
  info=b.mapping[donor[slot]]['row']['image']
  img=np.asarray(Image.open(b.DATA/info['file']))[y:y+h,x:x+w,:3]
  patch[changed,:3]=img[changed]
  patch[changed,3]=mask[changed]
  q['digest']=b.sha(binary[start:start+count])
  state[slot].append(('crease_mask',key,q['digest']))
 out[b.M+'lids.bin']=bytes(binary)
