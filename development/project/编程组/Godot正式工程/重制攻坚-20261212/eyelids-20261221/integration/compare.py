"""Compare the visual inputs for every active gallery and story binding, ignoring packed byte order."""
from pathlib import Path
import sys,json,hashlib
from collections import Counter
W=Path(__file__).resolve().parent
load=lambda p:json.loads(p.read_bytes())
def inspect(version):
 root=W/version/'project/motion/events'
 atlas=(root/'iris.bin').read_bytes()
 links=load(root/'links.json')
 cards=load(root/'index.json')['items']|load(root/'lids.json')
 maps={};programs={}
 for name in ['basic','paper','custom','paired','soft_lids']:
  programs[name]=hashlib.sha256((root/(name+'.gdshader')).read_bytes()).hexdigest()
 controller=(root/'surface.gd').read_text('utf8')
 for s in programs.values():controller=controller.replace(s,'__shader__')
 for k,c in cards.items():
  if 'iris_patch'in c:
   p=c['iris_patch']
   n=p.pop('offset')
   assert hashlib.sha256(atlas[n:n+p['bytes']]).hexdigest()==p['digest']
 for group in ['gallery','story']:
  for k,v in links[group].items():
   if v['mode']!='motion':continue
   d=cards[v['id']]
   family='soft_lids' if d.get('soft')else 'paired' if d.get('paired')else 'legacy'
   hashes=[programs[s] for s in (['basic','custom','paper']if family=='legacy'else [family])]
   maps[(group,k)]={'slot':d['iris_slot'],'card':v['id'],'family':family,'shader':hashes,'recipe':d,'link':v}
 return maps,controller
previous,current=sys.argv[1:3]
a,one=inspect(previous);b,two=inspect(current);assert a.keys()==b.keys()
changes=[]
for k,r in b.items():
 diff=[s for s in r if a[k][s]!=r[s]]
 if one!=two:diff.append('controller')
 if diff:changes.append(dict(group=k[0],id=k[1],slot=r['slot'],card=r['card'],family=r['family'],changed=diff))
for area in ('gallery','story'):
 rows=[v for v in changes if v['group']==area]
 print(area,len(rows),Counter(tuple(r['changed'])for r in rows))
 print('patches',sorted(set(r['slot']for r in rows if 'recipe'in r['changed'])))
output=W/current/('delta-from-'+previous+'.json')
if '--emit'in sys.argv:
 blob=(json.dumps(changes,ensure_ascii=False,indent=1)+'\n').encode()
 if not output.exists():output.write_bytes(blob)
 assert output.read_bytes()==blob
