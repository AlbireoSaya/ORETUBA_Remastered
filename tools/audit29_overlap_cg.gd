extends SceneTree
## Use the same chapter data and flags as audit29_overlap.gd. Replay both
## YY_15 branches and the five consecutive KOB13(A) pages.
const Paths := preload("res://formal/data_paths.gd")
const Stage := preload("res://formal/presentation_stage.gd")
const Program := preload("res://formal/ot_approx_program.gd")
const Catalog := preload("res://formal/presentation_catalog.gd")
const Context := preload("res://formal/ot_effect_reference_context.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Original := preload("res://formal/ot_existing_portrait.gd")
const Legacy := preload("res://formal/ot_legacy_background.gd")
const CG := preload("res://formal/ot_audit_cg.gd")
var program := Program.new()
var menu := Menu.new()
var effects := Context.new()
var catalog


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
	var manifest: Dictionary = Catalog.FastData.document(Paths.manifest_path())
	for scene: String in ["s03_06e1.sob","s03_06e2.sob","s04_12a.sob"]:
		var raw := {}
		for pin: Dictionary in manifest.scenes:
			if pin.source == "OT" and pin.scene == scene:
				raw = Catalog.FastData.document(Paths.manifest_path().get_base_dir().path_join(pin.file))
		var stage := Stage.new()
		tree.root.add_child(stage)
		stage.size = Vector2(1440,1080)
		var good := await _trace(stage, scene, raw.steps)
		stage.free()
		if not good:
			printerr("FAIL original CG ", scene)
			Catalog.FastArt.release()
			return false
	Catalog.FastArt.release()
	return true


func _trace(stage, scene: String, steps: Array) -> bool:
	var mark: Dictionary = menu.selection("OT:" + scene, null, {}).bookmark
	var where: Dictionary = mark.runtime.reference.merged({"epoch":mark.runtime.epoch,
		"visit_id":mark.runtime.visit_id, "source_effect_provider":effects.sample.bind(false)})
	stage.restore(mark.presentation.stage, catalog, where)
	if scene == "s04_12a.sob":
		return await _kobato(stage, where, steps)
	var pin: Dictionary = CG.BRANCHES[scene]
	var count := 0
	for action: Dictionary in program._scene(scene).values():
		var pc := int(action.origin_site.offset)
		if pc < pin.spare - 72 or pc > pin.site + 1872:
			continue
		var row := action.duplicate(true)
		where.step = row.id
		for op: Dictionary in row.operations:
			var bound := Program.Pictures.bind_operation(catalog, scene, row.origin_site, op)
			if not bound.ok:
				printerr("BIND ", row.id, bound)
				return false
			op.bindings = bound.bindings
		var result: Dictionary = await stage.apply_ot_approx(row, catalog, where, {"905":0, "914":0, "915":0})
		var live = stage._ot_approx_host
		for f in 48:
			live.tick(1.0/60.0)
		if result.status != "ot_stage_approx_complete" or not live.error.is_empty() or not live._settle_transition():
			printerr("ROW ", row.id, result)
			return false
		if pc == pin.site + 144:
			var before := var_to_bytes(stage.snapshot())
			for step: Dictionary in steps:
				var start := "g08:ot_%s:stage[" % scene.trim_suffix(".sob")
				if not step.id.begins_with(start):
					continue
				var number := int(step.id.trim_prefix(start).trim_suffix("]"))
				if number < pin.first or number > pin.first + 4:
					continue
				var old := step.merged({"epoch":where.epoch, "visit_id":where.visit_id})
				where.step = old.id
				var changed := old.duplicate(true)
				changed.args.canvas[0] += 1
				var wrong_visit := where.merged({"visit_id":"foreign"}, true)
				if number < pin.first + 4:
					var kept := Original.retained(where, old, stage, catalog)
					if kept.get("status") != "ot_retained_original_cg" or CG.retain(where, changed, stage, catalog) \
							or CG.retain(wrong_visit, old, stage, catalog):
						printerr("PORTRAIT ", old.id, " ", kept)
						return false
				else:
					var resolved: Dictionary = catalog.find(where, old.media, "image", false)
					if not Legacy.keep_source_page(where, old, resolved, stage) \
							or Legacy.keep_source_page(where, old, {}, stage) or Legacy.keep_source_page(where, changed, resolved, stage):
						printerr("BG ", old.id, " ", resolved)
						return false
				count += 1
			if count != 5 or not stage._sprite_nodes.is_empty() or var_to_bytes(stage.snapshot()) != before:
				return false
	var shown: Dictionary = stage._sprite_data
	print(scene, " retained ", count, " legacy writes, returned to ", shown.keys())
	return count == 5 and shown.keys() == ["1"] and shown["1"].asset.get("asset_key") == "OT:CHR.LPK/sak01.elg" \
			and shown["1"].asset.image_selection_request.site == pin.spare


func _kobato(stage, where: Dictionary, steps: Array) -> bool:
	var old_rows := {5968:[8,9,10,11,12,13], 8596:[17,18,19,20,21,22,23,24,25], 10420:[27], 10772:[31,32]}
	var checked := 0
	var moving := 0
	for action: Dictionary in program._scene(where.scene).values():
		var pc := int(action.origin_site.offset)
		if pc < 5916 or pc > 11244 or pc == 11140:
			continue
		var row := action.duplicate(true)
		where.step = row.id
		for op: Dictionary in row.operations:
			var bound := Program.Pictures.bind_operation(catalog, where.scene, row.origin_site, op)
			if not bound.ok:
				return false
			op.bindings = bound.bindings
		var result: Dictionary = await stage.apply_ot_approx(row, catalog, where, {"905":0, "914":0, "915":0})
		var live = stage._ot_approx_host
		if result.status != "ot_stage_approx_complete" or not live.error.is_empty():
			printerr("KOB transition ", row.id, result)
			return false
		if old_rows.has(pc) and live.transition.is_active():
			if _check_kobato(stage, where, steps, old_rows[pc]) != old_rows[pc].size():
				return false
			moving += 1
		for f in 60:
			live.tick(1.0/60.0)
		if not live._settle_transition() or not stage._sprite_nodes.is_empty():
			return false
		if old_rows.has(pc):
			checked += _check_kobato(stage, where, steps, old_rows[pc])
	print("KOB13(A) retained ", checked, " rows, including ", moving, " in-flight pages, next ",
		stage._background_data.asset.get("asset_key"))
	return checked == 18 and moving > 0 and stage._background_data.asset.get("asset_key") == "OT:PIC.LPK/ec28.elg"


func _check_kobato(stage, where: Dictionary, steps: Array, ids: Array) -> int:
	var count := 0
	var before := var_to_bytes(stage.snapshot())
	for step: Dictionary in steps:
		var start := "g08:ot_s04_12a:stage["
		if not step.id.begins_with(start):
			continue
		var index := int(step.id.trim_prefix(start).trim_suffix("]"))
		var old := step.merged({"epoch":where.epoch, "visit_id":where.visit_id})
		where.step = old.id
		if not index in ids:
			if CG.retain(where, old, stage, catalog):
				printerr("KOB unrelated page ", old.id)
				return -1
			continue
		var changed := old.duplicate(true)
		changed.args.rect[0] += 1
		if Original.retained(where, old, stage, catalog).get("status") != "ot_retained_original_cg" \
				or CG.retain(where, changed, stage, catalog) \
				or CG.retain(where.merged({"visit_id":"foreign"}, true), old, stage, catalog):
			printerr("KOB guard ", old.id)
			return -1
		count += 1
	if var_to_bytes(stage.snapshot()) != before:
		return -1
	return count
