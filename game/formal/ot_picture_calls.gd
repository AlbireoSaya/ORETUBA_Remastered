extends RefCounted
## Texture handoff for an already-verified OT original dispatch.

const OpeningBackgrounds := preload("res://formal/ot_opening_background_decode.gd")
const SOURCE := "OT"
const OPENING_CAPTION_FILE := "ot-opening-zh-cn-r01.json"
const MARKER := "ot_unified_picture"
const DISPLAY_BACKGROUND := ["background", "named_cg_or_overlay"]
const DISPLAY_ACTOR := ["portrait_pose", "portrait_set", "sprite_effect_layer", "actor_layer"]
const RULE := ["transition_mask"]
const OPENING_ORIGINAL := {
	5632: ["OT:SYS.LPK/op_61.elg", "OT:SYS.LPK/op_01.elg", 4756],
	7440: ["OT:SYS.LPK/op_16.elg", "OT:SYS.LPK/op_14.elg", 4769],
	9096: ["OT:SYS.LPK/op_27.elg", "OT:SYS.LPK/op_23.elg", 4781],
}
const FIRST_EYECATCH_KEYS := ["ec1_bg", "ec1_chap", "ec1_name", "ec1_wing", "ec_back", "ec_bg39", "ec_line1", "ec_line2"]
const SETTLED_ENTRY_PRODUCERS := {
	"s01_05.sob": {"pc": 5096, "use_id": 7934, "key": "OT:PIC.LPK/ec27.elg", "role": "overlay_effect"},
	"s02_10.sob": {"pc": 7088, "use_id": 23456, "key": "OT:PIC.LPK/ec28.elg", "role": "overlay_effect"},
	"s04_03e.sob": {"pc": 20820, "use_id": 48351, "key": "OT:PIC.LPK/yy_09.elg", "role": "named_cg_or_overlay"},
	"s01_08d0.sob": {"pc": 31048, "use_id": 10301, "key": "OT:PIC.LPK/miy03.elg", "role": "named_cg_or_overlay"},
}


static func enabled(catalog) -> bool:
	return catalog != null and catalog.has_method("picture_library_status") and catalog.picture_library_status() != "absent"


static func bind_at(catalog, scene: String, position: Variant, descriptor: Dictionary,
		roles: Array = [], use_id: Variant = null) -> Dictionary:
	if descriptor.has("solid_color") or not enabled(catalog):
		return {"ok": true, "asset": descriptor}
	var offset := original_pc(position)
	var asset_key: Variant = descriptor.get("asset_key")
	if catalog.picture_library_status() != "active":
		return _missing("ot_picture_library_invalid", scene, offset, asset_key, use_id, roles)
	if scene.is_empty() or offset < 0 or not asset_key is String or not asset_key.begins_with("OT:") \
			or (use_id != null and not _integer(use_id)):
		return _missing("ot_picture_original_address_missing", scene, offset, asset_key, use_id, roles)
	var candidates: Array = catalog.picture_requests_at(SOURCE, scene, offset, asset_key)
	if catalog.picture_library_status() != "active":
		return _missing("ot_picture_scene_index_invalid", scene, offset, asset_key, use_id, roles)
	var accepted: Array[Dictionary] = []
	for row: Variant in candidates:
		if not row is Dictionary or row.get("source") != SOURCE or row.get("scene") != scene \
				or row.get("site") != offset or row.get("asset_key") != asset_key \
				or not _integer(row.get("use_id")) or not row.get("role") is String:
			continue
		if (use_id == null or row["use_id"] == use_id) and (roles.is_empty() or row["role"] in roles):
			accepted.append(row)
	if accepted.size() != 1:
		return _missing("ot_picture_original_site_unbound" if accepted.is_empty() else "ot_picture_original_site_ambiguous",
			scene, offset, asset_key, use_id, roles)
	var request: Dictionary = accepted[0]
	var selection: Dictionary = catalog.picture_selection(request, {"original_site_admitted": true})
	if selection.is_empty():
		return _missing("ot_picture_rendition_not_admitted", scene, offset, asset_key, request["use_id"], [request["role"]])
	if request["role"] in RULE and not _same_file_and_grid(descriptor, selection):
		return _missing("ot_picture_exact_mask_changed", scene, offset, asset_key, request["use_id"], [request["role"]])
	var bound := descriptor.duplicate(true)
	bound[MARKER] = true
	bound["image_selection_request"] = request.duplicate(true)
	return {"ok": true, "asset": bound}


static func bind_set(catalog, scene: String, site: Variant, bindings: Dictionary, mask_key := "") -> Dictionary:
	var out := {}
	for key: String in bindings:
		var desc: Dictionary = bindings[key]
		if desc.get("asset_key", key) != key:
			return _missing("ot_picture_binding_key_disagrees", scene, original_pc(site), key, null, [])
		var chosen := bind_at(catalog, scene, site, desc.merged({"asset_key": key}, true), RULE if mask_key == key and not mask_key.is_empty() else [])
		if not chosen["ok"]:
			return chosen
		out[key] = chosen["asset"]
	return {"ok": true, "bindings": out}


static func bind_operation(catalog, scene: String, site: Variant, op: Dictionary) -> Dictionary:
	var bindings: Dictionary = op.get("bindings", {})
	if not enabled(catalog):
		return {"ok": true, "bindings": bindings}
	var arguments: Dictionary = op.get("args", {})
	if op.get("method") == "actor" and not bindings.is_empty():
		var token: String = arguments.get("key", "")
		if bindings.size() != 1 or not bindings.has(token) or not token.is_valid_ascii_identifier():
			return _missing("ot_picture_stock_actor_operand_unbound", scene, original_pc(site), token, null, DISPLAY_ACTOR)
		var actor: Dictionary = bindings[token]
		var canonical := "OT:CHR.LPK/" + token.to_lower() + ".elg"
		if actor.get("asset_key", canonical) != canonical:
			return _missing("ot_picture_stock_actor_key_disagrees", scene, original_pc(site), canonical, null, DISPLAY_ACTOR)
		var binding := bind_at(catalog, scene, site, actor.merged({"asset_key": canonical}, true), DISPLAY_ACTOR)
		return {"ok": true, "bindings": {token: binding["asset"]}} if binding["ok"] else binding
	return bind_set(catalog, scene, site, bindings, arguments.get("spec", {}).get("mask_key", ""))


static func texture(catalog, asset: Dictionary) -> Texture2D:
	if asset.get(MARKER) == true:
		var request: Dictionary = asset.get("image_selection_request", {})
		if request.get("source") != SOURCE or request.get("asset_key") != asset.get("asset_key"):
			return null
		var selected: Dictionary = catalog.picture_selection(request, {"original_site_admitted": true})
		return catalog.picture_selection_texture(selected) if not selected.is_empty() else null
	return catalog.texture(asset)


static func service_texture(catalog, scene: String, pc: Variant, asset_key: String, uri: String,
		roles: Array, use_id: Variant = null, geometry: Dictionary = {}) -> Texture2D:
	var old := {"asset_key": asset_key, "files": {"main": uri}, "operation": "file", "geometry": geometry}
	var binding := bind_at(catalog, scene, pc, old, roles, use_id)
	if not binding["ok"]:
		push_warning(str(binding))
		return null
	return texture(catalog, binding["asset"])


static func opening_plan(catalog, plan: Dictionary, parallel_backgrounds := false, use_localized := false) -> Dictionary:
	if not enabled(catalog):
		return {"ok": true, "plan": plan}
	var program := plan.duplicate(true)
	var steps: Array = program["steps"]
	var captions: Array = []
	if use_localized:
		var localized := _opening_captions(catalog, steps, plan["source_sha256"])
		if not localized.ok:
			return localized
		captions = localized.rows
	var first_pending := 0
	if parallel_backgrounds and not steps.is_empty():
		# The first text owns the cold scene lookup and any error opening it.
		var first_text := _opening_text(catalog, program, 0, 1, captions)
		if not first_text.ok:
			return first_text
		first_pending = 1
	var batch := _start_opening_backgrounds(catalog, program) if first_pending == 1 else {}
	var text_result := _opening_text(catalog, program, first_pending, steps.size(), captions)
	var backgrounds := OpeningBackgrounds.finish(batch, text_result.get("ok") == true)
	if not text_result.get("ok"):
		return text_result
	for group: Dictionary in program["group_stages"]:
		var first: Dictionary = program["steps"][int(group["before"])]
		if first.has("background") and not group.get("same_background", false):
			var path: String = first["background"]
			var key: String = program["media"].get(path, {}).get("asset_key", "")
			var bg := _service_asset(catalog, "op.sob", group.get("pc"), key, path,
				["background"], null, {"native_size": first["background_size"]}, backgrounds.get(int(group["before"])))
			if not bg["ok"]:
				return bg
			first["background_picture"] = bg["asset"]
		if group.has("mask_pc"):
			var path: String = first.get("transition_mask", "")
			var key: String = program["media"].get(path, {}).get("asset_key", "")
			var mask := _service_asset(catalog, "op.sob", group["mask_pc"], key, path,
				RULE, null, {"native_size": [800, 600], "raster_size": [800, 600]})
			if not mask["ok"]:
				return mask
			first["transition_mask_picture"] = mask["asset"]
	return {"ok": true, "plan": program}


static func _opening_captions(catalog, steps: Array, source_sha: String) -> Dictionary:
	var path: String = catalog.root.path_join(OPENING_CAPTION_FILE)
	if not FileAccess.file_exists(path):
		return {"ok": true, "rows": []}
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not data is Dictionary or data.get("schema") != "wingless-ot-opening-captions/1" \
			or data.get("source_sha256") != source_sha or not data.get("rows") is Array \
			or data.rows.size() != steps.size():
		return {"ok": false, "status": "ot_opening_captions_invalid"}
	for index: int in range(steps.size()):
		var row: Variant = data.rows[index]
		if not row is Dictionary or row.get("source_pc") != steps[index].get("source_pc") \
				or not row.get("native_rect") is Array or row.native_rect.size() != 4 \
				or not row.get("sha256") is String or row.sha256.length() != 64 \
				or not _integer(row.get("bytes")):
			return {"ok": false, "status": "ot_opening_caption_row_invalid", "index": index}
		if not row.native_rect.all(_integer):
			return {"ok": false, "status": "ot_opening_caption_rect_invalid", "index": index}
		var box: Array = row.native_rect
		var rect := Rect2(box[0], box[1], box[2], box[3])
		if not rect.has_area() or not Rect2(0, 0, 800, 600).encloses(rect) \
				or not _same_raster(row.get("raster_size"), [2 * int(box[2]), 2 * int(box[3])]):
			return {"ok": false, "status": "ot_opening_caption_rect_invalid", "index": index}
	return {"ok": true, "rows": data.rows}


static func _opening_text(catalog, program: Dictionary, first: int, end: int, captions: Array) -> Dictionary:
	for index: int in range(first, end):
		var item: Dictionary = program["steps"][index]
		var site := original_pc(item.get("source_pc"))
		var key: String = program["media"].get(item.get("image"), {}).get("asset_key", "")
		var use_id: Variant = null
		if OPENING_ORIGINAL.has(site):
			var correction: Array = OPENING_ORIGINAL[site]
			var original_call: Array = item.get("source_calls", [])
			if key != correction[0] or not _opening_source_operand(original_call, site, correction[1], correction[2]):
				return _missing("ot_opening_picture_correction_unproved", "op.sob", site, key, null, ["opening_script_layer"])
			key = correction[1]
			use_id = correction[2]
		var rect: Array = item["rect"]
		var geometry := {"native_size": [rect[2], rect[3]]}
		if not captions.is_empty():
			var source_binding := _service_binding(catalog, "op.sob", site, key, item["image"],
				["opening_script_layer"], use_id, geometry)
			if not source_binding.ok:
				return source_binding
			var caption: Dictionary = captions[index]
			var sha: String = caption.sha256
			var uri := "res://media/%s/%s.png" % [sha.left(2), sha]
			var localized: Texture2D = catalog.verified_picture_texture(uri, sha, caption.bytes, caption.raster_size)
			if localized == null:
				return {"ok": false, "status": "ot_opening_caption_texture_unavailable", "source_pc": site}
			item["localized_caption_texture"] = localized
			item["localized_caption_rect"] = caption.native_rect
			continue
		var text_binding := _service_asset(catalog, "op.sob", site, key, item["image"],
			["opening_script_layer"], use_id, geometry)
		if not text_binding["ok"]:
			return text_binding
		if OPENING_ORIGINAL.has(site):
			var logical := Vector2i(int(rect[2]), int(rect[3]))
			var physical := Vector2i(text_binding["texture"].get_size())
			if logical.x <= 0 or logical.y <= 0 or physical.x < logical.x or physical.y < logical.y 					or physical.x * logical.y != physical.y * logical.x:
				return _missing("ot_opening_picture_correction_geometry", "op.sob", site, key, use_id, ["opening_script_layer"])
		item["image_picture"] = text_binding["asset"]
	return {"ok": true}


static func _start_opening_backgrounds(catalog, program: Dictionary) -> Dictionary:
	var store: Variant = catalog.get("_pictures")
	if not store is Object or not store.has_method("start_opening_backgrounds"):
		return {}
	# A speculative lookup must leave unexpected data and failure ordering to
	# the regular opening loop.
	var groups: Variant = program.get("group_stages")
	var steps: Variant = program.get("steps")
	var media: Variant = program.get("media")
	if not groups is Array or not steps is Array or not media is Dictionary:
		return {}
	for item: Variant in steps:
		if not item is Dictionary or not item.get("image") is String or not item.get("rect") is Array \
				or item["rect"].size() != 4:
			return {}
		var entry: Variant = media.get(item["image"], {})
		if not entry is Dictionary or not entry.get("asset_key", "") is String:
			return {}
		if OPENING_ORIGINAL.has(original_pc(item.get("source_pc"))):
			if not item.get("source_calls", []) is Array or not _integer(item["rect"][2]) or not _integer(item["rect"][3]):
				return {}
	var selections := {}
	for group: Variant in groups:
		if not group is Dictionary or not _integer(group.get("before")):
			return {}
		var index := int(group["before"])
		if index >= steps.size() or not steps[index] is Dictionary:
			return {}
		var first: Dictionary = steps[index]
		var same_background: Variant = group.get("same_background", false)
		if not same_background is bool:
			return {}
		if group.has("mask_pc") and (original_pc(group["mask_pc"]) < 0
				or not first.get("transition_mask") is String):
			return {}
		if not first.has("background") or same_background:
			continue
		var path: Variant = first["background"]
		var size: Variant = first.get("background_size")
		if (not path is String or path.is_empty() or not size is Array or size.size() != 2
				or not _integer(size[0]) or not _integer(size[1]) or size[0] == 0 or size[1] == 0
				or original_pc(group.get("pc")) < 0 or selections.has(index)):
			return {}
		var entry: Variant = media.get(path)
		if not entry is Dictionary or not entry.get("asset_key") is String:
			return {}
		var binding := _service_binding(catalog, "op.sob", group["pc"], entry["asset_key"], path,
			["background"], null, {"native_size": size})
		if not binding["ok"]:
			return {}
		var request: Variant = binding["asset"].get("image_selection_request")
		if not request is Dictionary:
			return {}
		var selection: Dictionary = catalog.picture_selection(request, {"original_site_admitted": true})
		if selection.is_empty():
			return {}
		selections[index] = selection
	return store.start_opening_backgrounds(selections)


static func legacy_opening_plan(catalog, legacy: Dictionary, source: Dictionary) -> Dictionary:
	if not enabled(catalog):
		return {"ok": true, "plan": legacy}
	var rejected := {"ok": false, "status": "ot_legacy_opening_picture_source_mismatch"}
	if legacy.get("source") != "OT" or legacy.get("scene") != "op.sob" \
			or legacy.get("source_script_sha256") != source.get("source_sha256") \
			or source.get("schema") != "wingless-ot-opening-source-candidate/1" or source.get("scene") != "op.sob" \
			or not legacy.get("steps") is Array or legacy.steps.size() != source.get("steps", []).size():
		return rejected
	var exact := opening_plan(catalog, source)
	if not exact.ok:
		return exact
	var plan := legacy.duplicate(true)
	var backgrounds := {}
	for group: Dictionary in exact.plan.group_stages:
		if group.has("pc"):
			backgrounds[int(group.before)] = group.pc
	for i: int in range(plan.steps.size()):
		var cue: Dictionary = plan.steps[i]
		var bound: Dictionary = exact.plan.steps[i]
		var image: Dictionary = bound.get("image_picture", {})
		var rect: Variant = cue.get("rect")
		if cue.get("site") != bound.get("source_pc") or cue.get("image") != bound.get("image") \
				or cue.get("image_asset_key") != image.get("asset_key") or not rect is Array or rect.size() != 4 \
				or rect.slice(2, 4) != image.get("geometry", {}).get("native_size"):
			return rejected
		cue["image_picture"] = image
		if cue.has("background"):
			if backgrounds.get(i) != cue.get("background_site") or not bound.has("background_picture"):
				return rejected
			cue["background_picture"] = bound.background_picture
		if cue.has("transition_mask"):
			if cue.transition_mask != bound.get("transition_mask") or not bound.has("transition_mask_picture"):
				return rejected
			cue["transition_mask_picture"] = bound.transition_mask_picture
	return {"ok": true, "plan": plan}


static func _opening_source_operand(calls: Array, site: int, asset_key: String, use_id: int) -> bool:
	for call: Dictionary in calls:
		var source_uses: Array = call.get("use_ids", [])
		if call.get("pc") != site or not source_uses.any(func(value: Variant): return _integer(value) and int(value) == use_id):
			continue
		for operand: Variant in call.get("stack_top_first", []):
			if operand is Dictionary:
				var literal := String(operand.get("literal", "")).replace("\\", "/").to_lower()
				if literal.begins_with("sys/") and asset_key == "OT:SYS.LPK/" + literal.trim_prefix("sys/"):
					return true
	return false


static func simple_credits_plan(catalog, program: Dictionary) -> Dictionary:
	if not enabled(catalog):
		return {"ok": true, "plan": program}
	var next := program.duplicate(true)
	var scene: String = next.get("scene", "")
	var source_pins := {}
	var cards: Array = next.get("source_pins", {}).get("cards", next.get("original_program", {}).get("credits_card", []))
	for card: Dictionary in cards:
		source_pins[int(card["pc"])] = card
	for cue: Dictionary in next.get("steps", []):
		if not cue.has("background"):
			continue
		var site := original_pc(cue.get("source_load_pc", cue.get("site")))
		var pin: Dictionary = source_pins.get(site, {})
		var original_uri: String = pin.get("path", pin.get("file", ""))
		var key: String = pin.get("key", pin.get("asset_key", ""))
		if pin.is_empty() or original_uri != cue["background"]:
			return _missing("ot_credits_source_load_unproved", scene, site, pin.get("key"), pin.get("use_id"), ["credits_card"])
		var native: Variant = cue.get("background_size", pin.get("size"))
		var got := _service_asset(catalog, scene, site, key, original_uri, ["credits_card"],
			pin.get("use_id"), {"native_size": native})
		if not got["ok"]:
			return got
		if not cue.has("background_size") and native is Array:
			cue["background_size"] = native
		cue["background_picture"] = got["asset"]
	return {"ok": true, "plan": next}


static func _service_binding(catalog, scene: String, site: Variant, key: String, old_uri: String,
		roles: Array, use_id: Variant, geometry: Dictionary) -> Dictionary:
	var old := {"asset_key": key, "files": {"main": old_uri}, "operation": "file", "geometry": geometry}
	return bind_at(catalog, scene, site, old, roles, use_id)


static func _service_asset(catalog, scene: String, site: Variant, key: String, old_uri: String,
		roles: Array, use_id: Variant, geometry: Dictionary, prepared: Variant = null) -> Dictionary:
	var binding := _service_binding(catalog, scene, site, key, old_uri, roles, use_id, geometry)
	if not binding["ok"]:
		return binding
	var image: Texture2D
	if prepared == null:
		image = texture(catalog, binding["asset"])
	else:
		var request: Dictionary = binding["asset"]["image_selection_request"]
		var selected: Dictionary = catalog.picture_selection(request, {"original_site_admitted": true})
		image = catalog.get("_pictures").opening_background_texture(selected, prepared)
	if image == null:
		return _missing("ot_picture_rendition_unavailable", scene, original_pc(site), key, use_id, roles)
	return {"ok": true, "asset": binding["asset"], "texture": image}


static func eyecatch_layer(catalog, descriptor: Dictionary, use_id: int) -> Dictionary:
	if not enabled(catalog):
		return {"ok": true, "asset": descriptor}
	var offset := use_id - 5038
	if offset < 0 or offset >= FIRST_EYECATCH_KEYS.size():
		return _missing("ot_eyecatch_original_layer_unbound", "s01_02a.sob", 964, "", use_id, ["eyecatch_layer"])
	var key := "OT:SYS.LPK/" + String(FIRST_EYECATCH_KEYS[offset]) + ".elg"
	return bind_at(catalog, "s01_02a.sob", 964, descriptor.merged({"asset_key": key}, true), ["eyecatch_layer"], use_id)


static func settled_entry_edge(catalog, edge: Dictionary) -> Dictionary:
	if not enabled(catalog) or edge.get("mode") != "settled_state_repair":
		return {"ok": true, "edge": edge}
	var scene: String = edge["previous"]["scene"]
	var pin: Dictionary = SETTLED_ENTRY_PRODUCERS.get(scene, {})
	var selected := edge.duplicate(true)
	for page: String in ["front", "spare"]:
		var frame: Dictionary = selected[page]
		if not frame.get("layers", {}).is_empty():
			return _missing("ot_entry_unproved_layer_producer", scene, -1, "", null, [])
		var descriptor: Dictionary = frame["background"]["asset"]
		if descriptor.has("solid_color"):
			continue
		if pin.is_empty() or descriptor.get("asset_key") != pin["key"]:
			return _missing("ot_entry_unproved_background_producer", scene, -1, descriptor.get("asset_key"), null, [])
		var chosen := bind_at(catalog, scene, pin["pc"], descriptor, [pin["role"]], pin["use_id"])
		if not chosen["ok"]:
			return chosen
		frame["background"]["asset"] = chosen["asset"]
	return {"ok": true, "edge": selected}


static func chapter_asset(catalog, descriptor: Dictionary, key: String, context: Dictionary, roles: Array = []) -> Dictionary:
	if not enabled(catalog):
		return descriptor
	var scene: String = context.get("scene", "")
	var site := original_pc(context.get("site"))
	if scene.is_empty() or site < 0 or descriptor.is_empty():
		return {}
	var resolved := key
	if key.ends_with("@" + str(site)):
		resolved = key.get_slice("@", 0)
	if resolved == "OT:PIC.LPK/ef05a.elg" and scene == "s01_01a.sob" and site in [724, 772]:
		site = 628 # The source keeps the previously prepared group-1 image.
	var chosen := bind_at(catalog, scene, site, descriptor.merged({"asset_key": resolved}, true), roles)
	if not chosen["ok"]:
		push_warning(str(chosen))
		return {}
	return chosen["asset"]


static func restore_legacy(catalog, asset: Dictionary, roles: Array) -> Dictionary:
	if not enabled(catalog) or asset.has(MARKER) or asset.has("solid_color") \
			or not String(asset.get("asset_key", "")).begins_with("OT:"):
		return asset
	var proven: Array[Dictionary] = []
	for role: String in roles:
		var candidate: Dictionary = catalog.restore_picture_asset(asset, role, SOURCE)
		if candidate.get("image_restore_role") == role:
			proven.append(candidate)
	return proven[0] if proven.size() == 1 else asset


static func original_pc(value: Variant) -> int:
	if value is Dictionary:
		if value.get("coordinate") != "SOB_CODE":
			return -1
		value = value.get("offset")
	return int(value) if _integer(value) else -1


static func _integer(value: Variant) -> bool:
	return (value is int or (value is float and is_finite(value) and floor(value) == value)) and value >= 0 and value <= 2147483647


static func _same_file_and_grid(asset: Dictionary, selection: Dictionary) -> bool:
	var rendition: Dictionary = selection.get("rendition", {})
	var parts: Array = rendition.get("parts", [])
	var old: String = asset.get("files", {}).get("main", "")
	var raster: Variant = asset.get("geometry", {}).get("raster_size")
	return rendition.get("operation") == "file" and parts.size() == 1 and parts[0].get("role") == "main" \
		and not old.is_empty() and parts[0].get("sha256") == old.get_file().get_basename() \
		and (raster == null or _same_raster(raster, parts[0].get("raster_size")))


static func _same_raster(a: Variant, b: Variant) -> bool:
	return a is Array and b is Array and a.size() == 2 and b.size() == 2 and a[0] == b[0] and a[1] == b[1]


static func _missing(status: String, scene: String, site: int, key: Variant, use_id: Variant, roles: Array) -> Dictionary:
	return {"ok": false, "status": status, "source": SOURCE, "scene": scene, "site": site,
		"asset_key": key, "use_id": use_id, "roles": roles}



static func is_picture_failure(result: Dictionary) -> bool:
	return result.get("ok") == false and result.get("picture") is Dictionary and not result["picture"].is_empty()


static func load_failure(reason: String, identity: Dictionary) -> Dictionary:
	return {"ok": false, "status": "ot_original_picture_blocked", "reason": reason, "picture": identity}


static func scoped_restore_failure(catalog, stage: Dictionary) -> Dictionary:
	var scope: Dictionary = stage.get("ot_stage_scope", {})
	if scope.get("source") != SOURCE:
		return {}
	if catalog == null or catalog.picture_library_status() == "invalid":
		return load_failure("ot_picture_restore_catalog_invalid", scope)
	var visible: Array = []
	for key: String in ["background", "pending_background", "previous_background", "layers", "eye_asset", "chapter01"]:
		_collect_saved_picture_parts(stage.get(key), visible)
	var approx: Dictionary = stage.get("ot_approx_stage", {})
	for key: String in ["extra_layers", "transition", "effects"]:
		_collect_saved_picture_parts(approx.get(key), visible)
	var assets: Dictionary = approx.get("assets", {})
	for page: Dictionary in approx.get("model", {}).get("physical", []):
		for slot: Dictionary in page.get("slots", []):
			if slot.get("occupied") != true:
				continue
			var asset: Dictionary = assets.get(slot.get("asset_key"), {})
			if asset.is_empty():
				return load_failure("ot_picture_restore_live_actor_unbound", scope.merged({"asset_key": slot.get("asset_key")}))
			_collect_saved_picture_parts(asset, visible)
	for asset: Dictionary in visible:
		if catalog.texture(asset) == null:
			return load_failure("ot_picture_restore_saved_texture_unavailable", asset.get("image_selection_request",
				scope.merged({"asset_key": asset.get("asset_key"), "files": asset.get("files", {})})))
	return {}


static func _collect_saved_picture_parts(value: Variant, visible: Array) -> void:
	if value is Array:
		for part: Variant in value:
			_collect_saved_picture_parts(part, visible)
	elif value is Dictionary:
		if value.has("solid_color"):
			return
		if value.get("files") is Dictionary and not value["files"].is_empty():
			if not visible.has(value):
				visible.append(value)
			return
		for part: Variant in value.values():
			_collect_saved_picture_parts(part, visible)
