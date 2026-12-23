"""Bounded edge sampling of existing ordinary portrait assets. Writes numbers only."""
import json,hashlib,io,csv,sys,collections
from pathlib import Path
a=Path(__file__).resolve().parent;Y=a.parents[1];root=Y.parents[4]
z=root/'临时/Wingless-PortraitReuse-20261220/runtime'
f=root/'成品/我们没有翅膀 重制版/formal_data'
out=a/'r01' if '--freeze' in sys.argv else z/'candidate02'
def j(p):return json.loads(p.read_bytes())
def sha(data):return hashlib.sha256(data).hexdigest()
def emit(name,data):
 path=out/name
 if path.exists():assert path.read_bytes()==data
 else:path.write_bytes(data)
import numpy as np
from PIL import Image
iv=z.parent/'inventory'
def pix(digest):
 p=f/'image-library/objects'/digest[:2]/(digest+'.png')
 with Image.open(p) as im:return np.asarray(im.convert('RGBA'))
def samp2(a,x,y):
 x=np.minimum(np.maximum(x-.5,0),a.shape[1]-1.0);y=np.minimum(np.maximum(y-.5,0),a.shape[0]-1.0)
 i=x.astype(int);k=y.astype(int);j=np.minimum(i+1,a.shape[1]-1);l=np.minimum(k+1,a.shape[0]-1)
 u=(x-i)[...,None];v=(y-k)[...,None]
 return (a[k,i]*(1-u)+a[k,j]*u)*(1-v)+(a[l,i]*(1-u)+a[l,j]*u)*v

def edge(A,B,box):
 x,y,r,b=box
 assert A.shape[0]*B.shape[1]==B.shape[0]*A.shape[1]
 scale=B.shape[0]/A.shape[0]
 lo=[];samples=[]
 for xx,yy in [(np.array([x]),np.arange(y,b+.01,.125)),(np.array([r]),np.arange(y,b+.01,.125)),(np.arange(x,r+.01,.125),np.array([y])),(np.arange(x,r+.01,.125),np.array([b]))]:
  raw=samp2(A,xx,yy);hd=samp2(B,xx*scale,yy*scale);samples.append(np.abs(raw-hd).max(-1))
  lo.append(min(raw[:,3].min(),hd[:,3].min()))
 return {'channel_peak':round(float(max(q.max()for q in samples)),4),'worst_side_p95':round(float(max(np.quantile(q,.95)for q in samples)),4),'alpha_min':round(float(min(lo)),4)}
report=j(out/'proof.json');manifest=j(out/'r01.json')
ivfile=a.parent/'inventory/立绘复用候选-r01.tsv';ivsha=sha(ivfile.read_bytes())
assert ivsha=='7e0b3cae923538a3dc1b97605ae9bb227b25fb7b0e08cb80125f6f1e944eccb4'
inventory=list(csv.DictReader(ivfile.read_text(encoding='utf-8-sig').splitlines(),delimiter='\t'))
assert len(inventory)==106 and sum(int(x['请求数']) for x in inventory)==890
donors=j(iv/'donors.json')
screens={};results=[];proven=collections.Counter(q['req'][4]for q in report['calls'])
for row in inventory:
 k=row['原图键'];o=row['原图文件SHA256']
 grade=row['候选等级']
 status='原图保留'; note=row['依据与限制']
 if k in manifest['keys']:
  assert int(row['请求数'])==proven[k] and manifest['keys'][k]==o
  s=report['views'][o];box=s['box']
  donor=next(x for x in donors[k]['variants'] if x['file']==s['main'] and x['direct'])
  note=f"身体 {donor['ref']}，{donor['ratio']}×，物件 {s['main']}。"
  if 'patch' in s:
   status='双高清候选已接入'
   assert row['高清片SHA256']==s['patch'] and json.loads(row['高清片半开框'])==box
   note+=f"同位高清补块 {s['patch']}，半开框 {box}。"
   if o not in screens:
    B=pix(s['main']);P=pix(s['patch']);l,t,r,b=box
    diff=np.abs(B[t:b,l:r].astype(np.int16)-P.astype(np.int16))
    rim=np.ones(diff.shape[:2],bool);rim[1:-1,1:-1]=False
    one=diff[rim];rim[:6]=True;rim[-6:]=True;rim[:,:6]=True;rim[:,-6:]=True
    assert one.max()<=1 and one[:,3].max()==0 and diff[rim].max()<=3
    screens[o]={'mode':'6x patch','perimeter_peak':int(one.max()),'perimeter_changed':int((one>0).any(-1).sum()),'perimeter_alpha_peak':int(one[:,3].max()),'rim6_peak':int(diff[rim].max())}
  else:
   status='高清身体配原图局部候选已接入'
   if o not in screens:
    A=pix(o);B=pix(s['main']);stats=edge(A,B,box)
    assert stats['channel_peak']<=16 and stats['worst_side_p95']<=8 and stats['alpha_min']>=254
    assert donor['alpha']==0 and donor['rim_min']==255
    l,t,r,b=box;w,h=s['size'];areas=[t*w,(h-b)*w,l*(b-t),(w-r)*(b-t),(b-t)*(r-l)]
    assert min(areas)>0 and sum(areas)==w*h
    screens[o]=dict(mode='registered local sampling',**stats,source_part_area=areas[-1],fraction=round(areas[-1]/(w*h),4),tiles=areas)
   p=screens[o]
   note+=f"原图局部 {box}，占画布 {p['fraction']:.2%}，接缝峰差 {p['channel_peak']}，最差单边 p95 为 {p['worst_side_p95']}。"
 elif grade=='清晰身体加原图局部':
  boxes={'cea7c0fd':[136,85,277,179],'ce05e43b':[144,77,283,172],'eb259bf7':[144,93,283,172],'07ad8421':[144,91,283,172],'ef11302b':[281,208,331,281],'32e6e3d2':[281,208,331,281],'0330d221':[297,210,342,282]}
  box=boxes[o[:8]]
  v=next(t for t in donors[k]['variants'] if t['direct'] and t['alpha']==0 and t['rim_min']==255)
  if o not in screens:
   stats=edge(pix(o),pix(v['file']),box)
   assert stats['channel_peak']>16 or stats['worst_side_p95']>8
   screens[o]=dict(mode='reject sampled seam',box=box,donor=v['file'],**stats)
  stats=screens[o]
  note=f"试算 {v['ref']}，框 {box} 接缝峰差 {stats['channel_peak']}，最差单边 p95 为 {stats['worst_side_p95']}，保留原图。"
 elif '需验边缘' in grade:
  note=f"候选原尺寸 Alpha 不同 {row['Alpha差异像素']} 点，差异框周围 4 单位最低 Alpha 为 {row['边缘最低Alpha']}。未证明可无缝拼接。"
 results.append([k,status,note,row['请求数']])
s=io.StringIO();w=csv.writer(s,delimiter='\t',lineterminator='\n')
w.writerow(['原图键','落地状态','备注','请求数']);w.writerows(results)
emit('应用明细.tsv',s.getvalue().encode('utf-8-sig'))
q=j(f/'presentation-ot-lighting-cues-v1.json')['scenes']
stats=collections.Counter();examples=[]
for (scene,pc,n),(_,o,asst,x) in j(z/'otmatch.json'):
 writes=[(act['origin']['site']['offset'],act['args']['value']) for y in q if y['scene']==scene for v in y['before'] for act in v['actions'] if act['origin']['site']['offset']<pc and act['args'].get('flag')==787]
 if writes and max(writes)[1] in [1,2]:
  p,v=max(writes);stats[(n,v+4,x['origin_site']['callee'])]+=1
  examples.append(dict(scene=scene,site=pc,name=n,write=p,possible_word=v+4,callee=x['origin_site']['callee']))
assert sum(stats.values())==232
tally=collections.Counter();keys=collections.Counter()
for _,k,_,n in results:tally[k]+=int(n);keys[k]+=1
assert sum(tally.values())==890 and len(proven)==14 and sum(proven.values())==219
d=dict(inventory=ivsha,manifest=sha((out/'r01.json').read_bytes()),keys=keys,requests=tally,measures=screens,ot_787_linear_only=examples)
emit('evidence.json',(json.dumps(d,ensure_ascii=False,indent=2)+'\n').encode())
print(keys,tally); print('manifest',d['manifest'],'evidence',sha((out/'evidence.json').read_bytes()),'table',sha((out/'应用明细.tsv').read_bytes()))
