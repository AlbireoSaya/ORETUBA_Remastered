extends Control

# A single focus surface keeps the whole inspector operable from the keyboard.
# Each hit rectangle is also the draw rectangle, in 1440 × 1080 canvas units.
const PAGE := Vector2(1440, 1080)
const CARD := Vector2(552, 1024)
const Layout := preload("res://menu/layout.gd")
const INK := Color("213c56")
const SUB := Color("526e83")
const TRACK := Color("cbdde7")
const PAPER := Color("f8fcfff9")
const WARM := Color("db8b5a")
const ROW_KEYS := ["blink", "gaze", "smile", "head", "breath", "wind", "hair", "scarf", "snow", "mist"]
const LABELS := ["眨眼频率", "视线", "微笑", "转头", "呼吸", "风力", "发丝"]
const NOTICE_TITLES := ["开始游戏", "继续游戏", "读取存档", "流程图", "鉴赏模式", "系统设置", "退出试演"]
const PEOPLE := ["渡来明日香", "山科京", "玉泉日和子", "凤鸣", "香田亚衣", "羽田小鸠", "林田美咲", "标题画"]
const SCENES := [
	"夏日风信", "冬日回眸", "烟店窗口", "夕照微笑", "灯下围巾", "躲在身后",
	"清晨扎发", "低头浅笑", "肩后回望", "带泪的笑", "敲门重逢", "雪光心愿",
	"一怀传单", "天台午餐", "初晴 · 四人",
]
const SHORTCUTS := ["1", "2", "3", "", "4", "", "5", "", "6", "", "7", "", "8", "", "9"]
const GROUP := 14
const SCENE_Y := 67
const SCENE_PITCH := 40
const SCENE_HEIGHT := 35
const ROW_HEIGHT := 33
const RATES := [0.25, 0.5, 1.0, 2.0]
const RATE_TEXT := ["0.25×", "0.5×", "1×", "2×"]

var _director
var _font: Font
var _accent := Color("177c86")
var _wash := Color("e0f1f0")
var _origin := Vector2.ZERO
var _scene_index := 0
var _shown_scene := -1
var _notice := -1
var _entries: Array[Dictionary] = []
var _boxes: Dictionary = {}
var _hover := -1
var _pressed := -1
var _keyboard := -1
var _remember: Dictionary = {}
var _clock := "00:00.0"
var _fps := "--"
var _since := 0.0


func setup(director: Node) -> void:
	_director = director
	size = PAGE
	focus_mode = Control.FOCUS_ALL
	mouse_filter = Control.MOUSE_FILTER_STOP
	if ResourceLoader.exists("res://art/studio.otf"):
		_font = load("res://art/studio.otf") as Font
	if _font == null:
		var fallback := SystemFont.new()
		fallback.font_names = PackedStringArray(["Noto Sans SC", "Microsoft YaHei UI", "Microsoft YaHei"])
		_font = fallback
	mouse_exited.connect(_clear_hover)
	hide()


func set_scene_index(index: int) -> void:
	_scene_index = clampi(index, 0, SCENES.size() - 1)


func sync(summer: bool, opened: bool, notice_index: int) -> void:
	if _scene_index < 2:
		_scene_index = 0 if summer else 1
	var changed := not visible or _shown_scene != _scene_index or _notice != notice_index
	var follow_scene := visible and _notice < 0 and notice_index < 0 and _keyboard > 0 and _keyboard <= SCENES.size()
	visible = opened or notice_index >= 0
	_shown_scene = _scene_index
	_notice = notice_index
	if not visible:
		_pressed = -1
		_keyboard = -1
		_clear_hover()
		return
	if changed:
		_pressed = -1
		_keyboard = 1 + _scene_index if follow_scene else -1
		_clear_hover()
		_since = 1.0
	_accent = Color("117883") if _scene_index != 1 else Color("4463a1")
	_wash = Color("deefee") if _scene_index != 1 else Color("e3ebfb")
	_build()
	grab_focus()
	queue_redraw()


func _add(command: String, caption: String, box: Rect2, kind := "button") -> void:
	_entries.append({"id": command, "caption": caption, "box": box, "kind": kind})


func _build() -> void:
	_entries.clear()
	if _notice >= 0:
		_origin = Vector2(410, 408)
		_add("close", "Esc  返回", Rect2(38, 175, 252, 58))
		if _notice == 6:
			_add("quit", "Enter  退出", Rect2(306, 175, 276, 58), "primary")
		else:
			_add("panel", "F1  动作调校", Rect2(306, 175, 276, 58), "primary")
		return
	_origin = Vector2(858 if Layout.panel_right(_scene_index) else 30, 28)
	_add("panel", "F1  收起", Rect2(410, 13, 116, 41))
	for i in SCENES.size():
		var y := SCENE_Y + (i >> 1) * SCENE_PITCH
		var box := Rect2(152 + (i % 2) * 192, y, 376 if i == GROUP else 184, SCENE_HEIGHT)
		var prefix: String = SHORTCUTS[i] + "   " if not SHORTCUTS[i].is_empty() else ""
		_add("scene:%d" % i, prefix + SCENES[i], box, "scene")
	_add("original", "F2  原图", Rect2(24, 395, 120, 40))
	_add("wire", "F3  网格", Rect2(152, 395, 120, 40))
	_add("pause", "F4  播放" if _director.paused else "F4  定格", Rect2(280, 395, 120, 40))
	_add("title", "H  隐藏" if _director.title else "H  显示", Rect2(408, 395, 120, 40))
	for i in RATES.size():
		_add("speed" + str(i), RATE_TEXT[i], Rect2(90 + i * 86, 444, 78, 38), "rate")
	_add("step", "逐帧", Rect2(434, 444, 94, 38))
	var names := LABELS + _environment()
	for i in ROW_KEYS.size():
		var y := 518 + ROW_HEIGHT * i + (34 if i >= 5 else 0)
		_add(ROW_KEYS[i], names[i], Rect2(25, y, 149, ROW_HEIGHT), "toggle")
		_add(ROW_KEYS[i], "", Rect2(180, y, 262, ROW_HEIGHT), "slider")
	_add("blink", "B  眨眼", Rect2(24, 891, 160, 40), "cue")
	_add("gust", "G  阵风", Rect2(196, 891, 160, 40), "cue")
	var greeting := "回应"
	if _scene_index == 0:
		greeting = "笑颜"
	elif _scene_index == 1:
		greeting = "回眸"
	_add("greeting", "R  " + greeting, Rect2(368, 891, 160, 40), "cue")
	var full := get_window().mode == Window.MODE_FULLSCREEN
	_add("fullscreen", "F11  窗口" if full else "F11  全屏", Rect2(24, 940, 160, 40))
	_add("reset", "恢复默认", Rect2(196, 940, 160, 40))
	_add("confirm_exit", "退出试演", Rect2(368, 940, 160, 40))


func _environment() -> Array:
	match _scene_index:
		0: return ["飘带", "飞叶", "日光"]
		1: return ["围巾", "飘雪", "白雾"]
		GROUP: return ["翼与袖", "白羽", "柔光"]
		_: return ["衣饰", "飘动", "光影"]


func update_clock(delta: float, frame: Dictionary) -> void:
	_since += delta
	if _since < 0.1 or _notice >= 0:
		return
	_since = 0.0
	var ticks := floori(float(frame.get("t", 0.0)) * 10.0)
	_clock = "%02d:%02d.%d" % [floori(ticks / 600.0), floori(ticks / 10.0) % 60, ticks % 10]
	var fps := Engine.get_frames_per_second()
	_fps = str(roundi(fps)) if fps > 0 else "--"
	queue_redraw()


func _round(box: Rect2, radius: int, colour: Color, border := Color.TRANSPARENT, shadow := false) -> void:
	var key := "%d/%s/%s/%d" % [radius, colour.to_html(), border.to_html(), int(shadow)]
	if not _boxes.has(key):
		var style := StyleBoxFlat.new()
		style.set_corner_radius_all(radius)
		style.corner_detail = 10
		style.bg_color = colour
		if border.a > 0:
			style.set_border_width_all(2)
			style.border_color = border
		if shadow:
			style.shadow_size = 22
			style.shadow_color = Color("132a4b45")
			style.shadow_offset = Vector2(1, 6)
		_boxes[key] = style
	draw_style_box(_boxes[key], box)


func _text(label: String, box: Rect2, points: int, colour: Color, align := HORIZONTAL_ALIGNMENT_LEFT) -> void:
	var pts := points
	while pts > 16 and _font.get_string_size(label, HORIZONTAL_ALIGNMENT_LEFT, -1, pts).x > box.size.x:
		pts -= 1
	var baseline := box.position.y + (box.size.y + _font.get_ascent(pts) - _font.get_descent(pts)) * 0.5
	draw_string(_font, Vector2(box.position.x, roundf(baseline)), label, align, box.size.x, pts, colour)


func _draw() -> void:
	if not visible:
		return
	if _notice >= 0:
		draw_rect(Rect2(Vector2.ZERO, PAGE), Color("14253f55"))
	draw_set_transform(_origin)
	if _notice >= 0:
		_draw_notice()
	else:
		_draw_panel()
	for i in _entries.size():
		_draw_control(i)


func _draw_notice() -> void:
	_round(Rect2(0, 0, 620, 266), 28, PAPER, Color.WHITE, true)
	_round(Rect2(37, 39, 6, 39), 3, WARM)
	_text(NOTICE_TITLES[_notice] + ("？" if _notice == 6 else ""), Rect2(61, 31, 500, 53), 34, INK)
	var description := "当前为标题试演，此功能暂未接入。"
	if _notice == 6:
		description = "本次调校只在运行期间保留。"
	_text(description, Rect2(38, 94, 545, 44), 25, SUB)


func _draw_panel() -> void:
	_round(Rect2(Vector2.ZERO, CARD), 25, PAPER, Color.WHITE, true)
	_round(Rect2(26, 18, 6, 31), 3, WARM)
	_text("动作调校", Rect2(46, 6, 153, 54), 31, INK)
	_text(_clock + "   " + _fps + " FPS", Rect2(197, 12, 200, 43), 21, SUB, HORIZONTAL_ALIGNMENT_CENTER)
	for i in PEOPLE.size():
		var y := SCENE_Y + SCENE_PITCH * i
		var colour := _accent if i == (_scene_index >> 1) else INK
		_text(PEOPLE[i], Rect2(26, y, 119, SCENE_HEIGHT), 21, colour)
	_text("速度", Rect2(30, 444, 58, 38), 21, SUB)
	_section("人物动作", "点击名称开关，拖动滑杆调节", 486)
	var wind_hint := "滚轮微调强度"
	if _scene_index == 0:
		wind_hint = "夏风向右"
	elif _scene_index == 1:
		wind_hint = "冬风向左"
	_section("风与环境", wind_hint, 685)
	var hint := "Tab  切换另一景     PgUp / PgDn  换景     Esc  返回"
	if _scene_index == GROUP:
		hint = "Tab  回到个人场景     PgUp / PgDn  换景     Esc  返回"
	if _director.original:
		hint = "正在对照原图，按 F2 返回动态画面"
	elif _director.paused:
		hint = "画面已定格，可逐帧查看或直接触发动作"
	_text(hint, Rect2(22, 980, 508, 41), 19, SUB, HORIZONTAL_ALIGNMENT_CENTER)


func _section(label: String, hint: String, y: float) -> void:
	_text(label, Rect2(28, y, 124, 31), 21, _accent)
	_text(hint, Rect2(155, y + 1, 369, 30), 18, SUB, HORIZONTAL_ALIGNMENT_RIGHT)


func _draw_control(i: int) -> void:
	var item := _entries[i]
	var key: String = item.id
	var box: Rect2 = item.box
	var active := _hover == i or _keyboard == i
	var down := _pressed == i
	var centre := box.get_center()
	if item.kind == "toggle":
		var on := float(_director.motion.amounts[key]) > 0.0
		var track := _accent if on else Color("aebecb")
		if active:
			_round(box.grow(-1), 12, _wash)
		_round(Rect2(box.position.x + 3, centre.y - 12, 42, 24), 12, track)
		draw_circle(Vector2(box.position.x + (33 if on else 15), centre.y), 8, Color.WHITE, true, -1, true)
		_text(item.caption, Rect2(box.position + Vector2(56, 0), Vector2(93, ROW_HEIGHT)), 21, INK if on else SUB)
	elif item.kind == "slider":
		var value := float(_director.motion.amounts[key])
		var span := box.size.x - 20.0
		var start := box.position.x + 10.0
		var limit := _limit(key)
		var end := start + span * value / limit
		var rail := Rect2(start, centre.y - 3, span, 6)
		_round(rail, 3, TRACK)
		if end > start:
			_round(Rect2(start, centre.y - 3, end - start, 6), 3, _accent)
		var mark := start + span / limit
		draw_line(Vector2(mark, centre.y - 7), Vector2(mark, centre.y + 7), SUB, 1.5)
		var pin := Vector2(end, centre.y)
		if active or down:
			draw_circle(pin, 17, Color(_accent, 0.14), true, -1, true)
		draw_circle(pin, 11.5, _accent if value > 0 else SUB, true, -1, true)
		draw_circle(pin, 7.5, Color.WHITE, true, -1, true)
		var amount := "%.2f×" % value if key == "blink" else "%d%%" % roundi(100.0 * value)
		_text(amount, Rect2(448, box.position.y, 77, ROW_HEIGHT), 20, INK if value > 0 else SUB, HORIZONTAL_ALIGNMENT_RIGHT)
	else:
		var selected: bool = item.kind == "primary"
		match key:
			"wire": selected = _director.wire
			"original": selected = _director.original
			"pause": selected = _director.paused
			"title": selected = not _director.title
		if item.kind == "scene":
			selected = key == "scene:%d" % _scene_index
		elif item.kind == "rate":
			selected = is_equal_approx(_director.motion.speed, RATES[int(key.right(1))])
		var fill := _accent if selected else (_wash if item.kind == "cue" else Color("eaf1f6"))
		if down:
			fill = fill.darkened(0.12)
		elif active:
			fill = fill.lightened(0.10) if selected else fill.darkened(0.05)
		var border := _accent if active and not selected else Color.TRANSPARENT
		_round(box, 8 if item.kind == "scene" else 10, fill, border)
		var pts := 23 if item.kind in ["cue", "primary"] else 21
		_text(item.caption, box.grow(-3), pts, Color.WHITE if selected else INK, HORIZONTAL_ALIGNMENT_CENTER)
	if _keyboard == i:
		_round(box.grow(2), 12, Color.TRANSPARENT, WARM)


func _limit(key: String) -> float:
	return 2.0 if key == "blink" else 1.5


func accept_notice() -> String:
	if _keyboard >= 0:
		return _entries[_keyboard].id
	return "quit" if _notice == 6 else "close"


func _find_item(point: Vector2) -> int:
	for i in _entries.size():
		if _entries[i].box.has_point(point - _origin):
			return i
	return -1


func _clear_hover() -> void:
	_hover = -1
	mouse_default_cursor_shape = Control.CURSOR_ARROW
	queue_redraw()


func _set_value(key: String, value: float) -> void:
	var next := clampf(snappedf(value, 0.05), 0.0, _limit(key))
	if next > 0.0:
		_remember[key] = next
	_director.adjust(key, next)
	queue_redraw()


func _drag(index: int, position_x: float) -> void:
	var item := _entries[index]
	var rect: Rect2 = item.box
	var ratio := (position_x - _origin.x - rect.position.x - 10.0) / (rect.size.x - 20.0)
	_set_value(item.id, ratio * _limit(item.id))


func _activate(index: int) -> void:
	var item := _entries[index]
	var key: String = item.id
	if item.kind in ["toggle", "slider"]:
		var current := float(_director.motion.amounts[key])
		if current > 0.0:
			_remember[key] = current
		_set_value(key, 0.0 if current > 0.0 else _remember.get(key, 1.0))
	elif item.kind == "rate":
		_director.adjust("speed", RATES[int(key.right(1))])
	else:
		if key == "reset":
			_remember.clear()
		_director.action(key)
	queue_redraw()


func _gui_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed:
		_key_event(event)
	elif event is InputEventMouseMotion:
		var target := _find_item(event.position)
		if _pressed >= 0 and _entries[_pressed].kind == "slider":
			_drag(_pressed, event.position.x)
		if target != _hover:
			_hover = target
			mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND if target >= 0 else Control.CURSOR_ARROW
			queue_redraw()
	elif event is InputEventMouseButton:
		var target := _find_item(event.position)
		if event.button_index == MOUSE_BUTTON_LEFT:
			_keyboard = -1
			if event.pressed:
				_pressed = target
				if target >= 0 and _entries[target].kind == "slider":
					_drag(target, event.position.x)
			else:
				var prev := _pressed
				_pressed = -1
				if prev >= 0 and _entries[prev].kind == "slider":
					_drag(prev, event.position.x)
				elif prev >= 0 and prev == target:
					_activate(prev)
			queue_redraw()
		elif event.pressed and target >= 0 and event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
			var entry := _entries[target]
			if entry.kind in ["toggle", "slider"]:
				var inc := 0.05 if event.button_index == MOUSE_BUTTON_WHEEL_UP else -0.05
				_set_value(entry.id, float(_director.motion.amounts[entry.id]) + inc)
		accept_event()


func _next_focus(code: int, direction: int) -> int:
	if _keyboard < 0:
		return 0 if _notice >= 0 else 1 + _scene_index
	if _entries[_keyboard].kind == "scene":
		# Entries 1..15 follow the seven pairs and the spanning group button.
		var scene := _keyboard - 1
		if code == KEY_UP:
			return 0 if scene < 2 else _keyboard - 2
		if code == KEY_DOWN:
			return mini(_keyboard + 2, 1 + GROUP) if scene < GROUP else _keyboard + 1
		if scene < GROUP:
			return 1 + (scene ^ 1)
	return wrapi(_keyboard + direction, 0, _entries.size())


func _key_event(event: InputEventKey) -> void:
	var code: int = event.keycode if event.keycode != KEY_NONE else event.physical_keycode
	match code:
		KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT:
			var dir := -1 if code in [KEY_UP, KEY_LEFT] else 1
			if _keyboard >= 0 and code in [KEY_LEFT, KEY_RIGHT] and _entries[_keyboard].kind in ["toggle", "slider"]:
				var key: String = _entries[_keyboard].id
				_set_value(key, float(_director.motion.amounts[key]) + 0.05 * dir)
			else:
				_keyboard = _next_focus(code, dir)
		KEY_ENTER, KEY_KP_ENTER, KEY_SPACE:
			if _keyboard >= 0 and not event.echo:
				_activate(_keyboard)
		_:
			return
	accept_event()
	queue_redraw()
