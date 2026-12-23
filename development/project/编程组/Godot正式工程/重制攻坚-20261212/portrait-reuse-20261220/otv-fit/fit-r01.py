from pathlib import Path
import json,hashlib,csv,collections,re,math,os
R=next(p for p in Path(__file__).resolve().parents if (p/'Galgame.md').is_file());Proj=R/'工程/我们没有翅膀——格雷塔迦露德与柳木原'
Y=Proj/'编程组/Godot正式工程/重制攻坚-20261212';B=Y/'portrait-reuse-20261220';T=R/'临时/Wingless-PortraitReuse-20261220';O=B/'otv-fit';W=T/'otv-fit';S=Y/'stage210-20261220/portraits';fd=R/'成品/我们没有翅膀 重制版/formal_data';li=fd/'image-library'
read=lambda p:json.loads(p.read_bytes())
tsv=lambda p:list(csv.DictReader(p.open(encoding='utf-8-sig'),delimiter='\t'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
allrows=tsv(S/'六源明细.tsv')
rows=[d for d in allrows if d['来源']=='OTV']
keys={d['原始资源键']:d for d in rows}
fine=read(T/'scale-match/fine.json')
Rs=Proj/'资源组';A=Rs/'游戏资源库/美术';M=Rs/'美术统一';H=A/'历史/立绘/2026-09-19-2x'
obs=tsv(S/'物件与美术清单.tsv')
jl=lambda p:[json.loads(z)for z in p.read_bytes().splitlines()if z]
art=[z for z in jl(A/'索引.jsonl')if z.get('category')in('portrait','portrait_component') and z.get('status')=='selected']
catalog={z['sha256']:li/z['path']for z in read(li/'index.json')['objects']}
def stems(s):return s.split('ST_')[-1].lower().split('.')[0]
otv={stems(z['key']):z for z in read(T/'all-cast/otv18.json')}; all5={stems(k):z for k,z in keys.items() if k in fine}
import numpy as np
from PIL import Image
def ip(p):
 with Image.open(p)as im:return np.asarray(im.convert('RGBA'))
def rect(t,d):
 s,x,y=t;u,v,w,h=d
 return [round(z,6)for z in (s*u+x,s*v+y,w*s,h*s)]
def hfile(q):
 return {'path':q.relative_to(R).as_posix(),'sha256':sha(q),'size':list(Image.open(q).size)}
def original(r):
 return catalog[json.loads(r['初始物件摘要'])[0]]
import sys,os
os.environ['OMP_NUM_THREADS']='1'
pck=T/'release/portrait01/Wingless.pck'
assert sha(pck)=='e2674b022f75483ef93c16bca0c667adc0f7d7146270275869612dfe00765c0a'
assert sha(li/'index.json')=='0f17c30a466145d3c605b738487e63d7b6fdb126287b94b7cda88bf4103d861d'
assert sha(T/'all-cast/otv18.json')=='7fdda1adc9146da851077620ab7882938f4574ba221f4de1065d3b103de0dbd2'
assert sha(S/'六源明细.tsv')=='53b6c4fe9c08234b7fab56a4a00523814b0b55dd0090c41e71f85f2ca1f2ba5a'
assert sha(Y/'ui-r40/release/pck40.py')=='398bdb9f9579b18543d70cc0665560bf6f5d0fd3fbc840b9bbc58c3bb5ac74b7'
sys.path.insert(0,str(Y/'ui-r40/release'))
from pck40 import parse
base=parse(pck.read_bytes())
idx=json.loads(base['motion/identity/index.json'])
views=json.loads(base['motion/identity/'+idx['chapters']['OTV']+'.json'])['views']
profiles={qid:q for k,d in base.items()if k.startswith('motion/identity/profile-') for qid,q in json.loads(d).items()}
def view(r):
 q=views[int(r['视图序号'])]
 assert q[0]==r['动作图号']and q[1]==r['原始资源键']and q[4]==json.loads(r['原生尺寸'])and q[6]==r['配方']
 return q
def faceboxes(r):
 q=view(r);p=profiles[q[0]];fac=p.get('facial')or {}
 fx,fy,tx,ty=q[9];cx,cy,cw,ch=q[8]; nw,nh=q[4]
 boxes=[]
 for tag,coords in [('眼',item.get('rect',[]))for item in fac.get('eyes',[])]+[('眉',item.get('brow',[]))for item in fac.get('eyes',[])]+[('口',fac.get('mouth',{}).get('rect',[]))]:
  if len(coords)!=4:continue
  x,y,w,h=coords
  boxes.append((tag,[(fx*x+tx-cx)/cw*nw,(fy*y+ty-cy)/ch*nh,w*fx/cw*nw,h*fy/ch*nh]))
 return boxes
frozen={q['统一名']:q for q in tsv(Rs/'美术统一_超分/超分清单.tsv')if q['类别']=='立绘'}
def histverified(p,q):
 row=frozen[p.name]
 assert row['状态']=='ok'and p.name==q.name and row['倍数']=='2'
 for f,tag in [(p,'输入md5'),(q,'输出md5')]:assert hashlib.md5(f.read_bytes()).hexdigest()==row[tag],f
BASEM=M/'立绘'; recs={q['job_id']:q for q in jl(M/'1080p批量超分/等比超分/立绘/receipts.jsonl')}
selected=[x for x in art if x['job_id'] in recs and x['sha256']==recs[x['job_id']]['master_sha256']]
def oldp(n):return BASEM/(n+'.png'),H/(n+'.png'),2.
def data(n):
 k='CHR.cpk::ST_'+n.upper()+'.png'
 d=keys[k];boxes=faceboxes(d)
 if n in otv:
  e=otv[n];x,y,w,h=e['expression'];raw=ip(li/e['parts']['native_detail_parts'][0]['path']);assert raw.shape==(h,w,4)
 else:
  x,y,w,h={'hiy02e':[169,191,121,89],'mis01m':[211,203,119,90],'kob07a':[175,240,113,82],'kob07g':[175,240,113,82],'kob07h':[175,240,113,82]}[n]
  raw=ip(original(d))[y:y+h,x:x+w]
 return d,raw,(x,y,w,h),boxes
def sample(A,xx,yy):
 x=np.clip(xx-.5,0,A.shape[1]-1.0);y=np.clip(yy-.5,0,A.shape[0]-1.0)
 i=x.astype(int);j=y.astype(int);k=np.minimum(i+1,A.shape[1]-1);l=np.minimum(j+1,A.shape[0]-1)
 u=(x-i)[...,None];v=(y-j)[...,None]
 return (A[j,i]*(1-u)+A[j,k]*u)*(1-v)+(A[l,i]*(1-u)+A[l,k]*u)*v
def findxy(a,b,scale):
 h,w=b.shape[:2];j,i=a.shape[:2];px=min(int(w/6),20);py=min(int(h/6),18)
 y=(np.arange(int((h-2*py)*scale))+.5)/scale+py;x=(np.arange(int((w-2*px)*scale))+.5)/scale+px
 x,y=np.meshgrid(x,y);u=sample(b,x,y)[...,:3].mean(-1);a=a[...,:3].mean(-1);m,n=u.shape
 if m>j or n>i:return None
 def windows(q):return q[m-1:,n-1:]-np.pad(q[m-1:,:-n],((0,0),(1,0)))-np.pad(q[:-m,n-1:],((1,0),(0,0)))+np.pad(q[:-m,:-n],((1,0),(1,0)))
 sums=windows(a.cumsum(0).cumsum(1));sns=windows((a*a).cumsum(0).cumsum(1));sigma=np.maximum(sns-sums*sums/u.size,u.size*10)**.5
 u=u-u.mean();cross=np.fft.irfft2(np.fft.rfft2(a)*np.conj(np.fft.rfft2(u,s=a.shape,axes=(0,1))),s=a.shape,axes=(0,1)).real[:j-m+1,:i-n+1]
 r=cross/sigma/max((u*u).sum()**.5,1);b0,a0=np.unravel_index(r.argmax(),r.shape)
 return [scale,float(a0-px*scale),float(b0-py*scale),float(r.max())]
def refine(a,b,t,sg=1.,move=True):
 h,w=b.shape[:2];s,ox,oy=t[:3];cx,cy=w/2,h/2
 par=np.array([s,ox+cx*s,oy+cy*s])
 for dt,step in [(0.44,3),(.18,3),(.07,2),(.026,2)]:
  j,i=np.mgrid[1:h-1:step,1:w-1:step];ii=(b[j,i,3]>=250)
  x=i[ii]+.5-cx;y=j[ii]+.5-cy;ref=b[j[ii],i[ii],:3].astype('f')
  best=1e9
  for a1 in range(4):
   status=False
   for k,dd in enumerate([dt/max(cx,cy),dt,dt]):
    if k==0 and not move:continue
    old=par[k]
    for u in [0,-1,1]:
     v=par.copy();v[k]=old+u*dd
     if not 1.018<v[0]<1.098:continue
     z=sample(a,(x*v[0]+v[1])*sg,(y*v[0]+v[2])*sg)
     diff=np.abs(ref-z[:,:3]).max(-1);ok=z[:,3]>249
     loss=np.where(ok,diff,25.).mean()
     if loss<best-1e-5:par=v;best=loss;status=True
   if not status:break
 return [float(par[0]),float(par[1]-cx*par[0]),float(par[2]-cy*par[0])]
def metric(raw,ref,t,scale,box,face):
 x0,y0,w,h=box;ys,xs=np.mgrid[:h,:w];s,dx,dy=t[:3]
 x=((xs+.5)*s+dx)*scale;y=((ys+.5)*s+dy)*scale
 got=sample(ref,x,y)
 visible=(raw[...,3]==255)&(got[...,3]>254.99)&(x>=1)&(y>=1)&(x<ref.shape[1]-1)&(y<ref.shape[0]-1)
 val=np.abs(got[...,:3]-raw[...,:3]).max(-1)
 ans={}
 def info(keep):
  v=val[keep&visible];mask=np.count_nonzero(keep)
  return [round(float(v.mean()),2),round(float(np.percentile(v,95)),2),round(float((v>70).mean()),4),round(len(v)/max(mask,1),4)] if v.size else None
 for n,(tag,(u,v,b,c)) in enumerate(face):
  ans[tag+str(n)]=info((xs+.5+x0>=u-2)&(xs+.5+x0<u+b+2)&(ys+.5+y0>=v-2)&(ys+.5+y0<v+c+2))
 ans['all']=info(raw[...,3]>=254)
 return ans
alias13={'mis01c':'f_mis01c','mis01k':'f_mis01k','mis01l':'f_mis02l','mis03k':'f_mis04k','mis04k':'f_mis04k','mis04j':'f_mis04j','mis04m':'f_mis04m','mis01m':'f_mis01m','hiy02e':'hiy02e','kob07':'kob03'}
def donor(n,body=False):
 if (not body or n=='hiy02e') and n in alias13:
  name=alias13[n]
  q=next(x for x in selected if x['category']=='portrait'and x['aliases'][2]==name+'.elg'and x['height']>1200)
  j=recs[q['job_id']];p=Path(j['source_path']);h=q['sha256'];dest=catalog.get(h,A/q['path'])
  assert sha(dest)==h and sha(p)==j['source_sha256'] and j['master_size']==[q['width'],q['height']]
  return p,dest,q['width']/j['source_size'][0],q['job_id']
 name='miy07l' if n=='miy07m' else ('f_'+n if not body and n.startswith('mis') and n!='mis01e' else n)
 p,q,s=oldp(name)
 histverified(p,q)
 return p,q,s,name
def locate(n):
 desc,raw,box,face=data(n);p,q,scale,job=donor(n)
 a,b=ip(p),ip(q);t=findxy(a,raw,1.059);native=refine(a,raw,t);fit=refine(b,raw,native,scale)
 return desc,raw,box,face,(p,q,scale,job),a,b,native,fit
def globalreg(fit,box):
 x,y=box[:2];s,dx,dy=fit;return [s,dx-s*x,dy-s*y]
def roi_ok(a,off,b,tr,scale):
 h,w=a.shape[:2]
 tx,ty=off
 s,px,py=tr
 x=(np.arange(w+1)+tx)*s*scale+px*scale
 y=(np.arange(h+1)+ty)*s*scale+py*scale
 u=np.floor(x[:-1]-1).astype('i');v=np.ceil(x[1:]+1).astype('i')
 z=np.floor(y[:-1]-1).astype('i');t=np.ceil(y[1:]+1).astype('i')
 mask=((u>=0)&(v<=b.shape[1]))[None,:]&((z>=0)&(t<=b.shape[0]))[:,None]
 u,v=[np.clip(i,0,b.shape[1]) for i in (u,v)]
 z,t=[np.clip(i,0,b.shape[0]) for i in (z,t)]
 # Summed alpha support ensures the entire projected rectangle is opaque.
 h=np.pad((b[...,3]!=255).cumsum(0,dtype='i').cumsum(1,dtype='i'),((1,0),(1,0)))
 cov=(h[t[:,None],v]-h[z[:,None],v]-h[t[:,None],u]+h[z[:,None],u])==0
 return mask&cov&(a[...,3]==255)
def largest(a):
 h,w=a.shape;ht=[0]*(w+1)
 best=(0,(0,0,0,0))
 for y,r in enumerate(a.tolist()):
  for i,q in enumerate(r):ht[i]=ht[i]+1 if q else 0
  stack=[-1]
  for i,cur in enumerate(ht):
   while ht[stack[-1]]>cur:
    height=ht[stack.pop()];width=i-stack[-1]-1
    if width*height>best[0]:best=(width*height,(stack[-1]+1,y-height+1,width,height))
   stack.append(i)
 return best
def shift(tr,box):
 x,y,w,h=box
 return [tr[0],tr[1]+x*tr[0],tr[2]+y*tr[0]]
def compare(tag,raw,a,b,gt,gs,off,rects,face):
 metrics=[];x0,y0=off
 for fr in rects:
  x,y,w,h=fr;ref=raw[y-y0:y-y0+h,x-x0:x-x0+w]
  assert ref.shape[:2]==(h,w)and np.min(ref[...,3])==255,(tag,fr)
  s,u,v=shift(gt,fr);j,i=np.mgrid[:h,:w]
  u1,v1=u+(i+.5)*s,v+(j+.5)*s
  hd=sample(b,u1*gs,v1*gs);base=sample(a,u1,v1)
  assert hd[...,3].min()>254.999
  def stats(probe):
   delta=probe[...,:3]-ref[...,:3];err=np.abs(delta).max(-1)
   return [round(float(err.mean()),3),round(float(np.percentile(err,95)),3),round(float((err>70).mean()),5),round(float(np.abs(delta.mean(axis=(0,1))).max()),3)]
  # The reference is sampled at original centers, so the high-detail donor is deliberately tested at its sharpest.
  metrics.append(dict(rect=fr,raw=stats(base),hd=stats(hd)))
 return metrics
def choose(n,dbg=False):
 d,r,box,face,(p,q,scale,job),a,b,nt,ft=locate(n);gt=globalreg(ft,box)
 selected=[]
 rawscore=metric(r,a,nt,1,box,face);hdscore=metric(r,b,ft,scale,box,face)
 assert rawscore['all'][0]<=6 and hdscore['all'][0]<=11 and hdscore['all'][-1]>.97,(n,rawscore,hdscore)
 assert all(v is None or (v[0]<11 and v[-1]>.9)for v in rawscore.values()),(n,rawscore)
 assert all(v is None or (v[0]<21 and v[-1]>.9)for v in hdscore.values()),(n,hdscore)
 def apply(p,q,a,b,tr,scale,raw,off,areas,feather):
  mt=compare(n,raw,a,b,tr,scale,off,areas,face);entries=[]
  for region in areas:
   src=rect([z*scale for z in tr],region);asset=hfile(q)
   entry=asset|dict(dst=list(region),src=src,feather=feather)
   entries.append(entry)
  assert all(c['raw'][0]<10 and c['hd'][0]<16 and c['hd'][3]<5.5 for c in mt),(n,mt)
  selected.extend(entries)
  return dict(source=p.relative_to(R).as_posix(),sha256=sha(p),donor_sha256=sha(q),step=scale,transform=tr,metrics=mt)
 e=dict(requests=int(d['请求数']),id=d['动作图号'],view=int(d['视图序号']),key=d['原始资源键'],native=box,rawscore=rawscore,hdscore=hdscore)
 if n in otv or n=='mis01m':
  valid=roi_ok(r,box[:2],b,gt,scale);area,(l,t,width,height)=largest(valid)
  fr=(box[0]+l,box[1]+t,width,height)
  assert area>=.88*r.shape[0]*r.shape[1],(n,fr,box)
  e['detail']=apply(p,q,a,b,gt,scale,r,box[:2],[fr],3)
  e['detail_fraction']=round(float(area/r.shape[0]/r.shape[1]),4)
 if n in all5:
  if n=='mis01m':
   p,q,scale,job=donor(n,True);a,b=ip(p),ip(q);gt=[gt[0],gt[1]+118,gt[2]+74]
  raw=ip(original(d));valid=roi_ok(raw,(0,0),b,gt,scale)
  mask=valid.copy()
  for k in [1,2]:
   for dim in (0,1):mask&=np.roll(valid,k,axis=dim)&np.roll(valid,-k,axis=dim)
  if n=='mis01m':
   # Split around the separately sampled face. No overlap between donors.
   mask[fr[1]:fr[1]+fr[3],fr[0]:fr[0]+fr[2]]=False
  boxes=[];okarea=0
  for j in range((4 if n.startswith('kob')else 5)-len(selected)):
   m,(x,y,w,h)=largest(mask)
   if m<1000 or min(w,h)<14:break
   mask[y:y+h,x:x+w]=False;boxes.append((x,y,w,h));okarea+=m
  if n.startswith('kob'):
   bridge=(181,302,78,27)
   l,t,u,v=bridge;assert valid[t:t+v,l:l+u].all()
   okarea+=int(mask[t:t+v,l:l+u].sum())
   mask[t:t+v,l:l+u]=False;boxes.append(bridge)
  e['body']=apply(p,q,a,b,gt,scale,raw,(0,0),boxes,5)
  e['opaque_covered_fraction']=round(float((okarea+(area if n=='mis01m' else 0))/(raw[...,3]==255).sum()),4)
  if n!='mis01m':
   coverage=np.zeros_like(valid)
   for l,t,u,v in boxes:coverage[t:t+v,l:l+u]=True
   e['detail_in_body']=round(float(coverage[box[1]:box[1]+box[3],box[0]:box[0]+box[2]].mean()),4)
   for k,(l,t,u,v)in face:
    assert coverage[math.floor(t):math.ceil(t+v),math.floor(l):math.ceil(l+u)].all(),(n,k)
 assert 1<=len(selected)<=5
 note='原生轮廓和未覆盖区域保留，依同表情原像配准验证。'+('已在库高清底图，叠加原表情同源高清局部。'if n in otv else'已按有效实心区分片。')
 entry=dict(asset_key=d['原始资源键'],native_size=json.loads(d['原生尺寸']),parts=selected,note=note)
 return entry,e
def jsonb(x):return (json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode()
def freeze(p,x):
 if '--freeze'in sys.argv and not p.exists():p.open('xb').write(x)
 assert p.read_bytes()==x,p
 return sha(p)
def audit():
 items=[];ev=[];radii={};act={z['原图键']:z for z in tsv(B/'all-cast/全角色视图.tsv')if z['来源']=='OTV'}
 assert set(act)==set(keys) and len(keys)==225 and sum(int(r['请求数'])for r in rows)==963
 for r in rows:
  view(r)
  assert act[r['原始资源键']]['请求数']==r['请求数']
 for n in [*all5,*otv]:
  row,e=choose(n)
  if n in otv:
   patch=otv[n]['parts']['native_detail_parts'][0];p=li/patch['path'];assert sha(p)==patch['sha256']
   e['target_detail_sha']=sha(p)
  else:
   p=original(all5[n]);assert sha(p)==p.stem;e['target_direct_sha']=sha(p)
  for part in row['parts']:
   p=R/part['path'];assert p.is_file() and p.resolve().is_relative_to(R) and sha(p)==part['sha256']
   sx,sy,w,h=part['src'];px,py,u,v=part['dst'];tw,th=part['size']
   assert 0<=sx<sx+w<=tw and 0<=sy<sy+h<=th and 0<=px<px+u<=row['native_size'][0] and 0<=py<py+v<=row['native_size'][1]
   assert abs(w/u-h/v)<.00001 and w/u>2.05
   assert p.stat().st_size<=20000000 and max(tw,th)<5300
  items.append(row);ev.append(e)
 # Same-name failures force a wrong-expression counterexample. No pixels are exported.
 negatives={}
 for n in ['miy07m','mis01a','mis01c']:
  d,r,box,face=data(n);a=ip(BASEM/(n+'.png'));tr=refine(a,r,findxy(a,r,1.059));scores=metric(r,a,tr,1,box,face)
  assert scores['all'][0]>18 and max(v[0]for k,v in scores.items() if k.startswith('眼')and v)>50
  negatives[n]=scores
 assert len(items)==23 and sum(e['requests']for e in ev)==83 and len(set(x['asset_key']for x in items))==23
 picked={q['sha256']:q for row in items for q in row['parts']}
 stats=dict(items=len(items),parts=sum(len(q['parts'])for q in items),existing=sum(q['path'].startswith('成品/')for q in picked.values()),supply=len(picked),new_bytes=sum((R/q['path']).stat().st_size for q in picked.values()if not q['path'].startswith('成品/')))
 assert sha(O/'otv-r01.json')=='62f365bf5b9c26d8237e96d7d320d7ecf5305c2f185a6b480d5c0af1295102b4'and (O/'otv-r01.json').read_bytes()==jsonb(items)
 output=dict(stats=stats,negative=negatives,measurements=ev,base=sha(pck),mapping=sha(O/'otv-r01.json'))
 print(stats,freeze(W/'evidence-r01.json',jsonb(output)))
if __name__=='__main__':audit()
