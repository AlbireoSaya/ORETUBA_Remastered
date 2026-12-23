from views import *
from collections import Counter
L=json.loads((P/'cg/r03/project/motion/events/links.json').read_bytes())
I=json.loads((T/'index.json').read_bytes())['items']|json.loads((P/'cg/r03/project/motion/events/lids.json').read_bytes())
count=lambda card:sum(len(p['eyes'])for p in I[card]['people'])
diff={};extra=[];rest=[]
for r in data:
 if not r['card']:continue
 g=L['gallery'][r['row']['id']]
 s=[c['active'] for c in r['calls'] if c['active']]
 for a in s:
  if a['id']!=r['card']:
   diff[a['id']]=dict(slot=r['slot'],label=r['row']['label'],card=a['id'],detail=I[a['id']],gallery=g,story=a)
 if g['mode']=='breath':
  (extra if count(r['card']) else rest).append(r)
  if count(r['card']):print(r['slot'],r['row']['label'],g.get('eye_bias'),g['rect'],r['detail']['size'],count(r['card']),[(a['mode'],a['size'],a['sha']==g['image']['sha256'],a['id']==r['card'])for a in s])
print('diff',len(diff),'extra',len(extra),'rest',len(rest))
for a in diff.values(): print(a['slot'],a['label'],a['card'],count(a['card']),a['story']['mode'],a['story']['size'],a['story']['rect'],a['story'].get('eye_bias'))
(W/'story-override.json').write_text(json.dumps(diff,ensure_ascii=False,indent=1),encoding='utf8')
contact(extra,'extra',255,191,5)
contact(rest,'rest',176,132,7)
