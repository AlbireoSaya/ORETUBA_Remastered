extends "res://system/settings.gd"

const PERSONAL_PROGRESS := "personal"
const CLEARED_PROGRESS := "cleared"

var in_story := false
var _progress_host: Control
var _progress_buttons: Dictionary[String, Button] = {}
var _progress_note: Label
var _progress_disabled: StyleBox
var _progress_checked_disabled: StyleBox
var _progress_active := ""
var _progress_available := false
var _progress_busy := false


var _age_host: Control
var _age_buttons: Dictionary[bool,Button] = {}
var _age_notice: Label


func bind_age_mode(host: Control) -> void:
	_age_host = host
	_refresh_age_mode()


func _set_age_mode(enabled: bool) -> void:
	if is_instance_valid(_age_host) and not _progress_busy:
		var ok: bool = _age_host.request_age_mode(enabled)
		_age_notice.text = "" if ok else "无法应用内容分级设置。"
	_refresh_age_mode()


func _refresh_age_mode() -> void:
	var available := is_instance_valid(_age_host) and not _progress_busy
	var enabled: bool = _age_host.all_ages_enabled() if available else false
	for key: bool in _age_buttons:
		var button := _age_buttons[key]
		button.disabled = not available
		button.set_pressed_no_signal(key == enabled)


func bind_progress_modes(host: Control) -> void:
	if host.has_method("progress_mode_state") and host.has_method("request_progress_mode") \
			and host.has_signal("progress_mode_changed"):
		_progress_host = host
		host.connect("progress_mode_changed", _apply_progress_mode_state)
	refresh_progress_mode()


func open_settings(initial_tab: String = "画面") -> void:
	_ensure_pages()
	_refresh_age_mode()
	refresh_progress_mode()
	super(initial_tab)


func progress_mode_switching() -> bool:
	return _progress_busy


func cancel() -> void:
	if not _progress_busy:
		super()


func _open_domain() -> void:
	_choose_progress_mode(PERSONAL_PROGRESS if _progress_active==CLEARED_PROGRESS else CLEARED_PROGRESS)

func _progress_status(parent: Control) -> void:
	_progress_note = H.label(parent,"",Rect2(21,0,412,parent.size.y),16,NOTE,"sans")
	_progress_note.name = "Status"
	_progress_note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART

func _progress_control(parent: Control,key: String) -> Control:
	var y := parent.size.y/2-20
	if key == "rating":
		for enabled in [true,false]:
			var b := _button(parent,"全年龄" if enabled else "R18",Rect2(207 if enabled else 319,y,112,40),"check")
			b.name = "AllAges" if enabled else "R18"
			b.toggle_mode = true
			b.pressed.connect(_set_age_mode.bind(enabled))
			_age_buttons[enabled] = b
		_age_notice = H.label(parent,"",Rect2(21,y+40,400,26),15,NOTE,"sans")
		_age_notice.name = "AgeStatus"
		_refresh_age_mode()
		return _age_buttons[true]
	for mode in [PERSONAL_PROGRESS,CLEARED_PROGRESS]:
		var mine: bool = mode == PERSONAL_PROGRESS
		var b := _button(parent,"我的进度" if mine else "全通关进度",Rect2(192 if mine else 304,y,112 if mine else 127,40),"check")
		b.name = "Personal" if mine else "Cleared"
		b.toggle_mode = true
		b.disabled = true
		b.pressed.connect(_choose_progress_mode.bind(mode))
		_progress_buttons[mode] = b
	_progress_disabled = _progress_buttons[PERSONAL_PROGRESS].get_theme_stylebox("disabled")
	_progress_checked_disabled = _progress_buttons[PERSONAL_PROGRESS].get_theme_stylebox("pressed")
	return _progress_buttons[PERSONAL_PROGRESS]

func refresh_progress_mode() -> void:
	if not is_instance_valid(_progress_host):
		_apply_progress_mode_state({"message": "进度切换暂不可用。"})
		return
	var state: Variant = _progress_host.call("progress_mode_state")
	if state is Dictionary:
		_apply_progress_mode_state(state)
	else:
		_apply_progress_mode_state({"message": "无法读取进度状态。"})


func _apply_progress_mode_state(state: Dictionary) -> void:
	var active: Variant = state.get("active")
	_progress_active = active if active in [PERSONAL_PROGRESS, CLEARED_PROGRESS] else ""
	_progress_available = state.get("available") == true and not _progress_active.is_empty()
	_progress_busy = state.get("busy") == true
	_domain.text = "全通关进度" if _progress_active == CLEARED_PROGRESS else "我的进度"
	if _active==REMAKE_TAB and is_visible_in_tree():_refresh_remake()
	_refresh_age_mode()
	var message := str(state.get("message", ""))
	if message.is_empty():
		if _progress_busy:
			message = "正在切换进度……"
		elif _progress_active.is_empty():
			message = "正在读取进度……"
		elif not _progress_available:
			message = "当前无法切换进度。"
	for mode: String in _progress_buttons:
		var button: Button = _progress_buttons[mode]
		var checked := mode == _progress_active
		button.set_pressed_no_signal(checked)
		button.add_theme_stylebox_override("disabled", _progress_checked_disabled if checked else _progress_disabled)
		button.disabled = _progress_busy or not _progress_available
	if is_instance_valid(_progress_note):
		_progress_note.text = message if not message.is_empty() else "阅读记录、收藏与存档分别保留。"


func _choose_progress_mode(mode: String) -> void:
	# Native toggle buttons change their pressed state before emitting.
	refresh_progress_mode()
	if _progress_busy or not _progress_available or _progress_active == mode or _departure.visible:
		return
	var detail := "可查看完整章节目录，其中包含未读剧情的标题。" if mode == CLEARED_PROGRESS else "回到我的进度，未读章节将恢复锁定。"
	Sheet.create(self,"切换阅读进度？",detail+"\n阅读记录、收藏与存档分别保留。切换后回到标题。","切换",_commit_progress_mode.bind(mode))


func _commit_progress_mode(mode: String) -> void:
	_progress_host.call("request_progress_mode",mode)
	refresh_progress_mode()


func _ask_departure(action: String) -> void:
	if _progress_busy:
		return
	super(action)
	_departure_note.text = "未保存的阅读进度将丢失。" if in_story else ""

