"""Read-only point measurements. Only whitelisted ordinary portrait assets; no generated media."""
from source import *
from PIL import Image
import numpy as npy
hist={p['selected_name'].replace('.png',''):p for p in old}
frozen={p['统一名']:p for p in tsv(R/'美术统一_超分/超分清单.tsv') if p['类别']=='立绘'}
def oldfile(p):return H/(p['variant']+'.png')
def image(path,rgba=None):
 with Image.open(path) as img:
  data=npy.asarray(img.convert('RGBA'))
 if rgba:assert hashlib.sha256(data.tobytes()).hexdigest()==rgba,path
 return data
def certified(p):
 path=oldfile(p);file=path.name
 assert p['eligible'] and p['art_class']=='立绘'
 assert sha(path)==p['sha256']
 freeze=frozen[file]
 assert hashlib.md5(path.read_bytes()).hexdigest()==freeze['输出md5']
 raw=M/'立绘'/file
 assert hashlib.md5(raw.read_bytes()).hexdigest()==freeze['输入md5']
 return raw
def sample(A,x,y):
 u=npy.clip(x-.5,0,A.shape[1]-1.0);v=npy.clip(y-.5,0,A.shape[0]-1.0)
 i=u.astype(int);k=v.astype(int);j=npy.minimum(i+1,A.shape[1]-1);l=npy.minimum(k+1,A.shape[0]-1)
 u=(u-i)[:,None];v=(v-k)[:,None]
 return (A[k,i]*(1-u)+A[k,j]*u)*(1-v)+(A[l,i]*(1-u)+A[l,j]*u)*v
def points(row,raw,x0=0,y0=0):
 ans={}
 for tag,box in faceboxes(row):
  x,y,w,h=box
  lo,hi=max(x0,int(x)-2),min(x0+raw.shape[1],math.ceil(x+w)+2)
  t,b=max(y0,int(y)-2),min(y0+raw.shape[0],math.ceil(y+h)+2)
  if hi<=lo or t>=b:continue
  xx,yy=npy.meshgrid(npy.arange(lo,hi),npy.arange(t,b))
  inp=raw[yy.ravel()-y0,xx.ravel()-x0]
  keep=inp[:,3]>=250
  if keep.sum()<12:continue
  anchor=xx.ravel()[keep]+.5,yy.ravel()[keep]+.5,inp[keep,:3].astype(npy.float64)
  ans.setdefault(tag,[]).append(anchor)
 return {tag:tuple(npy.concatenate(piece)for piece in zip(*sub))for tag,sub in ans.items()}
def measure(points,read,step=.5):
 if not points:return {}
 # Fit one translation for the whole face. A different shift per eye or mouth is not allowed.
 def test(dx,dy,stride):
  scores={};n=0;err=0
  for k,(x,y,c) in points.items():
   target=c[::stride];other=read(x[::stride]+dx,y[::stride]+dy)[:,:3]
   d=npy.abs(target-other)
   err+=d.sum();n+=d.size
   if stride==1:
    a=target.mean(axis=1);b=other.mean(axis=1);a-=a.mean();b-=b.mean()
    denom=npy.sqrt((a*a).sum()*(b*b).sum())
    scores[k]=[round(float(d.mean()),3),round(float((a*b).sum()/denom) if denom else 0,4),len(a)]
  return err/n,scores
 offs=[-1.,-.5,0.,.5,1.]
 _,x,y=min((test(x,y,6)[0],x,y) for x in offs for y in offs)
 _,x,y=min((test(dx,dy,4)[0],dx,dy)for dx in [x-.25,x,x+.25]for dy in [y-.25,y,y+.25])
 err,vals=test(x,y,1)
 return dict(shift=[x,y],mae=round(float(err),3),regions=vals)
def npfile(r):
 n=orig['NP',r['原始资源键']]['name']
 return R/'krkr素材库/np/chr'/('np_'+n+'.png')
npbase={'asu_a':'asu01','asu_b':'asu02','asu_c':'asu03','asu_d':'asu04','asu_e':'asu05','asu_g':'asu08','hiy_c':'hiy03','hiy_e':'hiy05'}
def npfamily(n):return npbase.get(n[:-3])
def history_points(r):
 raw=image(npfile(r),r['原始RGBA摘要'])
 return points(r,raw)
def calibrated(r,Hname,family):
 pts=history_points(r)
 source=projection[family+'-s']['tr']
 d=[]
 for mode in ('l','x'):
  candidate=hist.get('np_'+Hname[:-1]+mode)
  if not candidate or family+'-'+mode not in projection: continue
  assert candidate['actor']==r['人物']
  target=projection[family+'-'+mode]['tr']
  factor=target[0]/source[0];dx=(target[1]-source[1]*factor)/2;dy=(target[2]-source[2]*factor)/2
  p=certified(candidate)
  raw=image(p,orig.get(('NP',candidate['asset_key']),{}).get('rgba_sha256'))
  if any(min(x)*factor+dx<1 or min(y)*factor+dy<1 or max(x)*factor+dx>raw.shape[1]-1 or max(y)*factor+dy>raw.shape[0]-1 for x,y,c in pts.values()):continue
  fit=measure(pts,lambda X,Y:sample(raw,X*factor+dx,Y*factor+dy))
  d.append(dict(mode=mode,name=candidate['selected_name'],id=candidate['id'],path=rel(oldfile(candidate)),sha=candidate['sha256'],same_group=candidate['group']==r['分组'],tr=[round(factor,7),round(dx,3),round(dy,3)],**fit))
 return d
