extends Control
const PortraitHooks := preload("res://motion/actors/hooks.gd")
const StoryEvents := preload("res://motion/events/hooks.gd")

const MediaAccess := preload("res://formal/np_r10_media_access.gd")
const Graph := preload("res://formal/np_r10_graph.gd")
const SavedStage := preload("res://formal/np_saved_stage.gd")
const Fields := preload("res://formal/receipt_fields.gd")
const FaceRegistry := preload("res://formal/np_r10_face_registry.gd")
const NpWave := preload("res://formal/np_wave_background.gd")
const CANVAS := Vector2(1280, 720)
const SNAPSHOT_SCHEMA := "np-r10-visual/1"
const STORY := "np-v101-bgi1539:data01100.arc:"
const BLACK_LITERAL := "7b2817bf9b80e66d07f28095dcd1244590692778dc617a53cbd666ad280872ed"
const WHITE_LITERAL := "07ee686b3ce29f11070f5edcd6f0da03659e67becfba76650c1c6b5ac079847a"
const STAGE_TRANSITION_SCALE := 1.5
const SHAKE_TICK_MS := 4
const SHAKE_LEG := 7
# The only two DrawBS queues submitted by another DrawBS in this graph.
# Other deferred draws belong to the following scene capture.
const DRAW_BY_ACTOR := {717272:717273, 717321:717322}
const VisualOptions := preload("res://system/visual_options.gd")
const AUDIO_KINDS := ["audio.prepare_pair", "audio.enable_prepared_pair", "audio.fade_dispatch",
	"audio.queue_dispatch", "audio.stop_request", "voice.original_1a8"]

var _media := MediaAccess.new()
var _audio: Object
var _canvas: Control
var _root_layer: ColorRect
var _background_image: TextureRect
var _layers: Control
var _retired_layers: CanvasGroup
var _film: ColorRect
var _flash: ColorRect
var _eye_top: TextureRect
var _eye_bottom: TextureRect
var _credits_image: TextureRect
var _front_face: TextureRect
var _credit_player: AudioStreamPlayer
var _date_overlay: TextureRect
var _date_owner: Dictionary = {}
var _label_style: Dictionary = {}
var _actor_nodes: Dictionary = {}
var _background: Dictionary = {}
var _actors: Dictionary = {}
var _pending: Dictionary = {}
var _queued_actor: Dictionary = {}
var _film_state: Dictionary = {}
var _eye_state: Dictionary = {}
var _face_state: Dictionary = {}
var _source_meta: Dictionary = {}
var _wave: Dictionary = {}
var _scroll: Dictionary = {}
var _sprite_motion: Dictionary = {}
var _shake_waits := {}
var _quake_state: Dictionary = {}
var _credits: Dictionary = {}
var _accepted_driver_cancel: Dictionary = {}
var _last_request: Dictionary = {}
var _restored := false
var _waiter: Dictionary = {}
var _held: Dictionary = {}
var _ctrl_held: Dictionary = {}
var _clock_ms := 0.0
var _generation := 0
var _paused := false
var _muted := false


func _ready() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	var letterbox := ColorRect.new()
	letterbox.mouse_filter = MOUSE_FILTER_IGNORE
	letterbox.color = Color.BLACK
	add_child(letterbox)
	letterbox.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_canvas = Control.new()
	_canvas.mouse_filter = MOUSE_FILTER_IGNORE
	_canvas.clip_contents = true
	_canvas.size = CANVAS
	add_child(_canvas)
	_root_layer = _colored(Color.BLACK, _canvas)
	_retired_layers = CanvasGroup.new()
	_retired_layers.z_index = 1136
	_canvas.add_child(_retired_layers)
	_background_image = _picture(_canvas)
	_layers = Control.new()
	_layers.mouse_filter = MOUSE_FILTER_IGNORE
	_canvas.add_child(_layers)
	_film = _colored(Color.TRANSPARENT, _canvas)
	_film.z_index = 1216
	_flash = _colored(Color.TRANSPARENT, _canvas)
	_flash.z_index = 1232
	_eye_top = _picture(_canvas)
	_eye_top.z_index = 1832
	_eye_bottom = _picture(_canvas)
	_eye_bottom.z_index = 1832
	_credits_image = _picture(_canvas)
	_credits_image.z_index = 1024
	_front_face = _picture(_canvas)
	_front_face.z_index = 1100
	# Keep the original face state for existing bookmarks, outside the shared reader's display.
	_front_face.hide()
	_credit_player = AudioStreamPlayer.new()
	if not Engine.has_meta(&"wingless_movie_recording"):
		_credit_player.bus = "FormalMusic"
	add_child(_credit_player)
	resized.connect(_fit)
	_fit()
	hide()


func configure(host: Node, catalog: Object, muted: bool, opening_index: Dictionary = {}) -> void:
	_media.configure(catalog, opening_index)
	use_media(host,_media,muted)


func use_media(host:Node, media:MediaAccess, muted:bool)->void:
	_media=media
	_muted=muted
	var source := "res://formal/np_r10_audio.gd"
	if ResourceLoader.exists(source):
		_audio = load(source).new()
		_audio.configure(host, _media.audio)
		if _audio.has_method("set_muted"):
			_audio.set_muted(muted)


func _fit() -> void:
	var factor := minf(size.x / CANVAS.x, size.y / CANVAS.y)
	_canvas.scale = Vector2.ONE * factor
	_canvas.position = (size - CANVAS * factor) * 0.5


func _colored(color: Color, container: Node) -> ColorRect:
	var rect := ColorRect.new()
	rect.mouse_filter = MOUSE_FILTER_IGNORE
	rect.color = color
	rect.size = CANVAS
	container.add_child(rect)
	return rect


func _picture(container: Node) -> TextureRect:
	var picture := TextureRect.new()
	picture.mouse_filter = MOUSE_FILTER_IGNORE
	picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	picture.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	container.add_child(picture)
	return picture


func _request(location: Dictionary, action: Dictionary) -> Dictionary:
	var ticket: Variant = action.get("np_request")
	if not ticket is Dictionary or ticket.size() != 6 or not ticket.has_all([
			"graph_sha256", "node", "request", "epoch", "visit_id", "frame_id"]):
		return {}
	for field: String in ticket:
		if not ticket[field] is String or (field != "frame_id" and ticket[field].is_empty()):
			return {}
	if ticket.graph_sha256 != MediaAccess.GRAPH_SHA or ticket.node != location.get("step") \
			or location.get("source") != "NP" or ticket.epoch != location.get("epoch") \
			or ticket.visit_id != location.get("visit_id"):
		return {}
	var scene: String = location.get("scene", "")
	var driver_cleanup: bool = ticket.node == "scrmain/FILE/658" and scene == STORY + "end_oretuba" \
		and action.get("args", {}).get("node", {}).get("control", {}).get("kind") == "active_driver_cleanup"
	if not driver_cleanup and not scene.ends_with(":" + String(ticket.node).get_slice("/", 0)):
		return {}
	return ticket


func run(_host: Node, location: Dictionary, action: Dictionary, context_provider: Variant) -> Dictionary:
	var ticket := _request(location, action)
	if ticket.is_empty():
		return _reject({}, "np_original_request_unbound")
	if not _last_request.is_empty() and _last_request.epoch == ticket.epoch and _last_request.request == ticket.request:
		return _reject(ticket, "np_original_request_replayed")
	_last_request = ticket.duplicate()
	var args: Dictionary = action.get("args", {})
	args = args.duplicate(false)
	args["live_context"] = context_provider
	var kind: String = args.get("receipt_kind", "")
	var semantics: Dictionary = args.get("semantics", {})
	var operands: Array = args.get("resolved_operands", semantics.get("source_push_order", []))
	if kind in AUDIO_KINDS:
		if _audio == null:
			return _reject(ticket, "np_original_audio_unavailable")
		return await _audio.run(location, action, context_provider)
	var rows := _resource_rows(location, args, semantics)
	if rows.size() != semantics.get("asset_uses", []).size():
		return _reject(ticket, "np_original_use_rows_unbound")
	if kind == "source.hold_or_release_caller_frame":
		if ticket.frame_id.is_empty() or not _waiter.is_empty() or is_instance_valid(_date_overlay):
			return _reject(ticket, "np_parent_has_live_device")
		return _pass(ticket, "released")
	if kind == "driver.original_cleanup_complete":
		return await _driver_cleanup(ticket, args)
	if kind == "framework.original_date_worker_result":
		return await _date_worker(ticket, args, rows)
	if kind in ["framework.original_date_path", "framework.original_date_post_worker"]:
		return await _date_worker(ticket, args, rows)
	if kind == "graphics.original_fadescene_skipping":
		return await _fade_ss(ticket, args)
	var rule: String = semantics.get("rule", "")
	if rule == "credits" or kind == "credits.rolling_tail":
		return await _credit_call(ticket, args, rows)
	match rule:
		"date_and_tone", "font", "face_bind":
			return _metadata(ticket, str(args.get("operation", "")), operands)
		"film_in", "film_out", "flash":
			return await _color_effect(ticket, rule, operands, args)
		"draw_bg", "draw_scene", "fade_scene":
			return await _draw_scene(ticket, rule, operands, rows, args)
		"wave", "scroll", "wait_for_scroll":
			return await _background_motion(ticket, rule, operands, rows)
		"draw_bustshot", "move_bustshot", "fade_bustshot", "recip_bustshot", "shake_bustshot", "stop_bustshot_shake":
			# The framework inverts the final argument before 2C3 / 2C8.
			# Defer the first slot until its partner submits the batch.
			if rule in ["move_bustshot", "fade_bustshot"] and operands.size() == (10 if rule == "move_bustshot" else 9) \
					and _number(operands[0]) and operands[-1] == 1:
				var key := str(int(operands[0]))
				if not _actors.has(key):
					return _pass(ticket, "accepted", {"active_slot":false, "new_file_loads":0})
				if not _queued_actor.is_empty():
					return _reject(ticket, "np_actor_batch_occupied")
				_queued_actor = {"rule":rule, "values":operands.duplicate(), "use_id":_actors[key].row.use_id}
				return _pass(ticket, "accepted", {"slot":int(key), "deferred_until_actor_submit":true})
			return await _actor_call(ticket, rule, operands, rows, args)
		"eyecatch":
			return await _draw_eye(ticket, operands, rows, args)
		"wait":
			if operands.size() != 2 or not _number(operands[0]):
				return _reject(ticket, "np_wait_time_unbound")
			return await _wait_input(ticket, float(operands[0]), "clock", args, int(operands[1]) != 0)
		"quake", "stop_quake":
			return await _quake(ticket, rule, operands, args)
	return _reject(ticket, "np_original_presentation_rule_unbound", rule)


func _resource_rows(location: Dictionary, args: Dictionary, semantics: Dictionary) -> Array[Dictionary]:
	var supplied: Variant = args.get("resources", [])
	if not supplied is Array:
		return []
	var rows: Array[Dictionary] = []
	var offset := int(str(location.get("step", "")).get_slice("/", 2))
	var coordinate := str(location.get("step", "")).get_slice("/", 1)
	for use_id: Variant in semantics.get("asset_uses", []):
		var admitted: Dictionary = _media.material(int(use_id))
		var caller: Dictionary = {}
		for record: Variant in supplied:
			if record is Dictionary and int(record.get("use_id", -1)) == int(use_id):
				caller = record
				break
		if admitted.is_empty():
			admitted = caller
		elif not caller.is_empty() and (admitted.get("asset_key") != caller.get("asset_key") \
				or admitted.get("role") != caller.get("role") or admitted.get("call_id") != caller.get("call_id")):
			return []
		var site: Dictionary = admitted.get("site", {})
		if admitted.get("scene") != location.get("scene") or int(site.get(coordinate, -1)) != offset:
			return []
		rows.append(admitted)
	return rows


func _role(rows: Array[Dictionary], wanted: String) -> Dictionary:
	for row in rows:
		if row.get("role") == wanted:
			return row
	return {}


func _pass(ticket: Dictionary, value: Variant, more := {}) -> Dictionary:
	return {"ok": true, "status": "complete", "np_request": ticket, "value": value}.merged(more)


func _reject(ticket: Dictionary, status: String, reason := "") -> Dictionary:
	return {"ok": false, "status": status, "np_request": ticket, "reason": status if reason.is_empty() else reason}


func _number(value: Variant) -> bool:
	return value is int or (value is float and is_finite(value) and value == floorf(value))


func _integer_operands(operands: Array, expected: Array) -> bool:
	if operands.size() != expected.size():
		return false
	for index: int in operands.size():
		if not _number(operands[index]) or int(operands[index]) != int(expected[index]):
			return false
	return true


func _point(value: Variant, fallback := Vector2.ZERO) -> Vector2:
	return Vector2(float(value[0]), float(value[1])) if value is Array and value.size() == 2 else fallback


func _xy(point: Vector2) -> Array[float]:
	return [point.x, point.y]


func _set_picture(picture: TextureRect, row: Dictionary, texture: Texture2D, point := Vector2.ZERO) -> void:
	var geometry: Dictionary = row.get("geometry", {})
	picture.texture = texture
	picture.position = point + _point(geometry.get("native_origin"))
	picture.size = _point(geometry.get("native_size"), texture.get_size())
	picture.show()
	if picture == _background_image:
		_event_background(row)


func _metadata(ticket: Dictionary, operation: String, operands: Array) -> Dictionary:
	match operation:
		"np.call._SetTimeZone", "np.call._SetDate", "np.call._SetSceneName":
			_source_meta[operation] = operands.duplicate(true)
		"np.call._SetTimeZoneForFace":
			if operands.size() != 1 or not _number(operands[0]) or int(operands[0]) not in [0, 1, 2, 3]:
				return _reject(ticket, "np_original_face_time_zone_unbound")
			_source_meta["face_time_zone"] = int(operands[0])
		"np.call._Font":
			_label_style = {"operands": operands.duplicate(true)}
		"np.call._SetBustshotForSynchronizedFaceDrawing":
			if operands.size() != 2 or not operands[0] is Dictionary:
				return _reject(ticket, "np_original_face_bind_operands_missing")
			var key := str(operands[0].get("sha256", ""))
			if key.length() != 64:
				return _reject(ticket, "np_original_face_name_unbound")
			var bindings: Dictionary = _source_meta.get_or_add("face_bindings", {})
			# The original eight slots promote an updated binding to the newest position.
			var order: Array = _source_meta.get_or_add("face_binding_order", bindings.keys())
			order.erase(key)
			bindings.erase(key)
			var alias := _face_alias(operands[1])
			if not alias.is_empty():
				if bindings.size() >= 8:
					bindings.erase(order.pop_front())
				bindings[key] = {"alias": alias, "node": ticket.node}
				order.append(key)
		_:
			return _reject(ticket, "np_original_metadata_operation_unbound", operation)
	return _pass(ticket, "accepted")


func _face_alias(value: Variant) -> String:
	if not value is String or value.is_empty() or value.nocasecmp_to("Null") == 0:
		return ""
	return value.to_lower().left(7)


func present_page(location: Dictionary, line: Dictionary) -> Dictionary:
	var node: String = location.get("step", "")
	if location.get("source") != "NP" or not str(location.get("scene", "")).begins_with(STORY) \
			or line.get("face_policy") != "query_original_name_and_active_binding_or_slot":
		return {}
	var original_name: String = line.get("original_speaker", "")
	var speaker: String = FaceRegistry.SPEAKER_SHA.get(original_name, "")
	if speaker.is_empty():
		return _clear_face_for_page(node, "no_original_speaker" if original_name.is_empty() else "original_name_unbound")
	var owner := _selected_face_owner(speaker)
	if owner.is_empty():
		return _clear_face_for_page(node, "original_gate_unresolved")
	var result := {"node": node, "original_branch": owner.branch, "original_face_alias": owner.alias}
	var asset: Array = FaceRegistry.ASSET_BY_ALIAS.get(owner.alias, [])
	if asset.is_empty():
		return _record_face_miss(result, "original_face_archive_member_unbound")
	if int(_source_meta.get("face_time_zone", 0)) != 0:
		return _record_face_miss(result, "original_face_time_zone_composition_unbound")
	for row: Dictionary in _media.face_rows(node, line):
		if row.get("scene") != location["scene"]:
			continue
		var material := row
		if row.get("role") == "synchronized_face_choice":
			material = _media.original_face_asset(asset[0])
		if material.get("asset_key") != asset[0] or _original_face_rgba(material).is_empty():
			continue
		var selection := _media.face_selection_record(material)
		var highres := _approved_face_hd(material, row, owner, asset[1], selection)
		if highres and _show_face(row, material, owner, true, selection):
			return _face_state.duplicate(true)
		if _show_face(row, material, owner, false):
			if highres:
				_face_state["fallback"] = "highres_file_or_crop_unavailable"
			return _face_state.duplicate(true)
		return _record_face_miss(result.merged({"use_id": row.use_id, "asset_key": asset[0]}),
			"approved_original_face_unreadable")
	return _record_face_miss(result.merged({"asset_key": asset[0]}), "active_original_face_not_materialized_for_page")


func _clear_face_for_page(node: String, status: String) -> Dictionary:
	_front_face.texture = null
	_front_face.hide()
	_face_state = {"node": node, "status": status}
	return _face_state.duplicate()


func _record_face_miss(result: Dictionary, status: String) -> Dictionary:
	# A native validator failure retains the prior live handle, if there was one.
	result["status"] = status
	if _front_face.texture == null:
		_face_state = result.duplicate()
	else:
		_face_state["last_lookup"] = result.duplicate()
	return result


func _selected_face_owner(name: String) -> Dictionary:
	var bindings: Dictionary = _source_meta.get("face_bindings", {})
	var explicit: Variant = bindings.get(name, {})
	var explicit_alias: String = explicit.get("alias", "") if explicit is Dictionary else _face_alias(explicit)
	var registration := _face_registration(explicit_alias, name)
	if not registration.is_empty():
		var binding_node: String = explicit.get("node", "") if explicit is Dictionary else ""
		return {"alias": explicit_alias, "speaker_sha": name, "registration": registration,
			"branch": "explicit_binding", "node": binding_node}
	# Numeric slots preserve the native search order within each of the two ordinary groups.
	for slot: int in range(64):
		var sprite: TextureRect = _actor_nodes.get(str(slot))
		if sprite == null or not sprite.visible or sprite.texture == null:
			continue
		var spec: Dictionary = _actors[str(slot)]
		var alias: String = spec.get("face_alias", "")
		if alias.is_empty():
			break # An active pre-conversion row has unknown native name and priority.
		registration = _face_registration(alias, name)
		if not registration.is_empty():
			return {"alias": alias, "speaker_sha": name, "registration": registration,
				"branch": "ordinary_slot_fallback", "node": spec.row.node, "slot": slot,
				"deferred": spec.get("deferred_draw", false)}
	return {}


func _face_registration(alias: String, name: String) -> Array:
	if alias.is_empty() or name.is_empty():
		return []
	return FaceRegistry.REGISTRATIONS.get(alias.sha256_text(), {}).get(name, [])


func _approved_face_hd(material: Dictionary, request: Dictionary, owner: Dictionary, raw_hash: String, selection: Dictionary) -> bool:
	var contract: Dictionary = material.get("conditional_hd", {})
	var gate: Dictionary = contract.get("original_gate_conditions", {})
	var policy: Dictionary = selection.get("gate_policy", {})
	if request.get("use_id") != material.get("use_id"):
		return false
	if policy.get("kind") == "np_active_original_raster_zero_overlay":
		gate = policy.get("original_gate_conditions", {}).get("original_recipe", {})
		if (policy.get("expected_active_key") != material.get("asset_key")
				or policy.get("expected_rgba") != _original_face_rgba(material)
				or policy.get("original_gate_basis") != owner.branch):
			return false
	elif (contract.get("original_asset_key") != material.get("asset_key") or raw_hash != contract.get("original_raw_sha256")
			or _face_alias(contract.get("original_asset_name")) != owner.alias
			or contract.get("original_rgba8_sha256") != _original_face_rgba(material)):
		return false
	if (owner.branch != gate.get("basis") or owner.speaker_sha != gate.get("speaker_sha256")
			or owner.registration[0] != gate.get("registration_CODE")):
		return false
	var script := str(request.node).get_slice("/", 0)
	if owner.branch == "explicit_binding":
		return _number(gate.get("binding_CODE")) and owner.node == "%s/CODE/%d" % [script, int(gate["binding_CODE"])]
	return _number(gate.get("draw_CODE")) and owner.node == "%s/CODE/%d" % [script, int(gate["draw_CODE"])] \
		and owner.slot == gate.get("slot") and owner.deferred == gate.get("deferred_draw", false)


func _original_face_rgba(row: Dictionary) -> String:
	var parts: Array = row.get("parts", [])
	if parts.size() != 1:
		return ""
	var hash: String = parts[0].get("image", {}).get("rgba8_sha256", "")
	return hash if hash.length() == 64 and str(row.get("canonical_id", "")).ends_with("-" + hash) else ""


func _show_face(request: Dictionary, material: Dictionary, owner: Dictionary, highres: bool, selection := {}, saved_face := {}) -> bool:
	var height := int(owner.registration[1])
	var native := [480, 0, 400, height]
	var canonical: String = material["canonical_id"]
	if highres:
		var policy: Dictionary = selection.get("gate_policy", {})
		var contract: Dictionary = material.get("conditional_hd", {})
		var witnessed_crop: Array = contract.get("native_crop_xywh", [])
		canonical = contract.get("highres_canonical_id", "")
		if policy.get("kind") == "np_active_original_raster_zero_overlay":
			witnessed_crop = policy.get("original_gate_conditions", {}).get("original_recipe", {}).get("crop_xywh", [])
			canonical = selection.get("rendition", {}).get("target_id", "")
		if not _integer_operands(witnessed_crop, native) or canonical.is_empty():
			return false
	var context := {"original_site_admitted": true, "original_gate_accepted": highres,
		"active_key": FaceRegistry.ASSET_BY_ALIAS.get(owner.alias, [null])[0],
		"active_rgba": _original_face_rgba(material), "face_overlay_selector": _source_meta.get("face_time_zone", 0)}
	if not highres and owner.get("permit_native_face_derivation", true):
		var registered_asset: Array = FaceRegistry.ASSET_BY_ALIAS.get(owner.alias,[])
		var face_recipe: Dictionary = material.get("conditional_hd",{})
		if (not registered_asset.is_empty() and registered_asset.size() >= 2
				and registered_asset[0] == material.get("asset_key") and registered_asset[1] == face_recipe.get("original_raw_sha256")
				and owner.registration == _face_registration(owner.alias,owner.speaker_sha)
				and context.active_rgba == face_recipe.get("original_rgba8_sha256")
				and request.use_id == material.use_id and owner.branch in ["ordinary_slot_fallback","explicit_binding"]):
			context["verified_native_face"] = {"member_sha":registered_asset[1],"registration":owner.registration,
				"speaker":owner.speaker_sha,"alias":owner.alias,"branch":owner.branch}
	if not highres:
		var original: Array = FaceRegistry.ASSET_BY_ALIAS.get(owner.alias, [])
		if original.size() >= 2 and original[0] == material.get("asset_key"):
			context["original_expression"] = {"owner":owner, "request_use":request.use_id,
				"original_member_sha":original[1], "overlay":_source_meta.get("face_time_zone", 0)}
			if not saved_face.is_empty():
				context["original_expression"]["saved_face"] = saved_face
	var texture := _media.face_crop(material, native, highres, context)
	if texture == null:
		return false
	# Original bsctrl uses the same Q16 scale and bottom anchor for both registered heights.
	var display := Vector2((400 * 0xcccd) >> 16, (height * 0xcccd) >> 16)
	_front_face.texture = texture
	_front_face.position = Vector2(0.0, CANVAS.y - display.y)
	_front_face.size = display
	_front_face.modulate.a = 1.0 if _source_meta.get("face_message_visible", true) else 0.0
	_face_state = {"node": request.node, "use_id": request.use_id, "material_use_id": material.use_id,
		"asset_key": material.asset_key, "status": "displayed_highres" if highres else "displayed_original",
		"highres": highres, "original_branch": owner.branch, "alias": owner.alias, "speaker_sha": owner.speaker_sha,
		"bounds": [0.0, _front_face.position.y, display.x, display.y],
		"source_canonical_id": canonical}
	return true


func set_message_visible(visible_value: bool) -> void:
	_source_meta["face_message_visible"] = visible_value
	_front_face.modulate.a = 1.0 if visible_value else 0.0


func _fade_ss(ticket: Dictionary, args: Dictionary) -> Dictionary:
	if ticket.node != "fadess/CODE/60" or ticket.frame_id.is_empty():
		return _reject(ticket, "np_fade_ss_parent_unbound")
	show()
	return await _wait_input(ticket, 300.0, "fade_ss", args, true)


func _date_worker(ticket: Dictionary, args: Dictionary, rows: Array[Dictionary]) -> Dictionary:
	var task: Dictionary = args.get("date_task", {})
	var card: Dictionary = args.get("date_card", {})
	var state := _live_state(args)
	if ticket.frame_id.is_empty():
		return _reject(ticket, "np_framework_date_context_unavailable")
	match ticket.node:
		"framework/CallEx/date_path":
			if card.is_empty() or state.get("source_date") != card.get("date"):
				return _pass(ticket, "bypass", {"cursor": args.get("source_child"), "original_F0_CODE": 7044})
			var effects: Variant = state.get("effects_enabled")
			if not effects is bool or _date_overlay != null:
				return _reject(ticket, "np_framework_date_state_unavailable")
			var source := _media.material(int(card.get("use_id", -1)))
			if source.get("role") != "ordinary_chapter_date_card" or source.get("node") != "framework/CODE/6828":
				return _reject(ticket, "np_framework_date_texture_unbound")
			var texture := _media.texture(source)
			if texture == null:
				return _reject(ticket, "np_framework_date_texture_unreadable")
			show()
			_date_overlay = _picture(_canvas)
			_date_overlay.z_index = 1824
			_set_picture(_date_overlay, source, texture)
			_date_owner = {"frame_id": ticket.frame_id, "use_id": source.use_id, "handle": _date_overlay.get_instance_id()}
			return _pass(ticket, "dispatch", {"cursor": "framework/CODE/6828", "effects_enabled": effects,
				"active_overlay": _date_owner.duplicate()})
		"framework/CODE/6828":
			var paint := _role(rows, "ordinary_chapter_date_card")
			if paint.is_empty() or task.get("phase") != "dispatch" or task.get("overlay") != _date_owner \
					or task.get("frame_id") != ticket.frame_id or not is_instance_valid(_date_overlay) \
					or not _number(task.get("release_effect_ms")):
				return _reject(ticket, "np_framework_date_worker_owner_unbound")
			var duration := float(task.release_effect_ms)
			if not await _elapsed(120.0):
				return _reject(ticket, "np_framework_date_pause_superseded")
			if not await _animate(duration, func(p: float) -> void: _date_overlay.modulate.a = 1.0 - p):
				return _reject(ticket, "np_framework_date_cancelled")
			var finished_owner := _date_owner.duplicate()
			_retire_date_overlay()
			return _pass(ticket, "returned", {"use_id": task.use_id, "resume": "framework/CODE/6832",
				"released_overlay": finished_owner, "release_effect_ms": task.release_effect_ms,
				"overlay_handle_after": 0, "overlay_save_active_after": 0})
		"framework/CODE/6832":
			if task.get("frame_id") != ticket.frame_id or task.get("phase") != "returned" or _date_overlay != null:
				return _reject(ticket, "np_framework_date_post_worker_unbound")
			if args.get("read_decision") == "no":
				if not await _elapsed(2000.0) or not (await _credit_to_black(ticket, 500.0)).ok:
					return _reject(ticket, "np_framework_date_post_worker_superseded")
			return _pass(ticket, "ready_for_F0", {"called_child": args.get("source_child"), "original_F0_CODE": 7044})
	return _reject(ticket, "np_framework_date_node_unbound")


func _retire_date_overlay() -> void:
	if is_instance_valid(_date_overlay):
		_canvas.remove_child(_date_overlay)
		_date_overlay.queue_free()
	_date_overlay = null
	_date_owner = {}


func _color_effect(ticket: Dictionary, rule: String, operands: Array, args: Dictionary) -> Dictionary:
	if rule == "film_in" and operands.size() == 6:
		show()
		_film_state = {"rgb": int(operands[1]), "strength": int(operands[2]), "owner": ticket.node}
		_film.color = _rgb(_film_state.rgb, _film_state.strength)
		return _pass(ticket, "accepted")
	if rule == "film_out" and operands.size() == 1:
		if _film_state.is_empty():
			return _pass(ticket, "accepted", {"active_film": false})
		var duration := float(operands[0])
		var strength := int(_film_state.strength)
		var rgb := int(_film_state.rgb)
		if not await _animate(duration, func(p: float) -> void: _film.color = _rgb(rgb, roundi(lerpf(strength, 0.0, p)))):
			return _reject(ticket, "np_film_retirement_cancelled")
		_film_state = {}
		_film.color = Color.TRANSPARENT
		return _pass(ticket, "accepted", {"released": true})
	if rule == "flash" and operands.size() == 5:
		var rgb := int(operands[1])
		var strength := int(operands[2])
		var state: Dictionary = args.get("source_state", {})
		var duration := floorf(float(operands[4]) * 0.5) if state.get("visual_effects_enabled", true) else 0.0
		for tick in maxi(0, int(operands[0])):
			if not await _animate(duration, func(p: float) -> void: _flash.color = _rgb(rgb, roundi(p * strength))):
				return _reject(ticket, "np_flash_cancelled")
			if not await _animate(duration, func(p: float) -> void: _flash.color = _rgb(rgb, roundi((1.0 - p) * strength))):
				return _reject(ticket, "np_flash_cancelled")
		_flash.color = Color.TRANSPARENT
		return _pass(ticket, "accepted")
	return _reject(ticket, "np_color_effect_arguments_unbound")


func _rgb(rgb: int, strength: int) -> Color:
	return Color8((rgb >> 16) & 255, (rgb >> 8) & 255, rgb & 255, roundi(clampi(strength, 0, 256) * 255.0 / 256.0))


func _elapsed(duration_ms: float) -> bool:
	return await _animate(duration_ms, Callable())


func _stage_transition_ms(source_ms: float) -> float:
	# Keep the source's immediate and 50 ms cuts. Give full scene changes more room.
	return source_ms * STAGE_TRANSITION_SCALE if source_ms >= 300.0 else source_ms


func _animate(duration_ms: float, sample: Callable) -> bool:
	var start := _clock_ms
	var generation := _generation
	if sample.is_valid():
		sample.call(0.0)
	while _clock_ms < start + duration_ms and generation == _generation:
		await get_tree().process_frame
		if sample.is_valid() and generation == _generation:
			sample.call(clampf((_clock_ms - start) / maxf(1.0, duration_ms), 0.0, 1.0))
	if sample.is_valid() and generation == _generation:
		sample.call(1.0)
	return generation == _generation


func _draw_scene(ticket: Dictionary, rule: String, operands: Array, rows: Array[Dictionary], args: Dictionary) -> Dictionary:
	var program := {"draw_bg": [8, 6], "draw_scene": [9, 7], "fade_scene": [3, 2]}
	var contract: Array = program[rule]
	if operands.size() != contract[0] or not _number(operands[contract[1]]):
		return _reject(ticket, "np_background_arguments_unbound")
	var row := _role(rows, "draw_bg" if rule == "draw_bg" else "scene_main")
	if rule == "draw_scene" and row.is_empty():
		row = _role(rows, "scroll_scene_main")
	var texture: Texture2D
	var color := 0
	if not row.is_empty():
		texture = _media.texture(row)
		if texture == null:
			return _reject(ticket, "np_background_texture_unreadable", str(row.get("asset_key")))
	elif rule == "draw_scene":
		var literal: Variant = operands[0]
		if not literal is Dictionary or _role(rows, "generated_solid_scene").is_empty():
			return _reject(ticket, "np_generated_scene_unbound")
		match literal.get("sha256"):
			BLACK_LITERAL: color = 0
			WHITE_LITERAL: color = 0xffffff
			_: return _reject(ticket, "np_generated_color_unverified")
	elif rule == "draw_bg":
		return _reject(ticket, "np_background_file_unbound")
	var wipe := _role(rows, "scene_wipe")
	var mask: Texture2D
	if not wipe.is_empty():
		mask = _media.texture(wipe)
		if mask == null:
			return _reject(ticket, "np_original_wipe_texture_unreadable")
	var duration := _stage_transition_ms(float(operands[contract[1]]))
	var has_eye := not _eye_state.is_empty()
	var has_choice: bool = args.get("source_state", {}).get("choice_overlay_active", false)
	var eye_exit_time := duration if has_eye and not has_choice else 0.0
	if has_eye or (rule == "fade_scene" and has_choice):
		duration = 0.0
	show()
	_capture_world()
	_wave = {}
	_scroll = {}
	_background_image.material = null
	_background_image.texture = null
	_root_layer.color = _rgb(color, 256)
	_background = {"row": row, "point": [0, 0], "color": color}
	if texture != null:
		_set_picture(_background_image, row, texture)
	# A generated backdrop is below both actor layers. A deferred actor is
	# not visible until this call and must not participate in a prior request.
	var paired_scene := rule == "draw_scene" and row.is_empty() and mask == null and duration > 0.0
	if rule != "draw_bg":
		_clear_actors()
		for key: String in _pending:
			# An older save just before 7040 can be visually identical to
			# one after 9416. DrawScene resolves the latter, never the former.
			if DRAW_BY_ACTOR.has(int(_pending[key].row.use_id)):
				continue
			if not _install_actor(key, _pending[key],paired_scene):
				return _reject(ticket, "np_pending_actor_texture_unreadable", key)
		_pending.clear()
	var scroll_variant := _role(rows, "scroll_candidate")
	if not scroll_variant.is_empty():
		_background["scroll_candidate"] = scroll_variant
	if paired_scene or duration > 0.0 and not _portrait_old.is_empty():
		var current := {}
		for slot: String in _actor_nodes:
			current[slot] = {"node":_actor_nodes[slot],"asset":_actors[slot].row}
		if paired_scene:
			_scene_pairs=PortraitHooks.scene_pairs(PortraitHooks.Motion.stock_context(self),_portrait_old,current,false)
			for keys: String in _scene_pairs:
				PortraitHooks.scene_actor(self,_scene_pairs[keys],"np",null,false)
				current.erase(keys)
			PortraitHooks.publish_rows(self,current,_portrait_before,"np",null,null,true)
		PortraitHooks.mirror_rows(self,_portrait_old,current)
	if not await _dissolve_retired(duration, mask):
		return _reject(ticket, "np_graphic_transition_cancelled")
	if has_eye and not await _eye_out(eye_exit_time):
		return _reject(ticket, "np_graphic_transition_cancelled")
	return _pass(ticket, "accepted", {"scene_capture_released": true, "background_use_id": row.get("use_id"),
		"wipe_use_id": wipe.get("use_id")})


var _portrait_old := {}
var _portrait_before := {}
var _scene_pairs := {}
var _scene_changed := false


func _capture_world() -> void:
	if _quake_state.get("sustained", false):
		_quake_state = {}
		_set_quake_offset(Vector2.ZERO)
	_event_background()
	_clear_captured()
	var color := _root_layer.duplicate() as ColorRect
	_retired_layers.add_child(color)
	var picture := _background_image.duplicate() as TextureRect
	_retired_layers.add_child(picture)
	for key: String in _actor_nodes:
		var actor: TextureRect = _actor_nodes[key]
		var retained := PortraitHooks.still(actor) as TextureRect
		retained.z_index = 0
		_retired_layers.add_child(retained)
		_portrait_old[key] = {"node":retained,"asset":_actors[key].row}
		_portrait_before[key] = PortraitHooks.Pages.previous(actor,_actors[key].row)


func _clear_captured() -> void:
	for pair: Array in _scene_pairs.values():
		if is_instance_valid(pair[0].node):
			PortraitHooks.drop(pair[0].node,false)
		if not _scene_changed and is_instance_valid(pair[1].node):
			PortraitHooks.Pages.cancel(pair[1].node)
	_scene_pairs.clear()
	_scene_changed=false
	_portrait_before.clear()
	_portrait_old.clear()
	for node: Node in _retired_layers.get_children():
		_retired_layers.remove_child(node)
		node.queue_free()
	_retired_layers.modulate.a = 1.0
	_retired_layers.material = null


func _dissolve_retired(duration: float, mask: Texture2D) -> bool:
	# reset() already released the cancelled scene. A new scene can own the
	# same CanvasGroup by the time the old animation resumes.
	if not await _animate_retired(duration, mask):
		return false
	_clear_captured()
	return true


func _animate_retired(duration: float, mask: Texture2D) -> bool:
	if mask == null:
		return await _animate(duration, func(p: float) -> void:
			if p >= 0.5 and not _scene_changed and not _scene_pairs.is_empty():
				_scene_changed=true
				for pair: Array in _scene_pairs.values():
					PortraitHooks.scene_actor(self,pair,"np",null,true)
			_retired_layers.modulate.a = 1.0 - p)
	var material := _wipe_material(mask)
	_retired_layers.material = material
	return await _animate(duration, func(p: float) -> void: material.set_shader_parameter("progress", p))


func _wipe_material(mask: Texture2D) -> ShaderMaterial:
	var shader := Shader.new()
	shader.code = """
shader_type canvas_item;
render_mode unshaded;
uniform sampler2D screen_texture : hint_screen_texture, filter_nearest, repeat_disable;
uniform sampler2D rule_texture : filter_linear, repeat_disable;
uniform float progress;
varying vec2 rule_uv;
void vertex() { rule_uv = VERTEX / vec2(1280.0, 720.0); }
void fragment() {
	vec4 previous = textureLod(screen_texture, SCREEN_UV, 0.0);
	if (previous.a > 0.0001) { previous.rgb /= previous.a; }
	float keep = progress >= 1.0 ? 0.0 : step(progress, texture(rule_texture, rule_uv).r);
	COLOR *= vec4(previous.rgb, previous.a * keep);
}
"""
	var material := ShaderMaterial.new()
	material.shader = shader
	material.set_shader_parameter("rule_texture", mask)
	return material


func _background_motion(ticket: Dictionary, rule: String, operands: Array, rows: Array[Dictionary]) -> Dictionary:
	if rule == "wait_for_scroll":
		var generation := _generation
		while not _scroll.is_empty() and generation == _generation:
			await get_tree().process_frame
		return _pass(ticket, "accepted", {"released": true}) if generation == _generation else _reject(ticket, "np_scroll_cancelled")
	var active: Dictionary = _background.get("row", {})
	var inheritance := _role(rows, "reused_background_motion_source")
	var current_match := _inheritance_matches(active, inheritance)
	if active.is_empty() or _background_image.texture == null:
		return _pass(ticket, "accepted", {"new_file_loads": 0, "active_background": false})
	if rule == "wave" and _integer_operands(operands, [1, 0, -300, 500, 35, 0, 0, 1, 0]) and _background_image.size == CANVAS:
		if not current_match:
			return _reject(ticket, "np_wave_source_background_unbound")
		_wave = {"origin": ticket.node, "producer_use_id": active.use_id, "phase": 0, "fraction_ms": 0.0, "speed": 1}
		_bind_wave()
		return _pass(ticket, "accepted", {"new_file_loads": 0, "active_use_id": active.use_id, "logical_size": [1280, 720]})
	if rule == "scroll" and operands.size() == 7:
		if not current_match:
			return _reject(ticket, "np_scroll_source_background_unbound")
		var target := -Vector2(float(operands[0]), float(operands[1]))
		if absf(target.x) > maxf(0.0, _background_image.size.x - CANVAS.x) or absf(target.y) > maxf(0.0, _background_image.size.y - CANVAS.y):
			return _reject(ticket, "np_scroll_target_outside_source_image")
		_scroll = {"origin": ticket.node, "from": _background.point, "to": _xy(target),
			"duration_ms": float(operands[4]), "elapsed_ms": 0.0}
		return _pass(ticket, "accepted", {"new_file_loads": 0, "active_use_id": active.use_id, "task_slot": 64})
	return _reject(ticket, "np_background_motion_operands_unverified")


func _inheritance_matches(active: Dictionary, consumer: Dictionary) -> bool:
	var dependency: Dictionary = consumer.get("runtime_inheritance", {})
	return not active.is_empty() and not dependency.is_empty() and dependency.get("file_load") == false \
		and int(active.get("use_id", -1)) == int(dependency.get("producer_use_id", -2)) \
		and active.get("canonical_id") == dependency.get("canonical_id_if_active")


func _bind_wave() -> void:
	_event_background()
	_background_image.material = NpWave.material_for(_background_image.texture, int(_wave.get("phase", 0)))


func _install_actor(key: String, spec: Dictionary, staging := false) -> bool:
	var row: Dictionary = spec.row
	var texture := _media.texture(row)
	if texture == null:
		return false
	var actor: TextureRect = _actor_nodes.get(key)
	if actor == null:
		actor = _picture(_layers)
		_actor_nodes[key] = actor
	# A shake owns the replaced pose. A timer left here would restore
	# its old origin after the new pose has already finished moving.
	_sprite_motion.erase(key)
	var previous := PortraitHooks.Pages.previous(actor)
	if previous.is_empty():
		previous = _portrait_before.get(key,{})
	PortraitHooks.Pages.cancel(actor)
	_set_picture(actor, row, texture, _point(spec.point))
	actor.modulate.a = float(spec.get("opacity", 1.0))
	actor.z_index = clampi(int(spec.get("z", 0)), -4096, 1024)
	_actors[key] = spec
	if staging:
		return true
	PortraitHooks.publish_rows(self,{key:{"node":actor,"asset":row}},{key:previous},"np",null,null,
		_portrait_old.has(key))
	return true


func _clear_actor(key: String) -> void:
	var actor: TextureRect = _actor_nodes.get(key)
	if is_instance_valid(actor):
		PortraitHooks.drop(actor)
		_layers.remove_child(actor)
		actor.queue_free()
	_actor_nodes.erase(key)
	_actors.erase(key)
	_sprite_motion.erase(key)


func _clear_actors() -> void:
	_queued_actor = {}
	for key: String in _actor_nodes.keys():
		_clear_actor(key)


func _actor_pose(key: String, point: Vector2, opacity: float) -> void:
	if not _actors.has(key):
		return
	var spec: Dictionary = _actors[key]
	var actor: TextureRect = _actor_nodes[key]
	spec.point = _xy(point)
	spec.opacity = opacity
	actor.position = point + _point(spec.row.get("geometry", {}).get("native_origin"))
	actor.modulate.a = opacity


func _valid_actor_batch(job: Variant, actors: Dictionary) -> bool:
	if not job is Dictionary or job.get("rule") not in ["move_bustshot", "fade_bustshot"]:
		return false
	var values: Variant = job.get("values")
	if not values is Array or values.size() != (10 if job.rule == "move_bustshot" else 9):
		return false
	for v: Variant in values:
		if not _number(v):
			return false
	var slot := str(int(values[0]))
	var owner: Dictionary = actors.get(slot, {}).get("row", {})
	return values[-1] == 1 and owner.has("use_id") and Fields.matches(job.get("use_id"), owner.use_id)


func _actor_leg(key: String, values: Array, fade: bool) -> Dictionary:
	var actor: Dictionary = _actors[key]
	var start := _point(actor.point)
	var alpha := float(actor.opacity)
	var goal := start if fade else Vector2(_motion_coordinate(int(values[2]), start.x), _motion_coordinate(int(values[3]), start.y))
	var bend := 0 if fade else ((int(values[5]) + 0x8000) & 0xffff) - 0x8000
	var end_alpha := 0.0 if fade else (alpha if int(values[7]) < 0 else clampf(float(values[7]) / 256.0, 0.0, 1.0))
	return {"key":key, "start":start, "goal":goal, "bend":bend, "alpha":alpha, "end_alpha":end_alpha}


func _actor_call(ticket: Dictionary, rule: String, operands: Array, rows: Array[Dictionary], args: Dictionary) -> Dictionary:
	# Check the source slot before looking up a live actor. A different empty
	# slot is not an accepted no-op, and an occupied one owns a separate job.
	if ticket.node == "a05_b0/CODE/2044" and not _integer_operands(operands, [5, 10, 7, -1, 0]):
		return _reject(ticket, "np_actor_shake_arguments_unbound")
	if ticket.node == "a05_b0/CODE/2516" and not _integer_operands(operands, [5, 300, 1]):
		return _reject(ticket, "np_actor_shake_stop_unbound")
	if operands.is_empty() or not _number(operands[0]):
		return _reject(ticket, "np_actor_slot_unbound")
	var key := str(int(operands[0]))
	var actor: Dictionary = _actors.get(key, {})
	if rule == "draw_bustshot" and operands.size() == 19:
		var row := _role(rows, "bustshot")
		if row.is_empty():
			return _reject(ticket, "np_bustshot_file_unbound")
		var point := Vector2(float(operands[4]), float(operands[5]))
		if int(row.use_id) in [717551, 717554]:
			point += Vector2(488.0, 96.0)
		var spec := {"row": row, "point": _xy(point), "z": int(operands[0]) + int(operands[16]), "opacity": 1.0,
			"face_alias": _face_alias(operands[1]), "deferred_draw": int(operands[18]) != 0}
		if int(operands[18]) != 0:
			_pending[key] = spec
			return _pass(ticket, "accepted", {"deferred_until_scene_capture": true})
		if not _install_actor(key, spec):
			return _reject(ticket, "np_bustshot_texture_unreadable", str(row.asset_key))
		# 2C1 also submits preceding draws. These paired draws enter from
		# rest, with the same duration as the submitting slot. DrawScene
		# has a separate path for the batches that end in a scene change.
		var entering := {}
		for other: String in _pending:
			if other == key:
				continue
			var fresh := not _actors.has(other)
			# Older saves can retain a first draw after a subsequent expression
			# has already replaced it on the same slot. Never replay it over that pose.
			var queued: Dictionary = _pending[other].row
			var displayed: Dictionary = _actors.get(other, {}).get("row", {})
			if displayed.get("scene") == queued.get("scene") \
					and displayed.get("site", {}).get("CODE", -1) > queued.get("site", {}).get("CODE", -1):
				continue
			if not _install_actor(other, _pending[other]):
				return _reject(ticket, "np_pending_actor_texture_unreadable", other)
			if fresh:
				entering[other] = _point(_pending[other].point)
		_pending.clear()
		var duration := _effective_time(float(operands[17]), args)
		var offset := Vector2(float(operands[8]), float(operands[9])) if int(operands[7]) != 0 else Vector2.ZERO
		if duration > 0.0 and not await _animate(duration, func(p: float) -> void:
				for other: String in entering:
					_actor_pose(other, entering[other], p)
				_actor_pose(key, point + offset * (1.0 - p), p if actor.is_empty() or offset != Vector2.ZERO else 1.0)):
			return _reject(ticket, "np_actor_entrance_cancelled")
		return _pass(ticket, "accepted", {"slot": int(key), "use_id": row.use_id})
	if actor.is_empty():
		return _pass(ticket, "accepted", {"active_slot": false, "new_file_loads": 0})
	var start := _point(actor.point)
	var alpha := float(actor.opacity)
	var backing := _role(rows, "reused_bustshot_motion_source")
	var keeps_original: bool = _inheritance_matches(actor.row, backing)
	match rule:
		"move_bustshot", "fade_bustshot":
			var fade := rule == "fade_bustshot"
			if operands.size() != (9 if fade else 10):
				return _reject(ticket, "np_actor_fade_arguments_unbound" if fade else "np_actor_move_arguments_unbound")
			var legs := [_actor_leg(key, operands, fade)]
			if not _queued_actor.is_empty():
				if not _valid_actor_batch(_queued_actor, _actors) or _queued_actor.rule != rule \
						or _queued_actor.values[-2] != operands[-2] or _queued_actor.values[0] == operands[0]:
					return _reject(ticket, "np_actor_batch_unbound")
				legs.append(_actor_leg(str(int(_queued_actor.values[0])), _queued_actor.values, fade))
				_queued_actor = {}
			var duration := _effective_time(float(operands[-2]), args)
			if not await _animate(duration, func(p: float) -> void:
					for leg: Dictionary in legs:
						var point := _move_point(leg.start, leg.goal, leg.bend, p, duration)
						_actor_pose(leg.key, point, lerpf(leg.alpha, leg.end_alpha, p))):
				return _reject(ticket, "np_actor_retirement_cancelled" if fade else "np_actor_motion_cancelled")
			if fade:
				for leg: Dictionary in legs:
					_clear_actor(leg.key)
		"recip_bustshot":
			if operands.size() != 4:
				return _reject(ticket, "np_actor_recip_arguments_unbound")
			var point := Vector2(_motion_coordinate(int(operands[1]), start.x), _motion_coordinate(int(operands[2]), start.y))
			var each := _effective_time(float(operands[3]), args)
			if not await _animate(each, func(p: float) -> void: _actor_pose(key, start.lerp(point, _recip_curve(p, each)), alpha)) \
					or not await _animate(each, func(p: float) -> void: _actor_pose(key, point.lerp(start, _recip_curve(p, each)), alpha)):
				return _reject(ticket, "np_actor_recip_cancelled")
			return _pass(ticket, "accepted", {"slot": int(key), "active_use_id": actor.row.use_id, "new_file_loads": 0,
				"same_original_producer": keeps_original, "from": _xy(start), "turnaround": _xy(point),
				"returned_to": _actors[key].point, "one_leg_ms": each})
		"shake_bustshot":
			if operands.size() != 5 or not _number(operands[3]):
				return _reject(ticket, "np_actor_shake_arguments_unbound")
			if int(operands[3]) < 0:
				# The fourth signed operand holds this slot until the explicit stop.
				# Shape 7 bounces vertically, it is not a displacement on the y axis.
				if ticket.node != "a05_b0/CODE/2044":
					return _reject(ticket, "np_actor_shake_arguments_unbound")
				_sprite_motion[key] = {"elapsed_ms": 0.0, "origin": actor.point, "sustained": true}
			else:
				_sprite_motion[key] = {"elapsed_ms": 0.0, "origin": actor.point, "amplitude": [operands[1], operands[2]],
					"duration_ms": int(operands[3]) * 100}
		"stop_bustshot_shake":
			var motion: Dictionary = _sprite_motion.get(key, {})
			if not motion.is_empty():
				if motion.get("sustained", false):
					if ticket.node != "a05_b0/CODE/2516":
						return _reject(ticket, "np_actor_shake_stop_unbound")
					if not await _release_shake(motion, operands[1], args, key) \
							or not is_same(_sprite_motion.get(key), motion):
						return _reject(ticket, "np_actor_shake_stop_cancelled")
				_sprite_motion.erase(key)
				_actor_pose(key, _point(motion.origin), alpha)
		_:
			return _reject(ticket, "np_actor_rule_unbound")
	return _pass(ticket, "accepted", {"slot": int(key), "active_use_id": actor.row.use_id,
		"new_file_loads": 0, "same_original_producer": keeps_original})


func _motion_coordinate(raw: int, current: float) -> float:
	# The relative flag precedes a signed 28-bit coordinate.
	if raw >= 0x10000000 and raw < 0x20000000:
		var delta := raw - (0x10000000 if raw < 0x18000000 else 0x20000000)
		return current + float(delta)
	return float(raw)


func _move_point(start: Vector2, goal: Vector2, bend: int, progress: float, duration_ms: float) -> Vector2:
	# All curved _MoveBS calls in this program have an even horizontal delta
	# (including zero). bsctrl 0x1599 places the extra knot at mid-X, Y - bend.
	if bend == 0 or start.y != goal.y:
		return start.lerp(goal, progress)
	# Graph 90:29 uses curve 1 and the natural cubic through three knots.
	# Its two equal halves have the same displacement from the chord.
	var t := _recip_curve(progress, duration_ms)
	var u := 2.0 * minf(t, 1.0 - t)
	var point := start.lerp(goal, t)
	point.y -= float(bend) * u * (1.5 - 0.5 * u * u)
	return point


func _recip_curve(progress: float, duration_ms: float) -> float:
	if progress >= 1.0 or duration_ms <= 0.0:
		return 1.0
	# The original 90:29 case 1 polls at 16 ms and returns a truncated Q16 cosine.
	var elapsed := floorf(progress * duration_ms / 16.0) * 16.0
	var position := int(elapsed * 0x1000000 / duration_ms)
	if position == 0x800000:
		return 32767.0 / 65536.0
	var degrees16 := 0xb40000 - ((position * 180) >> 8)
	return floorf((cos(float(degrees16) * 2.663161090079238e-7) + 1.0) * 32768.0) / 65536.0


func _effective_time(duration: float, args: Dictionary) -> float:
	var state: Dictionary = args.get("source_state", {})
	return maxf(0.0, float(state.get("visual_duration_ms", duration)))


func _draw_eye(ticket: Dictionary, operands: Array, rows: Array[Dictionary], args: Dictionary) -> Dictionary:
	if operands.size() != 4:
		return _reject(ticket, "np_eyecatch_operands_unbound")
	var row := _role(rows, "eye")
	if not _bind_eye(row):
		return _reject(ticket, "np_eyecatch_picture_unreadable")
	show()
	_eye_state = {"row": row, "amount": 0.0, "owner": ticket.node}
	var duration := _stage_transition_ms(float(operands[1]))
	var result := await _wait_input(ticket, duration, "eye_close", args, int(operands[2]) != 0, _eye_amount)
	result["eye_closed"] = result.get("ok", false)
	return result


func _bind_eye(row: Dictionary) -> bool:
	# The logical canvas stays at 1280 x 720. Split the selected rendition
	# in physical pixels, including when it is restored from a bookmark.
	if row.get("role") != "eye":
		return false
	var texture := _media.canvas_texture(row, Vector2i(CANVAS))
	if texture == null or texture.get_height() % 2 != 0:
		return false
	var strip_height := texture.get_height() / 2.0
	for half: int in 2:
		var strip := AtlasTexture.new()
		strip.atlas = texture
		strip.region = Rect2(0, strip_height * half, texture.get_width(), strip_height)
		strip.filter_clip = true
		var image := _eye_top if half == 0 else _eye_bottom
		image.texture = strip
		image.size = Vector2(1280, 360)
		image.show()
	return true


func _eye_amount(amount: float) -> void:
	if _eye_state.is_empty():
		return
	_eye_state.amount = amount
	_eye_top.position.y = -360.0 * (1.0 - amount)
	_eye_bottom.position.y = 720.0 - 360.0 * amount


func _eye_out(duration_ms: float) -> bool:
	var start := float(_eye_state.get("amount", 1.0))
	if not await _animate(duration_ms, func(p: float) -> void: _eye_amount(lerpf(start, 0.0, p))):
		return false
	_eye_top.texture = null
	_eye_bottom.texture = null
	_eye_state = {}
	return true


# The two indefinite NP tasks advance at 250 Hz. The first leg starts at
# rest. Later screen legs cross zero, while the actor returns to its origin.
static func _shake_sample(motion: Dictionary, peak: int, rebound: bool) -> int:
	var tick := floori(float(motion.elapsed_ms) / SHAKE_TICK_MS)
	if tick == 0:
		return 0
	var leg := floori(float(tick - 1) / SHAKE_LEG)
	var phase := (tick - 1) % SHAKE_LEG + 1
	var opposite := 0 if rebound else -peak
	var start := 0 if leg == 0 else (peak if leg % 2 else opposite)
	var target := opposite if leg % 2 else peak
	var offset := start + int(float((target - start) * phase) / SHAKE_LEG)
	if motion.has("release_tick"):
		var progress := clampf(float(tick - motion.release_tick) / motion.release_length, 0.0, 1.0)
		# Apply the 8-bit gain after interpolation, including the signed shift.
		offset = (offset * (256 - floori(progress * 256))) >> 8
	return offset


func _release_shake(motion: Dictionary, duration: float, args: Dictionary, slot := "") -> bool:
	var timing := _motion_timing(args, int(_effective_time(duration, args)))
	var steps := floori(float(timing.duration_ms) / SHAKE_TICK_MS)
	if steps <= 0:
		return true
	motion.release_tick = floori(float(motion.elapsed_ms) / SHAKE_TICK_MS)
	motion.release_length = steps
	_shake_waits[slot] = motion
	var complete := await _elapsed(steps * SHAKE_TICK_MS)
	if is_same(_shake_waits.get(slot), motion):
		_shake_waits.erase(slot)
	return complete


func _restored_release_finished(motion: Dictionary, slot := "") -> bool:
	# A live stop retires its own job and returns a receipt. A bookmark
	# keeps the release envelope but has no such coroutine after reset.
	return motion.has("release_tick") and not is_same(_shake_waits.get(slot), motion) \
		and floori(float(motion.elapsed_ms) / SHAKE_TICK_MS) - motion.release_tick >= motion.release_length


func _set_quake_offset(offset: Vector2) -> void:
	_layers.position = offset
	_background_image.position = _point(_background.get("point")) + offset


func _quake(ticket: Dictionary, rule: String, operands: Array, args: Dictionary) -> Dictionary:
	if rule == "stop_quake":
		if ticket.node != "a02_b0/CODE/23448" or not _integer_operands(operands, [300, 1]):
			return _reject(ticket, "np_quake_stop_unbound")
		if _quake_state.get("sustained", false):
			var motion := _quake_state
			if not await _release_shake(motion, operands[0], args) or not is_same(motion, _quake_state):
				return _reject(ticket, "np_quake_stop_cancelled")
		_quake_state = {}
		_set_quake_offset(Vector2.ZERO)
		return _pass(ticket, "accepted", {"released": true})
	if ticket.node == "a02_b0/CODE/22916" or operands.size() == 6:
		if ticket.node != "a02_b0/CODE/22916" or not _integer_operands(operands, [250, 6, 0, 0, -1, 1]):
			return _reject(ticket, "np_quake_arguments_unbound")
		_quake_state = {"elapsed_ms": 0.0, "owner": ticket.node, "sustained": true}
	elif operands.size() == 3:
		_quake_state = {"elapsed_ms": 0.0, "amplitude": [operands[0], operands[1]],
			"duration_ms": float(operands[2]) * 100.0, "owner": ticket.node}
	else:
		return _reject(ticket, "np_quake_arguments_unbound")
	return _pass(ticket, "accepted", {"active_background": not _background.is_empty(), "active_actor_slots": _actors.keys()})


func owns_input() -> bool:
	return not _waiter.is_empty() and not _paused and not _muted


func request_driver_cancel(ticket: Dictionary, signal_record: Dictionary) -> bool:
	# A confirmed driver command can retire the roll while its modal pauses physical input.
	if _muted or _waiter.is_empty() or _waiter.mode != "credits_roll" or ticket != _waiter.ticket \
			or _waiter.generation != _generation or _credits.get("roll_released", false) \
			or not _waiter.accepted.is_empty() or not _accepted_driver_cancel.is_empty():
		return false
	var words: Variant = signal_record.get("words")
	if signal_record.get("source") not in ["logwnd/FILE/8583", "loadusdt/FILE/192", "loadusdt/FILE/199", 
			"gotitle/FILE/133", "gotitle/FILE/167"] or not words is Dictionary or not words.has_all(["494", "4D8", "430", "434"]):
		return false
	for address: String in ["494", "4D8", "430", "434"]:
		var minimum := -1.0 if address == "4D8" else 0.0
		if not _number(words[address]) or float(words[address]) < minimum or float(words[address]) > float(0xffffffff):
			return false
	if words["494"] != 1:
		return false
	_accepted_driver_cancel = {"request": ticket.duplicate(), "signal": signal_record.duplicate(true)}
	return true


func source_input(event: InputEvent) -> bool:
	var intent := ""
	var gesture := ""
	if event is InputEventKey:
		gesture = "key:%d:%s" % [event.device, event.physical_keycode if event.physical_keycode else event.keycode]
		if event.keycode == KEY_CTRL or event.physical_keycode == KEY_CTRL:
			if event.is_pressed() and not event.is_echo() and not _last_request.is_empty() and _has_front_input():
				_ctrl_held[gesture] = {"intent": "ctrl_held", "gesture": gesture}
			elif not event.is_pressed():
				_ctrl_held.erase(gesture)
		elif event.keycode in [KEY_ENTER, KEY_KP_ENTER, KEY_SPACE, KEY_Z]:
			intent = "confirm"
		elif event.keycode == KEY_ESCAPE:
			intent = "skip"
	elif event is InputEventMouseButton and event.button_index in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_RIGHT]:
		gesture = "mouse:%d:%d" % [event.device, event.button_index]
		intent = "confirm" if event.button_index == MOUSE_BUTTON_LEFT else "skip"
	var owned := owns_input()
	if owned and _waiter.mode == "credits_roll":
		# Ignore a finger already down when the end roll began.
		var tap: bool = (event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT
			and int(event.get_meta(&"wingless_tap_frame", -1)) > int(_waiter.frame))
		var confirm: bool = event is InputEventKey and event.keycode in [KEY_ENTER, KEY_SPACE]
		if (tap or confirm) and event.is_pressed() \
				and not event.is_echo() and not event.is_canceled() and _roll_can_accept_keyboard():
			_waiter.accepted = {"intent": "motion_confirm", "gesture": gesture, "frame": Engine.get_process_frames(),
				"motion_row_gate": true, "scope": 0x710, "binding": "scrgrp4:motion_90_29:keyboard_mask_180"}
		return true
	if gesture.is_empty():
		return owned
	if not owned and not _held.has(gesture):
		return false
	if event.is_pressed():
		if owned and not event.is_echo() and not _held.has(gesture) and _has_front_input():
			_held[gesture] = {"request": _waiter.ticket.request, "intent": intent,
				"fresh": Engine.get_process_frames() > int(_waiter.frame)}
		return true
	var press: Dictionary = _held.get(gesture, {})
	_held.erase(gesture)
	if owned and not event.is_canceled() and press.get("fresh", false) == true and press.get("request") == _waiter.ticket.request:
		if _input_permitted(str(press.get("intent", ""))):
			_waiter["accepted"] = {"intent": press.intent, "gesture": gesture, "frame": Engine.get_process_frames(),
				"source_gates": _live_state(_waiter.args)}
	return true


func _live_state(args: Dictionary) -> Dictionary:
	var state: Dictionary = args.get("source_state", {}).duplicate(false)
	var provider: Variant = args.get("live_context")
	if provider is Callable and provider.is_valid():
		var current: Variant = provider.call()
		if current is Dictionary:
			var np: Variant = current.get("np_r10", current.get("side", {}).get("NP", {}))
			if np is Dictionary:
				state.merge(np, true)
	return state


func _input_permitted(intent: String) -> bool:
	if _waiter.get("input_enabled", false) != true or intent.is_empty():
		return false
	var state := _live_state(_waiter.args)
	if _waiter.mode == "credits_roll":
		return false # Motion input has its own priority gate and samples the held modifier.
	if _waiter.mode == "ending_page":
		return intent == "confirm" and state.get("ending_skip_input_gate", false) == true
	return state.get("wait_input_gate", state.get("ending_skip_input_gate", true)) == true


func _wait_input(ticket: Dictionary, duration: float, mode: String, args: Dictionary, allow_input: bool,
		sample := Callable()) -> Dictionary:
	if not _waiter.is_empty():
		return _reject(ticket, "np_input_wait_already_owned")
	var generation := _generation
	var started := _clock_ms
	_waiter = {"ticket": ticket, "mode": mode, "args": args, "input_enabled": allow_input,
		"frame": Engine.get_process_frames(), "generation": generation, "accepted": {}}
	if mode == "credits_roll":
		var original := _live_state(args)
		# FILE 0x26D1 installs the original row's enable bit and C+210 only once.
		_waiter["roll_gate"] = allow_input and original.get("ending_skip_input_gate", false) == true
	if sample.is_valid():
		sample.call(0.0)
	while generation == _generation and _waiter.accepted.is_empty() and _accepted_driver_cancel.is_empty() and _clock_ms < started + duration:
		await get_tree().process_frame
		if generation == _generation and mode == "credits_roll":
			_accept_roll_ctrl_if_active()
		if sample.is_valid() and generation == _generation:
			sample.call(clampf((_clock_ms - started) / maxf(1.0, duration), 0.0, 1.0))
	if generation != _generation:
		return _reject(ticket, "np_input_wait_superseded")
	var accepted: Dictionary = _waiter.accepted
	_waiter = {}
	if not _accepted_driver_cancel.is_empty():
		return _pass(ticket, "driver_cancel", {"driver_signal": _accepted_driver_cancel.signal.duplicate(true)})
	if sample.is_valid():
		sample.call(1.0)
	var result_value := "accepted"
	if mode == "credits_roll":
		result_value = "natural_release" if accepted.is_empty() else "original_skip_release"
	return _pass(ticket, result_value, {"released": true, "input": accepted,
		"cause": "clock" if accepted.is_empty() else "input", "elapsed_ms": _clock_ms - started,
		"gate_source": accepted.get("motion_row_gate", false) == true,
		"gate_input": accepted.get("intent", "") in ["ctrl_held", "motion_confirm"]})


func _has_front_input() -> bool:
	return not _paused and not _muted and is_inside_tree() and not get_tree().paused \
		and (DisplayServer.get_name() == "headless" or get_window().has_focus())


func _roll_can_accept_keyboard() -> bool:
	# The current NP task owns the input scope after its first active update.
	return _waiter.get("roll_gate", false) and _waiter.accepted.is_empty() and _has_front_input() \
		and Engine.get_process_frames() > int(_waiter.frame)


func _accept_roll_ctrl_if_active() -> void:
	if not owns_input() or _ctrl_held.is_empty() or not _roll_can_accept_keyboard():
		return
	var press: Dictionary = _ctrl_held.values()[0]
	_waiter.accepted = press.merged({"frame": Engine.get_process_frames(), "motion_row_gate": true,
		"scope": 0x710, "binding": "scrgrp4:motion_90_29:Sys80_17"})


func _notification(what: int) -> void:
	if what in [NOTIFICATION_WM_WINDOW_FOCUS_OUT, NOTIFICATION_APPLICATION_FOCUS_OUT, NOTIFICATION_APPLICATION_PAUSED] \
			or (what == NOTIFICATION_PAUSED and is_inside_tree() and get_tree().paused):
		_clear_held_input()


func _clear_held_input() -> void:
	# Preserve the script wait. A release after returning must have a new press.
	_ctrl_held.clear()
	_held.clear()


func _ending_motion_timing(args: Dictionary) -> Dictionary:
	return _motion_timing(args, 293800)


# Both stop commands and the ending use the original motion time gate.
func _motion_timing(args: Dictionary, duration: int) -> Dictionary:
	var source := _live_state(args)
	var input_allowed: bool = source.get("ending_skip_input_gate", false) == true
	# Original IPL sets WORD32 to 1, C+228 and DWORD600 to zero on a normal cold run.
	var word32: int = int(source.get("endroll_input_word32", 1))
	var mode_switch: int = int(source.get("endroll_modeswitch_c228", 0))
	var instant_override: int = int(source.get("endroll_override_600", 0))
	var fast_held := _has_front_input() and not _ctrl_held.is_empty()
	var immediate := input_allowed and ((mode_switch == 0 and word32 == 0) or instant_override != 0 or fast_held)
	return {"duration_ms": 0 if immediate else duration, "input_allowed": input_allowed,
		"instant_by_held_ctrl": immediate and fast_held}


func _credit_call(ticket: Dictionary, args: Dictionary, rows: Array[Dictionary]) -> Dictionary:
	var code := int(str(ticket.node).get_slice("/", 2))
	if not String(ticket.node).begins_with("end_oretuba/CODE/") or ticket.frame_id.is_empty():
		return _reject(ticket, "np_credits_parent_unbound")
	match code:
		96:
			if int(_live_state(args).get("flag.1921", -1)) != 0:
				return _reject(ticket, "np_first_watch_gate_source_unbound")
			return _pass(ticket, "accepted", {"original_input_gate": false})
		168:
			if not _credits.get("roll_released", false):
				return _reject(ticket, "np_ending_input_restore_before_endroll_return")
			return _pass(ticket, "accepted", {"original_input_gate": true})
		896:
			_credits = {"frame_id": ticket.frame_id, "measured": false, "start_picture": false, "roll_released": false}
			return _pass(ticket, "accepted")
		912, 976:
			if _credits.get("frame_id") != ticket.frame_id:
				return _reject(ticket, "np_endroll_setup_stale")
			return _pass(ticket, "accepted")
		928:
			if _credits.get("frame_id") != ticket.frame_id:
				return _reject(ticket, "np_endroll_eyecatch_query_stale")
			return _pass(ticket, int(not _eye_state.is_empty()))
		1048:
			var row := _role(rows, "ending_music")
			var audio := _media.audio(row)
			if audio.is_empty():
				return _reject(ticket, "np_credits_music_unreadable")
			_credit_player.stream = audio.stream
			_credit_player.volume_db = 0.0
			if not _muted:
				_credit_player.play()
			_credits["music_use_id"] = row.use_id
			return _pass(ticket, "accepted", {"audio_started": not _muted, "stream_length": _credit_player.stream.get_length()})
		1072:
			if _live_state(args).get("choice_overlay_active", false) and not await _elapsed(300.0):
				return _reject(ticket, "np_credits_overlay_superseded")
			return _pass(ticket, "accepted")
		1104:
			var row := _role(rows, "credits_measure")
			var texture := _media.canvas_texture(row, Vector2i(421, 6531))
			if texture == null:
				return _reject(ticket, "np_credits_strip_dimensions_unbound")
			if OS.has_feature("mobile"):
				_credits["measured_strip"] = texture
			_credits.measured = true
			return _pass(ticket, "accepted", {"native_size": [421, 6531]})
		1128, 476:
			_capture_world()
			return _pass(ticket, "accepted")
		1160, 616:
			var row := _role(rows, "ending_scene")
			return await _credit_picture(ticket, row, 2000.0 if code == 1160 else 1200.0)
		1192:
			return await _wait_input(ticket, 250.0, "clock", args, true)
		1404:
			var row := _role(rows, "credits_sprite")
			var texture := _media.canvas_texture(row, Vector2i(421, 6531))
			if not _credits.get("measured", false) or texture == null:
				return _reject(ticket, "np_credits_strip_unbound")
			_set_picture(_credits_image, row, texture, Vector2(430, 720))
			_credits.erase("measured_strip")
			_credits.start_picture = true
			return _pass(ticket, "accepted")
		1624:
			if _credits.get("frame_id") != ticket.frame_id or not _credits.get("start_picture", false) or _credits_image.texture == null:
				return _reject(ticket, "np_endroll_active_strip_owner_unbound")
			# scrgrp4 FILE 0x2500 evaluates the registered motion time callback at install only.
			var timing := _ending_motion_timing(args)
			var result := await _wait_input(ticket, float(timing.duration_ms), "credits_roll", args, true, func(p: float) -> void:
					_credits_image.position.y = floorf(lerpf(720.0, -6531.0, p)))
			if not result.ok:
				return result
			if result.get("value") == "driver_cancel":
				return result
			if timing.instant_by_held_ctrl:
				result["value"] = "original_skip_release"
				result["cause"] = "install_time_callback"
				result["gate_source"] = timing.input_allowed
				result["gate_input"] = true
			result["installed_duration_ms"] = timing.duration_ms
			result["install_motion_gate"] = timing.input_allowed
			_credits_image.texture = null
			_credits_image.hide()
			_credits.roll_released = true
			result["activity_released"] = true
			result["ending_audio_still_playing"] = _credit_player.playing
			result["source_cleanup_code"] = 0x658
			return result
		1648:
			if not _credits.get("roll_released", false):
				return _reject(ticket, "np_endroll_tail_before_retirement")
			return await _credit_to_black(ticket, 1200.0)
		380:
			var row := _role(rows, "credits_sprite")
			var texture := _media.texture(row)
			if texture == null:
				return _reject(ticket, "np_ending_contingency_sprite_unreadable")
			_set_picture(_credits_image, row, texture)
			return _pass(ticket, "accepted")
		420:
			if _credit_player.playing:
				if not await _animate(1000.0, func(p: float) -> void: _credit_player.volume_db = linear_to_db(maxf(0.0001, 1.0 - p))):
					return _reject(ticket, "np_ending_sound_retirement_superseded")
				_credit_player.stop()
			return _pass(ticket, "accepted")
		656:
			if _role(rows, "ending_voice").get("selection_status") != "missing":
				return _reject(ticket, "np_ending_voice_contract_mismatch")
			return _pass(ticket, "accepted", {"voice_request_started": false, "original_lookup": "first_miss"})
		672:
			return await _wait_input(ticket, 2147483647.0, "ending_page", args, true)
		696:
			return await _credit_to_black(ticket, 2400.0)
		452, 516, 720:
			return _pass(ticket, "accepted", {"active_voice_or_overlay": false})
	return _reject(ticket, "np_ending_operation_unproven", str(code))


func _credit_picture(ticket: Dictionary, row: Dictionary, duration: float) -> Dictionary:
	var texture := _media.texture(row)
	if texture == null:
		return _reject(ticket, "np_credits_background_unreadable")
	show()
	if _retired_layers.get_child_count() == 0:
		_capture_world()
	_wave = {}
	_scroll = {}
	_clear_actors()
	_background_image.material = null
	_set_picture(_background_image, row, texture)
	_background = {"row": row, "point": [0, 0], "color": 0}
	var finished := await _dissolve_retired(duration, null)
	return _pass(ticket, "accepted", {"asset_use_id": row.use_id}) if finished else _reject(ticket, "np_credits_background_superseded")


func _credit_to_black(ticket: Dictionary, duration: float) -> Dictionary:
	_capture_world()
	_background_image.texture = null
	_background_image.material = null
	_background = {}
	_root_layer.color = Color.BLACK
	var finished := await _dissolve_retired(duration, null)
	return _pass(ticket, "accepted") if finished else _reject(ticket, "np_credits_transition_superseded")


func _driver_cleanup(ticket: Dictionary, args: Dictionary) -> Dictionary:
	var pending: Dictionary = args.get("driver_cancel", {})
	var prior: Dictionary = _accepted_driver_cancel.get("request", {})
	if ticket.node != "scrmain/FILE/658" or prior.is_empty() or not _waiter.is_empty() \
			or prior.get("epoch") != ticket.epoch or prior.get("frame_id") != ticket.frame_id \
			or pending.get("frame_id") != ticket.frame_id or pending.get("words") != _accepted_driver_cancel.signal.get("words"):
		return _reject(ticket, "np_driver_cleanup_owner_unbound")
	_credit_player.stop()
	_credit_player.stream = null
	if _audio != null:
		_audio.reset()
	_credits_image.texture = null
	_credits_image.hide()
	_credits = {}
	_retire_date_overlay()
	_clear_captured()
	_eye_top.texture = null
	_eye_bottom.texture = null
	_eye_state = {}
	_film.color = Color.TRANSPARENT
	_film_state = {}
	var generation := _generation
	await get_tree().process_frame
	if generation != _generation:
		return _reject(ticket, "np_driver_cleanup_superseded")
	if _credit_player.playing or _credits_image.texture != null or not _waiter.is_empty() or is_instance_valid(_date_overlay):
		return _reject(ticket, "np_driver_cleanup_unfinished")
	_accepted_driver_cancel = {}
	return _pass(ticket, "cleaned", {"438_finished": true, "task12_finished": true, "47C_after": 0})


func _process(delta: float) -> void:
	if _paused:
		return
	var step := maxf(0.0, delta * 1000.0)
	_clock_ms += step
	if not _wave.is_empty():
		NpWave.tick(_wave, _background_image.material, step)
	if not _scroll.is_empty():
		_scroll.elapsed_ms += step
		var progress := clampf(float(_scroll.elapsed_ms) / maxf(1.0, float(_scroll.duration_ms)), 0.0, 1.0)
		_background_image.position = _point(_scroll.from).lerp(_point(_scroll.to), progress)
		_background.point = _xy(_background_image.position)
		if progress == 1.0:
			_scroll = {}
	_advance_shakes(step)


func _advance_shakes(step: float) -> void:
	for key: String in _sprite_motion.keys():
		var motion: Dictionary = _sprite_motion[key]
		motion.elapsed_ms += step
		var point := _point(motion.origin)
		if _restored_release_finished(motion, key):
			_sprite_motion.erase(key)
		elif motion.get("sustained", false):
			point += VisualOptions.offset(Vector2(0, _shake_sample(motion, 22, true)))
		elif float(motion.elapsed_ms) >= float(motion.duration_ms):
			_sprite_motion.erase(key)
		else:
			point += VisualOptions.offset(_point(motion.amplitude) * sin(float(motion.elapsed_ms) * TAU / 110.0))
		_actor_pose(key, point, float(_actors[key].opacity))
	if not _quake_state.is_empty():
		_quake_state.elapsed_ms += step
		var point := Vector2.ZERO
		if _restored_release_finished(_quake_state):
			_quake_state = {}
		elif _quake_state.get("sustained", false):
			point.x = _shake_sample(_quake_state, -14, false)
		elif float(_quake_state.elapsed_ms) >= float(_quake_state.duration_ms):
			_quake_state = {}
		else:
			point = _point(_quake_state.amplitude) * sin(float(_quake_state.elapsed_ms) * TAU / 110.0)
		point = VisualOptions.offset(point)
		_set_quake_offset(point)


func snapshot() -> Dictionary:
	# A chapter may queue its first portrait before it shows the scene.
	# Restore drops the request token, but that hidden stage still owns data.
	if not _restored and _last_request.is_empty() and not visible:
		return {}
	var saved := {"schema": SNAPSHOT_SCHEMA, "graph_sha256": MediaAccess.GRAPH_SHA, "visible": visible,
		"background": _background.duplicate(true), "actors": _actors.duplicate(true), "pending": _pending.duplicate(true),
		"film": _film_state.duplicate(true), "wave": _wave.duplicate(), "eye": _eye_state.duplicate(true),
		"scroll": _scroll.duplicate(true), "sprite_motion": _sprite_motion.duplicate(true), "quake": _quake_state.duplicate(),
		"face_state": _face_state.duplicate(true), "meta": _source_meta.duplicate(true), "font": _label_style.duplicate(true),
		"audio": _audio.snapshot() if _audio != null else {}}
	if not _queued_actor.is_empty():
		saved["queued_actor"] = _queued_actor.duplicate(true)
	# A migrated sequential 15316 and a paired 15448 with an expired
	# pre-fix shake can look identical. Never migrate these points twice.
	if _actors.get("3", {}).get("row", {}).get("use_id") == 717322:
		saved["paired_pose_version"] = 1
	return saved


func validate_snapshot(value: Dictionary, require_playback := false) -> bool:
	if not Fields.matches(value.get("schema"), SNAPSHOT_SCHEMA) or not Fields.matches(value.get("graph_sha256"), MediaAccess.GRAPH_SHA) \
			or not SavedStage.valid(value):
		return false
	var background: Dictionary = value.background.get("row", {})
	if not background.is_empty() and not _snapshot_binding_valid(background, ["draw_bg", "scene_main", "scroll_scene_main", "ending_scene"]):
		return false
	if not value.eye.is_empty() and not _snapshot_binding_valid(value.eye.row, ["eye"]):
		return false
	for layer: Dictionary in [value.actors, value.pending]:
		for actor: Dictionary in layer.values():
			if not _snapshot_binding_valid(actor.row, ["bustshot"]):
				return false
	if value.has("queued_actor") and not _valid_actor_batch(value.queued_actor, value.actors):
		return false
	if value.has("paired_pose_version") and (not Fields.matches(value.paired_pose_version, 1) \
			or value.actors.get("3", {}).get("row", {}).get("use_id") != 717322):
		return false
	if not value.wave.is_empty() and (background.is_empty() or not Fields.matches(value.wave.get("producer_use_id"), background.use_id) \
			or not Fields.matches(value.wave.get("speed"), 1) or value.wave.get("origin") not in ["a01_a0/CODE/448", "a06_c0/CODE/532"]):
		return false
	var face: Dictionary = value.face_state
	if _media.protected_face_snapshot(face):
		if not _media.valid_protected_face_snapshot(face):
			return false
	elif face.get("status") in ["displayed_highres", "displayed_original"]:
		var use_id := int(face.get("use_id", -1))
		var request := _media.material(use_id)
		var material := _media.material(int(face.get("material_use_id", use_id)))
		if request.get("node") != face.get("node") or not face.get("highres") is bool \
				or request.get("role") not in ["synchronized_face_crop", "synchronized_face_choice"] \
				or material.get("role") != "synchronized_face_crop" \
				or face.get("asset_key", material.get("asset_key")) != material.get("asset_key") \
				or (request.role == "synchronized_face_crop" and material.use_id != request.use_id):
			return false
	if value.audio.is_empty():
		return true
	if _audio == null:
		return false
	return _audio.can_restore(value.audio) if require_playback and not _muted else _audio.validate_snapshot(value.audio)


func _snapshot_binding_valid(row: Dictionary, roles: Array) -> bool:
	if not _number(row.get("use_id")) or row.get("role") not in roles \
			or row.get("selection_status") not in ["selected_original", "selected_hd"]:
		return false
	var expected := _media.material(int(row.use_id))
	if expected.is_empty():
		return false
	for field: String in ["role", "kind", "scene", "asset_key", "node", "site"]:
		if not Fields.matches(row.get(field), expected.get(field)):
			return false
	if row.role == "bustshot":
		return not _saved_actor_material(row).is_empty()
	return _same_image(row, expected)


func _same_image(row: Dictionary, expected: Dictionary) -> bool:
	return Fields.matches(row.get("canonical_id"), expected.get("canonical_id")) \
		and Fields.matches(row.get("geometry"), expected.get("geometry")) and Fields.matches(row.get("parts"), expected.get("parts"))


func _saved_actor_material(row: Dictionary) -> Dictionary:
	var use_id := int(row.get("use_id", -1))
	var expected := _media.material(use_id)
	if expected.is_empty() or row.get("scene") != expected.get("scene") or row.get("asset_key") != expected.get("asset_key"):
		return {}
	if _same_image(row, expected):
		return row
	var retired: Dictionary = _media.retired_portrait_rows.get(str(use_id), {})
	var prior: Dictionary = retired.get("previous", {})
	if prior.is_empty() or expected.get("role") != "bustshot" or row.get("site") != expected.get("site") \
			or expected.get("canonical_id") != retired.get("current_canonical_id") \
			or row.get("scene") != prior.get("scene") or row.get("asset_key") != prior.get("asset_key") \
			or not _same_image(row, prior):
		return {}
	return expected


func _recover_legacy_shake(actors: Dictionary) -> void:
	# In a03_a0 only, a 14632 shake (amplitude 10) could be baked into
	# the saved X of HIY_C14S, even after the timer had expired. 15184
	# draws it at -300 and 15448 moves it by +50. Do not quantize an arc.
	var pose: Dictionary = actors.get("3", {})
	var companion: Dictionary = actors.get("5", {})
	if pose.get("row", {}).get("use_id") != 717322:
		return
	var point := _point(pose.point)
	var other := _point(companion.get("point"))
	if point.y != 0.0 or other.y != 0.0 or other.x not in [50.0,250.0]:
		return
	var near_start := absf(point.x + 300.0) <= 10.0
	var near_end := absf(point.x + 250.0) <= 10.0
	if not near_start and not near_end:
		return
	match int(companion.get("row", {}).get("use_id", -1)):
		717314:
			# Sequential legacy moves: the first slot can have finished alone.
			if _pending.get("5", {}).get("row", {}).get("use_id") == 717321:
				pose.point = [-300.0 if near_start else -250.0, 0.0]
		717321, 717328:
			# Once paired, slot 5 identifies the endpoint even if the old
			# timer has already snapped slot 3 all the way back to -300.
			pose.point = [-250.0 if other.x == 250.0 else -300.0, 0.0]


func _recover_legacy_draw(actors: Dictionary) -> void:
	# Pre-batch saves could carry the first draw long after its submission.
	# Only reconcile these fixed slot 5 -> slot 3 pairs, and never guess a
	# submission from an empty stage. Both source sequences are linear.
	var queued: Dictionary = _pending.get("5", {})
	var use_id := int(queued.get("row", {}).get("use_id", -1))
	if not DRAW_BY_ACTOR.has(use_id):
		return
	var source := _media.material(use_id)
	var submit_id: int = DRAW_BY_ACTOR[use_id]
	var pose: Dictionary = actors.get("5", {})
	var peer: Dictionary = actors.get("3", {}).get("row", {})
	for row: Dictionary in [pose.get("row", {}), peer]:
		var live_id := int(row.get("use_id", -1))
		if live_id < 0 or live_id == submit_id:
			continue
		var live := _media.material(live_id)
		if live.get("scene") == source.scene and int(live.get("site", {}).get("CODE", -1)) > int(source.site.CODE):
			_pending.erase("5")
			return
	if int(peer.get("use_id", -1)) == submit_id:
		# A legacy 15448 snapshot can already contain the destination.
		if not pose.is_empty():
			queued.point = pose.point
			queued.opacity = pose.opacity
		actors["5"] = queued
		_pending.erase("5")


func restore(value: Dictionary, before_audio := Callable()) -> bool:
	if value.is_empty():
		return true
	if not validate_snapshot(value, true):
		return false
	reset()
	_background = value.background.duplicate(true)
	if not _background.is_empty():
		_root_layer.color = _rgb(int(_background.get("color", 0)), 256)
		var row: Dictionary = _background.get("row", {})
		if not row.is_empty():
			var texture := _media.texture(row)
			if texture == null:
				reset()
				return false
			_set_picture(_background_image, row, texture, _point(_background.get("point")))
	_pending = value.pending.duplicate(true)
	_queued_actor = value.get("queued_actor", {}).duplicate(true)
	for slot: String in _pending:
		_pending[slot]["row"] = _saved_actor_material(_pending[slot]["row"])
	var actors: Dictionary = value.actors.duplicate(true)
	if not value.has("paired_pose_version"):
		_recover_legacy_shake(actors)
	_recover_legacy_draw(actors)
	for slot: String in actors:
		var actor: Dictionary = actors[slot]
		actor["row"] = _saved_actor_material(actor["row"])
		if not _install_actor(slot, actor):
			reset()
			return false
	_film_state = value.film.duplicate(true)
	if not _film_state.is_empty():
		_film.color = _rgb(int(_film_state.get("rgb", 0)), int(_film_state.get("strength", 0)))
	_wave = value.wave.duplicate(true)
	if not _wave.is_empty():
		# The original draw-restoration mailbox clears phase and sets its first deadline at 16 ms.
		_wave.phase = 0
		_wave.fraction_ms = 0.0
		_bind_wave()
	_scroll = value.scroll.duplicate(true)
	_sprite_motion = value.sprite_motion.duplicate(true)
	# A pre-fix snapshot of 15184 or 15448 may still contain the 14632
	# timer from the prior slot-3 expression. The new one has no shake.
	if _actors.get("3", {}).get("row", {}).get("use_id") == 717322:
		_sprite_motion.erase("3")
	_quake_state = value.quake.duplicate(true)
	# A restored stage can stay paused until the player resumes reading.
	_advance_shakes(0.0)
	_face_state = value.face_state.duplicate(true)
	_source_meta = value.meta.duplicate(true)
	if _face_state.get("status") in ["displayed_highres", "displayed_original"] and not _restore_displayed_face():
		reset()
		return false
	_label_style = value.font.duplicate(true)
	if not value.eye.is_empty():
		var row: Dictionary = value.eye.get("row", {})
		if not _bind_eye(row):
			reset()
			return false
		_eye_state = value.eye.duplicate(true)
		_eye_amount(float(_eye_state.get("amount", 0.0)))
	# Muted chapter previews own only the saved picture. validate_snapshot
	# already checked the lane descriptors. A missing sound bank must not
	# erase a valid miniature, and a preview must never start a saved voice.
	if not _muted and not value.audio.is_empty():
		if _audio == null or not _audio.restore(value.audio, before_audio):
			reset()
			return false
	elif before_audio.is_valid():
		before_audio.call()
	visible = bool(value.visible)
	_restored = true
	return true


func _restore_displayed_face() -> bool:
	var saved := _face_state
	var request := _media.material(int(saved["use_id"]))
	var material := _media.material(int(saved.get("material_use_id", saved["use_id"])))
	var condition: Dictionary = material.get("conditional_hd", {})
	var legacy_gate: Dictionary = condition.get("original_gate_conditions", {})
	var name: String = saved.get("speaker_sha", legacy_gate.get("speaker_sha256", ""))
	var alias: String = saved.get("alias", _face_alias(condition.get("original_asset_name")))
	var asset: Array = FaceRegistry.ASSET_BY_ALIAS.get(alias, [])
	var registration := _face_registration(alias, name)
	if asset.is_empty() or registration.is_empty() or asset[0] != material.get("asset_key"):
		return false
	# A failed original lookup can leave an old texture live after its previous owner changes.
	var owner := {"alias": alias, "speaker_sha": name, "registration": registration, "branch": saved.original_branch,
		"permit_native_face_derivation": saved.get("status") == "displayed_original" and saved.get("highres") == false}
	var highres: bool = saved.highres and request.use_id == material.use_id \
		and legacy_gate.get("speaker_sha256") == name and legacy_gate.get("registration_CODE") == registration[0] \
		and condition.get("original_raw_sha256") == asset[1] and condition.get("original_rgba8_sha256") == _original_face_rgba(material)
	var selection := _media.face_selection_record(material)
	var restored := false
	if _media.protected_face_snapshot(saved):
		# Retained faces keep their original owner and draw mode through restore.
		if (saved.highres and not highres) or not _show_face(request, material, owner, saved.highres, selection):
			return false
		if saved.has("last_lookup"):
			_face_state["last_lookup"] = saved.last_lookup
		return true
	if selection.get("gate_policy", {}).get("kind") == "np_active_original_raster_zero_overlay":
		# Older saves retain the native canvas identity and active binding. The
		# exact admitted crop can now be drawn from the shared high-resolution sheet.
		var current_owner := _selected_face_owner(name)
		var saved_identity: String = saved.get("source_canonical_id", "")
		var expected_identity: String = selection.get("rendition", {}).get("target_id", "") if saved.highres else material.canonical_id
		var retired: Dictionary = _media.retired_portrait_face_ids.get(str(int(request.use_id)), {})
		if (saved.highres and not expected_identity.is_empty() and retired.get("current") == expected_identity
				and retired.get("scene") == request.scene and retired.get("asset_key") == material.asset_key
				and not saved_identity.is_empty() and retired.get("previous") == saved_identity):
			saved_identity = expected_identity
		if not current_owner.is_empty() and current_owner.alias == alias and current_owner.branch == owner.branch \
				and saved_identity == expected_identity and _approved_face_hd(material, request, current_owner, asset[1], selection):
			restored = _show_face(request, material, current_owner, true, selection)
		elif saved.highres and saved_identity == expected_identity and saved.status == "displayed_highres":
			var previous := _retained_face_owner(request, owner, selection.gate_policy)
			if not previous.is_empty() and _approved_face_hd(material, request, previous, asset[1], selection):
				restored = _show_face(request, material, previous, true, selection)
	if not restored and not ((highres and _show_face(request, material, owner, true)) \
			or _show_face(request, material, owner, false, {}, saved)):
		return false
	if saved.has("last_lookup"):
		_face_state["last_lookup"] = saved.last_lookup
	return true


func _retained_face_owner(request: Dictionary, owner: Dictionary, policy: Dictionary) -> Dictionary:
	# Print keeps its crop until the next page. Some scripts release its
	# binding or replace the actor first. Prove both operations from the
	# original scene without putting the old owner back into the live stage.
	var recipe: Dictionary = policy.get("original_gate_conditions", {}).get("original_recipe", {})
	var explicit: bool = owner.branch == "explicit_binding"
	var code: Variant = recipe.get("binding_CODE" if explicit else "draw_CODE")
	if not _number(code) or owner.branch not in ["explicit_binding", "ordinary_slot_fallback"]:
		return {}
	var graph := Graph.new()
	if not graph.configure():
		return {}
	var page := graph.step_record(request.node)
	var line: Dictionary = page.get("np_line", {})
	if line.get("face_policy") != "query_original_name_and_active_binding_or_slot" \
			or FaceRegistry.SPEAKER_SHA.get(line.get("original_speaker")) != owner.speaker_sha \
			or not _media.face_rows(request.node, line).has(request):
		return {}
	var source := graph.node("%s/CODE/%d" % [String(request.node).get_slice("/", 0), int(code)])
	var args: Array = source.get("semantics", {}).get("source_push_order", [])
	if args.size() < 2 or _face_alias(args[1]) != owner.alias:
		return {}
	var link: String = source.next
	while link != request.node:
		var step := graph.node(link)
		if step.get("operation") not in ["np.call._PlayVoice", "np.call._ShakeBS", "np.call._PlaySE", "np.call._Font"] \
				or int(String(step.next).get_slice("/", 2)) <= int(link.get_slice("/", 2)):
			return {}
		link = step.next
	var change := graph.node(page.np_node.next)
	if change.get("semantics", {}).get("rule") in ["font", "stop_bustshot_shake"]:
		change = graph.node(change.next)
	var operation: Dictionary = change.get("semantics", {})
	var values: Array = operation.get("source_push_order", [])
	if explicit:
		if source.semantics.rule != "face_bind" or args[0].sha256 != owner.speaker_sha \
				or operation.get("rule") != "face_bind" or values[0].sha256 != owner.speaker_sha \
				or not _face_alias(values[1]).is_empty() or _source_meta.get("face_bindings", {}).has(owner.speaker_sha):
			return {}
		return owner.merged({"node": source.node})
	if source.semantics.rule != "draw_bustshot" or args.size() != 19 or args[-1] != 0 \
			or operation.get("rule") not in ["draw_bustshot", "fade_bustshot"] or values[0] != args[0] or values[-1] != 0:
		return {}
	var slot := str(int(args[0]))
	if operation.rule == "fade_bustshot":
		if _actors.has(slot):
			return {}
	elif _actors.get(slot, {}).get("row", {}).get("use_id") not in operation.asset_uses:
		return {}
	return owner.merged({"node": source.node, "slot": int(args[0]), "deferred": false})


func reset() -> void:
	_generation += 1
	_waiter = {}
	_last_request = {}
	_restored = false
	_clear_held_input()
	_clock_ms = 0.0
	if _audio != null:
		_audio.reset()
	_sprite_motion.clear()
	_shake_waits.clear()
	if _canvas == null:
		return
	_clear_actors()
	_clear_captured()
	_retire_date_overlay()
	_background = {}
	_pending = {}
	_queued_actor = {}
	_film_state = {}
	_wave = {}
	_scroll = {}
	_eye_state = {}
	_face_state = {}
	_source_meta = {}
	_label_style = {}
	_quake_state = {}
	_credits = {}
	_accepted_driver_cancel = {}
	_event_background()
	_background_image.texture = null
	_background_image.material = null
	_eye_top.texture = null
	_eye_bottom.texture = null
	_front_face.texture = null
	_film.color = Color.TRANSPARENT
	_flash.color = Color.TRANSPARENT
	_credits_image.texture = null
	_credit_player.stop()
	_credit_player.stream = null
	_root_layer.color = Color.BLACK
	_set_quake_offset(Vector2.ZERO)
	hide()


func set_paused(paused: bool) -> void:
	_paused = paused
	if paused:
		_clear_held_input()
	if _audio != null:
		_audio.set_paused(paused)
	if _credit_player != null:
		_credit_player.stream_paused = paused


func voice_status(use_id: int) -> Dictionary:
	if _audio != null and _audio.has_method("voice_status"):
		return _audio.voice_status(use_id)
	return {}

func _event_background(row: Dictionary = {}) -> void:
	StoryEvents.display(self,_background_image,row,{})
