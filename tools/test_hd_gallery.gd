extends SceneTree
## Check display candidates without opening restricted pictures. --with-art
## also decodes the all-ages PC backgrounds and, on a graphical runner,
## compares a grid of pixels, including the outermost scanlines, to source.
const Catalog := preload("res://formal/gallery_catalog.gd")
const Rating := preload("res://formal/age_rating.gd")
const Motion := preload("res://motion/events.gd")
const Paths := preload("res://formal/data_paths.gd")
const HD := preload("res://formal/hd_framing.gd")
const Frame := preload("res://formal/hd_frame.gd")
const Stage := preload("res://formal/presentation_stage.gd")
const Stills := preload("res://formal/hd_gallery.gd")
# Sorted original/HD sha pairs, checked against the six-source inventory.
const PAIRS := "b0315a3916a63b8f9c384565eb71fd4649fe377fcc799d6696642c82c95cfb4b"
const PACKS := {"OT":"OT:PIC.LPK/", "OTA":"ota:pic.lpk:", "OTR":"OTR:pic.lpk:", "Prelude":"Prelude:PIC.LPK/"}
var catalog := Catalog.new()
var rating := Rating.new()
var stills := Stills.new()
var stage := Stage.new()
var current: Texture2D
var failed := 0
var decoded := 0
var readbacks := 0
var pixels := 0
var worst := 0
var small := 0
var diagnostics := preload("hd_test_log.gd").new()


func _initialize() -> void:
	OS.add_logger(diagnostics)
	_run.call_deferred()


func _check(ok: bool, label: String) -> void:
	if not ok:
		failed += 1
		printerr("FAIL ", label)


func _allowed(row: Dictionary) -> bool:
	return rating.allows_gallery_entry(row.id, "picture") and catalog.available(row, {}, "cleared", Callable())


func texture(_asset: Dictionary) -> Texture2D:
	return current


func _run() -> void:
	if not catalog.configure(Paths.root()) or not rating.configure(Paths.root()):
		printerr("Missing gallery or rating data")
		quit(2)
		return
	var pairs := PackedStringArray()
	var still := {}
	var moving := {}
	var playable: Array[Dictionary] = []
	for row in catalog.rows():
		var candidate := stills.candidate(catalog, row)
		if not candidate.is_empty():
			_check(row.kind != "recall", "recall substitution")
			_check(catalog.present({"image":candidate}), "absent " + row.label)
			pairs.append(row.image.sha256 + "\t" + candidate.sha256 + "\n")
			var bucket := moving if Motion.gallery_capable(row) else still
			bucket[row.kind] = bucket.get(row.kind, 0) + 1
		if HD.preview(row).has_area() and _allowed(row):
			playable.append(row)
	pairs.sort()
	_check(playable.size() == 265, "PC backgrounds")
	_check("".join(pairs).sha256_text() == PAIRS, "gallery inventory")
	_check(still == {"background":286, "cg":410, "cutin":159}, "higher-resolution static images")
	_check(moving == {"background":4, "cg":195}, "motion ownership")
	print("HD gallery matches=", pairs.size(), " static=", still, " original motion=", moving,
			" available backgrounds=", playable.size())
	if "--with-art" in OS.get_cmdline_user_args():
		root.size = Frame.OUTPUT
		Frame.configure(root, Frame.WIDE)
		root.add_child(stage)
		Frame.fill(stage)
		await process_frame
		for row in playable:
			await _open(row)
		_check(decoded == playable.size() and decoded == 265, "background decoding")
		if DisplayServer.get_name() != "headless":
			_check(readbacks == decoded and pixels > 25000, "GPU coverage")
			_check(small == 8, "all native-size PC backgrounds")
			await _rapid_change(playable)
	stage.free()
	current = null
	preload("res://fast/art.gd").release()
	OS.remove_logger(diagnostics)
	_check(not diagnostics.failed, "runtime diagnostics")
	print("Gallery decoded=", decoded, " readbacks=", readbacks, " pixels=", pixels,
			" max delta=", worst, " interpolated=", small, " failures=", failed)
	quit(int(failed != 0))


func _open(row: Dictionary) -> void:
	var original := catalog.texture_for(row)
	if original == null:
		_check(false, "original " + row.label)
		return
	if row.label == "BG43":
		var denied := func(_row: Dictionary) -> bool: return false
		_check(stills.texture(catalog, row, original, denied) == null, "revoked")
		_check(stills.texture(catalog, row, null, _allowed) == null, "absent gallery file")
		var forged := row.duplicate(true)
		forged.visits.clear()
		_check(stills.candidate(catalog, forged).is_empty(), "changed visit list")
	current = original
	if not Motion.gallery_capable(row):
		var better := stills.texture(catalog, row, original, _allowed)
		if better != null:
			current = better
		elif not stills.candidate(catalog, row).is_empty():
			_check(false, "missing master " + row.label)
	var source := Vector2(row.image.size[0], row.image.size[1])
	var item := {"asset_key":PACKS[row.sources.front()] + row.label.to_lower() + ".elg",
			"geometry":{"native_size":row.image.size}}
	var args := {"canvas":[800,600], "rect":[0,0,source.x,source.y]}
	_check(stage._set_background(item, args, self), "projection " + row.label)
	decoded += 1
	if DisplayServer.get_name() == "headless":
		return
	var input := current.get_image()
	# A gallery original can share its size with a different source whose
	# story copy is larger (e.g. BG19C). Scope to the actual small set.
	var low: bool = row.label in ["BG01", "BG41", "BG41A", "BG44B", "BG72"] or (
			row.sources == ["Prelude"] and row.label in ["BG10B", "BG11B", "BG17"])
	if low:
		var deadline := Time.get_ticks_msec() + 10000
		while not stage._background.has_meta(HD.Sampling.READY) and Time.get_ticks_msec() < deadline:
			await process_frame
		var refined: Texture2D = stage._background.get_meta(HD.Sampling.READY) if stage._background.has_meta(HD.Sampling.READY) else null
		if refined == null:
			_check(false, "interpolation " + row.label)
			return
		small += 1
		var goal := Vector2i((source * 2.4).round())
		_check(stage._background.texture == current and Vector2i(refined.get_size()) == goal, "native ownership " + row.label)
		input.resize(goal.x,goal.y,Image.INTERPOLATE_LANCZOS)
		await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	var shown := root.get_texture().get_image()
	if shown == null or shown.get_size() != Frame.OUTPUT:
		_check(false, "output raster")
		return
	var box := HD.preview(row)
	var scale := Vector2(Frame.OUTPUT) / HD.GATE.size
	var first := (box.position - HD.GATE.position) * scale
	var factor := Vector2(input.get_size()) / (box.size * scale)
	var delta := 0
	for x in [0,1,37,239,240,241,503,959,960,1261,1679,1680,1681,1871,1918,1919]:
		for y in [0,1,83,271,539,722,928,1078,1079]:
			var point := (Vector2(x,y) + Vector2.ONE * 0.5 - first) * factor - Vector2.ONE * 0.5
			var expected := _linear(input, point)
			if expected.a8 < 255:
				continue
			var actual := shown.get_pixel(x,y)
			delta = maxi(delta, maxi(absi(actual.r8-expected.r8),
					maxi(absi(actual.g8-expected.g8), absi(actual.b8-expected.b8))))
			pixels += 1
	readbacks += 1
	worst = maxi(worst, delta)
	_check(delta <= 3, "%s sample error %d" % [row.label,delta])


func _linear(input: Image, uv: Vector2) -> Color:
	var limit := Vector2(input.get_size()) - Vector2.ONE
	var p := uv.clamp(Vector2.ZERO, limit)
	var a := Vector2i(p.floor())
	var b := Vector2i(p.ceil())
	var upper := input.get_pixel(a.x, a.y).lerp(input.get_pixel(b.x, a.y), p.x-a.x)
	var lower := input.get_pixel(a.x, b.y).lerp(input.get_pixel(b.x, b.y), p.x-a.x)
	return upper.lerp(lower, p.y-a.y)

func _rapid_change(rows: Array[Dictionary]) -> void:
	var images := {}
	for row in rows:
		if row.label in ["BG41","BG72"]:
			images[row.label] = catalog.texture_for(row)
	var a := {"asset_key":"OT:PIC.LPK/bg41.elg","geometry":{"native_size":[800,600]}}
	var b := {"asset_key":"OT:PIC.LPK/bg72.elg","geometry":{"native_size":[800,600]}}
	current = images.BG41
	stage._set_background(a, {}, self)
	await process_frame
	await process_frame
	current = images.BG72
	stage._set_background(b, {}, self)
	var snapshot := stage.snapshot()
	var orphan := TextureRect.new()
	orphan.texture = images.BG41
	stage.add_child(orphan)
	HD.sample(orphan, a, true)
	orphan.free()
	var deadline := Time.get_ticks_msec() + 10000
	while not stage._background.has_meta(HD.Sampling.READY) and Time.get_ticks_msec() < deadline:
		await process_frame
	var source := current.get_image()
	source.resize(1920,1440,Image.INTERPOLATE_LANCZOS)
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	var actual := root.get_texture().get_image()
	var expected := source.get_region(Rect2i(0,180,1920,1080))
	expected.convert(actual.get_format())
	_check(actual.compute_image_metrics(expected, false).max <= 1.0, "no stale result after rapid change")
	_check(snapshot == stage.snapshot(), "sampling never enters save data")
	Frame.configure(root, Frame.ORIGINAL)
	_check(not stage._background.has_meta(HD.Sampling.READY) and stage._background.texture == images.BG72,
			"native 4:3 immediately restored")
	Frame.configure(root, Frame.WIDE)
	await process_frame
	await process_frame
	Frame.configure(root, Frame.ORIGINAL)
	stage.clear()
	var service = root.get_meta(HD.Sampling.SERVICE)
	while (service._work >= 0 or not service._pending.is_empty()) and Time.get_ticks_msec() < deadline:
		await process_frame
	_check(service._work < 0 and service._pending.is_empty() and not stage._background.has_meta(HD.Sampling.READY),
			"retired work after clear")
