extends SceneTree
## Run with an isolated profile after import. Headless runs the geometry
## checks. A graphics driver also reads back each actual presentation pass.
## --with-art uses the admitted BG43 selection from the beta1 data library.
const Frame := preload("res://formal/hd_frame.gd")
const HD := preload("res://formal/hd_framing.gd")
const Paths := preload("res://formal/data_paths.gd")
const Output := preload("res://system/visual_options.gd")
const Stage := preload("res://formal/presentation_stage.gd")
const Adapter := preload("res://formal/ot_approx_transition_adapter.gd")
const Preview := preload("res://formal/otr_effect_preview.gd")
const Prelude := preload("res://formal/hd_prelude.gd")
const ADAPTERS := ["02", "03", "03fill", "buru01", "buru234", "p01", "p020304", "p04trans69", "p04zoom", "staff"]
const BOX := {"rect":[0, 0, 800, 600], "canvas":[800, 600]}
const KEY := "OT:PIC.LPK/bg43.elg"
var stage := Stage.new()
var picture: Texture2D
var reference: Image
var failures := 0
var checks := 0
var readbacks := 0
var pixels := false
var diagnostics := preload("hd_test_log.gd").new()


func _initialize() -> void:
	OS.add_logger(diagnostics)
	_run.call_deferred()


func _check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ", label)


# Stand-in for stage texture lookup. Only the chosen backdrop is supplied.
func texture(_descriptor: Dictionary, _options := {}) -> Texture2D:
	return picture


func pc_miy_source_pixels(_descriptor: Dictionary) -> Texture2D:
	return null


func pc_five_source_pixels(_descriptor: Dictionary) -> Texture2D:
	return null


func _load_picture() -> bool:
	if "--with-art" not in OS.get_cmdline_user_args():
		reference = Image.create_empty(1920, 1440, false, Image.FORMAT_RGBA8)
		for x in 12:
			for y in 9:
				reference.fill_rect(Rect2i(x*160, y*160, 160, 160), Color8(35+x*18, 67+y*20, 203))
		picture = ImageTexture.create_from_image(reference)
		return true
	var catalog = preload("res://formal/presentation_catalog.gd").open(Paths.root())
	var rows: Dictionary = catalog._pictures._scene_rows("OT", "s01_02a.sob")
	for row: Dictionary in rows.values():
		if row.request.use_id != 5090 or row.request.asset_key != KEY:
			continue
		var selection: Dictionary = catalog.picture_selection(row.request, {"original_site_admitted":true})
		picture = catalog.picture_selection_texture(selection)
		if picture == null or picture.get_size() != Vector2(1920, 1440):
			return false
		reference = picture.get_image()
		return reference != null
	return false


func _run() -> void:
	# A script or shader error must never be counted as a successful run.
	pixels = DisplayServer.get_name() != "headless"
	root.size = Frame.OUTPUT
	Frame.configure(root, Frame.WIDE)
	root.add_child(stage)
	Frame.fill(stage)
	await process_frame
	if not _load_picture():
		printerr("BG43 unavailable")
		quit(2)
		return
	var item := {"asset_key":KEY, "geometry":{"native_size":[800, 600]},
			"files":{"main":"fixture"}, "ot_unified_picture":true}
	_check(stage._set_background(item, BOX, self), "common stage")
	_check(stage.get_rect().is_equal_approx(Frame.BOUNDS), "wide frame")
	_check(stage.transition_raster_size(Vector2i(800,600),true) == Frame.OUTPUT, "wide raster")
	await _sample("OT")
	var legacy := {"asset_key":"ota:pic.lpk:bg88e.elg","geometry":{"raster_size":[1600,1200]}}
	stage._set_background(legacy,{"fit":"contain","canvas":[1920,1080],"asset_size":[1600,1200]},self)
	var projected := stage._background.get_rect()
	_check(projected.position.distance_to(Vector2(0,-160)) < 0.001 and
			projected.size.distance_to(Vector2(stage.size.x,1280)) < 0.001, "bitmap-only restore")
	await _sample("OTA-legacy")
	stage._set_background(item, BOX, self)
	var saved := stage.snapshot()
	Frame.configure(root, Frame.ORIGINAL)
	_check(stage.size == Frame.DESIGN and stage._background.get_rect().is_equal_approx(HD.safe(stage.size)), "4:3")
	_check(stage.snapshot() == saved, "unchanged original scene")
	Frame.configure(root, Frame.WIDE)
	_check(stage.snapshot() == saved, "unchanged wide scene")
	var protected := {"asset_key":"fixture", "geometry":{"native_size":[800,600]}}
	stage._set_background(protected, BOX, self)
	_check(stage._background.get_rect().is_equal_approx(HD.safe(stage.size)), "preserve CG")
	_check(stage._background.get_node("PictureMatte").visible, "CG frame")
	stage._set_background(item, BOX, self)
	_check(not stage._background.get_node("PictureMatte").visible, "clear former CG frame")
	await _sprites(item)
	_sprite_snapshot(item)
	await _pages(item)
	await _ota(item)
	await _prelude()
	_other_stages()
	stage.free()
	Frame.configure(root, Frame.ORIGINAL)
	Frame.configure(root, Frame.WIDE)
	_check(root.get_meta(Frame.KEY).changed.get_connections().is_empty(), "retired callbacks")
	await process_frame
	preload("res://fast/art.gd").release()
	if pixels:
		_check(readbacks == ADAPTERS.size() + 8, "all GPU passes read back")
	OS.remove_logger(diagnostics)
	_check(not diagnostics.failed, "runtime diagnostics")
	print("HD render checks=", checks, " readbacks=", readbacks, " failures=", failures)
	quit(int(failures != 0))


func _sample(label: String) -> void:
	if not pixels:
		return
	for tick in 3:
		await process_frame
	await RenderingServer.frame_post_draw
	var actual := root.get_texture().get_image()
	_check(actual != null and actual.get_size() == Frame.OUTPUT, label + " 1080p")
	if actual == null or actual.get_size() != Frame.OUTPUT:
		return
	var largest := 0
	var off := 0
	for x in [0, 1, 37, 121, 239, 240, 241, 397, 621, 828, 959, 1081, 1433, 1593, 1679, 1680, 1870, 1918, 1919]:
		for y in [0, 1, 78, 215, 317, 539, 671, 802, 959, 1078, 1079]:
			var a := actual.get_pixel(x, y)
			var b := reference.get_pixel(x, y+180)
			var delta := maxi(absi(a.r8-b.r8), maxi(absi(a.g8-b.g8), absi(a.b8-b.b8)))
			largest = maxi(largest, delta)
			if delta > 2:
				off += 1
	_check(off == 0, "%s pixels outside tolerance %d, max %d" % [label,off,largest])
	readbacks += 1
	print(label, " checked 209 pixels, max delta=", largest)
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--hd-shots=") and label in ["OT", "OTA", "OTR", "Prelude-p01"]:
			var path := arg.trim_prefix("--hd-shots=")
			_check(actual.save_png(path.path_join(label + ".png")) == OK, "write " + label)


func _sprites(item: Dictionary) -> void:
	var args := {"canvas":[800,600], "rect":[124,71,227,529], "clip_to_canvas":true, "slot":1}
	stage._show_sprite("stage.sprite", args, item, self)
	var node: TextureRect = stage._sprite_nodes["1"]
	var before := node.get_rect()
	stage._show_sprite("stage.sprite", {"canvas":[800,600], "operation":"chr_expr",
			"slot":1,"clip_to_canvas":true}, item, self)
	_check(node.get_rect().is_equal_approx(before), "expression alignment")
	Frame.configure(root, Frame.ORIGINAL)
	Frame.configure(root, Frame.WIDE)
	_check(node.get_rect().is_equal_approx(before), "sprite across aspects")
	args.rect[0] = -40
	stage._show_sprite("stage.sprite", args, item, self)
	_check(absf(node.material.get_shader_parameter("clip_bounds").x - stage.position.x) < 0.001,
			"release intersecting portrait")
	args.rect[0] = 800
	stage._show_sprite("stage.sprite", args, item, self)
	await _sample("OT-actor-exit")
	stage.clear()
	stage._set_background(item, BOX, self)


func _sprite_snapshot(item: Dictionary) -> void:
	# A genuine checkpoint uses the first value above 26 in float32.
	# Changing only the viewport must not change a bit in the source rect.
	var sample := Stage.new()
	root.add_child(sample)
	sample.set_paused(true)
	var saved_rect := [129.0, 26.000001907348633, 435.0, 574.0]
	var args := {"canvas":[800,600], "rect":saved_rect, "slot":"hero"}
	for view in [Vector2(1440,1080), Frame.BOUNDS.size, Frame.DESIGN]:
		sample.size = view
		sample._show_sprite("stage.sprite", args, item, self)
		_check(sample.snapshot().layers.hero.rect == saved_rect, "exact source rect " + str(view))
	sample._move_sprite("hero", {"canvas":[800,600], "position":[529,26], "duration_ms":1000}, true)
	var tween: Tween = sample._tweens.hero
	tween.custom_step(0.25)
	var quarter: Dictionary = sample.snapshot()
	_check(is_equal_approx(quarter.layers.hero.rect[0], 229.0), "unclipped 4:3 motion")
	sample.size = Frame.BOUNDS.size
	_check(sample.snapshot() == quarter, "in-flight motion across aspect change")
	tween.custom_step(1.0)
	var final: Dictionary = sample.snapshot().layers.hero
	_check(final.rect == [529.0,26.0,435.0,574.0] and not final.has("motion"), "wide motion destination")
	sample.free()


func _pages(item: Dictionary) -> void:
	var frame := {"background":{"asset":item,"args":BOX}, "layers":{}}
	var adapter := Adapter.new(stage)
	var page := adapter._prepare_page(frame, self)
	_check(not page.is_empty(), "OT prepared page")
	if page.is_empty():
		return
	stage._background.hide()
	adapter.overlay.texture = adapter._make_effect_page(page, self)
	adapter.overlay.show()
	await _sample("OT-transition")
	Frame.configure(root,Frame.ORIGINAL)
	adapter.layout()
	_check(adapter.effect_pages[0].viewport.size==Frame.CLASSIC, "OT original transition")
	_check(adapter.effect_pages[0].background.get_rect()==HD.NORMAL, "OT native page")
	Frame.configure(root,Frame.WIDE)
	adapter.layout()
	await _sample("OT-resized")
	adapter._clear_render()
	var empty := {"background":{}, "layers":{"1":{"asset":item,"rect":[0,0,800,600]}}}
	var cast := adapter._prepare_page(empty, self)
	if not cast.is_empty():
		adapter.overlay.texture = adapter._make_effect_page(cast, self)
		_check(adapter.effect_pages[0].viewport.has_node("SourceCast"), "OT cast without background")
	else:
		_check(false, "OT empty page")
	adapter._clear_render()
	adapter.overlay.free()
	var preview := Preview.new(stage)
	preview.overlay = stage._texture_node(stage)
	var next := frame.duplicate(true)
	next.background.asset = {"asset_key":"OTR:pic.lpk:bg43.elg"}
	var display := preview.prepare_display_page(next, self)
	_check(not display.is_empty(), "OTR prepared page")
	if not display.is_empty():
		preview.overlay.texture = preview.display_texture(display)
		preview.layout()
		await _sample("OTR")
		Frame.configure(root,Frame.ORIGINAL)
		preview.layout()
		_check(preview._display_targets[0].size==Frame.CLASSIC,"OTR original transition")
		Frame.configure(root,Frame.WIDE)
		preview.layout()
		await _sample("OTR-resized")
	preview.release_display_targets()
	preview.overlay.free()
	stage._background.show()


func _ota(item: Dictionary) -> void:
	var owner := preload("res://formal/ota_original_stage.gd").new(stage)
	owner._catalog = self
	owner._initialize_surface()
	owner._activate()
	var image := item.duplicate(true)
	image.asset_key = "ota:pic.lpk:bg43.elg"
	owner._set_background(owner._front, image)
	owner._present()
	_check(owner._targets[0].size == Frame.OUTPUT, "OTA composite")
	_check(not owner._cast[0].clip_contents, "OTA actor width")
	await _sample("OTA")
	var tall := image.duplicate(true)
	tall.asset_key = "ota:pic.lpk:bg19.elg"
	tall.geometry.native_size = [800,1200]
	owner._set_background(owner._front, tall)
	var bg: TextureRect = owner._backgrounds[owner._front]
	var moved: Dictionary = owner._place_background_origin(0,[0,300,0])
	_check(moved.ok and moved.native_size == [800.0,1200.0], "OTA logical camera")
	_check(bg.position.is_equal_approx(HD.backdrop(tall,Rect2(0,-300,800,1200)).position), "OTA projected op39")
	Frame.configure(root, Frame.ORIGINAL)
	_check(bg.position == Vector2(0,-300) and bg.scale == Vector2.ONE, "OTA restored op39")
	Frame.configure(root, Frame.WIDE)
	_check(bg.position.is_equal_approx(HD.backdrop(tall,Rect2(0,-300,800,1200)).position), "OTA resized op39")
	# The one-off op48 record uses the spare page and checks the source
	# dimensions before moving 200 source units down the vertical panorama.
	var spare: int = 1 - owner._front
	owner._set_background(spare,tall)
	var back: TextureRect = owner._backgrounds[spare]
	back.texture = ImageTexture.create_from_image(Image.create_empty(1600,2400,false,Image.FORMAT_RGB8))
	var jump: Dictionary = await owner._apply_scene_visual(1014,48,["+8",1],{"scene":"11_2a"},{})
	_check(jump.ok and back.position.is_equal_approx(HD.backdrop(tall,Rect2(0,-200,800,1200)).position), "OTA op48")
	owner._set_background(owner._front,image)
	owner._set_background(spare,image)
	_check_ota_effects(owner,bg,back)
	owner.clear()


func _check_ota_effects(owner, bg: TextureRect, back: TextureRect) -> void:
	var index: int = owner._front
	var start := bg.get_transform()
	var recipe: Dictionary = owner.StageOps.object_quake(107,[12,9,500,null,null,1,1,0],7)
	owner.StageOps.set_object_quake(owner._pages,index,recipe)
	for sign_value: int in [-1,1]:
		owner._pages[index].object_quake.offset = Vector2i(12,9)*sign_value
		owner._layout()
		var box := bg.get_transform() * Rect2(Vector2.ZERO,bg.size)
		box.position += Vector2(12,9)*sign_value
		_check(box.grow(0.002).encloses(HD.GATE),"OTA quake coverage")
	owner._pages[index].erase("object_quake")
	owner._layout()
	_check(start.is_equal_approx(bg.get_transform()),"OTA settle shake")
	_check(owner.StageZoom.apply(owner,0,45,["2",400,300,600,null,0],false).ok, "OTA continuous zoom")
	for frame in 42:
		owner.StageZoom.tick(owner,0.016)
		var box := bg.get_transform() * Rect2(Vector2.ZERO,bg.size)
		_check(box.grow(0.002).encloses(HD.GATE),"OTA zoom frame "+str(frame))
		if frame==0:
			_check(start.is_equal_approx(bg.get_transform()),"OTA zoom first pose")
	_check(owner._pages[index].zoom_crop==Rect2(200,150,400,300), "OTA zoom destination")
	var zoom := bg.get_transform()
	var snap: Dictionary = owner.snapshot()
	Frame.configure(root,Frame.ORIGINAL)
	_check(bg.scale == Vector2.ONE and bg.position == Vector2(-400,-300),"original zoom restoration")
	Frame.configure(root,Frame.WIDE)
	_check(bg.get_transform().is_equal_approx(zoom) and snap==owner.snapshot(), "unchanged zoom snapshot")
	_check(owner._background_cross.apply(owner,0,[500,3,0,null]).ok,"OTA cross")
	var peer: TextureRect = owner._background_cross._layers[index]
	_check(peer.get_transform().is_equal_approx(back.get_transform()),"OTA projected peer")
	Frame.configure(root,Frame.ORIGINAL)
	_check(peer.get_transform().is_equal_approx(back.get_transform()),"OTA original peer")
	Frame.configure(root,Frame.WIDE)
	owner._pages[index].erase("pan")
	owner._background_cross.paint(owner,index)
	owner._place_background_origin(0,[0,0,0])
	var path := [400,300,1,0,2,0,300,128,0,null,null]
	_check(owner._numeric.apply(owner,0,path,true).ok, "OTA numeric")
	var layer: TextureRect = owner._numeric._layers[index]
	_check(layer.get_transform().is_equal_approx(bg.get_transform()),"OTA initial numeric pose")
	owner._numeric.tick(owner,0.0)
	owner._numeric.tick(owner,0.31)
	_check(bg.get_transform().is_equal_approx(zoom),"OTA numeric final pose")
	owner._place_background_origin(0,[0,0,0])
	var points := ["(400,300,1) (400,300,2)",1,200,255,null,null,null]
	_check(owner._trail.apply(owner,0,points,false).ok, "OTA trail")
	owner._trail.tick(owner,0.0)
	owner._trail.tick(owner,0.1)
	_check((bg.get_transform()*Rect2(Vector2.ZERO,bg.size)).grow(0.001).encloses(HD.GATE),"OTA trail frame")
	owner._trail.tick(owner,0.11)
	_check(bg.get_transform().is_equal_approx(zoom),"OTA trail final pose")


func _prelude() -> void:
	stage.hide()
	for key: String in ADAPTERS:
		var shell: Control = load("res://candidate_stage_%s.gd" % key).new()
		root.add_child(shell)
		Frame.fill(shell)
		var index: int = shell.front
		shell.pages[index].background = {"texture":picture,"origin":Vector2.ZERO,
				"size":HD.PC,"asset_key":"Prelude:PIC.LPK/bg43.elg"}
		shell.pages[index].actors[1] = {"rank":0,"texture":picture,"position":Vector2(800,0),
				"size":Vector2(60,600),"alpha":255,"slot":1}
		shell.rerender(index)
		_check(shell.viewports[index].size == Frame.OUTPUT, key + " raster")
		_check(shell.page_nodes[index].has_node("SourceCast"), key + " cast")
		await _sample("Prelude-" + key)
		Frame.configure(root, Frame.ORIGINAL)
		_check(shell.page_nodes[index].clip_contents, key + " classic clip")
		Frame.configure(root, Frame.WIDE)
		_check(shell.page_nodes[index].has_node("SourceCast"), key + " restore cast")
		shell.free()
	stage.show()


func _other_stages() -> void:
	var otv := preload("res://formal/otv_full_stage_host.gd").new()
	stage.add_child(otv)
	otv.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	otv._entry = {"source":"fixture"}
	otv._update_page_rasters()
	_check(otv._display.get_rect() == otv._overlay.get_rect(), "PSV overlay")
	_check(otv._front.size == Vector2i(1920,1088), "PSV full source raster")
	_check(otv._overlay.get_rect().is_equal_approx(HD.device(stage.size)), "PSV crop")
	otv.free()
	var np := preload("res://formal/np_r10_presentation.gd").new()
	stage.add_child(np)
	np.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_check(np._canvas.position.length() < 0.001 and
			(np._canvas.size * np._canvas.scale).is_equal_approx(stage.size), "NP 16:9")
	np.free()
	var movie := preload("res://formal/presentation_movie.gd").new()
	stage.add_child(movie)
	movie.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	Output.fill_video = false
	_check(movie._video_bounds(HD.PC).is_equal_approx(HD.safe(stage.size)), "4:3 movie")
	_check(movie._video_bounds(Vector2(1280,720)).grow(0.001).encloses(Rect2(Vector2.ZERO,stage.size)), "wide movie")
	Output.fill_video = true
	var box := movie._video_bounds(HD.PC)
	_check(is_equal_approx(box.size.aspect(), HD.PC.aspect()) and
			box.grow(0.001).encloses(Rect2(Vector2.ZERO, stage.size)), "movie cover without stretch")
	Output.fill_video = false
	movie.free()
