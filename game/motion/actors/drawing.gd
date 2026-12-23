extends SubViewport
## Local portrait pass. Only the area around moving eyes and lips is repainted.
## The story renderer remains the sole authority for artwork, scale and bounds.
const Face := preload("res://motion/faces/face.gd")
const Body := preload("res://motion/actors/body.gd")
const NativeView := preload("res://formal/pc_native_portrait_texture.gd")
var id := ""
var pose := ""
var actor := ""
var outfit := ""
var camera := ""
var body: Dictionary
var native: Vector2
var pivot: Vector2
var zoom: float
var face := Face.new()
var animated := false
var facial := false
var recipe := ""
var region := Rect2()
var error := ""
var base: Texture2D
var source: Texture2D
var roi := Vector4.ZERO
var composed := false
var factor := Vector2.ONE
var offset := Vector2.ZERO
var source_size := Vector2.ZERO
var mapping := Vector4(1,1,0,0)
var window := Rect2()
var domain := Rect2()
var texture_clip := Vector4(0,0,1,1)
var _sprite: Sprite2D


class NativeLayer extends Node2D:
	var original: Texture2D
	var target: Rect2

	func _draw() -> void:
		# Texture2D.draw_rect preserves the PC HD tiles and retained native strips.
		# Its raw RID would request the original, lower resolution fallback.
		draw_texture_rect(original, target, false)


func setup(row: Dictionary, data: Dictionary, original: Texture2D) -> bool:
	id = str(row.get("id", ""))
	if id.is_empty() or not row.get("eligible", false) or not data.get("eligible", true) or not original:
		error = "unavailable"
		return false
	actor = str(data.get("actor", row.get("actor", "")))
	outfit = str(data.get("outfit", row.get("outfit", "")))
	camera = str(data.get("camera", row.get("camera", "")))
	pose = str(data.get("pose_id", data.get("pose", row.get("pose", ""))))
	body = data.get("body", {})
	recipe = str(row.get("recipe_id", ""))
	var extent: Array = data.get("image_size", [])
	var affine: Array = data.get("transform", [])
	var actual: Array = data.get("size", [])
	if extent.size() != 2 or affine.size() != 4 or actual.size() != 2:
		error = "unregistered_view"
		return false
	native = Body.xy(extent)
	factor = Vector2(affine[0], affine[1])
	offset = Vector2(affine[2], affine[3])
	source = original
	source_size = source.get_size()
	if not native.is_finite() or minf(native.x,native.y) < 2 \
			or maxf(native.x,native.y) > 4096 or native.x*native.y > 8388608 \
			or not factor.is_finite() or not offset.is_finite() or minf(factor.x,factor.y) <= 0.0 \
			or source_size != Body.xy(actual) or not Body.accepts(body,native) \
			or data.get("quality") == "static" or row.get("quality") == "static":
		error = "static_or_mismatched"
		return false
	pivot = Body.xy(body.pivot)
	zoom = float(body.scale)
	var canvas := Rect2(Vector2.ZERO,native)
	window = Rect2(-offset/factor,source_size/factor)
	domain = window
	if not window.intersects(canvas):
		error = "outside"
		return false
	disable_3d = true
	use_hdr_2d = false
	transparent_bg = true
	gui_disable_input = true
	canvas_item_default_texture_filter = Viewport.DEFAULT_CANVAS_ITEM_TEXTURE_FILTER_LINEAR
	render_target_update_mode = SubViewport.UPDATE_DISABLED
	size = Vector2i(2,2)
	var span_uv := native * factor / source_size
	var shift_uv := offset / source_size
	mapping = Vector4(span_uv.x,span_uv.y,shift_uv.x,shift_uv.y)
	if source is AtlasTexture:
		# Godot's AtlasTexture adds logical margins which are absent from the atlas.
		# Keep the atlas itself and draw only the authored region of the mesh.
		var atlas_view := source as AtlasTexture
		var area := atlas_view.region
		if not atlas_view.atlas or not area.has_area() or atlas_view.atlas is AtlasTexture \
				or atlas_view.atlas.get_script() != null or not Rect2(Vector2.ZERO,atlas_view.atlas.get_size()).encloses(area):
			error = "unregistered_atlas"
			return false
		base = atlas_view.atlas
		var shift := offset+area.position-atlas_view.margin.position
		span_uv = native*factor/base.get_size()
		shift_uv = shift/base.get_size()
		mapping = Vector4(span_uv.x,span_uv.y,shift_uv.x,shift_uv.y)
		var first := area.position/base.get_size()
		var last := area.end/base.get_size()
		texture_clip = Vector4(first.x,first.y,last.x,last.y)
		domain = Rect2((atlas_view.margin.position-offset)/factor,area.size/factor)
		window = Rect2(-shift/factor,base.get_size()/factor)
	elif source.get_script() == null:
		base = source
	elif source is NativeView and source.shared_extent.x>0.0 and source._pieces.size()==1 \
			and source._pieces[0].sample == Rect2(Vector2.ZERO,source._pieces[0].sampler.get_size()) \
			and source._pieces[0].logical == Rect2(Vector2.ZERO,source.get_size()):
		# A complete, already-composed 6x view shares the original normalized UV.
		base = source._pieces[0].sampler
	else:
		# Keep the original PC drawing and all its fragments at native HD scale.
		# The transient viewport is updated once. No readback or CPU decoding.
		# The NP patch is drawn on the entire HD master. The trial head
		# viewport may be much tighter and cannot add detail to that master.
		var target := source_size if data.get("view",{}).get("kind") == "np_sidecar" else window.size.ceil().max(source_size)
		var master: Array = data.get("master_transform",[])
		if data.get("view",{}).get("kind") == "np_sidecar":
			target = Body.xy(data.view.master_size)
		elif master.size() == 4:
			var physical := window.size*Vector2(master[0],master[1])
			var budget := minf(1.0,2048.0/maxf(1.0,maxf(physical.x,physical.y)))
			target = target.max((physical*budget).ceil())
		if source is NativeView and source.shared_extent.x>0.0:
			var physical: Vector2 = source.shared_extent
			target = target.max((physical*minf(1.0,2048.0/maxf(physical.x,physical.y))).ceil())
		if source.has_meta("_reuse_key") and not source is NativeView:
			target = target.max(Vector2(800,760))
		if not target.is_finite() or maxf(target.x,target.y) > 4096 or target.x*target.y > 8388608:
			error = "registration_too_large"
			return false
		var view := SubViewport.new()
		view.name = "NativeRegistration"
		view.disable_3d = true
		view.transparent_bg = true
		view.gui_disable_input = true
		view.size = Vector2i(target)
		view.canvas_item_default_texture_filter = Viewport.DEFAULT_CANVAS_ITEM_TEXTURE_FILTER_LINEAR
		view.render_target_update_mode = SubViewport.UPDATE_ONCE
		var layer := NativeLayer.new()
		layer.original = source
		layer.target = Rect2(Vector2.ZERO,target)
		view.add_child(layer)
		add_child(view)
		base = view.get_texture()
		composed = true
	if not domain.is_equal_approx(canvas):
		body = body.duplicate()
		body["formal_rect"] = domain
	animated = true
	var features: Dictionary = data.get("facial", {}).duplicate()
	if not features.is_empty():
		features.id = id
		region = _face_region(features)
		if region.has_area():
			var crop := region.grow(maxf(region.size.x,region.size.y)*0.23+12.0)
			if id in ["portrait:asu02","portrait:asu02j","portrait:asu02c"]:
				crop = crop.merge(Rect2(326,154,250,195))
			crop = crop.intersection(canvas).intersection(domain)
			if not crop.has_area():
				return true
			crop = Rect2(crop.position.floor(),crop.end.ceil()-crop.position.floor())
			_sprite = Sprite2D.new()
			_sprite.centered = false
			_sprite.texture = base
			var pixels := (crop.size * base.get_size() / window.size).ceil()
			# At native density this preserves pixel-for-pixel registration. Only large
			# close-ups are limited, so that one actor cannot allocate a full screen.
			var limit := minf(1.0,1280.0/maxf(1.0,maxf(pixels.x,pixels.y)))
			pixels = (pixels*limit).ceil().max(Vector2(2,2))
			var density := pixels/crop.size
			_sprite.position = (window.position-crop.position)*density
			_sprite.scale = window.size/base.get_size()*density
			add_child(_sprite)
			facial = face.bind(_sprite, features, native)
			if facial:
				if _sprite.material is ShaderMaterial:
					_sprite.material.set_shader_parameter(&"story_map",mapping)
					_sprite.material.set_shader_parameter(&"story_premultiplied",composed)
				if _sprite.has_node("CutExpression"):
					var patch := _sprite.get_node("CutExpression") as Node2D
					patch.scale = density / _sprite.scale
					patch.position = -window.position * patch.scale
				size = Vector2i(pixels)
				var coord := crop.position/native
				var span := crop.size/native
				roi = Vector4(coord.x,coord.y,span.x,span.y)
			else:
				_sprite.free()
	return true


func present(p: Dictionary) -> void:
	if facial:
		face.apply_frame(p)
		render_target_update_mode = SubViewport.UPDATE_ONCE


func _face_region(features: Dictionary) -> Rect2:
	# Take a padded union of the actual eyebrows, eyelids and mouth only.
	var rect := Rect2()
	var areas: Array = [features.get("mouth", {}).get("rect", [])]
	for eye: Dictionary in features.get("eyes", []):
		areas.append(eye.get("brow", []))
		areas.append(eye.get("rect", []))
	for area: Array in areas:
		if area.size() == 4:
			var box := Rect2(area[0], area[1], area[2], area[3])
			if box.has_area():
				rect = rect.merge(box) if rect.has_area() else box
	if not rect.has_area():
		return rect
	var pad := clampf((Body.xy(body.neck).y - Body.xy(body.head).y) * 0.14, 6.0, 40.0)
	return rect.grow(pad).intersection(Rect2(Vector2.ZERO, native))


func is_pose(other: Variant) -> bool:
	return not actor.is_empty() and not pose.is_empty() and not outfit.is_empty() \
		and actor == other.actor and outfit == other.outfit and camera == other.camera and pose == other.pose


func same_view(row: Dictionary, original: Texture2D) -> bool:
	var affine: Array = row.get("transform",[])
	return original == source and affine.size() == 4 \
		and factor == Vector2(affine[0],affine[1]) and offset == Vector2(affine[2],affine[3]) \
		and source_size == original.get_size()
