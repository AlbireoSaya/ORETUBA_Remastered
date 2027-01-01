extends Control
const HD := preload("res://formal/hd_framing.gd")
const PortraitHooks := preload("res://motion/actors/hooks.gd")
const StoryEvents := preload("res://motion/events/hooks.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")
const NpWave := preload("res://formal/np_wave_background.gd")
const MappedPortrait := preload("res://formal/pc_native_portrait_texture.gd")

const Chapter01 = preload("res://formal/chapter01_visual.gd")
const RouteCrossGuard = preload("res://formal/ot_route_cross_guard.gd")
const ApproxStageHost = preload("res://formal/ot_approx_stage_host.gd")
const Steam := preload("res://formal/ot_mirror_steam.gd")
const DESIGN_SIZE := Vector2(1920, 1080)
const TRANSITION_SLOT := "transition"
const FADE_SLOT := "fade"
const EYE_SLOT := "eye"
const CANVAS_CLIP_SHADER := preload("res://fast/clip.gdshader")

var _background: TextureRect
var _previous: TextureRect
var _fade: ColorRect
var _layers: Control
var _eye_top: TextureRect
var _eye_bottom: TextureRect
var _eye_amount := 0.0
var _eye_asset: Dictionary
var _background_data: Dictionary
var _previous_data: Dictionary
var _pending_background: Dictionary
var _sprite_data: Dictionary
var _sprite_nodes: Dictionary
var _tweens: Dictionary
var _motion_specs: Dictionary
var _tweens_waiting_for_draw: Dictionary
var _canvas_clip_shader: Shader
var _paused := false
var _np_legacy_wave: Dictionary = {}
var _np_legacy_clock := 0.0
var _chapter01: Chapter01
var _ot_visual_scope: Dictionary = {}
var _ot_approx_host
var all_ages := false
var _steam: Steam


func set_all_ages(enabled: bool) -> void:
	if all_ages == enabled:
		return
	all_ages = enabled
	if enabled:
		if _steam == null:
			_steam = Steam.new()
			add_child(_steam)
			move_child(_steam, _eye_top.get_index())
			_steam.layout()
		RenderingServer.frame_pre_draw.connect(_steam.refresh)
	else:
		RenderingServer.frame_pre_draw.disconnect(_steam.refresh)
	_steam.refresh()


func _ready() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	var black := ColorRect.new()
	black.color = Color.BLACK
	black.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(black)
	black.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_background = _texture_node(self)
	_previous = _texture_node(self)
	_layers = Control.new()
	_layers.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(_layers)
	_layers.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_eye_top = _texture_node(self)
	_eye_bottom = _texture_node(self)
	_fade = ColorRect.new()
	_fade.color = Color(0, 0, 0, 0)
	_fade.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(_fade)
	_fade.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	resized.connect(_layout)


func apply(command: String, args: Dictionary, asset: Dictionary, catalog, wait_for_end: bool, source: String = "") -> Dictionary:
	# JSON numbers arrive as floats. Only the six numeric OT source slots
	# are the same keys as the physical stage's integer indices.
	if source == "OT" and command in ["stage.sprite_show","stage.layer_show","stage.cutin",
			"stage.sprite_place","stage.sprite_move","stage.sprite_z","stage.sprite_remove","stage.layer_remove"]:
		var index: Variant = args.get("slot")
		if index is float and index >= 0.0 and index <= 5.0 and index == floorf(index):
			args = args.duplicate()
			args["slot"] = int(index)
	# Legacy stage work carries no verified phase-2 spare ownership. A later
	# phase-2 scene must establish its own independent context explicitly.
	if command in ["stage.background","background.draw"] and args.get("if_background_blank",false) and not _background_data.is_empty():
		# A fallback no-op has not changed a page; keep exact predecessor owner
		# until any real legacy visual write takes over.
		return _ok("retained")
	if _ot_approx_host != null and _ot_approx_host.active():
		# A missing legacy texture must not destroy a visible approximate owner.
		if command in ["stage.background","background.draw","background.prepare"] and _background_texture(asset,catalog) == null:
			_ot_approx_host.abandon_pair()
			return _failed("background_decode_failed")
		if command in ["stage.sprite_show","stage.layer_show","stage.cutin"] and catalog.texture(asset) == null:
			_ot_approx_host.abandon_pair()
			return _failed("sprite_decode_failed")
		_ot_approx_host.release_for_legacy()
	if not _ot_visual_scope.is_empty():
		_ot_visual_scope = {}
	match command:
		"stage.background", "background.draw":
			if args.get("if_background_blank", false) and not _background_data.is_empty():
				return _ok("retained")
			if not _set_background(asset, args, catalog):
				return _failed("background_decode_failed")
		"background.prepare":
			if catalog.texture(asset) == null:
				return _failed("background_decode_failed")
			_pending_background = {"asset": asset, "args": args}
		"transition.cross":
			if not _cross(args, catalog):
				return _failed("transition_missing_prepared_background")
			if wait_for_end:
				await wait_transition()
		"stage.sprite_show", "stage.layer_show", "stage.cutin":
			if source == "OT" and command == "stage.sprite_show" and args.get("operation") in ["chr_add","chr_expr"]:
				args = _ot_portrait_frame(args,asset)
			if not _show_sprite(command, args, asset, catalog):
				return _failed("sprite_decode_failed")
		"stage.sprite_place", "stage.sprite_move":
			var name := str(args.get("slot", 0))
			_move_sprite(name, args, command == "stage.sprite_move")
			if wait_for_end:
				await _wait_tween(name)
		"stage.sprite_z":
			var name := str(args.get("slot", 0))
			if _sprite_data.has(name):
				_sprite_data[name]["z"] = args.get("z", 0)
				_sort_layers()
		"stage.sprite_remove", "stage.layer_remove":
			var slots: Array = _sprite_data.keys() if args.get("all", false) else [str(args.get("slot", 0))]
			for name: String in slots:
				_remove_sprite(name, float(args.get("duration_ms", 0)) / 1000.0)
			if wait_for_end:
				for name: String in slots:
					await _wait_tween(name)
		"stage.fade":
			_fade_black(args)
			if wait_for_end:
				await _wait_tween(FADE_SLOT)
		_:
			return _failed("visual_action_unsupported")
	return _ok("complete" if wait_for_end else "submitted")


func _process(delta: float) -> void:
	# Advance source background tasks independently from one-shot cross tweens;
	# freezing the stage also freezes the serializable local phase.
	if not _paused and _chapter01 != null:
		_chapter01.tick(delta)
		_chapter01.advance_opening_haze(delta)
	if not _paused and _ot_approx_host != null:
		_ot_approx_host.tick(delta)

	if not _paused:
		var step := maxf(0.0, delta * 1000.0)
		_np_legacy_clock += step
		if not _np_legacy_wave.is_empty():
			NpWave.tick(_np_legacy_wave, _background.material, step)


func bind_np_legacy_wave() -> void:
	_np_legacy_wave = {"phase": 0, "fraction_ms": 0.0, "speed": 1}
	_background_data.args["np_legacy_wave"] = true
	_background.material = NpWave.material_for(_background.texture, 0)


func set_np_legacy_film_clear() -> void:
	_kill(FADE_SLOT)
	_fade.color.a = 0.0


func animate_np_legacy_film(alpha: float, duration_ms: float, active: Callable) -> bool:
	_kill(FADE_SLOT)
	await get_tree().process_frame
	var started := _np_legacy_clock
	var from := _fade.color.a
	while active.call() and _np_legacy_clock - started < duration_ms:
		await get_tree().process_frame
		if active.call():
			var progress := clampf((_np_legacy_clock - started) / duration_ms, 0.0, 1.0)
			_fade.color.a = roundf(lerpf(from, alpha, progress) * 256.0) / 256.0
	return active.call()


func retire_np_legacy_wave() -> void:
	if _np_legacy_wave.is_empty():
		return
	_np_legacy_wave.clear()
	_background_data.get("args", {}).erase("np_legacy_wave")
	_background.material = null


func _texture_node(parent: Node) -> TextureRect:
	var node := TextureRect.new()
	node.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	node.stretch_mode = TextureRect.STRETCH_SCALE
	node.mouse_filter = MOUSE_FILTER_IGNORE
	parent.add_child(node)
	return node


func transition_raster_size(native_size: Vector2i, full_page := false) -> Vector2i:
	if not is_inside_tree():
		return native_size
	if full_page and native_size == Vector2i(HD.PC) and HD.wide(size):
		return HD.page_raster(self)
	var canvas := Vector2(native_size)
	var box := _scaled_rect(Rect2(Vector2.ZERO, canvas), canvas)
	var density := HD.Frame.density(self)
	var physical := box.size * density / canvas
	# Bound the two page renders even when the player uses a large display.
	var factor := clampf(minf(physical.x, physical.y), 1.0, 2.4)
	return Vector2i((canvas * factor).round())


func _set_background(asset: Dictionary, args: Dictionary, catalog) -> bool:
	var texture := _background_texture(asset, catalog)
	if texture == null:
		return false
	retire_np_legacy_wave()
	_event_target(_background)
	_background.texture = texture
	_background_data = {"asset": asset, "args": args.duplicate(true)}
	_layout_background(_background, _background_data)
	if _chapter01 != null or args.has("source_noise") or args.has("source_haze"):
		_chapter_visual().paint_noise(_background, args, catalog)
	if args.get("source_native_background_clip")==true:
		_update_sprite_clip(_background,_canvas(args))
	if _ot_approx_host != null:
		_ot_approx_host.background_relaid()
	_event_target(_background,asset,args)
	return true


func _background_texture(asset: Dictionary, catalog) -> Texture2D:
	return _chapter_visual().solid(asset) if asset.has("solid_color") else catalog.texture(asset)


func apply_chapter01(args: Dictionary, catalog, picture_scope: Dictionary = {}) -> Dictionary:
	if _ot_approx_host != null:
		_ot_approx_host.release_for_legacy()
	_ot_visual_scope = {}
	return await _chapter_visual().apply(args, catalog, {}, false, picture_scope)


func apply_ot_visual(args: Dictionary, catalog, bindings: Dictionary, location: Dictionary = {}) -> Dictionary:
	if _ot_approx_host != null:
		_ot_approx_host.release_for_legacy()
	# Authorization is established in Presentation's exact per-action capability
	# lookup. This is the second, stateful guard against unresolved predecessor
	# group inheritance. Do not use implicit capture for a late pending edit.
	var scope := {"source": location.get("source"), "scene": location.get("scene"), "visit_id": location.get("visit_id")}
	if scope.source != "OT" or not scope.scene is String or not scope.visit_id is String or scope.visit_id.is_empty():
		return _failed("ot_stage_scope_reference_missing")
	if scope != _ot_visual_scope:
		var op: String = args.get("op", "")
		var independent: bool = op == "copy" or (op in ["shot", "prepare"] and args.get("clear") == true)
		if not independent:
			return _failed("ot_stage_scope_inherited_spare_unproved")
		if not _chapter_visual().new_common_scope():
			return _failed("ot_stage_scope_inherited_motion_unproved")
	# Only the two exact source white wrappers carry proof of the live
	# opening cross replacement; every other unresolved overlap is rejected.
	RouteCrossGuard.complete_before_white(self,args,location)
	var receipt: Dictionary = await _chapter_visual().apply(args, catalog, bindings, true)
	if receipt.get("ok") == true:
		_ot_visual_scope = scope
		RouteCrossGuard.mark_opening_transition(self,args,location)
	return receipt


func ot_post_choice_admission(location:Dictionary)->Dictionary:
	return {} if _ot_approx_host==null else _ot_approx_host.post_choice_admission(location)

func await_ot_post_choice_background(catalog,location:Dictionary,source_flags:Dictionary,admission:Dictionary)->Dictionary:
	if _ot_approx_host==null:
		return {"ok":false,"status":"ot_post_choice_live_background_owner_unbound"}
	return await _ot_approx_host.await_post_choice_background(location,source_flags,catalog,admission)


func apply_ot_approx(row: Dictionary, catalog, location: Dictionary, source_flags: Dictionary) -> Dictionary:
	# Snapshot only the current visual state; game/control/profile state stays
	# in Session. A failed compound visual row cannot suppress legacy fallback.
	var before: Dictionary = snapshot()
	if _ot_approx_host == null:
		if row.has("paired_shot_id"):
			return {"ok":true,"status":"ot_stage_approx_fallback","program_id":row.id,"reason":"approx_pair_shot_receipt_missing"}
		if row.has("_paired_wait_id") and not ApproxStageHost.prior_ok(self,row,location,catalog):
			return {"ok":true,"status":"ot_stage_approx_fallback","program_id":row.id,"reason":"approx_pair_prior_unproved"}
		_ot_approx_host = ApproxStageHost.new(self)
	var result: Dictionary = await _ot_approx_host.run(row,location,source_flags,catalog)
	if result.get("status") == "ot_stage_approx_fallback" and snapshot() != before:
		# Keep the source receipt chain incomplete and restore the last visible
		# Stage checkpoint; the baseline action can then take over. Clock/raster
		# restoration is explicitly approximate where native parity is unknown.
		clear()
		restore(before,catalog)
		result["rollback_grade"] = "visible_stage_checkpoint_restored" if snapshot() == before else "visible_stage_restored_approximate_metadata"
	return result


func chapter01_tween(name: String, after_first_draw := false) -> Tween:
	return _tween(name, {}, after_first_draw)


func _chapter_visual() -> Chapter01:
	if _chapter01 == null:
		_chapter01 = Chapter01.new(self)
	return _chapter01


func _layout_background(node: TextureRect, entry: Dictionary) -> void:
	HD.steady(node)
	if node.texture == null:
		return
	var args: Dictionary = entry.get("args", {})
	if args.get("source_native_background_clip")==true:
		_update_sprite_clip(node,_canvas(args))
	elif node.material is ShaderMaterial and node.material.shader==_canvas_clip_shader:
		node.material=null
	var asset: Dictionary = entry.get("asset", {})
	var declared := _vector(asset.get("geometry", {}).get("native_size"), node.texture.get_size())
	var rect := Rect2(Vector2.ZERO, declared)
	var canvas := declared.max(Vector2.ONE)
	if args.has("rect"):
		rect = _decode_rect(args.rect)
		canvas = _canvas(args)
	var wide := HD.wide(size)
	if wide and canvas == HD.DEVICE:
		var device := HD.device(size)
		var zoom := device.size / HD.DEVICE
		HD.place(node, Rect2(device.position + rect.position * zoom, rect.size * zoom))
	elif wide and not args.has("rect") and not HD.family(HD.key(asset)).is_empty() \
			and not asset.get("geometry", {}).has("native_size"):
		HD.place(node, _scaled_rect(HD.still(asset, declared), HD.PC))
	elif wide and (canvas == HD.PC or (not args.has("rect") and not HD.family(HD.key(asset)).is_empty())):
		HD.place(node, _scaled_rect(HD.backdrop(asset, rect), HD.PC))
	else:
		HD.place(node, _scaled_rect(rect, canvas))
	HD.sample(node, asset, wide)
	HD.matte(node, wide and node.get_rect().is_equal_approx(HD.safe(size))
			and not args.get("clip_to_canvas", false) and not asset.has("solid_color"))


func _cross(args: Dictionary, catalog) -> bool:
	if _pending_background.is_empty():
		return false
	_kill(TRANSITION_SLOT)
	var incoming := _pending_background
	_pending_background = {}
	_previous.texture = _background.texture
	_previous_data = _background_data
	_layout_background(_previous, _previous_data)
	_previous.position = _background.position
	_previous.size = _background.size
	_previous.modulate.a = 1.0
	if not _set_background(incoming.asset, incoming.args, catalog):
		_drop_previous()
		return false
	var duration := float(args.get("duration_ms", 0)) / 1000.0
	if _previous.texture != null and duration > 0.0:
		_fade_previous(duration)
	else:
		_drop_previous()
	return true


func _fade_previous(duration: float) -> void:
	var tween := _tween(TRANSITION_SLOT, {"duration": duration})
	tween.tween_property(_previous, "modulate:a", 0.0, duration)
	tween.tween_callback(_drop_previous)


func _show_sprite(command: String, args: Dictionary, asset: Dictionary, catalog) -> bool:
	var color_word := MappedPortrait.view_word(asset)
	var texture: Texture2D = catalog.texture(asset, {"pc_five_canvas_filter":true}) if color_word > 0 else catalog.texture(asset)
	if texture == null:
		return false
	var key := str(args.get("slot", 0))
	var canvas := _canvas(args)
	var rect := _decode_rect(args.get("rect", []))
	if rect.size == Vector2.ZERO:
		var geometry: Dictionary = asset.get("geometry", {})
		var origin := _vector(geometry.get("native_origin"), Vector2.ZERO)
		var logical_size := _vector(geometry.get("native_size"), texture.get_size())
		rect = Rect2(origin, logical_size)
	# An expression swaps the texture of an existing sprite in the same slot.
	if args.get("operation") == "chr_expr" and _sprite_nodes.has(key):
		var current: Dictionary = _sprite_data[key]
		if args.get("preserve_position", true):
			# Invert the same centered projection used by the existing slot.
			# Scaling each axis by the view size slides off-centre actors.
			var frame := _scaled_rect(Rect2(Vector2.ZERO, canvas), canvas)
			if frame.has_area():
				rect.position = (_sprite_nodes[key].position - frame.position) * canvas / frame.size
			if canvas == Vector2(1440,1080) and args.get("clip_to_canvas",false) and _ot_projected_portrait(current):
				var scale_factor := minf(size.x/canvas.x,size.y/canvas.y)
				if scale_factor > 0.0:
					rect.position = (_sprite_nodes[key].position-(size-canvas*scale_factor)*0.5)/scale_factor
					# Expression canvases can have different amounts of transparent
					# padding. Preserve the visible page's bottom and horizontal centre.
					var old_size := _decode_rect(current.rect).size
					if args.has("rect") and absf(rect.position.y + old_size.y - 1080.0) < 0.01:
						rect.position += (old_size - rect.size) * Vector2(0.5, 1.0)
			if not args.has("rect"):
				rect.size = _decode_rect(current.rect).size
	var node: TextureRect = _sprite_nodes.get(key)
	_kill(key)
	if node == null:
		node = _texture_node(_layers)
		_sprite_nodes[key] = node
	var previous := PortraitHooks.Pages.previous(node)
	if previous.is_empty():
		previous = _portrait_transfer.get(key,{})
	PortraitHooks.Pages.cancel(node)
	_event_target(node)
	node.texture = texture
	node.modulate.a = clampf(float(args.get("opacity", 1.0)), 0.0, 1.0)
	var depth := int(args.get("z", 10 if command != "stage.cutin" else 30))
	_sprite_data[key] = {
		"asset": asset, "rect": _encode_rect(rect), "canvas": [canvas.x, canvas.y], "z": depth,
	}
	if args.get("clip_to_canvas", false):
		_sprite_data[key]["clip_to_canvas"] = true
	elif node.material is ShaderMaterial and node.material.shader == _canvas_clip_shader:
		node.material = null
	_sort_layers()
	_layout_sprite(key)
	_actor_target(node,asset,key,previous)
	_event_target(node,asset,args)
	var duration := float(args.get("duration_ms", 0)) / 1000.0
	if duration > 0 and args.get("fade_in", false):
		var target := node.modulate.a
		if previous.is_empty() or PortraitHooks.classify(self,previous,node,asset) != "pose":
			node.modulate.a = 0.0
		_fade_sprite(key, target, duration)
	return true


func _sort_layers() -> void:
	# Keep draw order local to this stage so story controls and movies stay above it.
	var keys := _sprite_nodes.keys()
	keys.sort_custom(func(left: String, right: String) -> bool:
		var a: int = int(_sprite_data[left].z)
		var b: int = int(_sprite_data[right].z)
		return a < b if a != b else _sprite_nodes[left].get_index() < _sprite_nodes[right].get_index()
	)
	for index in keys.size():
		_layers.move_child(_sprite_nodes[keys[index]], index)


func _move_sprite(key: String, args: Dictionary, animated: bool) -> void:
	if not _sprite_data.has(key):
		return
	var data: Dictionary = _sprite_data[key]
	var canvas := _vector(data.get("canvas"), DESIGN_SIZE)
	var target := _vector(args.get("position"), Vector2.ZERO) * canvas / _canvas(args)
	if _canvas(args) == Vector2(1920,1080) and _ot_projected_portrait(data):
		target = _vector(args.get("position"),Vector2.ZERO) - Vector2(240,0)
	var rect := _decode_rect(data.rect)
	var from: Vector2 = data.get("source_position", rect.position)
	rect.position = target
	data.rect = _encode_rect(rect)
	_kill(key)
	var duration := float(args.get("duration_ms", 0)) / 1000.0
	if animated and duration > 0.0:
		var spec := {"kind": "move", "target": [target.x, target.y], "duration": duration}
		var tween := _tween(key, spec)
		# Switching to wide mode midway through an unclipped 4:3 move also
		# has to retain the source-space target and the current phase.
		data["source_position"] = from
		tween.tween_method(_set_source_position.bind(key), from, target, duration)
		tween.tween_callback(func() -> void: data.erase("source_position"))
	else:
		data.erase("source_position")
		_layout_sprite(key)


func _set_source_position(point: Vector2, key: String) -> void:
	_sprite_data[key]["source_position"] = point
	_layout_sprite(key)


func _remove_sprite(key: String, duration: float) -> void:
	if not _sprite_nodes.has(key):
		return
	_kill(key)
	if duration > 0.0:
		_fade_sprite(key, 0.0, duration, true)
	else:
		_destroy_sprite(key)


func _fade_sprite(key: String, alpha: float, duration: float, remove := false) -> void:
	var node: TextureRect = _sprite_nodes[key]
	var spec := {"kind": "alpha", "target": alpha, "remove": remove, "duration": duration}
	var tween := _tween(key, spec)
	tween.tween_property(node, "modulate:a", alpha, duration)
	if remove:
		tween.tween_callback(_destroy_sprite.bind(key))


func _destroy_sprite(key: String) -> void:
	var node: TextureRect = _sprite_nodes.get(key)
	if node != null:
		PortraitHooks.drop(node)
		_event_target(node)
		node.hide()
		node.queue_free()
	_sprite_nodes.erase(key)
	_sprite_data.erase(key)


func _fade_black(args: Dictionary) -> void:
	_kill(FADE_SLOT)
	var times: Array = args.get("phase_ms", [])
	var duration := float(args.get("duration_ms", 0)) / 1000.0
	if args.get("mode") == "black_pulse":
		var first := float(times[0]) / 1000.0 if times.size() > 0 else duration * 0.5
		var second := float(times[1]) / 1000.0 if times.size() > 1 else duration * 0.5
		_fade_timeline([{"alpha": 1.0, "duration": first}, {"alpha": 0.0, "duration": second}])
	else:
		_fade_timeline([{"alpha": 0.0 if args.get("direction") == "in" else 1.0, "duration": duration}])


func _fade_timeline(phases: Array) -> void:
	var tween := _tween(FADE_SLOT, {"phases": phases})
	for phase: Dictionary in phases:
		tween.tween_property(_fade, "color:a", float(phase.alpha), float(phase.duration))


func wait_transition() -> void:
	await _wait_tween(TRANSITION_SLOT)


func settle_transition() -> void:
	_kill(TRANSITION_SLOT)
	_drop_previous()
	_pending_background = {}


func show_eyecatch(texture: Texture2D, asset: Dictionary, duration := 9.0 / 60.0, from := 0.0) -> bool:
	if texture == null:
		return false
	_kill(EYE_SLOT)
	_eye_asset = asset
	var split := texture.get_height() * 0.5
	for node: TextureRect in [_eye_top, _eye_bottom]:
		var atlas := AtlasTexture.new()
		atlas.atlas = texture
		atlas.region = Rect2(0, 0 if node == _eye_top else split, texture.get_width(), split)
		atlas.filter_clip = true
		node.texture = atlas
	_layout_eye(from)
	if duration > 0.0 and from < 1.0:
		_tween(EYE_SLOT, {"duration": duration}).tween_method(_layout_eye, from, 1.0, duration)
	return true


func wait_eyecatch() -> void:
	await _wait_tween(EYE_SLOT)


func close_eyecatch() -> void:
	_kill(EYE_SLOT)
	_eye_top.texture = null
	_eye_bottom.texture = null
	_eye_asset = {}


func _layout_eye(amount: float) -> void:
	_eye_amount = amount
	if _eye_top.texture == null:
		return
	var canvas := Vector2(960, 544)
	var top := _scaled_rect(Rect2(0, lerpf(-272.0, 0.0, amount), 960, 272), canvas)
	var bottom := _scaled_rect(Rect2(0, lerpf(544.0, 272.0, amount), 960, 272), canvas)
	_eye_top.position = top.position
	_eye_top.size = top.size
	_eye_bottom.position = bottom.position
	_eye_bottom.size = bottom.size


func _drop_previous() -> void:
	HD.Sampling.request(_previous, false)
	HD.matte(_previous, false)
	_previous.texture = null
	_previous_data = {}


func _wait_tween(name: String) -> void:
	var tween: Tween = _tweens.get(name)
	while tween != null and tween.is_valid():
		await get_tree().process_frame


func _tween(name: String, spec: Dictionary, after_first_draw := false) -> Tween:
	var result := create_tween()
	_tweens[name] = result
	_motion_specs[name] = spec
	if after_first_draw:
		_tweens_waiting_for_draw[result] = true
		transition_draw_signal().connect(_start_drawn_tween.bind(result), CONNECT_ONE_SHOT)
	if _paused or after_first_draw:
		result.pause()
	return result


func transition_draw_signal() -> Signal:
	if DisplayServer.get_name() == "headless":
		return get_tree().process_frame
	return RenderingServer.frame_post_draw


func _start_drawn_tween(tween: Tween) -> void:
	_tweens_waiting_for_draw.erase(tween)
	if tween.is_valid() and not _paused:
		tween.play()


func _kill(name: String) -> void:
	var tween: Tween = _tweens.get(name)
	if tween != null:
		_tweens_waiting_for_draw.erase(tween)
		tween.kill()
	_tweens.erase(name)
	_motion_specs.erase(name)


func set_paused(paused: bool) -> void:
	if paused == _paused:
		return
	_paused = paused
	for tween: Tween in _tweens.values():
		if tween.is_valid():
			if paused:
				tween.pause()
			elif not _tweens_waiting_for_draw.has(tween):
				tween.play()


func _layout() -> void:
	if _steam != null:
		_steam.layout()
	_layout_background(_background, _background_data)
	_layout_background(_previous, _previous_data)
	_layout_eye(_eye_amount)
	for key: String in _sprite_nodes:
		_layout_sprite(key)
	if _chapter01 != null:
		_chapter01.layout()
	if _ot_approx_host != null:
		_ot_approx_host.layout_reset()


func _layout_sprite(key: String) -> void:
	var data: Dictionary = _sprite_data[key]
	var canvas := _vector(data.canvas, DESIGN_SIZE)
	var native_rect := _decode_rect(data.rect)
	native_rect.position = data.get("source_position", native_rect.position)
	var box := _scaled_rect(native_rect, canvas)
	var node: TextureRect = _sprite_nodes[key]
	node.position = box.position
	node.size = box.size
	var asset: Dictionary = data.get("asset", {})
	_layout_otr_actor_transform(node, asset, native_rect.size, box.size)
	var color_word := MappedPortrait.view_word(asset) if node.texture is MappedPortrait else 0
	if data.get("clip_to_canvas", false) or color_word > 0:
		_update_sprite_clip(node, canvas, data.get("clip_to_canvas", false), color_word)
	elif node.material is ShaderMaterial and node.material.shader == _canvas_clip_shader:
		node.material = null


func _layout_otr_actor_transform(node: TextureRect, asset: Dictionary, native_size: Vector2, drawn_size: Vector2) -> void:
	var motion: Variant = asset.get("otr_actor_transform")
	if motion is Dictionary and str(asset.get("asset_key", "")).begins_with("OTR:chr.lpk:") \
			and native_size.x > 0.0 and native_size.y > 0.0:
		var pivot: Variant = motion.get("pivot")
		var zoom: Variant = motion.get("zoom")
		var tick: Variant = motion.get("rotation_tick")
		if pivot is Array and pivot.size() == 2 and _finite_motion_number(pivot[0]) and _finite_motion_number(pivot[1]) \
				and _finite_motion_number(zoom) and zoom > 0.0 and _finite_motion_number(tick) and tick == floorf(float(tick)):
			node.pivot_offset = (_vector(pivot, Vector2.ZERO) / native_size) * drawn_size
			node.scale = Vector2.ONE * float(zoom)
			node.rotation = -TAU * fmod(float(tick), 512.0) / 512.0
			node.set_meta(&"otr_actor_transform", true)
			return
	if node.has_meta(&"otr_actor_transform"):
		node.pivot_offset = Vector2.ZERO
		node.scale = Vector2.ONE
		node.rotation = 0.0
		node.remove_meta(&"otr_actor_transform")


func _finite_motion_number(value: Variant) -> bool:
	return (value is int or value is float) and is_finite(float(value))


func _update_sprite_clip(node: TextureRect, canvas: Vector2, clip_on := true, color_word := 0) -> void:
	var material := node.material as ShaderMaterial
	if material == null or material.shader != _canvas_clip_shader:
		if _canvas_clip_shader == null:
			_canvas_clip_shader = CANVAS_CLIP_SHADER
		material = ShaderMaterial.new()
		material.shader = _canvas_clip_shader
		node.material = material
	var bounds := _scaled_rect(Rect2(Vector2.ZERO, canvas), canvas)
	if HD.wide(size):
		if node == _background or node == _previous:
			bounds = Rect2(Vector2.ZERO, size)
		elif clip_on and is_equal_approx(canvas.aspect(), HD.PC.aspect()):
			bounds = HD.actor_clip(bounds, node.get_rect(), size.x)
	var transform := get_global_transform()
	var first := transform * bounds.position
	var last := transform * bounds.end
	material.set_shader_parameter("clip_bounds", Vector4(first.x, first.y, last.x, last.y))
	material.set_shader_parameter("clip_on", clip_on)
	material.set_shader_parameter("pc_color_word", color_word)


func snapshot() -> Dictionary:
	var layers := {}
	for key: String in _sprite_data:
		var entry: Dictionary = _sprite_data[key].duplicate(true)
		entry.erase("source_position")
		var node: TextureRect = _sprite_nodes[key]
		var canvas := _vector(entry.canvas, DESIGN_SIZE)
		# The transition owner compares both pages exactly, including the
		# source-space floats in old saves. Inverting a placed sprite through
		# a new aspect ratio can change its last bit. Only invert components
		# moved in display space by another owner (e.g. an Aya transition).
		var native_rect := _decode_rect(entry.rect)
		native_rect.position = _sprite_data[key].get("source_position", native_rect.position)
		var placed := _scaled_rect(native_rect, canvas)
		if not node.get_rect().is_equal_approx(placed):
			var frame := _scaled_rect(Rect2(Vector2.ZERO, canvas), canvas)
			if frame.has_area():
				var factor := frame.size.x / canvas.x
				if not node.position.is_equal_approx(placed.position):
					native_rect.position = (node.position - frame.position) / factor
				if not node.size.is_equal_approx(placed.size):
					native_rect.size = node.size / factor
		entry.rect = _encode_rect(native_rect)
		entry["opacity"] = node.modulate.a
		var motion := _remaining_motion(key)
		if not motion.is_empty():
			entry["motion"] = motion
		layers[key] = entry
	var state := {
		"background": _background_data.duplicate(true), "pending_background": _pending_background.duplicate(true),
		"previous_background": _previous_data.duplicate(true), "previous_alpha": _previous.modulate.a,
		"previous_motion": _remaining_motion(TRANSITION_SLOT), "fade_motion": _remaining_motion(FADE_SLOT),
		"layers": layers, "black_alpha": _fade.color.a, "eye_asset": _eye_asset.duplicate(true),
		"eye_amount": _eye_amount, "eye_motion": _remaining_motion(EYE_SLOT),
	}
	if _chapter01 != null:
		state["chapter01"] = _chapter01.snapshot()
	if not _ot_visual_scope.is_empty():
		state["ot_stage_scope"] = _ot_visual_scope.duplicate(true)
	if _ot_approx_host != null and _ot_approx_host.active() and _ot_approx_host.scope == _ot_visual_scope:
		state["ot_approx_stage"] = _ot_approx_host.snapshot()
	elif _ot_approx_host != null:
		var selector: Dictionary = _ot_approx_host.dynamic_selector.snapshot()
		if not selector.get("choices",{}).is_empty():
			state["ot_dynamic_selector"] = selector
	return state


func _remaining_motion(name: String) -> Dictionary:
	var tween: Tween = _tweens.get(name)
	if tween == null or not tween.is_valid() or not _motion_specs.has(name):
		return {}
	var time := tween.get_total_elapsed_time()
	var result: Dictionary = _motion_specs[name].duplicate(true)
	if result.has("phases"):
		var remaining := []
		for phase: Dictionary in result.phases:
			var duration := float(phase.duration)
			if duration > time:
				phase.duration = duration - time
				remaining.append(phase)
			time = maxf(0.0, time - duration)
		return {"phases": remaining} if not remaining.is_empty() else {}
	result.duration = maxf(0.0, float(result.duration) - time)
	return result if result.duration > 0.0 else {}


func restore(value: Dictionary, catalog, source_reference: Dictionary = {}) -> void:
	value = _verified_legacy_alias(value,source_reference)
	value = catalog.restore_miy_stage(value, source_reference)
	value = catalog.prepare_platform_stage_restore(value, source_reference.get("source", ""))
	_ot_visual_scope = value.get("ot_stage_scope", {}).duplicate(true)
	var background: Dictionary = value.get("background", {})
	var ot_saved: bool = _ot_visual_scope.get("source") == "OT"
	if not background.is_empty():
		var asset: Dictionary = Pictures.restore_legacy(catalog, background.asset, ["background_image"]) if ot_saved else background.asset
		if _set_background(asset, background.args, catalog) and background.args.get("np_legacy_wave") == true:
			bind_np_legacy_wave()
	_pending_background = value.get("pending_background", {}).duplicate(true)
	_previous_data = value.get("previous_background", {}).duplicate(true)
	if not _previous_data.is_empty():
		_previous.texture = _background_texture(_previous_data.asset, catalog)
		_previous.modulate.a = float(value.get("previous_alpha", 0.0))
		_layout_background(_previous, _previous_data)
		var previous_motion: Dictionary = value.get("previous_motion", {})
		if not previous_motion.is_empty():
			_fade_previous(float(previous_motion.duration))
	var layers: Dictionary = value.get("layers", {})
	for key: String in layers:
		var layer: Dictionary = layers[key]
		var args := {"rect": layer.rect, "canvas": layer.canvas, "z": layer.z, "slot": key, "opacity": layer.get("opacity", 1.0)}
		if layer.get("clip_to_canvas", false):
			args["clip_to_canvas"] = true
		var asset: Dictionary = Pictures.restore_legacy(catalog, layer.asset, ["character_image"]) if ot_saved \
			else catalog.restore_scoped_actor_layer(layer.asset, layer, source_reference)
		var portrait_source: String = "OT" if ot_saved else source_reference.get("source", "")
		asset = catalog.restore_retired_portrait_recipe(asset, portrait_source)
		asset = catalog.restore_product_actor(asset, layer, source_reference, key)
		if not ot_saved and portrait_source == "OT" and not layer.has("motion") and not layer.has("source_position"):
			args = _ot_portrait_frame(args,asset)
		if _show_sprite("stage.sprite_show", args, asset, catalog):
			_restore_sprite_motion(key, layer)
	var eye: Dictionary = value.get("eye_asset", {})
	if not eye.is_empty():
		var eye_motion: Dictionary = value.get("eye_motion", {})
		show_eyecatch(catalog.texture(eye), eye, float(eye_motion.get("duration", 0.0)), float(value.get("eye_amount", 1.0)))
	_fade.color.a = float(value.get("black_alpha", 0.0))
	var fade_motion: Dictionary = value.get("fade_motion", {})
	if not fade_motion.is_empty():
		_fade_timeline(fade_motion.phases)
	if value.has("chapter01"):
		_chapter_visual().restore(value["chapter01"], catalog)
	var saved_approx: Dictionary = value.get("ot_approx_stage", {})
	var approx_scope: Dictionary = saved_approx.get("scope", {})
	var selector: Dictionary = value.get("ot_dynamic_selector", {})
	# Older bookmarks can retain a previous approximate owner after a strict
	# entry has taken its physical pages. Restore the current strict pages
	# and keep the source's chooser history without reviving the old renderer.
	var retired_approx: bool = ot_saved and saved_approx.get("schema") == "wingless-ot-approx-stage-state/1" \
		and approx_scope.get("source") == "OT" \
		and approx_scope != _ot_visual_scope and value.has("chapter01") \
		and source_reference.get("source") == "OT" and source_reference.get("scene") == _ot_visual_scope.get("scene") \
		and source_reference.get("visit_id") == _ot_visual_scope.get("visit_id")
	if retired_approx:
		selector = saved_approx.get("dynamic_selector", selector)
	elif value.has("ot_approx_stage"):
		if _ot_approx_host == null:
			_ot_approx_host = ApproxStageHost.new(self)
		if not _ot_approx_host.restore(saved_approx,catalog):
			_ot_approx_host.reset()
			_ot_visual_scope = {}
		else:
			_ot_approx_host.repair_amulet_bookmark(source_reference)
	# A repaired legacy front has no transition host to repaint its processing
	# word. Use the normal effect renderer on this surface only. Do not start
	# a transition, create a hidden source page or resume a script here.
	var bridge_monochrome: bool = ot_saved and not value.has("ot_approx_stage") and source_reference.get("source") == "OT" \
			and source_reference.get("scene") == "s01_14j1.sob" and source_reference.get("step") == "line-154" \
			and _ot_visual_scope.get("scene") == source_reference.scene and _ot_visual_scope.get("visit_id") == source_reference.get("visit_id") \
			and _background_data.get("asset",{}).get("asset_key") == "OT:PIC.LPK/bg30a.elg" \
			and _background_data.asset.get("image_selection_request",{}).get("site") == 6896 \
			and _background_data.get("args",{}).get("ot_approx_bg_effects",{}).get("processing_word") == 1
	if bridge_monochrome or (not ot_saved and not value.has("ot_approx_stage") \
			and preload("res://formal/chapter_entry/ot_background.gd").carried_monochrome(_background_data, source_reference)):
		if _ot_approx_host == null:
			_ot_approx_host = ApproxStageHost.new(self)
		_ot_approx_host.effects.paint(_background,_background_data,catalog)
	if not selector.is_empty():
		if _ot_approx_host == null:
			_ot_approx_host = ApproxStageHost.new(self)
		if not _ot_approx_host.dynamic_selector.restore(selector):
			_ot_approx_host.dynamic_selector.reset()


func _restore_sprite_motion(key: String, layer: Dictionary) -> void:
	var motion: Dictionary = layer.get("motion", {})
	match motion.get("kind"):
		"move":
			_move_sprite(key, {"canvas": layer.canvas, "position": motion.target, "duration_ms": float(motion.duration) * 1000.0}, true)
		"alpha":
			_fade_sprite(key, float(motion.target), float(motion.duration), motion.remove)


func clear() -> void:
	retire_np_legacy_wave()
	if _ot_approx_host != null:
		_ot_approx_host.reset()
	_ot_visual_scope = {}
	close_eyecatch()
	if _chapter01 != null:
		_chapter01.clear()
	for key: String in _tweens.keys():
		_kill(key)
	for key: String in _sprite_nodes.keys():
		_destroy_sprite(key)
	_background_data = {}
	_pending_background = {}
	_event_target(_background)
	HD.steady(_background)
	HD.matte(_background, false)
	HD.Sampling.request(_background, false)
	_background.texture = null
	_background.material = null
	if _background.has_meta("source_haze"):
		_background.remove_meta("source_haze")
	_drop_previous()
	_fade.color.a = 0.0


func _canvas(args: Dictionary) -> Vector2:
	return _vector(args.get("canvas"), DESIGN_SIZE).max(Vector2.ONE)


func _vector(value: Variant, fallback: Vector2) -> Vector2:
	if value is Array and value.size() == 2 and value[0] != null and value[1] != null:
		return Vector2(float(value[0]), float(value[1]))
	return fallback


func _decode_rect(value: Variant) -> Rect2:
	if value is Array and value.size() == 4:
		return Rect2(float(value[0]), float(value[1]), float(value[2]), float(value[3]))
	return Rect2()


func _encode_rect(value: Rect2) -> Array:
	return [value.position.x, value.position.y, value.size.x, value.size.y]


func _scaled_rect(value: Rect2, canvas: Vector2) -> Rect2:
	# Fit the source canvas first, then apply its local coordinates to every layer.
	var factor := minf(size.x / canvas.x, size.y / canvas.y)
	if canvas == HD.DEVICE and HD.wide(size):
		factor = HD.device(size).size.x / canvas.x
	var offset := (size - canvas * factor) * 0.5
	return Rect2(offset + value.position * factor, value.size * factor)


func _ok(status: String) -> Dictionary:
	return {"ok": true, "status": status}


func _failed(status: String) -> Dictionary:
	return {"ok": false, "status": status}

func _event_target(node: TextureRect, asset: Dictionary = {}, args: Dictionary = {}) -> void:
	StoryEvents.display(self,node,asset,args)


var _portrait_transfer := {}


func _actor_target(node: TextureRect, asset: Dictionary, key: String, previous := {}) -> void:
	PortraitHooks.publish_rows(self,{key:{"node":node,"asset":asset}},
		{key:previous} if not previous.is_empty() else {},"stage",_canvas_clip_shader)


func _portrait_rows() -> Dictionary:
	var result := {}
	for key: String in _sprite_nodes:
		result[key] = {"node":_sprite_nodes[key],"asset":_sprite_data[key].asset}
	return result


# An older OT JSON command wrote numeric slot 0 under the key "0.0".
# Repair only the attested obsolete layer, after checking BOTH physical pages.
# Never rename decimal strings in a general save, or mutate the saved object.
const _OLD_STAGE_URI := "res://media/90/9031c245dd34c67cae5eddd6612f95a2f6cb3a94c14aeb2e83584a17547f8df0.png"
const _OLD_STAGE_OWNERS := {
	"HIY05G":[2380,26195,"portrait_set",[176,53],[372,547],0,0,{"base":"res://media/fb/fb5db4e52c06311a912c71049c874449225a9188414c065bd73798ee05e1d1ee.png","patch":"res://media/71/717d13b6878f359240165852369a46a15cbc98789c59c49dab5933f756d8281f.png"}],
	"HIY05H":[2824,26197,"portrait_pose",[176,53],[372,547],0,0,{"main":"res://media/69/69650ca60c60970dfb1d89ab4227046e1ff50d4d2ecea7c95c3320ab3acbd245.png"}],
	"HIY01M":[3292,26201,"portrait_set",[407,19],[388,581],1,1,{"main":"res://media/db/db191161ac4766b742c1896dacb946db6003320cd19ca708c4f665ab9b4fac37.png"}]
}


static func _stage_numbers(actual: Variant, expected: Array) -> bool:
	if not actual is Array or actual.size() != expected.size():
		return false
	for index: int in expected.size():
		var n: Variant = actual[index]
		if not (n is float or n is int) or not is_finite(n) or absf(float(n)-expected[index]) > 0.001:
			return false
	return true


static func _legacy_page_owner(page: Variant, live: Variant, assets: Dictionary) -> String:
	if not page is Dictionary or not page.get("slots") is Array or page.slots.size() != 6 or not live is Dictionary:
		return ""
	var slot: Variant = page.slots[0]
	if not slot is Dictionary or slot.get("occupied") != true or slot.get("alpha") != 255:
		return ""
	var code: Variant = slot.get("asset_key")
	if not _OLD_STAGE_OWNERS.has(code) or not assets.get(code) is Dictionary or not live.get("asset") is Dictionary:
		return ""
	var known: Array = _OLD_STAGE_OWNERS[code]
	var asset: Dictionary = live.asset.duplicate()
	var tint: Variant = asset.get("ot_portrait_effect_word",0)
	asset.erase("ot_portrait_effect_word")
	if asset != assets[code] or tint != known[5] or tint != slot.get("effect_word") \
			or slot.get("rank") != known[6] or live.get("z") != 20-int(known[6]) \
			or live.get("clip_to_canvas") != true or live.get("opacity") != 1.0 or live.has("motion") \
			or not _stage_numbers(live.get("canvas"),[800,600]) or not _stage_numbers(live.get("rect"),known[3]+known[4]) \
			or not _stage_numbers(slot.get("position"),known[3]) or not _stage_numbers(slot.get("native_size"),known[4]):
		return ""
	var q: Variant = asset.get("image_selection_request")
	var uri: String = "OT:CHR.LPK/"+String(code).to_lower()+".elg"
	if not q is Dictionary or q.get("source") != "OT" or q.get("scene") != "s02_13b.sob" \
			or q.get("asset_key") != uri or asset.get("asset_key") != uri or asset.get("ot_unified_picture") != true \
			or q.get("site") != known[0] or q.get("use_id") != known[1] or q.get("role") != known[2] \
			or asset.get("files") != known[7] or asset.get("operation") != ("replace_rgba" if code == "HIY05G" else "file"):
		return ""
	return code


static func _verified_legacy_alias(value: Dictionary, reference: Dictionary) -> Dictionary:
	if reference.get("source") != "OT" or reference.get("scene") != "s02_13b.sob" \
			or not reference.get("visit_id") is String or reference.visit_id.is_empty():
		return value
	var layers: Variant = value.get("layers")
	var chapter: Variant = value.get("chapter01")
	var approx: Variant = value.get("ot_approx_stage")
	var scope: Variant = value.get("ot_stage_scope")
	if not layers is Dictionary or not layers.get("0.0") is Dictionary or not chapter is Dictionary \
			or not approx is Dictionary or not scope is Dictionary or scope.get("source") != "OT" \
			or scope.get("scene") != reference.scene or scope.get("visit_id") != reference.visit_id \
			or approx.get("scope") != scope or approx.get("schema") != "wingless-ot-approx-stage-state/1":
		return value
	var old: Dictionary = layers["0.0"]
	var desc: Variant = old.get("asset")
	if not desc is Dictionary or desc.get("files") != {"main":_OLD_STAGE_URI} or desc.get("operation") != "file" \
			or not desc.get("geometry") is Dictionary or not _stage_numbers(desc.geometry.get("raster_size"),[744,1094]) \
			or desc.geometry.size() != 1 or desc.size() != 4 or desc.get("runtime_binding",false) != null \
			or old.size() != 5 or old.get("opacity") != 1.0 or old.get("z") != 11 \
			or not _stage_numbers(old.get("canvas"),[1920,1080]) or not _stage_numbers(old.get("rect"),[625,95,670,985]):
		return value
	var extras: Variant = approx.get("extra_layers")
	var model: Variant = approx.get("model")
	var pending: Variant = chapter.get("pending")
	if not extras is Array or extras.size() != 2 or not model is Dictionary or model.get("schema") != "ot-portrait-groups-model/1" \
			or not pending is Dictionary or not pending.get("layers") is Dictionary or pending.layers.get("0.0") != old \
			or chapter.get("prior") != {} or chapter.get("transition") != {} or not approx.get("transition") is Dictionary \
			or approx.transition.get("active") != {} or not approx.get("assets") is Dictionary \
			or model.get("publication_pending") != false or not model.get("physical") is Array or model.physical.size() != 2:
		return value
	var order: Variant = model.get("logical_to_physical")
	if order not in [[0,1],[1,0]] or model.get("visible_index") != order[0]:
		return value
	for page: Variant in extras:
		if not page is Dictionary or page.get("0.0") != old or page.has("0"):
			return value
	var front := _legacy_page_owner(model.physical[order[0]],layers.get("0"),approx.assets)
	var back := _legacy_page_owner(model.physical[order[1]],pending.layers.get("0"),approx.assets)
	if [front,back] not in [["HIY05H","HIY05G"],["HIY01M","HIY05H"]]:
		return value
	var clean := value.duplicate(true)
	clean.layers.erase("0.0")
	clean.chapter01.pending.layers.erase("0.0")
	for page: Dictionary in clean.ot_approx_stage.extra_layers:
		page.erase("0.0")
	return clean


# OT assets verified against native portrait bindings. Each entry is the raw
# file identity and size in the original 800×600 coordinate system. These
# particular sprites were laid out in a 1440×1080 playfield with 240 px wings.
const _OT_PORTRAIT_FRAMES := {"01eb603708046b5dc8960fc41addbed423f618bfa78730ca6f1a42f6a5d3519a":[267,498],
"02e1517e87ed79097c3c7254e3140f1f62991e57dd229d9b387fd92b74972070":[530,656],
"0442cf2effe2b1302a5afde7793146c15d8cac06474ee8b832ef1dec2f66e47d":[333,534],
"05d27b0c58dcdc0ce06b1308cdb147db17e36f189c0b4e310faff9b55c4264bf":[333,534],
"08f1389dbc47af9921b2ae9c37730d96790951575180472f0ba36827f541151d":[333,534],
"09d5ad053978696c06bc6bd5fe2d659fe7e76fbe1d90151c7d6d7e22f4861ff3":[330,509],
"0d794a56a7575510291c2be92611936b68cbc512aaadbd33513acc26bee8d044":[473,541],
"11e2df13091d5b23da22eb2dd13bd8eadaa7bb266d703dafed7b44b7d8cfa0fa":[444,542],
"1226dda465557b92a48deb42de5653871bcbd901bb44775126e722574082cc47":[444,542],
"1799ce396e213bb25ce850ef4660d76b82c09b4ab012c754bf56fb17279f2c5f":[333,534],
"1a08ed1bf5c6bcf73956b91cee19c5955a2edf08d9d7980cf9588df8f10073b0":[329,534],
"1a4857349ebfa7cfbeaead62e9b87fff6c173a15204d8541940fc30c5921d0f6":[449,648],
"1b4c4720dcd47b6dcec7f3286326929cfece0678c27973817e82aa87212df133":[316,527],
"1da0a9f351239883c794101d445839e9e306c90c6904ac710644586d8ff6bb37":[473,541],
"1e37cc838d632aecbc604968134eda716a14938b35e3e17e07fb81cc0f7bd9fe":[333,534],
"1fdb678682bab6014db3ac83b764b0f2ff9eab60a41025891bf8cb4aaf0f3d89":[372,547],
"23dfffb0512fdb270cc8714f0b8126dd1f5dfcbea92a62bb67417e8ffaa48c2a":[338,534],
"25762876d9d89baaca8a6c9b78599358df9af4734d5b63cfb8ac09690ac53b4e":[433,558],
"262cdabe744a50fdfc8972c0ed6f156e66b9eca01192cb2ce45cef3ab938122d":[329,534],
"2806bce2315ae28908763b3b857e7f81e980beabb288d650afda0eaef2084447":[362,577],
"283c75bdb5d9a1d53a54d858b99544c03aaca85b284b9689bfa96a624d016a0c":[333,534],
"28be870c56846017c0db2fdca1c7e9d93489b58871ac010deae2c93f74467a82":[394,547],
"2b85745ac621b0c9b027d6cd2b756709645f5a7d967d929b7b9b0c8a52280a3b":[372,547],
"312d31372eb1549f499dbcab0485e82bc90b49547803beda2e1019b2e4298175":[314,534],
"31ba3dd16fbd91138d98ee3f8bb8f1a1cef6e3370ec49c23fe6ae189788d7a4b":[375,465],
"38217bd7c77f09a1cdb0326356a9388b41187b23ac32274bbd49a28a0e2684e3":[366,577],
"3ae9a0f2bb4ab19fb358c418dcf10e8dea7a4733a5d4b4d8984dfe08876a8598":[326,577],
"3b31cae84cfc74c0ce705ae852f468526a57796d80ed50cedeb608b9a2fc07c9":[338,534],
"3d2b4f81360ab268d303250702216baad47da680c543e07fe92b25647af90393":[473,541],
"3f181ef0bbdef2bde62ab63f177715e369260a314f73a17a0c2413152559cc98":[316,527],
"3f248264d78482b30e8c2af34abfb1b7b30377655a023d1a2d1cc4662662159e":[388,581],
"3f4f65d21d6217ec8d6da8cdda95cd34275f8aaf2e7d6a921f56bcb362b1970f":[409,509],
"425610d003726c7cb17135274cb9daecf5ff85b26d374568890def62f7cea193":[338,534],
"43ff7f9af10710fa6599512926ae4fc7998a68565775e33db824020dfbde34b3":[338,534],
"4484202df03db094a2051aa0efc97ab7a3d92b5698dc34b95718d6f8d4ebb509":[329,534],
"49110028829b2133934d23c4af13a19f3d1cf0399607ef3a85a9361da3d49f61":[333,534],
"499af9c595d3b6e63becf1ef42fbbbab8cf1cecbe5cc91a2f97a0a273edf1667":[316,527],
"4a7e156e29ad937cf7ff067493a698854655fe83d802d22db43f9e694e497840":[342,625],
"4b7b1c738e3b8b03b08c5bcd3954b32db855b9b098c24aaba55edba3f8f316ab":[333,534],
"4f625bb9d947535d9d07968c862d5e4abd2f8a82fabc32bb8ed6a6d4041ba009":[338,534],
"535c0e5806d27217745e8a1a45970a7257ac13905efcc5065e5d928213a73e1a":[333,534],
"55e68be21043b37d09dfa752e6c92d0e5c25565f09ebcb29b90714cee32c2731":[316,527],
"56cff9aa75407f08cc1934f0f2b27e1cdb6f77ff0bc16d22f9af67c1bfa545d1":[444,542],
"584d16aa61ee1067b3d448f680b4bfe2683c71ed49e2a8544508fb32fb56236a":[372,547],
"5c57cdc297528c30dbf3dd2302661980bf538b013aa401eec22021f3e81e3833":[450,550],
"5d276c84d6f9a25a4bd1e339b31a3b1f03de3105f96b405ef6ad79061a9f6c86":[326,577],
"5dc28bb95f1e13b7765e98f59609ce283f0d5529df6fe6f5db6b2394dcd8dc1d":[449,648],
"603e1face0b1f17ee225782b58003cff3512c1023e186fc4fd8ddcb1cf9e0dcd":[366,577],
"607edcf586c2377cb0ad8e460a3b9a78b5b9682fbd800aa1207aa1013246bf67":[444,542],
"61374360a04772d4fb3f50b766cf8740d0b5bfbbfee2c07c6ffe3a8f4f26a273":[444,542],
"61bf90a773258f1f2a35a06e00c0e948963f5647b1ec84d2682570cf801176a6":[318,527],
"62690548e75bfa7207114fa0afff0bae7bb4334ffb0fa24994f40a670b8a4711":[473,541],
"6459f2700c96a6869eea93c50ab3f486d1b37950470b6faf66d89f3e98bd5a4b":[449,648],
"65566e03cbdca4b25b40755ec439e99e3ed7c76e1a77f932cf56681355e48f85":[372,547],
"66316f6c552702cfb7fda0b062aac7b8ece45120414eac2f40de5c6f1ed98374":[310,534],
"6ce3377d0eabce94820a774d2b07413f9b7f32096c2348431044c2e5aed5a37e":[333,534],
"6e124eae2ef9eabf661158806bda0b8ef4c300cdc219713b3c27d21821cd32b8":[433,558],
"6f0d0e6a23b63e62c49cd4ec1a3b871670f7011c88d6a9d4aa21acce76561343":[289,498],
"726a53e5b0aeaae1e808570f0b054cfbdf4d4cb3a3b0b1b454077e7d2e440afb":[372,547],
"73cd3a4f4eed21ed5812aa85926b9d24a62438fc2d216fc87a2ded4c6669bd28":[333,534],
"78208849d99cbf293ad05ffb6c1e2cbf76b01ffab5c741705c781d4421e573b7":[384,527],
"790a04ddbfa6f477ac65a3155f7cb6c40d1be69f92eeec643978948dbc8c479b":[413,558],
"7de14d249bfdab88f5e39239ddb3d17ce87e427edc428d92890defee82ef74b4":[239,591],
"7fc5588f6dff4d4bd56138ee1aaa1285541deef7613348739e548806808566d6":[444,542],
"801d54fc528ca9aa26021a00b50a5b4e9a8e49a80fdda242b88c4fdc6c8dd7ed":[473,541],
"80588e952b7868fbb88877fa25b93e20a0f8cf8579816f31403cf174f53e4501":[425,626],
"82035427e51477d30564ed7e9a62e6f4cd6034110763e405d57fa3a300eb18e4":[444,542],
"841f163b5d6be4722e25948ba7d1f8fac3a3847d0d742e1e0c6f96f68d387bf1":[342,625],
"847a86e950e26200036b4bc428736d90be4c82beedf5f4da585577bf215f73b8":[381,585],
"8584a14f6fa93d9f0ee3ff08a1bd6dac7c50f37512ae82f673ac31a5fa85afe8":[445,580],
"85c84d45580fc5f1087a42209f9132d80080c8acb9621c02f96cc41896daf130":[366,577],
"873a4b63bf75ffc22b30d1890ff3ced20cb2ec89e65124ea5a8cba1dd2bc07bc":[414,558],
"8cf66ab4e3df5c67ffa46e7c92a0202c3c6b6f3368940dbddb4142e95164d930":[409,509],
"8f664fd0fb29bfef7d6bb20fb677ebaac1db8451cdc42d54f438310e0cf7cd1d":[338,534],
"9031c245dd34c67cae5eddd6612f95a2f6cb3a94c14aeb2e83584a17547f8df0":[372,547],
"91ae31fc4e50e3fbe6822f9710cd36f4620c011f4d80c8a45efa4141df29daa3":[443,581],
"96cf63a8f6fe1fdac87b6362cd52b60561ed85ffbc4d0ad8a2dd4f9ef6dbe9ff":[310,534],
"9ba93fac80025310a5b944b6d5337863aec5cc614f3431b1bcbdbe463a26e0bd":[372,547],
"9c2b1100efd9a1f90787538340f3c2b32183b022155a0eaab584a63468b82188":[327,534],
"9cbd94a412687cb0a711dd851930b57b7f679a9ae7fc413da782a6643e98b82e":[372,547],
"9e2573302cd09a22cc36b7b30dfe8d4f005fb7212fe24b4f955bde13afafa46b":[445,574],
"9e858af587682af57e6540e018bc583f299afaa1eaf30d67299f4b219a8b5e82":[372,547],
"9f044749329b0ef3482cae591c26f808b2287a5e5335a7755bcdac96c4da6fc1":[342,625],
"9f7bfa4d0bfd39feeac8fe51410a1c910943cbd788d97a9b428caf10f0ce99c5":[356,577],
"a1ca269e2523baeddec2b30d913349f477ab620a80b930ababcec9a8cc8dca57":[333,534],
"a9220867db77bb51b2f12446991b2c506de12faef5a5889c131dc7e14e5624e2":[444,542],
"a9453b9a89a2114c8d44df7254be145ac55133dc0557b1816a896bb1edf46bbe":[473,541],
"ac27f90823267e974df98f272f121c3c0eecf32cd9ebde6e44e49b748b5f50fc":[330,509],
"ad747468f880824ddb44eb47db074fd599d7642b2c2b149220ca72a1384f83e2":[413,558],
"ae7e25242c3eab7862aeba2833194d7dce3b53f03d552ff549e8c363afbe1c47":[330,509],
"af783f9fd7e44c821be83e80f7de26b06ed77b574234dd5108bacfcaf59df97c":[444,542],
"b1b9ddc5ededa443bbfe9c6d8a11505333e401a300bdca82ce0d74f324786a53":[375,465],
"b3b7b55a2a6d67a6dfa9dce98643202ea779e686806f9daa2ef5b46fbb6f12ce":[316,527],
"b4072954bee43efe2e2be7b21d045c8d100303910beda7afa2a1f3ab6a26ee08":[341,534],
"b451213dbf3bad476b970a1cf50c1043558f6e5f3024b7e1fa5c7dc6db8d608d":[413,558],
"b59371d45a6ddc904eee376728f7405ab111552ca83895628a29865982c779f4":[372,547],
"b7c421a202b69964af223f1c8345ddaa121b6de8f90728c2d21fef14d5622f37":[330,509],
"b99d29eba224a11398dcb364ee7de68bee1e0c0d837c277747c927f4d9430b7e":[473,541],
"b9f334231f969d06d3533cef3be75df76e3428cb26d27a0c2c7397165f237653":[366,577],
"bc7bfd17a8fe6cb1dfd586082e07c420c1d035765562f3badd9f6c535a1c1d15":[450,565],
"bca8082a9f5c2615bf783b2f12da35a0fab47d7f8cf66d896ab7d8948b6741de":[381,585],
"bf7770f41bd1b431879ebe848798ff0749c832465b5f6c4ef2fd286047c37cd5":[362,577],
"c098c0f82e8dbc1cf2193d76dc11f005d97565c4d29e132adbc3af1ae6732e20":[473,541],
"c568f6c2bbaafcb285aac87bf8911317080ebd6cc9cf3fc560b057dfed1ededd":[372,547],
"c5f8994f689261f7260be582bd4e822a91763bc1782c3f2c6de91dc4d1a58233":[517,614],
"c6d0a4a210fd35fd000de845168ae4dc626dc04042b3b60735687df3ccda18d4":[414,558],
"c7631f7aef5bf79eb11a56b860f2b2ccb3239b00cc67e04ca312e0a2af447b57":[372,547],
"d090cc57ea878fc9a1c53580b37a3f4a52277d137f3238c5828427e3a5bf4a90":[395,636],
"d236ad66e6f9ddb4bced964e7b4e9b034d8fe3e1bf67d4d50955e03756af0df4":[473,541],
"d6bf513cf85a37143a6f2b5fbbae6cadbb6f40b60a2c72de2a4c56813fed84cc":[372,547],
"d8c048358b73471b83fcbc0804756ec800bcba71a5ab83f53c2fbde082302a23":[435,574],
"d9e724c04f0f2b2ded6d4384366191a8e04c35b49351c52bc7aefb69c3f52086":[473,541],
"db7d851352aca248e1d605ec091b88e9feb88cf76d1bf174a91ff1fac0ed54f5":[444,542],
"defa65702db8e4a9d63cc10847a8c9564aa3a4dc9c05fcf82adf964c99f473f2":[330,509],
"df2339af3b4c82c9c70d9591cdd47df34cea084abf12d1e9057b912dc85fe11b":[449,648],
"e0b982711512b4eeb628afdcad81e25a48eb5bdce087f2cfaf509d42a2aab6e0":[338,534],
"e22ccbbaf034ef2b5a3c083170350fdc6b9f52783f678b4ef115a70de1cc49c3":[326,577],
"e4dedec82d300f130a2e72a061f3c2417d82104ce0310945de808fec2598ae37":[372,547],
"e4f122a52d7988bc95307749f7aea9fe3dc05b8f61dc31d3351b100bd471fbf6":[425,626],
"e57fe36e301dd1668594a6b7e3932b2654aefe61bf2eeaa80add01dc85abfbbb":[330,509],
"e8fed8166865913ce2eb9861250a01f1ac79613dd49026017f5c8748ba0cc246":[443,581],
"e9b16b00880d763334fd8e00e2513b1ca2d5b0dc6947f29131c7b4e80f00f1b4":[445,574],
"ea9e6132886f4a5ac58ba556332846efb54d65c51b6e0d94c8e60b5fb092f1b6":[333,534],
"eeb471cd1f665a3657972db30bb580bdfa5ca5d9c3555e128dc4c7f3ee409580":[330,509],
"ef12960a59d28260e94bb9c7ce3faf9c50c1f81b008dd93a59f257b566ec8af8":[372,547],
"efb79ef22a5818b33b7d268c14fd4776fb65d8e4d7294100652db9c7fc7f9d9b":[473,541],
"f27e18fdefb918fd478169c0884977c9fb1bcdbfef00fdac496ad27591f67b92":[318,527],
"f2960dc20b057d47a69c49d450c3823f4ef3930f321626a7c7c1cdca1d78e4bf":[485,625],
"f33302234f10b87d12dbf307ec7f6a9862e5967625eb563af915b62341986aa1":[444,542],
"f7805b189118bf774c17a3806f824867fc9a3ce7f852cf57f5dadb6eedea22f9":[339,534],
"f80d4aefb8d4c5bf4d339aefbd55a5c388685f12cbc1602f39c09c4809f1b006":[443,581],
"fa46c9b00b4380e64f3b6d9db4e31b5a00f3aec48b9ba13ce94deb5ea27c4514":[365,574],
"fb73bb1dcb341a7cee201e109b7891f92ba0bc88c576d38a269c585f7d660906":[473,541],
"fca60d46f598d8722788a59bbe7d060516e396d424f0902a7e98b2c876e73da8":[444,542],
"ffb6b8595421804744958486ff976d82ac028b15624c69be033e039811d1089f":[435,574]}


# Additional legacy CHR layouts from the shipped OT dispatch table. Each row
# specifies a verified PNG, its raster dimensions, then the exact 1920x1080
# placements whose opaque lower edge meets the playfield. Multiple sizes are
# separate authored layouts. A matching digest alone must not change a zoom.
const _OT_FRAME_LAYOUTS := {
	"00cb1e57cec0f5536b4117b18a6d0f51685d89b3aa69e67fc0ec5e47d94bf837": [[888, 1084],
		[625, 262, 670, 818]],
	"027041e9e90ba380c843c615363a8215f4144aa084f8674b0f79826dc19c9c67": [[1072, 1224],
		[686, 453, 549, 627], [598, 253, 724, 827], [572, 194, 776, 886], [686, 456, 547, 624],
		[740, 578, 440, 502], [-840, 602, 419, 478], [622, 307, 677, 773], [2086, 363, 628, 717],
		[646, 363, 628, 717], [1252, 363, 628, 717]],
	"0442cf2effe2b1302a5afde7793146c15d8cac06474ee8b832ef1dec2f66e47d": [[666, 1068],
		[790, 533, 341, 547], [2026, 360, 449, 720], [280, 360, 449, 720], [130, 360, 449, 720],
		[263, 307, 482, 773], [694, 228, 531, 852], [764, 449, 393, 631], [308, 449, 393, 631],
		[1220, 449, 393, 631], [764, 453, 391, 627], [790, 535, 340, 545], [206, 123, 597, 957],
		[824, 642, 273, 438], [79, 199, 550, 881], [229, 199, 550, 881], [280, 361, 448, 719]],
	"05d27b0c58dcdc0ce06b1308cdb147db17e36f189c0b4e310faff9b55c4264bf": [[666, 1068],
		[764, 453, 391, 627], [790, 535, 340, 545], [824, 642, 273, 438], [368, 642, 273, 438]],
	"08847d0df790a1120a9f60f6453c470cdbe48ad483faee7bbc53ac4c690972a3": [[1034, 1200],
		[89, 465, 530, 615], [1004, 122, 825, 958], [28, 322, 653, 758], [2247, 377, 606, 703],
		[51, 377, 606, 703]],
	"08f1389dbc47af9921b2ae9c37730d96790951575180472f0ba36827f541151d": [[666, 1068],
		[790, 533, 341, 547], [130, 360, 449, 720], [694, 228, 531, 852], [79, 199, 550, 881]],
	"093e2457772491557b5d0774a0887c0c844aa8019d2a84df4d7460ccfade51a9": [[790, 1148],
		[710, 355, 499, 725], [1130, 249, 572, 831]],
	"0d794a56a7575510291c2be92611936b68cbc512aaadbd33513acc26bee8d044": [[946, 1082],
		[639, 346, 642, 734], [1234, 321, 663, 759], [1404, 709, 324, 371], [798, 709, 324, 371],
		[1098, 352, 637, 728]],
	"0d9730605af409dc5a470edc19e848062905e68832ef6c09d0644bb3108ab82e": [[762, 1114],
		[617, 77, 686, 1003], [264, 376, 481, 704]],
	"0e366318d3674bc76eea862b9245722d74b281a1f7c8e590efa5ddbf8abd0d64": [[620, 1218],
		[681, -16, 558, 1096], [158, 307, 393, 773], [295, 259, 418, 821], [601, 259, 418, 821],
		[751, 259, 418, 821], [228, -4, 552, 1084], [684, -4, 552, 1084], [682, -10, 555, 1090],
		[225, -16, 558, 1096], [98, 75, 512, 1005]],
	"12c043ba409fc335046becffd1fba5e1713b8d2919db0910de715ae3648a3fe3": [[834, 1148],
		[730, 449, 459, 631], [274, 449, 459, 631], [724, 432, 471, 648], [268, 432, 471, 648],
		[108, 402, 493, 678], [278, 459, 451, 621]],
	"1799ce396e213bb25ce850ef4660d76b82c09b4ab012c754bf56fb17279f2c5f": [[666, 1068],
		[764, 449, 393, 631], [368, 642, 273, 438], [892, 642, 273, 438], [-466, 642, 273, 438],
		[824, 642, 273, 438]],
	"18c5a3be5175e7804b10002801fbe406b11259b05442a3a6dbf4b2f8b3094b41": [[1072, 1224],
		[622, 307, 677, 773], [752, 605, 416, 475], [1292, 453, 549, 627], [686, 453, 549, 627],
		[598, 253, 724, 827], [748, 594, 425, 486], [1354, 594, 425, 486], [2488, 594, 425, 486],
		[693, 470, 534, 610], [572, 194, 776, 886], [934, -22, 965, 1102], [686, 456, 547, 624],
		[1292, 456, 547, 624], [134, 578, 440, 502], [740, 578, 440, 502], [294, 602, 419, 478],
		[1252, 363, 628, 717]],
	"1a4857349ebfa7cfbeaead62e9b87fff6c173a15204d8541940fc30c5921d0f6": [[898, 1296],
		[1050, 25, 731, 1055], [102, -82, 805, 1162], [1014, -82, 805, 1162], [558, -82, 805, 1162],
		[1266, 648, 299, 432], [1416, 648, 299, 432], [574, -35, 773, 1115]],
	"1b4c4720dcd47b6dcec7f3286326929cfece0678c27973817e82aa87212df133": [[632, 1054],
		[1461, 729, 210, 351]],
	"1da0a9f351239883c794101d445839e9e306c90c6904ac710644586d8ff6bb37": [[946, 1082],
		[639, 346, 642, 734], [712, 514, 495, 566], [1018, 514, 495, 566], [1168, 514, 495, 566],
		[628, 321, 663, 759], [802, 720, 315, 360], [594, 243, 731, 837], [1050, 243, 731, 837],
		[1084, 321, 663, 759], [1234, 321, 663, 759], [1404, 709, 324, 371], [1554, 709, 324, 371],
		[42, 709, 324, 371], [661, 396, 598, 684], [1117, 396, 598, 684], [1098, 352, 637, 728],
		[642, 352, 637, 728]],
	"1e37cc838d632aecbc604968134eda716a14938b35e3e17e07fb81cc0f7bd9fe": [[666, 1068],
		[764, 449, 393, 631], [308, 449, 393, 631], [1220, 449, 393, 631], [764, 453, 391, 627],
		[790, 535, 340, 545], [56, 123, 597, 957], [824, 642, 273, 438], [1048, 642, 273, 438],
		[368, 642, 273, 438]],
	"1fdb678682bab6014db3ac83b764b0f2ff9eab60a41025891bf8cb4aaf0f3d89": [[744, 1094],
		[673, 236, 574, 844], [1279, 236, 574, 844], [670, 229, 579, 851]],
	"22ca0ddb866ad54cd06ba19ebc2e4f7c6c0209ef2a935f896d771f6784dbeee9": [[762, 1114],
		[1073, 77, 686, 1003], [617, 77, 686, 1003], [1149, 299, 534, 781]],
	"23dfffb0512fdb270cc8714f0b8126dd1f5dfcbea92a62bb67417e8ffaa48c2a": [[676, 1068],
		[674, 176, 572, 904], [218, 176, 572, 904]],
	"23f4466183e0f3cbd680469b2bd498befdf72b546a28ff3b0f26b681b2300e8a": [[676, 1068],
		[1112, 119, 608, 961], [656, 119, 608, 961]],
	"25762876d9d89baaca8a6c9b78599358df9af4734d5b63cfb8ac09690ac53b4e": [[866, 1116],
		[625, 217, 670, 863], [656, 297, 607, 783], [1418, 698, 297, 382]],
	"2806bce2315ae28908763b3b857e7f81e980beabb288d650afda0eaef2084447": [[724, 1154],
		[796, 558, 327, 522], [794, 549, 333, 531], [-558, 351, 457, 729]],
	"283c75bdb5d9a1d53a54d858b99544c03aaca85b284b9689bfa96a624d016a0c": [[666, 1068],
		[280, 360, 449, 720], [694, 228, 531, 852], [280, 361, 448, 719]],
	"28be870c56846017c0db2fdca1c7e9d93489b58871ac010deae2c93f74467a82": [[788, 1094],
		[1262, 236, 608, 844], [656, 236, 608, 844], [1112, 236, 608, 844], [654, 229, 613, 851],
		[1260, 229, 613, 851], [1290, 314, 552, 766]],
	"2b6e93ce683621e2f27bc3182ffe1d1282db1cf64aa21da61489c6ce836903f6": [[828, 1114],
		[1044, 77, 745, 1003], [588, 77, 745, 1003], [670, 299, 581, 781], [362, 698, 284, 382],
		[818, 698, 284, 382], [212, 698, 284, 382], [-472, 698, 284, 382]],
	"2b85745ac621b0c9b027d6cd2b756709645f5a7d967d929b7b9b0c8a52280a3b": [[744, 1094],
		[1306, 314, 521, 766]],
	"2e43c05a8451587ad33899fe993de1ed9c91869df0baa6bda9e62b9671fc9f2a": [[790, 1148],
		[710, 355, 499, 725], [743, 449, 434, 631], [1199, 449, 434, 631], [737, 432, 446, 648],
		[1193, 432, 446, 648], [674, 249, 572, 831], [1130, 249, 572, 831]],
	"2e760107f311074648cbf5f4328f5f6b9a4c375683b78aabd7d3833574068aa1": [[494, 996],
		[738, 184, 445, 896], [784, 370, 352, 710]],
	"2f74cbddc4d1c058841328a0f5357b86a79576dcd066a915d880e557ff399504": [[1034, 1228],
		[28, 304, 653, 776], [634, 304, 653, 776], [89, 451, 530, 629], [0, 239, 708, 841],
		[96, 468, 515, 612], [1308, 468, 515, 612], [548, 100, 825, 980], [142, 576, 424, 504],
		[758, 600, 404, 480], [302, 600, 404, 480], [182, 671, 344, 409], [51, 361, 606, 719]],
	"312d31372eb1549f499dbcab0485e82bc90b49547803beda2e1019b2e4298175": [[628, 1068],
		[800, 535, 320, 545]],
	"31ba3dd16fbd91138d98ee3f8bb8f1a1cef6e3370ec49c23fe6ae189788d7a4b": [[750, 930],
		[722, 490, 476, 590], [1082, 253, 667, 827], [624, 246, 672, 834], [168, 246, 672, 834],
		[1256, 313, 619, 767], [229, 770, 250, 310], [182, 280, 645, 800], [117, 492, 474, 588],
		[236, 417, 535, 663], [708, 454, 505, 626]],
	"35ef29350288077e00d625d2410430851263ab2fe6283646904505f1beeffcf1": [[834, 1148],
		[128, 47, 751, 1033], [584, 47, 751, 1033], [653, 235, 614, 845], [197, 235, 614, 845],
		[274, 449, 459, 631], [268, 432, 471, 648], [794, 625, 331, 455], [258, 402, 493, 678],
		[1246, 197, 641, 883], [640, 197, 641, 883], [184, 197, 641, 883], [278, 459, 451, 621],
		[110, 408, 489, 672], [716, 408, 489, 672]],
	"38217bd7c77f09a1cdb0326356a9388b41187b23ac32274bbd49a28a0e2684e3": [[732, 1154],
		[794, 558, 331, 522], [792, 549, 337, 531], [728, 351, 463, 729]],
	"3888ce4cd9014395646442ee03bcfc143d72698d74436f093b8b14345d1b4899": [[750, 930],
		[1082, 253, 667, 827], [168, 246, 672, 834]],
	"38c4261491fa4145abf958378467d3b6a7504ab1b25c3ecfc2d80e58fbb7ffef": [[1034, 1228],
		[28, 304, 653, 776], [-656, 304, 653, 776], [634, 304, 653, 776], [154, 604, 401, 476],
		[89, 451, 530, 629], [-684, 239, 708, 841], [0, 239, 708, 841], [149, 593, 410, 487],
		[2045, 593, 410, 487], [96, 468, 515, 612], [1308, 468, 515, 612], [548, 100, 825, 980],
		[90, 454, 527, 626], [142, 576, 424, 504], [758, 600, 404, 480], [1263, 361, 606, 719]],
	"3ac4abb0e17da61e1db07ab540831bf2267501aa9995f353a18e114cb6c7a466": [[762, 1114],
		[760, 497, 399, 583], [304, 497, 399, 583], [161, 77, 686, 1003], [617, 77, 686, 1003],
		[1073, 77, 686, 1003], [1136, 263, 559, 817], [1149, 299, 534, 781], [693, 299, 534, 781],
		[318, 299, 534, 781], [374, 698, 261, 382], [2120, 698, 261, 382], [830, 698, 261, 382],
		[264, 376, 481, 704]],
	"3ae9a0f2bb4ab19fb358c418dcf10e8dea7a4733a5d4b4d8984dfe08876a8598": [[652, 1154],
		[810, 549, 300, 531], [754, 351, 412, 729]],
	"3b31cae84cfc74c0ce705ae852f468526a57796d80ed50cedeb608b9a2fc07c9": [[676, 1068],
		[68, 176, 572, 904], [674, 176, 572, 904], [218, 176, 572, 904]],
	"3d0449c100430be445b88802d936e79757adfb612d88c94d4784d4367a439aa3": [[762, 1114],
		[760, 497, 399, 583], [161, 77, 686, 1003], [1136, 263, 559, 817], [1073, 77, 686, 1003],
		[617, 77, 686, 1003], [693, 299, 534, 781]],
	"3d2b4f81360ab268d303250702216baad47da680c543e07fe92b25647af90393": [[946, 1082],
		[639, 346, 642, 734], [594, 243, 731, 837], [1050, 243, 731, 837], [1234, 321, 663, 759],
		[1084, 321, 663, 759], [1404, 709, 324, 371], [1098, 352, 637, 728]],
	"3e178808e262f2193571781dadf7d4b27787f11a5a8166aea2a8fad81676dbaa": [[2560, 1440],
		[0, 0, 1920, 1080]],
	"3e59f84f7124006fdce13fcde3a67297931ae01760bd2ee4a0bb71890ac49b99": [[882, 1190],
		[1222, 328, 557, 752], [1288, 328, 557, 752], [1438, 328, 557, 752], [1245, 618, 342, 462],
		[1395, 618, 342, 462], [789, 618, 342, 462], [734, 470, 452, 610], [1340, 470, 452, 610],
		[1346, 487, 440, 593], [1341, 473, 450, 607], [1385, 592, 362, 488], [2378, 615, 344, 465],
		[1158, 383, 517, 697], [1308, 383, 517, 697]],
	"3f181ef0bbdef2bde62ab63f177715e369260a314f73a17a0c2413152559cc98": [[632, 1054],
		[855, 729, 210, 351], [1461, 729, 210, 351], [399, 729, 210, 351], [249, 729, 210, 351]],
	"3f1a5d0b7241e97341032ccf2b837801d54e30a8d0d8f1585ed120cd2553680b": [[946, 1260],
		[534, -54, 851, 1134], [623, 182, 674, 898]],
	"3f248264d78482b30e8c2af34abfb1b7b30377655a023d1a2d1cc4662662159e": [[776, 1162],
		[536, 259, 548, 821], [686, 259, 548, 821], [695, 286, 530, 794], [239, 286, 530, 794],
		[1134, 236, 563, 844], [677, 232, 566, 848], [678, 236, 564, 844], [1321, 346, 490, 734],
		[688, 267, 543, 813], [1144, 267, 543, 813], [753, 460, 414, 620], [297, 460, 414, 620],
		[698, 296, 524, 784], [1154, 296, 524, 784], [1206, 451, 420, 629], [1283, 682, 266, 398],
		[371, 682, 266, 398], [831, 693, 258, 387], [1140, 252, 553, 828], [1290, 252, 553, 828],
		[684, 252, 553, 828]],
	"3f4f65d21d6217ec8d6da8cdda95cd34275f8aaf2e7d6a921f56bcb362b1970f": [[818, 1018],
		[171, 252, 666, 828]],
	"3fc2bf8bd7b4978520378f412e999e939e80b47a7f9716dc5adcfbf0918c9e85": [[762, 1114],
		[304, 497, 399, 583], [161, 77, 686, 1003], [617, 77, 686, 1003], [1073, 77, 686, 1003],
		[693, 299, 534, 781], [1149, 299, 534, 781], [248, 330, 513, 750]],
	"4023188e7987d7e912f39c17bff089fdf3971b22dd8beb05a61024c5104b9832": [[790, 1272],
		[1106, 81, 620, 999]],
	"410db3a275c1eeec6203a34492820cee2115749698457f285f1e6593a14d5270": [[882, 1190],
		[1288, 328, 557, 752], [1138, 328, 557, 752], [1395, 618, 342, 462], [1245, 618, 342, 462],
		[789, 618, 342, 462], [1391, 608, 350, 472], [1346, 487, 440, 593], [1341, 473, 450, 607],
		[1385, 592, 362, 488], [1244, 615, 344, 465], [702, 383, 517, 697]],
	"417e05ae579e2c8aa88ad77000401f64e2bfe3a70e4bf8ccee07371876be7811": [[1034, 1200],
		[28, 322, 653, 758], [89, 465, 530, 615], [0, 259, 708, 821], [548, 122, 825, 958],
		[90, 468, 527, 612], [494, 0, 931, 1080], [1263, 377, 606, 703], [1113, 377, 606, 703],
		[201, 377, 606, 703], [51, 377, 606, 703]],
	"425610d003726c7cb17135274cb9daecf5ff85b26d374568890def62f7cea193": [[676, 1068],
		[260, 307, 489, 773], [68, 176, 572, 904], [674, 176, 572, 904]],
	"43ff7f9af10710fa6599512926ae4fc7998a68565775e33db824020dfbde34b3": [[676, 1068],
		[260, 307, 489, 773], [410, 307, 489, 773], [674, 176, 572, 904]],
	"4484202df03db094a2051aa0efc97ab7a3d92b5698dc34b95718d6f8d4ebb509": [[658, 1068],
		[792, 535, 336, 545]],
	"49110028829b2133934d23c4af13a19f3d1cf0399607ef3a85a9361da3d49f61": [[666, 1068],
		[790, 533, 341, 547], [130, 360, 449, 720], [694, 228, 531, 852], [824, 642, 273, 438]],
	"499af9c595d3b6e63becf1ef42fbbbab8cf1cecbe5cc91a2f97a0a273edf1667": [[632, 1054],
		[855, 729, 210, 351], [1461, 729, 210, 351], [1611, 729, 210, 351], [249, 729, 210, 351]],
	"4a7e156e29ad937cf7ff067493a698854655fe83d802d22db43f9e694e497840": [[684, 1250],
		[168, 398, 373, 682], [318, 398, 373, 682], [774, 398, 373, 682], [265, 206, 478, 874]],
	"4b085f5174a7b00cf52bc013cf218c03406c8f50db7609da299a7778613eaaff": [[888, 1084],
		[625, 262, 670, 818]],
	"4b7b1c738e3b8b03b08c5bcd3954b32db855b9b098c24aaba55edba3f8f316ab": [[666, 1068],
		[764, 449, 393, 631], [308, 453, 391, 627], [790, 535, 340, 545], [-466, 642, 273, 438],
		[892, 642, 273, 438], [368, 642, 273, 438], [824, 642, 273, 438]],
	"4f625bb9d947535d9d07968c862d5e4abd2f8a82fabc32bb8ed6a6d4041ba009": [[676, 1068],
		[674, 176, 572, 904]],
	"535c0e5806d27217745e8a1a45970a7257ac13905efcc5065e5d928213a73e1a": [[666, 1068],
		[2080, 533, 341, 547], [790, 533, 341, 547], [794, 548, 332, 532], [79, 199, 550, 881],
		[280, 361, 448, 719]],
	"53de8a6c11a1ae3ecd10207f2a338b437b5a01a40f8c51bb7165a2902ba9037c": [[684, 1250],
		[265, 206, 478, 874]],
	"5a8988205ebfcc1595ff0edec9666a896d55c11743e9e03a8d78499f7c684ded": [[762, 1114],
		[1136, 263, 559, 817], [1149, 299, 534, 781], [693, 299, 534, 781]],
	"5c57cdc297528c30dbf3dd2302661980bf538b013aa401eec22021f3e81e3833": [[900, 1100],
		[598, 196, 723, 884]],
	"5d276c84d6f9a25a4bd1e339b31a3b1f03de3105f96b405ef6ad79061a9f6c86": [[652, 1154],
		[812, 558, 295, 522], [810, 549, 300, 531]],
	"5dc28bb95f1e13b7765e98f59609ce283f0d5529df6fe6f5db6b2394dcd8dc1d": [[898, 1296],
		[1050, 25, 731, 1055], [1014, -82, 805, 1162], [558, -82, 805, 1162], [1046, 11, 741, 1069],
		[1266, 648, 299, 432], [574, -35, 773, 1115]],
	"603e1face0b1f17ee225782b58003cff3512c1023e186fc4fd8ddcb1cf9e0dcd": [[732, 1154],
		[1248, 549, 337, 531], [650, 103, 620, 977], [44, 103, 620, 977], [1106, 103, 620, 977]],
	"61bf90a773258f1f2a35a06e00c0e948963f5647b1ec84d2682570cf801176a6": [[636, 1054],
		[854, 729, 212, 351], [1460, 729, 212, 351]],
	"6459f2700c96a6869eea93c50ab3f486d1b37950470b6faf66d89f3e98bd5a4b": [[898, 1296],
		[1050, 25, 731, 1055], [1014, -82, 805, 1162], [558, -82, 805, 1162], [1046, 11, 741, 1069],
		[1196, 11, 741, 1069], [1266, 648, 299, 432], [1416, 648, 299, 432], [574, -35, 773, 1115],
		[1282, 261, 567, 819]],
	"648480f7632804af6bcf2061345df245197f6557186981f75a3579ae89cbdaf5": [[1072, 1224],
		[622, 307, 677, 773], [1072, 307, 677, 773], [686, 453, 549, 627], [-992, 594, 425, 486],
		[693, 470, 534, 610], [87, 470, 534, 610], [144, 602, 419, 478], [1552, 363, 628, 717],
		[40, 363, 628, 717], [1252, 363, 628, 717]],
	"65566e03cbdca4b25b40755ec439e99e3ed7c76e1a77f932cf56681355e48f85": [[744, 1094],
		[1129, 236, 574, 844], [1276, 229, 579, 851]],
	"66316f6c552702cfb7fda0b062aac7b8ece45120414eac2f40de5c6f1ed98374": [[620, 1068],
		[802, 535, 316, 545]],
	"6b49065eab4f2048987e5d00f8954a033a7361373a92632d27975d53aa407b75": [[1372, 1200],
		[526, 322, 867, 758], [1064, 465, 703, 615], [497, 270, 926, 810], [236, 611, 536, 469],
		[1164, 377, 804, 703]],
	"6c745d458de173199f986f28a2af601b0a3ce91c1d635b64388f1e9c6e9a2871": [[946, 1260],
		[534, -54, 851, 1134], [623, 182, 674, 898]],
	"6ce3377d0eabce94820a774d2b07413f9b7f32096c2348431044c2e5aed5a37e": [[666, 1068],
		[790, 533, 341, 547], [694, 228, 531, 852], [238, 228, 531, 852], [79, 199, 550, 881],
		[280, 361, 448, 719]],
	"6cf1096b2d4c59dd17075490d13093d0faab74d41570c24777603626a7b777e1": [[1072, 1200],
		[598, 270, 724, 810], [294, 611, 419, 469], [144, 611, 419, 469], [622, 322, 677, 758],
		[1252, 377, 628, 703], [646, 377, 628, 703]],
	"6d54eb2acaaf6b2a6d35d0119bd9657fbfe2b70d549a5f5c7f753baa1f46d0ec": [[888, 1084],
		[625, 262, 670, 818]],
	"6e124eae2ef9eabf661158806bda0b8ef4c300cdc219713b3c27d21821cd32b8": [[866, 1116],
		[625, 217, 670, 863], [2065, 217, 670, 863], [1418, 698, 297, 382]],
	"6fc6807134da57f18c5fb199748a8be359cce4125fde2ce308299efdc7f609e3": [[652, 1154],
		[810, 549, 300, 531]],
	"702c15a3c0e87f62fba5f7b1ad14926a29e8e4879349b5d0fb3d41ae0d970b0f": [[834, 1148],
		[584, 47, 751, 1033], [-96, 47, 751, 1033], [128, 47, 751, 1033], [197, 235, 614, 845],
		[653, 235, 614, 845], [124, 449, 459, 631], [730, 449, 459, 631], [274, 449, 459, 631],
		[118, 432, 471, 648], [268, 432, 471, 648], [666, 270, 588, 810], [1122, 270, 588, 810],
		[258, 402, 493, 678], [408, 402, 493, 678], [184, 197, 641, 883], [110, 408, 489, 672]],
	"726a53e5b0aeaae1e808570f0b054cfbdf4d4cb3a3b0b1b454077e7d2e440afb": [[744, 1094],
		[1279, 236, 574, 844]],
	"73cd3a4f4eed21ed5812aa85926b9d24a62438fc2d216fc87a2ded4c6669bd28": [[666, 1068],
		[790, 533, 341, 547], [280, 360, 449, 720], [694, 228, 531, 852], [238, 228, 531, 852],
		[229, 199, 550, 881], [280, 361, 448, 719]],
	"76c5b12face1f94e14dc4cb0b5ef282420d720a99a28e84b5456bba781de96af": [[834, 1148],
		[584, 47, 751, 1033], [653, 235, 614, 845], [124, 449, 459, 631], [118, 432, 471, 648],
		[408, 402, 493, 678], [258, 402, 493, 678], [108, 402, 493, 678], [160, 133, 688, 947],
		[10, 133, 688, 947], [640, 197, 641, 883], [1246, 197, 641, 883], [184, 197, 641, 883],
		[110, 408, 489, 672]],
	"76fa24f3e49513c71bba64a8d316c2a36a20d2cce709cd5006de48636e028028": [[2560, 1440],
		[0, 0, 1920, 1080]],
	"78208849d99cbf293ad05ffb6c1e2cbf76b01ffab5c741705c781d4421e573b7": [[768, 1054],
		[1438, 729, 256, 351]],
	"78b88fb92387f2b9a39d2f0008cce1d934dbbca32ca482c1a3c271989818c00d": [[1034, 1200],
		[28, 322, 653, 758], [89, 465, 530, 615], [2495, 604, 410, 476], [96, 482, 515, 598],
		[548, 122, 825, 958], [748, 588, 424, 492], [142, 588, 424, 492], [758, 611, 404, 469],
		[51, 377, 606, 703]],
	"790a04ddbfa6f477ac65a3155f7cb6c40d1be69f92eeec643978948dbc8c479b": [[826, 1116],
		[657, 261, 606, 819], [670, 297, 579, 783]],
	"7945fd2443b57a521ff959bd93c7c66a92123a8eb59940150db3c222c966b7cd": [[834, 1148],
		[1186, 449, 459, 631], [1174, 449, 459, 631], [274, 449, 459, 631], [1168, 432, 471, 648],
		[268, 432, 471, 648], [278, 459, 451, 621], [110, 408, 489, 672]],
	"7db84f8a0d959b8fa04cf0df8d9f60eafcafa52d3550178e544824293a350817": [[1072, 1200],
		[622, 322, 677, 758], [686, 465, 549, 615], [598, 270, 724, 810], [693, 482, 534, 598],
		[572, 211, 776, 869], [294, 611, 419, 469], [144, 611, 419, 469], [1890, 273, 721, 807],
		[1252, 377, 628, 703], [646, 377, 628, 703]],
	"7de14d249bfdab88f5e39239ddb3d17ce87e427edc428d92890defee82ef74b4": [[478, 1182],
		[1228, 151, 376, 929], [184, 238, 341, 842], [830, 435, 261, 645]],
	"804fb1424497bf891859135e2abd3d5871b00a1b948f1efef2a0cbda8c63f19c": [[750, 930],
		[624, 246, 672, 834], [1256, 313, 619, 767], [229, 770, 250, 310]],
	"80588e952b7868fbb88877fa25b93e20a0f8cf8579816f31403cf174f53e4501": [[850, 1252],
		[214, 224, 581, 856], [742, 440, 435, 640], [286, 440, 435, 640], [-548, 440, 435, 640],
		[660, 195, 601, 885], [276, 410, 455, 670], [132, 427, 443, 653], [701, 317, 518, 763],
		[245, 317, 518, 763], [214, 227, 579, 853], [128, 412, 453, 668], [208, 651, 291, 429],
		[56, 203, 595, 877], [662, 203, 595, 877]],
	"819d420699b13813bf8329ee673190bc8cd8f3c45e5ffbbb92ad0c55aab70452": [[810, 998],
		[140, 182, 729, 898]],
	"841f163b5d6be4722e25948ba7d1f8fac3a3847d0d742e1e0c6f96f68d387bf1": [[684, 1250],
		[110, 189, 487, 891], [774, 398, 373, 682], [318, 398, 373, 682], [168, 398, 373, 682]],
	"847a86e950e26200036b4bc428736d90be4c82beedf5f4da585577bf215f73b8": [[762, 1170],
		[629, 64, 662, 1016]],
	"8584a14f6fa93d9f0ee3ff08a1bd6dac7c50f37512ae82f673ac31a5fa85afe8": [[890, 1160],
		[37, 254, 634, 826], [718, 447, 485, 633], [1334, 475, 464, 605], [1092, 237, 647, 843],
		[656, 289, 607, 791], [1112, 289, 607, 791], [722, 461, 475, 619], [266, 461, 475, 619],
		[719, 452, 482, 628], [352, 683, 305, 397], [808, 683, 305, 397], [202, 683, 305, 397],
		[512, 694, 296, 386], [1268, 694, 296, 386], [1112, 694, 296, 386], [206, 694, 296, 386],
		[642, 253, 635, 827]],
	"85c84d45580fc5f1087a42209f9132d80080c8acb9621c02f96cc41896daf130": [[732, 1154],
		[44, 103, 620, 977], [1256, 103, 620, 977]],
	"873a4b63bf75ffc22b30d1890ff3ced20cb2ec89e65124ea5a8cba1dd2bc07bc": [[828, 1116],
		[656, 261, 607, 819], [670, 297, 581, 783], [1424, 698, 284, 382]],
	"8ba233189617606769e16d5f51908f10982ebee14493825e5047a41e48eff66f": [[754, 1148],
		[722, 355, 476, 725], [1208, 449, 415, 631], [1203, 432, 426, 648], [687, 249, 546, 831]],
	"8bccc63ea6e21b3232050524ccb07f6aa202a442c13fddc8be59738ebb8cf2e1": [[828, 1114],
		[288, 497, 433, 583], [438, 497, 433, 583], [132, 77, 745, 1003], [1044, 77, 745, 1003],
		[588, 77, 745, 1003], [1126, 299, 581, 781], [670, 299, 581, 781], [-472, 698, 284, 382],
		[212, 698, 284, 382], [226, 330, 557, 750]],
	"8eebdcaba246df0bc40be81dad5c728f6d24629037afae24764b6d42fa6abaa9": [[888, 1084],
		[625, 262, 670, 818]],
	"8f664fd0fb29bfef7d6bb20fb677ebaac1db8451cdc42d54f438310e0cf7cd1d": [[676, 1068],
		[716, 307, 489, 773], [260, 307, 489, 773], [68, 176, 572, 904]],
	"8fe3226ae1e006ca5b3461faec2f980bec5360cef30efae36dab2d4e28c3c30c": [[762, 1114],
		[760, 497, 399, 583], [454, 497, 399, 583], [161, 77, 686, 1003], [617, 77, 686, 1003],
		[1073, 77, 686, 1003], [1136, 263, 559, 817], [1149, 299, 534, 781], [693, 299, 534, 781],
		[1130, 698, 261, 382], [264, 376, 481, 704], [248, 330, 513, 750]],
	"91ae31fc4e50e3fbe6822f9710cd36f4620c011f4d80c8a45efa4141df29daa3": [[886, 1162],
		[728, 472, 464, 608], [1256, 265, 621, 815], [618, 182, 685, 898], [194, 265, 621, 815],
		[1106, 265, 621, 815]],
	"96cf63a8f6fe1fdac87b6362cd52b60561ed85ffbc4d0ad8a2dd4f9ef6dbe9ff": [[620, 1068],
		[802, 535, 316, 545]],
	"9ba93fac80025310a5b944b6d5337863aec5cc614f3431b1bcbdbe463a26e0bd": [[744, 1094],
		[670, 229, 579, 851], [700, 314, 521, 766], [1156, 314, 521, 766], [1306, 314, 521, 766]],
	"9c2b1100efd9a1f90787538340f3c2b32183b022155a0eaab584a63468b82188": [[654, 1068],
		[793, 535, 334, 545]],
	"9e2573302cd09a22cc36b7b30dfe8d4f005fb7212fe24b4f955bde13afafa46b": [[890, 1148],
		[632, 235, 655, 845], [1172, 449, 489, 631], [1165, 432, 502, 648]],
	"9e858af587682af57e6540e018bc583f299afaa1eaf30d67299f4b219a8b5e82": [[744, 1094],
		[1301, 301, 530, 779], [757, 483, 406, 597], [1363, 483, 406, 597]],
	"9f044749329b0ef3482cae591c26f808b2287a5e5335a7755bcdac96c4da6fc1": [[684, 1250],
		[716, 189, 487, 891], [774, 398, 373, 682], [318, 398, 373, 682], [168, 398, 373, 682]],
	"9f6b51032f3dc054e0219bb86c16c75c34a46d320568f2f11add2672b5f55b5a": [[762, 1114],
		[161, 77, 686, 1003], [617, 77, 686, 1003], [1073, 77, 686, 1003], [1149, 299, 534, 781],
		[693, 299, 534, 781]],
	"9f7bfa4d0bfd39feeac8fe51410a1c910943cbd788d97a9b428caf10f0ce99c5": [[712, 1154],
		[658, 103, 603, 977]],
	"a1ca269e2523baeddec2b30d913349f477ab620a80b930ababcec9a8cc8dca57": [[666, 1068],
		[824, 642, 273, 438]],
	"a22174bbf636f1b158769234b4a902877278f2cefa921a777d7143164fe65715": [[870, 1148],
		[791, 635, 338, 445], [1247, 635, 338, 445], [1199, 508, 434, 572], [743, 508, 434, 572],
		[1311, 408, 510, 672]],
	"ab75c60d5c8f5a4ca5e66368f89d2cb9fdee4af33305a8b21dca141a763a250f": [[828, 1114],
		[588, 77, 745, 1003], [670, 299, 581, 781], [818, 698, 284, 382]],
	"ad747468f880824ddb44eb47db074fd599d7642b2c2b149220ca72a1384f83e2": [[826, 1116],
		[657, 261, 606, 819], [640, 217, 639, 863], [670, 297, 579, 783], [1424, 698, 283, 382]],
	"ae7e25242c3eab7862aeba2833194d7dce3b53f03d552ff549e8c363afbe1c47": [[660, 1018],
		[236, 252, 537, 828]],
	"b1b9ddc5ededa443bbfe9c6d8a11505333e401a300bdca82ce0d74f324786a53": [[750, 930],
		[722, 490, 476, 590], [1082, 253, 667, 827], [1018, 652, 345, 428], [624, 246, 672, 834],
		[168, 246, 672, 834], [229, 770, 250, 310], [44, 313, 619, 767], [1256, 313, 619, 767],
		[182, 280, 645, 800], [638, 280, 645, 800], [117, 492, 474, 588], [236, 417, 535, 663],
		[708, 454, 505, 626], [252, 454, 505, 626]],
	"b3b7b55a2a6d67a6dfa9dce98643202ea779e686806f9daa2ef5b46fbb6f12ce": [[632, 1054],
		[1461, 729, 210, 351], [249, 729, 210, 351], [399, 729, 210, 351]],
	"b4072954bee43efe2e2be7b21d045c8d100303910beda7afa2a1f3ab6a26ee08": [[682, 1068],
		[786, 535, 348, 545], [820, 642, 280, 438]],
	"b451213dbf3bad476b970a1cf50c1043558f6e5f3024b7e1fa5c7dc6db8d608d": [[826, 1116],
		[657, 261, 606, 819], [670, 297, 579, 783], [1424, 698, 283, 382]],
	"b59371d45a6ddc904eee376728f7405ab111552ca83895628a29865982c779f4": [[744, 1094],
		[743, 442, 434, 638]],
	"b99d29eba224a11398dcb364ee7de68bee1e0c0d837c277747c927f4d9430b7e": [[946, 1082],
		[639, 346, 642, 734], [712, 514, 495, 566], [1168, 514, 495, 566], [594, 243, 731, 837],
		[1084, 321, 663, 759], [1234, 321, 663, 759], [1404, 709, 324, 371]],
	"b9f334231f969d06d3533cef3be75df76e3428cb26d27a0c2c7397165f237653": [[732, 1154],
		[792, 549, 337, 531]],
	"bca8082a9f5c2615bf783b2f12da35a0fab47d7f8cf66d896ab7d8948b6741de": [[762, 1170],
		[629, 64, 662, 1016]],
	"bf7770f41bd1b431879ebe848798ff0749c832465b5f6c4ef2fd286047c37cd5": [[724, 1154],
		[1282, 174, 569, 906], [796, 558, 327, 522], [794, 549, 333, 531], [732, 351, 457, 729]],
	"c5f8994f689261f7260be582bd4e822a91763bc1782c3f2c6de91dc4d1a58233": [[1034, 1228],
		[28, 304, 653, 776], [-75, 239, 708, 841], [-684, 239, 708, 841], [0, 239, 708, 841],
		[299, 593, 410, 487], [1113, 361, 606, 719], [1263, 361, 606, 719]],
	"c74bb77fd01029f70c04be488697bd617be21a670e0662555c8efdc30fffa1f7": [[828, 1114],
		[288, 497, 433, 583], [132, 77, 745, 1003], [1044, 77, 745, 1003], [588, 77, 745, 1003],
		[1112, 263, 607, 817], [670, 299, 581, 781], [226, 330, 557, 750]],
	"d090cc57ea878fc9a1c53580b37a3f4a52277d137f3238c5828427e3a5bf4a90": [[790, 1272],
		[1106, 81, 620, 999], [650, 81, 620, 999], [1388, 505, 357, 575]],
	"d0cdef2ea9c8e5e88f363230f50ffa9f9a26892656d072052332395ddf63d05b": [[946, 1260],
		[534, -54, 851, 1134]],
	"d16cacc0faea1ab988cc3213ac9f6a67020d89e481f36b52c7b6e48002e22708": [[520, 1102],
		[820, 484, 281, 596]],
	"d236ad66e6f9ddb4bced964e7b4e9b034d8fe3e1bf67d4d50955e03756af0df4": [[946, 1082],
		[639, 346, 642, 734], [1168, 514, 495, 566], [712, 514, 495, 566], [594, 243, 731, 837],
		[1234, 321, 663, 759], [798, 709, 324, 371], [1117, 396, 598, 684]],
	"d26c0d91a4bff4f06475daf1dd4827361fcb5c1deb8ccf4451504e407bc92550": [[652, 1154],
		[1266, 549, 300, 531], [684, 103, 552, 977], [78, 103, 552, 977]],
	"d3f2c02aae1b7a51e107dc3793d56d16b8a82b0851c55109986cde9d8f06d813": [[604, 1228],
		[714, 81, 492, 999], [1212, 252, 407, 828], [690, -21, 541, 1101]],
	"d4f0722d333ef6bd5e8cef394eef472ebc240a471b2d3f7e9651087a41061ba9": [[1072, 1200],
		[1228, 322, 677, 758], [686, 465, 549, 615], [693, 482, 534, 598], [740, 588, 440, 492],
		[622, 322, 677, 758], [646, 377, 628, 703]],
	"d628696491faec4140c34429a1bfb7f6c504996b8363b64c03b27b778bd503c7": [[762, 1114],
		[1073, 77, 686, 1003], [617, 77, 686, 1003], [1149, 299, 534, 781], [693, 299, 534, 781]],
	"d6bf513cf85a37143a6f2b5fbbae6cadbb6f40b60a2c72de2a4c56813fed84cc": [[744, 1094],
		[1279, 236, 574, 844], [1129, 236, 574, 844], [673, 236, 574, 844], [670, 229, 579, 851],
		[1276, 229, 579, 851]],
	"d8c048358b73471b83fcbc0804756ec800bcba71a5ab83f53c2fbde082302a23": [[870, 1148],
		[1177, 449, 478, 631], [1170, 432, 491, 648]],
	"d9e724c04f0f2b2ded6d4384366191a8e04c35b49351c52bc7aefb69c3f52086": [[946, 1082],
		[1234, 321, 663, 759], [661, 396, 598, 684]],
	"defa65702db8e4a9d63cc10847a8c9564aa3a4dc9c05fcf82adf964c99f473f2": [[660, 1018],
		[236, 252, 537, 828]],
	"df04777ce1c4c0f7b88db888d73217f5d745352d57aa2e5d0f230aa6cd5361bc": [[870, 1148],
		[791, 635, 338, 445]],
	"df2339af3b4c82c9c70d9591cdd47df34cea084abf12d1e9057b912dc85fe11b": [[898, 1296],
		[1050, 25, 731, 1055], [1014, -82, 805, 1162], [558, -82, 805, 1162], [2180, 11, 741, 1069],
		[1046, 11, 741, 1069], [1196, 11, 741, 1069], [1266, 648, 299, 432], [1416, 648, 299, 432],
		[1282, 261, 567, 819]],
	"e0b982711512b4eeb628afdcad81e25a48eb5bdce087f2cfaf509d42a2aab6e0": [[676, 1068],
		[518, 176, 572, 904]],
	"e22ccbbaf034ef2b5a3c083170350fdc6b9f52783f678b4ef115a70de1cc49c3": [[652, 1154],
		[1266, 549, 300, 531], [78, 103, 552, 977], [684, 103, 552, 977]],
	"e4dedec82d300f130a2e72a061f3c2417d82104ce0310945de808fec2598ae37": [[744, 1094],
		[1279, 236, 574, 844], [690, 286, 540, 794], [670, 229, 579, 851], [1126, 229, 579, 851],
		[1276, 229, 579, 851], [700, 314, 521, 766], [1156, 314, 521, 766]],
	"e4f122a52d7988bc95307749f7aea9fe3dc05b8f61dc31d3351b100bd471fbf6": [[850, 1252],
		[742, 440, 435, 640], [660, 195, 601, 885], [276, 410, 455, 670], [132, 427, 443, 653],
		[245, 317, 518, 763], [128, 412, 453, 668], [56, 203, 595, 877], [212, 663, 283, 417]],
	"e57fe36e301dd1668594a6b7e3932b2654aefe61bf2eeaa80add01dc85abfbbb": [[660, 1018],
		[236, 252, 537, 828]],
	"e6aa55fd1f87bf397594d4e029c0a372fd6aede023922a3a0879bca49d7355f7": [[762, 1114],
		[1136, 263, 559, 817], [693, 299, 534, 781]],
	"e6cebf4bd61630c3103e7121b8a7cee63e0c6c4a4dabe069caa0d6aa612a5aa6": [[750, 930],
		[722, 490, 476, 590], [624, 246, 672, 834], [638, 280, 645, 800], [252, 454, 505, 626]],
	"e8a1515960c008f89d47c71586f736c24b0b045999f60a6093c53bf715605fb4": [[620, 1068],
		[802, 535, 316, 545]],
	"e8fed8166865913ce2eb9861250a01f1ac79613dd49026017f5c8748ba0cc246": [[886, 1162],
		[728, 472, 464, 608], [650, 265, 621, 815], [1106, 265, 621, 815]],
	"e9b16b00880d763334fd8e00e2513b1ca2d5b0dc6947f29131c7b4e80f00f1b4": [[890, 1148],
		[632, 235, 655, 845], [593, 133, 734, 947]],
	"ea9e6132886f4a5ac58ba556332846efb54d65c51b6e0d94c8e60b5fb092f1b6": [[666, 1068],
		[790, 533, 341, 547], [368, 642, 273, 438], [824, 642, 273, 438]],
	"eeb471cd1f665a3657972db30bb580bdfa5ca5d9c3555e128dc4c7f3ee409580": [[660, 1018],
		[236, 252, 537, 828]],
	"f27e18fdefb918fd478169c0884977c9fb1bcdbfef00fdac496ad27591f67b92": [[636, 1054],
		[1460, 729, 212, 351]],
	"f2960dc20b057d47a69c49d450c3823f4ef3930f321626a7c7c1cdca1d78e4bf": [[970, 1250],
		[614, 189, 691, 891], [696, 398, 529, 682], [90, 398, 529, 682], [621, 206, 678, 874]],
	"f4ec88b46eb63f7bb2506c1ecde4e7bdc8f1ba0a27f908ef24e56a93e50e9dab": [[834, 1148],
		[584, 47, 751, 1033], [128, 47, 751, 1033], [653, 235, 614, 845], [730, 449, 459, 631],
		[274, 449, 459, 631], [724, 432, 471, 648], [268, 432, 471, 648], [794, 625, 331, 455],
		[258, 402, 493, 678], [108, 402, 493, 678], [184, 197, 641, 883], [278, 459, 451, 621]],
	"f7805b189118bf774c17a3806f824867fc9a3ce7f852cf57f5dadb6eedea22f9": [[678, 1068],
		[258, 307, 491, 773], [67, 176, 574, 904]],
	"f80d4aefb8d4c5bf4d339aefbd55a5c388685f12cbc1602f39c09c4809f1b006": [[886, 1162],
		[728, 472, 464, 608], [650, 265, 621, 815], [1256, 265, 621, 815], [618, 182, 685, 898],
		[194, 265, 621, 815], [1106, 265, 621, 815]],
	"fa1a765eba3a31cdc9774e0fbdf02e7b1166f07b2c39e9274f306732b0e4ce63": [[882, 1190],
		[682, 328, 557, 752], [1288, 328, 557, 752], [1245, 618, 342, 462], [1395, 618, 342, 462],
		[789, 618, 342, 462], [734, 470, 452, 610], [1346, 487, 440, 593], [1394, 615, 344, 465],
		[1419, 684, 294, 396], [1308, 383, 517, 697]],
	"fb73bb1dcb341a7cee201e109b7891f92ba0bc88c576d38a269c585f7d660906": [[946, 1082],
		[639, 346, 642, 734], [712, 514, 495, 566], [1168, 514, 495, 566], [1018, 514, 495, 566],
		[594, 243, 731, 837], [1050, 243, 731, 837], [1234, 321, 663, 759], [1254, 709, 324, 371],
		[1098, 352, 637, 728]],
	"fcca441314dc40c16a4f33715c2166bddcd0f32db5e878d8b42563d9dde75766": [[820, 1154],
		[591, 41, 738, 1039]],
	"fe35c442a6c89a1fc9dfcda466300c45430c3bcff9e4b0f342a94c4795ce72ec": [[2560, 1440],
		[0, 0, 1920, 1080]],
	"ff81f93ece8a54b6f8dc22d7f4b1440b50ad56255035f2f5846e87230287c183": [[762, 1114],
		[760, 497, 399, 583], [304, 497, 399, 583], [454, 497, 399, 583], [161, 77, 686, 1003],
		[617, 77, 686, 1003], [1073, 77, 686, 1003], [1970, 263, 559, 817], [1136, 263, 559, 817],
		[1149, 299, 534, 781], [693, 299, 534, 781], [830, 698, 261, 382], [248, 330, 513, 750]],
	"ffa465acf5dcd32d589f2ae07e6685ee06e49f91dc6b487312999f19f94dc50d": [[1034, 1200],
		[28, 322, 653, 758], [89, 465, 530, 615], [-684, 259, 708, 821], [0, 259, 708, 821],
		[96, 482, 515, 598], [758, 611, 404, 469], [1263, 377, 606, 703]],
	"ffb6b8595421804744958486ff976d82ac028b15624c69be033e039811d1089f": [[870, 1148],
		[640, 235, 640, 845], [1177, 449, 478, 631], [1170, 432, 491, 648]],
}


func _ot_portrait_size(asset: Dictionary) -> Vector2:
	if asset.get("operation") != "file" or asset.has("asset_key") or asset.has("image_selection_request") \
			or asset.get("runtime_binding") != null or asset.has("ot_portrait_effect_word"):
		return Vector2.ZERO
	var path: String = asset.get("files",{}).get("main","")
	var digest := path.get_file().get_basename()
	if not _OT_PORTRAIT_FRAMES.has(digest) or path != "res://media/%s/%s.png" % [digest.left(2),digest]:
		return Vector2.ZERO
	var native := _vector(_OT_PORTRAIT_FRAMES[digest],Vector2.ZERO)
	if _vector(asset.get("geometry",{}).get("raster_size"),Vector2.ZERO) != native*2.0:
		return Vector2.ZERO
	return native


func _ot_fallback_layouts(asset: Dictionary) -> Array:
	if asset.has("asset_key") or asset.has("image_selection_request") or asset.has("ot_portrait_effect_word") \
			or asset.get("runtime_binding") != null:
		return []
	if asset.has("exact_product_actor_recipe"):
		# The bundled AKI02 face patches have a separate authenticated dispatch.
		# Its save restoration also knows the untranslated 16:9 source_size.
		var recipe: Variant = asset.exact_product_actor_recipe
		if preload("res://formal/aki02_product_actor.gd").valid_recipe(asset) and recipe.source == "OT" \
				and _stage_numbers(recipe.source_size, [729, 898]) and recipe.slot == 1:
			return [[140, 182, 729, 898]]
		return []
	var files: Variant = asset.get("files")
	if asset.get("operation") != "file" or not files is Dictionary or files.size() != 1 or not files.get("main") is String:
		return []
	var path: String = files.main
	var digest := path.get_file().get_basename()
	var layouts: Array = _OT_FRAME_LAYOUTS.get(digest, [])
	if layouts.is_empty() or path != "res://media/%s/%s.png" % [digest.left(2), digest] \
			or not _stage_numbers(asset.get("geometry", {}).get("raster_size"), layouts[0]):
		return []
	return layouts.slice(1)


func _ot_portrait_frame(args: Dictionary, asset: Dictionary) -> Dictionary:
	if _canvas(args) != Vector2(1920,1080) or args.get("clip_to_canvas",false):
		return args
	var rect := _decode_rect(args.get("rect"))
	if not rect.is_finite() or absf(rect.end.y-1080.0) > 0.01:
		return args
	var native := _ot_portrait_size(asset)
	var error := (rect.size-native*1.8).abs()
	if native == Vector2.ZERO or maxf(error.x,error.y) > 0.51:
		# Permit only complete, verified layouts. The 0.001 allowance is for
		# round-tripping a saved float through the viewport, not a scale range.
		var known := false
		for expected: Array in _ot_fallback_layouts(asset):
			var delta := (rect.position - Vector2(expected[0], expected[1])).abs()
			var extent := (rect.size - Vector2(expected[2], expected[3])).abs()
			if maxf(delta.x, delta.y) <= 0.001 and maxf(extent.x, extent.y) <= 0.001:
				known = true
				break
		if not known:
			return args
	# Retain the authored scale and both axes, removing only the 16:9 wings.
	rect.position.x -= 240.0
	return args.merged({"canvas":[1440,1080],"rect":_encode_rect(rect),"clip_to_canvas":true},true)


func _ot_projected_portrait(layer: Dictionary) -> bool:
	if not layer.get("clip_to_canvas",false) or _canvas(layer) != Vector2(1440,1080):
		return false
	var asset: Dictionary = layer.get("asset", {})
	return _ot_portrait_size(asset) != Vector2.ZERO or not _ot_fallback_layouts(asset).is_empty()

