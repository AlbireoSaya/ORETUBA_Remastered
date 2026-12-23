"""Rebuild just the six reviewed display scripts. No asset processing or launch."""
from pathlib import Path
import csv,hashlib,sys,json,collections
a=Path(__file__).resolve().parent
Y=a.parents[1]
root=Y.parents[4]
f=root/'成品/我们没有翅膀 重制版/formal_data'
z=root/'临时/Wingless-PortraitReuse-20261220/runtime'
iv=z.parent/'inventory'
def j(p):return json.loads(p.read_bytes())
def compact(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'))
def sha(data):return hashlib.sha256(data).hexdigest()
def rows(name):return list(csv.DictReader((Y/'stage210-20261220/portraits'/(name+'.tsv')).read_text(encoding='utf-8-sig').splitlines(),delimiter='\t'))
def emit(name,data): 
 p=out/name
 p.parent.mkdir(parents=True,exist_ok=True)
 if p.exists(): assert p.read_bytes()==data,p
 else:p.write_bytes(data)
def jsonout(name,x): emit(name,(json.dumps(x,ensure_ascii=False,indent=2)+'\n').encode())
sys.path.insert(0,str(Y/'ui-r40/release'))
from pck40 import parse
pk=f.parent/'Wingless.pck'
stock='ab4caa62f2e08166f6b57152d7abea72d6a90f2615fbc41f129547adf6c2b8a9'
if not pk.is_file() or sha(pk.read_bytes())!=stock:pk=root/'临时/Wingless-Jump211-20261220/release/jump02/Wingless.pck'
raw=pk.read_bytes()
assert sha(raw)==stock
base=parse(raw)
lib=f/'image-library'
libhash=sha((lib/'index.json').read_bytes())
index=j(lib/'index.json')
objects={x['sha256']:x for x in index['objects']}
out=a/'r01' if '--freeze' in sys.argv else z/'candidate02'
keys={
 'yuu02': ('4e2621ec',[999,755,1642,1267],'4e3471bd'),
 'yuu02m': ('f1ca9752',[878,795,1539,1300],'48b51fc5'),
 'asu04': ('c5641745',[144,79,282,184],None),
 'asu03g': ('863b7b6b',[145,79,282,188],None),
 'asu08a': ('b08e8f75',[170,81,292,184],None),
 'kaz01h': ('0b107c6b',[123,81,231,201],None),
 'mas01c': ('0a68ab4d',[141,112,286,213],None),
 'eri01b': ('2f50ee27',[198,107,327,216],None),
 'hiy03f': ('4217e23d',[303,209,340,285],None),
}
allowed={'OT':'asu04 asu03g asu08a kaz01h mas01c yuu02 yuu02m'.split(),'OTA':'asu04 asu03g kaz01h'.split(),'Prelude':'yuu02 yuu02m eri01b hiy03f'.split()}
prefix={'OT':'OT:CHR.LPK/','OTA':'ota:chr.lpk:','Prelude':'Prelude:CHR.LPK/'}
donors=j(iv/'donors.json')
calls={};views={};byasset={}; proof=[]
def digest(stub):
 found=[k for k in objects if k.startswith(stub)]
 assert len(found)==1,stub
 return found[0]
def verify(d):
 row=objects[d];p=lib/row['path']
 assert p.stat().st_size==row['bytes'] and sha(p.read_bytes())==d
 return row['raster_size']
def pinned(parent,rec):
 raw=(parent/rec['file']).read_bytes(); assert sha(raw)==rec['sha256'];return json.loads(raw)
pre=f/'prelude-image-admission'
ad={q['scene']:q for q in j(pre/'index.json')['scenes']}
scenes={(x['source'],x['scene']):x for x in index['scenes']}
def pick(s,sc,site,uid,role,key):
 if s=='Prelude':
  raw=pinned(pre,ad[sc])['calls'][str(site['pc'])]['rows']
  r,=[x for x in raw if x['request']==dict(source=s,scene=sc,site=site,use_id=uid,role=role,asset_key=key)]
  assert r['operation']=='file' and r['stage_method'] in ('actor_prepare','actor_pose_cross')
  return r['parts']['main']['sha256'],r['geometry']
 raw=pinned(lib,scenes[s,sc])['selections']
 r,=[x for x in raw if x['request']==dict(source=s,scene=sc,site=site,use_id=uid,role=role,asset_key=key)]
 assert r['rendition']['operation']=='file' and r['selection_grade']=='selected_original' and len(r['rendition']['parts'])==1
 return r['rendition']['parts'][0]['sha256'],None
six=rows('六源明细')
for s,names in allowed.items():
 m=json.loads(base['motion/identity/source-'+s+'.json'])
 for family in names:
  k=prefix[s]+family+'.elg';main,box,patch=keys[family]
  rds=[r for r in six if r['原始资源键']==k]
  assert rds
  permitted={int(r['视图序号']) for r in rds}
  main=digest(main)
  hd=verify(main)
  donor=next(x for x in donors[k]['variants'] if x['file']==main and x['direct'])
  assert donor['alpha']==0 and donor['view']==[0,0]+hd and donor['size']==hd
  inputs={json.loads(r['初始物件摘要'])[0] for r in rds}
  assert len(inputs)==1
  original=next(iter(inputs))
  size=verify(original);origin=m['views'][min(permitted)][5]
  assert hd[0]*size[1]==hd[1]*size[0] and hd[0]>size[0]
  spec=dict(main=main,box=box,size=size,origin=origin,hd=hd)
  if patch:
   spec['patch']=digest(patch)
   assert verify(spec['patch'])==[box[2]-box[0],box[3]-box[1]]
  else:
   assert donor['rim_min']==255
   l,t,r,b=donor['rect'];x,y,u,v=box
   assert 0<=x<=l-3 and 0<=y<=t-3 and r+3<=u<=size[0] and b+3<=v<=size[1]
  assert views.setdefault(original,spec)==spec
  byasset[k]=original; expected=sum(int(r['请求数']) for r in rds); count=0
  for sc,entries in m['scenes'].items():
   for site,uid,role,num in entries:
    if num not in permitted:continue
    row=m['views'][num]
    assert row[1]==k and row[2]==size==row[4] and row[5]==origin and row[6]=='direct' and row[7]==size
    obj,geo=pick(s,sc,site,uid,role,k)
    assert obj==original and (not geo or (geo['native_size']==size and geo['native_origin']==origin))
    req=[s,sc,['CODE',site['pc']] if s=='Prelude' else site,uid,k,role]
    sig=compact(req);assert sig not in calls
    calls[sig]=original
    proof.append(dict(req=req,view=num,original=original,donor=donor['ref'],action=row[0]))
    count+=1
  assert count==expected,(s,k,count,expected)
print('proof',len(proof),'keys',len(byasset),'contents',len(views),collections.Counter(x['req'][0] for x in proof))
edits={}
def edit(name,old,new,n=1):
 path=name+'.gd'
 if '/' not in name:path='formal/'+path
 code=edits.get(path,base[path].decode())
 assert code.count(old)==n,(name,old,code.count(old))
 edits[path]=code.replace(old,new)
def literal(d):return '{\n'+''.join('\t%s:%s,\n'%(compact(k),compact(v)) for k,v in sorted(d.items()))+'}'
def inc(file):return (a/file).read_text(encoding='utf8').strip()
mapped=inc('mapped.gdinc').replace('@KEYS@',compact(sorted(byasset)))
catalog=inc('catalog.gdinc').replace('@LIB@',libhash).replace('@CALLS@',literal(calls)).replace('@VIEWS@',literal(views))
M='pc_native_portrait_texture';C='presentation_catalog';S='presentation_stage';O='ot_approx_transition_adapter';A='ota_original_stage';D='motion/actors/drawing'
edit(M,'var _original_texture: Texture2D',mapped+'\n\n\nvar _original_texture: Texture2D')
edit(M,'"sample": Rect2(Vector2.ZERO, patch.texture.get_size())','"sample": patch.get("source", Rect2(Vector2.ZERO, patch.texture.get_size()))')
edit(C,'func prelude_pc_portrait(',catalog+'\n\n\nfunc prelude_pc_portrait(')
edit(C,'\treturn _pc_portraits.ordinary_texture(self, receipt, request, original_sha, origin, size, original_loader)',
'''	if receipt.is_empty() and _SHARED_VIEWS.has(original_sha) and _SHARED_SCENES.has(PcNative._key(request)):
		return _shared_portrait(request,original_sha,geometry,original_loader.call())
	return _pc_portraits.ordinary_texture(self, receipt, request, original_sha, origin, size, original_loader)''')
edit(C,'var canvas_tone: bool = five and picture_context.get("pc_five_canvas_filter") == true and FivePcEffects.canvas_word(asset) > 0',
'''var canvas_tone: bool = picture_context.get("pc_five_canvas_filter") == true and (
					(five and FivePcEffects.canvas_word(asset) > 0) or
					(MiyNative.may_use(request, parts[0].sha256) and PcNative.MappedTexture.view_word(asset) > 0))''')
edit(C,'\tvar files: Dictionary = asset.get("files", {})\n\tvar operation: String = asset.get("operation", "file")\n\tvar uri: String = files.get("main", files.get("base", files.get("master", "")))',
'''	var files: Dictionary = asset.get("files", {})
	var operation: String = asset.get("operation", "file")
	var uri: String = files.get("main", files.get("base", files.get("master", "")))
	if result != null and operation == "file" and files.size() == 1 and files.has("main") \\
			and request.get("asset_key") in PcNative.MappedTexture._DISPLAY_KEYS \\
			and not asset.has(PcNative.MARKER) and picture_context.get("pc_original_pixels") != true \\
			and (not asset.has("ot_portrait_effect_word") or (picture_context.get("pc_five_canvas_filter") == true \\
				and PcNative.MappedTexture.view_word(asset)>0)):
		var wanted := uri.get_file().get_basename()
		var selected_view: Dictionary = _pictures.selection_record(request).get("rendition",{})
		var primary: Array = selected_view.get("parts",[])
		if selected_view.get("operation") == "file" and primary.size() == 1 and primary[0].get("sha256") == wanted:
			var mapped := _shared_portrait(request,wanted,geometry,result)
			if mapped is PcNative.MappedTexture:
				return mapped''')
edit(S,'const FivePcEffects := preload("res://formal/five_pc_effects.gd")','const MappedPortrait := preload("res://formal/pc_native_portrait_texture.gd")')
edit(S,'var color_word := FivePcEffects.canvas_word(asset)\n\tvar texture:','var color_word := MappedPortrait.view_word(asset)\n\tvar texture:')
edit(S,'var color_word := FivePcEffects.canvas_word(asset)','var color_word := MappedPortrait.view_word(asset) if node.texture is MappedPortrait else 0')
edit(O,'func _asset_texture(asset:Dictionary,catalog)->Texture2D:','func _asset_texture(asset:Dictionary,catalog,canvas_view:=false)->Texture2D:')
edit(O,'\t\tt=catalog.texture(asset, {"pc_original_pixels":true}) if asset.has("ot_portrait_effect_word") else catalog.texture(asset)',
'''		if canvas_view and MappedPortrait.view_word(asset)>0:
			return catalog.texture(asset,{"pc_five_canvas_filter":true})
		t=catalog.texture(asset, {"pc_original_pixels":true}) if asset.has("ot_portrait_effect_word") else catalog.texture(asset)''')
edit(O,'asset.has("scoped_pc_portrait") and _asset_texture(asset,catalog) is MappedPortrait','MappedPortrait.wants_view(asset) and _asset_texture(asset,catalog,true) is MappedPortrait')
edit(O,'var texture:=_asset_texture(entry.asset,catalog)','var texture:=_asset_texture(entry.asset,catalog,i>0)')
edit(O,'func _pose_page(page: Dictionary, node: TextureRect, item: Dictionary) -> void:',
'''func _page_tone(node: TextureRect, item: Dictionary) -> void:
	var word := MappedPortrait.view_word(item.asset) if item.texture is MappedPortrait else 0
	if word > 0:
		stage._update_sprite_clip(node,Vector2(CANVAS),false,word)
	elif node.material is ShaderMaterial and node.material.shader == stage._canvas_clip_shader:
		node.material = null


func _pose_page(page: Dictionary, node: TextureRect, item: Dictionary) -> void:''')
edit(O,'\tnode.texture = item.texture\n','\tnode.texture = item.texture\n\t_page_tone(node,item)\n')
edit(O,'\t\tnode.texture = entry.texture\n','\t\tnode.texture = entry.texture\n\t\t_page_tone(node,entry)\n')
edit(O,'\t\tnode.texture=entry.texture\n','\t\tnode.texture=entry.texture\n\t\tif entry.has("slot"):_page_tone(node,entry)\n')
edit(A,'\tvar raster := node.texture.get_size()\n\treturn raster.x > node.size.x','''	var raster := node.texture.get_size()
	if node.texture is PcMapped:
		raster = raster.max(node.texture.shared_extent)
	return raster.x > node.size.x''')
edit(A,'\t\t\tand OtaBan.matches(request, physical_key.get_file().get_basename())',
     '\t\t\tand (OtaBan.matches(request, physical_key.get_file().get_basename()) or image.shared_extent.x>0.0)')
edit(D,'const Body := preload("res://motion/actors/body.gd")','const Body := preload("res://motion/actors/body.gd")\nconst NativeView := preload("res://formal/pc_native_portrait_texture.gd")')
edit(D,'\telif source.get_script() == null:\n\t\tbase = source',
'''	elif source.get_script() == null:
		base = source
	elif source is NativeView and source.shared_extent.x>0.0 and source._pieces.size()==1:
		# A complete, already-composed 6x view shares the original normalized UV.
		base = source._pieces[0].sampler''')
edit(D,'\t\tif not target.is_finite()',
'''		if source is NativeView and source.shared_extent.x>0.0:
			var physical: Vector2 = source.shared_extent
			target = target.max((physical*minf(1.0,2048.0/maxf(physical.x,physical.y))).ceil())
		if not target.is_finite()''')
summary={}
for path,code in edits.items():
 data=code.encode()
 emit('project/'+path,data);summary[path]={'prior':sha(base[path]),'result':sha(data)}
jsonout('proof.json',{'views':views,'calls':proof})
jsonout('r01.json',dict(version='r01',story=stock,library=libhash,scripts=summary,keys=byasset,count=len(proof)))
print(sha((out/'r01.json').read_bytes()))
