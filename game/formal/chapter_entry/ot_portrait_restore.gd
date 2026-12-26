extends RefCounted
## Repair freshly decoded chapter bookmarks and reconcile their native portraits
## with the OT slot model when the renderer takes over the visible stage.

const ENTRIES := preload("res://formal/chapter_entry/ot_portrait_entries.gd").ENTRIES
const CAPTURE_EPSILON := 0.0002


static func prepare(id: String, row: Dictionary, bookmark: Dictionary) -> bool:
	if not id.begins_with("OT:"):
		return true
	var plan: Dictionary = ENTRIES.get(id.trim_prefix("OT:"), {})
	if plan.is_empty():
		return true
	# The bank pins the entire file. Also bind each correction to its own
	# compressed row so a future bank update cannot silently reuse stale slots.
	if preload("res://fast/integrity.gd").digest(row.data) != plan.sha:
		push_error("Unexpected OT chapter portrait bookmark: " + id)
		return false
	var stage: Dictionary = bookmark.presentation.stage
	var pending: Dictionary = stage.chapter01.pending
	_prepare_page(stage, stage.chapter01, plan.pages[0])
	_prepare_page(pending, pending, plan.pages[1])
	return true


static func _prepare_page(page: Dictionary, layout_owner: Dictionary, recipe: Dictionary) -> void:
	for slot: String in recipe.actors:
		var actor: Dictionary = recipe.actors[slot]
		if actor.has("create"):
			# Only s03_03j2 lacks the native actor. Its predecessor and
			# conditional redraw specify NAR01, before the change to NAR01G.
			page.layers[slot] = {
				"asset": actor.create.duplicate(true), "canvas": [800, 600],
				"rect": actor.rect.duplicate(), "clip_to_canvas": true, "opacity": 1.0, "z": 20,
			}
		var layer: Dictionary = page.layers[slot]
		if not layer.asset.has("image_selection_request"):
			layer.asset["asset_key"] = actor.request.asset_key
			layer.asset["ot_unified_picture"] = true
			layer.asset["image_selection_request"] = actor.request.duplicate()
		if layout_owner.layouts.get(slot) != [actor.x, 0]:
			layout_owner.layouts[slot] = [actor.x, 0]
			layer["rect"] = actor.rect.duplicate()
	# Decimal keys are independent legacy images. The OT slot model never
	# removes them on a pose change or exit. Only erase the verified keys.
	for key: String in recipe.legacy:
		page.layers.erase(key)


static func _near(values: Variant, target: Array) -> bool:
	if not values is Array or values.size() != target.size():
		return false
	for i: int in target.size():
		var n: Variant = values[i]
		if not (n is float or n is int) or not is_finite(float(n)) or absf(float(n) - target[i]) > CAPTURE_EPSILON:
			return false
	return true


static func _matches(layer: Dictionary, actor: Dictionary, layout: Variant) -> bool:
	var asset: Dictionary = layer.get("asset", {})
	var geometry: Dictionary = asset.get("geometry", {})
	var rect: Array = actor.rect
	return (asset.get("image_selection_request") == actor.request
		and asset.get("asset_key") == actor.request.asset_key and asset.get("ot_unified_picture") == true
		and not layer.has("motion") and not layer.has("source_position")
		and _near(layout, [actor.x, 0]) and _near(layer.get("canvas"), [800, 600])
		and _near(layer.get("rect"), rect)
		and _near(geometry.get("native_origin"), [rect[0] + 400 - actor.x, rect[1]])
		and _near(geometry.get("native_size"), [rect[2], rect[3]]))


static func _visible_actors(location: Dictionary) -> Dictionary:
	var plan: Dictionary = ENTRIES.get(location.get("scene"), {})
	return plan.pages[0].actors if location.get("source") == "OT" and not plan.is_empty() else {}


static func align_capture(location: Dictionary, frame: Dictionary) -> void:
	# snapshot() projects through float32. A width of 381.0000305 instead
	# of 381 leaves the portrait outside its slot on the next pose change.
	var actors := _visible_actors(location)
	for key: String in actors:
		var layer: Dictionary = frame.get("layers", {}).get(key, {})
		if _matches(layer, actors[key], frame.get("layouts", {}).get(key)):
			layer["rect"] = actors[key].rect.duplicate()


static func restore_depth(location: Dictionary, frame: Dictionary, model) -> void:
	# Called only when both pages derive from the same visible capture.
	# Ranks form a permutation including hidden slots. Swap to preserve it.
	var actors := _visible_actors(location)
	if actors.size() < 2:
		return
	var wanted := {}
	for key: String in actors:
		var layer: Dictionary = frame.get("layers", {}).get(key, {})
		if not _matches(layer, actors[key], frame.get("layouts", {}).get(key)):
			return
		var rank := 20 - int(layer.get("z", -1))
		if rank < 0 or rank >= model.SLOT_COUNT or wanted.values().has(rank):
			return
		wanted[int(key)] = rank
	for group: Dictionary in model.physical:
		for index: int in wanted:
			if not group.slots[index].occupied:
				return
	for group: Dictionary in model.physical:
		for index: int in wanted:
			for peer: Dictionary in group.slots:
				if peer.rank == wanted[index]:
					peer.rank = group.slots[index].rank
					group.slots[index].rank = wanted[index]
					break
