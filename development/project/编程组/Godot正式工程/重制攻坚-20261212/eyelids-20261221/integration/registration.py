"""Registration of extra ordinary story textures in native gallery pixel coordinates. No image output."""
from pathlib import Path
from collections import Counter
import math,sys,hashlib,io,csv
sys.path.insert(0,str(Path(__file__).resolve().parent))
from views import *
import numpy as np
load=lambda p:json.loads(p.read_bytes())
root=W/'r05/project/motion/events'
C=load(root/'index.json')['items']|load(root/'lids.json')
L=load(root/'links.json')
calls=load(W.parent/'qa/scenes04.json')['story']
tested={use for key,trial in calls.items()for use in [key,*trial['aliases']]}
assert len(tested)==83
focus={178,480,481,718,719,925,927,1071,654,656,677,999,1089}
def gray(path,digest,size):
 src=path.read_bytes()
 assert hashlib.sha256(src).hexdigest()==digest
 with Image.open(io.BytesIO(src)) as im:
  if im.size!=tuple(size):im=im.resize(tuple(size),Image.Resampling.LANCZOS)
  return np.asarray(im.convert('L'),dtype=np.float32)
def corr(a,b):
 a=a-a.mean();b=b-b.mean()
 return float((a*b).mean()/max(1.e-8,a.std()*b.std()))
def box(eye,rect,size):
 startx,starty,w,h=rect;sx,sy=size
 vx,vy=eye.get('metric',[1,1]);x,y=eye['origin'];f=eye['factor']
 c,s=math.cos(eye['angle']),math.sin(eye['angle'])
 knots=eye.get('knots')or np.linspace(eye['lo'],eye['hi'],len(eye['line']))
 pts=[((x+(u*c-v*s)*f/vx-startx)*sx/w,(y+(u*s+v*c)*f/vy-starty)*sy/h)for u,vs in zip(knots,eye['line'])for v in vs]
 xs,ys=zip(*pts)
 return max(6,int(min(xs))-4),max(6,int(min(ys))-4),min(sx-6,math.ceil(max(xs))+4),min(sy-6,math.ceil(max(ys))+4)
def shift(a,b,roi):
 x,y,x2,y2=roi
 assert x2>x and y2>y
 ref=a[y:y2,x:x2]
 dest=b[y:y2,x:x2]
 direct=corr(ref,dest)
 # Rank integer translation hypotheses by mean absolute difference.
 pairs=[(float(np.abs(ref-b[y+j:y2+j,x+i:x2+i]).mean()),i,j) for j in range(-6,7)for i in range(-6,7)]
 best,dx,dy=min(pairs)
 base=pairs[84][0]
 return [round(direct,6),dx,dy,round(base,4),round(best,4)]
stream=io.StringIO(newline='')
writer=csv.writer(stream,delimiter='\t',lineterminator='\n')
writer.writerow(['槽位','原标签','调用','本批13','鉴赏尺寸','剧情尺寸','裁幅','全图亮度相关系数','眼序','鉴赏眼框','眼区亮度相关系数','横移','纵移','原位平均绝对差','最优位平均绝对差'])
count=Counter();seen=set();scores=[];whole=[];alluses=[];issues=[]
for r in data:
 k=r['row']['id'];slot=r['slot'];group={}
 for c in r['calls']:
  u=str(c['request']['use_id'])
  if u in tested or u not in L['story']:continue
  s=L['story'][u]
  if s['mode']!='motion':continue
  g=L['gallery'][k];im=g['image']
  assert s['id']==g['id']and s['rect']==g['rect']and g['mode']=='motion' and not s.get('eye_bias') and not g.get('eye_bias')
  if s['sha']==im['sha256']:count['same_uses']+=1;continue
  assert s['size']!=im['size']
  group.setdefault(s['sha'],[]).append(u);alluses.append(u)
 for digest,uses in group.items():
  s=L['story'][uses[0]];size=im['size']
  a=gray(F/im['file'],im['sha256'],size)
  b=gray(F/'image-library/objects'/digest[:2]/(digest+'.png'),digest,size)
  wide=round(corr(a[::3,::3],b[::3,::3]),6)
  whole.append((wide,slot));seen.add(slot)
  if slot in focus:count['focus_uses']+=len(uses)
  eyes=[e for p in C[s['id']]['people'] for e in p['eyes']]
  for n,e in enumerate(eyes,1):
   roi=box(e,s['rect'],size)
   v=shift(a,b,roi)
   scores.append((v[0],slot,n));count[tuple(v[1:3])]+=1
   if slot in focus:count['focus_eyes']+=1
   if v[1]!=0 or v[2]!=0 or v[0]<.96 or wide<.96:issues.append([slot,n,v])
   writer.writerow([slot,r['row']['label'],','.join(uses),int(slot in focus),str(size),str(s['size']),str(s['rect']),wide,n,str(roi),*v])
assert len(seen)==155 and len(alluses)==280 and focus<=seen
print('uses',len(alluses),'slots',len(seen),'eyes',len(scores),count,'min',min(whole),sorted(scores)[:8],'issues',len(issues),issues[:18])
path=W/'剧情与鉴赏异分辨率眼位.tsv'
blob=stream.getvalue().encode('utf-8-sig')
print(hashlib.sha256(blob).hexdigest())
if '--emit'in sys.argv:
 if not path.exists():
  with path.open('xb')as f:f.write(blob)
 assert path.read_bytes()==blob
