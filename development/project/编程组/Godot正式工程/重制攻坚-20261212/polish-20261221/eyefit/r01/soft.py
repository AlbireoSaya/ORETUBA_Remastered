"""Source-locked profile for the no-pair cut. No raster is stored or generated."""
from hashlib import sha256
import numpy as np

AI='a59cf82ed66cebbfd5e564c8fdc084d269fee9c99b455959cbda38dfc53ab8e4'
ID='picture:800x600:4a88303d9edd40396e497d7a57f116b2924d5125a5884805f94bf8a4c9408c34'
PROFILES={
 AI: [
   # In a local frame aligned with the corners. Center height, slant,
   # quadratic sag, sign of outer canthus. Hair dx/dy is also local.
   ([21.7,1.2,11.3,-1.], [.08,.15,12.5,.98],
    [-3,-8.8,-12.3,-14.9,-16.9,-18.4,-19.1,-19.7,-19.9,-19.5,-18.5,-17.4,-16.7,-15,-12.4,-9.6,-3.],
    [3,11,18,23,31,33,35,35,36,36,36,37,37,37,33,17,3]),
   ([12.8,.2,10.6,1.], [-.04,-.33,18.5,.995],
    [-4.9,-15.5,-19.5,-22.9,-24.9,-25.5,-26.6,-27.5,-27.5,-27.2,-26.3,-24.7,-22,-19.6,-16.3,-10.7,-4.3],
    [3,13,25,26,26,26,26,26,26,27,27,27,24,20,16,11,4]),
  ]
}

def sample(im,p):
 x,y=np.round(p).astype(int)
 a=im[y-1:y+2,x-1:x+2,:3]
 assert a.shape==(3,3,3)
 return np.median(a,axis=(0,1))

def apply(rec,card,img):
 if card['sha256'] not in PROFILES:return card
 assert rec['id']==ID and card['group']=='AI_04' and card['size']==[800,600]
 assert img.shape==(600,800,3) and img.dtype==np.uint8
 eyes=[eye for person in card['people'] for eye in person['eyes']]
 assert len(eyes)==len(PROFILES[AI])==2
 for i,(eye,(arc,flow,top,floor)) in enumerate(zip(eyes,PROFILES[AI])):
  angle=eye['angle'];u=np.array([np.cos(angle),np.sin(angle)]);v=np.array([-u[1],u[0]])
  x=np.array(eye['knots']);assert len(x)==17 and np.allclose(np.diff(x),x[1]-x[0],atol=.001)
  # Read the original cheeks at three positions *outside* the lower lash.
  tones=[]
  for j in (3,8,13):
   color=sample(img,np.array(eye['origin'])+u*x[j]+v*(floor[j]+4.0))
   assert 245<=color[0] and 188<=color[1] and color[2]<color[1]
   tones+=list(np.round(color/255.,6))+[0.]
  q=card['finish'][str(i)]
  q.update(brush=arc+flow,pen=tones)
  assert len(q['brush'])==8 and len(q['pen'])==12
  for j,row in enumerate(eye['line']):
   assert top[j]<floor[j]
   row[0]=float(top[j]);row[2]=float(floor[j]);row[1]=min(row[2],max(row[0],row[1]))
   s=(j-8)/8;row[3]=round(arc[0]+arc[1]*s-arc[2]*s*s,5)
 return card
