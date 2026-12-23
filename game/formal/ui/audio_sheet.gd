extends Node
## The audition sheet uses the same fourteen decoded streams and bus as the controls.
const FX := preload("res://formal/ui/interface_audio.gd")
const H := preload("res://formal/ui/h12.gd")
const Sheet := preload("res://system/sheet.gd")
var _rows := {}
var _mix: Button
var _note: Label
var _sheet
var _page
var _previous := 0.8

static func open(page: Control) -> void:
	if not is_instance_valid(FX._live):
		return
	var sheet = Sheet.create(page,"界面音效","","",Callable(),624.0,"")
	var list = new()
	list.name = "AudioList"
	sheet.add_child(list)
	list._build(sheet,page)

func _build(sheet, page) -> void:
	_sheet = sheet
	_page = page
	sheet.cancel.hide()
	FX._live._selection_open = true
	FX._live._stop()
	for i in FX.TONES.size():
		var key: String = FX.TONES.keys()[i]
		var b: Button = sheet.button(FX.TONES[key],Rect2(43+323*(i%2),111+floori(i/2.0)*57,311,47),_listen.bind(key))
		b.name = "Listen_" + key
		b.set_meta("ui_tone","silent")
		b.accessibility_name = "试听" + FX.TONES[key]
		b.add_theme_constant_override("h_separation",12)
		H.font(b,19,H.INK,"sans")
		_rows[key] = b
	_mix = sheet.button("静音",Rect2(363,550,132,47),_toggle)
	_mix.set_meta("ui_tone","silent")
	var volume: Button = sheet.button("音量设置",Rect2(510,550,169,47),_volume,"red")
	volume.name = "VolumeSettings"
	volume.icon = H.icon("settings",20)
	volume.set_meta("ui_tone","silent")
	_note = H.label(sheet.card,"",Rect2(42,532,317,78),17,H.MUTED,"sans")
	_note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	FX._live.audition_changed.connect(_refresh)
	_refresh("")
	_rows.hover.grab_focus()

func _volume() -> void:
	_sheet.dismiss()
	_page._activate(3)
	var slider: Control = _page._pages[3].find_child("Slider",true,false)
	if slider != null:
		slider.grab_focus()

func _listen(key: String) -> void:
	if not FX.audition(key):
		_note.text = "请开启主音量、界面音量和操作音效。" if key != "hover" or _page._values.hover_sound else "请在声音设置中开启悬停提示音。"
	else:
		_note.text = ""

func _toggle() -> void:
	if _page._values.ui_volume > 0:
		_previous = _page._values.ui_volume
		_page._change("ui_volume",0.0)
	else:
		_page._change("ui_volume",_previous)
	_refresh("")

func _refresh(key: String) -> void:
	var muted: bool = _page._values.ui_volume <= 0
	_mix.text = "恢复" if muted else "静音"
	_mix.icon = H.icon("mute" if muted else "sound",20)
	for k: String in _rows:
		var b: Button = _rows[k]
		b.icon = H.icon("pause" if k == key else "start",19)
		b.add_theme_color_override("font_color",H.RED if k == key else H.INK)

func _exit_tree() -> void:
	if is_instance_valid(FX._live):
		FX._live._selection_open = false
		FX.stop_audition()
