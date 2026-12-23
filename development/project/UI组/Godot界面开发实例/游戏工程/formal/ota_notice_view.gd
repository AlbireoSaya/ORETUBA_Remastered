extends Control

const Notice := preload("ota_notice_service.gd")
const Data := preload("ota_notice_data.gd")
const CANVAS := Vector2(800, 600)
const BUTTON_SIZE := Vector2(56, 25)
const FADE_SECONDS := 0.14

signal resolved(receipt: Dictionary)

var _canvas: Control
var _button: TextureRect
var _button_image: AtlasTexture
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
	_button_image = null


func _layout() -> void:
	var factor := minf(size.x / CANVAS.x, size.y / CANVAS.y)
	_canvas.scale = Vector2.ONE * factor
	_canvas.position = (size - CANVAS * factor) * 0.5


func _draw_notice(caption: String, art: Dictionary) -> bool:
	var label := Label.new()
	label.text = caption
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.add_theme_font_size_override("font_size", 18)
	label.mouse_filter = MOUSE_FILTER_IGNORE
	_canvas.add_child(label)
	var inner := label.get_minimum_size().max(Vector2(194, 69))
	var panel_size := (inner + Vector2(58, 65)).ceil()
	var top_left := ((CANVAS - panel_size) * 0.5).floor()
	var skin := _panel_skin(Vector2i(panel_size), art)
	var atlas: Texture2D = art.get("if_ok2")
	if skin == null or atlas == null or atlas.get_size() != Vector2(168, 25):
		return false
	var panel := _image(skin, Rect2(top_left, panel_size))
	_canvas.move_child(panel, 0)
	label.position = top_left + Vector2(29, 17)
	label.size = inner
	_button_image = AtlasTexture.new()
	_button_image.atlas = atlas
	_button_image.region = Rect2(Vector2.ZERO, BUTTON_SIZE)
	_button = _image(_button_image, Rect2(top_left + Vector2(floorf((panel_size.x - BUTTON_SIZE.x) * 0.5),
		panel_size.y - 40.0), BUTTON_SIZE))
	return true


func _image(texture: Texture2D, box: Rect2) -> TextureRect:
	var view := TextureRect.new()
	view.texture = texture
	view.mouse_filter = MOUSE_FILTER_IGNORE
	view.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	view.position = box.position
	view.size = box.size
	_canvas.add_child(view)
	return view


func _panel_skin(box: Vector2i, art: Dictionary) -> Texture2D:
	var raster := Image.create_empty(box.x, box.y, false, Image.FORMAT_RGBA8)
	raster.fill(Color("#11222d80"))
	for entry: Array in [["lt", 0, 0], ["rt", box.x - 13, 0], ["lb", 0, box.y - 5],
			["rb", box.x - 13, box.y - 5], ["tbar", 13, 0], ["bbar", 13, box.y - 5],
			["lbar", 0, 5], ["rbar", box.x - 13, 5]]:
		var texture: Texture2D = art.get("if_" + entry[0])
		if texture == null:
			return null
		var part := texture.get_image()
		match entry[0]:
			"tbar", "bbar":
				part.resize(box.x - 26, 5, Image.INTERPOLATE_NEAREST)
			"lbar", "rbar":
				part.resize(13, box.y - 10, Image.INTERPOLATE_NEAREST)
		part.convert(Image.FORMAT_RGBA8)
		raster.blit_rect(part, Rect2i(Vector2i.ZERO, part.get_size()), Vector2i(entry[1], entry[2]))
	return ImageTexture.create_from_image(raster)


func _inside(point: Vector2) -> bool:
	var local := _canvas.get_global_transform().affine_inverse() * point
	return _button.get_rect().has_point(local)


func _button_frame(frame: int) -> void:
	_button_image.region = Rect2(Vector2(BUTTON_SIZE.x * frame, 0), BUTTON_SIZE)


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
