from pathlib import Path
import sys,json,hashlib
W=Path(__file__).resolve().parent
B=W.parents[1]
R=next(d for d in B.parents if (d/'AGENTS.md').exists())
T=R/'临时/Wingless-Eyelids-20261221/integration'
F=R/'成品/我们没有翅膀 重制版/formal_data'
P=B/'polish-20261221'
sys.path.insert(0,str(B/'ui-r40/release'))
from pck40 import parse
raw=(T.parents[1]/'Wingless-Polish-20261221/release/polish03/Wingless.pck').read_bytes()
assert hashlib.sha256(raw).hexdigest()=='99b4395f9d87953b50d47e4ba94818846b1002738d086edcd49bd54ffe4d249d'
base=parse(raw)
assert json.loads(base['motion/events/index.json'])==json.loads((T/'index.json').read_bytes())
import re,collections
load=lambda p: json.loads(p.read_bytes())
age=load(F/'age-rating-r01.json')
cam={i['id']:i for i in map(json.loads,(B/'cg-breath-20261220/census/events.jsonl').read_bytes().splitlines()) if i['grade']=='general' and i['gate']=='all_ages'}
short=json.loads(re.search('const SHORT=(.+)',base['formal/ui/ending/paper.gd'].decode())[1])
links=json.loads(base['motion/events/links.json'])
idx=json.loads(base['motion/events/index.json'])['items']|json.loads(base['motion/events/lids.json'])
counts=collections.Counter()
groups={}
result=[]
for n,r in enumerate(load(F/'gallery-catalog/index.json')['pictures']):
 i=r['id']
 if i not in age['all_ages_gallery_entries']:continue
 family='·'.join(short[a]for a in r['routes'] if a in short)or('共通' if not r['routes'] or 'common'in r['routes'] else '其他')
 if r['kind']=='background':family='背景'
 if r['kind']=='cutin':family='切入图'
 m=re.match('^([A-Z]+_?[0-9]+)([A-Z]{1,2})?$',r['label'].upper())
 key=json.dumps([r['kind'],m[1],r['sources'],r['image']['size'],r['routes']],separators=(',',':'))if m else i
 if key not in groups:
  counts[family]+=1;groups[key]=family+'-'+str(counts[family])
 if i not in cam:continue
 title=groups[key]
 target=title in ['明日香-16','明日香-17','明日香-19','明日香-21','小鸠-2','小鸠-4','小鸠-13','小鸠-17','其他-8','日和子-4','日和子-13']
 code=links['gallery'].get(i,{}).get('id')
 desc=idx.get(code,{})
 calls=[c|dict(active=links['story'].get(str(c['request']['use_id'])))for c in cam[i]['calls']]
 if target:print(title,r['label'],n+1,code,desc.get('actor'),[[e['origin']for e in p.get('eyes',[])] for p in desc.get('people',[])],[(a['request']['use_id'],(a['active']or{}).get('id'))for a in calls])
 result.append(dict(title=title,target=target,slot=n+1,row=r,card=code,detail=desc,calls=calls))
assert json.loads((W/'allages-map.json').read_bytes())==result
print(counts)


