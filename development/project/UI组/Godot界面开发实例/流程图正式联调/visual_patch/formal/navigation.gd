extends Control

signal closed
signal restore_requested(bookmark: Dictionary, replay_voice: bool)
signal entry_requested(entry_id: String)
signal prelude_rewind_requested(mark: Dictionary, replay_voice: bool)

const History = preload("res://formal/navigation_history.gd")
const ChoiceProof = preload("res://formal/flow_choice_proof.gd")
const Graph = preload("res://flowchart/flow_canvas.gd")
const FlowScreen = preload("res://flowchart/flow_screen.gd")
const FLOW_BASE_SIZE := Vector2(1280.0, 960.0)
const FLOW_PAPER := Color("#f6eedf")
const FLOW_SURROUND := Color("#e6dbca")
const FLOW_INK := Color("#192e4a")
const FLOW_RED := Color("#a4352a")
const FLOW_LINE := Color("#b8a88f")
const HOVER_SOUND = preload("res://flowchart/art/sounds/hover_soft.wav")
const DOWN_SOUND = preload("res://flowchart/art/sounds/down.wav")
const Preview = preload("res://formal/navigation_preview.gd")
const CARD_STYLE = preload("res://overlay_card.tres")
const ACCENT := Color(1.0, 0.84, 0.68)
const MUTED := Color(0.73, 0.76, 0.80)
const LOG_PAGE_SIZE := 32

var _history := History.new()
var _choice_proof := ChoiceProof.new()
var _card: Panel
var _heading: Label
var _close_button: Button
var _flow_background: ColorRect
var _flow_design: Control
var _flow_screen: FlowScreen
var _flow_notice: Label
var _graph: Graph
var _hover_sound := AudioStreamPlayer.new()
var _down_sound := AudioStreamPlayer.new()
var _preview: Preview
var _log: Control
var _scroll: ScrollContainer
var _rows: VBoxContainer
var _pager: Label
var _older: Button
var _newer: Button
var _notice: Label
var _confirm: Control
var _confirm_card: Panel
var _confirm_scrim: ColorRect
var _prompt: Label
var _accept: Button
var _cancel: Button
var _focus_before_confirm: Control
var _restoring := false
var _mode := ""
var _log_page := 0
var _current := ""
var _current_display_page := ""
var _pending_entry := ""
var _pending_prelude: Dictionary = {}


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

	_notice = _label(_card, "Notice", Rect2(22, 604, 921, 41), 16)
	_notice.add_theme_color_override("font_color", MUTED)

	_build_log()
	_build_flow()
	_preview = Preview.new()
	_place(self, _preview, "Preview", Rect2(Vector2.ZERO, Preview.PREVIEW_SIZE))
	var preview_shell := _paper_box(FLOW_PAPER, FLOW_INK, 8)
	preview_shell.shadow_size = 6
	preview_shell.shadow_color = Color(0.096, 0.15, 0.23, 0.28)
	_preview.add_theme_stylebox_override("panel", preview_shell)
	_build_confirmation()
	hide()


func configure(flow_dir: String, formal_data_root: String, prepare_preview := Callable(), presentation: Object = null,
		chapter_directory_path := "") -> bool:
	_preview.configure(formal_data_root, presentation)
	if not _history.configure(flow_dir, prepare_preview, chapter_directory_path):
		return false
	_choice_proof.configure(_history)
	_flow_screen.set_flow_data(self)
	return true


func page_catalog() -> Array:
	return _history.pages


func current_page_id() -> String:
	if not _current_display_page.is_empty():
		return _current_display_page
	if not _current.is_empty():
		for page: Dictionary in _history.pages:
			if not current_slot_id(page["id"]).is_empty():
				return page["id"]
	return ""


func current_slot_id(page_id: String = "") -> String:
	if _current.is_empty() or (not _current_display_page.is_empty() and page_id != _current_display_page):
		return ""
	for slot: Dictionary in project_view(page_id).get("placements", []):
		if slot.get("node_id") == _current:
			return slot["slot_id"]
	return ""


func begin_epoch(epoch: String) -> bool:
	var changed := _history.epoch != epoch
	if not _history.begin_epoch(epoch):
		return false
	if changed:
		_choice_proof.clear_pending()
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


func stage_player_choice(event: Dictionary, option_id: String) -> void:
	_choice_proof.stage_selection(event, option_id)


func finish_player_choice(result: Dictionary) -> void:
	_choice_proof.finish_submission(result)


func note_player_choice(previous: Dictionary, following: Dictionary) -> bool:
	return _choice_proof.note_landing(previous, following)


func export_history(for_storage := false) -> Dictionary:
	var saved := _history.export_history(for_storage)
	var marks := _choice_proof.export_marks()
	if not marks.is_empty():
		saved[ChoiceProof.SAVE_KEY] = marks
	return saved


func import_history(saved: Dictionary) -> bool:
	var plan := prepare_history(saved)
	if plan.is_empty():
		return false
	commit_prepared_history(plan)
	return true


func prepare_history(saved: Dictionary, wanted_line_id := "") -> Dictionary:
	var plan := _history.prepare_history(saved, wanted_line_id)
	if not plan.is_empty():
		plan[ChoiceProof.SAVE_KEY] = _choice_proof.prepare_marks(saved.get(ChoiceProof.SAVE_KEY))
	return plan


func commit_prepared_history(plan: Dictionary) -> void:
	_history.commit_prepared_history(plan)
	_choice_proof.commit_marks(plan.get(ChoiceProof.SAVE_KEY, {}))
	cancel_confirmation()


func project_view(page_id: String) -> Dictionary:
	var projection := _history.project_view(page_id)
	_choice_proof.annotate(page_id, projection)
	if not _current.is_empty() and (_current_display_page.is_empty() or page_id == _current_display_page):
		for slot: Dictionary in projection.get("placements", []):
			if slot.get("node_id", "") == _current:
				slot["current"] = true
				break
	return projection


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


func put_prelude_read_archive(archive: Dictionary) -> void:
	_history.put_prelude_read_archive(archive)


func clear_current_reference() -> void:
	_current = ""
	_current_display_page = ""


func open_flow(preferred_page := "") -> void:
	_open("flow", "剧情流程图")
	if _history.pages.is_empty():
		_set_notice("流程图数据未加载。")
		return
	_flow_screen.open_flow(preferred_page)


func open_log() -> void:
	_open("log", "台词日志")
	_notice.text = "选择台词旁的「跳转」，可从当句继续。"
	_show_log_page(_last_log_page())
	_scroll.set_deferred("scroll_vertical", 0x7fffffff)


func close() -> void:
	if not visible or _restoring:
		return
	cancel_confirmation()
	_flow_screen.close()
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
		_set_notice("书签未能恢复。")


func _open(mode: String, title: String) -> void:
	cancel_confirmation()
	_preview.stop()
	_mode = mode
	var flow := mode == "flow"
	_card.visible = not flow
	_flow_background.visible = flow
	_flow_design.visible = flow
	_flow_notice.hide()
	_heading.text = title
	if not flow:
		_flow_screen.close()
	show()
	_apply_confirmation_style(flow)
	if not flow:
		_close_button.grab_focus()


func _build_flow() -> void:
	_flow_background = ColorRect.new()
	_flow_background.name = "FlowBackground"
	_flow_background.color = FLOW_SURROUND
	_flow_background.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(_flow_background)
	_flow_background.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_flow_design = Control.new()
	_place(self, _flow_design, "FlowDesign", Rect2(Vector2.ZERO, FLOW_BASE_SIZE))
	_flow_design.mouse_filter = MOUSE_FILTER_IGNORE

	_flow_screen = FlowScreen.new()
	_flow_screen.set_flow_data(self)
	_flow_screen.name = "FlowScreen"
	_flow_design.add_child(_flow_screen)
	_graph = _flow_screen.get_node("Graph")
	_flow_screen.closed.connect(close)
	_flow_screen.slot_requested.connect(_choose_slot)
	_flow_screen.slot_hovered.connect(_show_preview)
	_flow_screen.active_page_changed.connect(func(_page: String) -> void:
		_preview.stop()
		_flow_notice.hide()
	)

	_flow_notice = _label(_flow_design, "FlowNotice", Rect2(322, 47, 625, 44), 21)
	_flow_notice.add_theme_color_override("font_color", FLOW_RED)
	_flow_notice.mouse_filter = MOUSE_FILTER_IGNORE
	_flow_notice.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_flow_notice.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_flow_notice.hide()
	_setup_flow_sound(_hover_sound, HOVER_SOUND)
	_setup_flow_sound(_down_sound, DOWN_SOUND)
	_flow_screen.hover_requested.connect(_hover_sound.play)
	_flow_screen.down_requested.connect(_down_sound.play)
	_flow_background.hide()
	_flow_design.hide()
	resized.connect(_fit_flow)
	_fit_flow()


func _setup_flow_sound(player: AudioStreamPlayer, stream: AudioStream) -> void:
	player.stream = stream
	add_child(player)


func _fit_flow() -> void:
	var ratio := minf(size.x / FLOW_BASE_SIZE.x, size.y / FLOW_BASE_SIZE.y)
	_flow_design.scale = Vector2.ONE * ratio
	_flow_design.position = (size - FLOW_BASE_SIZE * ratio) * 0.5
	if is_instance_valid(_preview):
		_preview.stop()


func _set_notice(message: String) -> void:
	if _mode == "flow":
		_flow_notice.text = message
		_flow_notice.show()
	else:
		_notice.text = message


func _show_preview(slot: Dictionary, anchor: Rect2) -> void:
	if slot.is_empty() or not visible or has_confirmation() or _mode != "flow":
		_preview.stop()
		return
	var inverse := get_global_transform().affine_inverse()
	var anchor_ui := (inverse * _flow_screen.get_global_transform()) * anchor
	var area := (inverse * _graph.get_global_transform()) * Rect2(Vector2.ZERO, _graph.size)
	var extent: Vector2 = Preview.PREVIEW_SIZE
	var gap := 12.0
	area = area.grow(-gap)
	var pos := anchor_ui.position + Vector2(anchor_ui.size.x + gap, 0.0)
	if pos.x + extent.x > area.end.x:
		pos.x = anchor_ui.position.x - extent.x - gap
	if pos.x < area.position.x:
		pos.x = anchor_ui.get_center().x - extent.x * 0.5
		pos.y = anchor_ui.end.y + gap
		if pos.y + extent.y > area.end.y:
			pos.y = anchor_ui.position.y - extent.y - gap
	var limit := (area.end - extent).max(area.position)
	_preview.position = pos.clamp(area.position, limit)
	var locked: bool = slot["locked"] or not slot.get("preview_read", true)
	var node: String = slot.get("node_id", "")
	var waiting := "暂无已读画面" if node.begins_with("Prelude:") else "暂无已读台词"
	_preview.start(locked, [] if locked else _history.preview_frames(node), waiting)

func _choose_slot(slot: Dictionary) -> void:
	if has_confirmation() or slot["locked"]:
		return
	if slot.has("entry_id"):
		_pending_entry = slot["entry_id"]
		_ask("是否进入对应剧情？")
	elif slot.get("live_prelude", false):
		_pending_prelude = _history.prelude_live_mark(slot["node_id"])
		if not _pending_prelude.is_empty():
			_ask("是否跳转到对应剧情节点？")
	elif slot.get("can_jump", false) and _history.request_node(slot["node_id"]):
		_ask("是否跳转到对应剧情节点？")


func _choose_line(row_id: String) -> void:
	if not has_confirmation() and _history.request_line(row_id):
		_ask("是否跳转到对应位置？")


func _ask(prompt: String) -> void:
	_focus_before_confirm = get_viewport().gui_get_focus_owner()
	_flow_screen.clear_pointer()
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
			prelude_rewind_requested.emit(_pending_prelude, false)
		return
	var target := _history.confirm()
	if target.is_empty():
		cancel_confirmation()
		_set_notice("书签已失效。")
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
	var end := mini(history_size(), start + LOG_PAGE_SIZE)
	for index in range(start, end):
		_show_log_row(index, _history.log_entry(index))
	_older.disabled = _log_page == 0
	_newer.disabled = _log_page == last
	_pager.text = "%d / %d" % [_log_page + 1, last + 1]
	if history_size() == 0:
		var empty := Label.new()
		empty.text = "还没有已读台词。"
		empty.add_theme_color_override("font_color", MUTED)
		_rows.add_child(empty)
	_scroll.set_deferred("scroll_vertical", 0)


func _last_log_page() -> int:
	return maxi(0, ceili(float(history_size()) / LOG_PAGE_SIZE) - 1)


func _show_log_row(index: int, item: Dictionary) -> void:
	var entry := HBoxContainer.new()
	entry.name = "Line%d" % index
	entry.add_theme_constant_override("separation", 16)
	_rows.add_child(entry)
	var jump := _button(entry, "Jump", "跳转", _choose_line.bind(item["id"]))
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
	_confirm_scrim = _confirm.get_node("Scrim")
	_confirm_card = Panel.new()
	_confirm_card.add_theme_stylebox_override("panel", CARD_STYLE)
	_place(_confirm, _confirm_card, "Card", Rect2(408, 263, 464, 174))
	var card := _confirm_card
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
	for button in [_accept, _cancel]:
		button.mouse_entered.connect(func() -> void:
			if _mode == "flow" and not button.disabled:
				_hover_sound.play()
		)
		button.button_down.connect(func() -> void:
			if _mode == "flow":
				_down_sound.play()
		)
	_cancel.focus_neighbor_left = _cancel.get_path_to(_accept)
	_cancel.focus_neighbor_right = _cancel.get_path_to(_accept)
	_cancel.focus_next = _cancel.get_path_to(_accept)
	_cancel.focus_previous = _cancel.get_path_to(_accept)
	_accept.focus_neighbor_left = _accept.get_path_to(_cancel)
	_accept.focus_neighbor_right = _accept.get_path_to(_cancel)
	_accept.focus_next = _accept.get_path_to(_cancel)
	_accept.focus_previous = _accept.get_path_to(_cancel)
	_confirm.hide()
	_confirm.resized.connect(_place_confirmation)


func _apply_confirmation_style(flow: bool) -> void:
	_confirm_scrim.color = Color(0.097, 0.153, 0.23, 0.52) if flow else Color(0.01, 0.015, 0.024, 0.73)
	_confirm_card.add_theme_stylebox_override("panel", _paper_box(FLOW_PAPER, FLOW_LINE, 8) if flow else CARD_STYLE)
	if flow:
		_prompt.add_theme_color_override("font_color", FLOW_INK)
	else:
		_prompt.remove_theme_color_override("font_color")
	for button in [_accept, _cancel]:
		_style_confirmation_button(button, flow)
	_place_confirmation()


func _place_confirmation() -> void:
	_confirm_card.position = (_confirm.size - _confirm_card.size) * 0.5 if _mode == "flow" else Vector2(408, 263)


func _style_confirmation_button(button: Button, flow: bool) -> void:
	if not flow:
		for key in ["normal", "hover", "pressed", "disabled", "focus"]:
			button.remove_theme_stylebox_override(key)
		for key in ["font_color", "font_hover_color", "font_pressed_color", "font_focus_color", "font_disabled_color"]:
			button.remove_theme_color_override(key)
		return
	var yes := button == _accept
	var regular := FLOW_INK if yes else FLOW_PAPER
	var hover := Color("#344e69") if yes else Color("#f3dcca")
	var pressed := FLOW_RED if yes else Color("#e8c4ae")
	button.add_theme_stylebox_override("normal", _paper_box(regular, FLOW_LINE, 5))
	button.add_theme_stylebox_override("hover", _paper_box(hover, FLOW_RED, 5))
	button.add_theme_stylebox_override("pressed", _paper_box(pressed, FLOW_RED, 5))
	button.add_theme_stylebox_override("disabled", _paper_box(Color("#ddd2c2"), FLOW_LINE, 5))
	button.add_theme_stylebox_override("focus", _paper_box(Color.TRANSPARENT, FLOW_RED, 5))
	var ink := FLOW_PAPER if yes else FLOW_INK
	button.add_theme_color_override("font_color", ink)
	button.add_theme_color_override("font_hover_color", ink)
	button.add_theme_color_override("font_pressed_color", ink)
	button.add_theme_color_override("font_focus_color", ink)
	button.add_theme_color_override("font_disabled_color", Color("#786d60"))


func _paper_box(fill: Color, outline: Color, radius: int) -> StyleBoxFlat:
	var box := StyleBoxFlat.new()
	box.bg_color = fill
	box.border_color = outline
	box.set_border_width_all(1)
	box.set_corner_radius_all(radius)
	return box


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
