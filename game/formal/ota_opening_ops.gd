extends RefCounted
## Source-bound 50_1 flash and paper operations before the first spoken line.

const Paper := preload("ota_opening_paper.gd")
const SOURCE_SHA := "fbe323efd6c0a65e0d670bbf06212823beec96c750979a81a821c0b06a8ee62a"
const FLASH_SHA := "f8d44fc1812c959116e848699cd39cdc5940cdf3ffa627f2b32efc2c2a4d242d"
const PAPER_SHA := "1e4baba7fd8e27773159e665a1fda9896dd843d9cdeaa43b2f03e579f32eab16"
const FLASH_SITE := 676
const PAPER_SITE := 699
const PAPER_FIRST_USE := 81740
const SHEETS := 8

var _paper: Paper
var _paper_page := -1
var _strips: Array[Node2D] = []


class PaperStrip extends Node2D:
	var task: RefCounted
	var sheet: int
	var atlas: Texture2D
	var cell: int

	func _draw() -> void:
		for particle: Dictionary in task.rows:
			if int(particle["sheet"]) != sheet:
				continue
			var dest := Rect2(float(int(particle["x"])), float(int(particle["y"])), cell, cell)
			var raster_cell := float(atlas.get_height())
			var source := Rect2(int(particle["frame"]) * raster_cell, 0.0, raster_cell, raster_cell)
			draw_texture_rect_region(atlas, dest, source)


func apply(stage, location: Dictionary, action: Dictionary, catalog, fast_forward := false) -> Dictionary:
	var origin: Dictionary = action.get("origin", {})
	var site: Dictionary = origin.get("site", {})
	var pc := int(site.get("offset", -1))
	var args: Dictionary = action.get("args", {})
	var values: Array = stage._values(args.get("parameters", []))
	if not _at(location, origin, pc) or args.get("guard", {}).get("kind") != "always":
		return stage._fail(pc, "ota_opening_original_site_unbound")
	match pc:
		FLASH_SITE:
			if (values != [200, 0xffffff] or args.get("rule") != "tob.111"
					or args.get("next", {}).get("lexical", {}).get("offset") != PAPER_SITE):
				return stage._fail(pc, "ota_opening_flash_recipe_unbound")
			return await flash(stage, pc, values, fast_forward)
		PAPER_SITE:
			if (values != [0, 40, 1, 1, 0, null] or args.get("rule") != "tob.61"
					or args.get("next", {}).get("lexical", {}).get("offset") != 741
					or not _paper_requests(args.get("resources", []))):
				return stage._fail(pc, "ota_opening_paper_recipe_unbound")
			var atlases := _open_atlases(catalog)
			if atlases.size() != SHEETS:
				return stage._fail(pc, "ota_opening_paper_source_media_unbound")
			var task := Paper.new()
			task.start(randi())
			_install(stage, int(stage._front), task, atlases)
			return stage._ok(pc, "registered").merged({"task": "paper", "logical_page": 0,
				"owner_field": "+154", "count": Paper.COUNT, "period_ms": 80, "physical_page": _paper_page})
	return stage._fail(pc, "ota_opening_operation_unbound")


func flash(stage, pc: int, values: Array, fast_forward: bool) -> Dictionary:
	if values.size() != 2 or not (values[0] == null or values[0] is int) \
			or not values[1] is int or values[1] < 0 or values[1] > 0xffffff:
		return stage._fail(pc, "ota_flash_recipe_unbound")
	var prior: int = stage._front if fast_forward else stage._incoming_page()
	var blank: int = 1 - prior
	stage._clear_attached_effect(blank)
	if _paper_page == blank:
		clear()
	stage._pages[blank] = stage._blank()
	stage._set_background(blank, {}, stage._rgb(values[1]))
	if fast_forward:
		return stage._ok(pc, "complete").merged({"task": "flash", "wait_ms": [],
			"prepared_page": blank, "restored_page": prior})
	var total: int = values[0] if values[0] != null and values[0] >= 6 else 600
	var unit := floori(float(total) / 6.0)
	var phases := [unit * 4, unit * 2]
	for duration: int in phases:
		stage._transition(duration, 0)
		var waited: Dictionary = await stage._wait_display(pc, true)
		if not waited.get("ok", false):
			return waited
	if stage._front != prior:
		return stage._fail(pc, "ota_flash_front_page_not_restored")
	return stage._ok(pc, "complete").merged({"task": "flash", "wait_ms": phases, "color": values[1],
		"prepared_page": blank, "restored_page": prior})


func tick(stage, delta: float) -> void:
	if _paper == null:
		return
	_order(stage)
	if _paper.advance(delta):
		for node: Node2D in _strips:
			node.queue_redraw()


func release_paper(stage) -> void:
	if _paper_page == int(stage._front):
		clear()


func clear() -> void:
	for node: Node2D in _strips:
		if not is_instance_valid(node):
			continue
		if node.get_parent() != null:
			node.get_parent().remove_child(node)
		node.queue_free()
	_strips.clear()
	_paper = null
	_paper_page = -1


func snapshot() -> Dictionary:
	return {} if _paper == null else {"page": _paper_page, "paper": _paper.snapshot()}


func restore(stage, saved: Dictionary, catalog) -> bool:
	if saved.is_empty():
		clear()
		return true
	var page: Variant = saved.get("page")
	var data: Variant = saved.get("paper")
	if (page != 0 and page != 1) or not data is Dictionary:
		return false
	var task := Paper.new()
	var atlases := _open_atlases(catalog)
	if atlases.size() != SHEETS or not task.restore(data):
		return false
	_install(stage, int(page), task, atlases)
	return true


func _install(stage, page: int, task: Paper, atlases: Array[Texture2D]) -> void:
	clear()
	_paper = task
	_paper_page = page
	for i in SHEETS:
		var strip := PaperStrip.new()
		strip.name = "OTAPaper%d" % i
		strip.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		strip.task = task
		strip.sheet = i
		strip.atlas = atlases[i]
		strip.cell = 8 if i < 4 else 16
		stage._cast[page].add_child(strip)
		_strips.append(strip)
	_order(stage)


func _order(stage) -> void:
	var parent: Node = stage._cast[_paper_page]
	var players: Dictionary = stage._actor_nodes[_paper_page]
	var rows: Dictionary = stage._pages[_paper_page]["rows"]
	var ordering: Array[Dictionary] = []
	for key: String in players:
		var node: Node = players[key]
		var rank := int(rows.get(key, {}).get("rank", 20000))
		ordering.append({"node": node, "rank": rank, "prior": node.get_index()})
	for i in _strips.size():
		var strip := _strips[i]
		ordering.append({"node": strip, "rank": 19950 + floori(i * 600.0 / 7.0), "prior": strip.get_index()})
	ordering.sort_custom(func(a: Dictionary, b: Dictionary) -> bool:
		return a.rank > b.rank if a.rank != b.rank else a.prior < b.prior)
	for i in ordering.size():
		var node: Node = ordering[i]["node"]
		if node.get_index() != i:
			parent.move_child(node, i)


static func _open_atlases(catalog) -> Array[Texture2D]:
	var result: Array[Texture2D] = []
	var where := {"source": "OTA", "scene": "50_1", "step": "ota:50_1:699"}
	for i in SHEETS:
		var row: Dictionary = catalog.find(where, {"use_id": PAPER_FIRST_USE + i,
			"asset_key": _asset_key(i), "site": "tob:699", "role": "background_particle_texture"}, "image", true)
		if row.get("status") != "staged":
			return []
		var texture: Texture2D = catalog.texture(catalog.descriptor(row))
		var size := 8 if i < 4 else 16
		if texture == null or texture.get_height() < size or texture.get_width() != texture.get_height() * 24:
			return []
		result.append(texture)
	return result


static func _paper_requests(resources: Array) -> bool:
	if resources.size() != SHEETS:
		return false
	for i in SHEETS:
		var raw: Dictionary = resources[i]
		if raw.get("source") != "OTA" or raw.get("scene") != "50_1" or raw.get("use_id") != PAPER_FIRST_USE + i \
				or raw.get("file_pc") != PAPER_SITE or raw.get("site") != "tob:699" \
				or raw.get("kind") != "image" or raw.get("role") != "background_particle_texture" \
				or raw.get("asset_key") != _asset_key(i):
			return false
	return true


static func _asset_key(index: int) -> String:
	return "ota:sys.lpk:paper_%d.elg" % index


static func _at(location: Dictionary, origin: Dictionary, pc: int) -> bool:
	var site: Dictionary = origin.get("site", {})
	if location.get("source") != "OTA" or location.get("scene") != "50_1" \
			or location.get("step") != "ota:50_1:%d" % pc or origin.get("source_sha256") != SOURCE_SHA \
			or origin.get("system") != "OTA" or site.get("coordinate") != "TOB_FILE":
		return false
	if pc == FLASH_SITE:
		return site.get("opcode") == 111 and site.get("record_sha256") == FLASH_SHA
	return pc == PAPER_SITE and site.get("opcode") == 61 and site.get("record_sha256") == PAPER_SHA
