extends "res://system/storage.gd"
var _scan:Store.DirectoryView
## Formal storage supplies one record per supported slot.

signal progress_resume_requested

var _progress_resume: Button
var _progress_resume_pending := false
var _progress_resume_focus_anchor: Control
var _record_provider := Callable()
var _paging_blocked := Callable()
var _page_start := -1


func bind_numbered_slots(record_provider: Callable, paging_blocked: Callable) -> void:
	_record_provider = record_provider
	_paging_blocked = paging_blocked


func focus_selected_row() -> void:
	_rows[_selected % SLOTS_PER_PAGE].grab_focus()


func set_progress_resume_state(shown: bool, enabled: bool, pending: bool) -> void:
	_progress_resume_pending = shown and pending
	var move_focus := _progress_resume.has_focus() and (not shown or not enabled)
	_progress_resume.visible = shown
	_progress_resume.disabled = not enabled
	if move_focus and is_visible_in_tree():
		_progress_resume_focus_anchor = _rows[_selected % SLOTS_PER_PAGE]
		_progress_resume_focus_anchor.grab_focus()
	if enabled and is_instance_valid(_progress_resume_focus_anchor):
		if _progress_resume_focus_anchor.has_focus():
			_progress_resume.grab_focus()
		_progress_resume_focus_anchor = null
	elif not shown:
		_progress_resume_focus_anchor = null


func progress_resume_pending() -> bool:
	return _progress_resume_pending


func close() -> void:
	set_progress_resume_state(false, false, false)
	_page_start = -1
	super()


func cancel() -> void:
	if not _progress_resume_pending:
		super()


func _build_footer() -> void:
	super()
	_progress_resume = _button(self, "ResumeProgress", Rect2(700, 120, 281, 46),
		"继续切换前的位置", "secondary", _resume_ask)
	_progress_resume.icon = H.icon("clock",20)
	_progress_resume.add_theme_font_size_override("font_size", 22)
	
	_progress_resume.hide()
	_progress_resume.disabled = true

func _resume_ask() -> void:
	Sheet.create(self, "继续切换前的位置？", "恢复上次切换进度前保存的阅读位置。", "继续", progress_resume_requested.emit)


func _blocked() -> bool:
	return super() or _progress_resume_pending or (_paging_blocked.is_valid() and _paging_blocked.call())


func _render_page(refresh_latest := true) -> void:
	if _record_provider.is_valid():
		_scan=Store.DirectoryView.new()
		var first := _page_index() * SLOTS_PER_PAGE
		# The provider re-reads every visible slot, including on return.
		# Release both the JPEG bytes and textures from the preceding page.
		if _page_start >= 0 and _page_start != first:
			for index in range(_page_start, _page_start + SLOTS_PER_PAGE):
				_slots[index] = {}
		_page_start = first
		for index in range(first, first + SLOTS_PER_PAGE):
			if index >= _limit():
				_slots[index] = {}
				continue
			_slots[index] = _record_provider.call(index)
			if _slots[index].get("preview_hidden") == true:
				_slots[index].erase("speaker")
				_slots[index].erase("chapter_title")
				_slots[index].erase("memo")
				_slots[index]["title"] = "全年龄模式 · 预览已隐藏"
			elif not str(_slots[index].get("chapter_title","")).is_empty():
				_slots[index]["title"] = _slots[index].chapter_title
			if _slots[index].is_empty() and Store.view_exists(_scan,key_at(index)):
				_slots[index] = {"damaged":true,"title":"存档无法读取","line":"请保留此槽及标记文件，从完整备份恢复。"}
		_scan=null
		Store.Thumbnails.attach(_slots.slice(first, first + SLOTS_PER_PAGE))
	super(refresh_latest)

func _change_page(offset: int) -> void:
	if not _progress_resume_pending and (not _paging_blocked.is_valid() or not _paging_blocked.call()):
		super(offset)

func _submit() -> void:
	# Player owns overwrite and special transfer confirmations.
	if not _primary.disabled and not _blocked():
		slot_requested.emit(_selected)

func _ready() -> void:
	super()
	for button in find_children("*", "Button", true, false):
		button.focus_mode = FOCUS_ALL
