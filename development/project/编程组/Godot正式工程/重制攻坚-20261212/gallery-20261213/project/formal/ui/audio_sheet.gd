extends Node
## r12 / 079. Keep the system layer's focus isolation and return to the real sound tab.
const FX := preload("res://formal/ui/interface_audio.gd")
const H := preload("res://formal/ui/h12.gd")
const Sheet := preload("res://system/sheet.gd")
const HINT := "点击试听，再次点击停止。音量随主音量和界面音量变化。"
const HELP := "方向键选音效，回车试听或停止。静音仅影响界面，按 Esc 返回。"
var _rows := {}
var _note: Label
var _mix: Button
var _sheet
var _page: Control
var _keyboard := false

static func open(page: Control) -> void:
	if not is_instance_valid(FX._live):
		return
	var sheet = Sheet.create(page, "界面音效", "", "", Callable(), 960.0)
	var list = new()
	list.name = "AudioList"
	sheet.add_child(list)
	list._build(sheet, page)

func _build(sheet, page: Control) -> void:
	_sheet = sheet
	_page = page
	var card: Panel = sheet.card
	card.add_theme_stylebox_override("panel", StyleBoxEmpty.new())
	H.paper(card)
	var heading := H.heading(card, "界面音效", "Sound effects", _help, sheet.dismiss)
	sheet.cancel = heading.get_node("Back")
	var rows := Control.new()
	rows.name = "Audition"
	rows.set_meta("ui_no_hover",true)
	rows.mouse_filter = Control.MOUSE_FILTER_IGNORE
	card.add_child(rows)
	H.rect(rows,49,152,1182,679)
	for i in FX.TONES.size():
		var key: String = FX.TONES.keys()[i]
		var b := Button.new()
		b.name = "Listen_" + key
		b.set_meta("ui_tone", "silent")
		b.accessibility_name = FX.TONES[key]
		rows.add_child(b)
		H.rect(b,606 * int(i >= 7),98.5 * (i % 7),576,88.5)
		H.button(b,"flat",25)
		b.add_theme_stylebox_override("normal",H.box(Color("#fffdf59e"),Color.TRANSPARENT,0,0))
		for state: String in ["hover","pressed"]:
			b.add_theme_stylebox_override(state,H.box(Color("#f5e9cc"),Color.TRANSPARENT,0,0))
		b.draw.connect(_draw.bind(b, key, i))
		b.pressed.connect(_listen.bind(key))
		_rows[key] = b
	H.pic(card,H.icon("music",18),Rect2(49,893,18,18),H.MUTED)
	_note = H.label(card,HINT,Rect2(76,874,838,56),18,H.INK,"sans")
	_mix = sheet.button("静音",Rect2(934,878,118,47),_toggle)
	_mix.set_meta("ui_tone","silent")
	var volume: Button = sheet.button("音量设置",Rect2(1064,878,168,47),_volume,"red")
	volume.name = "VolumeSettings"
	volume.icon = H.icon("settings",20)
	volume.set_meta("ui_tone","paper")
	for b: Button in [_mix,volume]:
		b.add_theme_constant_override("h_separation",9)
	FX._live.audition_changed.connect(_refresh)
	_refresh("")
	_set_keyboard(false)
	_rows.hover.grab_focus()
	H.fade_in(card,0.18)

func _set_keyboard(enabled: bool) -> void:
	_keyboard = enabled
	var style := H.box(Color.TRANSPARENT,H.RED,2 if enabled else 0,2)
	for b: Button in _sheet.card.find_children("*","Button",true,false):
		b.add_theme_stylebox_override("focus",style)

func _input(event: InputEvent) -> void:
	if _sheet.finished:
		return
	if _keyboard and event is InputEventMouse:
		_set_keyboard(false)
	elif not _keyboard and (event is InputEventKey or event is InputEventJoypadButton or event is InputEventJoypadMotion):
		_set_keyboard(true)
	if event.is_action_pressed("ui_cancel") or (event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_RIGHT and event.pressed):
		FX.cue("back")
	if event is InputEventKey and event.keycode == KEY_F1 and event.pressed and not event.echo:
		_help()
		get_viewport().set_input_as_handled()

func _help() -> void:
	_note.text = HINT if _note.text == HELP else HELP
	_note.add_theme_color_override("font_color", H.RED if _note.text == HELP else H.INK)

func _volume() -> void:
	_sheet.dismiss()
	if _page.has_method("_activate"):
		_page._activate(3)
		var slider: Control = _page._pages[3].find_child("Slider",true,false)
		if slider != null:
			slider.grab_focus()

func _draw(b: Button, key: String, i: int) -> void:
	var active: bool = is_instance_valid(FX._live) and FX._live._solo == key
	var hot := active or b.is_hovered()
	var bars := H.RED if active else Color("#8fabb8")
	if active:
		b.draw_rect(Rect2(2,2,572,84),Color("#f5e9cc"))
	b.draw_texture(H.icon("pause" if active else "start",23),Vector2(24,33),H.RED)
	b.draw_string(H.roman(), Vector2(65,51), "%02d" % (i + 1), HORIZONTAL_ALIGNMENT_LEFT,-1,17,H.MUTED)
	b.draw_string(H.hui(), Vector2(102,53), FX.TONES[key], HORIZONTAL_ALIGNMENT_LEFT,-1,25,H.RED if hot else H.INK)
	for j in 18:
		var half := 2.0 + floorf(10.0 * (1.0 + cos(j * (i+1) * 7)))/2.0
		b.draw_line(Vector2(448+6*j,44-half),Vector2(448+6*j,44+half),bars,2)
	b.draw_dashed_line(Vector2(0,88),Vector2(576,88),H.RED if hot else H.RULE,1,3)

func _listen(key: String) -> void:
	if FX._live._quiet:
		_note.text = "界面音效已静音。请先点击下方的「开启音效」。"
		_note.add_theme_color_override("font_color",H.RED)
		return
	var ok := FX.audition(key)
	_note.text = HINT if ok else "请先在音量设置中开启主音量和界面音量。"
	_note.add_theme_color_override("font_color",H.INK if ok else H.RED)
	_refresh("")

func _toggle() -> void:
	FX._live._quiet = not FX._live._quiet
	FX.sync_mix()
	_note.text = HINT
	_note.add_theme_color_override("font_color",H.INK)
	if not FX._live._quiet:
		FX.cue("ok")
	_refresh("")

func _refresh(_key: String) -> void:
	if not is_instance_valid(FX._live):
		return
	_mix.text = "开启音效" if FX._live._quiet else "静音"
	_mix.icon = H.icon("mute" if FX._live._quiet else "sound",20)
	H.font(_mix,18 if FX._live._quiet else 22,H.INK)
	for b: Button in _rows.values():
		b.queue_redraw()

func _exit_tree() -> void:
	FX.stop_audition()
