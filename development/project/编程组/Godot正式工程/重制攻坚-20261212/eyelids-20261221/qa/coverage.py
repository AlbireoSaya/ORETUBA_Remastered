"""Join actual Windows evidence to the candidate, requiring the exact shader, dispatch, image, calibration and patch content."""
import json,sys,hashlib,re,copy
from pathlib import Path
from collections import Counter
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
from spec import pk,T,PACK,read
from audit import check
A=T/'qa'
E='motion/events/'
def sha(blob):return hashlib.sha256(blob).hexdigest()
def unpack(label):
 assert re.fullmatch(r'eyelids[0-9]{2}',label)
 d=T/'release'/label
 result=read(d/'delta.json');raw=(d/PACK).read_bytes()
 assert result['label']==label and result['pck']==sha(raw)
 files=pk.parse(raw)
 keep={k:v for k,v in files.items()if k.startswith(E)or k=='motion/events.gd'}
 keep['pin']=result['pck']
 keep['links']=json.loads(keep[E+'links.json'])
 keep['records']=json.loads(keep[E+'index.json'])['items']|json.loads(keep[E+'lids.json'])
 for row in keep['records'].values():
  for k,file in [('paired','lids.bin'),('iris_patch','iris.bin')]:
   if k not in row:continue
   part=row[k];at=part.pop('offset')
   assert at>=0 and part['bytes']>0 and sha(keep[E+file][at:at+part['bytes']])==part['digest']
 return keep
def carried(before,after):
 if before['pin']==after['pin']:return True
 if before['motion/events.gd']!=after['motion/events.gd'] or before['links']!=after['links']:return False
 for name,deps in [('surface.gd',('basic.gdshader','custom.gdshader','soft_lids.gdshader','paired.gdshader')),('contract.gd',('surface.gd','index.json','paper.gdshader','lids.json'))]:
  body=before[E+name]
  for dep in deps:
   old,new=[sha(pkg[E+dep]).encode()for pkg in (before,after)]
   if old!=new:
    if body.count(old)!=1:return False
    body=body.replace(old,new)
  if body!=after[E+name]:return False
 return True
def join(target,kind,runs):
 assert kind in ('gallery','story')
 current=unpack(target)
 jobs={};seen={}
 for label in runs:
  assert re.fullmatch(r'[a-z0-9]+',label)
  scope=check(label)
  path=next(f.parent.name for f in (T/'release').glob('eyelids*/delta.json')if read(f)['pck']==scope['pack'])
  version=current if path==target else unpack(path)
  assert version['pin']==scope['pack'] and not scope['review']
  dispatch=carried(version,current)
  tally=Counter();jobs[label]={'pack':scope['pack'],'receipt':scope['complete'],'dispatch':dispatch,'status':tally}
  spec=read(Q/(label+'.json'))
  assert ('story'in spec)==(kind=='story')
  for k,r in scope['records'].items():
   orig=version['links'][kind][k]
   link=current['links'][kind].get(k)
   assert (orig['image']['sha256']if kind=='gallery' else orig['sha'])==r['sha']
   shader=r['shader'].removeprefix('res://')
   if not dispatch or link!=orig:tally['dispatch_or_identity']+=1;continue
   if version[shader]!=current[shader]:tally['shader']+=1;continue
   if version['records'][link['id']]!=current['records'][link['id']]:tally['profile']+=1;continue
   seen[k]=r|{'job':label,'candidate':path};tally['accepted']+=1
 return current,jobs,seen
def save(path,data):
 if path.exists():assert read(path)==json.loads(json.dumps(data))
 else:
  with path.open('x',encoding='utf8')as f:json.dump(data,f,ensure_ascii=False,indent=1)
def main():
 target,template,out,kind,*runs=sys.argv[1:]
 assert re.fullmatch('[a-z0-9]+',template) and re.fullmatch('[a-z0-9]+',out)
 current,jobs,seen=join(target,kind,runs)
 spec=read(Q/(template+'.json'))
 assert current['pin']==spec['pck'] and ('story'in spec)==(kind=='story')
 all_keys=set(spec['eyes'])
 todo=all_keys-seen.keys()
 if todo:
  fields=['eyes','story']if kind=='story'else['eyes','cards']
  for field in fields:spec[field]={k:v for k,v in spec[field].items()if k in todo}
  if kind=='story':
   spec['cards']={k:v for k,v in spec['cards'].items() if k in {q['picture']for q in spec['story'].values()}}
  targets=read(A/'new01/lids/result.json')['index']['targets']
  first=next((k for k in spec['cards'] if targets[k][1]==0),None)
  if not first:
   first=next(k for k in all_keys if (targets[k][1]==0 if kind=='gallery' else targets[read(Q/(template+'.json'))['story'][k]['picture']][1]==0))
   master=read(Q/(template+'.json'))
   spec['eyes'][first]=master['eyes'][first]
   if kind=='story':
    spec['story'][first]=master['story'][first]
    first=master['story'][first]['picture']
   spec['cards'][first]=master['cards'][first]
  spec['cards']={first:spec['cards'][first]}|spec['cards']
  save(Q/(out+'.json'),spec)
 else:
  assert all_keys<=seen.keys()
  if kind=='gallery':
   assert all_keys=={k for k,v in current['links']['gallery'].items()if v['mode']=='motion'}
  records={k:v for k,v in seen.items()if k in all_keys}
  save(A/(out+'.json'),dict(pack=current['pin'],jobs=jobs,records=records,kind=kind,eyes=sum(v['eyes']for v in records.values()),cards=len(records)))
 print(kind,'registered',len(all_keys),'matched',len(all_keys&set(seen)),'todo',len(todo),'jobs',[(k,v['status'])for k,v in jobs.items()])
if __name__=='__main__':main()
