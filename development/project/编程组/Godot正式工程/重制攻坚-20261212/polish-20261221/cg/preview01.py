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
def publish(version,files):
 target=W/version;updated=copy.deepcopy(links)
 generated,report=additions(files,updated)
 delta=patch(generated,updated)
 manifest={}
 for path,blob in delta.items():
  put(target/'project'/path,blob)
  manifest[path]={'old':digest(base[path])if path in base else None,'new':digest(blob),'size':len(blob)}
 summary={k:dict(collections.Counter(r['mode']for r in updated[k].values()))for k in ('story','gallery')}
 baseline={'base':sha(pack),'delta':manifest,'summary':summary,'items':report,'sources':{q.relative_to(R).as_posix():sha(q)for q in files}}
 put(target/'manifest.json',payload(baseline))
 print(summary,digest(payload(baseline)))
 print('ordinary',len(generated),'held',[(r['label'],q,s['reject'])for r in report.values()for q,s in r['calls'].items()if 'reject'in s][:22])
if __name__=='__main__':
 publish('preview01',[W/'focal.json',W.parent/'cg04/01.json',W.parent/'cg01/01.json',W.parent/'cg02/02.json'])
