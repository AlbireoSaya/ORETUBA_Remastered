"""One-sided protection of original side locks, ears and small glints.
A guard of zero always leaves the original in front of both moving lids.
"""
import numpy as np
from kob16 import step,blend
def keep(slot,n,box,raw,shade,guard,under):
 a,b,c,d=box
 y,x=np.mgrid[b:d,a:c]+.5
 if slot in (480,481):
  if n==0:
   line=262.1+.94*(x-168.)
   guard[(y>line)&(x<200.)]=0.
   guard[(x<174.1)&(y>249.)]=0.
   guard[(x<179.)&(y<260.)&(y>245.)&(raw[:,:,0]>210.)]=0.
   guard[(x<184.)&(y>265.8+.86*(x-168.))]=0.
   guard[(x<180.)&(y<248.)]=0.
   if slot==481:
    # The upper brown line is a separate, stationary stroke.
    salvage=(y>231.7+.28*(x-226.))&(y<247.)&(x>223.)&(x<237.)
    guard[salvage]=1.
    guard[(x>=223.)&(y<231.7+.28*(x-226.))]=0.
    shade=blend(shade,np.array([255.,185.,147.]),salvage*step(222.,235.,x))
   if slot==480:
    guard[(y>222.)&(y<234.)&(x>225.)&(x<237.)]=1.
    guard[y<220.+.38*(x-219.)]=0.
  else:
   edge=356.8+.128*(y-180.)
   guard[x>edge-.45]=0.
   guard[(x>348.)&(y<175.+.8*(x-352.))]=0.
   guard[(x>346.)&(x<354.)&(y>=176.5)&(y<185.1)]=1.
   guard[(y>209.+.46*(x-272.))&(x<293.)]=0.
   guard[x>356.+.137*(y-180.)]=0.
 if slot in (910,911) and n==0:
  # The lower dark lock runs through the left cheek at a steep angle.
  guard[(y>266.2+.64*(x-156.))&(x<186.)]=0.
  guard[(x<156.8)&(y>=242.)]=0.
  if slot==910:
   guard[(x>158.8)&(x<165.5)&(y>=257.4)&(y<268.7)]=1.
   guard[(x>=178.)&(x<198.)&(y>=227.5)&(y<237.)]=1.
  else:
   guard[(x>=179.)&(x<198.)&(y>225.4)&(y<234.)]=1.
   guard[(x>=161.)&(x<177.)&(y>240.)&(y<258.4)]=1.
 if slot in (782,783,784):
  if n==0:
   guard[(y>=365.5+.43*(x-132.))&(x<151.)]=0.
  if n==1:
   guard[(y>301.)&(y<311.)&(x>=199.)&(x<=203.)]=1.
   if slot in (783,784): guard[(y>287.)&(y<297.)&(x>234.2)&(x<240.)]=1.
  if n==2:guard[(x>=394.)&(x<405.)&(y>129.)&(y<144.)]=1.
 if slot==12:
  if n==0:
   guard[y>217.+.82*(x-130.)]=0.
   guard[(x>134.)&(x<140.)&(y>204.)&(y<214.)]=1.
  if n==1:
   guard[x>275.1+.26*(y-95.)]=0.
   guard[(x>=216.)&(x<228.)&(y>140.)&(y<146.)]=1.
 if slot in (40,41,42):
  if n==0:
   guard[x>313.+.72*(y-146.)]=0.
   guard[(x>300.)&(x<323.)&(y<156.+1.72*(x-310.))&(y>144.)]=0.
  if n==1:
   guard[(x>366.)&(x<379.)&(y>99.)&(y<124.)]=1.
   guard[x>450.+.14*(y-90.)]=0.
 if slot in (718,719):
  if n==0:
   guard[(x>426.6)&(x<433.)&(y>129.)&(y<143.)]=1.
   guard[(x>458.)&(x<462.)&(y>135.)&(y<144.)]=1.
  if n==1:
   side=525.1-.48*(y-156.)
   band=(x>side-3.)&(x<side+3.9)&(y>155.)&(y<168.5)
   pigment=blend(under,np.array([131.,118.,132.]),step(-.59,.41,x-side))
   pigment-=np.array([61.,58.,64.])*(1.-step(.35,1.32,abs(x-side-.65)))[:,:,None]
   shade=blend(shade,pigment,band)
   guard[band]=1.
   guard[(x>side+3.9)&(y>155.3)]=0.
   guard[(x>=side-.7)&(y>=168.5)]=0.
  if n==2:
   guard[(x>679.)&(x<684.)&(y>278.6)&(y<288.1)]=1.
   guard[(x>655.)&(x<662.)&(y>271.6)&(y<278.3)]=1.
  if n==3:guard[(x>=701.)&(x<706.)&(y>303.)&(y<308.)]=1.
 if slot==974:
  if n==0:
   edge=541.+.94*(x-112.)
   guard[(y>edge)&(x<132.)]=0.
   guard[(x>156.+.53*(y-510.))&(y<537.)]=0.
  if n==2:guard[(x>385.8)&(x<398.1)&(y>295.)&(y<307.)]=1.
  if n==3:guard[x>531.1-.088*(y-220.)]=0.
 if slot==1096:
  if n==0:
   guard[y>171.+1.22*(x-556.)]=0.
   guard[(x>566.)&(x<584.)&(y>185.)]=0.
  else:
   guard[(y>176.)&(x>693.-.47*(y-172.))]=0.
   side=696.-.55*(y-168.)
   band=(x>side-2.)&(x<side+3.)&(y>165.)&(y<182.)
   shade=blend(shade,blend(under,np.array([180.,82.,69.]),step(-.72,.91,x-side)),band)
   guard[band]=1.
 if slot==1142 and n==0:
  side=np.interp(y,[126.,134.,141.,147.,157.],[528.7,529.8,531.2,532.,532.])
  band=(x>=side-1.9)&(x<side+7.1)&(y>126.)&(y<155.)
  tint=np.array([66.,61.,83.])+(x-side)[:,:,None]*np.array([2.,2.,2.])
  shade=blend(shade,blend(under,tint,step(-.87,.81,x-side)),band)
  guard[band]=1.
  guard[(x>=side+7.1)&(y>126.)]=0.
  guard[(x>=side-.7)&(y>=155.)]=0.
 if slot==1134 and n==1:
  guard[(x>446.)&(x<453.)&(y>165.)&(y<174.)]=1.
 return shade,guard
