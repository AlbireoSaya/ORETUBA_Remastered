"""Compare real renderer breath endpoints and expression locks to the installed polish03 baseline."""
from pathlib import Path
from collections import Counter
import sys,json,hashlib,re
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from spec import T,OUT,pk,PACK,read
A=T/'qa'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(label):
 root=A/label
 run=read(root/'run.json'); receipt=read(root/'complete.json')
 assert run['label']==label and sha(root/'probe.gd')==run['probe'] and receipt['exit']==0 and sha(root/'run.json')==receipt['run'] and run['witness']==sha(Q/(label+'.json'))
 for n,d in receipt['receipt'].items():assert sha(root/run['case']/n)==d
 r=read(root/'lids/result.json')
 assert r['pin']==run['pack'] and r['all_ages'] and not r['errors'] and r['ok'] and r['profile']=='cleared' and all(r['checks'].values())
 items={v['id']:v for v in r['samples'].values()}
 assert len(items)==len(r['samples'])==r['index']['count']==r['index']['display'] and set(items)==set(r['index']['targets'])
 return items,r['pin'],sha(root/'complete.json')
def pack(p,pin):
 raw=p.read_bytes()
 assert hashlib.sha256(raw).hexdigest()==pin
 b=pk.parse(raw)
 get=lambda n:json.loads(b['motion/events/'+n+'.json'])
 return get('links')['gallery'],get('index')['items']|get('lids'),{k:v for k,v in b.items()if k.startswith('motion/events/') or k=='motion/events.gd'}
def body(row):
 return [{k:v for k,v in p.items() if k!='eyes'}for p in row['people']]
def vertex(v):
 start=v.index(b'void vertex()')
 a=v.index(b'{',start)
 depth=1
 for j in range(a+1,len(v)):
  depth+=(v[j]==123)-(v[j]==125)
  if not depth:return v[:j+1]
 raise ValueError('missing vertex body')
def verify(label,candidate):
 assert re.fullmatch('breath[0-9a-z]+',label) and re.fullmatch('eyelids[0-9]{2}',candidate)
 old,p0,h0=load('breath');new,p1,h1=load(label)
 g0,i0,b0=pack(OUT/'polish03'/PACK,p0);g1,i1,b1=pack(T/'release'/candidate/PACK,p1)
 assert set(old)==set(g0) and set(new)==set(g1)
 assert b0['motion/events.gd']==b1['motion/events.gd']
 assert b0['motion/events/plain.gdshader']==b1['motion/events/plain.gdshader']
 for shader in ('basic','custom','paper','soft_lids','paired'):
  n='motion/events/'+shader+'.gdshader'
  assert vertex(b0[n])==vertex(b1[n]),n
  assert b'if(shut>.0001)'in b1[n][b1[n].index(b'void fragment()'):]
 assert set(v['label']for k,v in old.items()if k not in new)=={'ASU06','ASU11','ASU11A'}
 assert len(new.keys()-old.keys())==1 and len(old.keys()-new.keys())==3
 counts=Counter();rows={};review=[]
 for k,v in new.items():
  card=i1[g1[k]['id']]
  same=k in old
  assert v['source']==g1[k]['image']['sha256'] and v['mode']==g1[k]['mode']
  for i,frame in enumerate(v['frames']):
   assert frame['channels'] and all(c['closure']==0 and c['arm']==c['neck']==c['shoulder']==i*2-1 for c in frame['channels'])
  assert v['changed']==(v['frames'][0]['digest']!=v['frames'][1]['digest'])
  if v['mode']=='breath':
   assert v['fixed'] and v['lock0']==v['lock1'] and v['state']['closure']==0
   counts['locked']+=1
  if not v['changed']:
   counts['zero_gain']+=1
   if any(p['gain']!=0 for p in card['people']):review.append([k,'fixed despite nonzero gain'])
  if not same:
   assert v['label']=='ASU07' and v['title']=='明日香-17'
   counts['added']+=1
  else:
   assert old[k]['source']==v['source'] and g0[k]['rect']==g1[k]['rect'] and body(i0[g0[k]['id']])==body(card)
   if old[k]['frames']==v['frames']:counts['identical_endpoint_pairs']+=1
   else:review.append([v['title'],v['label'],'endpoints'])
   if v['mode']=='breath':
    if v['lock0']==old[k]['lock0']:counts['identical_fixed_pose']+=1
    else:review.append([v['title'],v['label'],'pose'])
  rows[k]=dict(label=v['label'],title=v['title'],changed=v['changed'],same_endpoints=same and old[k]['frames']==v['frames'],mode=v['mode'])
 report={'pack':p1,'base':p0,'before':h0,'after':h1,'counts':dict(counts),'review':review,'records':rows}
 f=A/label/'equivalent.json'
 if f.exists():assert read(f)==report
 else:
  with f.open('x',encoding='utf8')as s:json.dump(report,s,ensure_ascii=False)
 print(label,sha(f),counts,review[:16])
 return report
if __name__=='__main__':verify(*sys.argv[1:])
