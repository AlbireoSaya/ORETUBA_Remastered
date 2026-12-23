extends Control
## A reading aid independent of the dialogue's page, animation and input lifetime.
const H := preload("res://formal/ui/h12.gd")
const LIFETIME := 3000
const FADE_IN := 160
const FADE_OUT := 320
const RIGHT := 1210.
const BOTTOM := 655.
var shown_at := -1
var _body: Label
var _paper: ShaderMaterial
var _heading: Label
var _quill: TextureRect
var _exposed := true
var _fade_from := 0.
var _rule := Control.new()

func attach(story: Control) -> void:
	name = "ReadingNote"
	mouse_filter = MOUSE_FILTER_IGNORE
	mouse_behavior_recursive = MOUSE_BEHAVIOR_DISABLED
	focus_behavior_recursive = FOCUS_BEHAVIOR_DISABLED
	hide()
	set_process(false)
	story.add_child(self)
	story.move_child(self,story.get_node("Choice").get_index())
	rotation_degrees = 1.1
	var cast := Panel.new()
	add_child(cast)
	cast.mouse_filter = MOUSE_FILTER_IGNORE
	cast.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	var shade := H.box(Color.TRANSPARENT,Color.TRANSPARENT,0,1,12)
	shade.draw_center = false
	shade.shadow_color = Color("#17243a57")
	shade.shadow_offset = Vector2(1,6)
	cast.add_theme_stylebox_override("panel",shade)
	var stock := ColorRect.new()
	add_child(stock)
	stock.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_paper = H.sheet(stock,2,H.PAPER,5,10,26)
	_paper.set_shader_parameter("red",Color("#d87878"))
	_paper.set_shader_parameter("blue",Color("#6c92aa"))
	_paper.set_shader_parameter("ivory",Color("#fff7e7"))
	add_child(_rule)
	_rule.mouse_filter = MOUSE_FILTER_IGNORE
	_rule.draw.connect(_draw_rule)
	_quill = H.pic(self,H.icon("quill",60),Rect2(18,10,29,29),H.RED)
	_heading = H.label(self,"注释",Rect2(53,10,62,29),19,H.RED,"hui",HORIZONTAL_ALIGNMENT_LEFT,4)
	_heading.name = "Heading"
	_body = H.label(self,"",Rect2(20,43,300,0),20,H.INK)
	_body.name = "Body"
	_body.vertical_alignment = VERTICAL_ALIGNMENT_TOP
	_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_body.add_theme_constant_override("line_spacing",3)

func _draw_rule() -> void:
	var line := _body.get_theme_color("font_color")
	line.a = .34
	_rule.draw_line(Vector2(112,25),Vector2(size.x-27,25),line,1.,true)
	_rule.draw_colored_polygon(PackedVector2Array([Vector2(size.x-26,25),Vector2(size.x-22,21),
		Vector2(size.x-18,25),Vector2(size.x-22,29)]),_quill.self_modulate)

func style(stock: Color, night: bool) -> void:
	stock.a = 1. if H.contrast else clampf(stock.a,.87,.93)
	_paper.set_shader_parameter("stock",stock)
	_paper.set_shader_parameter("ruling",Color("#819fbc24"))
	var accent := Color("#ffcdab") if night else H.RED
	_quill.self_modulate = accent
	_heading.add_theme_color_override("font_color",accent)
	_body.add_theme_color_override("font_color",Color("#fff8e8") if night else H.INK)
	_rule.queue_redraw()

func present(note: String) -> void:
	var replacing := shown_at >= 0 and Time.get_ticks_msec()-shown_at < LIFETIME
	_body.text = note
	# Size from the actual shaped Label, including Japanese/Latin fallback glyphs.
	# Keep the lower-right anchor and grow up before considering a wider sheet.
	var width := 340.
	var height := 0.
	for px in [20,19,18]:
		_body.add_theme_font_size_override("font_size",px)
		_body.size = Vector2(width-40.,0.)
		height = _body.get_minimum_size().y
		if height <= 110.: break
	while height > 490. and width < 1000.:
		width += 110.
		_body.size = Vector2(width-40.,0.)
		height = _body.get_minimum_size().y
	_body.size.y = height
	size = Vector2(width,ceilf(height)+60.)
	pivot_offset = size*.5
	# Only an exceptionally long, externally supplied note needs this fallback.
	scale = Vector2.ONE*minf(1.,524./size.y)
	position = Vector2(RIGHT,BOTTOM)-size*.5*(Vector2.ONE+scale)
	_rule.queue_redraw()
	shown_at = Time.get_ticks_msec()
	# Replace in place without dropping the sheet to zero opacity for a frame.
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
