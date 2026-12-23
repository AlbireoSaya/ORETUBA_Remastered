"""Expose the native ends of the side locks on AI_61. The three eyes share
their closed painting but not the open eyelash or the very end of the lock."""
import numpy as np
from PIL import Image
import inventory as b
from aperture4 import cover as previous
from pair_tracks import smooth

def cover(out,cards,state,refs):
 previous(out,cards,state,refs)
 source=b.mapping[770]['row']['image']
 assert b.sha((b.DATA/source['file']).read_bytes())==source['sha256']
 ref=np.asarray(Image.open(b.DATA/source['file']))[...,:3]
 blob=bytearray(out[b.M+'lids.bin'])
 for slot in (769,771,772):
  key=b.catalog[slot]['card']
  chart=cards[key]['paired']
  x,y,w,h=chart['region']
  yy,xx=np.mgrid[y:y+h,x:x+w]+.5
  start,count=chart['offset'],chart['bytes']
  piece=np.frombuffer(blob,'u1',count=count,offset=start).reshape(h,w,4)
  lo,hi= (165.85,181.43) if slot==772 else (161.44,180.4)
  outer= (610.92 if slot==772 else 608.9)
  keep=smooth(xx,602.1,604.3)*(1.-smooth(xx,outer-1.11,outer+.22))
  band=smooth(yy,lo,lo+3.24)*(1.-smooth(yy,hi-2.29,hi))
  mask=np.rint(np.maximum(piece[...,3],keep*band*255)).astype('u1')
  changed=mask!=piece[...,3]
  assert changed.any() and (mask>=piece[...,3]).all()
  piece[changed,:3]=ref[y:y+h,x:x+w][changed]
  piece[changed,3]=mask[changed]
  chart['digest']=b.sha(blob[start:start+count])
  state[slot].append(('outer_strand',key,chart['digest']))
 out[b.M+'lids.bin']=bytes(blob)
