extends SceneTree
## Exercise the real OTV and Prelude stages in isolation, without playing
## audio or advancing story state. Requires a graphics driver and beta1 art.
const HD := preload("res://formal/hd_framing.gd")
const Paths := preload("res://formal/data_paths.gd")
const Catalog := preload("res://formal/presentation_catalog.gd")
const OTV := preload("res://formal/otv_route_owner.gd")
const Rating := preload("res://formal/age_rating.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Shell := preload("res://prelude_full_flow_shell.gd")
const PreludePictures := preload("res://formal/prelude_original_pictures.gd")
const PreludeMark := preload("res://formal/prelude_chapter_bookmark.gd")
const REGISTRY := "resource-review/full-flow-shell-next/registry.json"

var diagnostics := preload("hd_test_log.gd").new()
var rating := Rating.new()
var shots := ""
var failures := 0
var otv_count := 0
var prelude_count := 0
var paper_count := 0


func _initialize() -> void:
	OS.add_logger(diagnostics)
	_run.call_deferred()


func _check(ok: bool, label: String) -> bool:
	if not ok:
		failures += 1
		printerr("FAIL ", label)
	return ok


func _run() -> void:
	if DisplayServer.get_name() == "headless":
		printerr("Requires a graphics driver")
		quit(2)
		return
	for arg: String in OS.get_cmdline_user_args():
		if arg.begins_with("--hd-shots="):
			shots = arg.trim_prefix("--hd-shots=")
	root.size = HD.Frame.OUTPUT
	HD.Frame.configure(root, HD.Frame.WIDE)
	await process_frame
	var data := Paths.root()
	var catalog = Catalog.open(data)
	if _check(rating.configure(data) and catalog.picture_library_status() == "active", "data"):
		await _otv(data, catalog)
		await _prelude(data, catalog)
	Catalog.FastArt.release()
	await process_frame
	_check(otv_count == 39, "OTV coverage")
	_check(prelude_count == 46 and paper_count == 1, "Prelude coverage")
	OS.remove_logger(diagnostics)
	_check(not diagnostics.failed, "runtime")
	print("HD source readbacks OTV=", otv_count, " Prelude=", prelude_count, " failures=", failures)
	quit(int(failures > 0))


func _frame(label: String, save: bool) -> Image:
	for tick in 3:
		await process_frame
	await RenderingServer.frame_post_draw
	var frame := root.get_texture().get_image()
	if not _check(frame != null and frame.get_size() == HD.Frame.OUTPUT, label + " raster"):
		return null
	if save and not shots.is_empty():
		_check(frame.save_png(shots.path_join(label + ".png")) == OK, label + " capture")
	frame.convert(Image.FORMAT_RGB8)
	return frame


func _otv(data: String, catalog) -> void:
	var stage := OTV.Stage.new()
	root.add_child(stage)
	HD.Frame.fill(stage)
	if not _check(stage.configure_full(data.path_join(OTV.STAGE_FILE), OTV.STAGE_SHA,
			data.path_join(OTV.ACTORS_FILE), OTV.ACTORS_SHA,
			data.path_join(OTV.ROUTE_FILE), OTV.ROUTE_SHA, catalog), "OTV setup"):
		stage.free()
		return
	stage.show()
	var seen := {}
	for scene: String in stage._scenes:
		if rating.chapter_locked("OTV:" + scene):
			continue
		for task: Dictionary in stage._scenes[scene].rows:
			if task.kind not in ["SpriteBG", "SpriteBS"]:
				continue
			for binding: Dictionary in task.bindings:
				var key: String = binding.asset_key
				if binding.role not in ["stage-background", "staged-picture"] or key in seen:
					continue
				if not key.begins_with("CG.cpk::BG") or not key.substr(10, 1).is_valid_int() \
						or rating.gallery_asset_locked(key):
					continue
				seen[key] = true
				var texture: Texture2D = stage._tex(binding, task, scene)
				if not _check(texture != null, key + " verified art"):
					continue
				# Inspect each distinct background by itself on the visible page.
				stage._entry = {"scene":scene}
				stage._update_page_rasters()
				var item := stage._new_sprite(task, binding, texture, stage._front, false)
				var label := key.trim_prefix("CG.cpk::").trim_suffix(".png")
				var frame := await _frame(label, label == "BG43")
				var full := stage._front.get_texture().get_image()
				if frame != null and _check(full.get_size() == Vector2i(1920, 1088), label + " source"):
					var crop := full.get_region(Rect2i(0, 4, 1920, 1080))
					crop.convert(Image.FORMAT_RGB8)
					_check(frame.get_data() == crop.get_data(), label + " device crop")
					_check(_has_detail(frame), label + " empty page")
					otv_count += 1
				item.node.free()
	stage.free()


func _has_detail(frame: Image) -> bool:
	var corner := frame.get_pixel(0, 0)
	for x in range(32, 1920, 64):
		for y in range(32, 1080, 64):
			if frame.get_pixel(x, y) != corner:
				return true
	return false


func _prelude(data: String, catalog) -> void:
	var menu := Menu.new()
	var pictures := PreludePictures.new()
	var shell := Shell.new()
	var folder := data.get_base_dir().path_join("prelude-source")
	if not _check(menu.configure(Paths.flow_dir(), data.path_join("prelude-chapters")) \
			and pictures.configure(data, catalog) and shell.configure(folder, folder.path_join(REGISTRY)),
			"Prelude setup"):
		return
	var dir := menu._directory
	for id: String in menu._bookmarks._entries:
		if not id.begins_with("Prelude:") or rating.chapter_locked(id):
			continue
		var ticket := menu._bookmarks.resolve(id, dir.chapters[id], dir.picture_sources.get(id, ""))
		if not ticket.has("prelude_checkpoint") or rating.prelude_bookmark_locked(ticket.prelude_checkpoint):
			continue
		var checkpoint: Dictionary = ticket.prelude_checkpoint
		var scene: String = checkpoint.reference.scene
		if not _check(shell.register(scene).get("ok") == true, scene + " registration"):
			continue
		var stage = shell.new_checkpoint_stage()
		if not _check(is_instance_valid(stage), scene + " adapter"):
			continue
		var ctx := {"epoch":"audit", "visit_id":id, "operation_id":"audit/layout"}
		var pages := PreludeMark.prepare_stage(checkpoint.stage, pictures, ctx)
		root.add_child(stage)
		HD.Frame.fill(stage)
		if _check(PreludeMark.apply_stage(checkpoint.stage, pages, stage), scene + " projection"):
			if checkpoint.stage.has("paper_quake"):
				await _paper_shake(stage, scene)
			var frame := await _frame(scene, scene in ["p01_01b.sob", "p02_01d.sob"])
			var page: SubViewport = stage.viewports[stage.front]
			var bg: Dictionary = pages[stage.front].background
			if frame != null:
				_check(page.size == HD.Frame.OUTPUT, scene + " page")
				var image := page.get_texture().get_image()
				image.convert(Image.FORMAT_RGB8)
				_check(frame.get_data() == image.get_data(), scene + " visible page")
				if not HD.family(HD.key(bg)).is_empty():
					_check(_has_detail(frame), scene + " empty background")
				prelude_count += 1
		stage.free()


# A saved paper effect shakes the complete page for 500 ms. Sample the
# first positive peak and the settled image, independent of rendering speed.
func _paper_shake(stage, scene: String) -> void:
	if not _check(not stage.quake.is_empty(), scene + " paper quake"):
		return
	stage.set_process(false)
	var start := float(stage.quake.start)
	stage.clock_ms = start + 500.0 / 28.0
	stage._update_transition()
	var peak := await _frame(scene + "-peak", false)
	var page: SubViewport = stage.viewports[stage.front]
	if peak != null and page.size == HD.Frame.OUTPUT:
		# 30 authored units at 1080 / 600 = 54 physical pixels on each axis.
		var moved := peak.get_region(Rect2i(54, 54, 1866, 1026))
		var image := page.get_texture().get_image().get_region(Rect2i(0, 0, 1866, 1026))
		image.convert(Image.FORMAT_RGB8)
		_check(moved.get_data() == image.get_data(), scene + " shake offset")
		paper_count += 1
	stage.clock_ms = start + 500.0
	stage._update_transition()
	_check(stage.quake.is_empty() and stage.displays[stage.front].position.is_zero_approx(),
			scene + " shake recovery")
