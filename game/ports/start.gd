extends Control
## Portable exports mount one content root, then enter the same title scene as Windows.
const Paths := preload("res://formal/data_paths.gd")
const Install := preload("res://ports/data_install.gd")
const PROFILE := "user://portable.cfg"
const TITLE := "res://formal/title_startup.tscn"
const SETUP := "res://ports/setup_view.gd"
const INBOX := "导入分卷"
const PICKER_MARKER := "user://.wingless-volume-picker"

var _content := ""
var _view: Control
var _chooser: FileDialog
var _worker := Thread.new()
var _lock := Mutex.new()
var _cancel := false
var _done := 0
var _total := 0
var _verifying := false
var _pending := PackedStringArray()
var _starting := false
var _selecting := false


func _ready() -> void:
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	set_process(false)
	_content = OS.get_user_data_dir().path_join("content")
	_startup.call_deferred()


func _startup() -> void:
	var interrupted := OS.has_feature("android") and _take_picker_marker()
	if not Paths.argument_root().is_empty():
		_launch()
		return
	var select := "--choose-content" in OS.get_cmdline_user_args()
	if not select:
		var candidates := PackedStringArray()
		if not OS.has_feature("mobile"):
			var preferences := ConfigFile.new()
			if preferences.load(PROFILE) == OK:
				var stored: Variant = preferences.get_value("data", "directory", "")
				if stored is String and stored.is_absolute_path():
					candidates.append(stored)
			candidates.append(Paths.installed_content())
		for candidate in candidates:
			var valid := Install.installed(candidate) if candidate == _content else Install.existing_beta(candidate)
			if valid and Paths.select_content(candidate):
				_launch()
				return
		if Install.installed(_content) and Paths.select_content(_content):
			_launch()
			return
	if OS.has_feature("ios"):
		# Give Files and Finder a visible destination even on an empty first launch.
		_prepare_inbox()
	if not OS.has_feature("mobile") and get_window().mode == Window.MODE_WINDOWED:
		# Keep setup windowed for drag & drop. The title applies the real
		# display preferences once a data root has been selected.
		var setup := ConfigFile.new()
		setup.set_value("display", "windowed_size", get_window().size)
		get_window().content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
		get_window().content_scale_aspect = Window.CONTENT_SCALE_ASPECT_KEEP
		load("res://window_settings.gd").apply_startup_window(get_window(), setup)
	_view = load(SETUP).new()
	add_child(_view)
	_view.connect("choose_files", _pick_volumes)
	_view.connect("choose_folder", _pick_directory)
	_view.connect("cancel_import", _request_cancel)
	get_window().files_dropped.connect(_dropped)
	_refresh(Install.status(_content), interrupted)


func _launch() -> void:
	if _starting:
		return
	_starting = true
	Install.release_plan()
	var window := get_window()
	if window.files_dropped.is_connected(_dropped):
		window.files_dropped.disconnect(_dropped)
	if not window.has_node("WinglessBoot"):
		var boot: Node = load("res://fast/boot.gd").new()
		boot.name = "WinglessBoot"
		window.add_child(boot)
	if OS.has_feature("mobile") and not window.has_node("WinglessTouch"):
		var touch: Node = load("res://ports/touch.gd").new()
		touch.name = "WinglessTouch"
		window.add_child(touch)
	var result := get_tree().change_scene_to_file(TITLE)
	if result != OK:
		push_error("Wingless could not load the title scene (%d)." % result)
		get_tree().quit(2)


func _choose_folder(directory: String) -> void:
	if _busy() or OS.has_feature("mobile"):
		return
	var candidate := directory.simplify_path()
	if candidate.get_file() == Paths.DATA_DIRECTORY:
		candidate = candidate.get_base_dir()
	if not Install.has_files(candidate) or not Paths.select_content(candidate):
		_view.call("message", "没有找到完整的 beta1 数据，请选取包含 WinglessStory.wdb 的游戏目录。", true)
		return
	_remember(candidate)
	_launch.call_deferred()


func _pick_directory() -> void:
	_open_chooser(true)


static func _prepare_inbox() -> void:
	var documents := DirAccess.open("user://")
	if documents and not documents.is_link(INBOX) and not documents.dir_exists(INBOX) \
			and not documents.file_exists(INBOX):
		documents.make_dir(INBOX)


static func _document_volumes() -> PackedStringArray:
	var files := PackedStringArray()
	var documents := DirAccess.open("user://")
	if not documents:
		return files
	# Support both Finder's top level and the dedicated import folder.
	# Never recurse into content or saves. Players own the source volumes.
	for folder in ["", INBOX]:
		if folder != "" and (documents.is_link(folder) or not documents.dir_exists(folder)):
			continue
		var path := "user://" if folder == "" else "user://" + INBOX
		var dir := DirAccess.open(path)
		if dir:
			for name in dir.get_files():
				if name.get_extension().to_lower() == "wld" and not dir.is_link(name):
					files.append(path.path_join(name))
	return files


func _pick_volumes() -> void:
	if _busy():
		return
	if Install.is_ready(_content) and Paths.select_content(_content):
		_remember(_content)
		_launch.call_deferred()
		return
	if OS.has_feature("ios"):
		var files := _document_volumes()
		if not files.is_empty():
			_queue_volumes(files)
			return
	_open_chooser(false)


func _remember(directory: String) -> void:
	if not OS.has_feature("mobile"):
		var preferences := ConfigFile.new()
		preferences.set_value("data", "directory", directory)
		if preferences.save(PROFILE) != OK:
			push_warning("Could not remember the imported data for next launch.")


static func _take_picker_marker() -> bool:
	# A new Android process cannot receive the old FileDialog callback.
	# An empty directory records this once, without retaining a URI or name.
	return DirAccess.dir_exists_absolute(PICKER_MARKER) and DirAccess.remove_absolute(PICKER_MARKER) == OK


func _open_chooser(folder: bool) -> void:
	if _busy():
		return
	_selecting = true
	var title := "选择 beta1 游戏目录" if folder else "选择游戏数据分卷"
	if DisplayServer.has_feature(DisplayServer.FEATURE_NATIVE_DIALOG_FILE):
		var mode := DisplayServer.FILE_DIALOG_MODE_OPEN_DIR if folder else DisplayServer.FILE_DIALOG_MODE_OPEN_FILES
		# Android's document provider gives unknown extensions a generic MIME type.
		var filters := PackedStringArray() if folder or OS.has_feature("mobile") else PackedStringArray(["*.wld;Wingless"])
		if OS.has_feature("android") and not folder:
			DirAccess.make_dir_absolute(PICKER_MARKER)
		if DisplayServer.file_dialog_show(title, "", "", false, mode, filters, _picked.bind(folder)) == OK:
			return
		if OS.has_feature("android") and not folder:
			_take_picker_marker()
	if not is_instance_valid(_chooser):
		_chooser = FileDialog.new()
		_chooser.access = FileDialog.ACCESS_USERDATA if OS.has_feature("mobile") else FileDialog.ACCESS_FILESYSTEM
		if OS.has_feature("mobile"):
			_chooser.current_dir = "user://"
		_chooser.theme = preload("res://formal/ui/h12.gd").install_theme()
		_chooser.dir_selected.connect(func(path: String): _picked(true, PackedStringArray([path]), 0, true))
		_chooser.files_selected.connect(func(paths: PackedStringArray): _picked(true, paths, 0, false))
		_chooser.canceled.connect(func(): _selecting = false)
		add_child(_chooser)
	_chooser.title = title
	_chooser.file_mode = FileDialog.FILE_MODE_OPEN_DIR if folder else FileDialog.FILE_MODE_OPEN_FILES
	_chooser.filters = PackedStringArray() if folder else PackedStringArray(["*.wld;Wingless"])
	_chooser.popup_centered_ratio(0.85)


func _picked(ok: bool, paths: PackedStringArray, _filter: int, folder: bool) -> void:
	if OS.has_feature("android") and not folder:
		_take_picker_marker()
	_selecting = false
	if not ok or paths.is_empty():
		return
	if folder:
		_choose_folder(paths[0])
	else:
		_queue_volumes(paths)


func _dropped(paths: PackedStringArray) -> void:
	if paths.size() == 1 and DirAccess.dir_exists_absolute(paths[0]):
		_choose_folder(paths[0])
	else:
		_queue_volumes(paths)


func _busy() -> bool:
	return _worker.is_started() or _starting or _selecting


func _queue_volumes(paths: PackedStringArray) -> void:
	if _busy() or paths.is_empty():
		return
	_pending = paths.duplicate()
	_next(paths.size() > 1)


func _next(sort_first := false) -> void:
	_lock.lock()
	_cancel = false
	_done = 0
	_total = 0
	_verifying = false
	_lock.unlock()
	var result := _worker.start(_install.bind(_pending.duplicate(), sort_first))
	if result != OK:
		_pending.clear()
		_view.call("message", "无法启动导入，请关闭其他程序后重试。", true)
		return
	_view.call("set_busy", true)
	set_process(true)


func _install(paths: PackedStringArray, sort_first: bool) -> Dictionary:
	if sort_first:
		paths = Install.ordered(paths, _content)
		if paths.is_empty():
			var info := Install.status(_content)
			if not info.ok or info.ready:
				return info
			info.ok = false
			info.error = "请选择从 %s 开始的连续分卷，并确认文件没有重复。" % info.next_file
			return info
	var result := Install.new().install(paths[0], _content, _record, _record.bind(true))
	result.pending = paths.slice(1)
	return result


func _record(done: int, total: int, verifying := false) -> bool:
	_lock.lock()
	# Progress for all volumes can exceed a signed 32-bit component.
	_done = done
	_total = total
	_verifying = verifying
	var proceed := not _cancel
	_lock.unlock()
	return proceed


func _request_cancel() -> void:
	_pending.clear()
	_lock.lock()
	_cancel = true
	_lock.unlock()


func _process(_delta: float) -> void:
	_lock.lock()
	var done := _done
	var total := _total
	var verifying := _verifying
	var cancelled := _cancel
	_lock.unlock()
	_view.call("report", done, total, verifying)
	if _worker.is_alive():
		return
	var result: Variant = _worker.wait_to_finish()
	set_process(false)
	_view.call("set_busy", false)
	if not result is Dictionary:
		_pending.clear()
		_view.call("message", "导入中断。已完成的分卷可以继续使用。", true)
		return
	_refresh(result)
	_pending = PackedStringArray() if cancelled else result.get("pending", PackedStringArray())
	if result.ready:
		_pending.clear()
		if Paths.select_content(_content):
			_remember(_content)
			_launch.call_deferred()
		else:
			_view.call("message", "数据目录无法使用，请重新检查文件。", true)
	elif not result.ok:
		_pending.clear()
	elif not _pending.is_empty():
		_next()


func _refresh(info: Dictionary, interrupted := false) -> void:
	_view.call("refresh", info)
	if not info.ok:
		_view.call("message", info.error, true)
	elif interrupted and not info.ready and not info.next_file.is_empty():
		_view.call("message", "文件选择已中断，请重新选择  " + info.next_file)


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_GO_BACK_REQUEST and not _starting:
		if _worker.is_started():
			_request_cancel()
		elif not _selecting:
			get_tree().quit()
	elif what == NOTIFICATION_APPLICATION_PAUSED and _worker.is_started():
		_request_cancel()


func _exit_tree() -> void:
	if _worker.is_started():
		_request_cancel()
		_worker.wait_to_finish()
