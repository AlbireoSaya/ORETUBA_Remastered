extends "res://ports/start.gd"
## Only embedded in the QA app built by test_device_kit.py. No game scenes are opened.
const H := preload("res://formal/ui/h12.gd")
const Domain := preload("res://formal/progress_domain.gd")
const Receipt := preload("res://formal/profile_progress_receipt.gd")
const FILE := "user://formal-saves/device-qa.data"
const FORMAT := 0x54455354
const LIMIT := 8192
var _automatic := false
var _report: Dictionary = {}
var _panel: Control
var _menu_status: Label
var _export_status: Label


func _startup() -> void:
	if not OS.has_feature("wingless_device_qa") \
			or ProjectSettings.get_setting("application/config/name") != "Wingless QA" \
			or ProjectSettings.get_setting("application/config/custom_user_dir_name") != "Wingless/DeviceQA" \
			or not Paths.argument_root().is_empty():
		push_error("QA requires an isolated device kit")
		get_tree().quit(2)
		return
	var volumes := ""
	for option in OS.get_cmdline_user_args():
		if not OS.has_feature("mobile") and option.begins_with("--qa-volumes="):
			volumes = option.trim_prefix("--qa-volumes=")
	_automatic = "--qa-exit" in OS.get_cmdline_user_args()
	if _automatic:
		get_tree().create_timer(90).timeout.connect(func():
			printerr("DEVICE-QA timeout")
			get_tree().quit(1))
	super._startup()
	if not _starting and is_instance_valid(_view) and volumes.is_absolute_path():
		var paths := PackedStringArray()
		for i in [3, 1, 2]:
			paths.append(volumes.path_join("QA-Wingless-%03d.wld" % i))
		_queue_volumes(paths)


func _launch() -> void:
	if _starting:
		return
	_starting = true
	if get_window().files_dropped.is_connected(_dropped):
		get_window().files_dropped.disconnect(_dropped)
	if is_instance_valid(_view):
		_view.queue_free()
	if OS.has_feature("mobile"):
		var touch: Node = load("res://ports/touch.gd").new()
		touch.name = "WinglessTouch"
		get_window().add_child(touch)
	_check.call_deferred()


func _verify_data() -> bool:
	if not Install.installed(_content) or not Install.is_ready(_content):
		return false
	var count := 0
	for entries: Array in Install._plan().volumes:
		for row: Array in entries:
			if FileAccess.get_sha256(_content.path_join(row[0])) != row[2]:
				return false
			count += 1
	return count == 17


func _check_pixels() -> bool:
	var image := Image.create(83, 67, false, Image.FORMAT_RGBA8)
	image.fill(Color("#7bb6ea"))
	image.fill_rect(Rect2i(14, 7, 46, 44), Color("#183673"))
	var box := Rect2i(3, 1, 79, 64)
	var reference := image.get_region(box)
	reference.resize(110, 51, Image.INTERPOLATE_BILINEAR)
	var actual := preload("res://fast/scale.gd").sample(image, box, Vector2i(110, 51))
	return actual != null and actual.get_data() == reference.get_data()


func _check_save(first: bool) -> bool:
	var payload := "Wingless QA / 本机存档".to_utf8_buffer()
	var lease := Domain.acquire_write_lease(Domain.PERSONAL_ROOT)
	if lease.is_empty():
		return false
	var good := Domain.acquire_write_lease(Domain.PERSONAL_ROOT).is_empty()
	if first:
		good = good and Receipt.write_authenticated(FILE, payload, FORMAT, LIMIT)
	good = good and Receipt.read_authenticated(FILE, FORMAT, LIMIT) == payload
	Domain.release_write_lease(lease)
	return good


func _result(y: int, title: String, ok: bool, detail: String) -> void:
	H.label(self, title, Rect2(122, y, 212, 58), 29, H.DEEP)
	H.label(self, "通过" if ok else "失败", Rect2(358, y, 110, 58), 28,
		Color("#006a59") if ok else Color("#a23742"))
	H.label(self, detail, Rect2(487, y, 700, 58), 26, H.MUTED)


func _check() -> void:
	theme = H.GAME_THEME
	var paper := ColorRect.new()
	paper.color = Color("#f5fbff")
	paper.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(paper)
	paper.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	H.label(self, "Wingless QA   /   设备自检", Rect2(122, 48, 1036, 75), 47, H.INK)
	var arch := Engine.get_architecture_name()
	H.label(self, OS.get_name() + "   " + arch, Rect2(122, 122, 1036, 49), 25, H.MUTED)
	var first := not FileAccess.file_exists(FILE)
	_report = {"platform":OS.get_name(), "arch":arch, "first":first, "import":_verify_data(),
		"raster":_check_pixels(), "save":_check_save(first)}
	_result(197, "导入校验", _report["import"], "3 份分卷，17 个测试文件")
	_result(257, "图像扩展", _report.raster, "原生裁剪缩放与引擎输出比对")
	_result(317, "模拟存档", _report.save, "首次写入及回读" if first else "重新启动后读档")
	var decoder := "WinglessAppleVideo" if OS.has_feature("ios") or OS.has_feature("macos") else "FFmpegVideoStream"
	var receipt := {}
	if _report["import"]:
		var movie: Control = load("res://formal/presentation_movie.gd").new()
		add_child(movie)
		H.rect(movie, 122, 397, 480, 288)
		receipt = await movie.play_file(_content.path_join("formal_data/设备测试.mp4"), {}, {})
		movie.queue_free()
	_report.decoder = receipt.get("decoder", "")
	_report.frames = receipt.get("texture_submissions", 0)
	_report.video = receipt.get("state") == "ended" and receipt.get("did_start", false) \
		and receipt.get("released", false) and receipt.get("input_released", false) \
		and receipt.get("raster_width") == 160 and receipt.get("raster_height") == 96 \
		and _report.decoder == decoder and _report.frames > 1
	_result(377, "静音短片", _report.video, "%s  /  画面提交 %d 次" % [decoder, _report.frames])
	_report.ok = _report["import"] and _report.raster and _report.save and _report.video
	print("DEVICE-QA ", JSON.stringify(_report))
	if _automatic:
		get_tree().quit(0 if _report.ok else 1)
		return
	_controls(first)


func _controls(first: bool) -> void:
	H.label(self, "手动检查", Rect2(122, 478, 1036, 62), 34, H.INK)
	var menu := OptionButton.new()
	add_child(menu)
	H.rect(menu, 122, 557, 462, 92)
	H.font(menu, 30)
	menu.get_popup().add_theme_font_size_override("font_size", 30)
	menu.add_item("打开下拉菜单")
	menu.add_item("选取这一行")
	menu.item_selected.connect(func(index: int):
		_menu_status.text = "菜单选择通过" if index == 1 else "请点选第二行"
		print("DEVICE-MENU ", index))
	_menu_status = H.label(self, "请点选第二行", Rect2(122, 666, 462, 58), 25, H.DEEP)
	var export_button := Button.new()
	add_child(export_button)
	export_button.text = "导出测试截图"
	H.rect(export_button, 638, 557, 488, 92)
	H.font(export_button, 30)
	export_button.pressed.connect(_show_panel)
	_export_status = H.label(self, "请保存蓝色样图", Rect2(638, 666, 488, 58), 25, H.DEEP)
	var note := "请结束自检程序，再次启动，检查存档能否读取。" if first else "仅测试合成数据，实机还需核对正式资源。"
	H.label(self, note, Rect2(122, 810, 1080, 62), 27, H.MUTED)


func _unhandled_input(event: InputEvent) -> void:
	if is_instance_valid(_panel) and _panel.visible and event.is_action_pressed("ui_cancel"):
		_panel.cancel()
		get_viewport().set_input_as_handled()


func _show_panel() -> void:
	if not is_instance_valid(_panel):
		_panel = load("res://dialogue/screenshot_panel.gd").new()
		if not OS.has_feature("mobile"):
			_panel.set("_pictures_directory", func(): return OS.get_user_data_dir().path_join("Screenshots"))
		_panel.connect("closed", _panel.close)
		_panel.connect("saved", func(path: String):
			var ok := path.begins_with("content://") if OS.has_feature("android") else FileAccess.file_exists(path)
			_export_status.text = "截图已保存" if ok else "截图导出失败"
			print("DEVICE-EXPORT ", ok))
		add_child(_panel)
	var sample := Image.create(128, 96, false, Image.FORMAT_RGB8)
	sample.fill(Color("#7bb6ea"))
	sample.fill_rect(Rect2i(16, 16, 96, 64), Color("#183673"))
	_panel.present(sample)
