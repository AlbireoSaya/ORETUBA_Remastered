"""Preflight only. Historical input identity and pose checks are required; no raster output."""
from pathlib import Path
import sys
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]/'all-cast'))
from measure import *
tmp=z.parent/'runtime2'
d=j(z/'np.json')
parts=[]
evidence={}
def full(k,c):
 parts.append(dict(asset_key=k,native_size=[1280,720],parts=[dict(sha256=c['sha'],path=c['file'],size=[2560,1440],src=[0,0,2560,1440],dst=[0,0,1280,720],feather=0)],note='NP 同源同姿整图 '+c['name']))
 evidence[k]=dict(full=True,id=c['id'])
def patch(k,r,c,boxes):
 assert c['mode']=='l' and c['mae']<6 and all(c['regions'][key][1]>.90 for key in ['眼','口']),c
 path=root/c['path']
 donor=image(path)
 assert list(donor.shape)==[1440,2560,4]
 raw=image(npfile(r),r['原始RGBA摘要'])
 scale,tx,ty=c['tr'];dx,dy=c['shift'];sx=scale*2;ux=2*(tx+dx*scale);uy=2*(ty+dy*scale)
 x=math.floor(min(b[0]for _,b in boxes));y=math.floor(min(b[1]for _,b in boxes))
 x2=math.ceil(max(b[0]+b[2]for _,b in boxes));y2=math.ceil(max(b[1]+b[3]for _,b in boxes))
 for extra in [9,8,7,6,5,4]:
  l,t,u,v=x-extra,y-extra,x2+extra,y2+extra
  a0,b0,a1,b1=l*sx+ux,t*sx+uy,u*sx+ux,v*sx+uy
  if a0>=0 and b0>=0 and a1<=2560 and b1<=1440:break
 else:raise RuntimeError(k)
 rect=[round(zz,5)for zz in(a0,b0,a1-a0,b1-b0)]
 assert 0<=rect[0]<2560-rect[2] and 0<=rect[1]<1440-rect[3],rect
 # The complete authored eye/mouth windows remain on a single transform.
 parts.append(dict(asset_key=k,native_size=[1280,720],parts=[dict(sha256=c['sha'],path=c['path'],size=[2560,1440],src=rect,dst=[l,t,u-l,v-t],keep_alpha=True,feather=max(2,min(extra-1,5)))],note='NP 同姿近景五官 '+c['name']))
 evidence[k]=dict(full=False,margin=extra,dst=[l,t,u-l,v-t],candidate=c)
native={r['原始资源键']:r for r in s if r['来源']=='NP'}
for k,val in d.items():
 if val['exact']:
  c=val['exact'][0]
  if not c['active']:full(k,c)
 else:
  r=native[k];patch(k,r,next(c for c in val['family']if c['mode']=='l'),faceboxes(r))
for n,q in enumerate(sources['NP']['views']):
 k=q[1]
 if k in d or q[7][0]==2560:continue
 t=orig['NP',k];name=t['name'];matches=byrgba[t['rgba_sha256']]
 if matches:
  h=matches[0]
  assert h['source']=='NP' and h['size']==[2560,1440] and h['asset_key']==k
  assert image(certified(h),t['rgba_sha256']).shape==(720,1280,4)
  full(k,dict(sha=h['sha256'],file=rel(oldfile(h)),id=h['id'],name=h['selected_name']))
 else:
  # Two face-only sites have no runtime body profile. Use a same-family S
  # reference solely as a measurement window; actual pixels must independently match.
  near=next(row for key,row in native.items() if d[key]['name'].startswith(name[:-3]) and d[key]['name'].endswith('s') and d[key]['family'])
  boxes=faceboxes(near)
  r=dict(near,原始资源键=k,原始RGBA摘要=t['rgba_sha256'])
  raw=image(npfile(r),t['rgba_sha256'])
  h=hist['np_'+name[:-1]+'l']
  assert h['actor']==near['人物']
  tr=next(c['tr'] for c in d[near['原始资源键']]['family'] if c['mode']=='l')
  sc,tx,ty=tr;target=image(certified(h),orig['NP',h['asset_key']]['rgba_sha256'])
  m=measure(points(near,raw),lambda x,y:sample(target,sc*x+tx,sc*y+ty))
  patch(k,r,dict(mode='l',sha=h['sha256'],name=h['selected_name'],path=rel(oldfile(h)),id=h['id'],tr=tr,**m),boxes)
assert len(parts)==94
print('NP',len(parts),Counter(w.get('margin')for w in evidence.values()))
for path,x in [(tmp/'np.json',parts),(tmp/'np-proof.json',evidence)]:path.write_text(compact(x),encoding='utf8')
