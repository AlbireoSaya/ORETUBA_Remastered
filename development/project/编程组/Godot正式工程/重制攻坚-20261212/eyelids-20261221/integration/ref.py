from views import *
import sys,hashlib
sys.path.insert(0,str(B/'ui-r40/release'))
from pck40 import parse
b=parse((F.parent/'Wingless.pck').read_bytes())
c=b['motion/events/contract.gd'].decode()
for k,v in b.items():
 if k.endswith('.gd') and ('motion/events/index.json' in v.decode()or 'Contract.USES' in v.decode()or '93bf0f39561' in v.decode() or 'motion/events/links' in v.decode()):print(k)
l=json.loads(b['motion/events/links.json'])
print(len(b['motion/events/lids.json']),len(b['motion/events/links.json']))
print(len(l['story']),len(c.split('USES := ')[1].split(',')))
print('st',[(x['request']['use_id'],x['mode'])for r in data if r['target']for x in (a['active']for a in r['calls']) if x and x['request']['use_id'] in [15233,15261,9190]])
from collections import defaultdict
g=defaultdict(set)
for r in data:
 if r['card']:g[r['card']].add(r['slot'])
 for a in r['calls']:
  if a['active']:g[a['active']['id']].add(r['slot'])
print('conflicts',[(k,v)for k,v in g.items() if len(v)>1])
print('card_refs',len(g))
print('unbound',[k for k in l['story']if k not in {str(a['request']['use_id'])for r in data for a in r['calls']}])
print([r for r in data if r['slot']==984][0]['calls'][-1])
t=b['formal/ota_original_stage.gd'].decode()
print('\n'.join(x for x in t.splitlines() if '083e9d' in x or 'YY_01'in x or 'yy_01'in x or '82595'in x or '1934'in x))
print([k for k,v in b.items()if hashlib.sha256(v).hexdigest().startswith('083e9d')])
