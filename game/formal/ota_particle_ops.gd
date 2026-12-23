extends RefCounted

const Source := preload("ota_particle_source.gd")
const Motion := preload("ota_particle_motion.gd")
const Compiled := preload("res://formal/ota_compiled_program.gd")
const FAMILY_NAMES := ["paper", "light", "snow"]
const MEMBER_STEMS := ["paper_", "gr_lt", "snow_"]
const AREA := Vector2i(800, 600)

var _recipes: Array[Dictionary] = [{}, {}]
var _tasks: Array = [null, null]
var _strips: Array[Array] = [[], []]


class ParticleStrip extends Node2D:
	var task: RefCounted
	var sheet: int
	var atlas: Texture2D
	var original_cell: int
	var raster_cell: Vector2

	func _draw() -> void:
		for row: Dictionary in task.rows:
			if not row.active or row.sheet != sheet:
				continue
			var dest := Rect2(int(row.x), int(row.y), original_cell, original_cell)
			var source := Rect2(Vector2(float(row.frame) * raster_cell.x, 0.0), raster_cell)
			var tint := Color(1.0, 1.0, 1.0, float(row.alpha) / 255.0)
			draw_texture_rect_region(atlas, dest, source, tint)


func start(stage, location: Dictionary, action: Dictionary, catalog, enabled := true) -> Dictionary:
	var origin: Dictionary = action.get("origin", {})
	var site: Dictionary = origin.get("site", {})
	var scene: String = location.get("scene", "")
	var pc := int(site.get("offset", -1))
	var row := _record(scene, pc)
	if (row.is_empty() or not Compiled.admits(location, action) or site.get("coordinate") != "TOB_FILE"
			or site.get("opcode") != 61 or site.get("record_sha256") != row.record_sha
			or origin.get("source_sha256") != row.source_sha):
		return _receipt(pc, "ota_particles_original_position_unbound", false)
	var args: Dictionary = action.get("args", {})
	var values: Array = stage._values(args.get("parameters", []))
	if (values != row.operands or args.get("rule") != "tob.61" or args.get("guard", {}).get("kind") != "always"
			or not _requests(scene, pc, row, args.get("resources", []))):
		return _receipt(pc, "ota_particles_original_recipe_unbound", false)
	var page: int = stage._page(values[5])
	# In this corpus the visible sprite of each paired task is on its owner page.
	# Keep the physical page after the next front/pending swap and subsequent saves.
	if (int(values[3] == 1) + int(values[4] == 1) != 1
			or stage._page(0 if values[3] == 1 else 1) != page):
		return _receipt(pc, "ota_particles_original_host_unbound", false)
	clear_page(page)
	_recipes[page] = {"scene": scene, "site": pc}
	var receipts := {"physical_page": page, "logical_page": int(values[5] == 1),
		"owner_field": "+154", "source_mode": 8 + int(values[0]), "task": FAMILY_NAMES[values[0]],
		"count": values[1], "spread": values[2] == 1}
	if not enabled:
		return _receipt(pc, "effect_setting_off").merged(receipts)
	if not _install(stage, page, scene, pc, row, catalog, values[2] == 1):
		return _receipt(pc, "particle_resource_unavailable").merged(receipts)
	return _receipt(pc, "registered").merged(receipts).merged({"live_particles": _tasks[page].active_count()})


func tick(stage, delta: float) -> void:
	for page in 2:
		var job: Motion = _tasks[page]
		if job == null:
			continue
		if job.advance(delta):
			for node: Node2D in _strips[page]:
				node.queue_redraw()
			if job.finishing and job.active_count() == 0:
				clear_page(page)
				continue
		_order(stage, page)


func has_task(page: int) -> bool:
	return _tasks[page] != null


func source_mode(page: int) -> int:
	if _recipes[page].is_empty():
		return 0
	var recipe := _recipes[page]
	return 8 + int(_record(recipe.scene, recipe.site).operands[0])


func clear_page(page: int) -> void:
	for strip: Node2D in _strips[page]:
		if is_instance_valid(strip):
			if strip.get_parent() != null:
				strip.get_parent().remove_child(strip)
			strip.queue_free()
	_strips[page].clear()
	_tasks[page] = null
	_recipes[page] = {}


func clear() -> void:
	for page in 2:
		clear_page(page)


func snapshot() -> Array[Dictionary]:
	return _recipes.duplicate(true)


func restore(stage, value: Variant, catalog, enabled := true) -> bool:
	clear()
	if not value is Array or value.size() != 2:
		return false
	var okay := true
	for page in 2:
		var item: Variant = value[page]
		if not item is Dictionary:
			okay = false
			continue
		if item.is_empty():
			continue
		var scene: String = item.get("scene", "")
		var pc := int(item.get("site", -1))
		var row := _record(scene, pc)
		if row.is_empty():
			okay = false
			continue
		_recipes[page] = {"scene": scene, "site": pc}
		if enabled and not _install(stage, page, scene, pc, row, catalog, true):
			okay = false
	return okay


func _install(stage, page: int, scene: String, pc: int, row: Dictionary, catalog, spread: bool) -> bool:
	var family: int = row.operands[0]
	var atlases := _textures(scene, pc, row, catalog)
	if atlases.is_empty():
		return false
	var task := Motion.new()
	task.begin(family, int(row.operands[1]), spread, AREA, randi())
	_tasks[page] = task
	for index in atlases.size():
		var strip := ParticleStrip.new()
		strip.name = "OTAParticle%d_%d" % [family, index]
		strip.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		strip.task = task
		strip.sheet = index
		strip.atlas = atlases[index]
		strip.original_cell = Motion.CELLS[family][index]
		strip.raster_cell = Vector2(float(strip.atlas.get_width()) / Motion.FRAMES[family], strip.atlas.get_height())
		stage._cast[page].add_child(strip)
		_strips[page].append(strip)
	_order(stage, page)
	return true


func _order(stage, page: int) -> void:
	var parent: Node = stage._cast[page]
	var actors: Dictionary = stage._actor_nodes[page]
	var rows: Dictionary = stage._pages[page].get("rows", {})
	var entries: Array[Dictionary] = []
	for key: String in actors:
		var actor: Node = actors[key]
		entries.append({"node": actor, "rank": int(rows.get(key, {}).get("rank", 20000)), "order": actor.get_index()})
	var parts := _strips[page]
	for index in parts.size():
		var strip: Node = parts[index]
		var rank := 19950 + floori(index * 600.0 / (parts.size() - 1.0))
		entries.append({"node": strip, "rank": rank, "order": strip.get_index()})
	entries.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		return a.rank > b.rank if a.rank != b.rank else a.order < b.order)
	for index in entries.size():
		var entry: Node = entries[index].node
		if entry.get_index() != index:
			parent.move_child(entry, index)


static func _textures(scene: String, pc: int, recipe: Dictionary, catalog) -> Array[Texture2D]:
	var result: Array[Texture2D] = []
	var where := {"source": "OTA", "scene": scene, "step": "ota:%s:%d" % [scene, pc]}
	var family: int = recipe.operands[0]
	var frames: int = Motion.FRAMES[family]
	for i in Motion.CELLS[family].size():
		var asset_key := _asset_key(family, i)
		var row: Dictionary = catalog.find(where, {"use_id": int(recipe.first_use) + i,
			"asset_key": asset_key, "site": "tob:%d" % pc, "role": "background_particle_texture"}, "image", true)
		if row.get("status") != "staged" or row.get("r05_canonical_id") != Source.CANONICAL[family][i]:
			return []
		var image: Dictionary = catalog.descriptor(row)
		var texture: Texture2D = catalog.texture(image)
		var cell: int = Motion.CELLS[family][i]
		if texture == null:
			return []
		var size := texture.get_size()
		if size.x != size.y * frames or size.y < cell:
			return []
		result.append(texture)
	return result


static func _requests(scene: String, pc: int, recipe: Dictionary, uses: Array) -> bool:
	var family: int = recipe.operands[0]
	if uses.size() != Source.CANONICAL[family].size():
		return false
	for i in uses.size():
		var use: Dictionary = uses[i]
		if (use.get("source") != "OTA" or use.get("scene") != scene or use.get("file_pc") != pc
				or use.get("site") != "tob:%d" % pc or use.get("kind") != "image"
				or use.get("role") != "background_particle_texture" or use.get("use_id") != recipe.first_use + i
				or use.get("asset_key") != _asset_key(family, i)
				or Compiled.resource_canonical(use) != Source.CANONICAL[family][i]):
			return false
	return true


static func _record(scene: String, pc: int) -> Dictionary:
	var row: Array = Source.SITES.get(scene, [])
	if row.is_empty() or not row[1].has(pc):
		return {}
	var at: Array = row[1][pc]
	var recipe: Array = Source.VALUES[at[0]]
	return {"source_sha": row[0], "record_sha": recipe[1], "operands": recipe[0], "first_use": at[1]}


static func _asset_key(family: int, sheet: int) -> String:
	return "ota:sys.lpk:%s%d.elg" % [MEMBER_STEMS[family], sheet]


static func _receipt(pc: int, status: String, ok := true) -> Dictionary:
	return {"ok": ok, "status": status, "site": pc}
