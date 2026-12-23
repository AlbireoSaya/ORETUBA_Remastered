"""Compile exact-display allow list against the installed portrait01 and verified fit plans."""
from pathlib import Path
import sys,struct
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]/'all-cast'))
from source import *
tmp=z.parent/'runtime2'
out=here if sys.argv[1]=='r02' else tmp/sys.argv[1]
out.mkdir(parents=True,exist_ok=True)
inputs={'pc-fit/pc.json':'955d5ff46baef9231d24ac4e26ac9af2110993a98abc3508b395e5671c3d79f5','pc-fit/pc-extra.json':'12ecf5918160e80190b8a244aa33a65f681a4ccf85b4f82a1fd5c6d218878bf0','otv-fit/otv-r01.json':'62f365bf5b9c26d8237e96d7d320d7ecf5305c2f185a6b480d5c0af1295102b4'}
inputs['otv-fit/otv-atlas-r01.json']='30d82257117be92bc7516f538d906dee3b718a42de999df025d34a103c3217cf'
inputs['pc-fit/smoothing-r02.json']='cffc60db0146eab38f76362b399eed4aa3dc385db0de968602fe15f931dab59f'
plans={};origin={};infiles={}
for name,h in list(inputs.items())+[('np-finish.json',None)]:
 path=(a.parent/name) if h else tmp/name
 if h:assert sha(path)==h,name
 infiles[name]=sha(path)
 for plan in j(path):
  k=plan['asset_key']
  if name=='pc-fit/smoothing-r02.json':
   assert k in plans and plans[k]['native_size']==plan['native_size']
   plans[k]=plan
   continue
  assert k not in plans
  plans[k]=plan;origin[k]=name
extra={};reuse=set();sites={};tally=Counter();bill=[];checks={}
motion=json.loads(base['motion/resources/index.json'])['images']
def verified(o):
 digest=o['sha256'];path=root/o.pop('path');wh=o['size']
 if digest not in checks:
  data=path.read_bytes()
  assert hashlib.sha256(data).hexdigest()==digest and data[:8]==b'\x89PNG\r\n\x1a\n' and list(struct.unpack('>II',data[16:24]))==wh
  checks[digest]=wh
 assert checks[digest]==wh
 if libfile(digest).is_file():
  if digest not in reuse:assert sha(libfile(digest))==digest
  reuse.add(digest)
 else:
  assert digest not in motion,digest
  extra[digest]=dict(sha256=digest,path=rel(path),size=wh,target='portrait-reuse/'+digest+'.png')
  o['packed']=True
def whchk(rect,bounds):
 x,y,w,h=rect;W,H=bounds;assert 0<=x<x+w<=W+1e-4 and 0<=y<y+h<=H+1e-4,(rect,bounds)
notes={}
for k,plan in plans.items():
 notes[k]=plan.pop('note','')
 assert plan.pop('asset_key')==k and 1<=len(plan['parts'])<=5
 for part in plan['parts']:
  whchk(part['dst'],plan['native_size']);whchk(part['src'],part['size']);verified(part)
  assert 0<=part['feather']<=48
  if 'bands'in part:assert len(part['bands'])==4 and min(part['bands'])>0
  for rect in part.get('protect',[]):whchk(rect,plan['native_size'])
  if 'patch'in part:
   patch=part['patch'];verified(patch)
   x,y,u,v=part['patch_rect'];assert patch['size']==[u-x,v-y] and not part.get('packed') and not patch.get('packed')
   whchk([x,y,u-x,v-y],part['size'])
for src,meta in sources.items():
 for scene,acts in meta['scenes'].items():
  for site,uid,role,n in acts:
   q=meta['views'][n];k=q[1]
   if k not in plans:continue
   assert q[4]==plans[k]['native_size'],(k,q[4],plans[k]['native_size'])
   target=q[2]
   if src=='NP' and role=='synchronized_face_crop':
    target=[1280,720]if q[2]==[400,380] else q[7]
    assert target!=[2560,1440]
   code=site['pc']if src=='Prelude'else uid
   key='|'.join([src,scene,k,role,str(code)])
   assert key not in sites,key
   sites[key]=[site,*target]
   tally[k]+=1
   bill.append(dict(来源=src,场景=scene,原图键=k,动作图号=q[0],用途=role,请求或PC=code,原配方=q[6],原输出=compact(target),新供体=compact([p['sha256']for p in plans[k]['parts']]),分表=origin[k],内容=notes[k]))
registered={uid for events in sources['NP']['scenes'].values()for site,uid,role,n in events}
face_extra=[]
for entry in files:
 if entry['source']!='NP':continue
 assert sha(lib/entry['file'])==entry['sha256']
 for t in j(lib/entry['file'])['selections']:
  q=t['request'];uid=q['use_id'];k=q['asset_key']
  if uid in registered or q['role']!='synchronized_face_crop' or k not in plans:continue
  gate=t['gate_policy'];assert gate['expected_active_key']==k and gate['expected_rgba']==orig['NP',k]['rgba_sha256']
  sc=t['source_crop'];held=t['status']=='held_np_original_expression_sidecar'
  assert sc['source_rect_raster_exact']==([480,0,400,380]if held else [726.0,0,605.0,574.75])
  if held:assert str(uid) in np['rows']
  else:assert t['status']=='admitted_rendition' and sc['raster_size']==[1936,1089]
  call='|'.join(['NP',q['scene'],k,q['role'],str(uid)])
  assert call not in sites
  sites[call]=[q['site'],*([1280,720]if held else [1936,1089])]
  face_extra.append(dict(来源='NP',场景=q['scene'],原图键=k,请求=uid,窗口=compact(sc['source_rect_raster_exact']),原门槛=gate['kind'],原始像素=gate['expected_rgba']))
assert len(face_extra)==36
assert set(tally)==set(plans)
print(len(sites),len(plans),len(reuse),'assets',len(extra),sum((root/e['path']).stat().st_size for e in extra.values()))
print(Counter(x['分表']for x in bill),Counter(x['用途']for x in bill))
scripts={}
def read(file):return base[file].decode()
def revise(file,s):
 assert scripts.get(file) is None
 path=out/'project'/file;path.parent.mkdir(parents=True,exist_ok=True)
 put(path,s.encode())
 scripts[file]={'prior':hashlib.sha256(base[file]).hexdigest() if file in base else None,'result':sha(path)}
 assert scripts[file]['prior']!=scripts[file]['result']
def once(t,old,new,count=1):
 assert t.count(old)==count,(old,t.count(old))
 return t.replace(old,new)
def start(file):
 return once(read(file),'extends RefCounted\n','extends RefCounted\nconst Reuse := preload("res://formal/portrait_reuse.gd")\n')
body=(here/'portrait_reuse.gdinc').read_text(encoding='utf8')
revise('formal/portrait_reuse.gd',body.replace('@LIBRARY@',p1['library']).replace('@SPECS@',compact(plans)).replace('@SITES@',compact(sites)))
file='formal/np_r10_media_access.gd'
t=start(file)
t=once(t,'\t\t\t\treturn selected\n','\t\t\t\treturn Reuse.display(_catalog._pictures,_picture_request(row),selected)\n')
t=once(t,'\tvar atlas := AtlasTexture.new()', '''\tif use_highres:
\t\tvar shown := Reuse.display(_catalog._pictures,_picture_request(row),sheet)
\t\tif shown != sheet:
\t\t\tvar region_view := preload("res://formal/np_original_expression_region.gd").new(shown,region)
\t\t\tregion_view.set_meta("_reuse_key",row.asset_key)
\t\t\treturn region_view
\tvar atlas := AtlasTexture.new()''')
revise(file,t)
file='formal/np_original_expression.gd'
t=once(start(file),'var _rows := {}','var reuse_store: Variant\nvar _rows := {}')
t=once(t,'\t\treturn _sheets[key]\n','\t\treturn Reuse.display(reuse_store,request.request.merged({"source":"NP"}),_sheets[key])\n')
t=once(t,'\t_sheets[key] = sheet\n\treturn sheet','\t_sheets[key] = sheet\n\treturn Reuse.display(reuse_store,request.request.merged({"source":"NP"}),sheet)')
revise(file,t)
file='formal/unified_picture_store.gd'
t=once(start(file),'func texture_for(selection_row: Dictionary) -> Texture2D:', '''func texture_for(selection_row: Dictionary) -> Texture2D:
\tvar prior := _texture_for(selection_row)
\tvar request: Dictionary = selection_row.get("request",{})
\tif request.get("source") == "OTV":
\t\treturn Reuse.display(self,request,prior)
\treturn prior


func _texture_for(selection_row: Dictionary) -> Texture2D:''')
revise(file,t)
file='formal/presentation_catalog.gd'
t=once(start(file),'\tnp_original_expression.configure(', '\tnp_original_expression.reuse_store = _pictures\n\tnp_original_expression.configure(')
t=once(t,'\t\treturn _shared_portrait(request,original_sha,geometry,original_loader.call())\n\treturn _pc_portraits.ordinary_texture(self, receipt, request, original_sha, origin, size, original_loader)', '''\t\treturn Reuse.display(_pictures,request,_shared_portrait(request,original_sha,geometry,original_loader.call()))
\tvar standard := _pc_portraits.ordinary_texture(self, receipt, request, original_sha, origin, size, original_loader)
\tif standard == null and receipt.is_empty() and not Reuse.ticket(request).is_empty():
\t\tvar current: Texture2D = original_loader.call()
\t\tvar shown := Reuse.display(_pictures,request,current)
\t\treturn shown if shown != current else null
\treturn Reuse.display(_pictures,request,standard)''')
t=once(t,'\t\t\t\t\t\t\treturn standard\n','\t\t\t\t\t\t\treturn Reuse.display(_pictures,request,standard)\n')
t=once(t,'\t\t\tif mapped is PcNative.MappedTexture:\n\t\t\t\treturn mapped','\t\t\tmapped = Reuse.display(_pictures,request,mapped)\n\t\t\tif mapped is PcNative.MappedTexture:\n\t\t\t\treturn mapped')
revise(file,t)
file='formal/pc_native_portrait_texture.gd'
t=read(file);display=re.search(r'const _DISPLAY_KEYS := (\[.*\])',t).group(1)
keys=sorted(set(json.loads(display))|{k for k in plans if origin[k]=='pc-fit/pc.json'})
revise(file,once(t,display,compact(keys)))
file='motion/actors/drawing.gd'
t=once(read(file),'and source._pieces.size()==1:', '''and source._pieces.size()==1 \\
\t\t\tand source._pieces[0].sample == Rect2(Vector2.ZERO,source._pieces[0].sampler.get_size()) \\
\t\t\tand source._pieces[0].logical == Rect2(Vector2.ZERO,source.get_size()):''')
t=once(t,'\t\tif not target.is_finite()', '''\t\tif source.has_meta("_reuse_key") and not source is NativeView:
\t\t\ttarget = target.max(Vector2(800,760))
\t\tif not target.is_finite()''')
revise(file,t)
emit(out/'应用明细.tsv',bill)
emit(out/'额外脸部调用.tsv',face_extra)
put(out/'np-finish.json',(tmp/'np-finish.json').read_bytes())
put(out/'np-evidence.json',(tmp/'np-evidence.json').read_bytes())
jsonout(out/'assets.json',list(extra.values()))
jsonout(out/'r02.json',dict(version='r02',story=sha(pk),library=p1['library'],scripts=scripts,assets=sha(out/'assets.json'),inputs=infiles,applied=sha(out/'应用明细.tsv'),face_extra=sha(out/'额外脸部调用.tsv'),np_evidence=sha(out/'np-evidence.json'),keys=tally))
print(out,sha(out/'r02.json'))
