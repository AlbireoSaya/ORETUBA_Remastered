"""Exact edits to the final static-ten release. The baseline is never written."""
from paths import *
import re
from textwrap import dedent,indent
from compression import zstd
FAST='const FastArt := preload("res://fast/art.gd")\n'
DATA='const FastData := preload("res://fast/data.gd")\n'
HASH='const FastIntegrity := preload("res://fast/integrity.gd")\n'

def read(name):
    return (HERE/name).read_text(encoding='utf-8').rstrip()+'\n'

def edit(s,old,new,n=1):
    assert s.count(old)==n,(old,s.count(old),n)
    return s.replace(old,new)

def block(s,start,end,replacement):
    assert s.count(start)==1 and s.count(end)==1
    left=s.index(start)
    right=s.index(end,left)
    return s[:left]+replacement.rstrip()+'\n\n\n'+s[right:]

def add(s,declaration):
    # Insert after 'extends' without changing the base or any class_name.
    pos=re.search(r'(?m)^extends .*\n',s).end()
    return s[:pos]+declaration+s[pos:]

def aliases(text, image=True, exists=True, sha=True):
    new=text
    if exists:new=new.replace('FileAccess.file_exists(', 'FastArt.exists(')
    if sha:new=new.replace('FileAccess.get_sha256(', 'FastArt.source_sha(')
    if image:new=new.replace('Image.load_from_file(', 'FastArt.decode(')
    assert new!=text
    return add(new,FAST)

def runtime_files(src):
    changed={}
    def source(k):
        return src[k].decode('utf8')
    def put(k,s):
        assert k not in changed and s.encode('utf8')!=src.get(k)
        changed[k]=s.encode('utf8')
    for f in ['art','data','mask','integrity']:
        name='fast/'+f+'.gd'
        put(name,read(name))
    # Convert verified, losslessly decoded dictionaries. Every read gets
    # independent mutable data even when the same cursor is restored twice.
    for k in ('formal/vendor/execution_store.gd','execution_store.gd'):
        t=add(source(k),DATA)
        t=block(t,'func _read_object(','func _fail(message:', '''func _read_object(path: String, expected_sha: String = "") -> Dictionary:
	var data: Variant = FastData.document(path, expected_sha)
	if data == null:
		if not expected_sha.is_empty():
			return _fail_object("Execution scene digest mismatch: %s" % path)
		return _fail_object("Cannot open execution JSON: %s" % path)
	if not data is Dictionary:
		return _fail_object("Execution JSON must be an object: %s" % path)
	return data''')
        if k.startswith('formal'):
            t=block(t,'func step_at(','func next_reference(',read('steps.gdpart'))
            # Leave every branch, target check, choice and host resolver intact.
            t=edit(t,'''	for index in range(steps.size()):
		var step: Dictionary = steps[index]
		if step["id"] != step_id:
			continue
		match step["kind"]:''','''	var index := _position(steps, step_id)
	if index >= 0:
		var step: Dictionary = steps[index]
		match step["kind"]:''')
            t=edit(t,'\t_scene_files = entries','\t_indexed_steps = []\n\t_step_positions = {}\n\t_indexed_count = -1\n\t_scene_files = entries')
        put(k,t)
    k='prelude_full_flow_shell.gd'
    t=add(source(k),DATA)
    t=edit(t,'FileAccess.get_sha256(base.path_join(f))','FastData.document_sha(base.path_join(f))')
    t=edit(t,'FileAccess.get_sha256(path) == sha','FastData.document_sha(path) == sha')
    put(k,t)
    k='formal/manuscript.gd'
    t=add(source(k),DATA)
    t=block(t,'\tvar handle := FileAccess.open(_root().path_join(file), FileAccess.READ)',
        '\tif not value is Dictionary or value.get("schema") != schema:',
        '''	var value: Variant = FastData.document(_root().path_join(file),digest)
	if value == null:
		return _failure("重译剧本校验不符 " + file)''')
    put(k,t)
    k='formal/presentation_catalog.gd'
    t=add(source(k),DATA+FAST)
    t=edit(t,'\tvar entries: Variant = _read_json(root.path_join(_scene_files[key]))','\tvar entries: Variant = FastData.document(root.path_join(_scene_files[key]))')
    t=edit(t,'''	var bytes := FileAccess.get_file_as_bytes(path)
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(bytes)
	var digest := hash.finish().hex_encode()
	var data: Variant = JSON.parse_string(bytes.get_string_from_utf8()) if digest in [AUDIO_ALIAS_SHA, AUDIO_ALIAS_LEGACY_SHA] else null''','''	var payload := FastData.checked(path)
	var digest: String = payload.get("sha","")
	var data: Variant = payload.get("value") if digest in [AUDIO_ALIAS_SHA, AUDIO_ALIAS_LEGACY_SHA] else null''')
    t=edit(t,'\t\t"wav": return AudioStreamWAV.load_from_file(local)','''		"wav":
			if not FastData.wave_info(local).is_empty():
				return FastData.wave(local)
			if FileAccess.file_exists(local):
				return AudioStreamWAV.load_from_file(local)
			return FastData.voice(local)''')
    t=edit(t,'\tfor uri: String in MediaAddress.legacy_local_alternates(path):','''	var encoded := FastData.voice_name(requested)
	if not encoded.is_empty() and FileAccess.file_exists(encoded):
		# The original URI stays in the timeline, save, voice log and lip-sync map.
		return requested
	if not FastData.wave_info(requested).is_empty() and FileAccess.file_exists(requested+".zst"):
		return requested
	for uri: String in MediaAddress.legacy_local_alternates(path):''')
    for name in ('physical','local','candidate_path'):
        t=t.replace('FileAccess.file_exists('+name+')','FastArt.exists('+name+')')
        t=t.replace('FileAccess.get_sha256('+name+')','FastArt.source_sha('+name+')')
    put(k,t)
    k='formal/otv_pcm_preflight.gd'
    t=add(source(k),DATA)
    t=block(t,'\tvar file := FileAccess.open(path,','\tif header.size() != 44', '''	var record := FastData.wave_info(path)
	var length: int
	var header: PackedByteArray
	var identity: String
	if not record.is_empty():
		identity = path.get_file().get_basename()
		length = int(record[0])
		if length != int(pin.get("bytes",-1)) or identity != pin.get("sha256"):
			return false
		header = FastData.wave_header(path,record)
	else:
		var file := FileAccess.open(path, FileAccess.READ) if not path.is_empty() else null
		if file == null:
			return false
		length = file.get_length()
		if length != int(pin.get("bytes", -1)) or length < 44:
			return false
		header = file.get_buffer(44)
		file.close()
		identity = FileAccess.get_sha256(path)''')
    t=edit(t,'and FileAccess.get_sha256(path) == pin.get("sha256")','and identity == pin.get("sha256")')
    put(k,t)
    for lane in ('audio','se'):
        k='formal/presentation_'+lane+'_otv.gd'
        t=add(source(k),DATA)
        start=t.index(' if path.is_empty() or not FileAccess.file_exists(path)')
        end=t.index(' var stream:AudioStream=host._catalog.audio(t.',start)
        old=t[start:end]
        t=edit(t,old,''' var record:=FastData.wave_info(path)
 if not record.is_empty():
  if int(record[0])!=int(t.get("bytes",-1)) or path.get_file().get_basename()!=t.get("sha256"):return null
 else:
'''+indent(old,' '))
        put(k,t)
    k='formal/unified_picture_store.gd'
    t=add(source(k),DATA+FAST)
    t=edit(t,'var document: Variant = JSON.parse_string(FileAccess.get_file_as_string(index))',
        'var packet := FastData.checked(index)\n\tvar document: Variant = packet.get("value")')
    t=edit(t,'_index_sha = FileAccess.get_sha256(index)','_index_sha = packet.sha')
    t=edit(t,'''	var raw := FileAccess.get_file_as_bytes(path)
	var hash := HashingContext.new()
	hash.start(HashingContext.HASH_SHA256)
	hash.update(raw)
	if raw.is_empty() or hash.finish().hex_encode() != pin["sha256"]:
		return {}
	var doc: Variant = JSON.parse_string(raw.get_string_from_utf8())''',
        '''	var doc: Variant = FastData.document(path,pin["sha256"])''')
    t=edit(t,'\t_loaded_scenes[key] = calls','\t_index_calls(key, calls)\n\t_loaded_scenes[key] = calls')
    t=edit(t,'\t\t_loaded_scenes.erase(_scene_order.pop_front())','''		var evicted := _scene_order.pop_front()
		_loaded_scenes.erase(evicted)
		_asset_sites.erase(evicted)
		_ordered_calls.erase(evicted)'''.replace('var evicted :=','var evicted: String ='))
    t=edit(t,'''	for row: Dictionary in _scene_rows(source, scene).values():
		var request: Dictionary = row["request"]
		if request["asset_key"] == asset_key and _site_key(request["site"]) == coordinate:
			matches.append(request.duplicate(true))''','''	if _scene_rows(source, scene).is_empty():
		return matches
	var lookup: Dictionary = _asset_sites.get(_scene_key(source, scene), {})
	for request: Dictionary in lookup.get(asset_key, {}).get(coordinate, []):
		matches.append(request.duplicate(true))''')
    t=edit(t,'\tvar prior := _texture_for(selection_row)','''	var prior := _texture_for(selection_row)
	if prior != null:
		_look_ahead(selection_row.get("request", {}))''')
    t=edit(t,'\tif path.is_empty() or not FileAccess.file_exists(path):','''	if path.is_empty() or not FastArt.exists(path):
		return {}
	var encoded := FastArt.info(path)
	if not encoded.is_empty():
		if sha != path.get_file().get_basename() or (byte_count != null and (not _integral(byte_count) or int(byte_count) != int(encoded[0]))):
			return {}
		if raster != null and (not _dimensions(raster) or int(raster[0]) != int(encoded[1]) or int(raster[1]) != int(encoded[2])):
			return {}
		if not _verified_files.has(path):
			if not FastArt.verified(path, encoded):
				return {}
			_verified_files[path] = {"sha256": sha, "bytes": int(encoded[0])}
		return {"path":path, "identity":"sha256:" + sha, "sha256":sha, "bytes":int(encoded[0]), "raster_size":raster}
	if not FileAccess.file_exists(path):''')
    t=edit(t,'FileAccess.get_sha256(path) != located.sha256','FastArt.source_sha(path) != located.sha256')
    t=edit(t,'FileAccess.get_sha256(job.path) != job.sha','FastArt.source_sha(job.path) != job.sha')
    t=edit(t,'not FileAccess.file_exists(job.path)','not FastArt.exists(job.path)')
    t=edit(t,'OpeningBackgrounds.Job.new(','PackedJob.new(',2)
    t=edit(t,'return Image.load_from_file(path)','return FastArt.decode(path)')
    t=edit(t,'\tvar texture := ImageTexture.create_from_image(image)\n\tif key.begins_with("sha256:"):', '''	var texture := ImageTexture.create_from_image(image)
	FastArt.published(texture,image,part.get("path",""))
	if key.begins_with("sha256:"):''')
    t=edit(t,'\tvar texture := ImageTexture.create_from_image(target)\n','\tvar texture := ImageTexture.create_from_image(target)\n\tFastArt.published(texture,target)\n')
    t=edit(t,'\tvar image := published.get_image() if published != null else _decoded_part(part)','''	var image := FastArt.cached_image(part.get("path", ""))
	if image == null:
		image = published.get_image() if published != null else _decoded_part(part)''')
    t+= '\n\n'+read('lookahead.gdpart')
    put(k,t)
    k='formal/portrait_reuse.gd'
    t=add(source(k),FAST+'const FastMask := preload("res://fast/mask.gd")\n')
    t=add(t,'const FastScale:=preload("res://fast/scale.gd")\n')
    put('fast/scale.gd',read('fast/scale.gd'))
    t=block(t,'\t\tvar bytes := FileAccess.get_file_as_bytes("res://portrait-reuse/%s.png" % sha)',
            '\telse:\n\t\tvar main: Dictionary = store.canonical_part(sha)','''		var path := donor_path(store._root,sha)
		var row := FastArt.info(path)
		if row.is_empty() or row[8] != 2 or not FastArt.verified(path,row):
			return null
		var png := FastArt.decode(path)
		if png == null:
			return null
		loaded = png if mixing else ImageTexture.create_from_image(png)''').replace(
            'ImageTexture.create_from_image(png)\n\n\n\telse:', 'ImageTexture.create_from_image(png)\n\telse:')
    t+='''\n
static func donor_path(root: String, sha: String) -> String:
	return root.get_base_dir().path_join("portrait-reuse/objects").path_join(sha.left(2)).path_join(sha+".png")
'''
    t=edit(t,'\tif workers <= 1:\n','''	if FastMask.apply(top,under,wh,part,dst,scale,keep):
		pass
	elif workers <= 1:
''')
    t=edit(t,'var image := tex.get_image()', 'var image := FastArt.pixels(tex)')
    t=edit(t,'func _cut(pixels: Dictionary, tex: Texture2D, box: Rect2)','func _cut(pixels: Dictionary, tex: Texture2D, box: Rect2, extent: Vector2i)')
    t=edit(t,'return pixels[tex].get_region(Rect2i(start,finish-start))','return FastScale.crop_to(pixels[tex],Rect2i(start,finish-start),extent)')
    t=edit(t,'_cut(pixels,piece.sampler,_portion(box,piece))','_cut(pixels,piece.sampler,_portion(box,piece),extent)')
    t=block(t,'\tvar top := tex.get_region(Rect2i(source))','\tvar under := Image.create_empty','''	var wh:=Rect2i(source).size
	var limit:=maxf(wh.x/2048.0,wh.y/2048.0)
	if limit>1.0:
		wh=Vector2i((Vector2(wh)/limit).round().max(Vector2.ONE))
	if wh.x*wh.y>=4096:
		var combined:Image
		if pieces.size()==1:combined=_one_piece(pieces[0],pixels,tex,source,logical,part,ratio,wh)
		if combined==null:combined=_layered(pieces,pixels,tex,source,logical,part,ratio,wh)
		if combined!=null:
			var uploaded:=ImageTexture.create_from_image(combined)
			if uploaded!=null:
				pixels[uploaded]=combined
				return uploaded
	var top:=FastScale.crop_to(tex,Rect2i(source),wh)
	if top==null:return null
''')
    t=edit(t,'\tif not pixels.has(tex):','''	var source:=_backing(pixels,tex)
	if source==null:return null
	return FastScale.crop_to(source,_patch_region(tex,box),extent)


static func _backing(pixels:Dictionary,tex:Texture2D)->Image:
	if not pixels.has(tex):''')
    t=edit(t,'\t\tpixels[tex] = image\n','''		pixels[tex] = image
	return pixels[tex]


static func _patch_region(tex:Texture2D,box:Rect2)->Rect2i:
''')
    t=edit(t,'return FastScale.crop_to(pixels[tex],Rect2i(start,finish-start),extent)','return Rect2i(start,finish-start)')
    t+='\n\n'+read('single_piece.gdpart')+'\n\n'+read('multiple_pieces.gdpart')
    put(k,t)
    # Selection metadata, geometry, access flags and profile checks remain in
    # the original gallery. The async window covers only accessible visible cards.
    k='formal/gallery_catalog.gd'
    t=add(source(k),FAST)
    t=edit(t,'FileAccess.file_exists(_root.path_join(row.image.file))','FastArt.exists(_root.path_join(row.image.file))')
    t=edit(t,'\tvar bytes := FileAccess.get_file_as_bytes(_root.path_join(image.file))','''	var path := _root.path_join(image.file)
	var packed := FastArt.info(path)
	if not packed.is_empty():
		if image.sha256 != path.get_file().get_basename() or not FastArt.verified(path, packed, true):
			return null
		var source := FastArt.decode(path)
		if source == null or source.get_size() != Vector2i(int(image.size[0]), int(image.size[1])):
			return null
		return ImageTexture.create_from_image(source)
	var bytes := FileAccess.get_file_as_bytes(path)''')
    put(k,t)
    k='gallery/gallery.gd'
    t=edit(source(k),'\tvar next_cache:={}','''	_warm_album(view.page * PAGE_SIZE, 0)
	var next_cache:={}''')
    t=edit(t,'\t\ttile.accessibility_name=item.title\n','\t\t_warm_album(view.page * PAGE_SIZE, slot + 1)\n\t\ttile.accessibility_name=item.title\n')
    t+='\n\nfunc _warm_album(_start: int, _slot: int) -> void:\n\tpass\n'
    t=edit(t,'\t_highlights[row.id]=variant_id','\t_highlights[row.id]=variant_id\n\t_warm_nearby(group,variant)')
    t+='\nfunc _warm_nearby(_index:int,_variant:int) -> void:\n\tpass\n'
    put(k,t)
    k='formal/ui/gallery.gd'
    t=add(source(k),FAST)
    t+='''

func _warm_album(start: int, slot: int) -> void:
	FastArt.poll()
	for i in range(start + slot, mini(_items.size(), start + mini(slot + 3, PAGE_SIZE))):
		var item: Dictionary = _items[i]
		if item.variants.is_empty():
			continue
		var row: Dictionary = item.variants[_highlight(item)]
		if not _cache.has(row.id) and _allowed_card(row) and _resource_present(row):
			FastArt.warm(_originals._root.path_join(row.image.file))


func _warm_nearby(index:int,variant:int) -> void:
	if not is_instance_valid(_viewer) or not _viewer.visible or _tab!="cg":
		return
	FastArt.poll()
	var groups:Array=_viewer._items
	var variations:Array=groups[index].variants
	if variations.size()>1:
		_warm_picture(variations[wrapi(variant+1,0,variations.size())])
	if groups.size()>1:
		var forward:Dictionary=groups[wrapi(index+1,0,groups.size())]
		_warm_picture(forward.variants[_highlight(forward)])
		if variations.size()==1:
			var back:Dictionary=groups[wrapi(index-1,0,groups.size())]
			_warm_picture(back.variants[_highlight(back)])


func _warm_picture(row:Dictionary) -> void:
	if _allowed_card(row) and _resource_present(row):
		FastArt.warm(_originals._root.path_join(row.image.file))
'''
    put(k,t)
    k='motion/asset_io.gd'
    t=add(source(k),FAST)
    t=edit(t,'\tvar raw := _block(desc.path, desc.offset, desc.bytes, desc.sha)','''	if desc.native:
		var row := FastArt.info(desc.path)
		if not row.is_empty():
			if int(row[0]) != int(desc.bytes) or desc.sha != desc.path.get_file().get_basename() or not FastArt.verified(desc.path, row):
				return null
			var master := FastArt.decode(desc.path)
			return master if master != null and master.get_size() == desc["size"] else null
	var raw := _block(desc.path, desc.offset, desc.bytes, desc.sha)''')
    put(k,t)
    k='formal/presentation.gd'
    t=add(source(k),FAST)
    t=edit(t,'func _process(delta: float) -> void:\n','func _process(delta: float) -> void:\n\tFastArt.poll()\n')
    t=edit(t,'func _exit_tree() -> void:\n','func _exit_tree() -> void:\n\tFastArt.release()\n')
    t=edit(t,'FileAccess.get_sha256(local)!=c.get("sha256")','FastArt.source_sha(local)!=c.get("sha256")')
    put(k,t)
    k='formal/otv_character_stage.gd'
    t=add(source(k),FAST)
    t=edit(t,' var f:=FileAccess.open(part.path,FileAccess.READ)',''' var packed:=FastArt.info(part.path)
 if not packed.is_empty():
  if int(packed[1])!=int(expected[0]) or int(packed[2])!=int(expected[1]) or part.sha256!=FastArt.source_sha(part.path):return false
  checked[key]=true
  return true
 var f:=FileAccess.open(part.path,FileAccess.READ)''')
    put(k,t)
    k='formal/otv_stage_pilot.gd'
    t=aliases(source(k))
    t=edit(t,' var f:=FileAccess.open(disk,FileAccess.READ)\n if f==null or f.get_length()!=p.bytes:return null',
           ''' var compressed:=FastArt.info(disk)
 if compressed.is_empty():
  var f:=FileAccess.open(disk,FileAccess.READ)
  if f==null or f.get_length()!=p.bytes:return null
 elif int(compressed[0])!=int(p.bytes):return null''')
    put(k,t)
    k='formal/otv_full_stage_host.gd'
    put(k,source(k).replace('FileAccess.file_exists(disk)','FastArt.exists(disk)').replace('FileAccess.get_sha256(disk)','FastArt.source_sha(disk)'))
    k='formal/otr_sr05_credits.gd'
    t=aliases(source(k))
    t=edit(t,'\tvar f:=FileAccess.open(local,FileAccess.READ)','''	var packed:=FastArt.info(local)
	if not packed.is_empty():
		return int(packed[0])==int(row.get("bytes",-1)) and FastArt.source_sha(local)==row.get("sha256")
	var f:=FileAccess.open(local,FileAccess.READ)''')
    put(k,t)
    for k in ['flowchart/flow_cards.gd','formal/prelude_title_logo_views.gd','formal/flow_guide_cg.gd',
              'formal/ot_approx_transition_adapter.gd','formal/ot_approx_stage_host.gd',
              'formal/ot_g850.gd','formal/ot_g850_reference.gd','formal/ot_legacy_g850_restore.gd',
              'formal/ot_opening_source_wait.gd','formal/ot_replay_prefix_plan.gd','formal/ot_saved_line_stage.gd',
              'formal/ot_stage_effects_adapter.gd','formal/ot_04b_reconciliation.gd',
              'formal/otr_06a_haze_preview.gd','formal/otr_aya06_eye.gd',
              'formal/otr_stage_span.gd','formal/otr_effect_preview.gd','formal/otr_visual_dispatcher.gd']:
        t=aliases(source(k))
        if k=='formal/ot_approx_transition_adapter.gd':
            t=add(t,'const FastMask := preload("res://fast/mask.gd")\n')
            t=edit(t,'img.resize(rect.size.x,rect.size.y,Image.INTERPOLATE_BILINEAR)','img=FastArt.resize_for_page(img,rect.size)')
            t=edit(t,'\tvar img:=texture.get_image()\n','\tvar img:=FastArt.pixels(texture)\n')
            t=edit(t,'\tif opacity<1.0:\n\t\tvar bytes:=img.get_data()','''	if FastMask.composite(dst,img,rect,clip,opacity):
		return true
	if opacity<1.0:
		var bytes:=img.get_data()''')
        put(k,t)
    for k in src:
        if k.startswith('prelude_stage') and k.endswith('.gd') and b'Image.load_from_file(' in src[k]:
            put(k,aliases(source(k)))
    for item in ['ot_cg_write_capabilities','ot_lighting_write_capabilities','ot_approx_scene_catalog','session_cue_catalog']:
        k='formal/'+item+'.gd'
        t=add(source(k),HASH)
        t=t.replace('FileAccess.get_sha256(', 'FastIntegrity.file(')
        put(k,t)
    k='formal/ot_opening_background_decode.gd'
    t=add(source(k),FAST)
    t=edit(t,'\tfunc decode() -> void:','''	func decode() -> void:
		var compressed:=FastArt.info(path)
		if not compressed.is_empty():
			if path.get_file().get_basename()!=sha or int(compressed[0])!=bytes or Vector2i(compressed[1],compressed[2])!=raster:
				return
			var decoded:=FastArt.decode(path)
			if decoded!=null and decoded.get_size()==raster:
				image=decoded
			return''')
    put(k,t)
    return changed
