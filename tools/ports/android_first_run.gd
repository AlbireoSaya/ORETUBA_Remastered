extends "res://ports/start.gd"
## Installed as ports/android_bundle.gd in the small Android launcher only.
## Keep a single worker for the current download, copy and optional final check.
const Fetch := preload("res://ports/android_fetch.gd")
const H := preload("res://formal/ui/h12.gd")
const LEFT := 96
const WIDTH := 1088
const NOTE := "请保持游戏在前台。安装完成后将自动进入游戏。"
const INVALID_PLAN := "安装清单不完整，请更新应用后重试。"
const LOW_SPACE := "可用空间不足，请腾出空间后重试。"
const UNKNOWN_SPACE := "无法确认可用空间，请检查设备存储后重试。"
const RESERVE := 16 * Install.BLOCK
# The builder pins just these hashes so offline startup never needs to parse the plan.
const COMMITTED_PARTS := []

enum Step { DOWNLOAD, INSTALL, VERIFY }

var _parts: Array = []
var _index := 0
var _bytes_before := 0
var _bytes_all := 0
var _step := Step.DOWNLOAD
var _offered := false
var _leaving := false
var _prior_aspect: Window.ContentScaleAspect
var _prior_power := false
var _heading: Label
var _guide: Label
var _caption: Label
var _percent: Label
var _bar: ProgressBar
var _note: Label
var _action: Button
var _leave: Button


static func _valid_digest(value: Variant) -> bool:
	return value is String and value.length() == 64 and value.is_valid_hex_number(false) \
			and value[0] not in ["+", "-"] and value == value.to_lower()


static func _clear_cache(dir: DirAccess, digest: Variant) -> void:
	if not dir or not _valid_digest(digest):
		return
	var file := ".wingless-download-%s.part" % digest
	if not dir.is_link(file) and dir.file_exists(file):
		dir.remove(file)


static func _cached_bytes(dir: DirAccess, file: String, size_bytes: int) -> int:
	if not dir or dir.is_link(file) or dir.dir_exists(file):
		return -1
	var saved := FileAccess.get_size("user://" + file) if dir.file_exists(file) else 0
	# Fetch restarts oversized files from zero.
	return 0 if saved > size_bytes else saved


func _startup() -> void:
	# The receipt and the core files suffice for every subsequent launch.
	if Install.installed(_content):
		var dir := DirAccess.open("user://")
		for digest in COMMITTED_PARTS:
			_clear_cache(dir, digest)
		_enter_game()
		return
	_resume()


func _enter_game() -> void:
	if Paths.select_content(_content):
		_restore_window()
		_launch()
		return
	if not _view:
		_show_setup()
	_stop("无法打开游戏数据，请检查安装是否完整。请勿清除应用数据，以免丢失存档。")


func _resume() -> void:
	if _busy() or _leaving:
		return
	var info := Install.status(_content)
	if not _view and not (info.ok and info.ready):
		_show_setup()
	if not info.ok or info.ready:
		_advance(info)
		return
	var parts: Variant = Install._plan().get("parts")
	if not parts is Array or parts.size() != info.total or info.completed < 0 or info.completed >= parts.size():
		_stop(INVALID_PLAN)
		return
	_bytes_all = 0
	_bytes_before = 0
	for i in parts.size():
		var part: Variant = parts[i]
		if not part is Dictionary or not _valid_digest(part.get("sha256")) \
				or not (part.get("bytes") is int or part.get("bytes") is float) or part.bytes <= 0:
			_stop(INVALID_PLAN)
			return
		_bytes_all += int(part.bytes)
		if i < info.completed:
			_bytes_before += int(part.bytes)
	# A process may have stopped between committing a part and removing its cache.
	if info.completed > 0:
		var dir := DirAccess.open("user://")
		for i in info.completed:
			_clear_cache(dir, parts[i].sha256)
	_parts = parts
	_guide.text = "首次下载约需 %s 流量，建议使用 Wi-Fi。" % _amount(_bytes_all)
	_advance(info)


func _advance(info: Dictionary) -> void:
	if not info.ok:
		_stop(info.get("message", info.get("error", "安装中断，请重试。")))
		return
	if info.ready:
		_enter_game()
		return
	_index = info.completed
	if _index < 0 or _index >= _parts.size():
		_stop(INVALID_PLAN)
		return
	var part: Dictionary = _parts[_index]
	var output := OS.get_user_data_dir().path_join(".wingless-download-" + part.sha256 + ".part")
	if not _offered:
		# Only a tap can start network use, even after process loss.
		var saved := maxi(0, _cached_bytes(DirAccess.open("user://"), output.get_file(), int(part.bytes)))
		_display_progress(saved, int(part.bytes), Step.DOWNLOAD)
		var continuing := _index > 0 or saved > 0
		_heading.text = "已保留安装进度" if continuing else "首次安装游戏数据"
		_action.text = "继续安装" if continuing else "下载并安装 " + _amount(_bytes_all)
		_note.text = "确认后将自动下载、安装并进入游戏。"
		_note.add_theme_color_override("font_color", H.DEEP)
		_offered = true
		return
	_lock.lock()
	_cancel = false
	_lock.unlock()
	_progress(0, int(part.bytes), Step.DOWNLOAD)
	_display_progress(0, int(part.bytes), Step.DOWNLOAD)
	_action.disabled = false
	_action.text = "暂停"
	_note.text = NOTE
	_note.add_theme_color_override("font_color", H.DEEP)
	if _worker.start(_transfer.bind(part, output, _content, _index)) != OK:
		_stop("无法启动安装，请关闭其他应用后重试。")
		return
	set_process(true)


func _download_space(dir: DirAccess, content: String, index: int, saved: int, length: int) -> String:
	# Cache and staging share user://. Even a complete cache still needs room for the copy.
	var free_bytes := dir.get_space_left()
	if free_bytes <= 0:
		return UNKNOWN_SPACE
	var copy_space := free_bytes - (length - saved)
	if copy_space < RESERVE:
		return LOW_SPACE
	var plan := Install._plan()
	var entries: Array = plan.volumes[index]
	var payload := 0
	for row: Array in entries:
		payload += int(row[1])
	if copy_space >= payload + entries.size() * 8192 + RESERVE:
		return ""
	# Only a tight retry needs to hash reusable staged files. Keep the download
	# counter at the saved offset and let pause/back interrupt the check.
	var stage := Install._stage(content, plan)
	if dir.is_link(stage.get_file()) or not dir.dir_exists(stage.get_file()):
		return LOW_SPACE
	var proceed := func(_done_bytes: int, _total_bytes: int) -> bool:
		return _progress(saved, length, Step.DOWNLOAD)
	return Install._check_space(stage, entries, payload, copy_space, proceed, {})


func _transfer(part: Dictionary, output: String, content: String, index: int) -> Dictionary:
	var dir := DirAccess.open("user://")
	var length := int(part.bytes)
	var saved := _cached_bytes(dir, output.get_file(), length)
	if saved < 0:
		return {"ok": false, "message": "无法安全访问下载缓存，请检查应用存储后重试。"}
	var issue := _download_space(dir, content, index, saved, length)
	if not _progress(saved, length, Step.DOWNLOAD):
		return {"ok": false, "message": ""}
	if issue.is_empty():
		issue = Fetch.fetch(part, output, _progress.bind(Step.DOWNLOAD))
	if not issue.is_empty():
		return {"ok": false, "message": issue}
	var result := Install.new().install(output, content, _progress.bind(Step.INSTALL),
		_progress.bind(Step.VERIFY))
	if result.ok and result.completed > index:
		_clear_cache(dir, part.sha256)
	return result


func _progress(done: int, total: int, step: Step) -> bool:
	_lock.lock()
	_done = done
	_total = total
	_step = step
	var proceed := not _cancel
	_lock.unlock()
	return proceed


func _process(_delta: float) -> void:
	_lock.lock()
	var done := _done
	var total := _total
	var step := _step
	var cancelled := _cancel
	_lock.unlock()
	if cancelled:
		_action.disabled = true
		_heading.text = "正在退出" if _leaving else "正在暂停"
	else:
		_display_progress(done, total, step)
	if _worker.is_alive():
		return
	var result: Variant = _worker.wait_to_finish()
	set_process(false)
	if _leaving:
		get_tree().quit()
	elif cancelled:
		_stop("")
	elif not result is Dictionary or (result.ok and not result.ready and result.completed != _index + 1):
		_stop("安装中断，请重试。")
	else:
		if result.ok:
			_bytes_before += int(_parts[_index].bytes)
		_advance(result)


func _stop(issue: String) -> void:
	var paused := issue.is_empty()
	_heading.text = "安装已暂停" if paused else "安装未完成"
	_action.disabled = false
	_action.text = "继续" if paused else "重试"
	# Older installer messages may refer to the desktop volume picker.
	if "空间" in issue:
		if "不足" in issue:
			issue = LOW_SPACE
		elif issue != UNKNOWN_SPACE:
			issue = "请检查设备剩余空间后重试。"
		issue += "\n请勿清除应用数据，以免丢失存档。"
	elif ".wld" in issue or "重新选择" in issue or "分卷" in issue:
		issue = "安装中断，请重试。已完成的部分会自动保留。"
	else:
		issue = issue.replace("导入", "安装")
	_note.text = "进度已保留，点击「继续」即可恢复安装。" if paused else issue
	_note.add_theme_color_override("font_color", H.DEEP if paused else Color("#9c3743"))


func _toggle() -> void:
	if _worker.is_started():
		_request_cancel()
	else:
		_resume()


func _quit_setup() -> void:
	_leaving = true
	if _worker.is_started():
		_leave.disabled = true
		_request_cancel()
	else:
		get_tree().quit()


func _notification(what: int) -> void:
	# start.gd already cancels on backgrounding and quits on Back while idle.
	if what == NOTIFICATION_WM_GO_BACK_REQUEST and _worker.is_started():
		_quit_setup()


func _restore_window() -> void:
	if _view:
		get_window().content_scale_aspect = _prior_aspect
		OS.low_processor_usage_mode = _prior_power


func _exit_tree() -> void:
	super._exit_tree()
	_restore_window()


static func _amount(n: int) -> String:
	return "%.2f GB" % (n / 1e9) if n >= 1000000000 else "%.1f MB" % (n / 1e6)


func _display_progress(done: int, total: int, step: Step) -> void:
	var fraction := clampf(float(done) / maxi(total, 1), 0.0, 1.0)
	match step:
		Step.DOWNLOAD:
			_heading.text = "正在下载游戏数据"
			var received := _bytes_before + done
			_caption.text = "已下载    %s  /  %s" % [_amount(received), _amount(_bytes_all)]
			fraction = clampf(float(received) / maxi(_bytes_all, 1), 0.0, 1.0)
		Step.INSTALL:
			_heading.text = "正在安装游戏数据"
			_caption.text = "安装进度    第 %d / %d 部分" % [_index + 1, _parts.size()]
		Step.VERIFY:
			_heading.text = "正在校验游戏数据"
			_caption.text = "已校验    %s  /  %s" % [_amount(done), _amount(total)]
	_bar.value = fraction
	_percent.text = "%d%%" % floori(100 * fraction)


func _show_setup() -> void:
	_prior_aspect = get_window().content_scale_aspect
	_prior_power = OS.low_processor_usage_mode
	get_window().content_scale_aspect = Window.CONTENT_SCALE_ASPECT_EXPAND
	OS.low_processor_usage_mode = true
	_view = Control.new()
	add_child(_view)
	_view.theme = H.GAME_THEME
	_view.set_anchors_preset(PRESET_CENTER)
	_view.position = (size - Vector2(1280, 720)) * 0.5
	_view.size = Vector2(1280, 720)
	H.label(_view, "我们没有翅膀", Rect2(LEFT, 20, 300, 68), 39, H.DEEP, "hui", HORIZONTAL_ALIGNMENT_LEFT, 4)
	H.label(_view, "重制版", Rect2(LEFT + 299, 30, 190, 56), 30, H.MUTED)
	_heading = H.label(_view, "", Rect2(LEFT, 136, WIDTH, 92), 60, H.INK)
	_guide = H.label(_view, "首次安装建议使用 Wi-Fi。", Rect2(LEFT, 231, WIDTH, 54), 34, H.DEEP)
	H.label(_view, "安装前请预留至少 5 GB 存储空间。", Rect2(LEFT, 283, WIDTH, 54), 34, H.DEEP)
	_caption = H.label(_view, "", Rect2(LEFT, 358, 850, 65), 34, H.INK)
	_percent = H.label(_view, "", Rect2(946, 343, 238, 82), 54, H.RED, "hui", HORIZONTAL_ALIGNMENT_RIGHT)
	_bar = ProgressBar.new()
	_view.add_child(_bar)
	_bar.show_percentage = false
	_bar.max_value = 1
	_bar.step = 0.0001
	_bar.add_theme_stylebox_override("background", H.box(Color("#d2e6f3"), Color.TRANSPARENT, 0, 8))
	_bar.add_theme_stylebox_override("fill", H.box(H.RED, Color.TRANSPARENT, 0, 8))
	H.rect(_bar, LEFT, 435, WIDTH, 16)
	_note = H.label(_view, "", Rect2(LEFT, 458, WIDTH, 100), 31, H.DEEP)
	_note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	H.label(_view, "安装后即可离线游玩。", Rect2(LEFT, 584, 420, 84), 31, H.MUTED)
	_leave = _button("退出", 532, 180, "normal", _quit_setup)
	_action = _button("暂停", 740, 444, "red", _toggle)
	queue_redraw()


func _button(caption: String, x: int, width: int, kind: String, callback: Callable) -> Button:
	var button := Button.new()
	_view.add_child(button)
	button.text = caption
	H.button(button, kind, 37)
	button.add_theme_font_override("font", H.hui())
	H.rect(button, x, 572, width, 108)
	button.pressed.connect(callback)
	return button


func _draw() -> void:
	if not _view:
		return
	draw_rect(Rect2(Vector2.ZERO, size), Color("#f5fbff"))
	draw_set_transform(_view.position)
	for i in 7:
		draw_circle(Vector2(1230, -364), 690 - i * 36, Color("#64bfe813"))
		draw_circle(Vector2(-324, 1300), 798 - i * 36, Color("#64bfe80c"))
	draw_line(Vector2(LEFT, 110), Vector2(LEFT + WIDTH, 110), H.RULE, 2)
	draw_line(Vector2(LEFT, 110), Vector2(LEFT + 104, 110), H.RED, 4)
	# A paper glider echoes the desktop launch screen.
	var arc := Curve2D.new()
	arc.add_point(Vector2(624, 91), Vector2.ZERO, Vector2(165, -104))
	arc.add_point(Vector2(1034, 72), Vector2(-135, 44))
	for n in range(0, floori(arc.get_baked_length()) - 9, 20):
		draw_line(arc.sample_baked(n), arc.sample_baked(n + 9), Color("#61a8d2"), 2, true)
	var tip := Vector2(1178, 13)
	draw_colored_polygon([tip, Vector2(1025, 48), Vector2(1073, 62)], Color.WHITE)
	draw_colored_polygon([tip, Vector2(1073, 62), Vector2(1084, 101)], Color("#4796c4"))
	draw_colored_polygon([tip, Vector2(1084, 101), Vector2(1086, 66)], H.DEEP)
	draw_colored_polygon([tip, Vector2(1086, 66), Vector2(1149, 85)], H.PAPER)
