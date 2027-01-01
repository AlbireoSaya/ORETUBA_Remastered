extends ColorRect
## One modal layer. Freeze the owner while the card owns keyboard, mouse and gamepad.
const UI = preload("res://system/system_ui.gd")
const H = preload("res://formal/ui/h12.gd")
var owner_page: Control
var prior: Control
var prior_process: int
var blocked_controls: Array[Array] = []
var card: Panel
var accept: Button
var cancel: Button
var input: LineEdit
var on_accept: Callable
var on_event: Callable
var finished := false


static func create(page: Control, caption: String, detail: String, action: String, task: Callable, height := 308.0, english := "Confirmation"):
	var sheet = new()
	sheet.mount(page, caption, detail, action, task, height, english)
	return sheet


static func issue(page: Control,caption: String,detail: String,hint: String,icon: String,action: String,task: Callable):
	var sheet = create(page,caption,"",action,task,376,"Notice")
	sheet.cancel.text = "返回"
	sheet.cancel.icon = H.icon("back",20)
	sheet.accept.icon = H.icon("loop",20)
	sheet.accept.position.x = 520
	sheet.accept.size.x = 162
	sheet.cancel.position.x = 340
	var tile := Panel.new()
	sheet.card.add_child(tile)
	H.rect(tile,43,128,102,102)
	tile.rotation_degrees = -5
	tile.add_theme_stylebox_override("panel",H.box(Color("#eff4f3"),H.RULE,1,0,4))
	H.pic(tile,H.icon(icon,52),Rect2(25,25,52,52),H.RED)
	var first := H.label(sheet.card,"",Rect2(175,114,490,64),23,H.INK)
	first.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	first.text = detail
	var second := H.label(sheet.card,"",Rect2(175,182,490,77),18,H.MUTED,"sans")
	second.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	second.text = hint
	return sheet


func mount(page: Control, caption: String, detail: String, action: String, task: Callable, height: float, english: String) -> void:
	name = "SystemSheet"
	owner_page = page
	while owner_page.get_parent() is Control and not owner_page.has_method("_open_overlay"):
		owner_page = owner_page.get_parent()
	prior = page.get_viewport().gui_get_focus_owner()
	prior_process = owner_page.process_mode
	process_mode = PROCESS_MODE_ALWAYS
	on_accept = task
	color = Color("#122d48a2")
	z_index = 120
	mouse_force_pass_scroll_events = false
	owner_page.add_child(self)
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	if owner_page.has_method("_set_story_paused") and owner_page._playing and owner_page._overlay == null:
		owner_page._set_story_paused(true)
	# Disabling a process does not remove its Controls from Godot's focus graph.
	# Block all siblings, preserving each existing input policy across dismissal.
	for other in owner_page.get_children():
		if other is Control and other != self:
			blocked_controls.append([other,other.focus_behavior_recursive,other.mouse_behavior_recursive])
			other.focus_behavior_recursive = FOCUS_BEHAVIOR_DISABLED
			other.mouse_behavior_recursive = MOUSE_BEHAVIOR_DISABLED
	owner_page.process_mode = PROCESS_MODE_DISABLED
	card = Panel.new()
	add_child(card)
	if height == 960.0:
		H.rect(card,0,0,1280,960)
		card.add_theme_stylebox_override("panel",StyleBoxEmpty.new())
		return
	H.veil(self)
	H.rect(card, 280, (960 - height) / 2, 720, height)
	UI.paper_card(card)
	H.pic(card,H.icon("quill",60),Rect2(39,37,30,30),H.RED)
	var title := label(caption,Rect2(81,20,0,62),35)
	title.name = "Caption"
	var tail := 94.0 + title.get_combined_minimum_size().x
	if tail < 517.0:
		var en := H.label(card,"",Rect2(tail,27,598-tail,57),19,H.RED,"roman")
		en.clip_text = true
		en.text = english
	var close := button("",Rect2(626,26,52,52),dismiss,"flat")
	close.name = "Close"
	close.icon = H.icon("close",26)
	close.tooltip_text = "关闭"
	close.accessibility_name = "关闭"
	for y in [95.0,height-96.0]:
		var rule := ColorRect.new()
		card.add_child(rule)
		rule.mouse_filter = Control.MOUSE_FILTER_IGNORE
		rule.color = H.RULE
		H.rect(rule,40,y,640,1)
	var body := label("", Rect2(42, 90, 638, height - 174), 22)
	body.name = "Body"
	body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	body.add_theme_constant_override("line_spacing", 5)
	body.text = detail
	cancel = button("取消" if not action.is_empty() else "知道了", Rect2(362 if not action.is_empty() else 514, height-74, 162, 48), dismiss)
	cancel.name = "Cancel"
	# The owner may replace this button with Return or Continue Reading.
	_style_cancel.call_deferred()
	accept = button(action, Rect2(537, height-74, 145, 48), resolve, "red")
	accept.name = "Accept"
	accept.visible = not action.is_empty()
	accept.icon = H.icon("check",20)
	if H.hui().get_string_size(action,HORIZONTAL_ALIGNMENT_LEFT,-1,22).x > 94:
		accept.icon = null
	if action.is_empty():
		cancel.icon = H.icon("check",20)
	(close if not action.is_empty() else cancel).grab_focus()
	if not page.get_meta("reduce_motion", false):
		H.fade_in(card, 0.19)


func _style_cancel() -> void:
	if not finished and is_instance_valid(cancel) and cancel.text == "取消":
		H.button(cancel, "cancel", 22)
		if cancel.icon == H.icon("check",20):
			cancel.icon = H.icon("back",20)


func label(caption: String, bounds: Rect2, pixels: int) -> Label:
	var text := Label.new()
	text.text = caption
	text.mouse_filter = MOUSE_FILTER_IGNORE
	text.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	card.add_child(text)
	H.font(text, pixels, H.INK)
	H.rect(text, bounds.position.x, bounds.position.y, bounds.size.x, bounds.size.y)
	return text


func button(caption: String, bounds: Rect2, action: Callable, kind := "normal") -> Button:
	var b := Button.new()
	card.add_child(b)
	H.button(b, kind, 22)
	b.text = caption
	H.rect(b, bounds.position.x, bounds.position.y, bounds.size.x, bounds.size.y)
	b.pressed.connect(action)
	return b


func editor(content: String, limit: int, hint: String) -> LineEdit:
	input = LineEdit.new()
	input.max_length = limit
	input.text = content
	input.placeholder_text = hint
	input.clear_button_enabled = true
	input.context_menu_enabled = false
	card.add_child(input)
	style_editor(input)
	H.rect(input, 42, card.size.y - 147, 635, 54)
	input.text_submitted.connect(func(_s: String) -> void: resolve())
	input.grab_focus()
	input.caret_column = content.length()
	return input


static func style_editor(edit: LineEdit) -> void:
	H.font(edit, 22, H.INK, "sans")
	edit.add_theme_color_override("caret_color", H.RED)
	edit.context_menu_enabled = false
	edit.add_theme_icon_override("clear",H.icon("close",20))
	edit.add_theme_color_override("clear_button_color",H.MUTED)
	edit.add_theme_color_override("clear_button_color_pressed",H.RED)
	edit.add_theme_color_override("font_placeholder_color", H.MUTED)
	edit.add_theme_color_override("font_selected_color", Color.WHITE)
	edit.add_theme_color_override("selection_color", H.INK)
	for style: String in ["normal", "focus"]:
		var box := H.box(Color("#fffefa"), H.RED if style == "focus" else H.RULE, 1)
		box.content_margin_left = 12
		box.content_margin_right = 12
		edit.add_theme_stylebox_override(style, box)


func resolve() -> void:
	if finished or accept.disabled:
		return
	var task := on_accept
	dismiss()
	if task.is_valid():
		task.call()


func dismiss() -> void:
	if finished:
		return
	finished = true
	for record in blocked_controls:
		if is_instance_valid(record[0]):
			record[0].focus_behavior_recursive = record[1]
			record[0].mouse_behavior_recursive = record[2]
	blocked_controls.clear()
	owner_page.process_mode = prior_process as ProcessMode
	if owner_page.has_method("_set_story_paused") and owner_page._playing and owner_page._overlay == null:
		owner_page._set_story_paused(false)
	hide()
	name = "Dismissed%s" % get_instance_id()
	queue_free()
	if is_instance_valid(prior) and prior.is_visible_in_tree():
		prior.grab_focus()


func _input(event: InputEvent) -> void:
	if finished:
		return
	if event.is_action_pressed("ui_cancel") or (event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_RIGHT):
		get_viewport().set_input_as_handled()
		if event.is_pressed():
			dismiss()
	elif on_event.is_valid() and on_event.call(event):
		get_viewport().set_input_as_handled()
	elif event.is_action_pressed("ui_focus_next") or event.is_action_pressed("ui_focus_prev"):
		var targets := card.find_children("*", "Control", true, false).filter(func(c: Control) -> bool:
			return c.is_visible_in_tree() and c.focus_mode == FOCUS_ALL and not (c is BaseButton and c.disabled))
		if targets.is_empty():
			return
		var i := targets.find(get_viewport().gui_get_focus_owner())
		targets[posmod(i + (1 if event.is_action_pressed("ui_focus_next") else -1), targets.size())].grab_focus()
		get_viewport().set_input_as_handled()
