"""Read all sheets assigned to integration, including reused samples and
cold-start programs. Verify evidence identities before examining pixels."""
import csv,json,sys,re
from pathlib import Path
from functools import lru_cache
from collections import Counter
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parent))
import inventory as b

@lru_cache(None)
def capture(root):
 return b.load(root/'result.json')['samples']
@lru_cache(None)
def signatures(ver):
 return b.load(b.HERE/ver/'delta.json')['signatures']
def verify(ver,emit):
 assert re.fullmatch('r[0-9]{2}',ver)
 path=b.T/'qa'/('seams'+ver[1:]+'.tsv')
 table=b.load(b.HERE/'baseline.json')['configs']
 wanted={a['config']:a for a in table if a['owner']=='g1' and a['eyes']}
 found=set()
 links=set()
 rows=list(csv.reader(path.open(encoding='utf-8-sig'),delimiter='\t'))[1:]
 work=[r for r in rows if r[22]=='g1']
 stats=Counter()
 per=Counter()
 ns=0
 evidence=[]
 dual={}
 for row in work:
  k,eye,tag,typ,fx,cfg=int(row[2]),int(row[4])-1,row[5],row[6],row[7],row[8]
  p=Path(row[10])
  assert p==b.T/'qa'/row[9]/'lids'/f'{tag}-eye{eye+1:02}.png'
  now=wanted[cfg]
  assert k==now['slot'] and typ==now['source'] and fx in now['programs']
  assert (now['card'],now['owner'])==(row[23],row[22]) and row[21] in map(str,now['positions'])
  assert row[25]==signatures(ver)[str(k)]==signatures('r'+row[27][3:])[str(k)]
  assert b.sha(p.read_bytes())==row[24]
  m=capture(p.parent)[tag]
  assert (m['source'],m['name'])==(now['sha'],now['card'])
  assert m['shader']=='res://motion/events/'+fx+'.gdshader'
  assert m['open']==m['return'] and len(m['eyes'])==now['eyes']
  e=m['eyes'][eye]
  assert e['changed'] and e['box']==list(map(int,row[12:16]))
  count=int(row[11])
  cols=6 if count==30 else 4
  w,h=e['box'][2:]
  with Image.open(p) as image:
   assert image.size==(w*cols,h*count//cols) and image.mode=='RGBA'
   digests=[]
   for n in range(count):
    y,x=divmod(n,cols)
    digests.append(b.sha(image.crop((x*w,y*h,x*w+w,y*h+h)).tobytes()))
  assert digests==e['sha']
  assert digests[1:15]==digests[16:][::-1] if count==30 else digests[2]==digests[11] and digests[5]==digests[10]
  found.add((cfg,fx,eye))
  links.add((now['card'],eye))
  stats[row[26]]+=1
  per[typ]+=1
  evidence.append([cfg,k,tag,typ,fx,eye+1,row[27],row[9],row[10],count,row[24],row[26]])
  if len(now['programs'])>1:dual.setdefault((cfg,row[21],eye),[]).append(digests)
  ns+=count
 missing={(cfg,f,i)for cfg,v in wanted.items()for f in v['programs']for i in range(v['eyes'])}-found
 assert not missing,missing
 assert all(len(z)==2 and z[0]==z[1] for z in dual.values())
 assert links=={(k,i)for k,s in b.active.items() if s in b.g1 for i in range(b.eyes(b.cards[k]))}
 result=dict(version=ver,signed=b.sha((b.HERE/ver/'manifest.json').read_bytes()),seams=b.sha(path.read_bytes()),consistency='open-return_reversed-grid',cards=len({k for k,i in links}),eyes=len(links),entries=len(wanted),sheets=len(evidence),by_path=per,source=stats,frames=ns,dual_program_eye_pairs=len(dual))
 print(result)
 if emit:b.save(b.HERE/ver/'自管眼区复核.json',b.pack(result),True)
if __name__=='__main__':verify(sys.argv[1],'--emit'in sys.argv)

