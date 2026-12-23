"""Read the installed baseline and the frozen change. No rendering, save, or write outside evidence."""
from pathlib import Path
import sys
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]/'all-cast'))
from source import *
out=here/'evidence';out.mkdir(exist_ok=True)
manifest=j(here/'r02.json')
assert sha(here/'r02.json')=='de04a8ed2dbaf2c45cfcc002223abfcd8daa9812343b5ba168ba47a894f691ac'
assert sha(pk)==manifest['story'] and sha(lib/'index.json')==manifest['library']
for k,vv in manifest['scripts'].items():
 assert (hashlib.sha256(base[k]).hexdigest() if k in base else None)==vv['prior']
 assert sha(here/'project'/k)==vv['result']
for path,ref in [('assets.json','assets'),('应用明细.tsv','applied'),('额外脸部调用.tsv','face_extra'),('np-evidence.json','np_evidence')]:
 assert sha(here/path)==manifest[ref]
for path,h in manifest['inputs'].items():assert sha((a.parent if '/'in path else here)/path)==h
gd=(here/'project/formal/portrait_reuse.gd').read_text('utf8')
spec,sites=(json.loads(re.search('const '+k+' := (.*)',gd).group(1))for k in ('SPECS','SITES'))
assets=j(here/'assets.json');packed={o['sha256']:o for o in assets};assert len(packed)==len(assets)
registered={};original={}
for k,vv in spec.items():
 for part in vv['parts']:
  for e in [part]+([part['patch']]if part.get('patch')else []):
   h=e['sha256']
   if e.get('packed'):
    assert packed[h]['size']==e['size'] and packed[h]['target']=='portrait-reuse/'+h+'.png'
    path=root/packed[h]['path'];assert not libfile(h).exists()
   else:path=libfile(h)
   if h not in registered:
    assert sha(path)==h
    registered[h]=rel(path)
  x,y,w,h=part['src'];W,H=part['size']
  assert 0<=x<x+w<=W+.0001 and 0<=y<y+h<=H+.0001
  x,y,w,h=part['dst'];W,H=vv['native_size']
  assert 0<=x<x+w<=W+.0001 and 0<=y<y+h<=H+.0001
  if part.get('solid_only'):assert part['keep_alpha']
assert set(packed)<=set(registered)
def call(r):
 uid=r['use_id'] if r['source']!='Prelude' else r['site']['pc']
 return '|'.join([r['source'],r['scene'],r['asset_key'],r['role'],str(uid)])
def register(q,gate):
 k=call(q)
 if k not in sites:return
 assert sites[k][0]==q['site'] and k not in original,k
 original[k]=gate
npall=[]
for item in files:
 if item['source']=='Prelude':continue
 for row in j(lib/item['file'])['selections']:
  rq=row['request'];gate=row.get('gate_policy',{}).get('kind')
  if rq['source']=='NP'and rq['role']=='synchronized_face_crop':npall.append(row)
  if call(rq) not in sites:continue
  assert row['status'] in ('admitted_rendition','held_np_original_expression_sidecar')
  register(rq,gate)
prep=f/'prelude-image-admission'
for item in j(prep/'index.json')['scenes']:
 assert sha(prep/item['file'])==item['sha256']
 for pcnum,dispatch in j(prep/item['file']).get('calls',{}).items():
  for r in dispatch.get('rows',[]):
   q=r.get('request')
   if not q or q.get('asset_key')not in spec or call(q) not in sites:continue
   assert dispatch['method']in ('actor_prepare','actor_pose_cross')
   assert r['operation']=='file'and int(q['site']['pc'])==int(pcnum)
   assert r['geometry']['native_size']==spec[q['asset_key']]['native_size']
   register(q,'prelude_'+dispatch['method'])
assert set(sites)==set(original),(len(sites),len(original),list(set(sites)-set(original))[:3])
bill=tsv(here/'应用明细.tsv');extras=tsv(here/'额外脸部调用.tsv')
body=[r for r in bill if r['用途']!='synchronized_face_crop']
active=Counter((r['来源'],r['原图键'])for r in body)
assert all(sum(int(r['请求数'])for r in s if (r['来源'],r['原始资源键'])==k)==count for k,count in active.items())
baseinfo=tsv(a/'全角色视图.tsv');assert len(baseinfo)==len(s)
named={};summ=[];details=[];npe=j(here/'np-evidence.json')
for index,r in enumerate(s):
 origin=r['原始资源键'];actor=r['人物'];act=r['动作图号'];q=view(r);cnt=int(r['请求数'])
 key=(r['来源'],origin);width=q[4]
 match=next(it for it in baseinfo if it['图号']==act and it['来源']==r['来源']and it['原图键']==origin and it['视图']==r['视图序号'])
 info=next((it for it in bill if it['原图键']==origin),{})
 old=match['状态']
 if r['元数据选择层']=='160专用未接':old='160章原有专用接力，限无调色的有效 R16 凭据'
 new=old;decision='保持';why='原主图或原裁切已在用，未确证有更高有效采样的同表情供体'
 if key in active:
  why=info['内容'];decision='候选接入'
  if r['来源']=='NP':new='同源整幅'if npe[origin]['full']else'同姿近景头部'
  elif origin in p1['keys']:new='原有高清底图加局部'
  elif origin.startswith('Prelude:CHR.LPK/kur'):new='仅发顶'
  elif any(p['dst']==[0,0,*width]for p in spec[origin]['parts']):new='整幅配准，保留原色差区及透明度'
  else:new='局部'
 elif origin in p1['keys']:
  why='现有完整同表情高清组合'if 'yuu02'in origin else'前奏诗原肩部与另一版本有改绘，沿用已生效的高清主体'
 elif r['来源']=='NP':why='已取 2560×1440 同源大图'
 elif r['配方']=='vita_fragments':why='原图边带保持位置和边缘，不以同名整幅替代'
 elif r['配方']=='pc_r16':why='沿用有条件配方，特殊颜色与原像素调用保留'
 elif r['配方'] in ('ota_atlas','vita_atlas'):why='沿用已注册的大图实际裁切框，未确认有更多有效细节'
 named.setdefault(actor,[]).append([act,origin,cnt,key in active,new])
 details.append(dict(人物=actor,图号=act,来源=r['来源'],视图=r['视图序号'],原图键=origin,脚本请求数=cnt,原物件=match['在用主件'],调整前=old,方案=decision,调整后=new,备注=why,供体文件=compact([registered[part['sha256']]for part in spec.get(origin,{}).get('parts',[])])))
for actor,rr in named.items():
 change=[x for x in rr if x[3]]
 summ.append(dict(人物=actor,图号=len({x[0] for x in rr}),原图键=len({x[1]for x in rr}),总请求=sum(x[2]for x in rr),新增适配图号=len({x[0]for x in change}),新增适配原图键=len({x[1]for x in change}),新增适配请求=sum(x[2]for x in change),沿用原方案请求=sum(x[2]for x in rr if not x[3]),新增类型=compact(Counter(x[4]for x in change))))
emit(out/'逐人对照.tsv',summ);emit(out/'逐项对照.tsv',details)
registered_np={uid for evts in sources['NP']['scenes'].values() for site,uid,role,n in evts if role=='synchronized_face_crop'}
faces=[]
for t in npall:
 r=t['request'];k=r['asset_key'];uid=r['use_id'];sc=t.get('source_crop')or{}
 result='原方案'
 if call(r)in sites:result='同源整幅'if npe[k]['full'] else '同姿近景头部'
 elif sc.get('raster_size')==[2560,1440]:result='已用原有大图'
 else:result='动态登记外独立调用，未获同姿同窗口证据'
 faces.append(dict(场景=r['scene'],请求=uid,原图键=k,计数='独立脸部259'if uid in registered_np else'另计41',门槛=t['gate_policy']['kind'],窗口=compact(sc.get('source_rect_raster_exact')),供体=r['asset_key']in spec,处理=result))
emit(out/'独立脸部.tsv',faces)
m=dict(基线=manifest['story'],版本=sha(here/'r02.json'),站点=len(sites),原门槛=Counter(original.values()),新增包内PNG=len(packed),项目已有库对象=len(registered)-len(packed),新增包内字节=sum((root/p['path']).stat().st_size for p in assets),所有人物=len(named),所有图号=len(set(x['动作图号']for x in s)),总请求=sum(int(x['请求数'])for x in s),调整人物=sum(x['新增适配请求']>0 for x in summ),调整图号=len({r['动作图号']for r in body}),调整原图键=len(active),新增适配请求=len(body),按来源=Counter(r['来源']for r in body),NP脸部=dict(Counter(r['计数']+'_'+r['处理']for r in faces)),无需变更的原图键=[r['原始资源键']for r in s if r['元数据选择层']=='原图'and r['原始资源键']not in spec])
assert [m[k] for k in ('所有人物','所有图号','总请求','新增适配请求','站点')]==[35,1283,24456,1566,1848]
assert len(registered_np)==259 and len(faces)==300
jsonout(out/'summary.json',m);print(compact(m))
