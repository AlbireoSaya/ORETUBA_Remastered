from views import *
import numpy as np
from collections import Counter
L=json.loads((P/'cg/r03/project/motion/events/links.json').read_bytes())
print(Counter((L['gallery'][r['row']['id']]['mode'],bool(any(p.get('eyes') for p in r['detail']['people']))) for r in data if r['card']))
for r in data:
 if r['target']: print(r['slot'],r['row']['label'],L['gallery'].get(r['row']['id'],{}).get('mode'))
 if r['row']['label']=='ASU09':
  q=F/'image-library/objects/30/3004020e9dbc672734f6b8ba12ad85c69e743f026471e27b0ace890a50fd52bc.png'
  if not q.exists(): print('MISSING',q)
  im=Image.open(F/r['row']['image']['file'])
  im.crop((180,60,300,180)).resize((720,720),Image.Resampling.NEAREST).save(T/'09.png')
  if q.exists():Image.open(q).crop((360,120,600,360)).resize((720,720),Image.Resampling.NEAREST).save(T/'09h.png')
imgs={r['row']['label']:np.array(Image.open(F/r['row']['image']['file']).convert('RGB'),float) for r in data if r['title']=='明日香-17'}
for m in ['A','B']:
 for x,y in [(147,162),(195,131),(496,112),(538,90)]:
  a=abs(imgs['ASU07']-imgs['ASU07'+m])[y-17:y+17,x-17:x+17]
  print(m,x,a.mean(),np.percentile(a,95),a.max())
print(len(data),len(L['gallery']))
print([(r['row']['label'],r['row']['kind'])for r in json.loads((W/'map.json').read_bytes())if r['row']['id']in (set(L['gallery'])-{a['row']['id']for a in data})])
print([r['row']['label']for r in data if r['card'] and L['gallery'][r['row']['id']]['mode']=='breath' and any(p.get('eyes')for p in r['detail']['people'])])
for r in data:
 if r['title']=='明日香-17':
  im=Image.open(F/r['row']['image']['file']).convert('RGB')
  im.crop((110,90,240,200)).resize((780,660),Image.Resampling.NEAREST).save(T/(r['row']['label']+'.png'))
