extends SceneTree
## godot --headless --single-threaded-scene --audio-driver Dummy --path game --script ../tools/audit29_overlap.gd -- --formal-data-root=/path/to/formal_data
## Exercise saved OT portraits through the actual catalogue, page compositor
## and transition host. Advance to motion endpoints; no game/recording runner.
const Paths := preload("res://formal/data_paths.gd")
const Stage := preload("res://formal/presentation_stage.gd")
const Program := preload("res://formal/ot_approx_program.gd")
const Catalog := preload("res://formal/presentation_catalog.gd")
const Context := preload("res://formal/ot_effect_reference_context.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Recipes := preload("res://formal/chapter_picture_recipes.gd")
const Portraits := preload("res://formal/legacy_ot_portrait_pin.gd")
const TRACES := {
	"s03_12i.sob": [1592, 19376, 119, {"0":[650,0],"1":[150,0],"2":[400,0]}],
	"s03_14b.sob": [1296, 1296, 1, {"0":[600,0],"1":[200,0]}],
	"s03_15d.sob": [1428, 1428, 1, {"0":[150,0],"1":[400,0],"2":[650,0]}],
	"s04_17b.sob": [1560, 2380, 6, {"0":[600,0],"1":[200,0]}],
}
var menu := Menu.new()
var program := Program.new()
var effects := Context.new()
var catalog
var failures := 0

# Use real chapter files as stand-ins for a local file whose contents
# disagree with its requested hash. Never change the installation.
class FaultCatalogue extends Catalog:
	var paths := {}
	var broken := ""

	func physical_path(path: String) -> String:
		return paths.get(path, "")

	func verified_picture_part(path: String, sha: String, byte_count: Variant, raster: Variant) -> Dictionary:
		if sha == broken:
			return {}
		return super.verified_picture_part(path, sha, byte_count, raster)



func _initialize() -> void:
	call_deferred("_start")


func _start() -> void:
	var good := await run(self)
	quit(0 if good else 1)


func run(tree) -> bool:
	catalog = Catalog.open(Paths.root())
	effects.configure(Context.defaults())
	if catalog.picture_library_status() != "active" or not program.configure(Paths.root()) \
			or not menu.configure(Paths.flow_dir(), Paths.root().path_join("prelude-chapters")):
		printerr("Cannot open the chapter library.")
		return false
	for scene: String in TRACES:
		var selected := menu.selection("OT:" + scene, null, {})
		if not selected.has("bookmark"):
			_fault(scene, "bookmark")
			continue
		var stage := Stage.new()
		tree.root.add_child(stage)
		stage.size = Vector2(1440,1080)
		var mark: Dictionary = selected.bookmark
		var where: Dictionary = mark.runtime.reference.merged({"epoch":mark.runtime.epoch,
			"visit_id":mark.runtime.visit_id,"source_effect_provider":effects.sample.bind(false)})
		stage.restore(mark.presentation.stage, catalog, where)
		var host = stage._ot_approx_host
		if host == null or not host.active():
			_fault(scene, "missing original page")
		else:
			if scene == "s03_12i.sob":
				_library(host.transition)
			await _trace(stage, where, TRACES[scene])
		stage.free()
	Catalog.FastArt.release()
	print("Overlap audit failures ", failures)
	return failures == 0


func _fault(site: String, what: String) -> void:
	printerr("FAIL ", site, " ", what)
	failures += 1


func _library(adapter) -> void:
	var count := 0
	for uri: String in Recipes.BY_URI:
		for recipe: Dictionary in Recipes.BY_URI[uri]:
			_page(adapter, recipe.asset, str(count))
			count += 1
	_bad_files(adapter)
	var singles := 0
	for sha: String in Portraits.PINS:
		var pin: Dictionary = Portraits.PINS[sha]
		var asset := {"operation":"file", "files":{"main":"res://media/%s/%s.png" % [sha.left(2), sha]},
			"geometry":{"native_size":pin.size, "native_origin":pin.origin, "raster_size":pin.size,
				"native_bindings":{"elg_type":1,"elg_bpp":32,"elg_offset_x":pin.origin[0],"elg_offset_y":pin.origin[1]}}}
		_page(adapter, asset, "single" + str(singles))
		singles += 1
	print("Chapter picture recipes ", count, " legacy portraits ", singles)
	if count != 40 or singles != 12:
		_fault("library", "coverage")


func _bad_files(adapter) -> void:
	var single := {}
	var pair := {}
	for uri: String in Recipes.BY_URI:
		var recipe: Dictionary = Recipes.BY_URI[uri][0]
		if recipe.parts.has("patch"):
			pair = recipe
		elif recipe.parts.has("main"):
			single = recipe
		if not single.is_empty() and not pair.is_empty():
			break
	var fake := FaultCatalogue.new()
	fake.root = catalog.root
	fake._pictures = catalog._pictures
	var first: String = fake.root.path_join("chapter-entry/pictures/%s.png" % pair.parts.base.sha)
	var second: String = fake.root.path_join("chapter-entry/pictures/%s.png" % pair.parts.patch.sha)
	var main: String = single.asset.files.main
	var base: String = pair.asset.files.base
	var patch: String = pair.asset.files.patch
	if not adapter._matching_file(base, first) or not adapter._matching_file(patch, second) \
			or adapter._matching_file(main, first):
		_fault("fixture", "missing real files or test digest collision")
		return
	fake.paths = {main:first}
	_reject(adapter, single.asset, fake, "wrong main digest")
	fake.paths = {base:second, patch:second}
	_reject(adapter, pair.asset, fake, "wrong base digest")
	fake.paths = {base:first, patch:first}
	_reject(adapter, pair.asset, fake, "wrong patch digest")
	fake.paths = {base:first}
	_reject(adapter, pair.asset, fake, "missing local patch")
	fake.paths = {patch:second}
	_reject(adapter, pair.asset, fake, "missing local base")
	fake.paths = {}
	for role: String in ["base", "patch"]:
		fake.broken = pair.parts[role].sha
		_reject(adapter, pair.asset, fake, "missing replacement " + role)
	print("7 local/replacement failures checked cold and cached")


func _reject(adapter, asset: Dictionary, fake, label: String) -> void:
	var rect: Array = asset.geometry.native_origin + asset.geometry.native_size
	var frame := {"layers":{"0":{"asset":asset,"rect":rect,"canvas":[800,600],"z":20,"opacity":1.0}}}
	var raster := Vector2i(200,150)
	var key := JSON.stringify([raster.x, raster.y, frame])
	if adapter._compose(frame, catalog, raster) == null or not adapter.cache.has(key):
		_fault(label, "positive warmup")
		return
	if adapter._compose(frame, fake, raster) != null:
		_fault(label, "bad hot page accepted")
	adapter.cache.erase(key)
	adapter.cache_order.erase(key)
	if adapter._compose(frame, fake, raster) != null:
		_fault(label, "bad cold page accepted")


func _page(adapter, asset: Dictionary, label: String) -> void:
	var shape: Dictionary = asset.geometry
	var frame := {"layers":{"0":{"asset":asset,"rect":shape.native_origin + shape.native_size,
		"canvas":[800,600],"z":20,"opacity":1.0}}}
	var raster := Vector2i(200,150)
	var image: Image = adapter._compose(frame, catalog, raster)
	if image == null or adapter._compose(frame, catalog, raster) != image:
		_fault(label, "cold or cached page")
		return
	var altered := frame.duplicate(true)
	var bad: Dictionary = altered.layers["0"].asset
	bad.geometry.native_origin[0] += 1
	var key := JSON.stringify([raster.x,raster.y,altered])
	# A stale cached image alone cannot authorize a changed source recipe.
	adapter.cache[key] = image
	adapter.cache_order.append(key)
	var accepted: bool = adapter._compose(altered, catalog, raster) != null
	adapter.cache.erase(key)
	adapter.cache_order.erase(key)
	if accepted or adapter._compose(altered, catalog, raster) != null:
		_fault(label, "changed geometry accepted")
	if asset.files.has("patch"):
		var wrong := asset.duplicate(true)
		wrong.files.patch = wrong.files.base
		if adapter._asset_texture(wrong, catalog) != null:
			_fault(label, "changed patch accepted")


func _trace(stage, where: Dictionary, spec: Array) -> void:
	var host = stage._ot_approx_host
	if host._layouts(host.model.visible_index) != spec[3]:
		_fault(where.scene, "initial layouts")
	var visited := 0
	for action: Dictionary in program._scene(where.scene).values():
		var pc := int(action.origin_site.offset)
		if pc < spec[0] or pc > spec[1]:
			continue
		var row := action.duplicate(true)
		where.step = row.id
		for op: Dictionary in row.operations:
			var bound := Program.Pictures.bind_operation(catalog, where.scene, row.origin_site, op)
			if not bound.ok:
				_fault(row.id, "picture request")
				return
			op.bindings = bound.bindings
		var result: Dictionary = await stage.apply_ot_approx(row, catalog, where, {"905":0, "914":0, "915":0})
		# The five-part cue at +10636 lasts 700 ms. Check the final position
		# after its last swing, not a sample taken during a vertical bounce.
		for f in 60:
			host.tick(1.0/60.0)
		if result.status != "ot_stage_approx_complete" or not host.error.is_empty() or not host._settle_transition():
			_fault(row.id, str(result.get("reason", result.status)))
			return
		visited += 1
		var layouts: Dictionary = host._layouts(host.model.visible_index)
		if where.scene == "s03_12i.sob":
			# +14924 removes Sho. +15196/+15336 load him offstage and
			# +15392 moves him back right. Neither alters the other two.
			var expected: Dictionary = spec[3].duplicate(true)
			if pc >= 14924 and pc < 15392:
				expected.erase("0")
				if (pc < 15196) == layouts.has("0"):
					_fault(row.id, "exit or re-entry")
				layouts.erase("0")
			if pc in [2036, 18124]:
				var slot: Dictionary = host._layer_dict(host.model.visible_index)["2"]
				var wanted := "ai_01g" if pc == 2036 else "ai_01j"
				if slot.asset.get("asset_key") != "OT:CHR.LPK/" + wanted + ".elg" or slot.z != 20:
					_fault(row.id, "active center expression or front rank")
			if layouts != expected:
				_fault(row.id, "actor drift " + str(layouts))
				return
		elif layouts != spec[3]:
			_fault(row.id, str(layouts))
			return
	print(where.scene, " replayed ", visited, " actions, final ", host._layouts(host.model.visible_index))
	if visited != spec[2]:
		_fault(where.scene, "row count")
