"""Extend the skin lighting already present on both sides of the moving ink.
The fit is clamped to intact complexion, never iris or white. For the few
backlit faces it must also accept pure highlight as a boundary condition.
"""
import numpy as np
from kob16 import step,blend
def spread(spot):
 return np.logical_or.reduce([np.roll(spot,d,(0,1))for d in ((1,0),(-1,0),(0,1),(0,-1))])
def restore(slot,n,shade,guard,raw,skin,u,v,ink,lower,w,pw):
 # Uneven illumination varies greatly from one side of a cheek to the
 # other. Sample it at the first two clean pixels beyond the old ink.
 rr,gg,bb=raw.transpose(2,0,1)
 occupied=guard>.001
 outside=~occupied
 side=np.maximum(np.abs(u)-.69,(v-lower+.42*w))
 area=(v>ink+.38*w)&(v>-.42)&(shade[:,:,0]>211.)
 valid=((rr>=249.)&(gg>skin[1]-51.)&(rr>=gg-1.)&(gg>bb+4.))
 # Narrow bands of white and bands with no red attenuation are real rim light.
 if slot==187:
  valid|=(rr>245)&(gg>235)&(bb>224)&((u>.35)&(v>lower-.35*w))
  if n==0:valid|=(rr>229)&(gg>166)&(gg>bb+9.)
 if slot in (925,927):
  valid|=(rr>249)&(gg>247)&(bb>214)&(bb<247)
 if slot in (1096,1076):valid|=(rr>241)&(gg>178)&(bb>147)&(gg>bb+8)
 if slot in (546,547,1071):
  valid&=(bb<224)&(gg<243)&(v>lower-.25*w)
 if slot in (550,552):
  valid&=(bb<231)&(v>lower-.19*w)
 safe=valid&((side>.08)|(v>lower+.09*w))&area
 # At the edge the real image is exact. It carries native blush and line art.
 # Nearby interior anchors are softer and used only if they are true skin.
 ring=occupied&spread(outside)&area
 inside=occupied&spread(ring)
 anchor=safe&((outside&spread(occupied))|ring|inside)
 if slot==187 and n in (1,2):
  shade=blend(shade,np.array([255.,253.,237.] if n==2 else [255.,250.,245.]),
                 .6*step(.13,.91,u)*step(.27,.88,v)*area)
 if slot in (925,927):
  # White daylight on the temple fades to the blush on the screen right.
  shade=blend(shade,np.array([255.,255.,230.]),area*step(-.36,.24,v)*(.89-.86*step(.28,1.33,v+.26*u)))
 if slot==178 and n==1:
  shade=blend(shade,np.array([255.,216.,194.]),area*step(-.03,.86,u)*step(.26,.76,v))
 if slot in (718,719) and n==1:
  shade=blend(shade,np.array([255.,220.,196.]),area*step(-.34,.73,u)*step(.2,.78,v))
 if slot==1142 and n==0:
  shade=blend(shade,np.array([255.,211.,192.]),area*step(.15,.95,u)*step(.28,.73,v))
 target=blend(shade,raw,anchor)
 mask=occupied&area&(~anchor)
 # Masked relaxation. Do not import dark neighbours or iris glints into
 # the complexion. An inside anchor holds fixed even when close to a lock.
 weight=(mask|anchor).astype(float)
 den=sum(np.roll(weight,d,axis=ax)for d,ax in [(1,0),(-1,0),(1,1),(-1,1)])
 influence=.4+.6*step(-.65,.12,side)
 for k in range(42):
  layer=target*weight[:,:,None]
  relax=sum(np.roll(layer,d,axis=ax)for d,ax in [(1,0),(-1,0),(1,1),(-1,1)])
  avg=(relax+.025*shade)/(den[:,:,None]+.025)
  target=blend(target,avg,.85*mask*influence)
 z=step(.05,.31,v-ink)*step(-.42,-.13,v)
 strength=np.maximum(step(-.55,.04,side)*z,anchor.astype(float))
 mapped=blend(shade,target,strength*occupied*area)
 return mapped

