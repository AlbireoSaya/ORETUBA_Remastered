extends "audit_story_background.gd"
## Run as for audit_story_background.gd. Its directory, profile and
## background checks also run. Counts refer to restored owner slots, not
## dialogue lines, characters, or the number of visible pixels in a frame.
const Bitmap := preload("res://formal/miy_native_policy.gd")
const SLOT_COUNTS := {
	"OT": [144, 66], "OTR": [10, 0], "OTV": [0, 0], "OTA": [67, 45],
	"NP": [9, 0], "Prelude": [22, 16],
}


func _checked(id: String, counts: Dictionary) -> void:
	var src := id.get_slice(":", 0)
	_count(counts, "layer_checks")
	if counts.bank != EXPECTED[src][1]:
		return
	var total := [counts.get("front_slots", 0), counts.get("spare_slots", 0)]
	if total != SLOT_COUNTS[src] or counts.layer_checks != counts.bank:
		_error(src, "layer coverage " + str(total))
	if src == "OTA" and counts.get("inherited_slots") != 56:
		_error(src, "OTA inherited slots")
	if src == "OTV" and counts.get("cleared_slots") != 11:
		_error(src, "OTV cleared slots")


func _layer(id: String, counts: Dictionary, page: String, slot: String, texture: Texture2D,
		rect: Rect2, alpha: float, seen: Dictionary) -> void:
	_count(counts, page + "_slots")
	if texture == null or texture.get_width() < 1 or texture.get_height() < 1:
		_error(id, "missing %s slot %s" % [page, slot])
		return
	if not rect.is_finite() or not rect.has_area() or not (alpha > 0.0 and alpha <= 1.0):
		_error(id, "geometry %s slot %s" % [page, slot])
	var canvas: Vector2 = host._stage.size
	if id.begins_with("Prelude:") or (id.begins_with("OTA:") and id != "OTA:50_1"):
		canvas = Vector2(800, 600)
	elif id.begins_with("NP:"):
		canvas = Vector2(1280, 720)
	# Both exits finish at the right boundary. The rows still belong
	# to the saved page and can be repositioned by the next command.
	var exited := (slot == "3" and id in ["OT:s02_06c1.sob", "OT:s02_06c2.sob", "OT:s02_06d.sob"]) \
			or (id == "OTA:12_2e" and page == "front" and slot == "0")
	if exited:
		_count(counts, "offstage_slots")
		if not is_equal_approx(rect.position.x, canvas.x):
			_error(id, "exit position " + slot)
	elif not rect.intersects(Rect2(Vector2.ZERO, canvas)):
		_error(id, "offstage %s slot %s" % [page, slot])
	if seen.has(rect):
		_error(id, "coincident %s slots %s/%s" % [page, seen[rect], slot])
	seen[rect] = slot


func _prelude(id: String, checkpoint: Dictionary, counts: Dictionary) -> void:
	super(id, checkpoint, counts)
	var ctx := {"epoch": "audit", "visit_id": id, "operation_id": "audit/layers"}
	var pages := PreludeMark.prepare_stage(checkpoint.stage, prelude, ctx)
	for index: int in pages.size():
		var side := "front" if index == checkpoint.stage.front else "spare"
		var seen := {}
		for slot: int in pages[index].actors:
			var item: Dictionary = pages[index].actors[slot]
			var old: Dictionary = checkpoint.stage.pages[index].actors[str(slot)]
			if PreludeMark._capture_layer(item) != old:
				_error(id, "changed Prelude layer " + str(slot))
			_layer(id, counts, side, str(slot), item.texture, Rect2(item.position, item.size), item.alpha / 255.0, seen)
	_checked(id, counts)


func _restore(id: String, mark: Dictionary, counts: Dictionary) -> void:
	var before := failed
	super(id, mark, counts)
	if failed != before:
		return
	var state: Dictionary = mark.presentation
	var ref: Dictionary = mark.runtime.reference.merged({"epoch": mark.runtime.epoch, "visit_id": mark.runtime.visit_id})
	if not state.get("ota_visual", {}).is_empty():
		_ota(id, counts, state.ota_visual, ref)
	elif state.has("np_r10_visual"):
		_np(id, counts, state.np_r10_visual)
	elif state.has("otv_source_stage"):
		# These source heads follow a SpriteDelete fade. Check the actual
		# owner after the saved-stage adapter has validated the old actors.
		var saved: Dictionary = state.otv_source_stage
		var done := {}
		for receipt: Dictionary in otv._scene_receipts:
			done[receipt.id] = true
		if not saved.actors.is_empty() and SavedOTV._last_actor_clearance(otv, saved.scene, done).is_empty():
			_error(id, "OTV clearance")
		counts["cleared_slots"] = counts.get("cleared_slots", 0) + saved.actors.size()
		if not otv.actors._actors.is_empty() or not otv.actors._staged.is_empty():
			_error(id, "OTV stale layer")
	else:
		if host.otr_aya06_bookmark(ref):
			# restore_line also resumes an audio owner. Install only its
			# checkpoint frame here, exactly as the visual part of that call.
			var aya = host._otr_aya06_owner()
			if aya == null or not aya._configure(host):
				_error(id, "Aya checkpoint")
				return
			var line: Dictionary = aya._program.line_checkpoint(ref)
			aya._new_owner(ref, host)
			if not line.is_empty() and not aya._install(int(line.frame), host):
				_error(id, "Aya frame")
				return
		_common(id, counts)
	_checked(id, counts)


func _common(id: String, counts: Dictionary) -> void:
	var stage = host._stage
	var seen := {}
	var last_depth := -2147483648
	var live := 0
	for node: TextureRect in stage._layers.get_children():
		if node.is_queued_for_deletion() and not node.visible:
			continue
		live += 1
		var key: Variant = stage._sprite_nodes.find_key(node)
		if key == null:
			_error(id, "orphan sprite")
			continue
		var row: Dictionary = stage._sprite_data[key]
		var rect: Rect2 = stage._decode_rect(row.rect)
		rect.position = row.get("source_position", rect.position)
		var expected: Rect2 = stage._scaled_rect(rect, stage._canvas(row))
		if not node.get_rect().is_equal_approx(expected) or row.z < last_depth:
			_error(id, "position or draw order " + str(key))
		last_depth = row.z
		_layer(id, counts, "front", key, node.texture, node.get_rect(), node.modulate.a, seen)
	if stage._sprite_nodes.size() != stage._sprite_data.size() or stage._sprite_nodes.size() != live:
		_error(id, "sprite count")
	if stage._chapter01 == null:
		return
	seen.clear()
	var spare: Dictionary = stage._chapter01._pending.get("layers", {})
	if id in ["OT:s03_21b.sob", "OT:s01_14j1.sob"]:
		# The next expression replaces slot 0. A retained decimal slot would
		# instead be copied as an unrelated sprite during page adoption.
		var pair := ["nar04e", "nar04h"] if id == "OT:s03_21b.sob" else ["kur01a", "kur01h"]
		if stage._sprite_data.keys() != ["0"] or spare.keys() != ["0"] \
				or stage._sprite_data["0"].asset.get("asset_key") != "OT:CHR.LPK/%s.elg" % pair[0] \
				or spare["0"].asset.get("asset_key") != "OT:CHR.LPK/%s.elg" % pair[1]:
			_error(id, "unexpected OT page pair")
	for key: String in spare:
		var layer: Dictionary = spare[key]
		var texture: Texture2D = host._catalog.texture(layer.asset)
		var rect: Rect2 = stage._scaled_rect(stage._decode_rect(layer.rect), stage._canvas(layer))
		_layer(id, counts, "spare", key, texture, rect, layer.get("opacity", 1.0), seen)


func _np(id: String, counts: Dictionary, state: Dictionary) -> void:
	var owner = host._np_r10
	if not owner.restore(state) or owner._actor_nodes.size() != state.actors.size():
		_error(id, "NP layer count")
		return
	var seen := {}
	for key: String in owner._actor_nodes:
		var node: TextureRect = owner._actor_nodes[key]
		var actor: Dictionary = state.actors[key]
		var geometry: Dictionary = actor.row.geometry
		var pos: Vector2 = owner._point(actor.point) + owner._point(geometry.get("native_origin"))
		var size: Vector2 = owner._point(geometry.get("native_size"), node.texture.get_size())
		if not node.get_rect().is_equal_approx(Rect2(pos, size)) or node.z_index != actor.get("z", 0):
			_error(id, "NP placement " + key)
		_layer(id, counts, "front", key, node.texture, node.get_rect(), node.modulate.a, seen)
	owner.reset()


func _ota(id: String, counts: Dictionary, state: Dictionary, ref: Dictionary) -> void:
	var owner = host._ota_stage()
	owner.restore(state, host._catalog, ref)
	for index: int in 2:
		var side := "front" if index == owner._front else "spare"
		var saved: Dictionary = state.pages[index].rows
		var rows: Dictionary = owner._pages[index].rows
		var nodes: Dictionary = owner._actor_nodes[index]
		var expected: Dictionary = owner.Foreground.draw_rows(saved)
		if nodes.size() != expected.size() or not nodes.has_all(expected.keys()) or owner._front != state.front:
			_error(id, "OTA page or slot changed")
			continue
		var seen := {}
		var last_rank := 2147483647
		for node: TextureRect in owner._cast[index].get_children():
			var key: Variant = nodes.find_key(node)
			if key == null:
				_error(id, "OTA orphan layer")
				continue
			var row: Dictionary = rows[key]
			var rect: Rect2 = host._stage._decode_rect(saved[key].rect)
			if (row.rank > last_rank or not node.get_rect().is_equal_approx(rect)
					or row.asset_key != saved[key].asset_key or row.get("bitmap_identity") != saved[key].get("bitmap_identity")):
				_error(id, "OTA identity, placement or draw order " + side + "/" + key)
			last_rank = row.rank
			_layer(id, counts, side, key, node.texture, node.get_rect(), node.modulate.a, seen)
			_ota_origin(id, counts, ref, saved[key], row)
	var snap: Dictionary = owner.snapshot()
	owner.restore(snap, host._catalog, ref)
	if owner._front != snap.front or owner._pages[0].rows != snap.pages[0].rows or owner._pages[1].rows != snap.pages[1].rows:
		_error(id, "OTA second restore")
	if id == "OTA:11_3d1":
		_ota_rejections(id, owner, state, ref)
	owner.clear()


func _ota_rejections(id: String, owner, state: Dictionary, ref: Dictionary) -> void:
	for change: String in ["serial", "site", "scene", "pose", "origin", "binding", "request"]:
		var sample := state.duplicate(true)
		var where := ref.duplicate()
		var row: Dictionary = sample.pages[sample.front].rows["0"]
		match change:
			"serial": row.erase("bitmap_identity")
			"site": row.bitmap_identity = sample.pages[sample.front].rows["1"].bitmap_identity
			"scene": where.scene = "12_4c1"
			"pose": row.name = sample.pages[1 - sample.front].rows["0"].name
			"origin": row.origin[0] += 1
			"binding": row.asset.runtime_binding = {"invalid": true}
			"request": row.asset.image_selection_request = {}
		owner.restore(sample, host._catalog, where)
		if owner._pages[sample.front].rows["0"].asset != row.asset:
			_error(id, "accepted invalid inherited " + change)


func _ota_origin(id: String, counts: Dictionary, ref: Dictionary, old: Dictionary, row: Dictionary) -> void:
	var origin := Bitmap.ota_bitmap_origin(old)
	var lookup: Dictionary = row.asset.get("image_selection_request", {})
	if not lookup.is_empty() and lookup.asset_key != old.asset_key:
		_error(id, "changed expression " + str(old.asset_key))
	if origin.is_empty() or origin.scene == ref.scene:
		return
	_count(counts, "inherited_slots")
	var catalog = host._catalog
	var calls: Array = catalog.picture_requests_at("OTA", origin.scene, origin.site, old.asset_key)
	if calls.size() != 1 or lookup.is_empty():
		_error(id, "unbound load " + old.bitmap_identity)
		return
	# Some legacy lookup keys are representatives from a later use of the
	# identical art. Require equality of the actual approved rendition.
	var context := {"original_site_admitted": true}
	var source: Dictionary = catalog.picture_selection(calls[0], context)
	var restored: Dictionary = catalog.picture_selection(lookup, context)
	if source.is_empty() or restored.is_empty() or source.rendition != restored.rendition:
		_error(id, "wrong inherited portrait " + old.bitmap_identity)
