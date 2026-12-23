"""KOB71A's short secondary fold is flatter than the main track."""
import numpy as np
from PIL import Image
import inventory as b
from aperture3 import cover as previous
from pair_tracks import smooth
def cover(out,cards,state,refs):
 previous(out,cards,state,refs)
 key=b.catalog[1073]['card']
 chart=cards[key]['paired']
 x,y,w,h=chart['region']
 yy,xx=np.mgrid[y:y+h,x:x+w]+.5
 start,count=chart['offset'],chart['bytes']
 blob=bytearray(out[b.M+'lids.bin'])
 piece=np.frombuffer(blob,'u1',count=count,offset=start).reshape(h,w,4)
 band=1-smooth(abs(yy-202.46+.083*(xx-520.)),2.26,4.05)
 area=smooth(xx,508.,514.)*(1-smooth(xx,529.,533.))
 mask=np.rint(np.maximum(piece[...,3],255*area*band)).astype('u1')
 changed=mask!=piece[...,3]
 img=b.mapping[1072]['row']['image']
 assert b.sha((b.DATA/img['file']).read_bytes())==img['sha256']
 ref=np.asarray(Image.open(b.DATA/img['file']))[y:y+h,x:x+w,:3]
 assert changed.any() and (mask>=piece[...,3]).all()
 piece[changed,:3]=ref[changed]
 piece[changed,3]=mask[changed]
 chart['digest']=b.sha(blob[start:start+count])
 state[1073].append(('paired_inner_stroke',key,chart['digest']))
 out[b.M+'lids.bin']=bytes(blob)
