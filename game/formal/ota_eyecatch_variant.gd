extends "res://formal/ota_eyecatch.gd"
## Shared visual execution for the audited OTA mode-2 parent recipes.

var _recipe: Dictionary
var _illustration: Dictionary


func _init(recipe: Dictionary) -> void:
	_recipe = recipe


func play(stage: Control, catalog, action: Dictionary, location: Dictionary) -> Dictionary:
	if _active:
		return _failure("ota_eyecatch_already_active")
	_parent_site = int(_recipe.get("site", -1))
	_parent_resume = int(_recipe.get("resume", -1))
	if not _bound_parent(location, action) or not is_instance_valid(stage) or not stage.is_inside_tree():
		return _failure("ota_eyecatch_parent_unbound")
	var layers: Array = _recipe.layers
	var assets := _load_assets(location, catalog, action.args.get("resources", []))
	if int(assets.size()) != layers.size():
		return _failure("ota_eyecatch_original_layers_unavailable")
	if not _bind_illustration(layers):
		return _failure("ota_eyecatch_illustration_motion_unbound")
	var motions: Array = _recipe.motion
	var motion_ms := 0
	for motion: Dictionary in motions:
		if not assets.has(int(motion.use_id)) or int(motion.duration_ms) <= 0:
			return _failure("ota_eyecatch_motion_unbound")
		motion_ms = maxi(motion_ms, int(motion.delay_ms) + int(motion.duration_ms))
	if motion_ms <= 0:
		return _failure("ota_eyecatch_motion_unbound")

	_stage = stage
	_session += 1
	var run := _session
	_started = Time.get_ticks_msec()
	_trace.clear()
	_active = true
	_pressed_edge = false
	_modifier_held = false
	_modifier = KEY_CTRL if action.args.get("confirm_modifier_ctrl", false) == true else KEY_SHIFT
	var fast: bool = action.args.get("initial_fast", false) == true
	var timing: Dictionary = _recipe.timing
	_mark("prepare", 5332)
	if not fast:
		_mount(assets)
		_mark("cross_in", 5512)
		var ingress: bool = await _wait_phase(run, int(timing.cross_in_ms))
		if not _alive(run):
			return _failure("superseded")
		_card.modulate.a = 1.0

		_mount_late(assets)
		_mark("motion", 9140)
		_trace.back()["registered_sites"] = motions.map(func(row): return int(row.site))
		if not _illustration.is_empty():
			_trace.back()["illustration_site"] = int(_illustration.site)
		_trace.back()["ingress_latched"] = ingress
		await _stage.get_tree().process_frame
		if not _alive(run):
			return _failure("superseded")
		if not ingress:
			await _wait_phase(run, motion_ms)
			if not _alive(run):
				return _failure("superseded")
		_apply_motion(motion_ms)
		_trace.back()["retire_site"] = 9364

		_mark("hold", 9440)
		await _wait_phase(run, int(timing.hold_ms), true)
		if not _alive(run):
			return _failure("superseded")

		_mark("cross_out", 9696)
		await _wait_phase(run, int(timing.cross_out_ms))
		if not _alive(run):
			return _failure("superseded")
		_card.modulate.a = 0.0

	_mark("clear", 9860)
	_release_layers()
	assets.clear()
	_mark("release", 10116)
	_trace.back()["asset_release_pc"] = 10296
	_mark("ret", CHILD_RET)
	_active = false
	_pressed_edge = false
	_modifier_held = false
	var receipt := {"ok": true, "status": "complete", "site": _parent_site, "child_ret": CHILD_RET,
		"return_site": _parent_resume, "released": true, "initial_fast": fast, "layers": layers.size(),
		"trace": _trace.duplicate(true)}
	for field: String in ["eye_call", "epoch", "visit_id", "operation_id"]:
		if action.has(field):
			receipt[field] = action[field]
		elif action.args.has(field):
			receipt[field] = action.args[field]
	return receipt


func _bound_parent(location: Dictionary, action: Dictionary) -> bool:
	var site: Dictionary = action.get("origin", {}).get("site", {})
	var parameters: Variant = action.get("args", {}).get("parameters")
	if not parameters is Dictionary:
		return false
	var args: Variant = parameters.get("args")
	var expected: Variant = _recipe.get("args")
	if not args is Array or not expected is Array or args.size() != 5 or expected.size() != 5:
		return false
	for i in expected.size():
		if args[i] != expected[i]:
			return false
	var layers: Variant = _recipe.get("layers")
	var timing: Variant = _recipe.get("timing")
	var step := "ota:%s:%d" % [location.get("scene"), _parent_site]
	return layers is Array and layers.size() in [7, 8, 9] and _recipe.get("motion") is Array \
		and timing is Dictionary and timing.get("cross_in_ms") == CROSS_IN_MS \
		and timing.get("hold_ms") == HOLD_MS and timing.get("cross_out_ms") == CROSS_OUT_MS \
		and _recipe.get("child_ret") is Array and _recipe.child_ret.size() == 2 \
		and _recipe.child_ret[0] == "eye" and _recipe.child_ret[1] == CHILD_RET \
		and _recipe.get("scene") == location.get("scene") \
		and location.get("source") == "OTA" and location.get("step") == step and action.get("id") == step \
		and action.get("command") == "ota.chapter_eyecatch" and action.get("wait") == "complete" \
		and site.get("coordinate") == "TOB_FILE" and site.get("offset") == _parent_site \
		and site.get("record_sha256") == _recipe.get("record_sha256") \
		and parameters.get("mode") == 2 and parameters.get("start") == _parent_site \
		and parameters.get("end") == _parent_resume


func _bind_illustration(layers: Array) -> bool:
	_illustration = _recipe.get("illustration_motion", {})
	var pictures := layers.filter(func(layer: Dictionary) -> bool: return layer.key == 1200)
	if pictures.is_empty():
		return _illustration.is_empty()
	if pictures.size() != 1 or _illustration.is_empty():
		return false
	var picture: Dictionary = pictures[0]
	var first: Array = _illustration.get("from", [])
	var destination: Array = _illustration.get("position", [])
	return int(_recipe.args[2]) != 0 and picture.registered == "motion" \
		and _illustration.get("use_id") == picture.use_id and _illustration.get("site") == 7680 \
		and _illustration.get("delay_ms") == 0 and _illustration.get("duration_ms") == 1250 \
		and _illustration.get("curve") == -2 and _illustration.get("alpha") == 255 \
		and first.size() == 3 and first[0] == 15 and first[1] == 17 and first[2] == 0 \
		and destination.size() == 2 and _vector(destination) == Vector2i(-114, 17) \
		and _vector(picture.position) == Vector2i(15, 17) and picture.opacity == 0


func _load_assets(location: Dictionary, catalog, resources: Array) -> Dictionary:
	var declared := {}
	for resource: Dictionary in resources:
		if resource.get("role") == "system.eye_draw_recipe_image":
			declared[int(resource.use_id)] = resource
	var assets := {}
	for layer: Dictionary in _recipe.layers:
		var use_id: int = layer.use_id
		var source: Dictionary = declared.get(use_id, {})
		if source.get("asset_key") != layer.asset_key or source.get("site") != layer.resource_site or assets.has(use_id):
			return {}
		var binding: Dictionary = catalog.find(location, {"use_id": use_id, "asset_key": layer.asset_key,
			"site": layer.resource_site, "role": source.role}, "image", true)
		if binding.get("status") != "staged" or binding.get("reason") == "explicit_product_fallback" \
				or binding.get("operation") != "file" or binding.get("r05_canonical_id") != layer.canonical_id:
			return {}
		var descriptor: Dictionary = catalog.descriptor(binding)
		if descriptor.files.main.get_file().get_basename() != layer.png_sha256:
			return {}
		var logical := _vector(layer.size)
		var expected := logical
		var request: Dictionary = descriptor.get("image_selection_request", {})
		var image: Texture2D
		if request.is_empty():
			image = catalog.texture(descriptor)
		else:
			var pick: Dictionary = catalog.picture_selection(request, {"original_site_admitted": true})
			var rendition: Dictionary = pick.get("rendition", {})
			var parts: Array = rendition.get("parts", [])
			if rendition.get("operation") != "file" or parts.size() != 1 or parts[0].get("role") != "main":
				return {}
			var native_view: Dictionary = pick.get("solid_source_view", {})
			var physical: Variant = native_view.get("native_size", parts[0].get("raster_size"))
			if not physical is Array or physical.size() != 2:
				return {}
			expected = _vector(physical)
			if logical.x <= 0 or logical.y <= 0 or expected.x < logical.x or expected.y < logical.y \
					or expected.x * logical.y != expected.y * logical.x:
				return {}
			image = catalog.picture_selection_texture(pick)
		if image == null or Vector2i(image.get_size()) != expected:
			return {}
		assets[use_id] = image
	return assets


func _mount(assets: Dictionary) -> void:
	_overlay = ColorRect.new()
	_overlay.name = "OTAEyeCatch"
	_overlay.color = Color.BLACK
	_overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_stage.add_child(_overlay)
	_overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_surface = SubViewport.new()
	_surface.size = CANVAS
	_surface.world_2d = World2D.new()
	_surface.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	_surface.gui_disable_input = true
	_overlay.add_child(_surface)
	var black := ColorRect.new()
	black.color = Color.BLACK
	black.size = Vector2(CANVAS)
	black.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_surface.add_child(black)
	_card = _image_control(_overlay, _surface.get_texture(), Vector2.ZERO, Vector2.ZERO, 0.0)
	for entry: Dictionary in _recipe.layers:
		if entry.registered == "prepare":
			_add_layer(entry, assets)
	_overlay.resized.connect(_layout)
	_layout()


func _mount_late(assets: Dictionary) -> void:
	for i in _recipe.layers.size():
		var entry: Dictionary = _recipe.layers[i]
		var use_id := int(entry.use_id)
		if not _pictures.has(use_id):
			_add_layer(entry, assets)
		_surface.move_child(_pictures[use_id], i + 1)


func _add_layer(entry: Dictionary, assets: Dictionary) -> void:
	var use_id := int(entry.use_id)
	_pictures[use_id] = _image_control(_surface, assets[use_id], Vector2(_vector(entry.size)),
		Vector2(_vector(entry.position)), float(entry.opacity) / 255.0)


func _apply_motion(milliseconds: int) -> void:
	for motion: Dictionary in _recipe.motion:
		var elapsed := milliseconds - int(motion.delay_ms)
		if elapsed < 0:
			continue
		var layer: TextureRect = _pictures[int(motion.use_id)]
		var amount := clampf(float(elapsed) / float(motion.duration_ms), 0.0, 1.0)
		var factor := 1.0 - (1.0 - amount) * (1.0 - amount)
		var target := _vector(motion.position)
		layer.position = Vector2(roundi(lerpf(800.0, target.x, factor)), target.y)
		layer.modulate.a = float(int(float(motion.alpha) * factor)) / 255.0
	if not _illustration.is_empty():
		var picture: TextureRect = _pictures[int(_illustration.use_id)]
		var sample := illustration_frame(_illustration, milliseconds)
		picture.position = Vector2(sample.x, sample.y)
		picture.modulate.a = float(sample.z) / 255.0


static func illustration_frame(motion: Dictionary, elapsed: int) -> Vector3i:
	var amount := clampf(float(elapsed) / float(motion.duration_ms), 0.0, 1.0)
	var inverse := 1.0 - amount
	var factor := 1.0 - inverse * inverse
	var from: Array = motion["from"]
	var destination: Array = motion.position
	# The H446 one-point actor motion truncates position and alpha toward zero.
	return Vector3i(int(lerpf(from[0], destination[0], factor)),
		int(lerpf(from[1], destination[1], factor)), int(lerpf(from[2], motion.alpha, factor)))


static func _vector(pair: Array) -> Vector2i:
	return Vector2i(int(pair[0]), int(pair[1]))
