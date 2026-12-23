extends Control
## r12 feedback.js / motionMenu. Each choice uses its owning settings page and profile.
const H = preload("res://formal/ui/h12.gd")
const UI = preload("res://system/system_ui.gd")
const Sheet = preload("res://system/sheet.gd")
const ROWS = [["光标样式","cursor_style"],["减少动态效果","reduce_motion"],["降低闪光","reduce_flash"],["高对比度","high_contrast"]]
var _page
var _demo: Tween


static func open(page) -> void:
	var sheet = Sheet.create(page,"动效与指针","","完成",Callable(),540,"Motion")
	var rows = new()
	rows.name = "MotionOptions"
	sheet.card.add_child(rows)
	H.rect(rows,40,112,640,308)
	rows._build(page)
	sheet.cancel.hide()
	var trial: Button = sheet.button("试看翻页",Rect2(356,466,166,48),rows.preview)
	trial.name = "MotionDemo"
	trial.icon = H.icon("start",20)
	trial.set_meta("ui_tone","page")
	H.pic(sheet.card,H.icon("info",18),Rect2(42,481,18,18),H.MUTED)
	H.label(sheet.card,"更改即时预览",Rect2(70,466,252,48),17,H.MUTED,"sans")


func _build(page) -> void:
	_page = page
	for i in ROWS.size():
		var y := 77*i
		var key: String = ROWS[i][1]
		H.label(self,ROWS[i][0],Rect2(0,y,360,77),24)
		if i > 0:
			UI.rule(self,Vector2(0,y),Vector2(640,y))
		for j in 2:
			var text: String = ["系统","羽毛"][j] if i == 0 else ["关闭","开启"][j]
			var option := UI.make_button(text,"check")
			option.name = key+str(j)
			option.accessibility_name = ROWS[i][0]+" "+text
			option.toggle_mode = true
			option.add_theme_font_size_override("font_size",20)
			add_child(option)
			H.rect(option,396+121*j,y+18,121,40)
			option.pressed.connect(_set_choice.bind(key,j))
	_sync()


func _set_choice(key: String, index: int) -> void:
	if key == "cursor_style":
		_page._change(key,["系统","羽毛"][index])
	else:
		_page._change(key,index==1)
	_sync()


func _sync() -> void:
	for row in ROWS:
		var key: String = row[1]
		var enabled: bool = _page._values[key]=="羽毛" if key=="cursor_style" else _page._values[key]
		for i in 2:
			get_node(key+str(i)).set_pressed_no_signal(enabled == (i==1))
	if _page._values.reduce_motion:
		_reset_demo()


func _reset_demo() -> void:
	if _demo != null:
		_demo.kill()
		_demo = null
	position.y = 112
	modulate.a = 1.0


func preview() -> void:
	_reset_demo()
	if _page._values.reduce_motion:
		return
	position.y += 9
	modulate.a = 0.86 if _page._values.reduce_flash else 0.6
	_demo = create_tween().set_parallel().set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	_demo.tween_property(self,"position:y",112.0,0.26)
	_demo.tween_property(self,"modulate:a",1.0,0.26)
