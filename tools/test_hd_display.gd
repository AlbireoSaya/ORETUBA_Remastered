extends SceneTree
## Size migration, pixel mapping and change notifications. Never opens an
## existing user profile. Run on a desktop at least 1280 x 720 for GUI checks.
const Frame := preload("res://formal/hd_frame.gd")
const Settings := preload("res://window_settings.gd")
var failures := 0
var checks := 0


func _initialize() -> void:
	_run.call_deferred()


func _check(ok: bool, description: String) -> void:
	checks += 1
	if not ok:
		printerr("FAIL ",description)
		failures += 1


func _profile(size: Vector2i, aspect: String) -> ConfigFile:
	var settings := ConfigFile.new()
	settings.set_value("display","windowed_size",size)
	settings.set_value("display","fullscreen",false)
	settings.set_value("formal_ui","aspect",aspect)
	return settings


func _run() -> void:
	var log := preload("hd_test_log.gd").new()
	OS.add_logger(log)
	var screen := DisplayServer.screen_get_size() if DisplayServer.get_name()!="headless" else Frame.OUTPUT
	var wide_frame := ColorRect.new()
	wide_frame.color=Color(0.125,0.375,0.625,1)
	Frame.fill(wide_frame)
	root.add_child(wide_frame)
	var other := Control.new()
	root.add_child(other)
	Frame.fill(other)
	Frame.fill(other)
	var initial := Settings.apply_startup_window(root,ConfigFile.new())
	for n in 3: await process_frame
	print("Screen ",screen," startup ",root.size," windowed ",initial," viewport ",root.content_scale_size)
	_check(root.content_scale_size==Frame.OUTPUT and Frame.is_wide(other),"default output")
	_check(wide_frame.get_rect().is_equal_approx(Frame.BOUNDS) and other.get_rect().is_equal_approx(Frame.BOUNDS),"watch before and after entry")
	_check(Settings._fit_area(Frame.OUTPUT,Vector2i(1366,728))==Vector2i(1280,720),"smaller display 16:9")
	_check(Settings._fit_area(Frame.CLASSIC,Vector2i(1366,728))==Vector2i(968,726),"smaller display 4:3")
	_check(Settings._fit_area(Vector2i(931,561),Vector2i(1366,728))==Vector2i(931,561),"custom size")
	_check(Settings._fit_area(Vector2i(0,0),Vector2i(640,480))==Settings.MINIMUM_SIZE,"minimum size")
	for old: String in ["保持原比例","适应屏幕"]:
		var settings := _profile(Frame.CLASSIC,old)
		var before := settings.encode_to_text()
		Settings.apply_startup_window(root,settings)
		_check(Frame.is_wide(other) and root.content_scale_size==Frame.OUTPUT and settings.encode_to_text()==before, "legacy stock size")
		var updated := Settings.apply_startup_window(root,_profile(Vector2i(1280,960),old))
		_check(updated==Settings._fit_window(root,Vector2i(1280,720)), "legacy small client")
		var custom := Settings.apply_startup_window(root,_profile(Vector2i(1010,636),old))
		_check(custom==Settings._fit_window(root,Vector2i(1010,636)),"legacy freeform")
	var original := Settings.apply_startup_window(root,_profile(Vector2i(960,720),Frame.ORIGINAL))
	_check(not Frame.is_wide(other) and root.content_scale_size==Frame.CLASSIC,"keep original selection")
	_check(original==Settings._fit_window(root,Vector2i(960,720)),"classic window size")
	_check(wide_frame.size==Frame.DESIGN and wide_frame.position.is_zero_approx(),"classic paper")
	root.remove_child(other)
	Frame.configure(root,Frame.WIDE)
	_check(other.size==Frame.DESIGN,"detached observer")
	root.add_child(other)
	_check(other.get_rect().is_equal_approx(Frame.BOUNDS),"reattached observer")
	other.free()
	var point_a := root.global_canvas_transform * Frame.BOUNDS.position
	var point_b := root.global_canvas_transform * Frame.BOUNDS.end
	_check(point_a.length()<0.001 and point_b.distance_to(Vector2(Frame.OUTPUT))<0.001,"client corners")
	for i in 10:
		Frame.configure(root,Frame.ORIGINAL)
		Frame.configure(root,Frame.WIDE)
	_check(wide_frame.get_rect().is_equal_approx(Frame.BOUNDS),"no layout drift")
	if DisplayServer.get_name()!="headless":
		if OS.get_name() == "Windows":
			Settings._apply_window_mode(root,true,Settings.DEFAULT_SIZE)
			for tick in 4: await process_frame
			await RenderingServer.frame_post_draw
			_check(root.mode == Window.MODE_EXCLUSIVE_FULLSCREEN and root.size == screen,
					"Win32 fullscreen unexpanded GL surface")
			Settings._apply_window_mode(root,false,Settings.DEFAULT_SIZE)
			for tick in 4: await process_frame
			_check(root.mode == Window.MODE_WINDOWED and root.size == Settings.DEFAULT_SIZE,
					"restore Win32 window")
		for preset: Vector2i in Settings.PRESET_SIZES:
			if preset!=Settings._fit_window(root,preset) or preset.x*9!=preset.y*16: continue
			Settings._apply_window_mode(root,false,preset)
			for tick in 3: await process_frame
			await RenderingServer.frame_post_draw
			var frame := root.get_texture().get_image()
			_check(frame.get_size()==preset,"client "+str(preset))
			for where: Vector2i in [Vector2i.ZERO,Vector2i(preset.x-1,0),Vector2i(0,preset.y-1),preset-Vector2i.ONE]:
				var color := frame.get_pixelv(where)
				_check(color.b>0.49 and color.g>0.29,"clear edge "+str([preset,where]))
			print("Rendered ",preset," density ",Frame.density(wide_frame))
	var notice := preload("res://formal/ui/h12_notice.gd").new()
	root.add_child(notice)
	for text in ["已切换到全通进度。","存档已保存。","画面设置已更新。".repeat(12)]:
		notice.present(text,[],false,"")
		await process_frame
		_check(notice.get_visible_line_count()==notice.get_line_count() and notice.get_line_count()>0, "visible notification")
	notice.free()
	await _movies()
	wide_frame.free()
	OS.remove_logger(log)
	_check(not log.failed,"display diagnostics")
	print("HD display checks=",checks," failures=",failures)
	quit(int(failures!=0))

func _movies() -> void:
	var base := Control.new()
	base.size = Frame.DESIGN
	root.add_child(base)
	var feature := preload("res://formal/ui/ending/film.gd").new()
	base.add_child(feature)
	feature.set_process(false)
	feature._own_player = true
	feature._controls()
	for mode in [Frame.WIDE, Frame.ORIGINAL, Frame.WIDE]:
		Frame.configure(root, mode)
		var view := Frame.bounds(base)
		_check(is_equal_approx(feature._bar.position.x, view.position.x) and
				is_equal_approx(feature._bar.size.x, view.size.x), "movie toolbar")
		_check(is_equal_approx(feature._progress.get_rect().end.x + 11.0, feature._duration.position.x)
				and is_equal_approx(feature._bar.size.x - feature._mute_button.position.x, 85.0), "movie seek bar")
		_check(is_equal_approx(view.end.x - feature._top.get_rect().end.x, 27.0), "movie return")
	feature.free()
	if "--with-art" in OS.get_cmdline_user_args():
		var photo := preload("res://formal/ui/ending/photo.gd").new()
		base.add_child(photo)
		for key in ["normal", "bad", "after"]:
			photo.present(key, true)
			await process_frame
			_check(not photo._error and photo.get_node("Original").get_rect().is_equal_approx(Frame.BOUNDS), "ending " + key)
		Frame.configure(root, Frame.ORIGINAL)
		_check(photo.get_node("Original").size == Frame.DESIGN, "original ending")
		photo.free()
		Frame.configure(root, Frame.WIDE)
		var missing := preload("res://formal/ui/ending/film.gd").new()
		base.add_child(missing)
		# Unknown feature exercises failure and cancellation without playing
		# a movie, writing a history flag or requiring an installed decoder.
		_missing_movie(missing)
		await process_frame
		_check(missing._failed and missing._bar.get_child(0).get_rect().is_equal_approx(Frame.BOUNDS), "movie error plate")
		_check(missing._decoder.get_rect().is_equal_approx(Frame.BOUNDS), "gallery movie owner")
		Frame.configure(root, Frame.ORIGINAL)
		_check(missing._decoder.size == Frame.DESIGN, "gallery movie owner 4:3")
		missing._back_to_list()
		_check(missing.back_requested and not missing._failed, "gallery movie return")
		missing.retire()
		await process_frame
		Frame.configure(root, Frame.WIDE)
	base.free()


func _missing_movie(feature: Control) -> void:
	var result: Dictionary = await feature.run("hd-missing-test", {})
	_check(result.get("state") == "cancelled" and not result.get("did_start", true), "failed movie receipt")
