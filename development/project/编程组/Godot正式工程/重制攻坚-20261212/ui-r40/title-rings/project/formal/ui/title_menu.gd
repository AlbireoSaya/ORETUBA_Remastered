extends Control
signal selected(index:int)
const H := preload("res://formal/ui/h12.gd")
const LABELS := ["开始游戏","继续游戏","读取存档","流程图","鉴赏模式","系统设置","退出游戏"]
const EN := ["New Game","Continue","Load","Flowchart","Gallery","Config","Quit Game"]
const WIDTH := 192. * 8. / 9.
var _focus := 0
var _wash:TextureRect
var _motion:Tween
var _prior := -1
var _keyboard := false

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
		H.rect(ring,$Menu.position.x+WIDTH*(index+.5)-20.,750.,40.,40.)
		var quill := H.pic(ring,H.icon("quill",48),Rect2(11.5,11.5,17.,17.))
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
	var bg := H.pic(self,H.texture_file("res://r40/reading/title.png"),Rect2(0,0,1280,960))
	bg.name = "TwinCity"
	move_child(bg,0)
	var cover := H.pic(self,H.paper_texture(),Rect2(0,840.*8./9.,1280,240.*8./9.))
	cover.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	move_child(cover,1)
	H.rect($Menu,48.*8./9.,861.*8./9.,1344.*8./9.,136.)
	$Menu.mouse_filter = MOUSE_FILTER_IGNORE
	_wash = H.pic(self,H.svg('<defs><linearGradient id="azure"><stop stop-color="#71c8fa" stop-opacity=".2"/><stop offset=".24" stop-color="#189de7" stop-opacity=".62"/><stop offset=".64" stop-color="#52c0ed" stop-opacity=".42"/><stop offset="1" stop-color="#3098dc" stop-opacity=".15"/></linearGradient></defs><g fill="url(#azure)"><path d="M11 21L55 12L167 8L200 11L191 18L206 18L171 24L70 24L30 27L18 25Z"/><path d="M26 29L46 19L99 20L173 11L182 14L165 19L178 20L61 27Z" opacity=".6"/></g>',436,74,"0 0 218 37"),Rect2($Menu.position.x+WIDTH*.05,$Menu.position.y+50.,WIDTH*.9,26.))
	move_child(_wash,2)
	for k in LABELS.size():
		var b := Button.new()
		b.name = "Button%d" % (k+1)
		$Menu.add_child(b)
		H.rect(b,WIDTH*k,0,WIDTH,136.)
		_clear_button(b)
		b.accessibility_name = LABELS[k]
		H.label(b,LABELS[k],Rect2(0,29,WIDTH,44),31,H.INK,"hui",HORIZONTAL_ALIGNMENT_CENTER,2).name="Chinese"
		H.label(b,EN[k],Rect2(0,80,WIDTH,24),17,H.MUTED,"roman",HORIZONTAL_ALIGNMENT_CENTER,1).name="English"
		b.draw.connect(_draw_row.bind(b))
		b.pressed.connect(selected.emit.bind(k))
		b.mouse_entered.connect(_select.bind(k,false))
		b.focus_entered.connect(_select.bind(k,true))
		b.gui_input.connect(_on_key.bind(k))
	var products := Button.new()
	products.name = "Products"
	add_child(products)
	H.rect(products,110,39,474,188)
	_clear_button(products)
	products.tooltip_text = "选择篇目"
	products.accessibility_name = products.tooltip_text
	# Keep the seven directions in their own loop. Tab and Shift+Tab also
	# reach the original product selector, with a visible keyboard focus ring.
	products.focus_mode = FOCUS_ALL
	var focus:=H.box(Color.TRANSPARENT,Color("#2381afa3"),2,12)
	focus.draw_center=false
	products.add_theme_stylebox_override("focus",focus)
	products.focus_previous=products.get_path_to($Menu/Button7)
	products.focus_next=products.get_path_to($Menu/Button1)
	$Menu/Button1.focus_previous=$Menu/Button1.get_path_to(products)
	$Menu/Button7.focus_next=$Menu/Button7.get_path_to(products)
	products.focus_entered.connect(_wash.hide)
	products.focus_exited.connect(_refresh)
	products.pressed.connect(get_parent().show_products)
	H.font($Status,17,H.RED,"sans")
	H.rect($Status,60,905,1160,45)
	$Status.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	$Status.mouse_filter = MOUSE_FILTER_IGNORE
	_make_rings()
	_refresh()
	visibility_changed.connect(_refresh)

func _clear_button(button:Button) -> void:
	for state:String in ["normal","hover","focus","pressed","hover_pressed","disabled"]:
		button.add_theme_stylebox_override(state,StyleBoxEmpty.new())
	button.mouse_default_cursor_shape = CURSOR_POINTING_HAND

func _draw_row(b: Button) -> void:
	if b.get_index()!=0:
		for y in range(26,110):
			b.draw_line(Vector2(0,y),Vector2(0,y+1),Color(H.MUTED,.37*sin((y-26.)*PI/84.)))
	if _keyboard and b.has_focus():
		b.draw_line(Vector2(45,107),Vector2(WIDTH-45,107),H.RED,1.)

func _on_key(event:InputEvent,k:int) -> void:
	for pair in [["ui_left",-1],["ui_up",-1],["ui_right",1],["ui_down",1]]:
		if event.is_action_pressed(pair[0],true):
			get_viewport().set_input_as_handled()
			for j in range(1,8):
				var target:Button = $Menu.get_child(posmod(k+pair[1]*j,7))
				if not target.disabled:
					target.grab_focus()
					break
			return

func _select(k:int,keyboard:bool) -> void:
	if $Menu.get_child(k).disabled:
		return
	if not keyboard:
		var current:=get_viewport().gui_get_focus_owner()
		if current!=null and $Menu.is_ancestor_of(current) and not $Menu.get_child(k).has_focus():
			$Menu.get_child(k).grab_focus()
	_keyboard=keyboard and not Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT)
	_focus=k
	_refresh()

func _refresh() -> void:
	if not is_inside_tree() or not is_instance_valid(_wash): return
	if _motion: _motion.kill()
	var x:float = $Menu.position.x+WIDTH*(_focus+.05)
	if H.reduced or _prior<0 or _focus==_prior:
		_wash.position.x=x
	else:
		_motion=create_tween().set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
		_motion.tween_property(_wash,"position:x",x,.21)
	_prior=_focus
	_wash.visible = not $Menu.get_child(_focus).disabled and not $Products.has_focus()
	for b:Button in $Menu.get_children():
		var active := not b.disabled and b.get_index()==_focus
		b.modulate.a=.46 if b.disabled else 1.
		var cn:Label=b.get_node("Chinese")
		cn.position.y=25 if active else 29
		cn.add_theme_color_override("font_color",Color("#005ca7" if active else "#1a436a"))
		b.get_node("English").add_theme_color_override("font_color",Color("#19629a" if active else "#607d94"))
		b.queue_redraw()

func has_pressed_button() -> bool:
	for b:Button in $Menu.get_children():
		if b.button_pressed: return true
	return $Products.button_pressed
