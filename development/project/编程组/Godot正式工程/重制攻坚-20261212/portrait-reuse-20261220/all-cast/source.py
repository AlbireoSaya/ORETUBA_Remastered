"""H2 metadata only. No writes outside the two all-cast directories, no image output."""
import sys,csv,json,hashlib,collections,math,re,io,os
from pathlib import Path
a=Path(__file__).resolve().parent;Y=a.parents[1];root=Y.parents[4]
b=Y/'stage210-20261220/portraits';z=root/'临时/Wingless-PortraitReuse-20261220/all-cast'
f=root/'成品/我们没有翅膀 重制版/formal_data';pk=f.parent/'Wingless.pck';lib=f/'image-library'
def j(p):return json.loads(p.read_bytes())
def rows(name):return tsv(b/(name+'.tsv'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p,b):
 if p.exists():assert p.read_bytes()==b,p
 else:p.write_bytes(b)
def emit(p,rows):
 s=io.StringIO(); w=csv.DictWriter(s,fieldnames=list(rows[0]),lineterminator='\n',delimiter='\t')
 w.writeheader();w.writerows(rows);put(p,s.getvalue().encode('utf-8-sig'))
def compact(x):return json.dumps(x,separators=(',',':'),ensure_ascii=False)
def jsonout(path,x):put(path,(json.dumps(x,indent=2,ensure_ascii=False)+'\n').encode())
def rel(p):return p.relative_to(root).as_posix()
def libfile(d):return lib/'objects'/d[:2]/(d+'.png')
R=Y.parents[2]/'资源组'
A=R/'游戏资源库/美术'
M=R/'美术统一'
def loadl(p):return [json.loads(i) for i in p.read_bytes().splitlines() if i]
def tsv(p):return list(csv.DictReader(p.read_text(encoding='utf-8-sig').splitlines(),delimiter='\t'))

def cnt(key):return dict(collections.Counter(x[key]for x in s))
U=R.parent/'UI组/Godot界面开发实例/冬日回眸-明日香动态标题-r01/全量制作';H=R/'游戏资源库/美术/历史/立绘/2026-09-19-2x'
c=loadl(U/'catalog/aliases.jsonl');v=j(U/'portraits/face_references.json')

g=loadl(M/'五源立绘超分前清点_20261125/主图分组.jsonl')
orig={(q['source'],q['key']):q for G in g for card in [G['proposed_master']]+G['reference_cards'] for q in card['original_members']}
old=[p for p in loadl(U/'catalog/portraits.jsonl') if p['eligible']]
byrgba=collections.defaultdict(list)
for x in old:
 if (x['source'],x['asset_key']) in orig:byrgba[orig[x['source'],x['asset_key']]['rgba_sha256']].append(x)
avlib=[x for x in loadl(A/'索引.jsonl') if x.get('category') in ('portrait_component','portrait') and x['status']=='selected']

s=rows('六源明细')
from collections import Counter,defaultdict
from functools import lru_cache
p1=j(a.parent/'runtime/r01/r01.json')
assert sha(pk)=='e2674b022f75483ef93c16bca0c667adc0f7d7146270275869612dfe00765c0a'
assert sha(lib/'index.json')==p1['library']
sys.path.insert(0,str(Y/'ui-r40/release'))
from pck40 import parse
base=parse(pk.read_bytes())
for srcname,h in p1['scripts'].items():assert hashlib.sha256(base[srcname]).hexdigest()==h['result']
idx=json.loads(base['motion/identity/index.json'])
sources={src:json.loads(base['motion/identity/'+leaf+'.json'])for src,leaf in idx['chapters'].items()}
profiles={qid:q for k,d in base.items()if k.startswith('motion/identity/profile-') for qid,q in json.loads(d).items()}
oldid={x['id']:x for x in old}
alias={x['id']:x for x in c}
reg={x['id']:x for x in tsv(U/'portraits/registration.tsv')}
projection=j(U/'portraits/projection.json')
captures=tsv(U/'portraits/crop-controls.tsv')
np=j(f.parent/'np-media/np-original-expression.json')
pc=j(lib/'pc-native-portraits-r16.json')
files=j(lib/'index.json')['scenes']
vf={}
for r in files:
 if r['source']!='OTV':continue
 for t in j(lib/r['file'])['selections']:
  w=t.get('otv_native_view',{});rq=t['request']
  if w.get('native_edge_parts') or w.get('native_detail_parts'):
   key=rq['asset_key']
   assert vf.setdefault(key,w)==w
assert len({x['动作图号'] for x in s})==1283
assert len({x['人物'] for x in s})==35
assert sum(int(x['请求数'])for x in s)==24456
assert len(s)==2760
def view(r):
 q=sources[r['来源']]['views'][int(r['视图序号'])]
 assert q[0]==r['动作图号']and q[1]==r['原始资源键']and q[4]==json.loads(r['原生尺寸'])and q[6]==r['配方']
 return q
def pieces(r):
 q=view(r);kind=q[6]
 if q[1] in p1['keys']:
  spec=overlay[p1['keys'][q[1]]]
  if 'patch' in spec:return []
  x,y,u,w=spec['box']
  return [('portrait01局部',[x,y,u-x,w-y])]
 if kind=='pc_r16':
  return [('PC原边带',[l,t,r-l,b-t]) for part in pc['views'][q[12]]['fragments'].get(q[13],[])for l,t,r,b in [part['rect']]]
 if kind=='np_sidecar':
  return [('NP原表情',next(t['rect']for t in np['recipes'].values() if t['piece']['sha256'] in r['初始物件摘要']))]
 if kind=='vita_fragments':
  v=vf[q[1]]
  return [('Vita原表情' if 'native_detail_parts' in v else 'Vita原边带',t['logical_rect_xywh']) for t in (v.get('native_detail_parts') or v.get('native_edge_parts'))]
 return []
overlay=j(a.parent/'runtime/r01/proof.json')['views']
def clamp(xa,xb,lo,hi):return max(0,min(xb,hi)-max(xa,lo))
def overlap(a,b):
 x,y,w,h=a;u,v,m,n=b
 return clamp(x,x+w,u,u+m)*clamp(y,y+h,v,v+n)
def faceboxes(r):
 q=view(r);p=profiles[q[0]];fac=p.get('facial')or {}
 fx,fy,tx,ty=q[9];cx,cy,cw,ch=q[8]; nw,nh=q[4]
 boxes=[]
 for tag,coords in [('眼',item.get('rect',[]))for item in fac.get('eyes',[])]+[('眉',item.get('brow',[]))for item in fac.get('eyes',[])]+[('口',fac.get('mouth',{}).get('rect',[]))]:
  if len(coords)!=4:continue
  x,y,w,h=coords
  boxes.append((tag,[(fx*x+tx-cx)/cw*nw,(fy*y+ty-cy)/ch*nh,w*fx/cw*nw,h*fy/ch*nh]))
 return boxes
