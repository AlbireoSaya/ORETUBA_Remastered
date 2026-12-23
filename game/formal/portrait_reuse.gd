extends RefCounted
const FastScale:=preload("res://fast/scale.gd")
const FastArt := preload("res://fast/art.gd")
const FastMask := preload("res://fast/mask.gd")
## Display-only views over an already admitted, verified original.
## No scene/actor fallback, no additional source-side requests or save state.
const View := preload("res://formal/pc_native_portrait_texture.gd")
const LIBRARY := "0f17c30a466145d3c605b738487e63d7b6fdb126287b94b7cda88bf4103d861d"
static var SPECS:Dictionary = preload("res://fast/literals.gd").read(217040,15445,152620,"1e1b95daaeff92436b2a023ce579d407657dc592b03b2ad26b23f62247d26364",true)
static var SITES:Dictionary = preload("res://fast/literals.gd").read(232485,19023,285584,"0aa4972a6a52bfa7c5c9f9e8c854f19caedc714ac2e0c6512d5dfa476e94b163",true)
static var _live := {}
static var _recent: Array[Texture2D] = []


static func ticket(request: Dictionary) -> Array:
	var asset: Variant = request.get("asset_key")
	if not asset is String or not SPECS.has(asset):
		return []
	var id: Variant = request.get("use_id")
	var site: Variant = request.get("site")
	if request.get("source") == "Prelude":
		if id != null or not site is Dictionary or site.get("coordinate") != "CODE":
			return []
		id = site.get("pc")
	if not (id is int or id is float) or not is_finite(float(id)) or id != int(id):
		return []
	var key := "%s|%s|%s|%s|%d" % [request.get("source"),request.get("scene"),asset,request.get("role"),id]
	var t: Array = SITES.get(key,[])
	if t.is_empty():
		return []
	if site is Dictionary and t[0] is Dictionary:
		if site.size() != t[0].size():
			return []
		for field: String in t[0]:
			if site.get(field) != t[0][field]:
				return []
	elif site != t[0]:
		return []
	return t


static func display(store: Variant, request: Dictionary, original: Texture2D) -> Texture2D:
	if original == null or original.has_meta("_reuse_key"):
		return original
	var t := ticket(request)
	if t.is_empty() or store == null or store.index_sha256() != LIBRARY \
			or original.get_size() != Vector2(t[1],t[2]):
		return original
	var key: String = request.asset_key
	var previous: WeakRef = _live.get(key)
	if previous != null:
		var cached: Texture2D = previous.get_ref()
		if cached != null and cached.get_meta("_prior_id",0) == original.get_instance_id():
			if _recent.is_empty() or _recent.back() != cached:
				_recent.erase(cached)
				_touch(cached)
			return cached
	var result := _compose(store,original,SPECS[key])
	if result == null:
		return original
	result.set_meta("_reuse_key",key)
	result.set_meta("_prior_id",original.get_instance_id())
	_live[key] = weakref(result)
	_touch(result)
	return result


static func _touch(result: Texture2D) -> void:
	_recent.push_back(result)
	if _recent.size() > 4:
		_recent.pop_front()


static func _read(store: Variant, part: Dictionary, mixing: bool) -> Variant:
	var sha: String = part.sha256
	var loaded: Variant
	if part.get("packed",false):
		var path := donor_path(store._root,sha)
		var row := FastArt.info(path)
		if row.is_empty() or row[8] != 2 or not FastArt.verified(path,row):
			return null
		var png := preload("res://fast/arrival.gd").decode(path)
		if png == null:
			return null
		loaded = png if mixing else ImageTexture.create_from_image(png)
	else:
		var main: Dictionary = store.canonical_part(sha)
		if main.is_empty():
			return null
		if mixing:
			# These inputs were formerly uploaded and immediately read back.
			# Resolve the very same validated raster while it is still on the CPU.
			loaded = store._composition_source(main)
			if loaded == null:
				return null
			if part.has("patch"):
				var patch: Dictionary = store.canonical_part(part.patch.sha256)
				if patch.is_empty():
					return null
				var tile: Image = store._decoded_part(patch)
				var r: Array = part.patch_rect
				var start := Vector2i(r[0],r[1])
				var size := Vector2i(r[2],r[3])-start
				if tile == null or tile.get_size() != size or not Rect2i(Vector2i.ZERO,loaded.get_size()).encloses(Rect2i(start,size)):
					return null
				loaded = loaded.duplicate()
				loaded.convert(Image.FORMAT_RGBA8)
				tile.convert(Image.FORMAT_RGBA8)
				loaded.blit_rect(tile,Rect2i(Vector2i.ZERO,size),start)
		elif part.has("patch"):
			var patch: Dictionary = store.canonical_part(part.patch.sha256)
			if patch.is_empty():
				return null
			loaded = store.part_texture({"base":main,"patch":patch},"replace_rgba",part.patch_rect)
		else:
			loaded = store.part_texture({"main":main},"file")
	return loaded if loaded != null and Vector2(loaded.get_size()) == Vector2(part.size[0],part.size[1]) else null


static func _compose(store: Variant, original: Texture2D, spec: Dictionary) -> Texture2D:
	var canvas := original.get_size()
	var ratio := canvas / Vector2(spec.native_size[0],spec.native_size[1])
	var loader := func() -> Texture2D:
		return original._original() if original is View else original
	var patches: Array[Dictionary] = []
	var result := View.new(Vector2i(canvas),original,Rect2(Vector2.ZERO,canvas),patches,loader)
	if original is View:
		var scale := canvas / Vector2(original._native_size)
		result._pieces.clear()
		for piece: Dictionary in original._pieces:
			var orig: Rect2 = piece.logical
			result._pieces.append({"logical":Rect2(orig.position*scale,orig.size*scale),"sampler":piece.sampler,"sample":piece.sample})
		result.shared_extent = original.shared_extent
	elif original is AtlasTexture:
		# The logical image can start outside its atlas. Keep its exact margin
		# and region in all stills, transition subrectangles and live surfaces.
		if original.atlas == null or original.atlas is AtlasTexture or not original.region.has_area():
			return null
		result._pieces.clear()
		result._pieces.append({"logical":Rect2(original.margin.position,original.region.size),
			"sampler":original.atlas,"sample":original.region})
	elif original.get_script() != null:
		return null
	var donors := {}
	var pixels := {}
	for part: Dictionary in spec.parts:
		var token: String = part.sha256 + str(part.get("patch",{}).get("sha256",""))
		var mixing: bool = part.feather > 0 or part.get("keep_alpha",false) or part.has("protect") or part.has("bands")
		if mixing:
			token += "/mix"
		if not donors.has(token):
			donors[token] = _read(store,part,mixing)
		var donor: Variant = donors[token]
		var tex: Texture2D
		var dst := _rect(part.dst)
		var logical := Rect2(dst.position*ratio,dst.size*ratio)
		var source := _rect(part.src)
		if donor == null or not Rect2(Vector2.ZERO,Vector2(donor.get_size())).encloses(source) or not logical.has_area():
			return null
		if mixing:
			# Keep fractional source registration after decoding the enclosing
			# integer subrectangle. Never shift a face to the nearest whole pixel.
			var box := Rect2(source.position.floor(),source.end.ceil()-source.position.floor())
			var span := logical.size/source.size
			var sampling := Rect2(logical.position+(box.position-source.position)*span,box.size*span)
			var mixed := _join(result._pieces,pixels,donor,box,sampling,part,ratio)
			if mixed == null:
				return null
			tex = mixed
			var image_scale := tex.get_size()/box.size
			source = Rect2((source.position-box.position)*image_scale,source.size*image_scale)
		else:
			tex = donor
		var keep: Array[Dictionary] = []
		for current: Dictionary in result._pieces:
			var tiles: Array[Rect2] = []
			View._split(current.logical,logical,tiles)
			for tile: Rect2 in tiles:
				keep.append({"logical":tile,"sampler":current.sampler,"sample":_portion(tile,current)})
		keep.append({"logical":logical,"sampler":tex,"sample":source})
		result._pieces = keep
		result.shared_extent = result.shared_extent.max(canvas*source.size/logical.size)
	return result


static func _portion(tile: Rect2, piece: Dictionary) -> Rect2:
	var prior: Rect2 = piece.logical
	var sample: Rect2 = piece.sample
	var scale := sample.size/prior.size
	return Rect2(sample.position+(tile.position-prior.position)*scale,tile.size*scale)


static func _rect(a: Array) -> Rect2:
	return Rect2(a[0],a[1],a[2],a[3])


static func _cut(pixels: Dictionary, tex: Texture2D, box: Rect2, extent: Vector2i) -> Image:
	var source:=_backing(pixels,tex)
	if source==null:return null
	return FastScale.crop_to(source,_patch_region(tex,box),extent)


static func _backing(pixels:Dictionary,tex:Texture2D)->Image:
	if not pixels.has(tex):
		var image := FastArt.pixels(tex)
		if image == null or image.is_empty():
			return null
		image.convert(Image.FORMAT_RGBA8)
		pixels[tex] = image
	return pixels[tex]


static func _patch_region(tex:Texture2D,box:Rect2)->Rect2i:
	var start := Vector2i(box.position.round().max(Vector2.ZERO)).min(Vector2i(tex.get_size())-Vector2i.ONE)
	var finish := Vector2i(box.end.round().min(tex.get_size())).max(start+Vector2i.ONE)
	return Rect2i(start,finish-start)


static func _join(pieces: Array[Dictionary], pixels: Dictionary, tex: Image, source: Rect2, logical: Rect2, part: Dictionary, ratio: Vector2) -> Texture2D:
	# Work only on the current patch. Limit temporary full-length sheets to
	# the existing portrait registration budget, without reducing local detail.
	var wh:=Rect2i(source).size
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


	var under := Image.create_empty(wh.x,wh.y,false,Image.FORMAT_RGBA8)
	for piece: Dictionary in pieces:
		var box := logical.intersection(piece.logical)
		if not box.has_area():
			continue
		var start := Vector2i(((box.position-logical.position)*Vector2(wh)/logical.size).round())
		var finish := Vector2i(((box.end-logical.position)*Vector2(wh)/logical.size).round())
		var extent := finish-start
		if extent.x <= 0 or extent.y <= 0:
			continue
		var local := _cut(pixels,piece.sampler,_portion(box,piece),extent)
		if local == null:
			return null
		if local.get_size() != extent:
			local.resize(extent.x,extent.y,Image.INTERPOLATE_BILINEAR)
		under.blit_rect(local,Rect2i(Vector2i.ZERO,extent),start)
	var dst := Rect2(logical.position/ratio,logical.size/ratio)
	var scale := Vector2(wh)/dst.size
	var keep: bool = part.get("keep_alpha",false)
	var workers := 1
	if Thread.is_main_thread() and not OS.has_feature("nothreads") and wh.x*wh.y >= 196608:
		workers = clampi(OS.get_processor_count()-1,1,4)
	if FastMask.apply(top,under,wh,part,dst,scale,keep):
		pass
	elif workers <= 1:
		_stripe(top,under,0,wh,part,dst,scale,keep)
	else:
		var strips := mini(wh.y,workers*3)
		var blocks: Array[Dictionary] = []
		for i in strips:
			var y := floori(float(i*wh.y)/strips)
			var end := floori(float((i+1)*wh.y)/strips)
			var band := Rect2i(0,y,wh.x,end-y)
			blocks.append({"top":top.get_region(band),"base":under.get_region(band),"y":y,"done":false})
		var task := WorkerThreadPool.add_group_task(_block.bind(blocks,wh,part,dst,scale,keep),strips,workers,true,"Portrait rows")
		if task < 0:
			return null
		WorkerThreadPool.wait_for_group_task_completion(task)
		for block: Dictionary in blocks:
			if not block.done:
				return null
			var segment: Image = block.base
			under.blit_rect(segment,Rect2i(Vector2i.ZERO,segment.get_size()),Vector2i(0,block.y))
	var result := ImageTexture.create_from_image(under)
	if result != null:
		pixels[result] = under
	return result


static func _block(index: int, blocks: Array[Dictionary], wh: Vector2i, part: Dictionary, dst: Rect2, scale: Vector2, keep: bool) -> void:
	var block: Dictionary = blocks[index]
	_stripe(block.top,block.base,block.y,wh,part,dst,scale,keep)
	block.done = true


static func _stripe(top: Image, under: Image, y0: int, wh: Vector2i, part: Dictionary, dst: Rect2, scale: Vector2, keep: bool) -> void:
	var count := top.get_height()
	var original := under.get_data() if keep else PackedByteArray()
	var data := top.get_data()
	if keep and part.get("solid_only",false):
		# Colour correspondence is established for opaque interiors only.
		for at in range(3,data.size(),4):
			var opacity := mini(original[at],data[at])
			if opacity <= 241:
				data[at] = 0
			elif opacity < 255:
				data[at] = roundi(data[at]*smoothstep(241.0,255.0,opacity))
	if part.feather > 0 or part.has("bands"):
		var edge: Array = part.get("bands",[part.feather,part.feather,part.feather,part.feather])
		var left := float(edge[0])*scale.x
		var above := float(edge[1])*scale.y
		var right := float(edge[2])*scale.x
		var below := float(edge[3])*scale.y
		var curve := PackedFloat64Array()
		curve.resize(wh.x)
		for x in wh.x:
			curve[x] = smoothstep(0.0,1.0,minf((x+0.5)/left,(wh.x-x-0.5)/right))
		var side := ceili(left)
		for y in range(y0,y0+count):
			var v := minf((y+0.5)/above,(wh.y-y-0.5)/below)
			var vy := smoothstep(0.0,1.0,v)
			var w := wh.x if v < 1.0 else mini(wh.x,side+ceili(right))
			for i in w:
				var x := i if i < side or w == wh.x else wh.x-w+i
				var at := 4*((y-y0)*wh.x+x)+3
				if data[at] != 0:
					data[at] = roundi(data[at]*minf(curve[x],vy))
	var holes: Array[Rect2i] = []
	var stripe := Rect2i(0,y0,wh.x,count)
	for locked: Array in part.get("protect",[]):
		var protect := _rect(locked)
		var halo := protect.grow(4.0).intersection(dst)
		if not halo.has_area():
			continue
		var lo := Vector2i(((halo.position-dst.position)*scale).floor()).max(Vector2i.ZERO)
		var hi := Vector2i(((halo.end-dst.position)*scale).ceil()).min(wh)
		var inside := Rect2((protect.position-dst.position)*scale,protect.size*scale)
		var center := Rect2i(Vector2i(inside.position.ceil()),Vector2i(inside.end.floor()-inside.position.ceil()))
		center = center.intersection(stripe)
		if center.has_area():
			holes.append(center)
		for y in range(maxi(y0,lo.y),mini(y0+count,hi.y)):
			var dy := maxf(inside.position.y-y-0.5,y+0.5-inside.end.y)/scale.y
			var skipped := center.size.x if center.has_area() and y >= center.position.y and y < center.end.y else 0
			for column in range(lo.x,hi.x-skipped):
				var x := column if column < center.position.x else column+skipped
				var dx := maxf(inside.position.x-x-0.5,x+0.5-inside.end.x)/scale.x
				var at := 4*((y-y0)*wh.x+x)+3
				data[at] = roundi(data[at]*smoothstep(0.0,4.0,maxf(dx,dy)))
	top.set_data(wh.x,count,false,Image.FORMAT_RGBA8,data)
	for hole: Rect2i in holes:
		top.fill_rect(Rect2i(hole.position-Vector2i(0,y0),hole.size),Color.TRANSPARENT)
	under.blend_rect(top,Rect2i(0,0,wh.x,count),Vector2i.ZERO)
	if keep:
		var color := under.get_data()
		for at in range(3,color.size(),4):
			color[at] = original[at]
		under.set_data(wh.x,count,false,Image.FORMAT_RGBA8,color)


static func donor_path(root: String, sha: String) -> String:
	return root.get_base_dir().path_join("portrait-reuse/objects").path_join(sha.left(2)).path_join(sha+".png")


# One-patch path. A fractional cutout is safe iff the original coverage
# calculation rounds to the entire working raster. Gaps, multiple pieces
# and clipped margins continue through the original layer-by-layer path.
static func _one_piece(piece:Dictionary,pixels:Dictionary,tex:Image,source:Rect2,logical:Rect2,part:Dictionary,ratio:Vector2,wh:Vector2i)->Image:
	var box:=logical.intersection(piece.logical)
	if not box.has_area():return null
	var start:=Vector2i(((box.position-logical.position)*Vector2(wh)/logical.size).round())
	var finish:=Vector2i(((box.end-logical.position)*Vector2(wh)/logical.size).round())
	if start!=Vector2i.ZERO or finish!=wh:return null
	var sampler:Texture2D=piece.sampler
	var under:=_backing(pixels,sampler)
	if under==null:return null
	var region:=_patch_region(sampler,_portion(box,piece))
	var dst:=Rect2(logical.position/ratio,logical.size/ratio)
	return FastMask.compose(tex,Rect2i(source),under,region,wh,part,dst)


# Keep the same Godot coordinate arithmetic as the layered drawing. Inputs
# remain immutable and the CPU pixel store is populated as in _cut(). If the
# accelerator declines a layout, reuse that store for the general path.
static func _layered(pieces:Array[Dictionary],pixels:Dictionary,tex:Image,source:Rect2,logical:Rect2,part:Dictionary,ratio:Vector2,wh:Vector2i)->Image:
	if tex==null or tex.has_mipmaps() or tex.get_format()!=Image.FORMAT_RGBA8 or not logical.has_area() \
			or not ClassDB.class_exists(&"WinglessRaster") or not ClassDB.class_has_method(&"WinglessRaster",&"compose_layers"):return null
	var dst:=Rect2(logical.position/ratio,logical.size/ratio)
	if not dst.has_area():return null
	var params:=FastMask._params(wh,part,dst,Vector2(wh)/dst.size,part.get("keep_alpha",false))
	if params.is_empty():return null
	var crop:=Rect2i(source)
	params.append_array(PackedFloat64Array([tex.get_width(),tex.get_height(),crop.position.x,crop.position.y,crop.size.x,crop.size.y]))
	var sources:Array=[]
	for piece:Dictionary in pieces:
		var box:=logical.intersection(piece.logical)
		if not box.has_area():continue
		var start:=Vector2i(((box.position-logical.position)*Vector2(wh)/logical.size).round())
		var finish:=Vector2i(((box.end-logical.position)*Vector2(wh)/logical.size).round())
		var extent:=finish-start
		if extent.x<=0 or extent.y<=0:continue
		if sources.size()>=48 or start.x<0 or start.y<0 or finish.x>wh.x or finish.y>wh.y:return null
		var sampler:Texture2D=piece.sampler
		var backing:=_backing(pixels,sampler)
		if backing==null or backing.has_mipmaps() or backing.get_format()!=Image.FORMAT_RGBA8:return null
		var region:=_patch_region(sampler,_portion(box,piece))
		sources.append(backing.get_data())
		params.append_array(PackedFloat64Array([backing.get_width(),backing.get_height(),
			region.position.x,region.position.y,region.size.x,region.size.y,start.x,start.y,extent.x,extent.y]))
	if sources.is_empty():return null
	var merged:Variant=ClassDB.class_call_static(&"WinglessRaster",&"compose_layers",tex.get_data(),sources,params)
	if not merged is PackedByteArray or merged.size()!=wh.x*wh.y*4:return null
	return Image.create_from_data(wh.x,wh.y,false,Image.FORMAT_RGBA8,merged)
