"""Audit the fixed overlay, original 94 expression locks and ordinary 11-group map."""
from pathlib import Path
import sys,json,hashlib,csv,io,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from views import *
from collections import Counter
version=sys.argv[1]
assert re.fullmatch(r'r[0-9]{2}',version)
folder=W/version
load=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
meta=load(folder/'manifest.json')
root=folder/'project'
for k,d in meta['files'].items():assert sha(root/k)==d
D=root/'motion/events'
new=load(D/'links.json')
c=load(D/'index.json')['items']|load(D/'lids.json')
old=load(P/'cg/r03/project/motion/events/links.json')
original=load(W/'breathing.json')
titles=load(T.parent/'qa/breath/lids/result.json')['titles']
expected={'明日香-16':'ASU06','明日香-17':'ASU07 ASU07A ASU07B','明日香-19':'ASU09','明日香-21':'ASU11 ASU11A','其他-8':'HAR03 HAR03A','日和子-4':'HIY04 HIY04A','日和子-13':'HIY13 HIY13A HIY13B HIY13C','小鸠-2':'KOB02 KOB02A','小鸠-4':'KOB04 KOB04A KOB04B KOB04C','小鸠-13':'KOB13','小鸠-17':'KOB16'}
for title,seq in expected.items():assert [r['row']['label']for r in data if titles[r['row']['id']]==title]==seq.split()
assert all(r['title']==titles[r['row']['id']] for r in data)
assert len(data)==433 and sum(r['target']for r in data)==23
prior={r['鉴赏身份']:r['依据'] for file in ('原无眨眼101','新增候选204')for r in csv.DictReader((P/'cg/r03'/(file+'.tsv')).open(encoding='utf-8-sig'),delimiter='\t')}
def why(slot,picture):
 if slot==207:return '按指定去动态，原眼闭合或被刘海遮挡'
 if slot in (196,197):return '指定明日香补眨，沿用双人剧情的眼位并实测两人独立闭合'
 if slot in (464,537):return '剧情双眼与图库投影对应，使用同一眼位与该图的局部肤色'
 if slot in (190,674,729):return '眼区原尺寸与剧情投影有色差，保留既有剧情眼动和鉴赏原表情'
 if slot in (193,859):return '多人出镜标定有旧审疑项，保留剧情，鉴赏不扩展'
 if slot in (490,652,662,735,780,897):return '旧审见发丝、眼角或遮挡问题，保留鉴赏原表情'
 if slot==984:return '同图不同裁幅，82595单独使用高清剧情纹理，低分辨率鉴赏保留原表情'
 if slot in (673,769,771,772,912,914,915,949,950,951):return '双端均为呼吸，旧眼位缺同幅眨眼采样，禁止直接启用'
 return prior[picture]
def fmt(r):
 row=r['row'];k=row['id'];slot=r['slot'];start=old['gallery'].get(k,{});end=new['gallery'].get(k,{})
 slots=lambda l:','.join(str(z['request']['use_id'])for z in r['calls'] if l['story'].get(str(z['request']['use_id']),{}).get('mode')=='motion')
 ids=[str(z['request']['use_id']or '-') for z in r['calls']]
 eyes=[len(p.get('eyes',[]))for p in c[end['id']]['people']]if end and end['mode']=='motion' else []
 return [slot,r['title'],row['label'],k,len(ids),','.join(ids),start.get('mode','static'),end.get('mode','static'),sum(len(p.get('eyes',[]))for p in r['detail'].get('people',[])),str(eyes),slots(old),slots(new),why(slot,k) if start.get('mode')=='breath'else '']
def report(name,items):
 out=io.StringIO(newline='')
 f=csv.writer(out,delimiter='\t',lineterminator='\n')
 f.writerow(['目录序号','实机标题','内部标签','图库ID','全部调用数','全部调用（横线表示无数字位点）','原鉴赏','本鉴赏','原卡登记眼数','本鉴赏按人物有效眼数','原剧情眼动','本剧情眼动','原仅呼吸分类'])
 f.writerows(map(fmt,items));path=folder/(name+'.tsv')
 blob=out.getvalue().encode('utf-8-sig')
 if '--emit'in sys.argv and not path.exists():path.write_bytes(blob)
 assert path.read_bytes()==blob
 print(name,len(items),sha(path))
report('重点组和剧情',[r for r in data if r['target']])
report('基线仅呼吸',[r for r in data if old['gallery'].get(r['row']['id'],{}).get('mode')=='breath'])
for k in set(old['gallery'])&set(new['gallery']):
 a,b=old['gallery'][k],new['gallery'][k]
 assert old['gallery_scope'][k]==new['gallery_scope'][k]
 assert a|{'mode':b['mode']}==b
 if a['mode']!=b['mode']:assert a['mode']=='breath' and b['mode']=='motion'
for k in set(old['story'])&set(new['story']):assert old['story'][k]==new['story'][k]
for r in data:
 i=r['row']['id'];g=new['gallery'].get(i);a=r['detail']
 if not g:continue
 assert g['image']==r['row']['image'] and c[g['id']]['mode']=='motion'
 if r['slot']!=195:
  p=lambda v:[{k:b for k,b in x.items()if k!='eyes'}for x in v['people']]
  assert p(a)==p(c[g['id']])
 if g['mode']=='motion':
  assert c[g['id']]['iris_slot']==r['slot']
  assert c[g['id']].get('paired')or c[g['id']].get('iris_patch')
for x in (194,206,207):
 r=next(r for r in data if r['slot']==x)
 assert not r['row']['id']in new['gallery_scope'] and not r['row']['id']in new['gallery']
 assert all(str(a['request']['use_id'])not in new['story'] for a in r['calls'])
for k,v in sorted(meta['files'].items()):
 if k.endswith('.gdshader'):
  old_shader=(P/'cg/r03/project'/k).read_text(encoding='utf8')
  current=(root/k).read_text(encoding='utf8')
  for anchor in ['float field_at(','vec2 actor_at(','void vertex()']:
   extract=lambda s:s.split(anchor,1)[1].split('\n}',1)[0]
   assert extract(old_shader)==extract(current),(k,anchor)
assert all(str(int(n))+':true'in (D/'contract.gd').read_text(encoding='utf8')for n in new['story'])
print('same body fields and vertex functions; gallery and story integrity verified')
