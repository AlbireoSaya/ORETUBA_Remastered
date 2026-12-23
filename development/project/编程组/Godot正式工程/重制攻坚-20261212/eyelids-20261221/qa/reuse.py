"""Bind endpoint and gallery switch observations to a later release with no executable change on either path."""
from pathlib import Path
import sys,hashlib,json,re
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from coverage_v2 import A,E,read,sha,unpack,carried,save
from equivalent import body,vertex,verify
def balanced(source,opening):
 i=source.index(b'{',opening);n=1
 for j in range(i+1,len(source)):
  n+=(source[j]==123)-(source[j]==125)
  if not n:return j+1
 raise ValueError('unclosed block')
def fragment(src):
 start=src.index(b'void fragment()')
 branch=src.index(b'if(shut>.0001)',start)
 assert src.count(b'if(shut>.0001)',start)==1
 return src[start:branch]+src[balanced(src,branch):]
def reuse(candidate):
 old=unpack('eyelids04');new=unpack(candidate)
 s=read(A/'static04/complete.json')
 assert s['exit']==0 and s['run']==sha((A/'static04/run.json').read_bytes())
 for k,pin in s['receipt'].items():assert sha((A/'static04/lids'/k).read_bytes())==pin
 live=read(A/'static04/lids/result.json')
 assert live['pin']==old['pin'] and live['ok'] and not live['errors'] and all(live['checks'].values())
 assert {k for k,v in live['samples'].items()if v['mode']=='still'}=={'ASU06','ASU11','ASU11A'}
 assert len(live['samples'])==7
 proof=verify('breath04','eyelids04')
 assert proof['pack']==old['pin'] and not proof['review'] and len(proof['records'])==278
 assert carried(old,new) and old['links']==new['links']
 hashes={}
 for name in ('basic','custom','plain','paper','paired','soft_lids'):
  key=E+name+'.gdshader'
  a,b=old[key],new[key]
  if a==b:hashes[key]={'same':sha(a)};continue
  assert vertex(a)==vertex(b) and fragment(a)==fragment(b)
  hashes[key]={'vertex':sha(vertex(a)),'open_path':sha(fragment(a)),'old':sha(a),'new':sha(b)}
 for k,link in new['links']['gallery'].items():
  assert k in proof['records']
  before=old['records'][link['id']];after=new['records'][link['id']]
  assert body(before)==body(after)
  assert {x:y for x,y in before.items() if x not in ('iris_patch','people')}=={x:y for x,y in after.items() if x not in ('iris_patch','people')}
  assert [len(p.get('eyes',[]))for p in before['people']]==[len(p.get('eyes',[]))for p in after['people']]
 result={'previous':old['pin'],'target':new['pin'],'static_receipt':sha((A/'static04/complete.json').read_bytes()),'breath_proof':sha((A/'breath04/equivalent.json').read_bytes()),'profiles':278,'links':sha(new[E+'links.json']),'shaders':hashes,'static':3,'switch_tests':4,'proof':'r04 measured on Windows. Equivalent branch and identical motion controls on target.'}
 name=A/('reuse'+candidate[-2:]+'.json')
 save(name,result)
 print(name.name,sha(name.read_bytes()))
if __name__=='__main__':reuse(sys.argv[1])
