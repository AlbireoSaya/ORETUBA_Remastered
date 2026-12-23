"""全15个接近1:1的OTV裁切。仅数值核对已在库的普通立绘，绝不另存画面。"""
import runpy,sys,hashlib
from pathlib import Path
O=Path(__file__).resolve().parent
M0=O/'fit-r01.py'
assert hashlib.sha256(M0.read_bytes()).hexdigest()=='a585f5b2eb1cb922d7e05943581077b39dbbc8da8b8b61a32335011ec78e0291'
_util=runpy.run_path(str(M0))
globals().update({k:v for k,v in _util.items() if not k.startswith('__')})
assert sha(T/'all-cast/np.json')=='f6aea2607d528c51c87c7ecd852642bc3b84059e4aceca2f755e458976f3a07e'
assert sha(B/'all-cast/全角色视图.tsv')=='07866b4e32f106adbe7be45f2672919bc218c82f85a71465844959973ef4c404'
act={r['原图键']:r for r in tsv(B/'all-cast/全角色视图.tsv') if r['来源']=='OTV' and .8<float(r['主图每屏幕像素_理论'])<1}
npdata=read(T/'all-cast/np.json')
active={}
for z in read(li/'index.json')['scenes']:
 if z['source']!='OTV':continue
 p=li/z['file'];assert sha(p)==z['sha256']
 for q in read(p)['selections']:
  k=q['request']['asset_key']
  if k in act and q.get("otv_native_view"):
   if k in active:assert active[k]['otv_native_view']==q['otv_native_view']
   active[k]=q
def family(n):return 'abcd'[int(n[4])-1] if n.startswith('asu') else None
def mapping(k):
 r=keys[k];q=view(r);a,b,w,h=q[8];m,n=q[4]
 ch=family(stems(k))
 if ch:
  transforms={tuple(f['tr'])for v in npdata.values()if v.get('name','').startswith('asu_'+ch) and v['name'].endswith('s') for f in v.get('family',[])if f['mode']=='l'}
  assert len(transforms)==1
  s,dx,dy=next(iter(transforms))
 else:s,dx,dy=1.,0,0
 s/=1936/1280
 return np.array([s*w/m,s*h/n,a*s+dx,b*s+dy])
def field(k,pad=9,step=1):
 r=keys[k];q=view(r);f=faceboxes(r)
 v=active[k]['otv_native_view'];a,b,w,h=q[8];m,n=q[4]
 assert v['donor_png_sha256']==json.loads(r['初始物件摘要'])[0]
 t=ip(catalog[v['donor_png_sha256']]);assert t.shape==(1089,1936,4)
 x0=min(math.floor(x) for _,(x,y,ww,hh)in f)-pad;y0=min(math.floor(y)for _,(x,y,ww,hh)in f)-pad
 x1=max(math.ceil(x+ww) for _,(x,y,ww,hh)in f)+pad;y1=max(math.ceil(y+hh)for _,(x,y,ww,hh)in f)+pad
 xx,yy=np.meshgrid(np.arange(x0,x1,step)+step*.5,np.arange(y0,y1,step)+step*.5)
 u=a+w/m*xx;d=b+h/n*yy
 ref=sample(t,u,d)
 if v.get('donor_patch_sha256'):
  patch=ip(catalog[v['donor_patch_sha256']])
  l,top,rgt,bot=v['donor_patch_rect']
  assert patch.shape==(bot-top,rgt-l,4)
  mask=(u>=l)&(u<rgt)&(d>=top)&(d<bot)
  ref[mask]=sample(patch,u[mask]-l,d[mask]-top)
 masks=[((xx>=x)&(xx<x+ww)&(yy>=y)&(yy<y+hh))for tag,(x,y,ww,hh)in f]
 return ref,xx,yy,masks
def test(ary,field,tr):
 ref,x,y,masks=field;s,t,a,b=tr
 hd=sample(ary,x*s+a,y*t+b);diff=hd[:,:,:3]-ref[:,:,:3]
 e=np.abs(diff).max(-1)
 return [round(np.mean(e),2)]+[round(np.mean(e[mask]),2)for mask in masks]+[round(abs(diff.mean((0,1))).max(),2),int(min(ref[:,:,3].min(),hd[:,:,3].min()))]
def broad():
 ans={}
 for ch in (None,)+tuple('abcd'):
  fields={k:field(k,7,1) for k in act if family(stems(k))==ch}
  for k in fields:ans[k]=[]
  paths= sorted(H.glob('asu_'+ch+'*l.png'))if ch else [H/(view(keys[k])[0].split(':')[1]+'.png')for k in fields]
  for p in paths:
   m=BASEM/p.name;loaded=ip(m)
   for k,f in fields.items():
    score=test(loaded,f,mapping(k))
    ans[k].append([p.stem,score])
  for k,field1 in fields.items():
   ans[k].sort(key=lambda z:sum(z[1][:-2]))
   assert ans[k]
 return ans
def improve(hd,f,tr):
 ref,x,y,masks=f;s,t,aa,bb=tr
 use=np.logical_or.reduce(masks)
 U=(x*s+aa)[use];V=(y*t+bb)[use];K=ref[use,:3]
 def loss(dx,dy):
  return float(abs(K-sample(hd,U+dx,V+dy)[:,:3]).max(-1).mean())
 dx=dy=0.
 for h in [0.5,0.125,0.03125]:
  e,dx,dy=min((loss(dx+i*h,dy+j*h),dx+i*h,dy+j*h)for i in range(-2,3)for j in range(-2,3))
 return np.array([s,t,aa+dx,bb+dy])
boxes={'miy07a':(209,171,286,268,12),'mis01h':(195,184,345,312,20),'kob02c':(171,222,299,323,15),'kur01d':(199,159,323,254,14),'a':(163,181,298,294,18),'b':(163,181,298,294,18),'c':(170,182,313,299,18),'d':(170,182,313,299,18)}
def box(k):return boxes[family(stems(k))or stems(k)]
def audit_atlas():
 assert set(active)==set(act) and len(act)==15 and sum(int(keys[k]['请求数'])for k in act)==74
 ranked=broad()
 out=[];proof={}
 for k in sorted(act):
  rows1=ranked[k]
  n,rawfit=rows1[0];p,q,_=oldp(n);histverified(p,q)
  assert rawfit[0]<6 and max(rawfit[1:-2])<15 and rawfit[-2]<1
  assert all(s2[0]>=6 or max(s2[1:-2])>=15 or s2[-2]>=1 for _,s2 in rows1[1:])
  hd=ip(q);tr=mapping(k)*2;f=field(k,46,.5);adj=improve(hd,f,tr)
  ref,x,y,masks=f;s,t,a,b=adj
  x0,y0,x1,y1,feather=box(k)
  sel=(x>x0)&(x<x1)&(y>y0)&(y<y1)
  halo=(x>x0-.75)&(x<x1+.75)&(y>y0-.75)&(y<y1+.75)
  assert all(np.all(sel[l]) for l in masks)
  assert sel.sum()==(x1-x0)*(y1-y0)*4
  d=sample(hd,x*s+a,y*t+b)
  diff=d[sel,:3]-ref[sel,:3];err=abs(diff).max(-1)
  alpha=min(d[halo,3].min(),ref[halo,3].min())
  keep=family(stems(k))in('a','b')
  assert alpha>(247.9 if keep else 254.999)
  assert err.mean()<12 and abs(diff.mean(0)).max()<2 and abs(tr-adj).max()<.4
  v=active[k]['otv_native_view']
  for key in ('donor_png_sha256','donor_patch_sha256'):
   if v.get(key):assert sha(catalog[v[key]])==v[key]
  src=[round(float(z),6)for z in (x0*s+a,y0*t+b,(x1-x0)*s,(y1-y0)*t)]
  assert src[0]>=0 and src[1]>=0 and sum(src[::2])<=hd.shape[1] and sum(src[1::2])<=hd.shape[0]
  assert 2.4<min(s,t)<=max(s,t)<3.7 and abs(s-t)<.02
  part=hfile(q)|dict(dst=[x0,y0,x1-x0,y1-y0],src=src,feather=feather)
  if keep:part['keep_alpha']=True
  note='OTV '+n+'，现行裁图含在位表情比对，同姿态眉眼口配准。保留底图及外缘。'
  out.append(dict(asset_key=k,native_size=view(keys[k])[4],parts=[part],note=note))
  proof[k]=dict(view=view(keys[k])[:10],requests=int(keys[k]['请求数']),selection=v,
   labels=[i for i,_ in faceboxes(keys[k])],raw_candidates=rows1[:2],raw_count=len(rows1),raw_sha=sha(p),history=part['sha256'],
   raw_to_hd_delta=[round(float(a),6)for a in adj-tr],screen_physical_1080_min=round(float(min(s,t)*544/1080),4),
   rgb_peak_channel_mae=round(float(err.mean()),4),rgb_bias=abs(diff.mean(0)).round(4).tolist(),
   alpha_min_halo=round(float(alpha),4),keep_alpha=keep)
 h=freeze(O/'otv-atlas-r01.json',jsonb(out))
 print(h,freeze(W/'evidence-atlas-r01.json',jsonb(dict(mapping=h,views=proof))))
if __name__=='__main__':audit_atlas()
