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
def previous_path(before,after,shader,profile):
 if before[shader]==after[shader]:return 'identical_shader'
 if shader not in (E+'basic.gdshader',E+'custom.gdshader',E+'paper.gdshader'):return None
 # Reviewed r04->05 diff, same exact 11 hunks for basic/custom/paper.
 # Changes are inside iris_local and gated by kob, overlap, donor, or
 # explicit slot tests. The only outer declarations are local boolean tests.
 # The two modified non-insertion hunks are in donor (491/492) and 999.
 slots={195,196,197,201,464,465,466,469,470,476,477,491,492,496,534,537,546,547,550,552,575,576,615,618,652,653,654,656,670,672,677,861,862,981,999,1071,1084,1085,1088,1089,1095,662,663,933,1018}
 slot=profile.get('iris_slot')
 if type(slot)!=int or slot<=0 or slot in slots:return None
 if b'_mat.set_shader_parameter(&"iris_slot", int(card.get("iris_slot",0)))' not in before[E+'surface.gd']:return None
 import difflib
 def split(v):
  a=v.index(b'uniform int iris_slot = 0;');b=v.index(b'void fragment()',a)
  return (v[:a],v[b:]),v[a:b]
 orig,x=split(before[shader]);dest,y=split(after[shader])
 if orig!=dest or (sha(x),sha(y))not in {
    ('58fac600b425e5db9871b32021749579e436ca9364ab903c26c6328691558e5b','adfcb882cb196bcc58fba3d6755d8e58118572689c71a79631ba34e9ca278f89'),
    ('73719a344c4bf355ccb8ef03b9b7d6d7b39c6d843d88d232f5b2642e9d5e08b5','90f9c8fabf91c1ad482edec635fb9565e068141a0d5c4895d6adf5afb965b6c9')}:return None
 diff=chr(10).join(difflib.unified_diff(x.decode().splitlines(),y.decode().splitlines(),n=0))
 if sha(diff.encode())!='be41c9d3b591d9581e19b9d77d48b535c76aa3a61f3f575e99626b5eff62fa6e':return None
 return 'unchanged_branch_for_slot_'+str(slot)
def next_path(before,after,shader,profile):
 if before[shader]==after[shader]:return 'identical_shader'
 slot=profile.get('iris_slot')
 if type(slot)!=int or slot<=0 or slot in {654,656,677,999,1089,481}:return None
 if b'_mat.set_shader_parameter(&"iris_slot", int(card.get("iris_slot",0)))'not in before[E+'surface.gd']:return None
 if shader==E+'soft_lids.gdshader':
  if (sha(before[shader]),sha(after[shader]))==('ac6c35e16fabb102bdfe09a8f3e71f720687b72ef672b15de0659cbd798edc24','81d6b22b36fbc7523c4250d4ca8d3d582255dbae657732811884467c2d714c24'):
   return 'unchanged_high_tip_outside_481'
  return None
 if shader not in (E+'basic.gdshader',E+'custom.gdshader',E+'paper.gdshader'):return None
 # r05->r06 reviewed source. Outside slots 654, 656, 677, 999 and 1089,
 # taper_entry stays 1 and multiplying radius by 1 is the identity.
 # The extra eye-zero correction occurs within the existing 999 branch.
 import difflib
 def split(v):
  a=v.index(b'uniform int iris_slot = 0;');b=v.index(b'void fragment()',a)
  return (v[:a],v[b:]),v[a:b]
 orig,x=split(before[shader]);dest,y=split(after[shader])
 if orig!=dest or (sha(x),sha(y))not in {
   ('adfcb882cb196bcc58fba3d6755d8e58118572689c71a79631ba34e9ca278f89','303a88073f8d908b15fdc9d6973d079b4793d592852701c92994ba6dc98368ec'),
   ('90f9c8fabf91c1ad482edec635fb9565e068141a0d5c4895d6adf5afb965b6c9','e00c896a3c9bb130987d0962141afb38b2197475e81f2307a62d31c465705cb3')}:return None
 diff=chr(10).join(difflib.unified_diff(x.decode().splitlines(),y.decode().splitlines(),n=0))
 if sha(diff.encode())!='a7949396b4cf9ed7c284a0a380f09e451ebdad97af040d6c3c0a868a774a3792':return None
 return 'unchanged_05_06_slot_'+str(slot)
def unchanged_path(before,after,shader,profile):
 if before[shader]==after[shader]:return 'identical_shader'
 first=previous_path(before,mid,shader,profile)
 second=next_path(mid,after,shader,profile)
 if first and second:return first+' / '+second
 return None
mid=unpack('eyelids05')
assert mid['pin']=='03b416212fe1cc8ebdca7edd06e12bf3fbea4a5fe8a704128453d0e87ad4675b'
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
   method=unchanged_path(version,current,shader,version['records'][link['id']])
   if not method:tally['shader']+=1;continue
   if version['records'][link['id']]!=current['records'][link['id']]:tally['profile']+=1;continue
   seen[k]=r|{'job':label,'candidate':path,'evidence':method};tally['accepted']+=1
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



