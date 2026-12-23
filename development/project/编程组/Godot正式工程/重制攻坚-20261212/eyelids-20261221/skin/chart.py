from pathlib import Path
import sys, json, math, hashlib
import numpy as np
from PIL import Image
D=Path(__file__).resolve().parent
R=next(t for t in D.parents if (t/'Galgame.md').is_file())
U=R/'临时/Wingless-Eyelids-20261221/skin'
E=D.parents[1]/'polish-20261221/cg/r03/project/motion/events'
J=json.loads((D.parent/'integration/map.json').read_bytes())
links=json.loads((E/'links.json').read_bytes())['gallery']
def eyes(r):
 return [e for p in r['detail']['people']for e in p.get('eyes',[])]
def link(r):return links[r['row']['id']]
def src(r):return R/'成品/我们没有翅膀 重制版/formal_data'/r['row']['image']['file']
def raw(r):return np.array(Image.open(src(r)).convert("RGB"))
def label(r):return r["row"]["label"]
def shape(r):return np.array(link(r)['image']['size'])
def frame(r):return np.array(link(r)['rect'])
def metric(r,e):
 return shape(r)/frame(r)[2:]*e['factor']/np.array(e.get('metric',[1,1]))
def origin(r,e):
 return (np.array(e['origin'])+np.array(r['detail'].get('eye_bias',[0,0]))-frame(r)[:2])/frame(r)[2:]*shape(r)
def project(r,e,u,v):
 c=math.cos(e['angle']);s=math.sin(e['angle'])
 return np.array([c*u-s*v,s*u+c*v]).T*metric(r,e)+origin(r,e)
def box(r,e,extra=0):
 line=np.array(e['line'])
 knots=np.array(e.get('knots',np.linspace(e['lo'],e['hi'],17)))
 pad=e['weight']*.75+4+extra
 q=project(r,e,np.tile(knots,4),line.T.reshape(-1));w,h=shape(r)
 a=np.maximum([0,0],np.floor(q.min(0)-pad*metric(r,e))).astype(int)
 b=np.minimum([w,h],np.ceil(q.max(0)+pad*metric(r,e))).astype(int)
 return [*a.tolist(),*(b-a).tolist()]
old=[r for r in J if (d:=r['detail'])and not d.get('soft') and 'paired'not in d and link(r)['mode']=='motion' and eyes(r)]
assert len(old)==128 and sum(len(eyes(r))for r in old)==277
if __name__=='__main__':
 result={r['row']['id']:[box(r,e)for e in eyes(r)]for r in old}
 for r in old:
  print(r['slot'],label(r),result[r['row']['id']])
 assert all(min(b[2:])>0 for p in result.values()for b in p)
 (D/'boxes.json').write_text(json.dumps(result,ensure_ascii=False),encoding='utf8')

