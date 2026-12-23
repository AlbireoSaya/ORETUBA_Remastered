"""汇总两张表，并校验旧的225个OTV视图、调用分母、局部与复用资源。"""
import runpy,io,hashlib
from pathlib import Path
O=Path(__file__).resolve().parent
assert hashlib.sha256((O/'fit-r01.py').read_bytes()).hexdigest()=='a585f5b2eb1cb922d7e05943581077b39dbbc8da8b8b61a32335011ec78e0291'
globals().update({k:v for k,v in runpy.run_path(str(O/'fit-r01.py')).items() if not k.startswith('__')})
assert sha(O/'otv-r01.json')=='62f365bf5b9c26d8237e96d7d320d7ecf5305c2f185a6b480d5c0af1295102b4'
assert sha(O/'otv-atlas-r01.json')=='30d82257117be92bc7516f538d906dee3b718a42de999df025d34a103c3217cf'
assert sha(B/'all-cast/全角色视图.tsv')=='07866b4e32f106adbe7be45f2672919bc218c82f85a71465844959973ef4c404'
a={z['原图键']:z for z in tsv(B/'all-cast/全角色视图.tsv') if z['来源']=='OTV'}
assert len(a)==len(keys)==len(rows)==225 and set(a)==set(keys)
items={z['asset_key']:z for f in ('otv-r01.json','otv-atlas-r01.json')for z in read(O/f)}
evidence={z['key']:z for z in read(W/'evidence-r01.json')['measurements']}
atlas=read(W/'evidence-atlas-r01.json')['views']
assert len(items)==38 and set(items)==set(evidence)|set(atlas)
sup={q['sha256']:q for z in items.values() for q in z['parts']}; assert len(sup)==38
for h,q in sup.items():
 assert sha(R/q['path'])==h
 if h in catalog:assert sha(catalog[h])==h
reg={};saved=[];ids=[];edges=[];actors={}
for row in rows:
 k=row['原始资源键'];n=stems(k);r=a[k];d=float(r['主图每屏幕像素_理论'])
 assert view(row)[1]==k and r['图号']==row['动作图号']
 z=items.get(k);calls=json.loads(row['场景与请求号_前奏为PC'])
 assert len(calls)==int(row['请求数'])==int(r['请求数'])
 ids.extend(v for s,v in calls)
 parts=z['parts'] if z else []
 boxes=faceboxes(row)
 for label,rect1 in json.loads(r['原局部']):
  if '边带'in label:
   l,t,u,v=rect1
   assert 620<=t<t+v<=630 and all(y+h<t for _,(x,y,w,h)in boxes)
   edges.append((k,rect1))
 if n in all5:
  kind='原尺寸直图'; reason='实心区分片覆盖，保持原始轮廓和未命中区域';assert d<.51
 elif n in otv:
  kind='原尺寸表情'; reason='已用大底图，叠加同表情局部，保留旧块和外围';assert d>=1
 elif k in atlas:
  kind='近高清裁切'; reason='提高眉眼口及周围的采样，保留原底图及补边';assert .9<d<1
 else:
  assert d>=1 and not parts and ('边带'in r['原局部']or r['原局部']=='[]')
  kind='保持';reason='原有采样达到标准，沿用现有图层'+('。保留裁切底边'if '边带'in r['原局部']else'')
 for key1,obj in [(kind,reg),(row['人物'],actors)]:
  stats=obj.setdefault(key1,[0,0,0,0]);stats[0]+=1;stats[1]+=len(calls);stats[2]+=int(bool(z));stats[3]+=len(calls)if z else 0
 e=evidence.get(k,{});donors=[Path(e[t]['source']).stem for t in ['detail','body'] if t in e]
 if k in atlas:donors=[Path(parts[0]['path']).stem]
 saved.append([row['人物'],k,r['图号'],row['视图序号'],row['配方'],r['与原97图号重合'],len(calls),d,r['在用操作'],r['原局部'],kind,','.join(donors),len(parts),reason,row['场景与请求号_前奏为PC']])
assert len(ids)==len(set(ids))==963 and len(edges)==14
assert reg=={'原尺寸直图':[5,11,5,11],'原尺寸表情':[18,72,18,72],'近高清裁切':[15,74,15,74],'保持':[187,806,0,0]}
f=io.StringIO();wr=csv.writer(f,delimiter='\t',lineterminator='\n')
wr.writerow(['人物','原图键','视图图号','序号','旧配方','与97图号重合','调用数','原主体每屏幕像素_理论','旧操作','原局部','处置','供体标识','矩形数','理由','场景与请求号'])
wr.writerows(saved)
files=freeze(O/'OTV逐项-r01.tsv',f.getvalue().encode('utf-8-sig'))
stats=dict(views=225,uses=963,groups=reg,actors=actors,edge_parts=edges,unique_donors=len(sup),already_catalog=len(set(sup)&set(catalog)),outside_bytes=sum((R/q['path']).stat().st_size for h,q in sup.items() if h not in catalog),tsv=files)
print(files,freeze(W/'coverage-r01.json',jsonb(stats)),actors)
