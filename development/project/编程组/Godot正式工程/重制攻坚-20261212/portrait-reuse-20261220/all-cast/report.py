from source import *
npdata=j(z/'np.json')
pcases=[];lines=[];art={r['sha256']:r for r in avlib}
orig97={r['动作图号']for r in s if r['元数据选择层']=='原图'}
for r in s:
 q=view(r);p=profiles[q[0]]; d=pieces(r);v=q[8];w,h=q[4]
 touched=sorted({k for k,box in faceboxes(r) if any(overlap(box,piece)>0 for _,piece in d)})
 name=q[1];amount=int(r['请求数']); current=json.loads(r['分层配方物件摘要'])or json.loads(r['初始物件摘要'])
 use=libfile(current[0]);mode='现有大图';path='';alt='';risk=''
 if name in p1['keys']:
  spec=overlay[p1['keys'][name]]
  use=libfile(spec['main']);mode='已有高清整图' if 'patch' in spec else '已有高清身体配原局部'
  v=[0,0]+spec['hd']
 elif r['元数据选择层']=='原图':mode='原件待专项'
 elif q[6]=='pc_r16':mode='PC条件高清'
 elif q[6]=='np_sidecar':mode='NP底图配原表情'
 elif q[6]=='vita_fragments':mode='Vita高清配原局部'
 elif q[6] in ('vita_atlas','ota_atlas'):mode='已用裁切大图'
 if q[0] in orig97:risk='由97专项按来源复查'
 if r['来源']=='NP':
  data=npdata[name]
  if data['exact']:
   c=data['exact'][0];alt=c['name'];path=c['file']
   risk='原输入逐RGBA一致，现用2倍件' if c['active']else '同源整图可用，画布和有效采样为现用1.322倍，锐度另核'
   if c['active']:mode='已有高清整图'
  else:
   c=data['family'][0];alt=c['name'];path=c['path']
   risk='同表情近景，限局部再配准，景别不同'
  pcases.append(dict(人物=r['人物'],主图=q[0],键=name,原名=data['name'],计数=amount,判断=risk,候选=alt,路径=path,高清SHA=c['sha']if data['exact']else c['sha'],L及X局部对照=compact(data['family'])))
 elif q[6]=='pc_r16' or (q[6]=='vita_fragments' and touched):
  alt=p['asset_key'];e=oldid.get(q[0]);path=rel(H/(e['variant']+'.png')) if e else ''
  risk='参考标定关联，未证明能替换原生局部'if touched else '裁切后已用，在库大画幅不直接覆盖'
 elif not risk:risk='已用实际大图，暂无更合适供体'
 if not path and byrgba.get(r['原始RGBA摘要']):
  e=byrgba[r['原始RGBA摘要']][0];path=rel(H/(e['variant']+'.png'));alt=e['selected_name']
 if not path:
  candidates=[x for x in avlib if x.get('asset_key')==name and x['representation'] in ('portrait_master','component_texture')]
  if candidates:
   c=candidates[0];path=rel(A/c['path']);alt=c['job_id']
 if not use.is_file():use=next((libfile(x)for x in current if libfile(x).is_file()),None)
 assert not path or (root/path).is_file()
 factor={'NP':1.5,'OTV':1080/544}.get(r['来源'],1.8)
 lines.append(dict(人物=r['人物'],图号=q[0],来源=r['来源'],原图键=name,视图=r['视图序号'],请求数=amount,与原97图号重合='是'if q[0]in orig97 else '否',状态=mode,标定图景别=p['camera'],表情登记=p.get('face',''),原尺寸=compact(q[4]),实际取样框xywh=compact([round(n,3)for n in v]),主图每屏幕像素_理论=round(min(v[2]/w,v[3]/h)/factor,3),原局部=compact(d),原局部交叠=''.join(touched),在用主件=rel(use)if use else '',在用操作=r['图层操作'],已验收工单=r['字节命中现行任务'],可查供体或关联名=alt,候选路径=path,候选判断=risk))
emit(a/'全角色视图.tsv',lines)
emit(a/'NP同源与同表情.tsv',pcases)
def stats(group,n):
 total=sum(r['请求数']for r in group)
 count=lambda cond:sum(r['请求数']for r in group if cond(r))
 return dict(人物=n,图号=len(set(r['图号']for r in group)),原图键=len(set(r['原图键']for r in group)),合计请求=total,原97图号请求=count(lambda r:r['与原97图号重合']=='是'),已接入整图或局部=count(lambda r:r['状态']!='原件待专项'),保留原件=count(lambda r:r['状态']=='原件待专项'),原局部触及脸框=count(lambda r:r['原局部交叠']),NP同源整图可复用=count(lambda r:r['候选判断'].startswith('同源整图')),NP近景局部候选=count(lambda r:r['候选判断'].startswith('同表情')),来源='、'.join(sorted({r['来源']for r in group})))
per=[stats([r for r in lines if r['人物']==n],n)for n in sorted({r['人物']for r in lines})]
emit(a/'逐人清单.tsv',per)
outline=dict(total=stats(lines,'全部'),original97=stats([r for r in lines if r['与原97图号重合']=='是'],'97'),np_overlap=sorted({r['图号']for r in lines if r['来源']=='NP'and r['与原97图号重合']=='是'}))
print(outline);jsonout(a/'口径.json',outline)
