"""Run from the Galgame root against the preserved QA captures. No game launch or image output."""
from pathlib import Path
import sys,json,hashlib,re,struct,collections,math
from collections import Counter
leg=Path(__file__).resolve().parent
y=leg.parents[1]
ot=Path('临时/Wingless-Polish-20261221/legacy-eyes')
base=ot.parent/'qa'
tr=Path('临时/Wingless-PortraitReuse-20261220/release2')
def js(q):return json.loads(q.read_bytes())
def sha(q):
 h=hashlib.sha256()
 with q.open("rb")as f:
  for x in iter(lambda:f.read(1024*1024),b""):h.update(x)
 return h.hexdigest()
def code(path):
 wanted=True
 obj={}
 with path.open('rb')as f:
  header=f.read(112);assert header[:4]==b'GDPC'
  f.seek(struct.unpack_from('<Q',header,32)[0])
  for _ in range(struct.unpack('<I',f.read(4))[0]):
   name=f.read(struct.unpack('<I',f.read(4))[0]).rstrip(b'\0').decode()
   off,n,digest,flags=struct.unpack('<QQ16sI',f.read(36))
   if (name.endswith('.gd') or name.endswith('.gdshader') or name.endswith('.json')) and name.startswith('motion/events'):
    ix=f.tell();f.seek(off+112);raw=f.read(n);f.seek(ix)
    assert not flags and hashlib.md5(raw).digest()==digest
    obj[name.removesuffix('.gd')]=raw.decode()
 return obj
now=code(tr/'portrait02/Wingless.pck')

idx=json.loads(now['motion/events/index.json'])['items'];links=json.loads(now['motion/events/links.json']);ga=links['gallery'];ce={r['id']:r for r in map(json.loads,(y/'cg-breath-20261220/census/events.jsonl').read_bytes().splitlines())if r['grade']=='general'and not r['positive_h_label']};
import math
def eyes(k):return [e for a in idx[ga[k]['id']].get('people',[])for e in a.get('eyes',[])]

surf=now['motion/events/surface']
finish=json.loads('{'+surf.split('const FINISH := {',1)[1].split('\n}',1)[0].rstrip().rstrip(',')+'}')
rows=[]
for k,q in ga.items():
 if q['mode']!='motion':continue
 for i,e in enumerate(eyes(k)):
  card=idx[q['id']];cfg=finish.get(card['sha256'],{}).get(str(i),{});ap=cfg.get('aperture',[0.,0.,0.,0.])
  mm=e.get('metric',[1,1]);x,y,w,h=q['rect'];tw,th=q['image']['size'];v=e['factor']*math.hypot(math.sin(e['angle'])*tw/w/mm[0],math.cos(e['angle'])*th/h/mm[1])
  coords=[[cfg.get(f,{}).get(str(j),a)for a,f in zip(z,['top','inside','floor','middle'])]for j,z in enumerate(e['line'])]
  advance=max(max(0.,z[3]-.5*(z[0]+z[1]))for z in coords)
  peak=.158*advance*v
  rows.append(dict(k=k,i=i,label=ce[k]['label'],cfg=cfg,style=e['style'],tracked=ap[2]<0,eye=e,angle=e['angle'],v=v,peak=peak,advance=advance,coords=coords))
from PIL import Image
import numpy as np
def runedge(case):
 d=base/case/'lids';z=js(d/'result.json')
 assert z['ok'] and z['all_ages'] and all(z['checks'].values())
 hist={}
 for f in sorted(d.glob('*-eye*.png')):
  n=f.stem.split('-eye')[0];e=z['samples'][n]
  assert e['phases_expected'][3:5]==[['edge_a',.1579],['edge_b',.1581]]
  assert e['return']==e['open'] and e['motion_changes'] and e['mode']=='motion'
  a=np.asarray(Image.open(f).convert('RGB'),dtype=np.int16)
  h,w,c=a.shape
  frame=a.reshape(3,h//3,4,w//4,c).transpose(0,2,1,3,4).reshape(12,h//3,w//4,c)
  x=np.abs(frame[3]-frame[4]).max(axis=2)
  hist[f.stem]=[int(x.max()),int((x>=10).sum()),int((x>=32).sum()),int((x>=64).sum()),int((x>=128).sum())]
 return hist
allowed=set('AI_07 XX_67 HIY13 HIY09 AI_38 ASU69 KOB04B HIY14 HIY71 ASU07'.split())
def audit(case):
 d=base/case/'lids';res=js(d/'result.json')
 assert res['ok'] and res['all_ages'] and all(res['checks'].values())
 dense=case.startswith('dense')
 mapping={'edge01':('r03','base'),'edge09':('r01','sha'),'edge10':('r02','sha'),'dense11':('r03','sha'),'edge11':('r03','sha')}
 ver,column=mapping[case]
 expected=js(leg/ver/'manifest.json')
 pack=base/case/'host/Wingless.pck'
 assert sha(pack)==res['pin']
 live=code(pack)
 for m in expected['files']:
  assert hashlib.sha256(live[m['path']].encode()).hexdigest()==m[column]
  anchor=live['motion/events/contract' if 'paper' in m['path'] else 'motion/events/surface']
  assert m[column] in anchor
 assert hashlib.sha256(live['motion/events/surface'].encode()).hexdigest() in live['motion/events/contract']
 for f in sorted(d.glob('*-eye*.png')):
  label,ord0=f.stem.split('-eye')
  if label not in allowed:continue
  num=int(ord0)-1;info=res['samples'][label]
  assert info['return']==info['open'] and info['motion_changes'] and info['mode']=='motion'
  key=info['id'];q=ga[key];eye=eyes(key)[num]
  eye_row=next(e for e in rows if e['k']==key and e['i']==num)
  left,top,bw,bh=info['eyes'][num]['box']
  pic=np.asarray(Image.open(f).convert('RGBA'),dtype=np.uint8)
  tiles=pic.reshape(3,bh,4,bw,4).transpose(0,2,1,3,4).reshape(12,bh,bw,4)
  assert [hashlib.sha256(x.tobytes()).hexdigest() for x in tiles]==info['eyes'][num]['sha']
  frame=tiles[:,:,:,:3].astype(np.int16)
  xx,yy=np.meshgrid(np.arange(bw)+.5+left,np.arange(bh)+.5+top)
  vx,vy,vw,vh,_,_=info['geometry'];rx,ry,rw,rh=q['rect']
  mx,my=eye.get('metric',[1.,1.]);co,si=math.cos(eye['angle']),math.sin(eye['angle'])
  x=(rx+(xx-vx)*rw/vw-eye['origin'][0])*mx/eye['factor']
  y=(ry+(yy-vy)*rh/vh-eye['origin'][1])*my/eye['factor']
  u,v=co*x+si*y, -si*x+co*y
  knots=eye.get('knots',np.linspace(eye['lo'],eye['hi'],17))
  a,b,c,e=[np.interp(u,knots,r) for r in np.array(eye_row['coords']).T]
  if eye_row['cfg'].get('code')==6:
   z=.0047252*u*u+.19693*u-36.528
   b=b+np.maximum(z-.5*(a+b),0.)
  w=np.abs(2*(u-eye['lo'])/(eye['hi']-eye['lo'])-1)
  dist=(b-a)*.5+np.maximum(0.,e-(a+b)*.5)
  edge=b+.17*np.maximum(0,e+.5*eye['weight']-b)
  guard=2.75/eye_row['v']
  free=(w<.50)&(v>edge+guard)&(v<(b+.64*(c-b)-guard))

  delta=np.max(np.abs(frame[1:3 if dense else 6]-frame[0]),axis=(0,3))
  iris=[int(free.sum()),int(np.max(delta[free],initial=0)),int(np.sum(delta[free]>=10)),int(np.sum(delta[free]>=32))]
  dark=frame.mean(axis=3)<110
  orig=(w<.32)&(np.abs(v-.5*(a+b))<.25*(b-a))
  measure=[]
  for j in ([0,1,2,3,4,5,6,7,8,9] if dense else [0,1,5,6,7,8,9]):
   close=info['phases_expected'][j][1]
   path=.5*(a+b)*(1-close)+e*close
   thick=(b-a)*(1-close)+eye['weight']*(1-.35*w*w)*close
   mark=(w<.32)&(np.abs(v-path)<np.maximum(.22*thick,.6))
   if not orig.any() or not mark.any(): continue
   measure.append([round(float(np.mean(dark[j][mark])),3),round(float(np.mean(dark[j][orig])),3)])

  yield f.stem,dict(free_n_peak_ge10_ge32=iris,lash_and_old_band=measure,shader=info.get('shader'))
printset={'pictures':len({e['k'] for e in rows}),'eyes':len(rows),'tracked':sum(e['tracked']for e in rows),
 'gt2':sum(n>2 for n in Counter(e['k']for e in rows).values()),'oblique30':sum(abs((math.degrees(e['angle'])+90)%180-90)>=30 for e in rows)}
assert printset['pictures']==128 and printset['eyes']==277
reports={}
for case in sys.argv[1:] or ('edge01','edge09','edge10','dense11','edge11'):
 source=base/case/'lids/result.json';z=js(source);data=dict(audit(case))
 n=10 if case.startswith('dense')else 6
 assert len({k.split('-eye')[0] for k in data})==n
 combined=[e['free_n_peak_ge10_ge32']for e in data.values()]
 out={'pin':z['pin'],'receipt':sha(source),'pictures':n,'eyes':len(data),'exposed':sum(a[0] for a in combined),'peak':max(a[1] for a in combined),'ge10':sum(a[2] for a in combined),'ge32':sum(a[3] for a in combined),'dark_track_min':min(e[0] for a in data.values() for e in a['lash_and_old_band'])}
 if case!='edge01':assert out['peak']==0
 if case.startswith('edge'):
  edge=runedge(case)
  assert set(data)==set(edge)
  out['transition']=[max(x[0]for x in edge.values())]+np.sum(list(edge.values()),0)[1:].tolist()
  for k,e in edge.items():data[k]['diff_peak_ge10_ge32_ge64_ge128']=e
  if case!='edge01':assert out['transition'][1]==0
 reports[case]=dict(summary=out,eyes=data)
print(json.dumps(dict(control=printset,summary={k:r['summary']for k,r in reports.items()},cases=reports),indent=1,allow_nan=False))
