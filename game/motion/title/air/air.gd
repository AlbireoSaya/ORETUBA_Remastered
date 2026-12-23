extends Node2D

# Snow in ASU20's original 800 x 600 composition. A single material draws
# the different focal planes. VERTEX is local, so letterboxing never enters
# the exposure calculation. The small blue penumbra survives the white sky.
const SNOW_SHADER := """
shader_type canvas_item;
render_mode unshaded;
uniform sampler2D art : source_color, filter_linear, repeat_disable;
varying vec2 page;
void vertex() {
	page = VERTEX / vec2(800.,600.);
}
void fragment() {
	vec2 q = UV * 2.0 - 1.0;
	q.x += (COLOR.r - 0.5) * 0.58 * q.y;
	q.y *= 0.83 + 0.37 * COLOR.g;
	float r2 = dot(q,q);
	float blur = COLOR.b;
	float core = 1.0 - smoothstep(0.02,0.38,r2);
	float veil = max(0., exp(-3.8*r2) - 0.024);
	float mask = mix(core * 0.71 + veil * 0.29, veil, blur);
	vec3 ground = texture(art, page).rgb;
	float sun = smoothstep(0.74,0.98,dot(ground, vec3(0.26,0.64,0.10)));
	vec3 pearl = mix(vec3(0.596,0.727,0.865),vec3(0.77,0.847,0.93),
					 smoothstep(0.0,0.56,r2));
	COLOR = vec4(mix(vec3(0.985,0.995,1.0),pearl,sun),mask*COLOR.a);
}
"""

# Thin, asymmetric jet widening over the original painted wisp. Displace
# density along the centre line; no repeating circular particles or TIME.
const VAPOUR_SHADER := """
shader_type canvas_item;
render_mode unshaded;
uniform sampler2D eddies : filter_linear, repeat_enable;
uniform float seconds;
uniform float wind;
uniform float phase;
uniform float density;
void fragment() {
	vec2 p = UV * vec2(232.0,172.0) - vec2(0.0,33.0);
	float x = p.x * (1.0 + 0.13 * wind);
	float drift = smoothstep(22.0,145.0,x);
	float centre = 75.0 * (1.0 - exp(-x / 37.0)) - 31.0 * smoothstep(60.0,182.0,x);
	centre += drift * (4.0*sin(seconds*1.63 + x*0.025) - 6.5*wind);
	float y = p.y - centre;
	vec2 flow = vec2(x - seconds * 39.0, y + seconds * 6.0);
	float a = texture(eddies,flow / vec2(202.0,154.0)).r - 0.5;
	float b = texture(eddies,(flow.yx - vec2(0.,seconds*9.0))/vec2(87.0,111.0)).r - 0.5;
	float width = 2.2 + x * 0.204;
	float q = (y + (a * 1.42 + b * 0.62) * width) / width;
	float cloud = exp(-0.53*q*q) * clamp(0.86 + a*0.85 + b*0.43,0.33,1.28);
	float front = 44.0 + 161.0*sqrt(phase) + 20.0*min(1.,density);
	float tail = 4.0 + 80.0*smoothstep(0.14,1.0,phase);
	float taper = smoothstep(tail,tail+43.,x) * (1.0 - smoothstep(front-34.,front+42.,x));
	taper *= (1.0-smoothstep(98.,208.,x)) * (1.-smoothstep(198.,232.,p.x));
	taper *= smoothstep(0.,0.19,UV.y) * (1.-smoothstep(0.79,1.,UV.y));
	COLOR = vec4(0.982,0.992,1., cloud * taper * density * 0.255);
}
"""

# (independent coordinate, silhouette) for the open city, the gap under
# the first lock, the lower railing and the right side respectively.
const SKY := [Vector2(0,228),Vector2(36,219),Vector2(142,215),Vector2(204,206),
	Vector2(251,192),Vector2(311,160),Vector2(341,136),Vector2(367,105),
	Vector2(369,68),Vector2(381,29),Vector2(399,0)]
const LOCK := [Vector2(0,260),Vector2(33,241),Vector2(67,233),Vector2(146,227),
	Vector2(199,222),Vector2(240,214),Vector2(272,202)]
const STREET := [Vector2(0,334),Vector2(13,318),Vector2(43,300),
	Vector2(88,278),Vector2(142,257),Vector2(198,236),Vector2(272,199)]
const RAIL := [Vector2(405,0),Vector2(432,10),Vector2(481,46),Vector2(532,88),
	Vector2(541,85),Vector2(557,61),Vector2(600,43)]
const RIGHT := [Vector2(0,699),Vector2(38,734),Vector2(76,755),Vector2(125,763),
	Vector2(194,761),Vector2(256,737),Vector2(309,708),Vector2(358,657),
	Vector2(402,665),Vector2(463,689),Vector2(509,718),Vector2(600,781)]
const WISP := [Vector2(47,731),Vector2(81,767),Vector2(128,786),
	Vector2(174,795),Vector2(223,795),Vector2(281,784)]

class Flake:
	var start: Vector2
	var speed: float
	var radius: float
	var twist: float
	var alpha: float
	var band: int
	var pace: float
	var bend: float

var _flakes: Array[Flake] = []
var _vapour: ColorRect
var _mist: ShaderMaterial
var _time := 0.0
var _snow := 0.0
var _gust := 0.0
var _wind_distance := 0.0
var _last_time := -1.0

func setup(art: Texture2D) -> void:
	var ice := _material(SNOW_SHADER)
	ice.set_shader_parameter("art", art)
	material = ice
	_mist = _material(VAPOUR_SHADER)
	var noise := FastNoiseLite.new()
	noise.seed = 2137
	noise.frequency = 0.046
	noise.fractal_octaves = 3
	_mist.set_shader_parameter("eddies", ImageTexture.create_from_image(noise.get_seamless_image(128,128)))
	_vapour = ColorRect.new()
	_vapour.name = "Breath"
	_vapour.size = Vector2(232,172)
	_vapour.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_vapour.material = _mist
	_vapour.visible = false
	add_child(_vapour)

	var rng := RandomNumberGenerator.new()
	rng.seed = 20261218
	for band in range(3):
		for i in range([211,106,22][band]):
			var f := Flake.new()
			f.band = band
			f.start = Vector2(rng.randf_range(-16,816),rng.randf_range(-16,616))
			f.speed = rng.randf_range(0.66,1.32) * [15.0,32.0,54.0][band]
			f.radius = rng.randf_range(0.70,1.34) * [1.49,2.70,5.35][band]
			f.twist = rng.randf()*TAU
			f.alpha = rng.randf_range(0.49,0.95) * [0.83,1.0,0.71][band]
			f.pace = rng.randf_range(0.47,1.17)
			f.bend = rng.randf_range(0.13,0.38) * f.speed
			_flakes.append(f)

func _material(code: String) -> ShaderMaterial:
	var mat := ShaderMaterial.new()
	mat.shader = Shader.new()
	mat.shader.code = code
	return mat

func apply_frame(p: Dictionary) -> void:
	_time = p.get("t",0.0)
	_snow = clampf(p.get("snow",0.0),0.0,1.5)
	_gust = clampf(p.get("wind",0.0),-1.0,1.0)
	# Integrating wind avoids sideways jumps on a gust. A repeated probe or
	# a frozen frame does not advance the flow even if a caller reuses dt.
	var dt := float(p.get("dt",0.0))
	if _time != _last_time:
		if _last_time < 0.0 or absf(_time-_last_time-dt) > 0.001:
			# A seek (including a still probe) has no intervening wind samples.
			_wind_distance = 0.42 * _time
		else:
			_wind_distance += _gust * dt
	_last_time = _time
	var strength := clampf(p.get("mist",0.0),0.0,1.5) * clampf(p.get("exhale",0.0),0.0,1.0)
	_vapour.visible = strength > 0.001
	if _vapour.visible:
		_vapour.position = Vector2(509,249) + Vector2(p.get("mouth_offset",Vector2.ZERO))
		_mist.set_shader_parameter("seconds", _time)
		_mist.set_shader_parameter("wind", _gust)
		_mist.set_shader_parameter("density", strength)
		_mist.set_shader_parameter("phase", clampf(0.5-0.5*float(p.get("breath",0.0)),0.0,1.0))
	queue_redraw()

func _profile(knots: Array, value: float) -> float:
	var previous: Vector2 = knots[0]
	for i in range(1,knots.size()):
		var current: Vector2 = knots[i]
		if value <= current.x:
			return lerpf(previous.y,current.y,inverse_lerp(previous.x,current.x,value))
		previous = current
	return previous.y

func _clearance(pos: Vector2) -> float:
	var x := pos.x
	var y := pos.y
	if x < 399.0 and y < 340.0:
		var room := _profile(SKY,x) - y
		if x < 272.0 and y > 198.0:
			room = maxf(room,minf(y-_profile(LOCK,x),_profile(STREET,x)-y))
		return minf(room,399.0-x)
	if x < 90.0 and y > 405.0:
		return minf(_profile(RAIL,y)-x,x-14.0*smoothstep(481.0,532.0,y))
	if x > 656.0:
		var room := x-_profile(RIGHT,y)
		if y > 44.0 and y < 285.0:
			room = minf(room,absf(x-_profile(WISP,y))-4.0)
		return room
	return -1.0

func _location(f: Flake) -> Vector2:
	var a := _time*f.pace + f.twist
	var x := f.start.x - _wind_distance*f.speed*0.87 + f.bend*(sin(a)+0.28*sin(1.91*a))
	var y := f.start.y + _time*f.speed + 0.29*f.bend*cos(1.6*a)
	return Vector2(wrapf(x,-16.0,816.0),wrapf(y,-16.0,616.0))

func _opacity(f: Flake, pos: Vector2) -> float:
	var cover := 1.0
	if f.band < 2:
		# Conservative soft clearance allows for the character's own movement.
		cover = smoothstep(5.0+f.radius,15.0+f.radius,_clearance(pos))
	else:
		cover = smoothstep(1.0,1.4,((pos-Vector2(535,195))/Vector2(133,163)).length())
	if cover <= 0.0:
		return 0.0
	var flicker := 0.85 + 0.15*sin(_time*f.pace*1.75 + f.twist)
	return minf(1.0,_snow*f.alpha*cover*flicker)

func _draw() -> void:
	if _snow <= 0.0:
		return
	for f in _flakes:
		var pos := _location(f)
		var alpha := _opacity(f,pos)
		if alpha <= 0.008:
			continue
		var size := Vector2.ONE*f.radius
		var spin := _time*f.pace+f.twist
		draw_rect(Rect2(pos-size,size*2.0),Color(0.5+0.49*sin(spin),0.5+0.49*cos(spin*1.2),
			[0.66,0.26,1.0][f.band],alpha))
