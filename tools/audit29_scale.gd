extends SceneTree
## Headless, no player profile. The fixture contains real OT actions from the released
## story index. Resolve every descriptor and load its texture through the game catalog.

var failures: Array[String] = []
var stats := {"rows": 0, "available": 0, "projected": 0, "retained": 0, "checks": 0}
var results := {}
var stage
var catalog
var program
var fixed := false


func _initialize() -> void:
	call_deferred("_run")


func _check(ok: bool, id: String, name: String) -> void:
	stats.checks += 1
	if not ok:
		failures.append(id + " " + name)


func _run() -> void:
	var argv := OS.get_cmdline_user_args()
	if argv.size() < 5 or not ProjectSettings.load_resource_pack(argv[0], true) \
			or not ProjectSettings.load_resource_pack(argv[1], true):
		printerr("Use -- <base.pck> <overlay.zip> <fixture.json> <output.json> --formal-data-root=<path>")
		quit(2)
		return
	var fixture: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(argv[2]))
	if fixture.is_empty():
		quit(2)
		return
	fixed = fixture.fixed
	var data: String = load("res://formal/data_paths.gd").root()
	catalog = load("res://formal/presentation_catalog.gd").open(data)
	stage = load("res://formal/presentation_stage.gd").new()
	root.add_child(stage)
	stage.size = Vector2(1440, 1080)
	if catalog.picture_library_status() != "active":
		printerr("Inactive catalog")
		quit(2)
		return
	for id: String in fixture.cases:
		var test: Dictionary = fixture.cases[id]
		var action: Dictionary = test.action
		var loc := {"source": "OT", "scene": test.scene, "step": id}
		var row: Dictionary = catalog.find(loc, action.media, "image")
		var asset: Dictionary = catalog.descriptor(row)
		var visible: bool = catalog.texture(asset) != null
		var args: Dictionary = stage._ot_portrait_frame(action.args, asset)
		var projected: bool = args.get("clip_to_canvas", false)
		var box: Rect2 = stage._scaled_rect(stage._decode_rect(args.rect), stage._canvas(args))
		stats.rows += 1
		stats.available += int(visible)
		stats.projected += int(projected and visible)
		results[id] = [visible, projected, box.end.y, row.get("status")]
		_check(row.get("status") == "staged", id, "catalog")
		_check(projected == (test.before or (fixed and test.after)), id, "projection")
		if projected:
			_check(absf(box.end.y - 1080.0) < 0.01, id, "bottom")
			_check(absf(box.position.x - (action.args.rect[0] - 240.0)) < 0.01, id, "x")
			_check(stage._ot_portrait_frame(args, asset) == args, id, "no double conversion")
		if fixed and test.after:
			var offset: Dictionary = action.args.duplicate(true)
			offset.rect[1] -= 3.0
			_check(stage._ot_portrait_frame(offset, asset) == offset, id, "deliberate offset")
			var zoom: Dictionary = action.args.duplicate(true)
			zoom.rect[2] *= 1.4
			_check(stage._ot_portrait_frame(zoom, asset) == zoom, id, "zoom")
			var native: Dictionary = asset.merged({"asset_key": "OT:CHR.LPK/unchanged.elg"})
			_check(stage._ot_portrait_frame(action.args, native) == action.args, id, "native")
	if fixed:
		_verify_native(fixture)
	var file := FileAccess.open(argv[3], FileAccess.WRITE)
	file.store_string(JSON.stringify({"results": results, "failures": failures, "stats": stats}))
	file.close()
	print("SCALE ", stats, " failures=", failures.size(), " ", failures.slice(0, 5))
	stage.free()
	load("res://formal/presentation_catalog.gd").FastArt.release()
	quit(0 if failures.is_empty() else 1)


func _verify_native(fixture: Dictionary) -> void:
	var pins = load("res://formal/ot_legacy_portrait_pins.gd")
	var keeper = load("res://formal/ot_existing_portrait.gd")
	var pictures = load("res://formal/ot_picture_calls.gd")
	program = load("res://formal/ot_approx_program.gd").new()
	_check(program.configure(load("res://formal/data_paths.gd").root(), {}, program.FILE), "native", "configure")
	_check(pins.RESIDUAL_SITES.size() == fixture.pins.size(), "native", "pin count")
	for id: String in fixture.pins:
		var test: Dictionary = fixture.cases[id]
		var pin: Dictionary = pins.lookup(id)
		var visit := {"visit_id": "scale", "epoch": "test"}
		var loc := {"source": "OT", "scene": test.scene, "step": id}.merged(visit)
		var action: Dictionary = test.action.merged(visit)
		var source_id := "ot-approx:%s:%d" % [test.scene, pin.request.site]
		var row: Dictionary = program._scene(test.scene).get(source_id, {})
		var asset := {}
		for op: Dictionary in row.get("operations", []):
			if op.method == "actor" and op.args.slot == pin.slot:
				var binding: Dictionary = pictures.bind_operation(catalog, test.scene, row.origin_site, op)
				asset = binding.get("bindings", {}).get(op.args.key, {})
		if asset.is_empty():
			_check(false, id, "original binding")
			continue
		var layer := {"asset": asset, "canvas": [800, 600], "rect": pin.rects[0], "opacity": 1.0}
		var node: TextureRect = stage._texture_node(stage._layers)
		node.texture = catalog.texture(asset)
		var key := str(pin.slot)
		stage._sprite_nodes[key] = node
		stage._sprite_data[key] = layer
		var answer: Dictionary = keeper.retained(loc, action, stage, catalog)
		_check(answer.get("source_site") == pin.request.site, id, "original site")
		stats.retained += int(answer.get("source_site") == pin.request.site)
		var old: Dictionary = action.duplicate(true)
		old.args.rect[0] += 1.0
		_check(keeper.retained(loc, old, stage, catalog).is_empty(), id, "other layout")
		old = action.merged({"ot_recall_visit": {}})
		_check(keeper.retained(loc, old, stage, catalog).is_empty(), id, "gallery")
		layer.asset = asset.duplicate(true)
		layer.asset.image_selection_request.use_id += 1
		_check(keeper.retained(loc, action, stage, catalog).is_empty(), id, "other producer")
		layer.asset = asset
		node.hide()
		_check(keeper.retained(loc, action, stage, catalog).is_empty(), id, "hidden")
		node.show()
		if test.scene == "s03_14d.sob":
			stage._sprite_data["5"] = layer.duplicate(true)
			_check(keeper.retained(loc, action, stage, catalog).is_empty(), id, "not the solo shot")
		stage._sprite_data.clear()
		stage._sprite_nodes.clear()
		node.free()