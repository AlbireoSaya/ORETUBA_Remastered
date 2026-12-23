extends Control

const Notice := preload("ota_notice_service.gd")
const Data := preload("ota_notice_data.gd")
const H := preload("res://formal/ui/h12.gd")
const Paper := preload("res://formal/ui/ending/paper.gd")
const CANVAS := Vector2(1280, 960)
# Original dimensions from the approved OTA catalog, checked even though the
# remaster now draws its own stationery and action instead of the old atlas.
const PIECES := {
	"if_lt": Vector2(13, 5), "if_lb": Vector2(13, 5),
	"if_rt": Vector2(13, 5), "if_rb": Vector2(13, 5),
	"if_tbar": Vector2(1, 5), "if_bbar": Vector2(1, 5),
	"if_lbar": Vector2(13, 1), "if_rbar": Vector2(13, 1),
	"if_ok2": Vector2(168, 25)
}
const FADE_SECONDS := 0.14

signal resolved(receipt: Dictionary)

var _canvas: Control
var _button: Button
var _button_styles: Array[StyleBox] = []
var _fade: Tween
var _pressed := 0
var _live := false
var _paused := false
var _ready_for_input := false


func _ready() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	_canvas = Control.new()
	_canvas.size = CANVAS
	_canvas.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(_canvas)
	resized.connect(_layout)
	_layout()
	hide()


func active() -> bool:
	return _live


func run(host, location: Dictionary, action: Dictionary) -> Dictionary:
	var at := Notice.cursor(location, action)
	var args: Dictionary = action.get("args", {})
	var identity: Dictionary = host._identity(action, {})
	if at.is_empty():
		return identity.merged({"ok": false, "status": "ota_notice_wrong_source"})
	if args.get("stage") == "voice":
		return identity.merged(_stop_voice(host, at))
	if args.get("stage") != "modal" or _live:
		return identity.merged({"ok": false, "status": "ota_notice_busy_or_bad_phase", "released": false})
	if not is_node_ready() or not is_inside_tree():
		return identity.merged(_result(at, -2, "", "original_renderer_unavailable"))
	var source: Dictionary = Data.ROWS[at.scene]
	var assets := _load_assets(host, location, source.resources)
	if not assets.get("ok"):
		return identity.merged(assets)
	if not _draw_notice(source.caption, assets.images):
		_retire()
		return identity.merged({"ok": false, "status": "ota_notice_original_layout_unavailable"})
	if args.get("se_enabled", true) and not host._muted:
		if host._start_sound("se:0", assets.se, false, 0.0, 0.0) == null:
			host._issue(location, {}, "se", "ota_notice_original_sound_unavailable")
	_live = true
	_pressed = 0
	_ready_for_input = false
	_canvas.modulate.a = 0.0
	show()
	_fade = create_tween()
	_fade.tween_property(_canvas, "modulate:a", 1.0, FADE_SECONDS)
	_fade.tween_callback(func() -> void: _ready_for_input = true)
	if _paused:
		_fade.pause()
	var answer: Dictionary = await resolved
	return identity.merged(answer).merged({"source": "OTA", "scene": at.scene, "site": at.site})


func request_input(event: InputEvent) -> bool:
	if not _live:
		return false
	if event is InputEventKey and event.keycode == KEY_ESCAPE:
		if _ready_for_input and not _paused and event.is_pressed() and not event.is_echo():
			_finish(0, "bucket5")
		return true
	if event is InputEventMouseMotion:
		if _ready_for_input and not _paused:
			_button_frame(2 if _pressed == MOUSE_BUTTON_LEFT else (1 if _inside(event.position) else 0))
		return true
	if not event is InputEventMouseButton or event.button_index not in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_RIGHT]:
		return false
	if _paused or not _ready_for_input:
		return true
	var index: int = event.button_index
	if event.pressed:
		_pressed = index if index == MOUSE_BUTTON_RIGHT or _inside(event.position) else 0
		_button_frame(2 if _pressed == MOUSE_BUTTON_LEFT else 0)
		return true
	var held := _pressed == index
	_pressed = 0
	if held and not event.is_canceled():
		if index == MOUSE_BUTTON_RIGHT:
			_finish(0, "story_selector1")
		elif _inside(event.position):
			_finish(1, "button_1")
	if _live:
		_button_frame(1 if _inside(event.position) else 0)
	return true


func set_paused(paused: bool) -> void:
	_paused = paused
	if paused:
		_pressed = 0
		if _live:
			_button_frame(0)
	if _fade != null and _fade.is_running() and paused:
		_fade.pause()
	elif _fade != null and _fade.is_valid() and not paused:
		_fade.play()


func cancel() -> void:
	if not _live:
		return
	_retire()
	resolved.emit({"ok": false, "status": "superseded", "released": true, "native_result": -1})


func _finish(result: int, input: String) -> void:
	_retire()
	resolved.emit({"ok": true, "status": "ended", "released": true, "native_result": result, "input_intent": input})


func _retire() -> void:
	_live = false
	_ready_for_input = false
	_pressed = 0
	if _fade != null and _fade.is_valid():
		_fade.kill()
	_fade = null
	hide()
	for child in _canvas.get_children():
		_canvas.remove_child(child)
		child.queue_free()
	_button = null
	_button_styles.clear()


func _layout() -> void:
	var factor := minf(size.x / CANVAS.x, size.y / CANVAS.y)
	_canvas.scale = Vector2.ONE * factor
	_canvas.position = (size - CANVAS * factor) * 0.5


func _draw_notice(caption: String, art: Dictionary) -> bool:
	for key: String in PIECES:
		var texture: Texture2D = art.get(key)
		if texture == null or texture.get_size() != PIECES[key]:
			return false

	# Match the native Unlocked card while leaving the original story behind it.
	var veil := ColorRect.new()
	veil.name = "Veil"
	_canvas.add_child(veil)
	veil.mouse_filter = MOUSE_FILTER_IGNORE
	veil.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	H.veil(veil)
	var card := Paper.layer(_canvas, "Card", Rect2(245, 290, 790, 380))
	Paper.box(card, Rect2(Vector2.ZERO, card.size), H.PAPER, Color.TRANSPARENT, 26, 0)
	var sheet := ColorRect.new()
	sheet.name = "Stationery"
	card.add_child(sheet)
	sheet.size = card.size
	H.sheet(sheet, 2, H.PAPER, 8, 19, 45)
	H.pic(card, H.icon("quill", 60), Rect2(44, 42, 30, 30), H.RED)
	var heading := H.label(card, "新篇目已开放", Rect2(86, 27, 0, 60), 35, H.INK, "hui", HORIZONTAL_ALIGNMENT_LEFT, 2)
	H.label(card, "Unlocked", Rect2(98 + heading.get_combined_minimum_size().x, 34, 234, 54), 19, H.RED, "roman", HORIZONTAL_ALIGNMENT_LEFT, 1)
	Paper.rule(card, 44, 101, 702)
	Paper.seal(card, "ota", Rect2(48, 135, 154, 107))

	# All captions are sourced from OTA. Present both names in 34_1 intact.
	var parts := caption.split("\n", true, 1)
	var chapter := parts[0].replace("’‘", "’\n‘")
	var line := parts[1] if parts.size() > 1 else ""
	var px := 33
	for title: String in chapter.split("\n"):
		while px > 22 and H.hui().get_string_size(title, HORIZONTAL_ALIGNMENT_LEFT, -1, px).x > 504:
			px -= 1
	H.label(card, line, Rect2(236, 119, 504, 38), 18, H.MUTED, "sans").name = "Detail"
	H.label(card, chapter, Rect2(236, 157, 504, 102), px, H.INK).name = "Chapter"
	Paper.rule(card, 44, 277, 702)

	# Player forwards the native gestures to request_input. Keep this control
	# visual only so GUI shortcuts cannot bypass the pause and release checks.
	_button = Button.new()
	_button.name = "Acknowledge"
	card.add_child(_button)
	_button.text = "知道了"
	_button.accessibility_name = caption + " 知道了"
	_button.icon = H.icon("check", 23)
	_button.mouse_filter = MOUSE_FILTER_IGNORE
	_button.focus_mode = FOCUS_NONE
	H.button(_button, "red", 23)
	H.rect(_button, 579, 299, 167, 47)
	preload("res://flowchart/flow_ui.gd").center_label(_button)
	for state in ["normal", "hover", "pressed"]:
		_button_styles.append(_button.get_theme_stylebox(state))
	return true


func _inside(point: Vector2) -> bool:
	var local := _button.get_global_transform().affine_inverse() * point
	return Rect2(Vector2.ZERO, _button.size).has_point(local)


func _button_frame(frame: int) -> void:
	if _button.get_theme_stylebox("normal") != _button_styles[frame]:
		_button.add_theme_stylebox_override("normal", _button_styles[frame])


func _load_assets(host, location: Dictionary, rows: Array) -> Dictionary:
	var images := {}
	var se := ""
	for source: Dictionary in rows:
		var kind := "audio" if source.key == "ota:se.lpk:se_ok.ogg" else "image"
		var wanted := {"asset_key": source.key, "use_id": source.use, "site": source.site}
		if kind == "image":
			wanted["role"] = "system.unlock_notice_piece"
		var bound: Dictionary = host._catalog.find(location, wanted, kind, true)
		var path: String = bound.get("files", {}).get("main", "")
		if bound.get("r05_canonical_id") != source.canonical or path.is_empty():
			return {"ok": false, "status": "ota_notice_exact_media_unavailable", "detail": source.key}
		if kind == "audio":
			se = path
		else:
			var leaf := String(source.key).get_slice(":", 2).get_basename()
			var texture: Texture2D = host._catalog.texture(host._catalog.descriptor(bound))
			if texture == null:
				return {"ok": false, "status": "ota_notice_texture_decode_failed", "detail": source.key}
			images[leaf] = texture
	return {"ok": images.size() == 9 and not se.is_empty(), "images": images, "se": se}


func _stop_voice(host, at: Dictionary) -> Dictionary:
	var player: AudioStreamPlayer = host._audio.get("voice")
	var fade: Tween = host._sound_fades.get("voice")
	if fade != null and fade.is_valid():
		fade.kill()
	host._sound_fades.erase("voice")
	if is_instance_valid(player):
		player.remove_meta("start_frame")
		player.remove_meta("play_on_resume")
		player.stop()
	return {"ok": true, "status": "stopped", "site": at.site, "released": true,
		"physical_slot": 6, "loaded_slot_retained": true}


func _result(at: Dictionary, native_result: int, input: String, status: String) -> Dictionary:
	return {"ok": true, "status": status, "released": true, "source": "OTA", "scene": at.scene,
		"site": at.site, "native_result": native_result, "input_intent": input}
