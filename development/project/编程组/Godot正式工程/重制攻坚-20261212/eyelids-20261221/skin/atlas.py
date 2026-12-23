"""Compile the native-resolution eye surfaces for the three legacy shaders.
Only admitted, all-ages entries from the frozen mapping are read. No full frames
are shipped. Run with python -B; optional diagnostic sheets go to the QA root.
"""
from chart import *
from refine import boundary as clip_foreground,donor_bound,hiyori
from PIL import ImageDraw
from sheet import make
from functools import lru_cache
import copy
surf=(E/'surface.gd').read_text('utf8')
finish=json.loads('{'+surf.split('const FINISH := {')[1].split('\n}')[0].rstrip().rstrip(',')+'}')
def js(name):return json.loads((D.parent/'integration'/name).read_bytes())
lookup={r['slot']:r for r in J}
story_only={190,193,196,197,464,490,537,652,662,674,729,735,859,984}
kob={546,547,550,552,575,576,1071}
def cases():
 asuka=js('asuka-r03.json')
 for r in J:
  k=r['slot']
  if k in kob:continue
  if k==195:
   d=next(iter(asuka.values()))
   r=dict(r,card=next(iter(asuka)),detail=d)
   links[r['row']['id']]={'image':r['row']['image'],'rect':[0,0,800,600]}
  elif k==201:r=dict(r,detail=asuka[r['card']])
  elif k not in story_only and r not in old:continue
  yield r
 for k,s in js('story-override.json').items():
  if s['slot']==206 or s['story']['mode']!='motion':continue
  a=s['story'];sh=a['sha']
  links[k]={'image':{'size':a['size']},'rect':a['rect']}
  yield dict(s,row={'id':k,'label':s['label'],'image':{'file':'image-library/objects/'+sh[:2]+'/'+sh+'.png','sha256':sh}})
def sat(t):return np.clip(t,0.,1.)
def smooth(a,b,x):
 t=sat((x-a)/(b-a));return t*t*(3.-2.*t)
def mix(a,b,m):return a+(b-a)*m[...,None]
def rgb(x):return np.clip(x+.5,0.,255.).astype('uint8')
def filtered(arr,rad):
 # Separable tent convolutions (two identical box passes). No zero-colour
 # samples contribute to the denominator, even beside the black hairline.
 if rad<1:return arr
 for axis in (1,0,1,0):
  p=[(0,0),(0,0),(0,0)];p[axis]=(rad+1,rad)
  q=np.cumsum(np.pad(arr,p,mode='edge'),axis)
  arr=((q[2*rad+1:]-q[:-2*rad-1]) if axis==0 else (q[:,2*rad+1:]-q[:,:-2*rad-1]))/(2*rad+1)
 return arr
def sampled(pic,x,y):
 h,w=pic.shape[:2]
 x=np.clip(x-.5,0,w-1.001);y=np.clip(y-.5,0,h-1.001)
 i=x.astype(int);j=y.astype(int)
 return mix(mix(pic[j,i],pic[j,i+1],x-i),mix(pic[j+1,i],pic[j+1,i+1],x-i),y-j)
def surface(pic,skin,eligible,w):
 # Integrate near and far samples independently so a side light has a short
 # falloff along the cheek, yet never leaks eye whites into the hidden area.
 diff=pic-skin
 dist=np.sqrt((diff*diff).sum(-1))
 rg=(pic[:,:,0]-pic[:,:,1]);rb=(pic[:,:,0]-pic[:,:,2])
 test=(1-smooth(28.,88.,dist))*(1-smooth(28.,64.,np.abs(rg-skin[0]+skin[1])))
 test*=1-smooth(26.,74.,np.abs(rb-skin[0]+skin[2]))
 test*=smooth(min(1.,(skin[0]-skin[2])*.15),max(2.,(skin[0]-skin[2])*.7),rb) if skin[0]>skin[2]+12 else 1
 test*=eligible
 weighted=np.dstack([pic*test[...,None],test])
 out=np.broadcast_to(skin,pic.shape)
 for scale in (5.4,2.35,1.1,.44):
  blur=filtered(weighted,max(1,round(w*scale)))
  value=blur[:,:,:3]/np.maximum(blur[:,:,3:],.0001)
  out=mix(out,value,smooth(.003,.108,blur[:,:,3]))
 return out
def field(e,fix,u):
 knots=np.array(e.get('knots',np.linspace(e['lo'],e['hi'],17)))
 line=np.array(e['line'],float)
 for j,k in enumerate(['top','inside','floor','middle']):
  for x,v in fix.get(k,{}).items():line[int(x),j]=v
 return [np.interp(u,knots,y)for y in line.T]
def frame_xy(r,e,xx,yy):
 c=math.cos(e['angle']);s=math.sin(e['angle'])
 ox,oy=origin(r,e);mx,my=metric(r,e)
 a=(xx-ox)/mx;b=(yy-oy)/my
 return c*a+s*b,c*b-s*a
@lru_cache(None)
def hiy():
 return raw(lookup[493]).astype(float)
@lru_cache(None)
def nar_side():
 r=lookup[655]
 assert label(r)=='NAR02A'
 assert hashlib.sha256(src(r).read_bytes()).hexdigest()==r["row"]["image"]["sha256"]
 return raw(r).astype(float)

def iris_band(r,e,i,pic,xx,yy):
 s=r['slot'];fp=r["detail"].get("finish",finish.get(r["detail"].get("sha256",""),{})).get(str(i),{})
 u,v=frame_xy(r,e,xx,yy);a,b,c,d=field(e,fp,u)
 l=e['lo'];rgt=e['hi'];w=e['weight'];ux=(u-l)/(rgt-l);wing=abs(ux*2-1);scale=float(np.mean(metric(r,e)))
 edge=max(.85/scale,w*.12)
 side=np.minimum(u-l,rgt-u)
 t=v-a;low=c-v
 if s in (195,196,197) and i==2:
  low+=2.5
  fp=dict(fp,pad=[fp.get('pad',[0,0])[0],fp.get('pad',[0,0])[1]+5])
 ref=np.array(e['skin'])*255.
 val=(pic[:,:,0]*.28+pic[:,:,1]*.57+pic[:,:,2]*.15)
 lum=ref@np.array([.28,.57,.15])
 light=pic.max(2)-pic.min(2)
 safe=np.maximum.reduce([-t,-low,-side])
 available=smooth(w*.21,w*.6+edge,safe)
 skin=surface(pic,ref,available,w*scale)
 if s in (188,1015) and i==1:
  # The white flare lies beyond the cheek. The anchor in these cards
  # samples that flare. Rebuild the slanted transition from the row below.
  scale_x=shape(r)[0]/800.
  donor=raw(r).astype('float32')
  px=xx+.22*(201.*scale_x-yy)
  px=np.clip(px,286.*scale_x,333.*scale_x)
  skin=sampled(donor,px,np.full_like(xx,201.*scale_x))
  lum=213.
 if s==201:
  # Extend the painted red bounce underneath the lower eyelid without
  # replacing any of the short blush strokes beyond the contour.
  px=xx+(1. if i==0 else -.6)
  py=(129. if i==0 else 123.)-.28*(xx-(249. if i==0 else 534.))
  lift=sampled(pic,px-xx[0,0]+.5,py-yy[0,0]+.5)
  amount=smooth(215.,245.,lift[:,:,0])*smooth(134.,180.,lift[:,:,1])*smooth(.37,.98,(v-a)/(c-a).clip(1))
  skin=mix(skin,lift,amount*.61)
 delta=np.sqrt(((pic-skin)**2).sum(-1))
 chroma=(pic[:,:,0]-pic[:,:,2])-(skin[:,:,0]-skin[:,:,2])
 alike=(1-smooth(5.,35.,delta))*(1-smooth(5.,25.,np.abs(chroma)))
 depth=sat((v-a)/(c-a).clip(1))
 # Every edge starts from the painted marks, then receives a subpixel
 # antialias extension. The RGB of inactive voxels is never used as black.
 pad=fp.get('pad',[0,0]);left=u-l+pad[0];right=rgt-u+pad[1]
 for key in ['left','right']:
  if key not in fp:continue
  p=fp[key];boundary=np.interp(v,p[::2],p[1::2])
  if key=='left':left=np.minimum(left,u-boundary)
  else:right=np.minimum(right,boundary-u)
 mask=smooth(-1.2*edge,-.08*edge,np.minimum(left,right))
 mask*=smooth(-1.48*edge,-.32*edge,t)*smooth(-1.9*edge-.48*w,-.12*edge-.28*w,low)
 # Original complexion, highlights, blush and lower lash surroundings are
 # left intact wherever the aperture ends.
 tissue=np.maximum(smooth(.47,.87,wing),smooth(.59,.83,depth))
 tissue=np.maximum(tissue,1.-smooth(.02,.19,depth))
 # A near-skin antialias pixel *on* the lower bristles is not a cheek.
 # Admit real skin only in a connected neighbourhood free from old ink.
 support=filtered((1.-smooth(12.,48.,delta))[...,None],max(1,round(1.25*scale)))[:,:,0]
 tissue*=smooth(.57,.945,support)
 skin=mix(skin,pic,alike*tissue)
 hair=1-smooth(lum-64.,lum-26.,val)
 # The painted top is an open lash, not always the skin boundary. Extend the
 # original lock tangents into the small part covered by that ink only.
 if s not in (491,492):
  strands=e.get('fringe',[])
  if 'roots'in fp:strands=[a+[0,0,0]for a in fp['roots']]
  if 'keep'in fp:strands=[strands[n]for n in fp['keep']]
  if s in (195,196,197) and i==2:strands=js('takashi.json')[str(s)]
  if s==464 and i==0:
   strands=[[-10.,2.,1.,11.,.32,.15,.14],[4.,19.,19.,16.,.38,.21,.20],[-29.,-22.,-21.,8.,.34,.15,.15]]
  if s==537 and i==0:
   strands=[[-26.,-5.,-12.,12.,.38,.16,.11],[2.,23.,18.,14.,.36,.15,.12]]
  if s==984 and i==0:strands=[]
  if s in (464,537):strands=js('locks.json')[str(s)][i]
  if s in (465,466) and i==0:strands=strands[:4]
  if s==496 and i==0:strands=[]
  if s==1084 and i==1:
   strands=[[296.,304.,306.,12.,.31,.34,.35],[314.,331.,332.,14.,.35,.38,.39],
            [337.,351.,349.,21.,.35,.39,.4],[359.,375.,373.,17.,.31,.35,.36],
            [377.,390.,394.,17.,.34,.38,.4]]
  if s==1095 and i==0:
   strands=[[148.,165.,166.,17.,.26,.24,.33],[185.,204.,197.,17.,.22,.22,.32],
            [222.,238.,235.,12.,.20,.20,.31]]


  for x0,x1,tip,h,*dye in strands[:5]:
   dye=dye[:3]
   if x1-x0<1:continue
   mid=(x0+x1)*.5; top=field(e,fp,mid)[0]
   h=min(h*.89,w*2.1)
   start=v-(top-.17*w)
   rate=sat(start/max(h,.1))
   dx=(tip-mid)*rate;size=(x1-x0)*.5
   rad=size*(1.-rate*(.77+.23*rate))
   rel=(u-mid-dx); bound=rad-abs(rel)
   opacity=smooth(-.83*edge,.58*edge,bound)*(1-smooth(.74,1.,rate))
   opacity*=smooth(-.62*w,-.05*w,start)
   sx=mid+np.clip(rel,-size,size)
   sy=field(e,fp,sx)[0]-.53*w
   coords=project(r,e,sx.ravel(),sy.ravel()).reshape(*sx.shape,2)
   sample=sampled(pic,coords[:,:,0]-xx[0,0]+.5,coords[:,:,1]-yy[0,0]+.5)
   if max(dye)>0:
    trust=1-smooth(30,108,np.linalg.norm(sample-np.array(dye)*255,axis=2))
    sample=mix(.98*np.array(dye)*255,sample,.25+.62*trust)
   opacity*=1-smooth(lum-55.,lum-22.,sample.mean(2))
   sample*=1.-.105*(1-smooth(-.2*edge,1.8*edge,bound))[...,None]
   skin=mix(skin,sample,opacity)
   # No extrapolated colour over a visible, unobscured lock.
   skin=mix(skin,pic,opacity*hair*(1-smooth(-edge*.32,edge*.66,t)))
 # Preserve explicit brow traces and material outside interrupted corners.
 if fp.get('brow'):
  br=fp['brow'];ybr=np.interp(u,br[::2],br[1::2])
  mask*=1-(1-smooth(fp.get('brow_width',0),fp.get('brow_width',0)+edge,abs(v-ybr)))*smooth(br[0]-edge,br[0],u)*(1-smooth(br[-2],br[-2]+edge,u))
 outer=smooth(.74,1.,wing)
 mask*=1.-outer*smooth(.43,.76,depth)*hair*(1.-smooth(-.2*w,.13*w,side))
 if s in (491,492):
  # Native closed drawing HIY13B has the same face and hair, a different
  # brow and lip. Admit only the closed eyelid and locks within the eye.
  donor=hiy()[yy.astype(int),xx.astype(int)]
  pen=hiyori(xx,yy,i)
  # Peel the original brush off its background. Carry the eyelid highlights
  # and the discrete hair ends, preserving the upper eyebrow from this card.
  # Interpolate the actual closed-drawing cheek across the ink, between
  # the two painted light gradients beside its top and bottom edges.
  if i==0:
   sx=np.clip(xx,231.,321.)
   y1=280.-.243*(sx-230.)
   y2=310.-.224*(sx-230.)
  else:
   sx=np.clip(xx,406.,489.)
   y1=245.-.088*(sx-410.)
   y2=276.-.071*(sx-410.)
  upper=sampled(hiy(),sx,y1)
  lower=sampled(hiy(),sx,y2)
  valid=(donor[:,:,0]>244.)&(donor[:,:,1]>196.)&(donor[:,:,2]<227.)&(pen<.025)
  replacement=surface(donor,np.array([255.,237.,211.]),valid.astype(float),6.)
  interpolated=mix(upper,lower,smooth(y1,y2,yy))
  q=np.minimum(upper[:,:,1],lower[:,:,1])
  interpolated=mix(replacement,interpolated,smooth(202.,227.,q)*.85)
  interpolated=filtered(interpolated,4)
  if i==0:interpolated=mix(interpolated,replacement,np.full_like(xx,.90))
  skin=mix(donor,interpolated,smooth(.0,.61,pen))

  mask=np.maximum(mask,smooth(-2.3*edge,-.5*edge,side)*smooth(-2.25*edge,-.49*edge,t)*smooth(-.57*w-1.5*edge,-.31*w,low))
  mask=np.maximum(mask,smooth(.0,.16,pen))
  mask*=donor_bound(i,xx,yy)
  # The original open brush was painted across the outer hair. Its
  # last few pixels are restored from the registered closed donor too.
  if i==0:
   mask=np.maximum(mask,smooth(205.,210.,xx)*(1.-smooth(217.,222.,xx))*smooth(266.,273.,yy)*(1.-smooth(291.,296.,yy)))
  else:
   mask=np.maximum(mask,smooth(494.,499.,xx)*(1.-smooth(514.,519.,xx))*smooth(223.,231.,yy)*(1.-smooth(251.,256.,yy)))
   mask=np.maximum(mask,smooth(388.,395.,xx)*(1.-smooth(404.,408.,xx))*smooth(214.,221.,yy)*(1.-smooth(227.,232.,yy)))
  if i==0:
   mask=np.maximum(mask,smooth(215.,218.,xx)*(1-smooth(320.,324.,xx))*smooth(267.,273.,yy)*(1-smooth(306.,311.,yy)))
  else:
   mask=np.maximum(mask,smooth(393.,398.,xx)*(1-smooth(488.,493.,xx))*smooth(235.,241.,yy)*(1-smooth(274.,278.,yy)))
 else:
  # Outer, measured lower fringe and sclera. Extra coverage is admitted only
  # where the measured colour diverges from the neighbouring complexion.
  more=smooth(-1.7*edge,-.28*edge,low)*smooth(-1.7*edge,-.51*edge,t)*smooth(-.76*edge,.08*edge,side)
  mask=np.maximum(mask,more*(1-smooth(.64,.95,wing)))
  regions={
   (464,0):[(153.,188.5,4.2,4.5),(181.,162.,5.4,2.55)],
   (537,0):[(186.5,169.,4.8,6.1),(187.,173.,5.7,2.5)],
   (587,0):[(130.,176.,4.,6.)],
   (861,0):[(185.,268.,9.7,7.3),(188.,273.5,10.1,3.4),(181.,273.,5.,4.7)],
   (862,0):[(185.,268.,9.7,7.3),(188.,273.5,10.1,3.4),(181.,273.,5.,4.7)],
   (663,0):[(893.,203.,3.6,12.),(896.,188.,6.4,6.5),(891.,210.,3.,6.)],
   (981,2):[(497.8,169.,2.6,4.),(500.2,173.3,2.5,4.),(502.7,177.2,2.5,4.),(504.,181.1,2.,4.)],
   (984,0):[(308.2,183.5,1.7,4.4)],
   (465,0):[(512.,232.,6.6,6.1),(517.1,232.5,3.95,7.2),(517.,224.,3.0,3.8)],
   (466,0):[(512.,232.,6.6,6.1),(517.1,232.5,3.95,7.2),(517.,224.,3.0,3.8)],
   (496,0):[(165.6,190.,4.5,2.8),(168.,191.6,3.4,2.5)]}
  if s in (195,196,197):regions[s,0]=[(137.,170.5,4.,5.),(140.,173.,3.5,2.8)]
  for cx,cy,rx,ry in regions.get((s,i),[]):
   spot=1.-smooth(.76,1.26,np.hypot((xx-cx)/rx,(yy-cy)/ry))
   mask=np.maximum(mask,spot)
   skin=mix(skin,surface(pic,ref,available,w*scale),spot)
  if s in (469,470,476,477,201,480,481,195,196,197):
   # The cheek catches oblique light. Extend its true gradient from immediately
   # below the hidden lash and keep surrounding hatching intact.
   band=smooth(.44,.87,depth)*smooth(4.,20.,delta)
   clean=(pic[...,0]>232.)&(pic[...,1]>146.)&(abs(chroma)<37.)&(safe>0.)
   lightfield=surface(pic,ref,clean.astype(float),w*scale*.58)
   skin=mix(skin,lightfield,.39*band*smooth(165.,221.,skin[...,0]))
  if s in (195,196,197,201,469,470,476,477,662,663):
   # The source has a white overshoot immediately outside the ink. Its
   # naturally varying cheek-side colour is sampled across this narrow halo.
   zone=smooth(-7.*edge,-3.*edge,low)*smooth(.42,.91,depth)*smooth(.3*edge,4.*edge,side)
   col=mix(pic,skin,mask)
   guide=(1.-smooth(17.,42.,np.linalg.norm(col-ref,axis=2)))*smooth(195.,234.,col[...,0])
   work=filtered(np.dstack([col*guide[...,None],guide]),max(2,round(w*scale*.59)))
   repaired=work[:,:,:3]/np.maximum(.001,work[:,:,3:])
   amount=zone*guide*smooth(.20,.63,work[:,:,3])
   skin=mix(skin,repaired,amount*.90)
   mask=np.maximum(mask,amount)
  if s in (662,663):
   # The bright fringe along the lower dark pen and the corner shadow in
   # these portraits extend beyond the old floor. Track real skin further
   # down the cheek to retain the warmer blush below the hinge.
   zone=smooth(.54,.91,depth)*smooth(-7.*edge,-3.*edge,low)*smooth(-1.,3.,side)
   inside=zone*smooth(220.,250.,skin[:,:,0])
   if s==663:
    inside=np.maximum(inside,smooth(.18,.48,depth)*smooth(-3.,1.,side)*smooth(-5.*edge,-2.*edge,low)*smooth(220.,250.,skin[:,:,0]))
   shade=surface(pic,ref,(safe>4.2*edge).astype(float),w*scale*.87)
   skin=mix(skin,shade,inside*.86)
   mask=np.maximum(mask,inside)
  unit=2. if s==615 and shape(r)[0]==1600 else 1.
  if s in (654,656):
   # NAR02A has a different smiling mouth, crease and gaze. Use just the
   # two side-lock fragments, pixel-registered where the open ink overlaps.
   hair=nar_side()[yy.astype(int),xx.astype(int)]
   if i==0:
    edge=np.interp(yy,[240.,255.,266.,272.,279.,288.,295.,302.,309.,316.,323.,332.],
                      [362.3,363.2,363.5,363.2,363.5,364.6,367.0,369.9,372.8,376.5,381.9,390.])
    # Keep the entire long, tapered end untouched, even through the blush.
    free=smooth(-1.,.75,xx-edge)
    nick=smooth(258.,263.,yy)*(1.-smooth(273.,277.,yy))*smooth(351.,354.,xx)*(1.-smooth(364.,366.,xx))
    skin=mix(hair,skin,free)
    mask=np.maximum(mask*free,nick)
   else:
    edge=np.interp(yy,[280.,296.,304.,312.,320.,326.,332.,340.,346.],
                      [595.8,592.4,589.6,586.6,583.7,580.9,578.2,574.8,571.3])
    lock=smooth(-1.4,.35,xx-edge)
    # The donor smile grazes the innermost edge after row 329. Its ink
    # is excluded; only the blue and grey strands belong to this patch.
    pick=smooth(293.,299.,yy)*(1.-smooth(332.,337.,yy))*(1.-smooth(597.,601.,xx))
    pick*=1.-smooth(323.,333.,yy)*(1.-smooth(0.,4.,xx-edge))
    skin=mix(skin,hair,lock)
    mask=np.maximum(mask*(1.-smooth(.03,.97,lock)),pick*smooth(-2.,-.8,xx-edge))
  else:
   skin,mask=clip_foreground(s,i,xx/unit,yy/unit,pic,mask,skin)
 # Alpha is binary in the art and translucent only *outside* the paint.
 # Precompose the antialiased boundary, pad one source pixel with actual
 # untouched cheek/hair, avoiding double interpolation at native resolution.
 skin=mix(pic,skin,mask)
 # Suppress subpixel ringing introduced by the old lash and its white halo.
 # A normalized, masked convolution excludes hair, ink and saturated blush.
 # Feather into the existing cheek only within the width of the painted lash.
 if s not in (491,492):
  reach=max(1.45,scale*w*.46)
  fy=smooth(-reach*1.6,-reach*.60,low*scale)*smooth(.46,.73,depth)*smooth(-edge*1.4,edge*.3,side)
  active_zone=smooth(.001,.43,mask)*fy
  if np.any(active_zone):
   lightness=(skin-ref).astype('float32')
   weight=1.-smooth(22.,58.,np.linalg.norm(lightness,axis=2))
   weight*=smooth(-2.6*reach,-reach*.5,low*scale)
   blend=filtered(np.dstack([skin*weight[...,None],weight]),max(1,round(reach*.48)))
   clean=blend[:,:,:3]/np.maximum(blend[:,:,3:],.001)
   skin=mix(skin,clean,weight*active_zone*smooth(.20,.61,blend[:,:,3])*.94)
 active=(mask>.004).astype(float)
 ring=np.maximum.reduce([np.roll(active,(dx,dy),axis=(0,1))for dx in (-1,0,1)for dy in (-1,0,1)])
 mask=ring
 return np.dstack([rgb(skin),rgb(mask*255)])
def compile_one(r,proof):
 src0=src(r);assert hashlib.sha256(src0.read_bytes()).hexdigest()==r["row"]["image"]["sha256"]
 source=raw(r);assert source.shape[1::-1]==tuple(shape(r))
 data=np.zeros((*source.shape[:2],4),dtype='uint8')
 for i,e in enumerate(eyes(r)):
  x,y,w,h=box(r,e,max(12.,2.7*e['weight']))
  assert w>0 and h>0,(r['slot'],i,x,y,w,h)
  yy,xx=np.mgrid[y:y+h,x:x+w]+.5
  img=source[y:y+h,x:x+w].astype(float)
  patch=iris_band(r,e,i,img,xx,yy)
  assert patch[:,:,3].max()>235,(r['slot'],i)
  tgt=data[y:y+h,x:x+w]
  tgt[(tgt[:,:,3]==0)|(tgt[:,:,3]<patch[:,:,3])]=patch[(tgt[:,:,3]==0)|(tgt[:,:,3]<patch[:,:,3])]
  if proof is not None:
   a,b,l,k=box(r,e);sx=slice(a-x,a-x+l);sy=slice(b-y,b-y+k)
   view=mix(img,patch[:,:,:3],patch[:,:,3]/255.)
   proof.append((f"{r['slot']}.{i}",[Image.fromarray(rgb(z[sy,sx]))for z in [img,view]]))
 iy,ix=np.where(data[:,:,3]>0)
 x0=max(0,int(ix.min())-3);x1=min(source.shape[1],int(ix.max())+4)
 y0=max(0,int(iy.min())-3);y1=min(source.shape[0],int(iy.max())+4)
 data=data[y0:y1,x0:x1]
 if r['slot'] in (491,492):
  extra=hiy()[y0:y1,x0:x1]
  yy,xx=np.mgrid[y0:y1,x0:x1]+.5
  matte=np.maximum(hiyori(xx,yy,0),hiyori(xx,yy,1))*255.
  data=np.concatenate([data,np.dstack([rgb(extra),rgb(matte)])],axis=0)
 h,w=data.shape[:2]
 blob=data.tobytes()
 descriptor=dict(region=[x0,y0,w,h],rect=frame(r).tolist(),size=shape(r).tolist(),bytes=len(blob),digest=hashlib.sha256(blob).hexdigest())
 return blob,descriptor
def build(dest,only=None,proof=None):
 dest.mkdir(exist_ok=True,parents=True)
 table={};byhash={};out=bytearray()
 for r in cases():
  if only and r['slot'] not in only:continue
  raw_patch,desc=compile_one(r,proof)
  if desc['digest']not in byhash:
   byhash[desc['digest']]=len(out);out.extend(raw_patch)
  desc['offset']=byhash[desc['digest']]
  assert r['card']not in table
  table[r['card']]=desc
 f=dest/'project/motion/events/iris.bin';f.parent.mkdir(parents=True,exist_ok=True)
 f.write_bytes(out)
 (dest/'patch.json').write_text(json.dumps(table,indent=1,ensure_ascii=False)+'\n',encoding='utf8')
 print(len(table),len(byhash),len(out),hashlib.sha256(out).hexdigest())
if __name__=='__main__':
 proof=[]
 build(U/'atlas',set(map(int,sys.argv[1:])),proof)
 make(proof,'surface',2,5,12,(136,107))




