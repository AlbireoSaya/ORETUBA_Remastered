extends Control

signal completed(receipt: Dictionary)

enum Phase { IDLE, OPENING, SCROLLING, RETURNING, CANCELLING }

const Takashi := preload("res://formal/takashi_display.gd")

var _matte: ColorRect
var _canvas: Control
var _bgm: AudioStreamPlayer
var _program: Dictionary
var _rows: Array[Dictionary] = []
var _groups: Array[Dictionary] = []
var _fonts: Dictionary
var _phase := Phase.IDLE
var _elapsed := 0.0
var _position := 0
var _started := false
var _paused := false
var _cancel_input := ""
var _cancel_alpha := 1.0


func _ready() -> void:
	mouse_filter = MOUSE_FILTER_IGNORE
	_matte = ColorRect.new()
	_matte.color = Color.BLACK
	_matte.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(_matte)
	_matte.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_canvas = Control.new()
	_canvas.mouse_filter = MOUSE_FILTER_IGNORE
	_canvas.clip_contents = true
	_matte.add_child(_canvas)
	_bgm = AudioStreamPlayer.new()
	if not Engine.has_meta(&"wingless_movie_recording"):
		_bgm.bus = "FormalMusic"
	add_child(_bgm)
	resized.connect(_layout)
	hide()
	set_process(false)


func active() -> bool:
	return _phase != Phase.IDLE


func play(program: Dictionary, catalog) -> Dictionary:
	if active():
		return {"ok": false, "status": "movie_busy"}
	if not _validate(program) or not _load_layers(program, catalog):
		_release_layers()
		return {"ok": false, "status": "ota_staff_assets_unavailable", "did_start": false, "released": true}
	_program = program
	_started = true
	_cancel_input = ""
	_position = 0
	_matte.modulate.a = 0.0
	_layout()
	_begin(Phase.OPENING)
	_bgm.volume_db = 0.0
	_bgm.play()
	_bgm.stream_paused = _paused
	show()
	set_process(true)
	return await completed


func _validate(program: Dictionary) -> bool:
	return (int(program.get("width", 0)) == 800 and int(program.get("height", 0)) == 600
		and int(program.get("duration", 0)) > 0 and int(program.get("extent", 0)) > 0
		and int(program.get("end_fade", 0)) > 0
		and program.get("rows") is Array and not program.rows.is_empty()
		and program.get("groups") is Array and not program.groups.is_empty())


func _load_layers(program: Dictionary, catalog) -> bool:
	var background := _texture(program.get("background", ""), catalog)
	var music: AudioStream = catalog.audio(program.get("bgm", ""))
	if background == null or background.get_size() != Vector2(800, 600) or music == null:
		return false
	_add_image(background, Vector2.ZERO)
	if music is AudioStreamOggVorbis:
		music.loop = false
	_bgm.stream = music
	for spec: Dictionary in program.groups:
		var texture := _texture(spec.get("file", ""), catalog)
		if texture == null or texture.get_size() != Vector2(float(spec.width), float(spec.height)):
			return false
		var node := _add_image(texture, Vector2(float(spec.x), float(spec.y)))
		node.hide()
		node.modulate.a = 0.0
		_groups.append({"node": node, "spec": spec, "phase": 0, "since": 0.0})
	for row: Dictionary in program.rows:
		if not _add_row(row, catalog):
			return false
	return true


func _texture(path: String, catalog) -> Texture2D:
	return catalog.texture({"files": {"main": path}})


func _add_image(texture: Texture2D, point: Vector2) -> TextureRect:
	var image := TextureRect.new()
	image.texture = texture
	image.mouse_filter = MOUSE_FILTER_IGNORE
	image.position = point
	image.size = texture.get_size()
	_canvas.add_child(image)
	return image


func _add_row(row: Dictionary, catalog) -> bool:
	var node: Control
	var display_size: Vector2
	if row.get("kind") == "gtext":
		var texture := _texture(row.get("file", ""), catalog)
		if texture == null:
			return false
		display_size = texture.get_size()
		node = _add_image(texture, Vector2.ZERO)
	else:
		var face: String = row.get("face", "ＭＳ Ｐゴシック")
		if not _fonts.has(face):
			var font := SystemFont.new()
			font.font_names = PackedStringArray([face, "MS PGothic", "MS Gothic"])
			_fonts[face] = font
		var typeface: Font = _fonts[face]
		var fontsize := int(row.get("size", 24))
		var text := Takashi.credit_role(row)
		var label := Label.new()
		label.add_theme_font_override("font", typeface)
		label.add_theme_font_size_override("font_size", fontsize)
		label.add_theme_color_override("font_color", Color.WHITE)
		label.text = text
		label.mouse_filter = MOUSE_FILTER_IGNORE
		display_size = typeface.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, fontsize)
		_canvas.add_child(label)
		node = label
	var free := 800.0 - display_size.x - float(row.layout)
	var aligned := free if int(row.align) == 2 else floorf(free * 0.5) if int(row.align) == 1 else 0.0
	node.position = Vector2(float(row.x) + float(row.layout) + aligned, float(row.y))
	node.hide()
	_rows.append({"node": node, "y": float(row.y), "height": maxf(display_size.y, 1.0)})
	return true


func _process(delta: float) -> void:
	if _paused:
		return
	_elapsed += delta * 1000.0
	match _phase:
		Phase.OPENING:
			var ratio := _fraction(_program.get("entry_transition_ms", 0.0))
			_matte.modulate.a = ratio
			if ratio >= 1.0:
				_begin(Phase.SCROLLING)
		Phase.SCROLLING:
			var alpha := _update_roll()
			if alpha <= 0.0:
				_begin(Phase.RETURNING)
		Phase.RETURNING:
			var ratio := _fraction(_program.get("return_transition_ms", 0.0))
			_matte.modulate.a = 1.0 - ratio
			if ratio >= 1.0:
				_finish("ended")
		Phase.CANCELLING:
			var ratio := _fraction(_program.get("cancel_fade_ms", 0.0))
			_matte.modulate.a = _cancel_alpha * (1.0 - ratio)
			_bgm.volume_db = linear_to_db(maxf(1.0 - ratio, 0.0001))
			if ratio >= 1.0:
				_finish("cancelled")


func _update_roll() -> float:
	var duration := float(_program.duration)
	var extent := float(_program.extent)
	_position = int(_elapsed / duration * extent)
	var fade_elapsed := _elapsed - duration - float(_program.end_hold)
	var opacity := 1.0 - floorf(clampf(fade_elapsed / float(_program.end_fade), 0.0, 1.0) * 255.0) / 255.0
	for entry in _groups:
		_update_group(entry)
	for row in _rows:
		var top := float(row.y) - _position
		var node: Control = row.node
		node.visible = opacity > 0.0 and top < 600.0 and top + float(row.height) > 0.0
		if node.visible:
			node.position.y = top
			node.modulate.a = opacity
	return opacity


func _update_group(entry: Dictionary) -> void:
	var node: TextureRect = entry.node
	var spec: Dictionary = entry.spec
	match int(entry.phase):
		0:
			if _position >= int(spec.begin):
				entry.phase = 1
				entry.since = _elapsed
		1:
			var rise := clampf((_elapsed - float(entry.since)) / maxf(float(spec.fade_in), 1.0), 0.0, 1.0)
			node.modulate.a = floorf(rise * 255.0) / 255.0
			if rise >= 1.0:
				entry.phase = 2
		2:
			if _position >= int(spec.end):
				entry.phase = 3
				entry.since = _elapsed
		3:
			var fall := clampf((_elapsed - float(entry.since)) / maxf(float(spec.fade_out), 1.0), 0.0, 1.0)
			node.modulate.a = floorf((1.0 - fall) * 255.0) / 255.0
			if fall >= 1.0:
				entry.phase = 4
	node.visible = node.modulate.a > 0.0


func skip(input_name: String) -> bool:
	if input_name == "player_skip" and active():
		if _phase == Phase.CANCELLING:
			return true
	elif input_name != "escape" or _phase != Phase.SCROLLING:
		return false
	_cancel_input = input_name
	_cancel_alpha = _matte.modulate.a
	_begin(Phase.CANCELLING)
	return true


func cancel() -> void:
	if active():
		_finish("superseded")


func set_paused(paused: bool) -> void:
	_paused = paused
	_bgm.stream_paused = paused


func _fraction(duration: float) -> float:
	return clampf(_elapsed / maxf(duration, 1.0), 0.0, 1.0)


func _begin(phase: Phase) -> void:
	_phase = phase
	_elapsed = 0.0


func _layout() -> void:
	var source_size := Vector2(800, 600)
	var factor := minf(size.x / source_size.x, size.y / source_size.y)
	_canvas.size = source_size
	_canvas.scale = Vector2.ONE * factor
	_canvas.position = (size - source_size * factor) * 0.5


func _release_layers() -> void:
	for child in _canvas.get_children():
		_canvas.remove_child(child)
		child.queue_free()
	_rows.clear()
	_groups.clear()
	_bgm.stop()
	_bgm.stream = null


func _finish(state: String) -> void:
	_begin(Phase.IDLE)
	set_process(false)
	hide()
	_release_layers()
	completed.emit({"ok": state in ["ended", "cancelled"], "state": state, "status": state,
		"did_start": _started, "released": true, "input_released": true, "scroll_position": _position,
		"original_cleanup_completed": state in ["ended", "cancelled"],
		"cancel_input": _cancel_input if state == "cancelled" else ""})
