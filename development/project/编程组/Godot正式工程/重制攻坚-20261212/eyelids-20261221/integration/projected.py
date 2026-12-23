from views import *
import hashlib,csv
from collections import defaultdict
import numpy as np
load=lambda p:json.loads(p.read_bytes())
L=load(P/'cg/r03/project/motion/events/links.json')
I=load(T/'index.json')['items']|load(P/'cg/r03/project/motion/events/lids.json')
story=[];eyes=[]
for r in data:
 k=r['row']['id'];g=L['gallery'].get(k,{})
 for call in r['calls']:
  a=call['active']
  if not a:continue
  reasons=[]
  if r['target']:reasons.append('priority')
  if a['id']!=g.get('id'):reasons.append('different_card')
  if a['mode']!=g.get('mode'):reasons.append('different_mode')
  if r['slot']in (194,206,207):reasons.append('retire')
  if reasons:story.append(dict(slot=r['slot'],label=r['row']['label'],use_id=call['request']['use_id'],picture=k,story=a,reason=reasons))
  if not g or g['mode']!='breath' or a['mode']!='motion' or any(e['slot']==r['slot']for e in eyes):continue
  path=F/'image-library/objects'/a['sha'][:2]/(a['sha']+'.png')
  dst=Image.open(F/r['row']['image']['file']).convert('RGB')
  if not path.exists():
   assert r['slot']==984;path=F/'media'/a['sha'][:2]/(a['sha']+'.png')
  assert hashlib.sha256(path.read_bytes()).hexdigest()==a['sha']
  src=Image.open(path).convert('RGB')
  scores=[]
  for p in I[a['id']]['people']:
   for e in p['eyes']:
    def extract(im,l):
     x,y=e['origin'];ox,oy,w,h=l['rect'];x=(x-ox)*im.width/w;y=(y-oy)*im.height/h
     u=(e['hi']-e['lo'])*.7*e['factor']/e.get('metric',[1,1])[0];dx=u*im.width/w;dy=u*im.height/h
     return np.array(im.resize((48,32),Image.Resampling.BILINEAR,box=(max(0,x-dx),max(0,y-dy),min(im.width,x+dx),min(im.height,y+dy))),float)
    A=extract(src,a);B=extract(dst,g);diff=abs(A-B)
    scores.append([round(diff.mean(),2),round(np.percentile(diff,95),2),round(np.corrcoef(A.mean(-1).ravel(),B.mean(-1).ravel())[0,1],4)])
  print(r['slot'],r['row']['label'],scores)
  eyes.append(dict(slot=r['slot'],label=r['row']['label'],scores=scores))
(W/'story-qa.json').write_text(json.dumps(story,indent=1,ensure_ascii=False),encoding='utf8')
(W/'projection.json').write_text(json.dumps(eyes,indent=1),encoding='utf8')


