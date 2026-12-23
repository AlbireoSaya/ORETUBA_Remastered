"""Subpixel continuations of the two visible fringes in the original 800 x 600 shot.
At the painted junction the old upper lash occupies the same texels as a lock.
Measure several cross-sections at the last intact row. Continue the colour profile
along two independently turning edges; draw the shadow before the edge ink."""
import numpy as np
TRACKS=[
 [(101.9,107.7,152.,112.1,158.6,.55),(109.1,124.2,145.,130.0,154.2,1.5)],
 [(152.,157.9,132.,167.5,139.2,.54),(159.9,171.1,124.,177.5,132.6,1.48),
  (174.3,190.7,121.,195.9,132.2,1.97),(195.6,200.9,121.,201.6,134.4,-.47)]
]
def clip(y):return np.clip(y,0.,1.)
def step(a,b,y):
 f=clip((y-a)/(b-a));return f*f*(3.-2.*f)
def blend(a,b,t):return a+(b-a)*t[...,None]
def brush(xx,yy,k,profile,shade):
 l,r,y,tip,foot,bend=k
 t=(yy-y)/(foot-y)
 p=clip(t)
 left=l+(tip-l)*t+bend*p*(1-p)*2.3
 right=r+(tip-r)*t+bend*p*(1-p)*.65
 width=np.maximum(.0001,right-left)
 u=clip((xx-left)/width)
 point=xx<left
 dist=np.minimum(xx-left,right-xx)
 fade=step(-.4,.4,dist)*(1.-step(.84,1.035,p))
 color=np.stack([np.interp(u,np.linspace(0.,1.,len(profile)),c)for c in profile.T],axis=-1)
 rim=1.-step(.0,.8,dist)
 color=blend(color,np.array([20.,16.,24.]),.51*rim)
 return fade,color
def apply(n,box,im,raw,shade,guard):
 a,b,c,d=box
 y,x=np.mgrid[b:d,a:c]+.5
 cast=np.zeros_like(x);ink=np.zeros_like(x);sweep=np.zeros_like(shade)
 locks=[]
 for k in TRACKS[n]:
  l,r,top,tip,foot,bend=k
  measured=im[int(top),int(round(l)):int(round(r)),:].astype(float)
  tint=np.array([42.,38.,51.])
  measured=np.where(((measured[:,0]>82)|(measured[:,0]<11))[:,None],tint,measured)
  locks.append((k,measured))
 for dy in (-.375,-.125,.125,.375):
  for dx in (-.375,-.125,.125,.375):
   mask=np.zeros_like(x);bg=np.zeros_like(x);clr=np.zeros_like(shade)
   for k,profile in locks:
    alpha,pigment=brush(x+dx,y+dy,k,profile,shade)
    shadow,_=brush(x+dx-.5,y+dy-1.45,k,profile,shade)
    bg=np.maximum(bg,shadow);mask=np.maximum(mask,alpha)
    clr=blend(clr,pigment,alpha)
   sweep+=clr/16
   cast+=bg/16;ink+=mask/16
 shade=shade-cast[:,:,None]*np.array([14.,47.,43.])
 shade=shade*(1.-ink[:,:,None])+sweep
 # The long adjacent lock on the camera-left eye already exists next to
 # the moving stroke. Its antialiasing and its original shadow stay put.
 if n==0:
  native=(y<145.7)&(x>106.)
  native|=(x>129.)&(y<145.6+.42*(x-126.))
  native|=(x>132.)&(y<151.)
  native|=(x<105.5)&(y<154.)
 else:
  native=(y<=121.5)|((x>166.)&(x<172.)&(y<124.3))
  native|=(x<160.)&(y<132.2)
  native|=(x>202.6)&(y<126.6)
 guard[native]=0.
 return shade,guard
