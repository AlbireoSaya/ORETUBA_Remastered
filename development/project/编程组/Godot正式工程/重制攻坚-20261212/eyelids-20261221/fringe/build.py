"""Parametric reconstruction of lid lighting and front-facing locks. No game launch.
Input restricted to the already verified ordinary motion cards. Outputs are
per-eye data only. Run from the project checkout with python -B build.py."""
from inspect_eyes import *
from knots import K,TEMPLE
from retouch import EDGE,TONE,STROKES,update_top
import kob16,fringe,lighting,contours,refine
from copy import deepcopy
def ramp(a,b,v):
 z=np.clip((v-a)/(b-a),0,1);return z*z*(3-2*z)
def mix(a,b,t):return a+(b-a)*t[...,None]
def interp(x,knots):
 p,q=zip(*knots);return np.interp(x,p,q)
def geometry(r,e,n):
 origin,axis=coords(r,e)
 m=e['hi'];kl=np.array(e['knots']); line=np.asarray(e['line'])
 x0=min(kl)-2*e['weight']-5; x1=max(kl)+2*e['weight']+5
 y0=min(line[:,0])-2*e['weight']-5; y1=max(line[:,2])+2*e['weight']+5
 corners=np.array([[x0,y0],[x1,y0],[x1,y1],[x0,y1]])@np.linalg.inv(axis).T+origin
 a,b=np.maximum(0,np.floor(corners.min(0)).astype(int))
 c,d=np.minimum(r['row']['image']['size'],np.ceil(corners.max(0)).astype(int))
 y,x=np.mgrid[b:d,a:c]+.5
 loc=((np.dstack([x,y])-origin)@axis.T)
 return loc[:,:,0],loc[:,:,1],origin,axis,(a,b,c,d)
def fit(skin,src,x,y,valid,weight):
 # Robust local kernel regression. Anchor at individual cheek samples and
 # blend toward the measured neighbourhood on every side, within each eye.
 ref=np.asarray(skin)
 region=(src[:,:,0]>max(100,ref[0]-12))&(src[:,:,0]-src[:,:,1]>max(4,ref[0]-ref[1]-35))&(src[:,:,1]-src[:,:,2]>max(3,ref[1]-ref[2]-19))
 trustworthy=region & valid & (np.linalg.norm(src-ref,axis=2)<60)
 cx=x[trustworthy];cy=y[trustworthy];c=src[trustworthy]
 if len(c)<6:return np.broadcast_to(ref,src.shape).copy(),region
 step=max(int(len(c)/90),1)
 order=np.argsort(np.arctan2(cy,cx))[::step]
 numerator=ref*np.ones_like(src)*.70;den=np.full(x.shape,.70)
 for j in order:
  sq=((x-cx[j])**2+(y-cy[j])**2)
  w=1/(1+sq/.19)**2
  numerator+=c[j]*w[:,:,None];den+=w
 out=numerator/den[:,:,None]
 return out,region
def lock_colors(src,x,y,root,shoulder,flank,b,tone,skin):
 # Sample the two neighbouring dark strips on the unaltered side of the
 # original ink. Use only their chromaticity when roots are partly in shadow.
 width=flank-shoulder;mx=(flank+shoulder)/2
 test=(x>shoulder)&(x<flank)&(y>root-.24)&(y<root+.015)&(src[:,:,0]<(skin[0]-31))&(src[:,:,0]>22)
 rgb=src[test]
 if len(rgb):
  q=np.median(rgb,axis=0)
  if np.linalg.norm(q-tone)<95:return q*.68+tone*.32
 return tone
def fit_eye(r,n,e,im):
 slot=r['slot'];x,y,origin,axis,box=geometry(r,e,n);a,b,c,d=box
 raw=im[b:d,a:c].astype(float)
 line=np.asarray(e['line']); knots=np.array(e['knots']); weight=e['weight']
 m=e['hi'];pw=math.sqrt(abs(np.linalg.det(axis)))/m
 u=x/m;v=y/m;w=weight/m
 ink=np.interp(x,knots,line[:,0])/m
 lower=np.interp(x,knots,line[:,2])/m
 width=1.0; top=ink-.45*w;fl=lower+.78*w; left=-1.06;right=1.06
 settings=r['detail'].get('finish',{}).get(str(n),{})
 tone=None
 if (slot,n) in K:
  roof,floor,locks=K[slot,n]
  left=min(roof[0][0],floor[0][0])*.01-.02
  right=max(roof[-1][0],floor[-1][0])*.01+.02
  top=interp(u*100,roof)/100-.046
  fl=interp(u*100,floor)/100+.085
  if slot in (546,547,1071):tone=np.array([38.,38.,55.])
  if slot in (550,552):tone=np.array([32.,27.,45.])
  if slot in (575,576):tone=np.array([49.,42.,55.])
  if slot==579:tone=np.array([35.,34.,50.])
  locks=np.asarray(locks,dtype=float)/100
 else:
  # Subpixel ash above the open lash does not travel with the eye. Pull
  # the guard in against the first dark stroke found at each calibrated x.
  controls=(settings.get('left',[])+settings.get('right',[])+settings.get('brow',[]))
  locks=[]
  for xx,ww,dx,depth in np.array(controls).reshape(-1,4):
   if ww<=0 or depth<=0:continue
   yy=np.interp(xx,knots,line[:,0])
   locks.append([(xx-ww)/m,(xx+ww)/m,yy/m,(xx+dx*depth)/m,(yy+depth-.36*weight)/m])
  fl=np.maximum(fl,np.interp(x-weight*.49,knots,line[:,2])/m+.45*w)
  fl=np.maximum(fl,np.interp(x+weight*.49,knots,line[:,2])/m+.45*w)
  top=np.minimum(top,(np.interp(x-weight*.35,knots,line[:,0])+weight*.16)/m)
  top=np.minimum(top,(np.interp(x+weight*.35,knots,line[:,0])+weight*.16)/m)
  left=-1.0-1.0*w;right=1.0+1.0*w
  top-=.04*w
  lf=1-ramp(.965,1+1.03*w,np.abs(u))
  fl=fl*lf+(1-lf)*(ink+.85*w)
  top=top*lf+(1-lf)*(ink+.20*w)
  top,fl=update_top(slot,n,top,fl,u,v,w)
  if (slot,n) in STROKES:
   locks=np.asarray(STROKES[slot,n],float)*.01
   tone=np.array(TONE[slot],float)
   if slot==1076 and n==1:tone=np.array([58.,38.,72.])
   if slot==784 and n>=2:tone=np.array([34.,34.,50.])
 skin=np.array(e['skin'])*255
 boundary=np.minimum.reduce([u-left,right-u,v-top,fl-v])
 guard=ramp(-pw*.38,pw*.19,boundary)
 if (slot,n) in K:
  outside=u*(1 if n else -1)
  # Keep the actual warm/cool boundary of the original fringe. Only pixels
  # belonging to the dark moving lash itself need continuation of that lock.
  cool=(raw[:,:,2]-raw[:,:,0]>2.5)&(raw[:,:,0]<119)&(raw[:,:,2]-raw[:,:,0]<43)
  protect=cool&(((v<top+.44*w)&(v<ink-.02*w))|(outside>.98))&(raw[:,:,0]>16)
  guard[protect]=0
  guard=np.where((v>=top)&(v<=fl+.04)&(u>left-.02)&(u<right+.02)&~protect,1.,guard)
 if (slot,n) not in K:
  for nx,ny,h,f in settings.get('roots',[]):
   guard*=ramp(-.32*f,.24*f,nx*x+ny*y-h)
  # Never turn a corner of the face into skin for the entire height.
  side=ramp(1.02,1.0+.88*w,np.abs(u))
  guard*=1-side*ramp(.35*w,1.7*w,np.abs(v-ink))
 shade,region=fit(skin,raw,u,v,(boundary<=pw*.3)&(boundary>-.48),weight)
 # The strip immediately beneath the brow carries less indirect light.
 # This retains the shading of the side-lit temple and the warmer orbit.
 along=np.clip((v-top)/np.maximum(.25,fl-top),0,1)
 shade-=np.array([2.0,11,10])*((1-ramp(.015,.67,along))*(.72+.28*np.cos(u*2.4)))[:,:,None]
 shade+=np.array([.9,3.,2.9])*(np.exp(-((along-.52)/.23)**2)*np.exp(-(u/.76)**2))[:,:,None]
 # Do not replace natural blush and the small cheek highlights below or
 # to either side of an eye with averaged skin. Ignore pale sclera here.
 use_ground=region & ((v>lower+.08*w)|(abs(u)>.78)|(v<ink+.13*w)) & (np.abs(raw-shade).max(axis=2)<10)
 shade=mix(shade,raw,use_ground*ramp(.32,.9,np.maximum(abs(u),(v-top)/np.maximum(.3,fl-top))))
 underpaint=shade.copy()
 # Reconstruct only the portions of locks that were actually hidden by
 # eyelash ink. A soft shadow is cast in the same coordinate system.
 if slot==579 or (slot,n) in fringe.F:locks=[]
 for l,rgt,root,tx,ty in locks:
  if ty<=root+.015:continue
  width=rgt-l
  local_tone=tone
  if local_tone is None:
   eligible=(np.abs(u-(l+rgt)/2)<.48*width)&(v>root-.34)&(v<root-.018)
   aa=raw[eligible]
   if len(aa)<2:continue
   local_tone=np.median(aa,axis=0)
   if local_tone[0]>skin[0]-35:continue
  col=lock_colors(raw,u,v,root,l,rgt,b,local_tone,skin)
  def strand(dx,dy,blur):
   h=(v-dy-root)/(ty-root)
   depth=np.clip(h,0.,1.)
   q=(l+rgt)/2
   mid=q+(tx-q)*h+.04*width*np.sin(np.pi*depth)
   half=width*.5*np.power(1-depth,.84)
   dist=np.abs(u-dx-mid)-half
   strength=(1-ramp(-blur,blur,dist))*(1-ramp(.88,1.07,h))*ramp(-1.28,-.85,h)
   return strength,dist
  projection,_=strand(.026,.060,max(.75*pw,.033))
  shade-=np.array([11.,32.,29.])*projection[:,:,None]
  opacity,dist=strand(0.,0.,max(.47*pw,.015))
  local=col+(np.clip(-dist/max(.025,.32*width),0,1)[...,None]-.55)*np.array([18.,18.,21.])
  shade=mix(shade,local,opacity)
  # Reuse intact upper pixels where the original root visibly enters the lash.
  match=(np.linalg.norm(raw-col,axis=2)<41)&(v<root-.035)&(opacity>.17)
  guard=np.where(match,0.,guard)
 if slot==579:
  shade,guard=kob16.apply(n,box,im,raw,shade,guard)
 if (slot,n) in fringe.F:
  shade,guard=fringe.restore(slot,n,box,raw,shade,guard,tone)
 if slot in TEMPLE:
  outside=u*(1 if n else -1)
  edge0,slope=TEMPLE[slot][n]
  edge=edge0+slope*v
  # Continue the temple lock only where the original wing covered it.
  hair=ramp(-.75*pw,.65*pw,outside-edge)
  shade=mix(shade,tone*1.01,hair)
  if slot==579 and n==0:
   shade=mix(shade,np.array([255.,245.,225.]),.73*np.exp(-((edge-outside-.095)/.155)**2)*ramp(-.06,.25,v)*(1-hair))
  if slot in (575,576) and n==0:
   extra=(u>.63)&(u<.88)&(v>.32)&(v<1.05)
   guard[extra]=1
  if slot==579 and n==1:
   guard[(u>1.04)&(u<1.24)&(v>.06)&(v<.29)&~protect]=1
  if slot==579 and n==0:
   guard[(u<-1.02)&(u>-1.25)&(v>-.08)&(v<.25)&~protect]=1
 if slot==579:
  # Follow the outer hairline at the two tiny borders where dark ink meets
  # similarly dark temple hair. A one-pixel stepped cut is visible at 2x.
  gy,gx=np.mgrid[b:d,a:c]+.5
  if n==1:
   edge=np.interp(gy,[126.,130.,134.,138.,144.,150.],[206.,206.2,206.,205.8,204.9,203.])
   band=(gx>edge-1.4)&(gx<edge+1.1)&(gy>127.4)&(gy<146.3)
   shade=mix(shade,mix(np.array([255.,205.,184.]),tone,ramp(-.52,.64,gx-edge)),band)
   guard[band]=1.
 if (slot,n) in EDGE:
  mul,base,dv=EDGE[slot,n];edge=(base+dv*v)*.01
  outside=mul*u
  guard*=1.-ramp(-pw*.57,.24*pw,outside-edge)
 if slot in (718,719) and n==1:
  guard[(u>-.8)&(u<-.36)&(v>.42)&(v<.92)]=1
 if slot==910 and n==0:
  guard[(u<-.93)&(u>-1.20)&(v>-.24)&(v<.22)]=1
 if slot==1132 and n==0:
  guard[(u>.34)&(u<.73)&(v>.7)&(v<1.17)]=1
 if slot in (187,178) and n in (1,2):
  # Rim lighting on the camera-right cheek rises into the lower lid.
  shade=mix(shade,np.array([255.,246.,218.]),ramp(.13,.89,u)*ramp(.09,.94,v)*.69)
 if slot==739:
  # Preserve the room's cool violet cast over the cheek.
  edge=np.clip(.56+.86*v-.19*u,0,1)
  shade=mix(shade,np.array([191.,158.,166.]),ramp(.10,.36,v)*(1-ramp(.35,.55,v))*.56)
 # Feather all four edges using the real complexion outside the old lash,
 # including the differently lit cheeks, without following the sclera.
 near=(1-ramp(.0,.24,boundary))
 warm=(raw[:,:,0]>239)&(raw[:,:,0]>raw[:,:,1]+5)&(raw[:,:,1]>raw[:,:,2]+5)
 natural=warm&(np.linalg.norm(raw-shade,axis=2)<43)&(v>ink-.5*w)
 delta=np.linalg.norm(raw-shade,axis=2)
 # Keep the actual complexion at the edge rather than truncating its field.
 # Use neighbouring warm pixels to anchor the surface under a painted stroke.
 normal=natural & (raw[:,:,0]>=251) & (raw[:,:,1]>skin[1]-18)
 if slot==739:normal=(delta<36.)&(raw[:,:,0]>164)
 edge_mix=near*normal*(1.-ramp(10.,40.,delta))
 shade=mix(shade,raw,edge_mix)
 # Fill the lower contour out to the next clean row. Blend the exterior with
 # its own in-place RGB before bilinear texture reconstruction to avoid dark
 # triangular seams from filtering the same lower ink twice.
 interior=(v>=ink+.54*w)&(np.abs(u)<.96)&(v>-.12)
 body=(guard>.001)
 valid=(normal|(delta<30.)) & (raw[:,:,0]>185)
 expand=body.copy()
 for pass_index in range(2):
  pad=np.logical_or.reduce([np.roll(expand,step,axis=(0,1)) for step in ((0,1),(0,-1),(1,0),(-1,0),(-1,-1),(1,1),(1,-1),(-1,1))])
  extension=pad & ~expand & interior & (v<fl+.155)
  if slot in (546,547,550,552,575,576,579,1071):
   extension&=(np.abs(u)<.90)
   extension&=(~protect)
  # Only heal antialias contamination near the lower rim and leave warm
  # blush or an existing glint intact.
  blend=ramp(7.,38.,delta)*(1.-ramp(.8*w,1.74*w,v-lower))
  if slot==739:blend*=.48
  clean=mix(raw,shade,np.where(valid,0.,blend))
  shade=np.where(extension[:,:,None],clean,shade)
  expand|=extension
 guard[expand&interior]=1.
 # Local harmonic continuation recovers the gradient from the original
 # brushwork on each cheek without propagating a one-pixel dark lash edge.
 target=shade.copy()
 change_zone=(guard>.0)&(v>ink+.85*w)&(v>-.18)&(np.abs(u)<1.18)&(shade[:,:,0]>205)
 for j in range(20):
  mean=(np.roll(target,1,0)+np.roll(target,-1,0)+np.roll(target,-1,1)+np.roll(target,1,1))*.25
  clean=(np.linalg.norm(mean-shade,axis=2)<40)&change_zone
  target=mix(target,mean,clean*.87)
 shade=mix(shade,target,ramp(.06,.48,v-ink)*change_zone)
 if slot not in (194,206,739,575,576,579):
  shade=lighting.restore(slot,n,shade,guard,raw,skin,u,v,ink,lower,w,pw)
 # The old eye corner is dark on both sides of a narrow strip of skin.
 # Address it after cheek extrapolation to avoid connecting it to an old tip.
 if slot==579 and n==0:
  edge=np.interp(gy,[153.,157.,162.,166.,170.,174.],[98.,100.,102.8,105.6,108.8,111.8])
  band=(gx>edge-4.4)&(gx<edge+2.)&(gy>157.7)&(gy<173.2)
  side=ramp(-.85,.78,edge-gx)
  rim=1.-ramp(.1,1.36,abs(gx-edge+.64))
  tone2=np.array([35.,34.,49.])-np.array([14.,14.,21.])*rim[:,:,None]
  col=mix(np.array([255.,243.,224.]),tone2,side)
  shade=mix(shade,col,band)
  guard[band]=1.
 if n==1 and slot in (546,547,1071,550,552):
  py,px=np.mgrid[b:d,a:c]+.5
  if slot==1071:py/=725/600;px/=967/800
  if slot in (546,547,1071):
   lo=np.interp(py,[225.,232.,238.,246.,257.],[656.6,656.6,658.,659.,661.])
   hi=np.interp(py,[225.,232.,238.,246.,257.],[666.,666.,666.,667.1,668.2])
   band=(py>=222.8)&(py<257.2)&(px>lo)&(px<hi+1.4)
   side=ramp(-.72,.65,px-hi)
   col=mix(underpaint,tone,side)
   half=1.94*(1.-np.clip((py-223.)/14.,0.,1.))**.68
   spot=(1-ramp(-.71,.69,abs(px-(662.1-(py-223.)*.237))-half))*(1-ramp(233.,237.,py))
   col=mix(col,tone,spot)
  else:
   lo=np.interp(py,[247.,258.,270.,279.],[642.2,645.4,647.3,648.])
   hi=np.interp(py,[247.,258.,270.,279.],[650.9,652.5,653.,651.7])
   band=(py>=250.)&(py<277.6)&(px>lo)&(px<hi+.3)
   side=ramp(-.67,.66,px-hi)
   col=mix(underpaint,tone,side)
  shade=mix(shade,col,band)
  guard[band]=1.
 if slot==579 and n==1:
  # The painted side lock is continuous through the original lash.
  # Its outer antialiasing remains on the source at every degree of closure.
  line=np.interp(gy,[122.,127.,132.,137.,143.,148.],[202.8,203.1,203.7,204.0,203.9,203.4])
  guard[gx>line]=0.
  native=(gy<125.4)&(gx>201.4)&(gx<203.2)
  guard[native]=0.
 if slot==579 and n==0:
  edge=np.interp(gy,[153.,157.,162.,166.,170.,174.],[98.,100.,102.8,105.6,108.8,111.8])
  shade=mix(shade,underpaint,ramp(0.,2.4,gx-edge)*(1.-ramp(2.4,5.2,gx-edge))*
            ramp(156.,162.,gy)*(1.-ramp(167.,172.,gy))*.41)
 shade,guard=contours.keep(slot,n,box,raw,shade,guard,underpaint)
 shade,guard=refine.details(slot,n,box,raw,shade,guard,underpaint,u,v,ink,lower,w)
 # Force an outer tap only on genuine lit skin, never on hair or line art.
 guard=np.where((guard>.001)&(guard<1.)&interior,1.,guard)
 # Blend a border only from matching source pixels, to keep ambient gradients
 # continuous. A texture edge with zero opacity holds no colour payload.
 coverage=np.rint(guard*255).astype(np.uint8)
 rgb=np.clip(np.rint(shade),0,255).astype(np.uint8)
 rgb[coverage==0]=0
 return np.dstack([rgb,coverage]),box,(u,v,ink,lower,top,fl)
def patch(r):
 im=np.array(gallery(r))
 parts=[fit_eye(r,n,e,im) for n,e in enumerate(eyes(r))]
 ix=[np.nonzero(p[:,:,3]) for p,_,_ in parts]
 x0=min(a+xx.min() for (_, (a,b,c,d),_), (yy,xx) in zip(parts,ix))-2
 x1=max(a+xx.max() for (_, (a,b,c,d),_), (yy,xx) in zip(parts,ix))+3
 y0=min(b+yy.min() for (_, (a,b,c,d),_), (yy,xx) in zip(parts,ix))-2
 y1=max(b+yy.max() for (_, (a,b,c,d),_), (yy,xx) in zip(parts,ix))+3
 out=np.zeros((im.shape[0],im.shape[1],4),np.uint8)
 for plate,(a,b,c,d),_ in parts:
  q=out[b:d,a:c]
  assert not ((q[:,:,3]>0)&(plate[:,:,3]>0)).any(),r['slot']
  q[plate[:,:,3]>0]=plate[plate[:,:,3]>0]
 assert 0<=x0<x1<=im.shape[1] and 0<=y0<y1<=im.shape[0]
 # One texel of colour bleed only, sourced exclusively from the patch.
 # Zero-alpha texels further away carry no data, including between actors.
 outview=out[y0:y1,x0:x1]
 for di,dj in ((-1,0),(1,0),(0,-1),(0,1),(-1,-1),(1,1),(-1,1),(1,-1)):
  other=np.roll(outview,(di,dj),axis=(0,1))
  inside=(other[:,:,3]>0)&(outview[:,:,3]==0)
  outview[inside,:3]=other[inside,:3]
 return out[y0:y1,x0:x1],list(map(int,(x0,y0,x1-x0,y1-y0)))
def review(slots,label):
 # Numeric eye charts, no scene playback. The second column isolates the fill
 # under the procedural lashes so that displaced strands cannot hide in ink.
 tiles=[]
 font=ImageFont.truetype('C:/Windows/Fonts/consola.ttf',14)
 for slot in slots:
  r=selected[slot];src=np.asarray(gallery(r))
  for n,e in enumerate(eyes(r)):
   pp,(a,b,c,d),info=fit_eye(r,n,e,src);u,v,ink,low,top,fl=info
   orig=src[b:d,a:c]
   tile=Image.new('RGB',(360,158),(30,30,33));dr=ImageDraw.Draw(tile)
   ay,ax=np.nonzero(pp[:,:,3]);y1=max(0,ay.min()-5);y2=ay.max()+6;x1=max(0,ax.min()-5);x2=ax.max()+6
   lit=mix(orig.astype(float),pp[:,:,:3],pp[:,:,3]/255.)
   for j,view in enumerate([orig,lit]):
    im=Image.fromarray(view.astype(np.uint8)).crop((x1,y1,x2,y2));s=min(176/im.width,132/im.height)
    im=im.resize((round(s*im.width),round(s*im.height)),Image.Resampling.BILINEAR)
    tile.paste(im,(180*j+88-im.width//2,66-im.height//2))
   dr.text((5,137),f"{slot} {r['row']['label']}  {n}",font=font)
   tiles.append(tile)
 for page in range(0,len(tiles),24):
  out=Image.new('RGB',(1440,158*min(6,(len(tiles)-page+3)//4)))
  for i,im in enumerate(tiles[page:page+24]):
   out.paste(im,(360*(i%4),158*(i//4)))
  out.save(T/f'fit-{label}-{page//24}.png')
def build():
 binary=bytearray();cards={}; galleryids=set(read(D/'age-rating-r01.json')['all_ages_gallery_entries'])
 for slot,r in selected.items():
  if r['detail'].get('paired'):continue
  card=deepcopy(r['detail'])
  assert r['row']['id'] in galleryids and links[r['row']['id']]['id']==r['card']
  rgba,rect=patch(r);block=rgba.tobytes()
  card['iris_patch']=dict(region=rect,size=r['row']['image']['size'],rect=links[r['row']['id']]['rect'],offset=len(binary),bytes=len(block),digest=digest(block))
  cards[r['card']]=card;binary+=block
 assert len(cards)==48
 target=W/sys.argv[2]
 material={'project/motion/events/iris3.bin':bytes(binary),'cards.json':(json.dumps(cards,separators=(',',':'),sort_keys=True,ensure_ascii=False)+'\r\n').encode('utf8')}
 for path,content in material.items():
  p=target/path
  if p.exists():
   if p.read_bytes()!=content:raise RuntimeError('refused to overwrite a frozen revision: '+str(p))
  else:
   with p.open('xb') as f:f.write(content)
 print(len(cards),len(binary),digest(binary))
if __name__=='__main__':
 if sys.argv[1]=='proof':review([int(s) for s in sys.argv[3:]] or [s for s,r in selected.items()if not r['detail'].get('paired')],sys.argv[2])
 if sys.argv[1]=='build':build()
