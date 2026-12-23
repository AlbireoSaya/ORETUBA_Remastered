
# An old chapter-card bookmark has no physical OT pages. Upgrade only its
# exact, settled BG05A projection, preserving the bookmark and all non-visual
# state. Read the real authored site bindings; never dispatch the source script.
func _bridge_saved_view(runtime: Dictionary, value: Dictionary) -> Dictionary:
	var ref: Dictionary = runtime.get("reference",{})
	if ref.get("source") != "OT" or ref.get("scene") != "s01_14j1.sob" \
			or runtime.has("whole_upgrade_visit_v1") or _catalog == null \
			or _inherited_program_sha != "60876a2c9d9a08f790eff8272cd671180372e25ac7bc164204ed8317d33c49d6" \
			or _inherited_plan_sha != "da1f4a012b8cdc8b29b517531faac0c3ebe78d10778df43c868f40a023815c01":
		return value
	var frames: Dictionary = @ROWS@
	var pc: int = frames.get(ref.get("step"),0)
	if pc == 0:
		return value
	var stage: Dictionary = value.get("stage",{})
	if stage.has("ot_stage_scope") or stage.has("ot_approx_stage") or stage.get("black_alpha",0.0) != 0.0:
		return value
	for key: String in ["pending_background","previous_background","previous_motion","fade_motion","eye_asset","eye_motion"]:
		if not stage.get(key,{}).is_empty():
			return value
	var bg: Dictionary = stage.get("background",{})
	var old: Dictionary = bg.get("asset",{})
	var view: Dictionary = bg.get("args",{})
	if old.get("asset_key") != "OT:PIC.LPK/bg05a.elg" or old.get("operation") != "file" \
			or old.get("files",{}).get("main") != "res://media/38/38770d08148dddee1ebe2a6023e8ea651962028d2d83ab5b23859d677ce4d5de.png" \
			or old.has("image_selection_request") or not _bridge_coords(view.get("canvas"),[800,600]) \
			or not _bridge_coords(view.get("rect"),[0,0,1200,600]) \
			or not _bridge_coords(view.get("ot_approx_bg_effects",{}).get("pan_origin"),[0,0]):
		return value
	var layers: Dictionary = stage.get("layers",{})
	if pc < 6984:
		if not layers.is_empty():
			return value
	else:
		var layer: Dictionary = layers.get("1",{})
		var a: Dictionary = layer.get("asset",{})
		if layers.size() != 1 or a.get("operation") != "file" or a.has("asset_key") \
				or a.get("files",{}).get("main") != "res://media/56/56cff9aa75407f08cc1934f0f2b27e1cdb6f77ff0bc16d22f9af67c1bfa545d1.png" \
				or not _bridge_coords(a.get("geometry",{}).get("raster_size"),[888,1084]) \
				or not _bridge_coords(layer.get("canvas"),[1920,1080]) \
				or not _bridge_coords(layer.get("rect"),[560,104,799,976]) \
				or layer.get("z") != 19 or layer.has("motion"):
			return value
	var visit: Dictionary = runtime.get("approx_visit_v1",{})
	var flags: Dictionary = runtime.get("state",{}).get("ot",{}).get("flags",{})
	var gray: bool = pc == 6984
	if visit.get("normal_G892_zero") != true or visit.get("scene") != ref.scene \
			or visit.get("epoch") != runtime.get("epoch") or visit.get("visit_id") != runtime.get("visit_id") \
			or flags.get("905") != 0 or flags.get("892") != 0 or flags.get("787") != (0 if gray else 1) \
			or flags.get("788") != 0 or not Pictures.enabled(_catalog):
		return value
	var rows: Dictionary = _inherited_program._scene(ref.scene)
	var actor := _bridge_binding(rows,pc,"actor",flags)
	if actor.is_empty():
		return value
	actor["ot_portrait_effect_word"] = 1 if gray else 5
	var geometry: Dictionary = actor.geometry
	var rect: Array = geometry.native_origin + geometry.native_size
	var layer0 := {"asset":actor,"rect":rect,"canvas":[800,600],"clip_to_canvas":true,"z":20,"opacity":1.0}
	var restored: Dictionary = stage.merged({"layers":{"0":layer0},
		"ot_stage_scope":{"source":"OT","scene":ref.scene,"visit_id":runtime.visit_id}},true)
	if pc >= 6984:
		var background := _bridge_binding(rows,6896 if gray else 7356,"stage_visual",flags)
		if background.is_empty():
			return value
		var args := {"canvas":[800,600],"rect":[0,0] + background.geometry.native_size}
		if gray:
			args["ot_approx_bg_effects"] = {"processing_word":1}
		restored["background"] = {"asset":background,"args":args}
	# Missing bindings keep the original, already playable view. The regular
	# scoped preflight runs again on the selected view before any live changes.
	if not Pictures.scoped_restore_failure(_catalog,restored).is_empty():
		return value
	return value.merged({"stage":restored},true)


func _bridge_binding(rows: Dictionary, pc: int, method: String, flags: Dictionary) -> Dictionary:
	var row: Dictionary = rows.get("ot-approx:s01_14j1.sob:%d" % pc,{})
	if row.get("origin_site",{}).get("offset") != pc or not _inherited_program.enabled(row.args,flags):
		return {}
	for op: Dictionary in row.operations:
		if op.method != method:
			continue
		var result := Pictures.bind_operation(_catalog,"s01_14j1.sob",row.origin_site,op)
		if not result.ok or result.bindings.size() != 1:
			return {}
		var asset: Dictionary = result.bindings.values()[0].duplicate(true)
		if not asset.get(Pictures.MARKER,false) or asset.get("image_selection_request",{}).get("site") != pc:
			return {}
		if method == "actor":
			asset = _catalog.admit_pc_portrait(asset,asset.image_selection_request)
		return asset
	return {}


static func _bridge_coords(values: Variant, expected: Array) -> bool:
	if not values is Array or values.size() != expected.size():
		return false
	for index: int in range(expected.size()):
		var n: Variant = values[index]
		if (not n is float and not n is int) or not is_finite(n) or absf(float(n)-float(expected[index])) > 0.01:
			return false
	return true
