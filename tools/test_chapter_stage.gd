extends SceneTree
## godot --headless --path game --script ../tools/test_chapter_stage.gd -- --formal-data-root=/absolute/path/to/formal_data
## Exercise real beta1 bookmarks, stage captures, swaps and OT instructions.
## Pixel data is stubbed. This checks the layer state, not the rendered art.
const Paths := preload("res://formal/data_paths.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Stage := preload("res://formal/presentation_stage.gd")
const Fix := preload("res://formal/chapter_entry/dup26.gd")
const Program := preload("res://formal/ot_approx_program.gd")
const Context := preload("res://formal/ot_effect_reference_context.gd")
const EXAMPLE := "s01_09c2.sob"
# Last line predecessor to include and expected number of OT action rows.
const TRACES := {
	"s01_08c4.sob": [324, 56], "s01_09c1.sob": [78, 10], EXAMPLE: [106, 14],
	"s01_09c3.sob": [52, 5], "s02_05g.sob": [20, 1], "s03_03j2.sob": [22, 2],
}

class Catalog extends "res://formal/presentation_catalog.gd":
	var pixel := ImageTexture.create_from_image(Image.create_empty(8, 8, false, Image.FORMAT_RGBA8))

	func texture(_asset: Dictionary, _context: Dictionary = {}) -> Texture2D:
		return pixel

	func pc_miy_source_pixels(_asset: Dictionary) -> Texture2D:
		return pixel

var menu := Menu.new()
var program := Program.new()
var catalog := Catalog.new()
var effects := Context.new()
var rating := preload("res://formal/age_rating.gd").new()


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	catalog.root = Paths.root()
	catalog._pictures.configure(Paths.root())
	if not rating.configure(Paths.root()) or not menu.configure(Paths.flow_dir(), Paths.root().path_join("prelude-chapters")) \
			or catalog.picture_library_status() != "active" or not program.configure(Paths.root()):
		printerr("Cannot load the beta1 runtime at ", Paths.root())
		quit(1)
		return
	effects.configure(Context.defaults())
	for scene: String in Fix.ENTRIES:
		var id := "OT:" + scene
		var selected := menu.selection(id, null, {})
		# These two chapters remain unavailable from the all-ages menu.
		var locked := scene in ["s01_12c1.sob", "s01_13c1.sob"]
		if not selected.has("bookmark") or rating.chapter_locked(id) != locked \
				or not rating.protected_interval(selected.bookmark.runtime.reference).is_empty() \
				or rating.stage_has_protected_asset(selected.bookmark.presentation.stage) or not _test_pages(selected.bookmark):
			printerr("Stage adoption failed ", scene)
			quit(1)
			return
		if TRACES.has(scene) and not await _replay(selected.bookmark):
			printerr("Action replay failed ", scene)
			quit(1)
			return
	print("PASS ", Fix.ENTRIES.size(), " chapter stages and ", TRACES.size(), " OT traces")
	quit(0)


func _restore(mark: Dictionary):
	var stage := Stage.new()
	root.add_child(stage)
	stage.size = Vector2(1920,1080) if "--wide" in OS.get_cmdline_user_args() else Vector2(1440, 1080)
	stage.restore(mark.presentation.stage, catalog, mark.runtime.reference)
	var host := Stage.ApproxStageHost.new(stage)
	stage._ot_approx_host = host
	host.catalog = catalog
	return host


func _test_pages(mark: Dictionary) -> bool:
	var location: Dictionary = mark.runtime.reference.merged({"visit_id": "test"})
	var host = _restore(mark)
	var state: Dictionary = mark.presentation.stage
	var actors: Dictionary = Fix.ENTRIES[location.scene].pages[0].actors
	# Publish the spare before any source copy can conceal a bad initial seed.
	var ok: bool = host._adopt(location) and _pages_match(host, actors, state.layers) \
			and host._plain_present(0) and host.model.visible_index == 1 and _pages_match(host, actors, state.layers) \
			and _resume(host, location)
	host.stage.free()
	if location.scene == EXAMPLE:
		ok = ok and _other_pages(mark, location) and _guard_cases(state, location)
	return ok


func _resume(host, location: Dictionary) -> bool:
	# A restored owner should keep both physical pages on a visit change.
	var saved := bytes_to_var(var_to_bytes(host.stage.snapshot())) as Dictionary
	var stage := Stage.new()
	root.add_child(stage)
	stage.size = host.stage.size
	stage.restore(saved, catalog, location)
	var live = stage._ot_approx_host
	var ok: bool = live != null and live.scope == host.scope and live.model.snapshot() == host.model.snapshot() \
			and live.extra_layers == host.extra_layers and live.assets == host.assets \
			and live._adopt(location.merged({"visit_id": "next"}, true)) \
			and live.model.snapshot() == host.model.snapshot() and live.extra_layers == host.extra_layers
	stage.free()
	return ok


func _pages_match(host, actors: Dictionary, original: Dictionary) -> bool:
	for i: int in 2:
		var ranks: Array = host.model.physical[i].slots.map(func(s): return s.rank)
		ranks.sort()
		var layers: Dictionary = host._layer_dict(i)
		if ranks != [0, 1, 2, 3, 4, 5] or layers.size() != original.size() or not layers.has_all(original.keys()):
			return false
		for k: String in actors:
			var slot: Dictionary = host.model.physical[i].slots[int(k)]
			if not slot.occupied or host.extra_layers[i].has(k) or slot.layout != Vector2i(actors[k].x, 0) \
					or layers[k].rect != actors[k].rect or layers[k].asset.image_selection_request != actors[k].request \
					or (actors.size() > 1 and layers[k].z != original[k].z):
				return false
	return true


func _other_pages(mark: Dictionary, location: Dictionary) -> bool:
	for empty: bool in [false, true]:
		var host = _restore(mark)
		var pending: Dictionary = host._chapter()._pending.duplicate(true)
		host.stage._ot_visual_scope = {"source": "OT", "scene": "s01_09c0.sob"}
		var ok: bool = host._adopt(location.merged({"chapter01_visible_only_admission": empty}))
		if empty:
			ok = ok and host._layer_dict(1).is_empty() and host._chapter()._pending.layers.is_empty()
		else:
			ok = ok and host._chapter()._pending == pending \
					and host._layer_dict(1)["0"].asset.asset_key == "OT:CHR.LPK/asu02.elg"
		host.stage.free()
		if not ok:
			return false
	return true


func _guard_cases(state: Dictionary, location: Dictionary) -> bool:
	for change: String in ["none", "scene", "source", "width", "scale", "motion", "position",
			"live", "layout", "site", "slot", "origin", "canvas", "nan", "infinite"]:
		var layer: Dictionary = state.layers["1"].duplicate(true)
		layer.rect = [16.0, 43.0, 381.0000305175781, 557.0]
		var frame := {"layers": {"1": layer}, "layouts": {"1": [200, 0]}}
		var where := location.duplicate()
		var live := {}
		match change:
			"scene": where.scene = "s01_14j1.sob"
			"source": where.source = "OTR"
			"width": layer.rect[2] += 0.01
			"scale": layer.rect = [32, 86, 762, 1114]
			"motion": layer.motion = {"duration": 1}
			"position": layer.source_position = Vector2(16, 43)
			"live": live["1"] = {"source_position": Vector2(16, 43)}
			"layout": frame.layouts["1"][0] = 400
			"site": layer.asset.image_selection_request.site += 1
			"slot": frame = {"layers": {"2": layer}, "layouts": {"2": [200, 0]}}
			"origin": layer.asset.geometry.native_origin[0] += 1
			"canvas": layer.canvas = [1920, 1080]
			"nan": layer.rect[0] = NAN
			"infinite": layer.rect[3] = INF
		var before := var_to_bytes(frame)
		Fix.align_capture(where, frame, live)
		if change == "none":
			if layer.rect != [16, 43, 381, 557]:
				return false
		elif var_to_bytes(frame) != before:
			printerr("Unexpected rect change ", change)
			return false
	return true


func _replay(mark: Dictionary) -> bool:
	var host = _restore(mark)
	var location: Dictionary = mark.runtime.reference.merged({
		"visit_id": "test", "source_effect_provider": effects.sample.bind(false)})
	var bounds: Array = TRACES[location.scene]
	var first := int(location.step.trim_prefix("line-"))
	var count := 0
	for action: Dictionary in program._scene(location.scene).values():
		var pred: String = action.get("approx_source_predecessor", "")
		if not pred.begins_with("line-"):
			continue
		var line := int(pred.trim_prefix("line-"))
		if line < first or line > bounds[0]:
			continue
		var row := action.duplicate(true)
		location.step = row.id
		for op: Dictionary in row.operations:
			var bound := Program.Pictures.bind_operation(catalog, location.scene, row.origin_site, op)
			if not bound.ok:
				host.stage.free()
				return false
			op.bindings = bound.bindings
		var result: Dictionary = await host.run(row, location, {"905": 0, "914": 0, "915": 0}, catalog)
		for frame in 36:
			host.tick(1.0 / 60)
		if result.status != "ot_stage_approx_complete" or not host.error.is_empty() or not host._settle_transition() \
				or not _check_action(host, location.scene, int(row.origin_site.offset)):
			printerr("Failed at ", row.id, " after ", pred, " ", result.status)
			host.stage.free()
			return false
		count += 1
	host.stage.free()
	print(location.scene, " ", count, " action rows")
	return count == bounds[1]


func _check_action(host, scene: String, offset: int) -> bool:
	if not host.extra_layers[0].is_empty() or not host.extra_layers[1].is_empty():
		return false
	var visible: int = host.model.visible_index
	var layouts: Dictionary = host._layouts(visible)
	var sprites: Dictionary = host.stage._sprite_nodes
	if sprites.size() != layouts.size() or not sprites.has_all(layouts.keys()):
		return false
	if scene == "s01_08c4.sob":
		# Asuka moves right, Kuroudo enters and leaves twice, Asuka returns.
		var x := 600 if offset >= 9892 and offset < 14432 else 400
		var pair := (offset >= 10276 and offset < 10860) or (offset >= 11372 and offset < 14100)
		return layouts == ({"0": [x, 0], "1": [200, 0]} if pair else {"0": [x, 0]})
	if scene == "s03_03j2.sob":
		return layouts == {"0": [400, 0]} and host._layer_dict(visible)["0"].asset.asset_key == \
				("OT:CHR.LPK/nar01g.elg" if offset == 1084 else "OT:CHR.LPK/nar01m.elg")
	if scene == EXAMPLE and offset in [1256, 1512]:
		var key := "OT:CHR.LPK/miy02i.elg" if offset == 1256 else "OT:CHR.LPK/miy02k.elg"
		if host._layer_dict(visible)["1"].asset.asset_key != key:
			return false
	return layouts == {"0": [600, 0], "1": [200, 0]}
