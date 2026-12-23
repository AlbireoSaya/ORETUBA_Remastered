extends Control

signal closed
signal restore_requested(bookmark: Dictionary, replay_voice: bool)
signal entry_requested(entry_id: String)
signal prelude_rewind_requested(mark: Dictionary, replay_voice: bool)

const History = preload("res://formal/navigation_history.gd")
const Graph = preload("res://formal/navigation_graph.gd")
const Preview = preload("res://formal/navigation_preview.gd")
const CARD_STYLE = preload("res://overlay_card.tres")
const ACCENT := Color(1.0, 0.84, 0.68)
const MUTED := Color(0.73, 0.76, 0.80)
const LOG_PAGE_SIZE := 32

var _history := History.new()
var _card: Panel
var _heading: Label
var _close_button: Button
var _page_bar: HBoxContainer
var _page_buttons: Dictionary = {}
var _zoom: HBoxContainer
var _graph: Graph
var _graph_scroll: VScrollBar
var _preview: Preview
var _log: Control
var _scroll: ScrollContainer
var _rows: VBoxContainer
var _pager: Label
var _older: Button
var _newer: Button
var _notice: Label
var _confirm: Control
var _prompt: Label
var _accept: Button
var _cancel: Button
var _focus_before_confirm: Control
var _restoring := false
var _mode := ""
var _page_id := ""
var _log_page := 0
var _cameras: Dictionary = {}
var _current := ""
var _current_display_page := ""
var _pending_entry := ""
var _pending_prelude: Dictionary = {}
var _prelude_log_view := false
var _pending_prelude_replay := false


func _ready() -> void:
	name = "Navigation"
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	mouse_filter = MOUSE_FILTER_STOP
	_shade(self, "Scrim", Color(0.012, 0.018, 0.03, 0.82))
	_card = Panel.new()
	_card.add_theme_stylebox_override("panel", CARD_STYLE)
	_place(self, _card, "Card", Rect2(52, 30, 1176, 660))

	var header := Control.new()
	_place(_card, header, "Header", Rect2(22, 17, 1132, 45))
	_heading = _label(header, "Title", Rect2(1, 0, 425, 44), 29)
	_heading.add_theme_color_override("font_color", ACCENT)
	_close_button = _button(header, "Close", "关闭", close)
	_close_button.position = Vector2(1037, 0)
	_close_button.size = Vector2(95, 42)

	_page_bar = _bar(_card, "Pages", Rect2(22, 77, 1132, 40), 7)
	_graph = Graph.new()
	_place(_card, _graph, "Graph", Rect2(22, 132, 1101, 462))
	_graph_scroll = VScrollBar.new()
	_place(_card, _graph_scroll, "ScrollVertical", Rect2(1135, 132, 19, 462))
	_graph.bind_vertical_scrollbar(_graph_scroll)
	_graph.slot_hovered.connect(_show_preview)
	_graph.slot_selected.connect(_choose_slot)
	_graph.cross_requested.connect(_switch_page)
	_zoom = _bar(_card, "Zoom", Rect2(962, 606, 194, 36), 8)
	_button(_zoom, "Out", "−", func() -> void: _graph.zoom_by(1.0 / 1.15))
	_button(_zoom, "In", "+", func() -> void: _graph.zoom_by(1.15))
	_button(_zoom, "Current", "定位当前", _focus_current)
	_notice = _label(_card, "Notice", Rect2(22, 604, 921, 41), 16)
	_notice.add_theme_color_override("font_color", MUTED)

	_build_log()
	_preview = Preview.new()
	_place(self, _preview, "Preview", Rect2(Vector2.ZERO, Preview.PREVIEW_SIZE))
	_build_confirmation()
	hide()


func configure(flow_dir: String, formal_data_root: String, prepare_preview := Callable(), presentation: Object = null,
		chapter_directory_path := "") -> bool:
	_preview.configure(formal_data_root, presentation)
	if not _history.configure(flow_dir, prepare_preview, chapter_directory_path):
		return false
	if not _page_buttons.is_empty():
		return true
	var group := ButtonGroup.new()
	for page: Dictionary in _history.pages:
		var page_id: String = page["id"]
		var button := _button(_page_bar, page_id, page["label"], _switch_page.bind(page_id))
		button.toggle_mode = true
		button.button_group = group
		button.size_flags_horizontal = SIZE_EXPAND_FILL
		_page_buttons[page_id] = button
	return true


func begin_epoch(epoch: String) -> bool:
	var changed := _history.epoch != epoch
	if not _history.begin_epoch(epoch):
		return false
	if changed:
		_current = ""
		_current_display_page = ""
		if not _restoring:
			cancel_confirmation()
	return true


func note_visit(epoch: String, reference: Dictionary, bookmark: Dictionary) -> bool:
	if epoch == _history.epoch:
		set_current_reference(reference, bookmark.get("runtime", {}))
	return _history.note_visit(epoch, reference, bookmark)


func set_current_reference(reference: Dictionary, runtime: Dictionary = {}) -> void:
	var next := History.scene_id(reference)
	if next.is_empty():
		return
	if _history.has_chapter_directory():
		var location := _history.display_location(reference, runtime)
		_current = location.get("node_id", "")
		_current_display_page = location.get("page", "")
	else:
		_current = next


func uses_chapter_directory() -> bool:
	return _history.has_chapter_directory()


func note_line(epoch: String, item: Dictionary, bookmark: Dictionary) -> bool:
	return _history.note_line(epoch, item, bookmark)


func note_transition(epoch: String, edge_id: String, from_id: String, to_id: String) -> bool:
	return _history.note_transition(epoch, edge_id, from_id, to_id)


func export_history(for_storage := false) -> Dictionary:
	return _history.export_history(for_storage)


func import_history(saved: Dictionary) -> bool:
	var plan := prepare_history(saved)
	if plan.is_empty():
		return false
	commit_prepared_history(plan)
	return true


func prepare_history(saved: Dictionary, wanted_line_id := "") -> Dictionary:
	return _history.prepare_history(saved, wanted_line_id)


func commit_prepared_history(plan: Dictionary) -> void:
	_history.commit_prepared_history(plan)
	cancel_confirmation()


func project_view(page_id: String) -> Dictionary:
	return _history.project_view(page_id)


func history_size() -> int:
	return _history.history_size()


func np_current_log_index(runtime: Dictionary, epoch: String) -> int:
	if _mode != "log" or not _restoring or runtime.get("epoch") != epoch:
		return -1
	var ref: Dictionary = runtime.get("reference", {})
	var wanted := JSON.stringify([epoch, runtime.get("visit_id"), History.scene_id(ref), ref.get("step")])
	var index := 0
	for pos in _history.history_size():
		var row: Dictionary = _history.log_entry(pos)
		var identity: Variant = JSON.parse_string(row.get("id", ""))
		if not identity is Array or identity.size() != 4 or identity[0] != epoch or not str(identity[2]).begins_with("NP:"):
			continue
		if row.get("id") == wanted:
			return index
		index += 1
	return -1


func bind_entry_availability(check: Callable) -> void:
	_history.bind_entry_availability(check)


func entry_by_id(id: String) -> Dictionary:
	return _history.entry_by_id(id)


func note_prelude_read(reference: Dictionary, view: Dictionary, mark: Dictionary) -> bool:
	return _history.note_prelude_read(reference, view, mark)


func prelude_frame_needed(reference: Dictionary) -> bool:
	return _history.prelude_frame_needed(reference)


func prelude_live_mark_needed(reference: Dictionary) -> bool:
	return _history.prelude_live_mark_needed(reference)


func clear_prelude_tickets() -> void:
	_history.clear_prelude_tickets()


func note_aya_01e_body(epoch_id: String, previous: Dictionary, current: Dictionary) -> bool:
	return _history.note_aya_01e_body(epoch_id, previous, current)


func prelude_read_archive() -> Dictionary:
	return _history.prelude_read_archive()


func note_prelude_named_handoff(receipt: Dictionary) -> void:
	_history.note_prelude_named_handoff(receipt)


func reset_prelude_traversal() -> void:
	_history.reset_prelude_traversal()


func prelude_traversal_count() -> int:
	return _history.prelude_traversal_count()


func flush_prelude_traversals() -> bool:
	return _history.flush_prelude_traversals()


func put_prelude_read_archive(archive: Dictionary) -> void:
	_history.put_prelude_read_archive(archive)


func clear_current_reference() -> void:
	_current = ""
	_current_display_page = ""


func open_flow(preferred_page := "") -> void:
	_open("flow", "剧情流程图")
	_notice.text = "从上往下读 · 拖动画布或右侧滚动条移动 · 滚轮缩放 · 悬停预览"
	if _history.pages.is_empty():
		_notice.text = "流程图数据未加载。"
		return
	if not preferred_page.is_empty():
		_switch_page(preferred_page)
		return
	if _page_id.is_empty():
		var initial_page: String = _history.pages[0]["id"] if _current_display_page.is_empty() else _current_display_page
		for page: Dictionary in _history.pages:
			if _page_contains_node(page["id"], _current):
				initial_page = page["id"]
				break
		_switch_page(initial_page, _current)
	else:
		_switch_page(_page_id)


func open_log(prelude := false) -> void:
	_prelude_log_view = prelude
	_open("log", "台词日志")
	_notice.text = "选择台词旁的「跳转」，可从当句继续。"
	_show_log_page(_last_log_page())
	_scroll.set_deferred("scroll_vertical", 0x7fffffff)


func close() -> void:
	if not visible or _restoring:
		return
	if _mode == "flow" and not _page_id.is_empty():
		_cameras[_page_id] = _graph.camera()
	cancel_confirmation()
	_graph.clear_pointer()
	_preview.stop()
	_mode = ""
	hide()
	closed.emit()


func has_confirmation() -> bool:
	return _confirm.visible


func cancel_confirmation() -> void:
	if _restoring:
		return
	_history.cancel()
	_pending_entry = ""
	_pending_prelude = {}
	_pending_prelude_replay = false
	if not _confirm.visible:
		return
	_confirm.hide()
	if is_instance_valid(_focus_before_confirm) and _focus_before_confirm.is_visible_in_tree():
		_focus_before_confirm.grab_focus()
	_focus_before_confirm = null


func finish_restore(success: bool) -> void:
	if not _restoring:
		return
	_restoring = false
	cancel_confirmation()
	if success:
		close()
	else:
		_notice.text = "书签未能恢复。"


func _open(mode: String, title: String) -> void:
	if _mode == "flow" and not _page_id.is_empty():
		_cameras[_page_id] = _graph.camera()
	cancel_confirmation()
	_preview.stop()
	_mode = mode
	_heading.text = title
	_page_bar.visible = mode == "flow"
	_graph.visible = mode == "flow"
	_graph_scroll.visible = mode == "flow"
	_zoom.visible = mode == "flow"
	_log.visible = mode == "log"
	show()
	_close_button.grab_focus()


func _switch_page(page_id: String, target_node: String = "") -> void:
	if not _page_id.is_empty() and _mode == "flow":
		_cameras[_page_id] = _graph.camera()
	var projection := project_view(page_id)
	if projection.is_empty():
		return
	_page_id = page_id
	var button: Button = _page_buttons.get(page_id)
	if button != null:
		button.set_pressed_no_signal(true)
	_graph.set_view(projection, _cameras.get(page_id, {}), _current)
	if not target_node.is_empty():
		_graph.focus_node(target_node)


func _focus_current() -> void:
	if not _current_display_page.is_empty() and _current_display_page != _page_id:
		_switch_page(_current_display_page, _current)
		return
	if _page_contains_node(_page_id, _current):
		_graph.focus_node(_current)
		return
	for page: Dictionary in _history.pages:
		if _page_contains_node(page["id"], _current):
			_switch_page(page["id"], _current)
			return


func _page_contains_node(page_id: String, node_id: String) -> bool:
	if node_id.is_empty():
		return false
	for slot: Dictionary in project_view(page_id).get("placements", []):
		if slot.get("node_id") == node_id:
			return true
	return false


func _show_preview(slot: Dictionary, anchor: Rect2) -> void:
	if slot.is_empty() or not visible or has_confirmation() or _mode != "flow":
		_preview.stop()
		return
	var local := get_global_transform().affine_inverse() * _graph.get_global_transform() * anchor.position
	var pos := local + Vector2(anchor.size.x + 13.0, 0)
	if pos.x + Preview.PREVIEW_SIZE.x > size.x - 10.0:
		pos.x = local.x - Preview.PREVIEW_SIZE.x - 13.0
	pos = pos.clamp(Vector2(10.0, 10.0), size - Preview.PREVIEW_SIZE - Vector2(10.0, 10.0))
	_preview.position = pos
	var locked: bool = slot["locked"] or not slot.get("preview_read", true)
	var node: String = slot.get("node_id", "")
	var waiting := "暂无已读画面" if node.begins_with("Prelude:") else "暂无已读台词"
	_preview.start(locked, [] if locked else _history.preview_frames(node), waiting)


func _choose_slot(slot: Dictionary) -> void:
	if has_confirmation() or slot["locked"]:
		return
	if slot.get("stored_prelude", false):
		_pending_prelude = _history.prelude_stored_node(slot["node_id"])
		if not _pending_prelude.is_empty():
			_pending_prelude_replay = true
			_ask("是否跳转到对应剧情节点？")
	elif slot.has("entry_id"):
		_pending_entry = slot["entry_id"]
		_ask("是否跳转到对应剧情节点？")
	elif slot.get("live_prelude", false):
		_pending_prelude = _history.prelude_live_mark(slot["node_id"])
		if not _pending_prelude.is_empty():
			_ask("是否跳转到对应剧情节点？")
	elif slot.get("can_jump", false) and _history.request_node(slot["node_id"]):
		_ask("是否跳转到对应剧情节点？")


func _choose_line(row_id: String) -> void:
	if has_confirmation():
		return
	if _prelude_log_view:
		_pending_prelude = _history.prelude_stored_line(row_id)
		if not _pending_prelude.is_empty():
			_pending_prelude_replay = true
			_ask("是否跳转到对应位置？")
	elif _history.request_line(row_id):
		_ask("是否跳转到对应位置？")


func _ask(prompt: String) -> void:
	_focus_before_confirm = get_viewport().gui_get_focus_owner()
	_graph.clear_pointer()
	_preview.stop()
	_prompt.text = prompt
	_accept.disabled = false
	_cancel.disabled = false
	_confirm.show()
	_cancel.grab_focus()


func _confirm_jump() -> void:
	if _restoring or not has_confirmation():
		return
	if not _pending_entry.is_empty() or not _pending_prelude.is_empty():
		_restoring = true
		_accept.disabled = true
		_cancel.disabled = true
		if not _pending_entry.is_empty():
			entry_requested.emit(_pending_entry)
		else:
			prelude_rewind_requested.emit(_pending_prelude, _pending_prelude_replay)
		return
	var target := _history.confirm()
	if target.is_empty():
		cancel_confirmation()
		_notice.text = "书签已失效。"
		return
	_restoring = true
	_accept.disabled = true
	_cancel.disabled = true
	restore_requested.emit(target["bookmark"], target["replay_voice"])


func _build_log() -> void:
	_log = Control.new()
	_place(_card, _log, "Log", Rect2(22, 77, 1132, 566))
	_scroll = ScrollContainer.new()
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_place(_log, _scroll, "Scroll", Rect2(0, 0, 1132, 516))
	_rows = VBoxContainer.new()
	_rows.name = "Rows"
	_rows.size_flags_horizontal = SIZE_EXPAND_FILL
	_rows.add_theme_constant_override("separation", 7)
	_scroll.add_child(_rows)
	var pager_bar := _bar(_log, "Pager", Rect2(817, 529, 315, 36), 8)
	_older = _button(pager_bar, "Older", "上一页", func() -> void: _show_log_page(_log_page - 1))
	_pager = Label.new()
	_pager.name = "Count"
	_pager.custom_minimum_size.x = 78.0
	_pager.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	pager_bar.add_child(_pager)
	_newer = _button(pager_bar, "Newer", "下一页", func() -> void: _show_log_page(_log_page + 1))


func _show_log_page(page: int) -> void:
	var last := _last_log_page()
	_log_page = clampi(page, 0, last)
	for prior: Node in _rows.get_children():
		_rows.remove_child(prior)
		prior.queue_free()
	var start := _log_page * LOG_PAGE_SIZE
	var end := mini(_visible_log_size(), start + LOG_PAGE_SIZE)
	for index in range(start, end):
		var row: Dictionary = _history.prelude_log_entry(index) if _prelude_log_view else _history.log_entry(index)
		if not row.is_empty():
			_show_log_row(index, row)
	_older.disabled = _log_page == 0
	_newer.disabled = _log_page == last
	_pager.text = "%d / %d" % [_log_page + 1, last + 1]
	if _visible_log_size() == 0:
		var empty := Label.new()
		empty.text = "还没有已读台词。"
		empty.add_theme_color_override("font_color", MUTED)
		_rows.add_child(empty)
	_scroll.set_deferred("scroll_vertical", 0)


func _visible_log_size() -> int:
	return _history.prelude_log_size() if _prelude_log_view else history_size()


func _last_log_page() -> int:
	return maxi(0, ceili(float(_visible_log_size()) / LOG_PAGE_SIZE) - 1)


func _show_log_row(index: int, item: Dictionary) -> void:
	var entry := HBoxContainer.new()
	entry.name = "Line%d" % index
	entry.add_theme_constant_override("separation", 16)
	_rows.add_child(entry)
	var jump := _button(entry, "Jump", "跳转", _choose_line.bind(item["id"]))
	jump.disabled = item.get("can_jump", true) == false
	jump.size_flags_vertical = SIZE_SHRINK_BEGIN
	var column := VBoxContainer.new()
	column.size_flags_horizontal = SIZE_EXPAND_FILL
	entry.add_child(column)
	var byline := Label.new()
	var speaker: String = item["speaker"]
	var title: String = item["title"]
	byline.text = title if speaker.is_empty() else speaker if title.is_empty() else "%s · %s" % [speaker, title]
	byline.visible = not byline.text.is_empty()
	byline.add_theme_font_size_override("font_size", 15)
	byline.add_theme_color_override("font_color", ACCENT)
	column.add_child(byline)
	var sentence := Label.new()
	sentence.text = item["text"]
	sentence.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	sentence.add_theme_font_size_override("font_size", 19)
	column.add_child(sentence)


func _build_confirmation() -> void:
	_confirm = Control.new()
	_confirm.name = "Confirm"
	_confirm.mouse_filter = MOUSE_FILTER_STOP
	add_child(_confirm)
	_confirm.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_shade(_confirm, "Scrim", Color(0.01, 0.015, 0.024, 0.73))
	var card := Panel.new()
	card.add_theme_stylebox_override("panel", CARD_STYLE)
	_place(_confirm, card, "Card", Rect2(408, 263, 464, 174))
	_prompt = _label(card, "Question", Rect2(22, 19, 420, 67), 22)
	_prompt.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_prompt.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_prompt.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_accept = _button(card, "Accept", "是", _confirm_jump)
	_accept.position = Vector2(68, 107)
	_accept.size = Vector2(150, 43)
	_cancel = _button(card, "Cancel", "否", cancel_confirmation)
	_cancel.position = Vector2(246, 107)
	_cancel.size = Vector2(150, 43)
	_cancel.focus_neighbor_left = _cancel.get_path_to(_accept)
	_cancel.focus_neighbor_right = _cancel.get_path_to(_accept)
	_cancel.focus_next = _cancel.get_path_to(_accept)
	_cancel.focus_previous = _cancel.get_path_to(_accept)
	_accept.focus_neighbor_left = _accept.get_path_to(_cancel)
	_accept.focus_neighbor_right = _accept.get_path_to(_cancel)
	_accept.focus_next = _accept.get_path_to(_cancel)
	_accept.focus_previous = _accept.get_path_to(_cancel)
	_confirm.hide()


func _place(parent: Control, child: Control, child_name: String, rect: Rect2) -> void:
	child.name = child_name
	parent.add_child(child)
	child.position = rect.position
	child.size = rect.size


func _shade(parent: Control, child_name: String, color: Color) -> void:
	var shade := ColorRect.new()
	shade.name = child_name
	shade.color = color
	shade.mouse_filter = MOUSE_FILTER_IGNORE
	parent.add_child(shade)
	shade.set_anchors_and_offsets_preset(PRESET_FULL_RECT)


func _label(parent: Control, child_name: String, rect: Rect2, font_size: int) -> Label:
	var label := Label.new()
	label.add_theme_font_size_override("font_size", font_size)
	_place(parent, label, child_name, rect)
	return label


func _bar(parent: Control, child_name: String, rect: Rect2, gap: int) -> HBoxContainer:
	var bar := HBoxContainer.new()
	bar.add_theme_constant_override("separation", gap)
	_place(parent, bar, child_name, rect)
	return bar


func _button(parent: Control, child_name: String, caption: String, callback: Callable) -> Button:
	var button := Button.new()
	button.name = child_name
	button.text = caption
	button.mouse_default_cursor_shape = CURSOR_POINTING_HAND
	button.add_theme_font_size_override("font_size", 17)
	button.pressed.connect(callback)
	parent.add_child(button)
	return button
