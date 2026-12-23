extends Node2D

# ASU21. The plate and the hair meshes sample the same lifted painting.
# Every flying blade uses its own crop from the unmodified source.
const LeafSource := preload("leaf_source.gd")
const SPEED := [87.0,55.0,68.0,93.0,58.0,104.0,84.0,69.0,112.0,78.0,62.0]
const SWAY := [0.86,1.19,0.66,0.91,1.05,1.16,0.75,0.94,1.12,0.84,0.73]
const ROLL := [1.58,1.02,1.17,1.73,1.29,1.45,0.93,1.22,1.06,1.92,1.36]
const RISE := [29.0,38.0,21.0,34.0,26.0,47.0,35.0,56.0,41.0,46.0,31.0]

const BLADE := """
shader_type canvas_item;
render_mode unshaded;
uniform sampler2D blade : source_color, filter_linear, repeat_disable;
uniform vec2 crop_size;
uniform vec2 along;
uniform vec2 half_size;
uniform float roll;
uniform float opacity;
uniform float softness;
vec4 cutout(vec2 local) {
	vec2 across = vec2(-along.y,along.x);
	vec2 offset = along*local.x + across*local.y;
	return texture(blade,vec2(0.5)+offset/crop_size);
}
void fragment() {
	vec2 p = (UV*2.0-1.0)*half_size;
	float u = UV.x*2.0-1.0;
	float twist = roll + u*0.48*sin(roll);
	float tilt = cos(twist);
	float lift = sin(roll)*1.47*(1.0-u*u);
	// A curved blade still shows width when its midrib turns edge-on.
	float projected = sqrt(0.338+0.662*tilt*tilt);
	float v = (p.y-lift)/projected;
	vec2 loc = vec2(p.x,v);
	vec2 dx = vec2(softness,0.0);
	vec2 dy = vec2(0.0,softness/projected);
	vec4 leaf = 0.25*cutout(loc);
	leaf += 0.125*(cutout(loc-dx)+cutout(loc+dx)+cutout(loc-dy)+cutout(loc+dy));
	leaf += 0.0625*(cutout(loc-dy-dx)+cutout(loc-dy+dx)+cutout(loc+dy-dx)+cutout(loc+dy+dx));
	float matte = leaf.a;
	vec3 ink = leaf.rgb/max(leaf.a,0.001);
	vec3 underside = mix(ink,vec3(0.74,0.925,0.61),0.265);
	vec3 color = mix(ink,underside,1.0-smoothstep(-0.6,0.3,tilt));
	color *= 1.0-0.053*(1.0-abs(tilt));
	COLOR = vec4(color,matte * opacity);
}
"""

# Sun comes from upper left, in line with the painter's blue streaks.
# The cool side of the passing cloud is intentionally much fainter.
const SUN := """
shader_type canvas_item;
render_mode unshaded;
uniform float seconds;
uniform float drift;
uniform float amount;
void fragment() {
	float s = seconds*0.57;
	float x = UV.x - 0.205*UV.y - 0.055*sin(s) - 0.019*sin(1.8*drift);
	float ray = 1.0-smoothstep(0.007,0.091,abs(x-0.053));
	float wash = 1.0-smoothstep(0.047,0.325,abs(x-0.41-0.112*sin(s*0.83)));
	float glint = 1.0-smoothstep(0.005,0.045,abs(x-0.171+0.018*cos(s)));
	float shade = 1.0-smoothstep(0.015,0.365,abs(x-0.68-0.20*sin(s*0.72)));
	float face = smoothstep(0.62,1.23,length((UV-vec2(0.286,0.20))/vec2(0.12,0.17)));
	float warm = (0.095*ray + 0.056*wash + 0.039*glint) * (0.77+0.23*cos(s*1.3));
	float cool = 0.035*shade*(0.55+0.45*sin(s));
	vec3 tint = mix(vec3(0.29,0.59,0.81),vec3(1.0,1.0,0.94),warm/max(0.00001,warm+cool));
	COLOR = vec4(tint,amount*face*(warm+cool));
}
"""

var _plate: ImageTexture
var _centres := PackedVector2Array()
var _angles := PackedFloat32Array()
var _leaves: Array[ColorRect] = []
var _sun: ColorRect
var _wind_distance := 0.0
var _leaf_travel := 0.0
var _leaf_clock := 0.0
var _last_time := -1.0

var _source := LeafSource.new()
var _page: Image
var _blade: Shader

func setup(art: Texture2D) -> void:
	_page = art.get_image()
	_blade = Shader.new()
	_blade.code = BLADE


func build_step() -> int:
	if _page == null or _page.get_size() != Vector2i(1934, 1450):
		return -1
	var i := _leaves.size()
	if i < LeafSource.STATIONS.size():
		_leaves.append(_patch(_source._lift_one(_page, i), _blade))
		return 0
	_plate = ImageTexture.create_from_image(_page)
	_page = null
	_blade = null
	if _plate == null:
		return -1
	_sun = ColorRect.new()
	_sun.name = "JuneSun"
	_sun.size = Vector2(800,600)
	_sun.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var mat := ShaderMaterial.new()
	mat.shader = Shader.new()
	mat.shader.code = SUN
	_sun.material = mat
	_sun.visible = false
	add_child(_sun)
	return 1

func leaf_plate() -> Texture2D:
	return _plate

func _patch(item: Dictionary, shader: Shader) -> ColorRect:
	var part := ColorRect.new()
	var pivot: Vector2 = item.radius
	var axis: Vector2 = item.along
	var crop: Image = item.image
	_centres.append(item.centre)
	_angles.append(axis.angle())
	part.name = "Leaf"+str(_leaves.size())
	part.mouse_filter = Control.MOUSE_FILTER_IGNORE
	part.size = pivot*2.0
	part.pivot_offset = pivot
	part.position = item.centre-pivot
	part.rotation = axis.angle()
	part.visible = false
	var mat := ShaderMaterial.new()
	mat.shader = shader
	mat.set_shader_parameter("blade",ImageTexture.create_from_image(crop))
	mat.set_shader_parameter("crop_size",Vector2(crop.get_size())/LeafSource.SCALE)
	mat.set_shader_parameter("along",axis)
	mat.set_shader_parameter("half_size",pivot)
	mat.set_shader_parameter("softness",clampf(pivot.x*0.024,0.38,0.75))
	part.material = mat
	add_child(part)
	return part

func apply_frame(p: Dictionary) -> void:
	var t := float(p.get("t",0.0))
	var dt := float(p.get("dt",0.0))
	var wind := clampf(p.get("wind",0.0),-1.0,1.0)
	var leaf := clampf(p.get("snow",0.0),0.0,1.5)
	var sun := clampf(p.get("mist",0.0),0.0,1.5)
	if t != _last_time:
		if _last_time < 0.0 or absf(t-_last_time-dt) > 0.001:
			# A seek has no sampled wind history. Use average summer drift.
			_wind_distance = t*0.42
			# Do not seed a zero phase just because a neutral comparison
			# preceded the active pass at this same time.
			_leaf_travel = _wind_distance
			_leaf_clock = t
		else:
			_wind_distance += wind*dt
			_leaf_travel += wind*dt*leaf
			_leaf_clock += dt*leaf
	_last_time = t
	_sun.visible = sun > 0.0
	if _sun.visible:
		_sun.material.set_shader_parameter("seconds",t)
		_sun.material.set_shader_parameter("drift",_wind_distance)
		_sun.material.set_shader_parameter("amount",sun)
	for i in range(_leaves.size()):
		var part := _leaves[i]
		part.visible = leaf > 0.0
		if part.visible:
			_fly(part,i,_leaf_clock,leaf,wind)

func _fly(part: ColorRect, i: int, t: float, amount: float, wind: float) -> void:
	var start := _centres[i]
	var beat: float = SWAY[i]*t
	var bias := i*1.83
	var wave := sin(beat+bias)-sin(bias)
	# Air already carries the leaves forward in a lull. A contrary wind can
	# reverse them. Travel is integrated before wrapping outside both edges.
	var drift: float = SPEED[i]*(0.18*t + 0.82*_leaf_travel)
	var x := wrapf(start.x + drift + wave*6.7*amount,-45.0,845.0)
	var bob := 0.42*wave + 0.19*sin(beat*2.3) - 0.38*sin(beat*0.51)
	var rise: float = RISE[i]*amount
	var y := start.y + bob*rise - wind*8.0*sin(beat)
	if start.y>500:
		y -= 0.71*rise*(1.0-cos(beat*0.72))
	var pos := Vector2(x,y)
	var zoom := 1.0+0.092*wave*amount
	var angle := 0.52*wave + 0.27*sin(1.9*beat) + 0.19*wind*sin(beat)
	part.position = pos-part.pivot_offset
	part.rotation = _angles[i]+angle*amount
	part.scale = Vector2.ONE*zoom
	var turn: float = t*ROLL[i]+0.36*wave+0.48*_leaf_travel
	var cover := smoothstep(1.0,1.55,((pos-Vector2(226,125))/Vector2(102,97)).length())
	part.material.set_shader_parameter("roll",turn)
	part.material.set_shader_parameter("opacity",cover*(0.951+0.045*cos(turn)))
