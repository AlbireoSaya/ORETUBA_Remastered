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
def additions(files,updated):
 supplements={};results={};cache={};seen=set()
 for path in files:
  for rec in read(path):
   i=rec['id']
   assert i not in seen,(path,i)
   seen.add(i)
   if not rec['people'] or not any(p.get('coat')or p.get('eyes')for p in rec['people']):continue
   card,metrics,ga=prepare(rec)
   p=pic[i];r=catalog[i]
   assert p['image']['sha256']==card['sha256'] and p['id'] in age['all_ages_gallery_entries'] and i not in links['gallery']
   label='ordinary:'+card['sha256']
   assert label not in supplements and label not in idx
   supplements[label]=card
   mode='motion'if metrics else 'breath'
   entry=dict(id=label,mode=mode,rect=[0,0,800,600])
   updated['gallery'][i]=dict(entry,kind=p['kind'],image=p['image'])
   updated['gallery_scope'][i]={k:p[k]for k in ('routes','sources','visits','gates','label')}
   out=dict(label=p['label'],mode=mode,eyes=metrics,people=[q['name']for q in rec['people']],source=path.relative_to(R).as_posix(),calls={})
   for q in r['calls']:
    u=str(q['request']['use_id']);dest=original_call(q,i)
    if isinstance(dest,str):
     out['calls'][u]=dict(reject=dest);continue
    sig=(i,q['part'])
    if sig not in cache:
     st=raster(dest,q['part'],q['raster'])
     cache[sig]=match(ga,st,card)
    fit=cache[sig];out['calls'][u]=fit
    if 'reject' in fit:continue
    assert u not in updated['story'],u
    updated['story'][u]=dict(entry,request=q['request'],size=q['raster'],sha=q['part'])
   results[i]=out
 return supplements,results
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
 band=(d>65).astype(float)
 for i in range(3):
  band=np.maximum.reduce([np.roll(np.roll(band,dy,0),dx,1) for dx in (-1,0,1) for dy in (-1,0,1)])
 for i in range(3):
  band=sum(np.roll(np.roll(band,dy,0),dx,1) for dx in (-1,0,1) for dy in (-1,0,1))/9
 t=np.minimum(np.clip(mind/2.15,0,1),np.maximum(band,np.clip(mind/13.,0,1)))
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
  line=sample(ink);top=sample(up)+e['weight']*.36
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
pairsg="uniform sampler2D cg_lids : source_color, filter_linear, repeat_disable;\nuniform vec4 cg_crop;\nuniform vec2 cg_raster;\nvec4 from_patch(vec2 px) {\n return textureLod(cg_lids,(px-cg_crop.xy)/cg_crop.zw,0.);\n}\nvec3 paired_eye(vec3 base, vec2 p, vec2 px, int i, float shut) {\n vec4 bounds=texelFetch(cg_lookup,ivec2(i,6),0);\n vec4 chart=texelFetch(cg_lookup,ivec2(i,5),0);\n vec2 local=(p-chart.xy)*texelFetch(cg_lookup,ivec2(i,7),0).xy;\n vec2 tangent=chart.zw;\n vec2 normal=vec2(-tangent.y,tangent.x);\n float x=dot(local,tangent);\n float y=dot(local,normal);\n if(x<bounds.x || x>bounds.y || abs(y)>1.35*(bounds.y-bounds.x)) {return base;}\n vec4 closed=from_patch(px);\n if(closed.a<.004) {return base;}\n vec4 curve=contour_at(x,i);\n float t=smoothstep(0.,1.,shut);\n float upper=mix(curve.x,curve.y,t);\n float lower=mix(curve.z,curve.y,t*t);\n float thick=max(1.,bounds.z);\n float feather=max(.8,.14*thick);\n float edge=1.-smoothstep(upper-.08*thick,upper+.38*thick+feather,y);\n float cheek=smoothstep(lower-.24*thick-feather,lower+.24*thick,y);\n \n float early=smoothstep(.0,.077,t);\n float late=smoothstep(.42,.93,t);\n float lift=curve.y-upper;\n vec4 swept=from_patch(px+lift*normal);\n float ink=(1.-smoothstep(.52*thick,1.17*thick,abs(y-upper)))*swept.a;\n float tip=1.-smoothstep(-.44*thick,.86*thick,-curve.w);\n ink*=tip;\n // At half closure the lash belongs only on the moving arc.\n // Suppress the stationary tip while that part of the source corner clears.\n vec4 cheek_color=from_patch(px+normal*(curve.y+thick*1.52-y));\n vec4 orbital=from_patch(px+normal*(curve.y-thick*1.33-y));\n vec4 under=cheek_color.a>.84?cheek_color:orbital;\n float taken=(1.-smoothstep(.62,1.52,abs(y-curve.y)/thick))*(1.-smoothstep(.54,.96,t));\n vec3 local_skin=mix(closed.rgb,under.rgb,taken*under.a);\n vec3 skin=mix(local_skin,swept.rgb,ink);\n // Outside the two lash tips the complete corner closes with the upper lid.\n float terminal=(1.-smoothstep(-.46*thick,.57*thick,curve.w))*smoothstep(.045,.34,t);\n float cover=max(terminal,max(edge,ink));\n vec3 outc=mix(base,skin,cover*early*closed.a);\n outc=mix(outc,local_skin,cheek*late*closed.a);\n float settle=smoothstep(.73,.985,t);\n return mix(outc,mix(base,closed.rgb,closed.a),settle);\n}\nvoid fragment() {\n vec4 texel=textureLod(TEXTURE,UV,0.);\n vec2 px=UV*cg_raster;\n if(px.x>=cg_crop.x && px.y>=cg_crop.y && px.x<cg_crop.x+cg_crop.z && px.y<cg_crop.y+cg_crop.w) {\n  vec2 p=cg_sheet.xy+UV*cg_sheet.zw;\n  for(int i=0;i<cg_eye_count;i++) {\n   float shut=cg_gesture[int(texelFetch(cg_lookup,ivec2(i,6),0).w)].w;\n   if(shut>.0001) {texel.rgb=paired_eye(texel.rgb,p,px,i,shut);}\n  }\n }\n COLOR=texel;\n}\n"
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
def build_batch(version,pair_sources,raw_paths,soft_path,soft_keys):
 import runpy
 updated=copy.deepcopy(links)
 target=W/version;bb={};cards={};meta={};pixels=bytearray()
 pairs={z['id']:z for p in pair_sources for z in read(p)}
 entries={r['id']:(r,p)for p in raw_paths for r in read(p)}
 soft_module=runpy.run_path(str(soft_path/'soft.py'))
 for i in list(pairs)+soft_keys:
  rec,path=entries[i]
  art,metrics,im=prepare(rec)
  if i in pairs:
   bb[i]=source_lids(art,rec,pairs,pixels)
  else:
   bb[i]=eye_rects(rec)
   art=soft_module['apply'](rec,art,np.asarray(im))
   art['soft']=True
  old=i in links['gallery'];record=dict(label=pic[i]['label'],mode='motion',eyes=metrics,calls={})
  if old:
   sid=legacy_extra(i,art,updated)
  else:
   sid='ordinary:'+art['sha256'];p=pic[i]
   entry=dict(id=sid,mode='motion',rect=[0,0,800,600])
   updated['gallery'][i]=dict(entry,kind=p['kind'],image=p['image'])
   updated['gallery_scope'][i]={k:p[k]for k in ('routes','sources','visits','gates','label')}
   for q in catalog[i]['calls']:
    u=str(q['request']['use_id']);dest=original_call(q,i)
    if isinstance(dest,str):
     record['calls'][u]=dict(reject=dest);continue
    fit=match(im,raster(dest,q['part'],q['raster']),art);record['calls'][u]=fit
    if 'reject'in fit:continue
    assert u not in updated['story']
    updated['story'][u]=dict(entry,request=q['request'],size=q['raster'],sha=q['part'])
  cards[sid]=art;meta[i]=record
 delta=with_lids(patch(cards,updated),pixels)
 delta=supple(delta,(soft_path/'project/motion/events/soft_lids.gdshader').read_bytes())
 put(target/'boxes.json',payload(bb))
 manifest={}
 for path,blob in delta.items():
  put(target/'project'/path,blob)
  manifest[path]={'old':digest(base[path])if path in base else None,'new':digest(blob),'size':len(blob)}
 summary={k:dict(collections.Counter(r['mode']for r in updated[k].values()))for k in ('story','gallery')}
 baseline={'base':sha(pack),'delta':manifest,'summary':summary,'items':meta,'sources':{q.relative_to(R).as_posix():sha(q)for q in pair_sources+raw_paths}}
 put(target/'manifest.json',payload(baseline))
 print(summary,digest(payload(baseline)))
 print(len(cards),'held',[(r['label'],q,s['reject'])for r in meta.values()for q,s in r['calls'].items()if 'reject'in s][:22])
def pieces(s):return [W.parent/(folder+'/'+fn+'.json') for folder,batch in s for fn in batch.split()]
files=[W/'focal.json']+pieces([('cg01','01 02 03 04 05'),('cg02','02 03 04 05'),('cg04','01 02 03 05 06 07')])
allfiles=files+[W.parent/'cg02/05.json',W.parent/'cg01/legacy.json',W.parent/'cg02/legacy.json',W/'prior.json']
ps=[W/'paired.json',W.parent/'cg01/paired.json',W/'paired-prior.json']
pairs={z['id']:z for p0 in ps for z in read(p0)}
entries={z['id']:z for p0 in allfiles for z in read(p0)}
build_batch('preview05',ps,allfiles,W.parent/'eyefit/r02',[q['id']for q in read(W/'soft-input.json')])