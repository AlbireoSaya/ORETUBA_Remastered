extends Control
signal selected(index:int)
const H := preload("res://formal/ui/h12.gd")
const LABELS := ["开始游戏","继续游戏","读取存档","流程图","鉴赏模式","系统设置","退出游戏"]
const ART := "res://r40/parasol/"
const ROW_ORIGIN := Vector2(-23,-15)
const ROW_STEP := 70
var _focus := 0
var _prior := -1
var _painted := false
var _motions: Array[Tween] = []
var _dips: Array[Tween] = []
var _layers: Array[Node2D] = []

# A translucent tapered wash and a glint around the chapter quill.
# One shared shader, separate phases and opacity envelopes. No backbuffer copy.
const GLASS := """
shader_type canvas_item;
render_mode unshaded;
uniform float speed;
uniform float phase;
void fragment() {
    vec2 p = (UV - 0.5) * 40.0;
    float r = length(p);
    float aa = max(0.42, fwidth(r)*0.60);
    float t = phase + TIME*speed;
    float arc = mod(t - atan(p.y,p.x+0.00001), TAU);
    float flow = clamp(1.0-arc/(5.18+0.52*sin(t*1.3)),0.0,1.0);
    vec2 tip = vec2(cos(t),sin(t))*13.4;
    float ink = abs(r-13.4)-0.22-0.81*flow;
    float brush = 1.0-smoothstep(-aa,aa,ink);
    float mist = 1.0-smoothstep(0.1,1.5+aa,abs(r-13.4));
    float sweep = smoothstep(0.0,0.88,flow);
    float glint = 1.0-smoothstep(1.10,1.10+aa,length(p-tip));
    float rim = 1.0-smoothstep(0.15,0.44+aa,abs(r-15.7));
    float reflected = rim * pow(max(0.0,dot(normalize(p+vec2(0.0001)), -tip/13.4)),3.0);
    vec3 tint = mix(vec3(0.40,0.81,0.98),vec3(0.07,0.45,0.73),flow*flow);
    float opacity = max(0.12*mist+brush*(0.08+0.72*sweep),0.47*reflected);
    COLOR = vec4(mix(tint,vec3(0.18,0.66,0.94),glint),COLOR.a*max(glint,opacity));
}
"""
var _rings: Array[ColorRect] = []
var _fades: Array[Tween] = []
var _busy := [false, false]

func _make_rings() -> void:
	var shader := Shader.new()
	shader.code = GLASS
	for index in 2:
		var ring := ColorRect.new()
		ring.name = "StartRing" if index == 0 else "ContinueRing"
		ring.mouse_filter = MOUSE_FILTER_IGNORE
		var lens := ShaderMaterial.new()
		lens.shader = shader
		lens.set_shader_parameter("phase", -1.3 if index == 0 else 1.95)
		lens.set_shader_parameter("speed", 4.12 if index == 0 else 3.66)
		ring.material = lens
		add_child(ring)
		H.rect(ring,430,398+index*ROW_STEP,44,44)
		var quill := H.pic(ring,H.icon("quill",48),Rect2(12.5,12.5,19,19))
		quill.modulate = Color("#3986b8ce")
		ring.modulate.a = 0.
		_rings.append(ring)
		_fades.append(null)
		set_loading(index,true)

func set_loading(index:int, busy:bool) -> void:
	if _busy[index] == busy: return
	_busy[index] = busy
	var ring := _rings[index]
	if _fades[index]: _fades[index].kill()
	ring.show()
	var motion := create_tween().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	_fades[index] = motion
	motion.tween_property(ring,"modulate:a",1. if busy else 0.,.29 if busy else .24)
	if not busy: motion.tween_callback(ring.hide)

func _ready() -> void:
	for action:String in ["ui_accept","ui_cancel"]:
		var pad := InputEventJoypadButton.new()
		pad.device = -1
		pad.button_index = JOY_BUTTON_A if action == "ui_accept" else JOY_BUTTON_B
		if not InputMap.action_has_event(action,pad):
			InputMap.action_add_event(action,pad)
	# All positions below use the approved 1440 x 1080 artwork. The host
	# keeps its 1280 x 960 canvas, centered by H12Canvas in every window mode.
	H.rect(self,0,0,1440,1080)
	scale = Vector2.ONE * (8. / 9.)
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	var bg := H.pic(self,H.texture_file(ART+"background.png"),Rect2(0,0,1440,1080))
	bg.name = "TwinCity" # Existing title-panel backdrop reference.
	move_child(bg,0)
	H.pic(self,H.texture_file(ART+"mist.png"),Rect2(0,0,450,1080)).name = "Mist"
	H.pic(self,H.texture_file(ART+"brand.png"),Rect2(0,0,480,384)).name = "Brand"
	H.pic(self,H.texture_file(ART+"quest.png"),Rect2(0,0,480,384)).name = "Quest"
	H.pic(self,H.texture_file(ART+"version.png"),Rect2(0,984,208,96)).name = "Version"
	_group_art(self,[$Brand,$Quest,$Version])
	move_child($Menu,get_child_count()-1)
	H.rect($Menu,23,385,415,ROW_STEP*LABELS.size())
	$Menu.mouse_filter = MOUSE_FILTER_IGNORE
	for k in LABELS.size():
		var b := Button.new()
		b.name = "Button%d" % (k+1)
		$Menu.add_child(b)
		H.rect(b,0,ROW_STEP*k,415,ROW_STEP)
		_clear_button(b)
		b.accessibility_name = LABELS[k]
		# Transparent margins carry the original light, outside the live hit box.
		var bounds := Rect2(ROW_ORIGIN,Vector2(470,100))
		var flower := H.pic(b,H.texture_file(ART+"garden.png"),bounds)
		flower.name = "Garden"
		var ink := H.pic(b,H.texture_file(ART+"normal_%d.png"%k),bounds)
		ink.name = "Ink"
		ink.pivot_offset = Vector2(234,50)
		_group_art(b,[flower,ink])
		_motions.append(null)
		_dips.append(null)
		b.button_down.connect(_press.bind(k))
		b.button_up.connect(_release.bind(k))
		b.pressed.connect(selected.emit.bind(k))
		b.focus_entered.connect(_select.bind(k))
		b.gui_input.connect(_on_key.bind(k))
	# Both original marks open the same native product picker. It remains
	# reachable by Tab, outside the seven-item directional loop.
	var products := Button.new()
	products.name = "Products"
	add_child(products)
	H.rect(products,47,77,369,255)
	_clear_button(products)
	products.tooltip_text = "选择篇目"
	products.accessibility_name = products.tooltip_text
	var focus := H.box(Color.TRANSPARENT,Color("#2381afa3"),2,12)
	focus.draw_center = false
	products.add_theme_stylebox_override("focus",focus)
	products.focus_previous = products.get_path_to($Menu/Button7)
	products.focus_next = products.get_path_to($Menu/Button1)
	$Menu/Button1.focus_previous = $Menu/Button1.get_path_to(products)
	$Menu/Button7.focus_next = $Menu/Button7.get_path_to(products)
	products.focus_entered.connect(_refresh)
	products.focus_exited.connect(_refresh,CONNECT_DEFERRED)
	products.gui_input.connect(_on_key.bind(-1))
	products.pressed.connect(get_parent().show_products)
	H.font($Status,19,H.INK,"sans")
	H.rect($Status,207,984,1194,84)
	$Status.add_theme_color_override("font_outline_color",Color("#fffff4ea"))
	$Status.add_theme_constant_override("outline_size",5)
	$Status.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	$Status.mouse_filter = MOUSE_FILTER_IGNORE
	_make_rings()
	get_window().size_changed.connect(_align_art)
	_align_art()
	_refresh()
	visibility_changed.connect(_refresh)
	preload("res://formal/ui/interface_audio.gd").title_install(self)


func _group_art(parent:Control, images:Array[TextureRect]) -> void:
	# Keep the actual Buttons, their focus order and hit boxes in host coordinates.
	var layer := Node2D.new()
	layer.name = "Art"
	parent.add_child(layer)
	for image in images:
		image.reparent(layer,false)
	_layers.append(layer)


func _align_art() -> void:
	# Expand truncates the logical viewport width to 1706 on a 1920x1080
	# display. Its resulting left edge is 239.7186 instead of 240. Align only
	# the foreground. Leave fractional windows and all tween sampling linear.
	var window := get_window()
	var pixels := Vector2(window.size)
	var factor := minf(pixels.x/size.x,pixels.y/size.y)
	var correction := Transform2D.IDENTITY
	if factor >= 1. and factor == floorf(factor):
		var center := ((pixels - size*factor)*.5).round()
		var actual := window.get_stretch_transform().get_scale()*scale
		correction = Transform2D(0,(center-pixels*.5)/actual+size*.5)
		correction = correction.scaled_local(Vector2.ONE*factor/actual)
	for layer in _layers:
		var local:Transform2D = get_global_transform().affine_inverse()*layer.get_parent().get_global_transform()
		layer.transform = local.affine_inverse()*correction*local


func _clear_button(button:Button) -> void:
	for state:String in ["normal","hover","focus","pressed","hover_pressed","disabled"]:
		button.add_theme_stylebox_override(state,StyleBoxEmpty.new())
	button.mouse_default_cursor_shape = CURSOR_POINTING_HAND
	button.focus_mode = FOCUS_ALL


func _on_key(event:InputEvent,k:int) -> void:
	# Ignore synthetic enters on a stationary pointer during the startup
	# handoff and when a panel closes. Real motion also updates keyboard focus.
	if event is InputEventMouseMotion:
		if k >= 0 and event.relative != Vector2.ZERO and not event.button_mask:
			var b:Button = $Menu.get_child(k)
			if not b.disabled and not b.has_focus():
				b.grab_focus()
		return
	var direction := 0
	if event.is_action_pressed("ui_up",true) or event.is_action_pressed("ui_left",true):
		direction = -1
	elif event.is_action_pressed("ui_down",true) or event.is_action_pressed("ui_right",true):
		direction = 1
	elif event is InputEventKey and event.pressed and not (event.alt_pressed or event.ctrl_pressed or event.meta_pressed):
		if event.keycode == KEY_HOME:
			direction = 1
			k = -1
		elif event.keycode == KEY_END:
			direction = -1
			k = -1
	if not direction: return
	get_viewport().set_input_as_handled()
	if k < 0 and direction < 0: k = 0
	for j in range(1,LABELS.size()+1):
		var target:Button = $Menu.get_child(posmod(k+direction*j,LABELS.size()))
		if not target.disabled:
			target.grab_focus()
			break


func _select(k:int) -> void:
	if $Menu.get_child(k).disabled: return
	_focus = k
	_refresh()


func _refresh() -> void:
	if not is_inside_tree() or not has_node("Products"): return
	var previous := _prior
	var restore := false
	if $Menu.get_child(_focus).disabled:
		# The background save scan can disable Continue while it has focus.
		restore = $Menu.get_child(_focus).has_focus()
		for target:Button in $Menu.get_children():
			if not target.disabled:
				_focus = target.get_index()
				break
	_prior = -1 if $Products.has_focus() else _focus
	for b:Button in $Menu.get_children():
		b.focus_mode = FOCUS_NONE if b.disabled else FOCUS_ALL
		b.modulate.a = .46 if b.disabled else 1.
		var k := b.get_index()
		var active := k == _prior and not b.disabled
		if not _painted or active != (k == previous) or H.reduced:
			_paint(b,active,previous >= 0 and not H.reduced)
	_painted = true
	if restore and is_visible_in_tree():
		$Menu.get_child(_focus).grab_focus()


func _paint(b:Button,active:bool,animate:bool) -> void:
	var k := b.get_index()
	var ink:TextureRect = b.get_node("Art/Ink")
	var flower:TextureRect = b.get_node("Art/Garden")
	if _motions[k]: _motions[k].kill()
	ink.texture = H.texture_file(ART+(("selected_%d.png" if active else "normal_%d.png")%k))
	var x := ROW_ORIGIN.x
	var garden_x := x if active else x-8.
	var opacity := 1. if active else 0.
	if not animate:
		ink.position.x = x
		flower.position.x = garden_x
		flower.modulate.a = opacity
		return
	# The selected ink already includes the reference's six-pixel inset.
	ink.position.x += -6. if active else 6.
	var slide := create_tween().set_parallel().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	_motions[k] = slide
	slide.tween_property(ink,"position:x",x,.17)
	slide.tween_property(flower,"position:x",garden_x,.20)
	slide.tween_property(flower,"modulate:a",opacity,.15)


func _press(k:int) -> void:
	if _dips[k]: _dips[k].kill()
	if not H.reduced:
		$Menu.get_child(k).get_node("Art/Ink").scale = Vector2.ONE*.967


func _release(k:int) -> void:
	var ink:TextureRect = $Menu.get_child(k).get_node("Art/Ink")
	if _dips[k]: _dips[k].kill()
	if H.reduced or not is_visible_in_tree():
		ink.scale = Vector2.ONE
		return
	var dip := create_tween().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
	_dips[k] = dip
	dip.tween_property(ink,"scale",Vector2.ONE*1.025,.11)
	dip.tween_property(ink,"scale",Vector2.ONE,.12)


func has_pressed_button() -> bool:
	for b:Button in $Menu.get_children():
		if b.button_pressed: return true
	return $Products.button_pressed
