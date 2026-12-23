"""Read only the reviewed portrait dispatch tables. No dialogue, CG or delivered package writes."""
from collections import Counter
from functools import lru_cache
from pathlib import Path
import csv,json,hashlib
a=Path(__file__).resolve().parent;Y=a.parents[1];root=Y.parents[4]
f=root/'成品/我们没有翅膀 重制版/formal_data'; z=root/'临时/Wingless-PortraitReuse-20261220/runtime'
L=f/'image-library';P=f/'prelude-image-admission'
def j(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
@lru_cache(None)
def pinned(p,h):
 assert sha(p)==h
 return j(p)
def lookup(parent,record):return pinned(parent/record['file'],record['sha256'])
def rowkey(r):return (r['source'],r['scene'],r['site']['pc'] if r['source']=='Prelude' else r['use_id'])
file=Y/'stage210-20261220/portraits/接入待核.tsv'
tsv=list(csv.DictReader(file.read_text(encoding='utf-8-sig').splitlines(),delimiter='\t'))
tab={(x['来源'],sid,u):x for x in tsv for sid,u in json.loads(x['场景与请求号_前奏为PC'])}
scene={(s['source'],s['scene']):s for s in j(L/'index.json')['scenes']}
pre={s['scene']:s for s in j(P/'index.json')['scenes']}
r16=L/'pc-native-portraits-r16.json';pc=j(r16)
check=set();stats=Counter();ot={};used=set()
for k,v in pc['views'].items():
 for part in v['parts']+sum(v['fragments'].values(),[]):
  path=L/part['path']
  assert path.stat().st_size==part['bytes'] and sha(path)==part['sha256']
  check.add(part['sha256'])
for row in pc['rows']:
 r=row['request'];s=r['source'];sn=r['scene'];idx=rowkey(r)
 if idx not in tab:continue
 assert idx not in used
 used.add(idx)
 x=tab[idx];assert x['资源键']==r['asset_key']
 if s=='Prelude':
  cell,=[v for v in lookup(P,pre[sn])['calls'][str(idx[-1])]['rows'] if v['request']==r]
  assert cell['operation']=='file' and cell['stage_method'] in ('actor_prepare','actor_pose_cross')
  assert cell['retired_pc_source']['old_part']['sha256']==row['original_sha256']
  assert all(cell['geometry'][field]==row[field]for field in ('native_size','native_origin'))
 else:
  sel,=[v for v in lookup(L,scene[s,sn])['selections'] if v['request']==r]
  assert sel['selection_grade']=='selected_original' and sel['rendition']['operation']=='file'
  part,=sel['rendition']['parts'];assert part['sha256']==row['original_sha256']
  if s=='OT':ot[(sn,r['site'],row['recipe'].upper())]=row
 stats[s+'/'+x['入口类型']]+=1
assert len(used)==864 and len(ot)==526
remaining=Counter()
for key,x in tab.items():
 if key in used:continue
 remaining[x['入口类型']]+=1
 if x['入口类型']=='同源表情':
  s,sn,uid=key
  t,=[v for v in lookup(L,scene[s,sn])['selections'] if v['request']['use_id']==uid and v['request']['asset_key']==x['资源键']]
  assert t['rendition']['operation']=='file' and t['rendition']['parts'][0]['raster_size']==[669,985]
assert remaining=={'NP原表情':3,'同源表情':95}
selected={};hits={}
for leaf in ('source-visual-program','whole-owner-program','inherited-owner-program','opening-owner-program'):
 per=set()
 for s in j(f/('presentation-ot-'+leaf+'-v1.json'))['scenes']:
  for item in s['actions']:
   site=item.get('origin_site',{}).get('offset')
   for op in item.get('operations',[]):
    if op.get('method')!='actor':continue
    for name,asset in op.get('bindings',{}).items():
     address=(s['scene'],site,name)
     if address not in ot:continue
     r=ot[address]
     assert asset['operation']=='file' and r['original_sha256']==Path(asset['files']['main']).stem
     assert all(asset['geometry'][field]==r[field] for field in ('native_size','native_origin'))
     per.add(address);selected[address]=(leaf,op,asset,item)
 hits[leaf]=len(per)
assert set(ot)==set(selected)
cache=z/'otmatch.json';data=[[list(k),list(v)] for k,v in selected.items()]
if cache.is_file():assert data==j(cache)
else:cache.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8')
doc=dict(sheet=sha(file),sidecar=sha(r16),recipes=len(pc['views']),distinct_verified_parts=len(check),
 physical_or_retired_view=stats,other_strata=remaining,matched_ot=hits,ot_union=len(selected),
 outside_sheet=len(pc['rows'])-len(used),not_runtime=True)
path=a/'r01/routes.json'
if path.exists():assert j(path)==doc
else:path.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(doc)
