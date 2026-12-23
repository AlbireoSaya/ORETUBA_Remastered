"""Calibrated continuation from intact lower-rim and temple pixels.
All positions below refer to the unscaled, matching ordinary illustration."""
import numpy as np
from kob16 import step,blend
def cheek(slot,n,shade,guard,raw,u,v,ink,lower,w):
 # The red/green gap separates the existing cheek from the moving sclera.
 # Sample at the ink boundary too, not just at the patch edge. Continue
 # that actual field inwards so the extinct lower stroke cannot leave a rim.
 r,g,b=raw.transpose(2,0,1)
 if slot in (546,547,1071):
  warm=(r>=253.)&(g>190.)&(g<229.)&(g-b>14.)&(b>164.)
 elif slot in (550,552):
  warm=(r>=253.)&(g>=218.)&(g<=249.)&(g-b>15.)&(b>=194.)
 else:return shade
 # Glints and the hatching across the cheek are left outside the anchors.
 skin=(shade[:,:,0]>230.)&(v>ink+.46*w)&(v>-.37)
 zone=np.maximum(v-lower,.95*(abs(u)-.93))
 # Exclude the first one or two compressed/antialiased pixels along the
 # underside of the old ink. Deep, contiguous colour is the anchor.
 clean=warm.copy()
 for k in range(2):
  clean&=np.roll(clean,1,0)&np.roll(clean,-1,0)&np.roll(clean,1,1)&np.roll(clean,-1,1)
 anchor=clean&skin&(zone>-.43)&(v>.06)&(np.abs(u)<1.12)
 active=(guard>.01)&skin&(zone>-.95)&(np.abs(u)<1.15)
 ink_free=(active|anchor).astype(float)[:,:,None]
 def around(q):return np.roll(q,1,0)+np.roll(q,-1,0)+np.roll(q,1,1)+np.roll(q,-1,1)
 # A very weak spring preserves the original ambient gradient far inside.
 den=around(ink_free)+.0012
 target=blend(shade,raw,anchor)
 move=(active&~anchor)[:,:,None]
 for k in range(165):
  target=np.where(move,(around(target*ink_free)+.0012*shade)/den,target)
 fall=step(-.83,-.13,zone)*step(-.14,.44,v)*step(.35*w,.95*w,v-ink)
 weight=np.maximum(fall,anchor*step(-.35,-.1,zone)*step(.03,.36,v))
 return blend(shade,target,weight*active)
def details(slot,n,box,raw,shade,guard,under,u,v,ink,lower,w):
 a,b,c,d=box
 y,x=np.mgrid[b:d,a:c]+.5
 if slot in (546,547,1071,550,552):
  illuminated=cheek(slot,n,shade,guard,raw,u,v,ink,lower,w)
  # The cheek hatch and the small white dots are real highlights. The
  # lower-edge field only runs inwards, never through those details.
  xx=x/(967/800 if slot==1071 else 1.)
  yy=y/(725/600 if slot==1071 else 1.)
  if slot in (546,547,1071):
   if n==0:
    light=step(514.,529.,xx)
    outside=yy-(218.3+.44*(xx-520.))
   else:
    light=np.ones_like(x)
    outside=yy-(260.+.451*(xx-603.))
  else:
   light=np.ones_like(x)
   if n==0:outside=yy-(206.+.54*(xx-517.))
   else:outside=yy-(274.+1.0*(xx-598.))
  surface=blend(shade,illuminated,light)
  blush=step(-1.8,3.4,outside)*(raw[:,:,0]>=247.)*(raw[:,:,1]>164.)*(raw[:,:,2]>133.)
  shade=blend(surface,raw,blush)
  if n==0 and slot in (546,547,1071):
   # Light catches the sloping cheek immediately inside the dark lock.
   lit=xx+.203*(yy-196.)
   keep=(xx<522.)&(yy>183.)&(yy<218.)&(raw[:,:,0]>=249.)&(raw[:,:,1]>218.)&(raw[:,:,1]-raw[:,:,2]>12.)
   light=(1.-step(518.,527.,lit))*step(175.,190.,yy)*(1.-step(210.,221.,yy))
   shade=blend(shade,np.array([255.,243.,220.]),light*step(207.,240.,shade[:,:,0]))
   shade=blend(shade,raw,keep*(1.-step(516.,524.,lit)))
 if slot in (546,547,1071) and n==1:
  if slot==1071:y/=725/600;x/=967/800
  # The lit diagonal crossing under the old lash remains a real strand.
  edge=x+y-925.7
  area=(x>649.)&(x<669.7)&(y>255.)&(y<278.)
  band=area&(edge>-2.4)&(edge<1.25)
  native=(raw[:,:,2]>raw[:,:,0]+4.)&(raw[:,:,0]<125.)
  guard[area&(native|(edge>=1.25))]=0.
  ridge=blend(np.array([255.,218.,194.]),np.array([43.,48.,65.]),step(-1.12,.64,edge))
  shade=blend(shade,ridge,band&~native)
  guard[band&~native]=1.
 if slot==579 and n==1:
  # Trace the two sides independently. The old wing actually reaches
  # through the dark border and into the bright central hair channel.
  edge=np.interp(y,[124.,126.,132.,138.,143.],[203.15,203.31,203.9,204.34,204.35])
  side=x-edge
  area=(side>-1.1)&(x<208.2)&(y>125.3)&(y<138.1)
  col=blend(np.array([17.,14.,21.]),np.array([56.,52.,66.]),step(.53,1.91,side))
  col=blend(np.array([255.,195.,176.]),col,step(-.81,.81,side))
  shade=blend(shade,col,area)
  guard[area]=1.
 if slot==178 and n==1:
  # Keep the fine inner contour beneath the lid, bridge only the section
  # concealed by the old lash. The outer lock is the original highlight.
  side=x-(602.55-.451*(y-246.5))
  keep=(side>-.95)&(y>=246.)
  guard[keep]=0.
  span=(y>234.)&(y<246.)&(side>-2.8)&(side<3.7)
  base=blend(np.array([255.,208.,185.]),np.array([202.,168.,143.]),step(-.84,.64,side))
  colour=blend(base,np.array([111.,63.,51.]),1.-step(.26,1.37,abs(side)))
  shade=blend(shade,colour,span)
  guard[span]=1.
  guard[(side>=3.7)&(y>234.)]=0.
 if slot in (718,719) and n==1:
  side=x-(525.4-.438*(y-156.))
  span=(side>-1.5)&(side<8.)&(y>155.)&(y<169.)
  base=blend(np.array([255.,215.,191.]),np.array([164.,145.,145.]),step(-.37,1.67,side))
  colour=blend(base,np.array([82.,64.,68.]),1.-step(.16,1.26,abs(side-.49)))
  colour=blend(colour,np.array([60.,48.,53.]),1.-step(.2,1.42,abs(side-3.56)))
  colour=blend(colour,np.array([179.,163.,163.]),step(4.,5.,side))
  shade=blend(shade,colour,span)
  guard[span]=1.
  guard[(side>-.8)&(y>=169.)]=0.
 if slot in (925,927) and n==0:
  daylight=step(187.,219.,x)*(1.-step(181.,208.,y))*step(189.,239.,shade[:,:,0])
  shade=blend(shade,np.array([255.,255.,232.]),daylight)
  lost=(x>=206.)&(x<220.)&(y>171.)&(y<178.)
  guard[lost]=1.
 return shade,guard
