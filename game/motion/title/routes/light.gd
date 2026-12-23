extends Node2D

# Local light and air in the twelve 800 x 600 route paintings.
var _id := ""
var _falloff: GradientTexture2D
var _t := 0.0
var _float := 0.0
var _light := 0.0
var _wind := 0.0
var _mouth := Vector2.ZERO
var _exhale := 0.0
var _phase := 0.0

const HONEY := Color(1.0,0.82,0.50)
const PEARL := Color(0.86,0.96,1.0)
const AMBER := Color(1.0,0.67,0.38)

func setup(_art: Texture2D, id: String) -> void:
	_id = id
	var gradient := Gradient.new()
	gradient.offsets = PackedFloat32Array([0.0,0.14,0.32,0.54,0.78,1.0])
	gradient.colors = PackedColorArray([Color.WHITE,Color(1,1,1,0.89),Color(1,1,1,0.60),
		Color(1,1,1,0.26),Color(1,1,1,0.06),Color(1,1,1,0)])
	_falloff = GradientTexture2D.new()
	_falloff.gradient = gradient
	_falloff.width = 128
	_falloff.height = 128
	_falloff.fill = GradientTexture2D.FILL_RADIAL
	_falloff.fill_from = Vector2(0.5,0.5)
	_falloff.fill_to = Vector2(1.0,0.5)

func apply_frame(p: Dictionary) -> void:
	_t = p.get("t",0.0)
	_float = clampf(p.get("snow",0.0),0.0,1.5)
	_light = clampf(p.get("mist",0.0),0.0,1.5)
	_wind = clampf(p.get("wind",0.0),-1.0,1.0)
	_mouth = p.get("mouth_offset",Vector2.ZERO)
	_exhale = clampf(p.get("exhale",0.0),0,1)
	_phase = clampf(0.5-0.5*float(p.get("breath",0.0)),0.0,1.0)
	queue_redraw()

func _soft(q: Vector2, rx: float, ry: float, tint: Color, alpha: float, tilt := 0.0) -> void:
	if alpha < 0.001:
		return
	draw_set_transform(q,tilt)
	draw_texture_rect(_falloff,Rect2(-rx,-ry,rx*2,ry*2),false,Color(tint,alpha))

func _glint(p: Vector2, radius: float, tint: Color, seed: float) -> void:
	var a := 0.5+0.5*sin(_t*(1.18+0.18*sin(seed))+seed)
	_soft(p,radius,radius,tint,_light*(0.065+0.29*a*a))
	_soft(p,radius*0.38,radius*0.38,Color.WHITE,_light*0.48*a)

func _dust(origin: Vector2, extent: Vector2, count: int, hue: Color) -> void:
	for i in range(count):
		var f := i*2.394+origin.x
		var age := fposmod(_t*(0.085+0.027*cos(f))+i*0.617,1.0)
		var q := origin+Vector2(extent.x*(0.51+0.39*sin(f)+0.09*sin(_t*0.73+f)),extent.y*(1.0-age))
		var r := 2.1+0.75*cos(f)
		_soft(q,r,r,hue,_float*0.47*sin(PI*age))

func _night() -> void:
	var lights := [Vector2(172,26),Vector2(194,7),Vector2(261,56),Vector2(323,17),
		Vector2(344,36),Vector2(402,40),Vector2(459,59),Vector2(14,498),
		Vector2(40,538),Vector2(75,492),Vector2(112,509),Vector2(126,546),
		Vector2(168,547),Vector2(201,546),Vector2(216,577),Vector2(45,590)]
	for i in range(lights.size()):
		_glint(lights[i],17.0+6.0*sin(i*1.9),PEARL if i%4==0 else HONEY,i*2.46)
	# Passing gleam on the sloping storefront beside the illuminated tree.
	_soft(Vector2(55+18*sin(0.75*_t),311-19*sin(0.75*_t)),58,7,PEARL,_float*0.17,-0.80)
	_breath(Vector2(196,190),1.0)

func _breath(lips: Vector2, density: float) -> void:
	# Detach the tail as the breath fades, leaving the lip line clear.
	if _exhale*_float<=0.001:
		return
	var age := sqrt(_phase)
	for i in range(9):
		var f := i/8.0
		var distance := 10.0 + 18.0*_phase + (41.0+62.0*age)*f
		var q := lips+_mouth+Vector2(distance,6.0+distance*0.28-18.0*f*f)
		q += Vector2(7.0*_wind,4.2*sin(_t*2.2-f*5.0))*f
		var alpha := _float*_exhale*density*0.128*sin(0.15+2.89*f)
		_soft(q,10.0+24.0*f,4.0+17.0*f,PEARL,alpha,0.33-f*0.38)

func _snowfall() -> void:
	for i in range(29):
		var seed := i*5.723
		var radius := 2.6+3.6*(0.5+0.5*cos(seed))
		var y := wrapf(i*153.1+_t*(11.0+3.9*radius),-10.0,610.0)
		var x := wrapf(i*297.8+_t*7+9*sin(_t*0.78+seed)+_wind*6,-10.0,810.0)
		var protect := smoothstep(1.0,1.45,((Vector2(x,y)-Vector2(390,300))/Vector2(192,173)).length())
		_soft(Vector2(x,y),radius,radius*1.14,PEARL,_float*protect*(0.44+0.17*cos(seed+_t)),0.33)

func _draw() -> void:
	if _float+_light<=0:
		return
	var a := sin(_t*0.73)
	var b := sin(_t*0.49+0.8)
	var glow := _light*(0.59+0.36*b)
	match _id:
		"miy01":
			_soft(Vector2(705,172),5,201,PEARL,glow*0.39,-0.448)
			_soft(Vector2(741+30*a,347),17,82,PEARL,_float*0.17,-0.45)
			_soft(Vector2(36,356+43*b),17,97,PEARL,_float*0.19,-0.44)
		"miy05":
			_soft(Vector2(92,136),160,182,HONEY,glow*0.22)
			_soft(Vector2(680,170+87*a),4,124,HONEY,glow*0.23)
			_dust(Vector2(613,12),Vector2(61,281),5,HONEY)
		"hiy10a":
			_night()
		"hiy09":
			_soft(Vector2(89,508),126,114,AMBER,glow*0.23)
			_dust(Vector2(49,451),Vector2(167,134),6,HONEY)
		"nar25":
			_soft(Vector2(202,130),28,179,PEARL,glow*0.25,0.452)
			_soft(Vector2(726,467+33*a),28,133,PEARL,_float*0.14,0.458)
			_dust(Vector2(13,29),Vector2(115,208),4,HONEY)
		"nar13":
			_soft(Vector2(99,152),129,141,PEARL,glow*0.15)
			_soft(Vector2(780,360+105*b),55,113,PEARL,_float*0.22)
		"ai_36a":
			_soft(Vector2(734,26),84,49,HONEY,glow*0.32,-0.32)
			_soft(Vector2(129+73*a,76),106,35,HONEY,_float*0.13,0.76)
		"ai_38":
			# The eyelid layer owns the tear silhouettes. Only bloom the two
			# existing broad reflections, following the head with the pose.
			_soft(Vector2(222,351)+_mouth,18,7,PEARL,_light*(0.16+0.12*a),-0.55)
			_soft(Vector2(485,246)+_mouth,19,7,PEARL,_light*(0.16+0.12*b),-0.28)
			_glint(Vector2(682,279),14.0,Color(0.52,1,0.86),0.3)
			_glint(Vector2(380,479),11.0,Color(0.79,1,0.68),2.7)
			_soft(Vector2(685+10*a,275+7*b),3,3,PEARL,_float*0.35)
		"kob28a":
			_soft(Vector2(563,135),87,6,HONEY,glow*0.34,0.30)
			_soft(Vector2(266,506),27,5,PEARL,glow*0.53,-0.71)
			_soft(Vector2(478+23*a,147+14*b),70,51,HONEY,_float*0.20)
		"kob27":
			_snowfall()
			_soft(Vector2(39,109),81,142,PEARL,glow*0.12)
			_glint(Vector2(751,70),21,PEARL,2.3)
		"mis76":
			# The skylight crosses the display behind the magazines.
			_soft(Vector2(45,192+58*a),7,164,PEARL,glow*0.36)
			_soft(Vector2(722,333-45*b),10,168,PEARL,glow*0.30)
			_soft(Vector2(128+24*a,202),19,140,HONEY,_float*0.17,0.71)
			_breath(Vector2(410,267),0.72)
		"mis74a":
			# Cool reflected light along the exposed sections of the roof rail.
			_soft(Vector2(58+22*a,290-a),55,4,PEARL,glow*0.54,-0.045)
			_soft(Vector2(483-14*a,267+a),46,4,PEARL,glow*0.47,-0.048)
			_soft(Vector2(449+56*a,94+8*b),94,37,Color.WHITE,_float*0.28,-0.07)
	draw_set_transform(Vector2.ZERO)
