extends SceneTree
## Validate all OTA chapter tickets and damage a copy of one in-flight
## transition. Reject it before clearing either of the live story pages.
const Paths := preload("res://formal/data_paths.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Host := preload("res://formal/presentation.gd")
const Quake := preload("res://formal/ota_stage_screen_quake.gd")
const Ops := preload("res://formal/ota_stage_ops.gd")
const Trail := preload("res://formal/ota_stage_camera_trail.gd")
const Numeric := preload("res://formal/ota_stage_numeric_camera.gd")
const Haze := preload("res://formal/ota_stage_background_distortion.gd")
const Foreground := preload("res://formal/ota_foreground_rows.gd")
var host := Host.new()
var checks := 0
var errors := 0


func _initialize() -> void:
	_run.call_deferred()


func _check(value: bool, label: String) -> void:
	checks += 1
	if not value:
		errors += 1
		printerr("OTA saved stage failed ", label)


func _run() -> void:
	var menu := Menu.new()
	root.add_child(host)
	host.size = Vector2(800, 600)
	if not menu.configure(Paths.flow_dir(), Paths.root().path_join("prelude-chapters")) \
			or not host.configure(Paths.root(), true):
		host.free()
		quit(2)
		return
	var total := 0
	var pages := 0
	var running := 0
	var actors := 0
	var fixture := {}
	for id: String in menu._bookmarks._entries:
		if not id.begins_with("OTA:"):
			continue
		var row: Dictionary = menu._bookmarks._entries[id]
		var mark: Dictionary = bytes_to_var(row.data.decompress(row.size, FileAccess.COMPRESSION_ZSTD))
		var shot: Dictionary = mark.presentation
		total += 1
		_check(host.is_valid_snapshot(shot), "valid ticket " + id)
		if not shot.get("ota_visual", {}).is_empty():
			pages += shot.ota_visual.pages.size()
			if not shot.ota_visual.display.is_empty():
				running += 1
			for index in 2:
				for slot in shot.ota_visual.pages[index].rows:
					if shot.ota_visual.pages[index].rows[slot].has("job"):
						actors += 1
						_movement(shot, mark.runtime.reference, index, slot)
		if id == "OTA:24_1b":
			fixture = mark
	_check(total == 162 and pages == 308 and running == 16 and actors == 1, "beta1 ticket coverage")
	if not fixture.is_empty():
		_try_restore(fixture.presentation, fixture.runtime.reference)
	else:
		_check(false, "missing 24_1b ticket")
	host.free()
	print("OTA saved stage ", checks, " checks, errors ", errors)
	quit(1 if errors else 0)


func _try_restore(shot: Dictionary, ref: Dictionary) -> void:
	var stage = host._ota_stage()
	if not host.restore(shot, false, {}, ref):
		_check(false, "initial restore")
		return
	var before: Dictionary = stage.snapshot()
	_check(not before.is_empty() and not before.display.is_empty(), "missing transition")
	var generation: int = host._generation
	var original := var_to_bytes(shot)
	var visual: Dictionary = shot.ota_visual
	var legacy := shot.duplicate(true)
	legacy.ota_visual.schema = 1
	legacy.ota_visual.display.erase("outgoing")
	legacy.ota_visual.erase("foreground_order_revision")
	_check(host.is_valid_snapshot(legacy), "schema 1")
	_effects(shot, ref)
	for missing in ["kind", "outgoing"]:
		var partial := visual.duplicate(true)
		partial.display.erase(missing)
		_reject(shot, partial, ref, "display " + missing)
	for change in [
		{"front": 2}, {"schema": -1}, {"pages": [visual.pages[0]]},
		{"display": visual.display.merged({"outgoing": 3}, true)},
		{"display": visual.display.merged({"incoming": -1}, true)},
		{"display": visual.display.merged({"duration": 0.0}, true)},
		{"display": visual.display.merged({"elapsed": NAN}, true)}
	]:
		_reject(shot, visual.merged(change, true), ref, str(change.keys()), true)
	_reject(shot, 12, ref, "visual type", true)
	_check(host._generation == generation and stage.snapshot() == before, "lost live transition")
	for key in ["front", "schema", "display", "pages", "actor_light", "quake", "particles", "opening_ops",
			"foreground_order_revision"]:
		_reject(shot, visual.merged({key: "broken"}, true), ref, key)
	for index in 2:
		for key in ["color", "camera", "background", "effects", "rows", "adopted_background_box", "pan"]:
			var bad := visual.duplicate(true)
			bad.pages[index][key] = "broken"
			_reject(shot, bad, ref, str(index) + " " + key)
		for key in ["files", "geometry", "image_selection_request"]:
			var bad := visual.duplicate(true)
			bad.pages[index].background[key] = "broken"
			_reject(shot, bad, ref, str(index) + " background " + key)
		for rows in [{0: {}}, {"0": null}, {"1": {"asset": 1}}, {"2": {"job": {}}}, {"3": {"rect": [1]}}]:
			var bad := visual.duplicate(true)
			bad.pages[index].rows = rows
			_reject(shot, bad, ref, str(index) + " row " + str(rows.keys()))
	_check(original == var_to_bytes(shot), "source ticket was mutated")
	_check(host.restore(shot, false, {}, ref) and stage.snapshot() == before, "subsequent restore")


func _movement(shot: Dictionary, ref: Dictionary, index: int, slot: String) -> void:
	var visual: Dictionary = shot.ota_visual
	var current: Dictionary = visual.pages[index].rows[slot].job
	var original := var_to_bytes(shot)
	for change in [
		{"waypoints": []}, {"vertical_excursions": []}, {"vertical_leads": []},
		{"horizontal_excursions": [[]]}, {"rank_events": [[]]},
		{"cycle_rank_events": [[]], "cycle_rank": 0}, {"alpha_points": []}, {"transform_points": []},
		{"spans": []}, {"total_ms": current.total_ms + 1}, {"segments": current.segments + 1}
	]:
		var bad := visual.duplicate(true)
		bad.pages[index].rows[slot].job.merge(change, true)
		_reject(shot, bad, ref, ref.scene + " " + str(change.keys()))
	for missing in ["origin", "rect"]:
		var bad := visual.duplicate(true)
		bad.pages[index].rows[slot].erase(missing)
		_reject(shot, bad, ref, ref.scene + " " + missing)
	var updated := visual.duplicate(true)
	Foreground.tick(updated.pages, 16.0)
	_check(host.is_valid_snapshot(shot.merged({"ota_visual": updated}, true)), "next actor frame")
	_check(var_to_bytes(shot) == original, "mutated actor motion")


func _effects(shot: Dictionary, ref: Dictionary) -> void:
	var visual: Dictionary = shot.ota_visual
	var quake := Quake.new(7, 16, 800)
	quake.tick(16.0)
	var saved := quake.snapshot()
	_check(host.is_valid_snapshot(shot.merged({"ota_visual": visual.merged({"quake": saved}, true)}, true)),
			"screen shake")
	for change in [{"index": 56}, {"random": PackedInt32Array()}, {"shifts": []}, {"elapsed": NAN},
			{"subtype": 2, "duration": 0}]:
		_reject(shot, visual.merged({"quake": saved.merged(change, true)}, true), ref, "shake " + str(change.keys()))
	var local := visual.duplicate(true)
	var page: Dictionary = local.pages[local.front]
	var sample := shot.merged({"ota_visual": local}, true)
	var random_job: Dictionary = Ops.object_quake(107, [8, 9, 0, null, null, 1, 1, 0], 9).job
	var pulse_job: Dictionary = Ops.object_quake(108, [8, 9, 2, 550, null, null, 1, 1, 0], 7).job
	for job in [random_job, pulse_job]:
		page["object_quake"] = job
		_check(host.is_valid_snapshot(sample), "object shake")
		Ops.tick_object_quakes(local.pages, 16.0)
		_check(host.is_valid_snapshot(sample), "next shake frame")
	for job in [random_job.merged({"rng_index": -1}, true), random_job.merged({"rng": PackedInt32Array()}, true),
			pulse_job.merged({"duration_ms": 0}, true), {"cycles": 1}]:
		page.object_quake = job
		_reject(shot, local, ref, "object shake")
	page.erase("object_quake")
	var trail := Trail.recipe(["(0,0,1)(200,100,1.2)", 1, 400, 128, null, null, null])
	trail.merge({"mode": Trail.MODE, "elapsed_ms": 0.0, "started": false, "previous": [], "history": PackedVector4Array()})
	var camera := Numeric.recipe([400, 300, 1, 0, 2, 0, 300, 128, null, null, null])
	camera.merge({"mode": Numeric.MODE, "elapsed_ms": 0.0, "started": true})
	for path in [trail, camera]:
		page["pan"] = path
		_check(host.is_valid_snapshot(sample), path.mode)
	for item in [trail.merged({"points": []}, true), trail.merged({"x": PackedFloat32Array()}, true),
			camera.merged({"pivot": []}, true), camera.merged({"final_scale": 0}, true)]:
		page.pan = item
		_reject(shot, local, ref, item.mode)
	page.pan = {}
	_reject(shot, local, ref, "empty camera wait")
	page.pan = {"mode": "background_cross", "duration": 500, "started": true, "elapsed_ms": 0.0,
			"peer": 1 - local.front, "repeats": 0, "origin_ms": 0, "amount": 0}
	_reject(shot, local, ref, "endless background cross")
	page.pan = {"mode": "distortion"}
	_reject(shot, local, ref, "orphaned distortion")
	var recipe := Haze.recipe([0, 200, 500, 600, 0, 100, 300, 300, null])
	page.effects = {"haze": {"recipe": recipe}, "haze_on_camera": true}
	_check(host.is_valid_snapshot(sample), "finite distortion")
	for change in [{"hold": 0}, {"period": 0}, {"fade_out": 0}, {"length": 0}]:
		page.effects.haze.recipe = recipe.merged(change, true)
		_reject(shot, local, ref, "distortion " + str(change.keys()))
	page.erase("pan")
	page.effects = {"haze": {"seconds": 0.75}}
	_check(host.is_valid_snapshot(sample), "legacy heat")
	page.effects = {"numeric_camera_stopped": camera}
	_check(host.is_valid_snapshot(sample), "stopped numeric camera")


func _reject(shot: Dictionary, visual: Variant, ref: Dictionary, label: String, attempt := false) -> void:
	var bad := shot.merged({"ota_visual": visual}, true)
	_check(not host.is_valid_snapshot(bad), "validation " + label)
	_check(host._prepare_restore_value(bad, ref).is_empty(), "preflight " + label)
	if attempt:
		_check(not host.restore(bad, false, {}, ref), "restore " + label)
