"""Build formal links and signed calibration records for already-entitled ordinary illustrated scenes."""
from pathlib import Path
import json,hashlib,csv,collections,re,math,os
R=next(x for x in Path(__file__).resolve().parents if (x/'Galgame.md').is_file());Proj=R/'工程/我们没有翅膀——格雷塔迦露德与柳木原'
Y=Proj/'编程组/Godot正式工程/重制攻坚-20261212';B=Y/'portrait-reuse-20261220';T=R/'临时/Wingless-PortraitReuse-20261220';O=B/'otv-fit';W=T/'otv-fit';S=Y/'stage210-20261220/portraits';fd=R/'成品/我们没有翅膀 重制版/formal_data';li=fd/'image-library'
read=lambda p:json.loads(p.read_bytes())
tsv=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig'),delimiter='\t'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
import sys,io
W=Y/'polish-20261221/cg';Temp=R/'临时/Wingless-Polish-20261221/cg';BR=Y/'cg-breath-20261220';M=Y/'motion-20261220/events';Gal=Y/'gallery-20261220/mapping';S=Y/'stage210-20261220/motion'
sys.path.insert(0,str(Y/'ui-r40/release'))
from pck40 import parse
pack=T/'release2/portrait02/Wingless.pck'
raw=pack.read_bytes()
assert hashlib.sha256(raw).hexdigest()=='09e79587b54e95d1a6a9eb6a68cc8ae888d421998aaa7762a701580af8d1dc34'
base=parse(raw);E='motion/events/'
txt=lambda n:base[E+n].decode()
idx=json.loads(txt('index.json'))['items']; links=json.loads(txt('links.json'))
cov=read(BR/'motion/coverage-r01.json')
cam=[json.loads(l)for l in (BR/'census/events.jsonl').read_bytes().splitlines()]
ng={k:v for k,v in cov['gallery'].items() if v['eye']!='admitted'}
ns={k:v for k,v in cov['story'].items() if v['eye']!='admitted'}
album=read(fd/'gallery-catalog/index.json')['pictures']
pic={r['id']:r for r in album}; block=set(read(fd/'age-rating-r01.json')['gallery_entries'])
catalog={r['id']:r for r in cam if r['grade']=='general' and r['gate']=='all_ages'}
assert set(links['gallery'])<=set(catalog) and not block&set(catalog)
import math,copy
import numpy as np
from PIL import Image
age=read(fd/'age-rating-r01.json')
assert sha(BR/'census/events.jsonl')=='8d23200cbdbf8bad36d00faff559414408de6c357a3e6875b8b5c29c541bea97'
assert sha(fd/'gallery-catalog/index.json')=='77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059'
assert sha(fd/'age-rating-r01.json')=='550d61a1c743da42509667893687a393e270c3f4b994c6d8942c223d32ca6bcf'
assert set(catalog)<=set(age['all_ages_gallery_entries']) and len(catalog)==433
assert sha(Y/'ui-r40/release/pck40.py')=='398bdb9f9579b18543d70cc0665560bf6f5d0fd3fbc840b9bbc58c3bb5ac74b7'
assert len(ng)==101 and len(ns)==158 and len(links['story'])==440 and len(links['gallery'])==229
def digest(b):return hashlib.sha256(b).hexdigest()
def payload(z):return (json.dumps(z,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n').encode()
def put(q,data):
 if '--emit'in sys.argv and not q.exists():
  q.parent.mkdir(parents=True,exist_ok=True)
  with q.open('xb')as f:f.write(data)
 assert q.read_bytes()==data,q
def raster(p,h,dims):
 assert sha(p)==h,p
 with Image.open(p)as im:
  assert list(im.size)==dims and im.format=='PNG'
  if 'A' in im.getbands():assert im.getextrema()[-1]==(255,255)
  return im.convert('RGB')
def gallery(i):
 row=catalog[i];a=pic[i]['image']
 assert i in catalog and not row['positive_h_label']and a['sha256']==row['catalog_sha']
 return raster(fd/a['file'],a['sha256'],a['size'])
def clean(x):return [round(float(q),4)for q in x]
def measured_eye(e,im,w,h,closed):
 corners=np.array(e['corners'],float)
 ax=corners[1]-corners[0];width=float(np.linalg.norm(ax))
 assert width>=8
 ax/=width;normal=np.array([-ax[1],ax[0]])
 center=corners.mean(0);basis=np.stack([ax,normal],axis=1)
 top=(np.array(e['top'],float)-center)@basis
 bot=(np.array(e['bottom'],float)-center)@basis
 seg=np.vstack([top,bot[-2::-1]])
 assert np.isfinite(seg).all()
 # Intersect the actual polygon, rather than fitting an axis-aligned ellipse.
 left,right=min(seg[:,0]),max(seg[:,0]);xs=np.linspace(left+.01,right-.01,17)
 def pair(x):
  cross=[y1+(y2-y1)*(x-x1)/(x2-x1) for (x1,y1),(x2,y2) in zip(seg,seg[1:]) if min(x1,x2)<=x<=max(x1,x2)and x2!=x1]
  assert len(cross)>=2
  return min(cross),max(cross)
 up,low=np.array([pair(x)for x in xs]).T
 d=low-up;depth=max(d);assert depth>2
 thick=min(max(1.15,float(e.get('thickness',width*.092))),depth*.36)
 sk=np.round(e['skin']).astype(int);x,y=sk
 assert 0<=x<w and 0<=y<h
 skin=np.median(im[max(0,y-1):y+2,max(0,x-1):x+2],axis=(0,1))/255.
 def probe(plate,xs,ys):
  p=center+np.stack((xs,ys),axis=-1)@basis.T
  return plate[np.clip(p[...,1].astype(int),0,h-1),np.clip(p[...,0].astype(int),0,w-1)].astype(float).mean(axis=-1)
 sample_x,sample_f=np.meshgrid(xs,np.linspace(.0,1.,41))
 yy=up+sample_f*d
 lum=probe(im,sample_x,yy)
 # Upper-lash measurements and local colour limits remain in original-pixel units.
 rim=np.minimum(up+thick*(1-.35*np.linspace(-1,1,17)**2),up+d*.5)
 meet=up+d*.66
 reference=0
 if closed is not None:
  ink=probe(closed,sample_x,yy);observed=[]
  for j in range(2,15):
   col=ink[:,j];valid=(col<min(137.,np.quantile(col,.84)-45))&(sample_f[:,j]>.18)&(sample_f[:,j]<.95)
   if 1<=valid.sum()<25:
    observed.append([xs[j]/width,float(np.median(yy[valid,j]))])
  if len(observed)>=7:
   a,b=np.array(observed).T;qq=np.polyfit(a,b,2)
   re=np.abs(b-np.polyval(qq,a))
   if np.median(re)<max(1.75,thick*.65):
    guide=np.polyval(qq,xs/width)
    meet=np.clip(guide,up+.25*d,up+.88*d)
    reference=len(a)
 curve=[clean(q) for q in zip(up,rim,low,meet)]
 entry={'angle':round(math.atan2(ax[1],ax[0]),7),'factor':1,'lo':round(float(xs[0]),4),'hi':round(float(xs[-1]),4),
 'weight':round(thick,3),'origin':clean(center/[w/800,h/600]),'metric':clean([w/800,h/600]),'style':0,'knots':clean(xs),
 'skin':clean(skin),'shade':[0,0,0],'line':curve,'fringe':[]}
 # Code 1 requests the existing continuously moving eyelid shader, not a frame swap.
 aperture=clean([(left+right)*.5,width*.49,depth*.60,0])
 return entry,dict(code=1,aperture=aperture),dict(span=round(width,2),height=round(float(depth),2),skin=entry['skin'],reference=reference,contrast=round(float(np.percentile(lum,90)-np.percentile(lum,10)),2),pigment=round(float(np.mean(np.min(lum[:17,3:14],axis=0))),2))
def prepare(rec):
 i=rec['id'];p=pic[i];assert i in catalog
 im=gallery(i);w,h=im.size;raw=np.asarray(im)
 people=[];adjust={};metrics=[]
 for j,person in enumerate(rec['people']):
  coat=person.get('coat');zones=[]
  if coat:
   x,y,r=coat
   assert r>0 and r<=x<=w-r and r<=y<=h-r,(p['label'],coat,w,h)
   zones=[clean([x*800/w,y*600/h,r*800/w,r*600/h,0,1,.24])]
  eyes=[]
  for e in person.get('eyes',[]):
   closed=e.get('closed',rec.get('closed'))
   closed=np.asarray(gallery(closed))if closed in catalog and pic[closed]['image']['size']==[w,h] else None
   eye,correction,report=measured_eye(e,raw,w,h,closed)
   eyes.append(eye);adjust[str(len(adjust))]=correction;metrics.append(report)
  if not eyes and not zones:continue
  axis=person.get('axis',[0,-1])
  neck=zones[0][:2]if zones else eyes[0]['origin']
  people.append(dict(axis=axis,bias=0,neck=neck,coat=zones,eyes=eyes,period=4.95+.16*j,phase=.137+.097*j,gain=1 if zones else 0,roll=0))
 assert len(people)<=10 and len(adjust)<=8
 card=dict(group=p['label'],mode='motion',people=people,sha256=p['image']['sha256'],size=[w,h],finish=adjust)
 return card,metrics,im
allowed_roles={'OT':['named_cg_or_overlay'],'OTA':['background_image'],'OTR':['background_image'],'OTV':['stage-background','staged-picture'],'NP':['scene_main']}
assert sha(li/'index.json')=='0f17c30a466145d3c605b738487e63d7b6fdb126287b94b7cda88bf4103d861d'
scene_refs=read(li/'index.json')['scenes']
def original_call(q,i):
 ev=q['request'];s=ev['source'];u=ev['use_id']
 if q['rated_script'] or s+':'+ev['scene']in age['scenes']or ev['asset_key']in age['gallery_assets']:return 'rated-context'
 if s not in allowed_roles or ev['role'] not in allowed_roles[s]:return 'host-or-role'
 if q['status']!='admitted_rendition' or q['native']!=i:return 'native'
 scene=scene_refs[q['scene_index']];file=li/scene['file'];assert sha(file)==scene['sha256']
 row=read(file)['selections'][q['selection_index']]
 assert row['request']==ev
 if row.get('source_crop') or row.get('composition'):return 'crop-or-composition'
 rd=row['rendition']
 if not rd or rd.get('operation')!='file'or len(rd['parts'])!=1 or rd.get('composition'):return 'layer'
 part=rd['parts'][0]
 if part['role']!='main'or part['sha256']!=q['part']or part['raster_size']!=q['raster']:return 'part'
 assert part['path']=='objects/'+q['part'][:2]+'/'+q['part']+'.png'
 return li/part['path']
def match(ga,st,card):
 gw,gh=ga.size;sw,sh=st.size
 if abs((gw/gh)/(sw/sh)-1.)>.005:return {'reject':'aspect'}
 def sample(a,nx,ny):
  return np.asarray(a.resize((nx,ny),Image.Resampling.BILINEAR),np.int16)
 def measure(a,b):
  d=abs(a-b)
  return [round(float(d.mean()),3),round(float(np.percentile(d,95)),2)]
 fit=measure(sample(ga,144,108),sample(st,144,108))
 if fit[0]>4.0 or fit[1]>17:return dict(fit=fit,reject='sheet')
 local=[]
 for actor in card['people']:
  for e in actor.get('eyes',[]):
   x,y=e['origin'];rx=(e['hi']-e['lo'])*.72/e['metric'][0];ry=(e['hi']-e['lo'])*.72/e['metric'][1]
   unit=np.array([max(0,(x-rx)/800),max(0,(y-ry)/600),min(1,(x+rx)/800),min(1,(y+ry)/600)])
   def area(img):
    return np.asarray(img.resize((32,28),Image.Resampling.BILINEAR,box=tuple(unit*(img.size*2))),np.int16)
   local.append(measure(area(ga),area(st)))
 if any(a>8 or b>28 for a,b in local):return dict(fit=fit,eyes=local,reject='eye-window')
 return dict(fit=fit,eyes=local)
# Native closed-state samples, one eye at a time. Never ship the whole alternate art.
def protected_eye(poly,xx,yy,src,dst):
 inside=np.zeros(xx.shape,bool);mind=np.full(xx.shape,1e6)
 for (a,b),(c,d)in zip(poly,poly[1:]+poly[:1]):
  dx=c-a;dy=d-b
  if dx==dy==0:continue
  t=np.clip(((xx-a)*dx+(yy-b)*dy)/(dx*dx+dy*dy),0,1)
  mind=np.minimum(mind,np.hypot(xx-a-t*dx,yy-b-t*dy))
  if dy:inside^=((b>yy)!=(d>yy))&(xx<(a+(yy-b)*dx/dy))
 # The cheek markings can differ. Feather narrowly around actual lashes, over a wider band in skin.
 d=np.max(abs(src.astype(float)-dst.astype(float)),axis=-1)
 # Grow the whole changed contour before feathering. Per-texel thresholds
 # leave a ghost line where the old lash antialiasing meets the cheek.
 band=(d>53).astype(float)
 for i in range(5):
  band=np.maximum.reduce([np.roll(np.roll(band,dy,0),dx,1) for dx in (-1,0,1) for dy in (-1,0,1)])
 for i in range(3):
  band=sum(np.roll(np.roll(band,dy,0),dx,1) for dx in (-1,0,1) for dy in (-1,0,1))/9
 t=np.minimum(np.clip(mind/1.65,0,1),np.maximum(band,np.clip(mind/13.,0,1)))
 return (inside*t*t*(3-2*t)*255).round().astype(np.uint8)
def source_lids(card,rec,paired,pixels):
 w,h=card['size'];spec=paired[rec['id']]
 assert spec['closed']in catalog
 ori=np.asarray(gallery(spec['closed']));opn=np.asarray(gallery(rec['id']))
 assert ori.shape==(h,w,3)
 eyes=[e for p in card['people']for e in p['eyes']]
 desc=[e for p in rec['people']for e in p.get('eyes',[])]
 assert len(eyes)==len(spec['eyes'])==len(desc)
 rects=[]
 for e,c,raw in zip(eyes,spec['eyes'],desc):
  lash=np.array(c['lash'],float);pts=np.array(c['polygon'],float)
  x0,y0=pts.min(0).astype(int)-2;x1,y1=pts.max(0).astype(int)+3
  assert 0<=x0<x1<=w and 0<=y0<y1<=h
  rects.append(list(map(int,[x0,y0,x1-x0,y1-y0])))
  center=lash.mean(0)
  u=lash[-1]-lash[0];u/=np.linalg.norm(u);v=np.array([-u[1],u[0]])
  axis=np.column_stack((u,v))
  region=(pts-center)@axis;ink=(lash-center)@axis;up=(np.array(raw['top'])-center)@axis
  bot=(np.array(raw['bottom'])-center)@axis
  xs=np.linspace(min(region[:,0])-1,max(region[:,0])+1,17)
  def sample(q):
   q=q[q[:,0].argsort()]
   return np.interp(xs,q[:,0],q[:,1])
  if card['group'] in ('HIY63','HIY63A','HIY63B') and center[0]>550:
   # The first corner turns back along the lash axis into the lower lid.
   # It must not become an internal upper anchor when points are sorted.
   assert up[0,0]>up[1,0] and np.all(np.diff(up[1:,0])>0.)
   up=up[1:]
  line=sample(ink);top=sample(up)+e['weight']*.36
  if card['group']=='KOB71A':
   # The smiling donor has warmer lashes; match the established original ink.
   e['shade']=[-.222,-.023,.070]
   if center[0]>485:
    card['finish']['1']['brush']=[584.9,.076,224.,1.,0.,0.,0.,0.]
  if card['group'] in ('NAR67A','NAR67B') and center[0]>570:
   card['finish']['1']['brush']=[633.2,-.78,270.,1.,0.,0.,0.,0.]
  if card['group']=='KOB18' and center[0]<400:
   card['finish']['0']['brush']=[-21.,10.,14.,-1.,0.,0.,0.,0.]
  if card['group']=='MIY05':
   card['finish']['0']['brush']=[29.,7.,25.,-1.,0.,0.,0.,0.]
  core=top.copy()
  for _ in range(2):
   core[1:-1]=(core[2:]+2*core[1:-1]+core[:-2])*.25
  top=.20*top+.80*core
  # Estimate a smooth local skin field on this eye's own opaque support.
  # A static projected sample under a moving eyelid turns a cheek highlight
  # into a stripe. A robust plane keeps every original skin texel stationary.
  epoch=len(rects)-1
  yy,xx=np.mgrid[y0:y1,x0:x1];qz=(np.stack([xx+.5,yy+.5],axis=-1)-center)@axis
  cx,cy=qz[...,0],qz[...,1];w0=e['weight']
  colors=ori[y0:y1,x0:x1].astype(float)/255.
  base_tone=np.array(e['skin'])
  sq=opn[y0:y1,x0:x1]
  reg=protected_eye(c['polygon'],xx+.5,yy+.5,sq,ori[y0:y1,x0:x1])>=96
  ok=reg & (np.max(abs(colors-base_tone),axis=-1)<.19) & (colors[...,0]>.84) & (abs(cy-np.interp(cx,xs,line))>.6*w0)
  assert ok.sum()>=24,(card['group'],int(ok.sum()))
  span=float(xs[-1]-xs[0])
  X=np.stack([np.ones_like(cx[ok]),cx[ok]/span,cy[ok]/span],axis=1)
  values=colors[ok]
  weight=np.ones(X.shape[0])
  for it in range(5):
   G=X.T*weight
   coef=np.linalg.solve(G@X+np.diag([1,4,4]),G@values+np.stack([base_tone,np.zeros(3),np.zeros(3)]))
   weight=1./np.maximum(1.,np.max(abs(X@coef-values),axis=1)/.027)
  coef[1:]=np.clip(coef[1:],-.28,.28)
  card['finish'][str(epoch)]['pen']=[f for z in coef for f in clean(z)+[0.]]
  bottom=sample(bot)-e['weight']*.16
  top=np.minimum(top,line-e['weight']*.16);bot=np.maximum(bottom,line)
  # At the corners the real frame takes over before the iris disappears.
  hi=ink[:,0].max();lo=ink[:,0].min()
  e.update(origin=clean(center/[w/800,h/600]),angle=round(math.atan2(u[1],u[0]),7),lo=round(float(xs[0]),4),hi=round(float(xs[-1]),4),knots=clean(xs),line=[clean(q)for q in zip(top,line,bot,np.minimum(hi-xs,xs-lo))])
 left=min(x for x,y,dx,dy in rects);top=min(y for x,y,dx,dy in rects)
 right=max(x+dx for x,y,dx,dy in rects);bottom=max(y+dy for x,y,dx,dy in rects)
 patch=np.zeros((bottom-top,right-left,4),np.uint8)
 for rect,spec1 in zip(rects,spec['eyes']):
  a,b,dx,dy=rect;yy,xx=np.mgrid[b:b+dy,a:a+dx]
  mask=protected_eye(spec1['polygon'],xx+.5,yy+.5,opn[b:b+dy,a:a+dx],ori[b:b+dy,a:a+dx])
  # Do not infer the eyelid footprint from skin brightness. The lower border
  # follows the actual lowest lash of each drawing. A smooth falloff beyond it
  # preserves sclera coverage, while the native cheek texture returns gradually.
  if card['group'] in ('AI_06','AI_06A','AI_06B'):
   def smooth(z):
    z=np.clip(z,0,1);return z*z*(3.-2.*z)
   k=('AI_06','AI_06A','AI_06B').index(card['group'])
   if a<350:
    edge=np.interp(xx,[225,250,270,278,286,295,304,313,322,332],[
     [333,340,339,340,334,327,321,315,310,300],
     [334,341,340,341,337,331,325,318,313,302],
     [331,341,341,342,345,342,336,330,325,315]][k])
   else:
    edge=np.interp(xx,[374,390,410,419,428,437,446,455,464,473,482,491],[
     [222,242,253,257,254,249,245,241,237,233,226,211],
     [231,245,253,257,255,251,247,242,237,230,224,211],
     [229,245,256,262,267,264,259,255,250,240,227,215]][k])
   mask=np.rint(mask*(1.-smooth((yy-edge-1.)/15.))).astype(np.uint8)
   if a>350:
    # Keep the hair curtain in front of the outer corner. Its contour is
    # registered to the unchanged live artwork rather than a sloping lid.
    strand=np.interp(yy,[170,181,192,206,217,236,249],[501,495,489,485,487,487,485])
    mask=np.rint(mask*(1.-smooth((xx-strand+1.)/2.25))).astype(np.uint8)
  if card['group']=='AI_06A' and a<350:
   # The neutral donor's brow crosses the bangs higher up. Keep a
   # six-pixel clearance beyond the darkest edge of the active brow.
   ridge=np.interp(xx,[203,214,220,231,236,242,247,253,258,264,269,275,281,286,300],
                       [313,300,293,282,277,272,268,263,259,255,251,247,243,239,229])
   mask=np.rint(mask*smooth((yy-ridge-6.)/4.)).astype(np.uint8)
  if card['group']=='MIY05':
   # The original cheek dot is centred at (500,255), the borrowed one at
   # (499,250). Exclude both with a tapered return below the live lower lid.
   limit=np.interp(xx,[480,487,492,495,503,508,515],[259,252,248,246,246,247,253])
   factor=np.clip((limit+1.-yy)/2.,0.,1.)
   mask=np.rint(mask*factor*factor*(3.-2.*factor)).astype(np.uint8)
  tile=patch[b-top:b-top+dy,a-left:a-left+dx]
  assert not np.any((mask>0)&(tile[...,3]>0))
  take=mask>0
  tile[take,:3]=ori[b:b+dy,a:a+dx][take];tile[take,3]=mask[take]
 assert np.count_nonzero(patch[...,3])<w*h*.22
 data=patch.tobytes()
 card['paired']=dict(region=[left,top,right-left,bottom-top],offset=len(pixels),bytes=len(data),digest=digest(data))
 pixels.extend(data)
 return rects
def once(s,a,b):
 assert s.count(a)==1,a
 return s.replace(a,b)
def patch(generated,updated):
 assert generated and len(payload(generated))<1048576 and len(payload(updated))<1048576
 oldsurf=txt('surface.gd');surf=oldsurf
 for key in ['corrections','adjustments']:
  token='var '+key+': Dictionary = FINISH.get(card.get("sha256",""),{})'
  surf=once(surf,token,'var '+key+': Dictionary = card.get("finish",FINISH.get(card.get("sha256",""),{}))')
 gd=base['motion/events.gd'].decode()
 gd=once(gd,'var _items := {}','var _items := {}\nvar _ordinary_loaded := false')
 gd=once(gd,'\n\t_items = {}','\n\t_items = {}\n\t_ordinary_loaded = false')
 begin=gd.index('\tvar card: Dictionary = _items.get(id,{})')
 end=gd.index('\tif _surface == null:',begin)
 gd=gd[:begin]+'''	# New records describe geometry only. They own no image, file path or unlock.
	# The scene/album still has to provide the verified, live texture.
	var ordinary := id.begins_with("ordinary:")
	if ordinary and not _ordinary_loaded:
		if not Media.available():
			return false
		var appendix := _file(DIR+"lids.json",Contract.LIDS)
		if appendix.is_empty():
			return false
		for key: String in appendix:
			if not key.begins_with("ordinary:") or _items.has(key):
				return false
			var item: Variant = appendix[key]
			if not item is Dictionary or key != "ordinary:"+str(item.get("sha256","")):
				return false
		_items.merge(appendix,false)
		_ordinary_loaded = true
	var card: Dictionary = _items.get(id,{})
	if card.get("mode") != "motion":
		return false
	if ordinary:
		if not Media.available() or id != "ordinary:"+str(card.get("sha256","")):
			return false
		if card.has("legacy") and Media.digest_for(str(card.legacy)) != card.legacy_sha:
			return false
	elif card.get("sha256") != Media.digest_for(id):
		return false
'''+gd[end:]
 contract=txt('contract.gd')
 contract=once(contract,digest(base[E+'links.json']),digest(payload(updated)))
 contract=once(contract,digest(base[E+'surface.gd']),digest(surf.encode()))
 contract=once(contract,'const USES := ','const LIDS := "'+digest(payload(generated))+'"\nconst USES := ')
 contract=contract[:contract.index('const USES := ')]+'const USES := {'+','.join(str(k)+':true' for k in sorted(map(int,updated['story'])))+'}\n'
 delta={'motion/events.gd':gd.encode(),E+'surface.gd':surf.encode(),E+'links.json':payload(updated),E+'lids.json':payload(generated),E+'contract.gd':contract.encode()}
 return delta
pairsg="uniform sampler2D cg_lids : source_color, filter_linear, repeat_disable;\nuniform vec4 cg_crop;\nuniform vec2 cg_raster;\nvec4 from_patch(vec2 px) {\n // The exact artwork is stored only under a nonzero mask. Filter in\n // premultiplied space to exclude black texels outside that mask.\n vec2 q = clamp(px-cg_crop.xy-vec2(.5),vec2(0.),cg_crop.zw-vec2(1.));\n ivec2 a = ivec2(floor(q));\n ivec2 b = min(a+ivec2(1),ivec2(cg_crop.zw)-ivec2(1));\n vec2 d = fract(q);\n vec4 nw = texelFetch(cg_lids,a,0);\n vec4 ne = texelFetch(cg_lids,ivec2(b.x,a.y),0);\n vec4 sw = texelFetch(cg_lids,ivec2(a.x,b.y),0);\n vec4 se = texelFetch(cg_lids,b,0);\n nw.rgb *= nw.a;\n ne.rgb *= ne.a;\n sw.rgb *= sw.a;\n se.rgb *= se.a;\n vec4 value = mix(mix(nw,ne,d.x),mix(sw,se,d.x),d.y);\n return vec4(value.rgb/max(value.a,.000001),value.a);\n}\nvec3 paired_eye(vec3 base, vec2 p, vec2 px, int i, float shut) {\n vec4 bounds=texelFetch(cg_lookup,ivec2(i,6),0);\n vec4 chart=texelFetch(cg_lookup,ivec2(i,5),0);\n vec2 local=(p-chart.xy)*texelFetch(cg_lookup,ivec2(i,7),0).xy;\n vec2 tangent=chart.zw;\n vec2 normal=vec2(-tangent.y,tangent.x);\n float x=dot(local,tangent);\n float y=dot(local,normal);\n if(x<bounds.x || x>bounds.y || abs(y)>1.35*(bounds.y-bounds.x)) {return base;}\n vec4 closed=from_patch(px);\n if(closed.a<.004) {return base;}\n vec4 curve=contour_at(x,i);\n // The opening follows the recorded top, lower and natural closed strokes.\n // The only iris sample is the unmodified live texture at this exact UV.\n float t=clamp(shut,0.,1.);\n // Match the open-side velocity at 68%, then ease into the native pose.\n float rest_u=max(0.,(t-.68)/.32);\n t+=.32*rest_u*rest_u*(1.-rest_u);\n float w=max(1.,bounds.z);\n float aa=max(.54,.107*w);\n float upper=mix(curve.x,curve.y,t);\n float lower=mix(curve.z+w*.75,curve.y,smoothstep(.39,1.,t));\n float shift=curve.y-upper;\n float across=curve.w/w;\n float tip=smoothstep(-.58,.22,across);\n float fit=smoothstep(-1.98,-1.36,across);\n float reach=mix(-1.48,-.08,smoothstep(0.,.76,t))*w;\n float side=smoothstep(reach-.32*w,reach+.20*w,curve.w);\n float gap=side*smoothstep(upper-.19*w-aa,upper-.015*w+aa,y);\n gap*=1.-smoothstep(lower-.14*w-aa,lower+.04*w+aa,y);\n gap*=1.-smoothstep(.84,.985,t);\n // Warp only the native lash strip. Its neighbouring skin samples stay\n // in the same donor plate, while the exposed iris always stays on base.\n float level=(y-upper)/w;\n // Translate the donor line as a single arc. A varying displacement normal\n // to the arc compresses the crease to a one-pixel secondary contour.\n vec4 swept=from_patch(px+normal*shift);\n float sweep_band=1.-smoothstep(.54,1.05,abs(level));\n float detail=tip*sweep_band*swept.a;\n // Eliminate the resting stroke, including both curled tips, before\n // inserting the moving one. No equality test against a dark iris.\n float stationary=1.-smoothstep(1.47,2.29,abs(y-curve.y)/w);\n vec4 occlusion=texelFetch(cg_lookup,ivec2(2*i,20),0);\n if(occlusion.w<0. && y>curve.y) {\n  float corner=1.-smoothstep(occlusion.y,occlusion.y+3.,abs(x-occlusion.x));\n  stationary=max(stationary,corner*(1.-smoothstep(occlusion.z,occlusion.z+3.,y-curve.y)));\n }\n float remove=fit*stationary*smoothstep(.01,.19*w,shift);\n vec3 average=texelFetch(cg_lookup,ivec2(3*i,19),0).rgb;\n vec3 gx=texelFetch(cg_lookup,ivec2(3*i+1,19),0).rgb;\n vec3 gy=texelFetch(cg_lookup,ivec2(3*i+2,19),0).rgb;\n vec3 adjacent=clamp(average+(gx*x+gy*y)/(bounds.y-bounds.x),0.,1.);\n // Away from the stationary lash ink retain the donor's exact skin detail.\n // Never turn a one-pixel glint on the cheek into a vertical streak.\n // The old ink is antialiased into the cheek. A threshold on its\n // intensity leaves a thin contour in the transition band, especially\n // at the tips. Lift the old stroke continuously to the local surface.\n float body=1.-smoothstep(.46,1.02,abs(y-curve.y)/w);\n vec3 strip=mix(max(closed.rgb,adjacent),adjacent,body);\n // KOB71A alone has cooler ink correction and a light antialias rim\n // in the donor. Both sides of its moving stroke need the same skin.\n if(texelFetch(cg_lookup,ivec2(i,8),0).r<-.20) {strip=adjacent;}\n vec3 background=mix(closed.rgb,strip,remove);\n // Avoid painting the wing over the foreground fringe; the closed\n // image already records that occlusion at its native position.\n float hair=1.-smoothstep(.42,.79,closed.r);\n float edge=(1.-tip)*hair*(1.-smoothstep(.10,.35,distance(base,closed.rgb)));\n\n vec3 ink=texelFetch(cg_lookup,ivec2(i,8),0).rgb;\n vec3 lash=clamp(swept.rgb+ink*(1.-smoothstep(.3,.86,max(swept.r,max(swept.g,swept.b)))),0.,1.);\n // Premultiply only once. The original iris, not skin, must remain directly\n // below the lower lash edge. The outer strand is kept at its own coordinates.\n float deposit=smoothstep(.03,.33,distance(adjacent,swept.rgb));\n float center=1.-smoothstep(.04,.35,abs(level));\n detail*=max(center,deposit);\n float keep=1.-smoothstep(.09,.36,closed.r);\n float stay=(1.-smoothstep(-2.06,-1.56,across))*keep;\n vec3 clean=mix(background,closed.rgb,stay);\n vec3 exposed=mix(base,clean,1.-gap);\n // The donor's antialiased lower edge contains light cheek colour. Remove\n // that contribution before putting the edge over a darker live iris.\n float opacity=clamp((max(.72,adjacent.r)-lash.r)/max(.58,adjacent.r-.13),0.,1.);\n float bottom_edge=smoothstep(.02,.24,level)*(1.-smoothstep(.80,1.,t));\n vec3 matte=clamp(lash+(exposed-adjacent)*(1.-opacity),0.,1.);\n vec3 ink_over=mix(lash,min(lash,matte),bottom_edge*gap);\n vec3 value=mix(exposed,ink_over,detail);\n vec3 now=mix(base,value,smoothstep(0.,.116,t)*closed.a*(1.-edge));\n vec3 rest=clamp(closed.rgb+ink*stationary*fit*(1.-smoothstep(.3,.86,max(closed.r,max(closed.g,closed.b)))),0.,1.);\n vec3 result=mix(now,mix(base,rest,closed.a),smoothstep(.942,1.,t));\n // A translucent foreground lock occupies the right edge of this pose.\n // It must stay in front of the moving lid at every intermediate phase.\n if(occlusion.w>0.) {\n  float x0=occlusion.x+occlusion.y*(px.y-occlusion.z);\n  float guard=smoothstep(x0-1.60,x0+.40,px.x);\n  result=mix(result,mix(base,closed.rgb,closed.a*t),guard);\n }\n return result;\n}\nvoid fragment() {\n vec4 texel=textureLod(TEXTURE,UV,0.);\n vec2 px=UV*cg_raster;\n if(px.x>=cg_crop.x && px.y>=cg_crop.y && px.x<cg_crop.x+cg_crop.z && px.y<cg_crop.y+cg_crop.w) {\n  vec2 p=cg_sheet.xy+UV*cg_sheet.zw;\n  for(int i=0;i<cg_eye_count;i++) {\n   float shut=cg_gesture[int(texelFetch(cg_lookup,ivec2(i,6),0).w)].w;\n   if(shut>.0001) {texel.rgb=paired_eye(texel.rgb,p,px,i,shut);}\n  }\n }\n COLOR=texel;\n}\n"
pairgd="func _bind_closed_eyes(card: Dictionary) -> bool:\n\tvar proof: Dictionary = card.paired\n\tvar region: Array = proof.region\n\tvar w := int(region[2])\n\tvar h := int(region[3])\n\tif w<=0 or h<=0 or w>4096 or h>4096 or w*h*4!=proof.bytes or proof.bytes>8388608:\n\t\treturn false\n\tvar handle := FileAccess.open(\"res://motion/events/lids.bin\",FileAccess.READ)\n\tif handle==null or proof.offset<0 or proof.offset+proof.bytes>handle.get_length():\n\t\treturn false\n\thandle.seek(int(proof.offset))\n\tvar eyes := handle.get_buffer(int(proof.bytes))\n\thandle.close()\n\tvar checker := HashingContext.new()\n\tif eyes.size()!=w*h*4 or checker.start(HashingContext.HASH_SHA256)!=OK or checker.update(eyes)!=OK or checker.finish().hex_encode()!=proof.digest:\n\t\treturn false\n\tvar patch_img := Image.create_from_data(w,h,false,Image.FORMAT_RGBA8,eyes)\n\tif patch_img==null or patch_img.is_empty():\n\t\treturn false\n\tvar atlas := ImageTexture.create_from_image(patch_img)\n\tif atlas==null:\n\t\treturn false\n\t_mat.set_shader_parameter(&\"cg_lids\",atlas)\n\t_mat.set_shader_parameter(&\"cg_crop\",Vector4(region[0],region[1],w,h))\n\t_mat.set_shader_parameter(&\"cg_raster\",Vector2(card[\"size\"][0],card[\"size\"][1]))\n\treturn true\n\n"
def with_lids(d,pixels):
 shader=(txt('basic.gdshader').split('vec3 nearby_ink')[0]+pairsg).encode()
 d[E+'paired.gdshader']=shader
 d[E+'lids.bin']=bytes(pixels)
 source=d[E+'surface.gd'].decode();prior=digest(d[E+'surface.gd'])
 source=once(source,'func bind_art(card:',pairgd+'func bind_art(card:')
 source=once(source,'\t_lash_reference(card)','\t_lash_reference(card)\n\tif card.has("paired") and not _bind_closed_eyes(card):\n\t\treturn')
 source=once(source,'if _mat.shader==_programs.get("res://motion/events/basic.gdshader") or','if card.has("paired") or _mat.shader==_programs.get("res://motion/events/basic.gdshader") or')
 source=once(source,'\tif _programs.has(path):','\tif card.has("paired"):\n\t\tpath="res://motion/events/paired.gdshader"\n\t\texpected="'+digest(shader)+'"\n\tif _programs.has(path):')
 d[E+'surface.gd']=source.encode()
 d[E+'contract.gd']=once(d[E+'contract.gd'].decode(),prior,digest(source.encode())).encode()
 return d
def supple(d,shader):
 path=E+'soft_lids.gdshader'
 d[path]=shader
 source=d[E+'surface.gd'].decode();prior=digest(d[E+'surface.gd'])
 source=once(source,'if card.has("paired") or _mat.shader==','if card.has("paired") or card.get("soft",false)==true or _mat.shader==')
 source=once(source,'\tif _programs.has(path):','\tif card.get("soft",false)==true:\n\t\tpath="res://motion/events/soft_lids.gdshader"\n\t\texpected="'+digest(shader)+'"\n\tif _programs.has(path):')
 d[E+'surface.gd']=source.encode()
 d[E+'contract.gd']=once(d[E+'contract.gd'].decode(),prior,digest(source.encode())).encode()
 return d
def eye_rects(r):
 ret=[]
 for p in r['people']:
  for eye in p['eyes']:
   points=np.array(eye['top']+eye['bottom'])
   radius=max(7,int(np.linalg.norm(points[0]-points[len(eye['top'])-1])*.28))
   x0,y0=points.min(0).astype(int)-radius;x1,y1=points.max(0).astype(int)+radius
   ret.append(list(map(int,[x0,y0,x1-x0,y1-y0])))
 return ret
def legacy_extra(i,art,updated):
 source=links['gallery'][i];oldid=source['id'];q=idx[oldid]
 assert sum(len(p['eyes'])for p in q['people']) in (0,sum(len(p['eyes'])for p in art['people']))
 x,y,w,h=source['rect'];eyes=[e for p in art['people']for e in p['eyes']]
 for e in eyes:
  a,b=e['origin'];e['origin']=clean([x+a*w/800,y+b*h/600]);mx,my=e['metric'];e['metric']=clean([mx*800/w,my*600/h])
 art['people']=copy.deepcopy(q['people']);art['people'][0]['eyes']=eyes
 art['legacy']=oldid;art['legacy_sha']=q['sha256']
 sid='ordinary:'+art['sha256']
 updated['gallery'][i].update(id=sid,mode='motion')
 for uid,j in updated['story'].items():
  if j['id']!=oldid or j['rect']!=source['rect']:continue
  req=j['request']
  if req['source']+':'+req['scene']in age['scenes']or req['asset_key']in age['gallery_assets']:continue
  j.update(id=sid,mode='motion')
 return sid
Q=Proj/'资源组/美术统一/素材去重与CG归类_20261219/library'
assert sha(Q/'cg-admission.jsonl')=='cfee0ce3d25fd08371147dd4274ac17812e016bd35e752471428e5f9cd833b7a'
ad={q['sha256']:q for x in (Q/'cg-admission.jsonl').read_bytes().splitlines() for q in [json.loads(x)]}
pj=R/'临时/Wingless-FullMotion-20261219/formal/events/projection01.json'
assert sha(pj)=='ee5fb9232b63d56c4656e56196af11088aaa47543ed0c2fc8f6df1f2d228ba57'
pr=read(pj)['pairs']
stock_set=set('XX_02 HIY61 XX_03 ASU62 XX_05 NAR01 XX_64 AI_39 ASU11 KOB63 YY_08 YY_11 AI_37 NAR06 NAR07 ASU05 HIY12 NAR62 MAS72 XX_71'.split())
stock_allowed=stock_set-set('YY_08 NAR01 NAR06 KOB63 ASU62 HIY12'.split())
# Project indices refer to original actors. Keep the original body curves
# and all other faces intact where an old eye bounds touches a strand.
stock_visible={'AI_37':{0},'ASU05':{0,2},'XX_05':{2},'XX_02':{3},'XX_03':{3},'XX_64':{0,1},'XX_71':{0},'NAR62':{0}}
def stock_person(label,j):return label not in stock_visible or j in stock_visible[label]
def soft_stock(cards,updated,soft_module):
 for i,old in links['gallery'].items():
  label=pic[i]['label']
  if label not in stock_allowed:continue
  master=idx[old['id']];raw=ad[master['sha256']]
  assert raw['age_gate']==raw['visual_age_gate']=='all_ages' and not raw['review'] and raw['preview_ok']
  assert old['mode']=='breath' and updated['gallery'][i]['mode']=='motion'
  im=np.asarray(raster(R/raw['path'],master['sha256'],master['size']))
  people=copy.deepcopy(master['people']);finish={};n=0
  for j0,person in enumerate(people):
   if not stock_person(label,j0):person['eyes']=[]
   eyes=person['eyes']
   if not eyes:continue
   assert 1<=len(eyes)<=2
   xy=[np.array(e['origin'])*e['metric'] for e in eyes]
   tilt=math.atan2(*(xy[1]-xy[0])[::-1]) if len(xy)==2 else eyes[0]['angle']
   if math.cos(tilt)<0:tilt-=math.copysign(math.pi,tilt)
   for j,e in enumerate(eyes):
    assert e['factor']==1 and len(e['knots'])==17 and len(e['line'])==17
    xs=np.array(e['knots']);uniform=np.linspace(xs[0],xs[-1],17)
    if not np.allclose(uniform,xs,atol=.001):
     e['line']=np.round(np.array([np.interp(uniform,xs,np.array(e['line'])[:,k])for k in range(4)]).T,5).tolist()
     e['knots']=clean(uniform)
    sign=1 if len(xy)==1 or xy[j][0]>xy[1-j][0] else -1
    q=soft_module['smooth_samples'](e,im,tilt,sign)
    soft_module['eyelash'](e,im,q)
    q.update(code=1,roots=[])
    finish[str(n)]=q;n+=1
  assert 0<n<=8
  a=old['image']
  art=dict(group=label,mode='motion',people=people,sha256=a['sha256'],size=a['size'],finish=finish,legacy=old['id'],legacy_sha=master['sha256'],soft=True)
  art=soft_module['apply_stock'](art,im)
  sid='ordinary:'+art['sha256']
  assert sid not in cards
  cards[sid]=art
  updated['gallery'][i]['id']=sid
  for key,r in updated['story'].items():
   if r['id']==old['id'] and r['mode']=='motion' and (key not in links['story'] or links['story'][key]['mode']=='breath'):
    r['id']=sid
def key_for(q):
 r=q['request'];num=r['use_id']
 return str(num)if num is not None else r['source']+':'+r['scene']+':'+str(r['site']['pc'])
def old_samples():
 done=set()
 for typ,table in [('gallery',ng),('story',ns)]:
  for k,z in table.items():
   if z['eye'] not in ('mae','p95'):continue
   item=links[typ][k];card=idx[item['id']];image=item.get('image',item);h=image.get('sha',image.get('sha256'));root=card['sha256'];pair=root+'/'+h
   if pair in done or item['id'] not in {links['gallery'][pid]['id'] for pid in links['gallery'] if pic[pid]['label'] in stock_allowed}:continue
   a=ad[root]
   assert a['age_gate']==a['visual_age_gate']=='all_ages' and not a['review']and a['preview_ok']
   if typ=='story':
    request=item['request']
    if request['source']+':'+request['scene']in age['scenes']or request['asset_key']in age['gallery_assets']:continue
   else:assert k in catalog
   target=fd/image['file'] if typ=='gallery'else li/'objects'/h[:2]/(h+'.png')
   orig=raster(R/a['path'],root,card['size']);dst=raster(target,h,image['size'])
   if pair not in pr:continue
   if pr[pair]['project']=='center75':
    assert orig.size==(1920,1080)
    orig=orig.crop((240,0,1680,1080))
   done.add(pair)
   yield typ,k,z,item,pair,orig,dst
def axismatch(orig,dst,pair):
 # Locate a single sub-pixel translation shared by all eyes. Fourier fit is unnecessary for a bounded local displacement.
 shape=pr[pair];common=(800,600)
 def scale(a):return a if a.size==common else a.resize(common,Image.Resampling.BILINEAR)
 orig,dst=scale(orig),scale(dst)
 windows=[]
 for e in shape['eyes']:
  x,y,rx,ry=e['uv']; bounds=[max(.001,x-rx),max(.001,y-ry),min(.999,x+rx),min(.999,y+ry)]
  box=np.array(common*2)*bounds
  A=np.asarray(orig.resize((48,32),Image.Resampling.BILINEAR,box=tuple(box)),np.float32)
  windows.append((box,A))
 def values(dx,dy):
  rr=[]
  for box,A in windows:
   bx=box+[dx,dy,dx,dy]
   if bx[0]<0 or bx[1]<0 or bx[2]>800 or bx[3]>600:return []
   B=np.asarray(dst.resize((48,32),Image.Resampling.BILINEAR,box=tuple(bx)),np.float32)
   D=abs(A-B)
   rr.append(float(D.mean()))
  return rr
 def measure(dx,dy):
  l=values(dx,dy)
  return (sum(l)/len(l)if l else 999)
 x=y=0.;z=measure(0,0)
 for step in [.25,.0625,.015625]:
  k,x,y=min((measure(x+i*step,y+j*step),x+i*step,y+j*step) for i in range(-2,3)for j in range(-2,3))
 if z-k<.3:x=y=0.
 rr=[]
 for box,A in windows:
  B=np.asarray(dst.resize((48,32),Image.Resampling.BILINEAR,box=tuple(box+[x,y,x,y])),np.float32);D=abs(A-B)
  rr.append([round(float(D.mean()),4),round(float(np.percentile(D,95)),2),round(float(np.corrcoef(A.mean(-1).ravel(),B.mean(-1).ravel())[0,1]),4)])
 return x,y,rr
def correct_old(updated):
 tests={}
 for typ,k,z,old,pair,a,b in old_samples():
  assert pr[pair]['id']==old['id']
  x,y,tests1=axismatch(a,b,pair)
  assert all(e.get('inside') for e in pr[pair]['eyes'])
  post=all(v[0]<=8 and v[1]<=28 and v[2]>=.98 for v in tests1) and math.hypot(x,y)<=.46
  tests[pair]=dict(id=old['id'],x=x,y=y,prior=[[r['mae'],r['p95']]for r in pr[pair]['eyes']],result=tests1,pass_both=post)
 for typ in ['story','gallery']:
  for key,q in links[typ].items():
   if cov[typ][key]['eye']not in ('mae','p95'):continue
   if typ=='story':
    req=q['request']
    if req['source']+':'+req['scene']in age['scenes']or req['asset_key'] in age['gallery_assets']:continue
   else:assert key in catalog
   item=q.get('image',q);h=item.get('sha',item.get('sha256'));root=idx[q['id']]['sha256'];pair=root+'/'+h
   if pair not in tests or not tests[pair]['pass_both']:continue
   assert updated[typ][key]==q and q['mode']=='breath'
   new=updated[typ][key];new['mode']='motion'
   a=tests[pair]
   if a['x'] or a['y']:new['eye_bias']=[a['x']*q['rect'][2]/800,a['y']*q['rect'][3]/600]
 return tests
def alias_calls(updated):
 counts=collections.Counter();aliases=[]
 for i,r in catalog.items():
  if r['old_story']!='partial':continue
  for q in r['calls']:
   if q['old']!='still':continue
   use=str(q['request']['use_id']);d=original_call(q,i)
   evidence=dict(label=r['label'],id=i,request=q['request'])
   if isinstance(d,str):evidence['reason']=d
   else:
    source=links['gallery'][i]
    matches=[(k,t) for k,t in links['story'].items()if t['id']==source['id'] and t['sha']==q['part'] and t['size']==q['raster']]
    assert use not in updated['story']and sha(d)==q['part']
    if matches:
     key,other=matches[0]
     assert all(t['mode']==other['mode']and t['rect']==other['rect']for k,t in matches)
     entry=copy.deepcopy(updated['story'][key]);entry['request']=q['request']
     updated['story'][use]=entry
     evidence.update(reason='same-raster',former=key,sha=q['part'])
    elif source['id']=='cg:ota_yy_01' and use=='77571' and source['image']['sha256']==q['part'] and source['image']['size']==q['raster']:
     assert q['request']==dict(use_id=77571,source='OTA',scene='24_1a',site='tob:15855',asset_key='ota:pic.lpk:yy_01.elg',role='background_image')
     updated['story'][use]=dict(id=source['id'],mode='breath',request=q['request'],rect=source['rect'],size=q['raster'],sha=q['part'])
     evidence.update(reason='same-sd-gallery',sha=q['part'])
    else:evidence['reason']='part-mismatch'
   aliases.append(evidence);counts[evidence['reason']]+=1
 assert len(set(x['id']for x in aliases))==34
 return aliases
def tables(updated,pairs,items,target):
 tests=correct_old(updated)
 aliases=alias_calls(updated)
 oldboxes={};allowlist=[];coverage={}
 masters={z['id']:z for x in (Gal/'masters.jsonl').read_bytes().splitlines()for z in [json.loads(x)]}
 for i,z in ng.items():
  if z['eye']not in ('mae','p95'):continue
  r=updated['gallery'][i];q=idx[r['id']];x,y,w,h=r['rect'];xx,yy=r.get('eye_bias',[0,0]);tw,th=r['image']['size']
  m=masters[r['id']];master=ad[q['sha256']]
  assert master['visual_age_gate']==master['age_gate']=='all_ages' and master['preview_ok'] and not master['review']
  assert m['formal']==i and m['image']==r['image']and m['prior_review'] in ([],['尚有未确认出镜人']) and m['reason'] in ('original','same_original_raster_and_audited_master'),(m['label'],m['reason'],m['prior_review'])
  boxes=[]
  for j0,person in enumerate(q['people']):
   if not stock_person(m['label'],j0):continue
   for e in person['eyes']:
    a,b=e['origin'];mx,my=e.get('metric',[1,1]);c=abs(math.cos(e['angle']));s=abs(math.sin(e['angle']))
    u=max(abs(e['lo']),abs(e['hi']))*e['factor'];v=max(abs(y1)for p in e['line']for y1 in p)*e['factor']+3.
    px=(a+xx-x)*tw/w;py=(b+yy-y)*th/h
    rx=(u*c+v*s)*tw/(w*mx);ry=(u*s+v*c)*th/(h*my)
    pad=max(4,.15*min(rx,ry));l=max(0,math.floor(px-rx-pad));t=max(0,math.floor(py-ry-pad))
    right=min(tw,math.ceil(px+rx+pad));bot=min(th,math.ceil(py+ry+pad))
    assert 0<=l<right<=tw and 0<=t<bot<=th
    boxes.append([l,t,right-l,bot-t])
  if m['label'] in stock_allowed:
   assert m['gallery_preview_unchanged'] and not m['prior_review']
   oldboxes[i]=boxes
  allowlist.append(dict(id=i,label=m['label'],master=q['sha256'],approved_master=bool(master['preview_ok']),gallery_preview=bool(m['gallery_preview_unchanged']),receipt=m['reason'],prior_review=m['prior_review'],mode=r['mode'],bias=[xx,yy]))
 put(target/'stock-boxes.json',payload(oldboxes));put(target/'stock-evidence.json',payload(allowlist))
 for row in items:
  info=items[row]
  if row in pairs:
   p=pairs[row];d=p['closed']
   assert d in catalog and d not in block and catalog[d]['grade']=='general'
   info['donor']=dict(id=d,label=pic[d]['label'],source_sha=pic[d]['image']['sha256'],ordinary_rating=True,current_sha=pic[row]['image']['sha256'],region=p['eyes'],status='offline-component-only')
 return dict(registered=tests,aliases=aliases)
def shift_shader(d):
 path='motion/events.gd';gd=d[path].decode()
 gd=once(gd,'\tcard.rect = entry.rect','\tcard.rect = entry.rect\n\tif entry.has("eye_bias"):\n\t\tcard.eye_bias=entry.eye_bias')
 d[path]=gd.encode()
 source=d[E+'surface.gd'].decode();previous=digest(d[E+'surface.gd'])
 source=once(source,'\tvar eye_count := 0','\tvar eye_count := 0\n\tvar calibrated: Array = card.get("eye_bias",[0.,0.])')
 source=once(source,'Vector4(e.origin[0],e.origin[1],cos(e.angle)','Vector4(e.origin[0]+calibrated[0],e.origin[1]+calibrated[1],cos(e.angle)')
 d[E+'surface.gd']=source.encode();d[E+'contract.gd']=once(d[E+'contract.gd'].decode(),previous,digest(source.encode())).encode()
 return d
def additional(updated,cards,meta,entries):
 active={i for i,r in entries.items()if i not in meta and any(p.get('coat')for p in r[0]['people'])}
 for i in sorted(active):
  row,f=entries[i]; assert i not in links['gallery']
  rec=copy.deepcopy(row)
  for a in rec['people']:a['eyes']=[]
  rec['people']=[a for a in rec['people']if a.get('coat')]
  art,metrics,im=prepare(rec);p=pic[i];sid='ordinary:'+art['sha256']
  assert not metrics and sid not in cards and i in catalog
  record=dict(label=p['label'],mode='breath',eyes=metrics,calls={})
  entry=dict(id=sid,mode='breath',rect=[0,0,800,600])
  updated['gallery'][i]=dict(entry,kind=p['kind'],image=p['image'])
  updated['gallery_scope'][i]={k:p[k]for k in ('routes','sources','visits','gates','label')}
  for q in catalog[i]['calls']:
   u=key_for(q);dest=original_call(q,i)
   if isinstance(dest,str):
    record['calls'][u]=dict(reject=dest);continue
   fit=match(im,raster(dest,q['part'],q['raster']),art);record['calls'][u]=fit
   if 'reject'in fit:continue
   assert u not in updated['story']
   updated['story'][u]=dict(entry,request=q['request'],size=q['raster'],sha=q['part'])
  cards[sid]=art;meta[i]=record
def build_batch(version,pair_sources,raw_paths,soft_path,soft_keys):
 import runpy
 updated=copy.deepcopy(links)
 target=W/version;bb={};cards={};meta={};pixels=bytearray()
 pairs={z['id']:z for p in pair_sources for z in read(p)}
 entries={r['id']:(r,p)for p in raw_paths for r in read(p)}
 assert sha(soft_path/'soft.py')=='a9d7a48ddc68925d13c7d6d11a107ca68e28d7724c427faf5308d684f036eed9'
 assert sha(soft_path/'project/motion/events/soft_lids.gdshader')=='5d4cd85f2647725788ce8f0365dd6cf49d03c5bd20ba28ef3aac91cd2c8dcb7e'
 soft_module=runpy.run_path(str(soft_path/'soft.py'))
 for i in list(pairs)+soft_keys:
  if pic[i]['label'] in ('KOB28','NAR25'):continue
  rec,path=entries[i]
  if pic[i]['label'] in ('AI_34','ASU64'):
   rec=copy.deepcopy(rec);rec['people'][1]['eyes']=[]
  if i in pairs:
   rec=copy.deepcopy(rec);rec['closed']=pairs[i]['closed']
   for person in rec['people']:
    for e in person.get('eyes',[]):e['closed']=rec['closed']
  art,metrics,im=prepare(rec)
  if i in pairs:
   spec=pairs[i];card=art
   if card['group'] in ('AI_06','AI_06A','AI_06B'):
    for n,eye in enumerate(spec['eyes']):
     # The original 1px boundary fell across the actual blush. Extend only
     # the lower skin band and taper back to the active source there.
     if n==0:eye['polygon'][7:11]=[[342,335],[315,351],[283,365],[248,365]]
     else:eye['polygon'][7:11]=[[495,247],[470,270],[424,292],[390,277]]
   if card['group'] in ('ASU13','ASU13A','ASU13B'):
    # The closed art places a separate cheek glint at (539,399).
    # Keep the original glint below the lid instead of exposing both.
    poly=spec['eyes'][1]['polygon'];assert poly[9]==[530,400]
    poly[9:10]=[[549,404],[542,397],[530,398]]
   bb[i]=source_lids(art,rec,pairs,pixels)
  else:
   bb[i]=eye_rects(rec)
   art=soft_module['apply'](rec,art,np.asarray(im))
   art['soft']=True
  old=i in links['gallery'];record=dict(label=pic[i]['label'],mode='motion',eyes=metrics,calls={})
  if old:
   sid=legacy_extra(i,art,updated)
   # The formal plate and the gameplay raster must agree locally as well.
   gallery_card,_,_=prepare(rec)
   for ev in catalog[i]['calls']:
    key=key_for(ev)
    if key in updated['story']and updated['story'][key]['id']==sid:
     path=original_call(ev,i)
     assert not isinstance(path,str)
     match1=match(im,raster(path,ev['part'],ev['raster']),gallery_card)
     assert 'reject' not in match1
     record['calls'][key]=match1
  else:
   sid='ordinary:'+art['sha256'];p=pic[i]
   entry=dict(id=sid,mode='motion',rect=[0,0,800,600])
   updated['gallery'][i]=dict(entry,kind=p['kind'],image=p['image'])
   updated['gallery_scope'][i]={k:p[k]for k in ('routes','sources','visits','gates','label')}
   for q in catalog[i]['calls']:
    u=key_for(q);dest=original_call(q,i)
    if isinstance(dest,str):
     record['calls'][u]=dict(reject=dest);continue
    fit=match(im,raster(dest,q['part'],q['raster']),art);record['calls'][u]=fit
    if 'reject'in fit:continue
    assert u not in updated['story']
    updated['story'][u]=dict(entry,request=q['request'],size=q['raster'],sha=q['part'])
  cards[sid]=art;meta[i]=record
 additional(updated,cards,meta,entries)
 for art in cards.values():
  if art.get('paired'):
   for actor in art['people']:
    for eye in actor['eyes']:assert (eye['shade'][0]<-.20)==(art['group']=='KOB71A')
 stock=tables(updated,pairs,meta,target)
 soft_stock(cards,updated,soft_module)
 delta=with_lids(patch(cards,updated),pixels)
 delta=supple(delta,(soft_path/'project/motion/events/soft_lids.gdshader').read_bytes())
 delta=shift_shader(delta)
 leg=W.parent/'legacy-eyes/r05'
 assert sha(leg/'apply.py')=='d9e5be338b1078954de8cc53d27fc6822ec945e65d9541800e978ff9745a06b2'
 assert sha(leg/'manifest.json')=='c4cc5b3e6a6b153fa6e42a80c82968df968057e832baea65b7296d9f2759ac5e'
 for program in ('basic','custom','paper'):
  key=E+program+'.gdshader';delta[key]=base[key]
 delta=runpy.run_path(str(leg/'apply.py'))['apply'](delta)
 assert len(delta)==11
 put(target/'stock.json',payload(stock))
 put(target/'boxes.json',payload(bb))
 manifest={}
 for path,blob in delta.items():
  put(target/'project'/path,blob)
  manifest[path]={'old':digest(base[path])if path in base else None,'new':digest(blob),'size':len(blob)}
 summary={k:dict(collections.Counter(r['mode']for r in updated[k].values()))for k in ('story','gallery')}
 baseline={'base':sha(pack),'delta':manifest,'summary':summary,'items':meta,'sources':{q.relative_to(R).as_posix():sha(q)for q in pair_sources+raw_paths+[W/'soft-input.json',soft_path/'soft.py',soft_path/'project/motion/events/soft_lids.gdshader',Gal/'masters.jsonl',leg/'apply.py',leg/'manifest.json',BR/'motion/coverage-r01.json',Path(__file__).resolve()]}}
 put(target/'manifest.json',payload(baseline))
 print(summary,digest(payload(baseline)))
 print(len(cards),'held',[(r['label'],q,s['reject'])for r in meta.values()for q,s in r['calls'].items()if 'reject'in s][:22])
def pieces(s):return [W.parent/(folder+'/'+fn+'.json') for folder,batch in s for fn in batch.split()]
files=[W/'focal.json']+pieces([('cg01','01 02 03 04 05'),('cg02','02 03 04 05'),('cg04','01 02 03 05 06 07')])
allfiles=files+[W.parent/'cg02/05.json',W.parent/'cg01/legacy.json',W.parent/'cg02/legacy.json',W/'prior.json']
ps=[W/'paired.json',W.parent/'cg01/paired.json',W/'paired-prior.json']
pairs={z['id']:z for p0 in ps for z in read(p0)}
entries={z['id']:z for p0 in allfiles for z in read(p0)}
build_batch('r03',ps,allfiles,W.parent/'eyefit/r09',[q['id']for q in read(W/'soft-input.json')if pic[q['id']]['label']not in {'ASU53','ASU08A','HIY03','XX_61','XX_66'}])