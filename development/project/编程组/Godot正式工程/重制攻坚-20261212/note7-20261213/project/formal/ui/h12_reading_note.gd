extends Control
## The reading aid and the tape share Dialogue's upper edge. This sibling stays
## independent of its page transitions. Only the question mark takes input.
signal detail_requested(note: String)
const H := preload("res://formal/ui/h12.gd")
const Pages := preload("res://dialogue/h12_pages.gd")
const LIFETIME := 7000
const FADE_IN := 160
const FADE_OUT := 320
const TYPE_SIZE := 21
const MIN_COLUMN := 224.
const MAX_COLUMN := 342.
const LEFT := 18.
const RIGHT := 44.
const TAPE_SIZE := Vector2(119,27)
var shown_at := -1
var _window: Control
var _body: Label
var _paper: ShaderMaterial
var _question := Button.new()
var _pressed_note := ""
var _tape := Control.new()
var _exposed := true
var _fade_from := 0.

func attach(story: Control) -> void:
	name = "ReadingNote"
	process_mode = PROCESS_MODE_ALWAYS
	mouse_filter = MOUSE_FILTER_IGNORE
	focus_behavior_recursive = FOCUS_BEHAVIOR_DISABLED
	hide()
	_window = story.get_node("Dialogue")
	story.add_child(self)
	set_process(false)
	story.move_child(self,story.get_node("Choice").get_index())
	var cast := Panel.new()
	add_child(cast)
	cast.mouse_filter = MOUSE_FILTER_IGNORE
	cast.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	var shade := H.box(Color.TRANSPARENT,Color.TRANSPARENT,0,0,9)
	shade.draw_center = false
	shade.shadow_color = Color("#15233b4a")
	shade.shadow_offset = Vector2(1,3)
	cast.add_theme_stylebox_override("panel",shade)
	var stock := ColorRect.new()
	stock.name = "Paper"
	add_child(stock)
	stock.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	# Move the entire anti-aliased stripe outside the paper. Keep the reader's
	# stock, translucency and ruling ink, but space the lines for smaller type.
	_paper = H.sheet(stock,2,H.PAPER,-1.,15.,0.)
	_body = H.label(self,"",Rect2(LEFT,13,MAX_COLUMN,0),TYPE_SIZE)
	_body.name = "Body"
	_body.vertical_alignment = VERTICAL_ALIGNMENT_TOP
	_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_body.add_theme_constant_override("line_spacing",7)
	_body.draw.connect(_draw_rules)
	add_child(_question)
	_question.name = "Question"
	_question.focus_mode = FOCUS_NONE
	_question.mouse_filter = MOUSE_FILTER_STOP
	_question.tooltip_text = "查看注释"
	_question.accessibility_name = _question.tooltip_text
	H.button(_question,"flat",26)
	_question.icon = H.icon("help",26)
	_question.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
	H.rect(_question,0,5,40,40)
	for state in ["normal","hover","pressed","hover_pressed"]:
		var fill := Color.TRANSPARENT
		if state == "hover":
			fill = Color("#ffe8c9")
		elif state != "normal":
			fill = H.RED
		_question.add_theme_stylebox_override(state,H.box(fill,Color.TRANSPARENT,0,20))
	_question.button_down.connect(func() -> void: _pressed_note = _body.text)
	_question.pressed.connect(_open_detail)
	visibility_changed.connect(func() -> void:
		if not is_visible_in_tree():
			_pressed_note = "")
	add_child(_tape)
	_tape.name = "Tape"
	_tape.mouse_filter = MOUSE_FILTER_IGNORE
	_tape.size = TAPE_SIZE
	_tape.pivot_offset = TAPE_SIZE*.5
	_tape.rotation_degrees = 5.
	_tape.draw.connect(_draw_tape)

func hits_question(point: Vector2) -> bool:
	if not _question.is_visible_in_tree() or _question.disabled:
		return false
	var local := _question.get_global_transform_with_canvas().affine_inverse()*point
	return Rect2(Vector2.ZERO,_question.size).has_point(local)

func _open_detail() -> void:
	# A replacement or a disappearing sheet cancels a press in progress.
	var snapshot := _pressed_note
	_pressed_note = ""
	if not snapshot.is_empty() and _question.is_visible_in_tree() and Time.get_ticks_msec()-shown_at < LIFETIME:
		detail_requested.emit(snapshot)

func _draw_rules() -> void:
	# The fallback font may give individual lines a different height.
	var line := Color("#adc7d670")
	var stock: Color = _paper.get_shader_parameter("stock")
	line.a *= stock.a
	var y := -1.
	for i in _body.get_line_count():
		y += _body.get_line_height(i)
		var end := size.x-LEFT-(44. if i==0 else 0.)
		_body.draw_line(Vector2(-LEFT,y),Vector2(end,y),line,1.,true)
		y += _body.get_theme_constant("line_spacing")

func _draw_tape() -> void:
	# The same torn ends and fine paper fibres survive redraws and replacements.
	var rng := RandomNumberGenerator.new()
	rng.seed = 7218
	var w := TAPE_SIZE.x
	var h := TAPE_SIZE.y
	var rim := PackedVector2Array()
	for i in 13:
		rim.append(Vector2(w-rng.randf_range(.1,3.7),i*h/12.))
	for i in 13:
		rim.append(Vector2(rng.randf_range(.1,3.7),h-i*h/12.))
	_tape.draw_colored_polygon(Transform2D(0.,Vector2(0,1.5))*rim,Color("#5939162b"))
	_tape.draw_colored_polygon(rim,Color("#f7d887c9"))
	_tape.draw_line(rim[25],rim[0],Color("#fff9da9c"),1.,true)
	_tape.draw_line(rim[12],rim[13],Color("#be914751"),1.,true)
	for i in 65:
		var a := Vector2(rng.randf_range(4.,w-15.),rng.randf_range(1.,h-1.))
		var b := a+Vector2(rng.randf_range(2.,11.),rng.randf_range(-.8,.8))
		_tape.draw_line(a,b,Color("#fffde425") if i%3 else Color("#aa702411"),.6,true)

func style(stock: Color, night: bool) -> void:
	_paper.set_shader_parameter("stock",stock)
	_body.queue_redraw()
	_question.add_theme_color_override("icon_normal_color",Color("#ffdfaa") if night else H.MUTED)
	var ink := Color.WHITE if night else Color("#2e435d")
	if H.contrast:
		ink = Color.WHITE if night else Color("#08182b")
	_body.add_theme_color_override("font_color",ink)

func _clean_breaks(note: String) -> bool:
	var x := 0.
	for i in note.length():
		var box := _body.get_character_bounds(i)
		if box.size.x <= 0.:
			continue
		if box.position.x < x and i > 0:
			var a := note[i-1]
			var b := note[i]
			if a in Pages.NO_LINE_END or b in Pages.NO_LINE_START:
				return false
			if a.to_lower()!=a.to_upper() and b.to_lower()!=b.to_upper():
				return false
		x = box.position.x
	return true

func _column(note: String) -> float:
	# Word wrapping in the Windows template can break only at the space before
	# a romanization and leave most of a CJK line blank. Find a balanced measure
	# that keeps words and punctuation intact without editing the note.
	_body.text = note
	_body.autowrap_mode = TextServer.AUTOWRAP_ARBITRARY
	_body.size = Vector2(MAX_COLUMN,0)
	var lines := maxi(1,_body.get_line_count())
	var advance := _body.get_theme_font("font").get_string_size(note,HORIZONTAL_ALIGNMENT_LEFT,-1,TYPE_SIZE).x
	var column := clampf(ceilf(advance/lines)+10.,MIN_COLUMN,MAX_COLUMN)
	while lines <= 5 and not note.contains("\n"):
		_body.size = Vector2(column,0)
		if _body.get_line_count() == lines and _clean_breaks(note):
			return column
		if column >= MAX_COLUMN:
			break
		column = minf(MAX_COLUMN,column+6.)
	_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_body.size = Vector2(MAX_COLUMN,0)
	return MAX_COLUMN

func _fit(note: String) -> void:
	var column := _column(note)
	# Only external, unusually long annotations can reach the upper HUD.
	while _body.get_minimum_size().y > 480. and column < 936.:
		column += 96.
		_body.size = Vector2(column,0)
	_body.size.y = _body.get_minimum_size().y
	size = Vector2(LEFT+column+RIGHT,ceilf(_body.size.y)+33.)
	_question.position.x = size.x-43.
	_tape.position = Vector2(size.x-196.,size.y+1.)-_tape.pivot_offset
	# Pivot at the bottom-right corner so every paper length touches the
	# frame. Tape ends left of the sound, favourite and manual-note buttons.
	pivot_offset = size
	var shrink := minf(1.,520./size.y)
	scale = _window.scale*shrink
	rotation = _window.rotation+deg_to_rad(-.85)
	position = _window.get_transform()*Vector2(_window.size.x-22.,1.)-pivot_offset

func present(note: String) -> void:
	var replacing := shown_at >= 0 and Time.get_ticks_msec()-shown_at < LIFETIME
	_pressed_note = ""
	_fit(note)
	shown_at = Time.get_ticks_msec()
	_fade_from = modulate.a if replacing else 0.
	set_process(true)
	_process(0.)

func expose(allowed: bool) -> void:
	if _exposed == allowed:
		return
	_exposed = allowed
	if shown_at >= 0:
		_process(0.)

func retire() -> void:
	shown_at = -1
	_pressed_note = ""
	hide()
	set_process(false)
	_body.text = ""

func _process(_delta: float) -> void:
	var age := Time.get_ticks_msec()-shown_at
	if age >= LIFETIME:
		retire()
		return
	visible = _exposed
	var enter := lerpf(_fade_from,1.,smoothstep(0.,float(FADE_IN),float(age)))
	var leave := smoothstep(0.,float(FADE_OUT),float(LIFETIME-age))
	modulate.a = 1. if H.reduced else minf(enter,leave)
