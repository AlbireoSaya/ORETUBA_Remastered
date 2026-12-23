import math,hashlib,json,sys
from pathlib import Path
from PIL import Image
import numpy as np
assert __debug__
P=Path(__file__).resolve().parent;root=next(q for q in P.parents if (q/'Galgame.md').is_file())
def js(q):return json.loads((P.parent/q).read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def get(rec):
 f=root/rec['path']
 assert sha(f)==rec['sha']
 return np.array(Image.open(f).convert('RGB'),dtype=np.int16)
v=js('cg/outside.json');legacy=js('cg/not_marked.json')
old=js('cg01/legacy.json')
a=[k for i in range(1,6)for k in js(f'cg01/0{i}.json')]
assert sorted(x['id']for x in a)==sorted(v[i]['id']for i in [*range(66,117),*range(162,175)])
assert [x['id'] for x in old]==[k['id']for k in legacy[:28]]
print('outside',len(a),'eyes',sum(any(p['eyes']for p in x['people'])for x in a),'coat',sum(any(p.get('coat')for p in x['people'])for x in a),'held',sum(not x['people']for x in a))
print('legacy',len(old),'eyes',sum(any(p['eyes']for p in x['people'])for x in old))
assert not any('coat'in g for x in old for g in x['people'])
src={z['id']:z for n in ['cg02/02','cg02/04','cg04/06','cg01/03','cg01/legacy']for z in js(n+'.json')}
wanted={arr[i]['id']:arr[j]['id']for arr,li in [(legacy,[(19,20),(25,24)]),(v,[(55,58),(56,58),(57,58),(158,160),(159,160),(162,163)])]for i,j in li}
rows=js('cg01/paired.json')
assert len(rows)==8 and {q['id']:q['closed']for q in rows}==wanted
ref={k['id']:k for k in v+legacy}
for q in rows:
 s,t=ref[q['id']],ref[q['closed']]
 data=np.max(np.abs(get(s)-get(t)),axis=2)
 oldeyes=src[s['id']]['people'][0]['eyes']
 assert len(oldeyes)==len(q['eyes'])==2
 peak=[]
 for ey,r in zip(oldeyes,q['eyes']):
  poly=np.array(r['polygon']);lash=np.array(r['lash'])
  ax=np.subtract(*ey['corners'][::-1]);assert (np.diff(lash@ax)>0).all() and 5<=len(lash)<=9
  for pt in [*ey['top'],*ey['bottom'],*lash]:
   d=poly-pt;e=np.roll(d,1,axis=0);cross=((d[:,1]>0)!=(e[:,1]>0))&(d[:,0]-d[:,1]*(e[:,0]-d[:,0])/(e[:,1]-d[:,1]+1.e-20)>0)
   assert np.sum(cross)%2
  pts=np.rint(np.linspace(poly,np.roll(poly,-1,axis=0),40)).astype(int)
  peak.append(int(data[pts[:,:,1],pts[:,:,0]].max()))
 print(s['label'],t['label'],peak)
for f in sorted(P.glob('*.json')):print(f.name,sha(f))
