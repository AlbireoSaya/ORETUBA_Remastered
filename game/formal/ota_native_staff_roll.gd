extends "res://formal/presentation_staff_roll.gd"


func play_borrowed(program: Dictionary, catalog: Object) -> Dictionary:
	if active():
		return {"ok": false, "status": "ota_staff_busy", "busy": true, "released": false}
	if not _validate(program) or not _load_borrowed_layers(program, catalog):
		_release_layers()
		return {"ok": false, "status": "ota_staff_recipe_layers_unavailable"}
	_program = program
	_started = true
	_cancel_input = ""
	_position = 0
	_matte.modulate.a = 0.0
	_layout()
	_begin(Phase.OPENING)
	show()
	set_process(true)
	var result: Dictionary = await completed
	_program.clear()
	if result.get("state") == "ended":
		return result.merged({"outcome": "natural", "load_result": "object", "start_result": 1,
			"render_task_released": true, "input_intent": null})
	if result.get("state") == "cancelled" and result.get("cancel_input") == "escape":
		return result.merged({"outcome": "allowed_first_escape", "load_result": "object",
			"start_result": 1, "render_task_released": true, "input_intent": "original_first_escape",
			"input_phase": "scrolling", "input_retired": true, "key_scan": 1, "key_edge": "down",
			"repeated": false})
	return {"ok": false, "status": result.get("status", "ota_staff_release_unconfirmed"),
		"released": result.get("released", false)}


func skip(input_name: String) -> bool:
	return input_name == "escape" and super.skip(input_name)


func _load_borrowed_layers(program: Dictionary, catalog: Object) -> bool:
	var background: Texture2D = program.get("prepared_background")
	if background == null or background.get_size() != Vector2(800, 600):
		return false
	_add_image(background, Vector2.ZERO)
	for spec: Dictionary in program.groups:
		var native := Vector2(float(spec.width), float(spec.height))
		var expected := native
		var texture: Texture2D
		if spec.has("picture"):
			texture = catalog.picture_selection_texture(spec.picture)
			var physical: Array = spec.picture.rendition.parts[0].raster_size
			expected = Vector2(float(physical[0]), float(physical[1]))
		else:
			texture = _texture(spec.get("file", ""), catalog)
		if texture == null or texture.get_size() != expected:
			return false
		var node := _add_image(texture, Vector2(float(spec.x), float(spec.y)))
		node.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		node.stretch_mode = TextureRect.STRETCH_SCALE
		node.size = native
		node.hide()
		node.modulate.a = 0.0
		_groups.append({"node": node, "spec": spec, "phase": 0, "since": 0.0})
	for row: Dictionary in program.rows:
		if not _add_row(row, catalog):
			return false
	return true
