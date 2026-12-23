extends Node2D
## Skin a continuous rectangular sheet. One common lattice for the original
## and all of its variants. Hair and fingers share edges with the same face.
const Motion := preload("res://motion/cg/paper.gdshader")
const COLS := 161
const ROWS := 121
const MAX_ACTORS := 10
const MAX_ZONES := 80
const MAX_EYES := 8
const SAMPLES := 17
const PARTS := ["head", "coat", "arm", "lock", "pin", "cuts"]
var _original: Sprite2D
var _mesh: MeshInstance2D
var _mat: ShaderMaterial
var _people: Array = []
var _tempo := PackedVector4Array()
var _gesture := PackedVector4Array()
var _detail := {}
var _blink := PackedFloat32Array()

func _ready() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	texture_repeat = CanvasItem.TEXTURE_REPEAT_DISABLED
	_original = Sprite2D.new()
	_original.centered = false
	add_child(_original)
	_mesh = MeshInstance2D.new()
	_mesh.visible = false
	add_child(_mesh)
	_mat = ShaderMaterial.new()
	_mat.shader = Motion
	_mesh.material = _mat

static func _lattice() -> ArrayMesh:
	var points := PackedVector2Array()
	points.resize(COLS*ROWS)
	var indices := PackedInt32Array()
	indices.resize((COLS - 1)*(ROWS - 1)*6)
	var pos := 0
	for y in ROWS:
		for x in COLS:
			var i := y*COLS+x
			points[i] = Vector2(float(x)/(COLS-1), float(y)/(ROWS-1))
			if x < COLS-1 and y < ROWS-1:
				indices[pos] = i
				indices[pos+1] = i+1
				indices[pos+2] = i+COLS+1
				indices[pos+3] = i
				indices[pos+4] = i+COLS+1
				indices[pos+5] = i+COLS
				pos += 6
	var data: Array = []
	data.resize(Mesh.ARRAY_MAX)
	data[Mesh.ARRAY_VERTEX] = points
	data[Mesh.ARRAY_TEX_UV] = points
	data[Mesh.ARRAY_INDEX] = indices
	var lattice := ArrayMesh.new()
	lattice.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,data)
	return lattice

static func _v4s(n: int) -> PackedVector4Array:
	var out := PackedVector4Array()
	out.resize(n)
	return out

func bind_art(card: Dictionary, art: Texture2D) -> void:
	_original.texture = art
	_original.visible = true
	_mesh.visible = false
	_mesh.texture = null
	_people = []
	_detail = {"reason":str(card.get("reason","")), "mode":"static", "people":0, "eyes":0,
		"group":str(card.get("group","")), "size":card.get("size",[])}
	var pose: Array = card.get("people",[])
	if card.get("mode","") != "motion" or pose.is_empty() or pose.size() > MAX_ACTORS:
		return
	if _mesh.mesh == null:
		_mesh.mesh = _lattice()
	var roots := _v4s(MAX_ACTORS)
	var heads := _v4s(MAX_ACTORS)
	var body := _v4s(MAX_ACTORS)
	var field := _v4s(MAX_ZONES)
	var turns := _v4s(MAX_ZONES)
	var charts := _v4s(MAX_EYES)
	var spans := _v4s(MAX_EYES)
	var metrics := _v4s(MAX_EYES)
	var shades := _v4s(MAX_EYES)
	var strands := _v4s(MAX_EYES*5)
	var strand_inks := _v4s(MAX_EYES*5)
	var curves := _v4s(MAX_EYES*SAMPLES)
	var knots := _v4s(MAX_EYES*4)
	var skin := _v4s(MAX_EYES)
	var count := 0
	var eye_count := 0
	for i in pose.size():
		var a: Dictionary = pose[i]
		var axis := Vector2(a.axis[0],a.axis[1]).normalized()
		roots[i] = Vector4(a.neck[0],a.neck[1],axis.x,axis.y)
		var stops := PackedInt32Array([count])
		for part: String in PARTS:
			for z: Array in a.get(part,[]):
				if count >= MAX_ZONES:
					_detail.reason = "标定区超出网格上限"
					return
				if part == "cuts":
					field[count] = Vector4(z[0],z[1],z[2],z[3])
				else:
					var angle := deg_to_rad(float(z[4]))
					field[count] = Vector4(z[0],z[1],1.0/float(z[2]),1.0/float(z[3]))
					turns[count] = Vector4(cos(angle),sin(angle),z[5],z[6])
				count += 1
			stops.append(count)
		heads[i] = Vector4(stops[0],stops[1],stops[2],stops[3])
		body[i] = Vector4(stops[4],stops[5],stops[6],a.bias)
		for e: Dictionary in a.get("eyes", []):
			if eye_count >= MAX_EYES:
				_detail.reason = "眼部标定超出上限"
				return
			var k := eye_count
			charts[k] = Vector4(e.origin[0],e.origin[1],cos(e.angle)/e.factor,sin(e.angle)/e.factor)
			spans[k] = Vector4(e.lo,e.hi,e.weight,i)
			var unit: Array = e.get("metric",[1.0,1.0])
			var shade: Array = e.get("shade",[0.0,0.0,0.0])
			var fringe: Array = e.get("fringe",[])
			var hairs := mini(5,fringe.size())
			var marks: Array = e.get("knots",[])
			metrics[k] = Vector4(unit[0],unit[1],hairs,1. if not marks.is_empty() else 0.)
			if marks.size() == SAMPLES:
				for j in 4:
					var x := 4*j
					knots[4*k+j] = Vector4(marks[x],marks[x+1],marks[x+2],marks[x+3])
			for j in hairs:
				var strand: Array = fringe[j]
				strands[k*5+j] = Vector4(strand[0],strand[1],strand[2],strand[3])
				strand_inks[k*5+j] = Vector4(strand[4],strand[5],strand[6],0.)
			shades[k] = Vector4(shade[0],shade[1],shade[2],0.)
			skin[k] = Vector4(e.skin[0],e.skin[1],e.skin[2],e.style)
			for j in SAMPLES:
				var v: Array = e.line[j]
				curves[k*SAMPLES+j] = Vector4(v[0],v[1],v[2],v[3])
			eye_count += 1
	_tempo = _v4s(MAX_ACTORS)
	_gesture = _v4s(MAX_ACTORS)
	_blink.resize(MAX_ACTORS)
	_blink.fill(0.0)
	_mesh.texture = art
	_mesh.scale = art.get_size()
	_people = pose
	var holds_paper:bool=card.get("sha256","")=="2335786e65919617f642feb1eb34f33642678839f985b6b3d849e4c9861c5bbd"
	_mat.set_shader_parameter(&"cg_holds_paper",holds_paper)
	if holds_paper:
		_detail.reason="手握蓝色纸卷，另一只手落在纸面。"
	_mat.set_shader_parameter(&"cg_sheet",Vector4(card.rect[0],card.rect[1],card.rect[2],card.rect[3]))
	_mat.set_shader_parameter(&"cg_cast_size",_people.size())
	_mat.set_shader_parameter(&"cg_joints",roots)
	_mat.set_shader_parameter(&"cg_indices_a",heads)
	_mat.set_shader_parameter(&"cg_indices_b",body)
	_mat.set_shader_parameter(&"cg_zone",field)
	_mat.set_shader_parameter(&"cg_turn",turns)
	_mat.set_shader_parameter(&"cg_eye_count",eye_count)
	_mat.set_shader_parameter(&"cg_chart",charts)
	_mat.set_shader_parameter(&"cg_bounds",spans)
	_mat.set_shader_parameter(&"cg_metrics",metrics)
	_mat.set_shader_parameter(&"cg_shades",shades)
	_mat.set_shader_parameter(&"cg_strands",strands)
	_mat.set_shader_parameter(&"cg_strand_inks",strand_inks)
	_mat.set_shader_parameter(&"cg_line",curves)
	_mat.set_shader_parameter(&"cg_knots",knots)
	_mat.set_shader_parameter(&"cg_complexion",skin)
	_detail.merge({"people":_people.size(), "eyes":eye_count, "regions":count,
		"mode":"dynamic", "rect":card.rect},true)

static func _lift(t: float, period: float, phase: float) -> float:
	var c := fposmod(t/period + phase + .018*sin(.73*t+5.47*phase),1.)
	var h := smoothstep(0.,.363,c)*(1.-smoothstep(.412,.947,c))
	return (1.93*h-.91)*(.89+.075*sin(.411*t+3.88*phase))

static func _lid(age: float) -> float:
	return smoothstep(0.,.126,age)*(1.-smoothstep(.182,.420,age))

func apply_frame(state: Dictionary, manual: float) -> void:
	var t := float(state.get("t",0.0))
	var raw := _people.is_empty() or bool(state.get("original",false))
	_original.visible = raw
	_mesh.visible = not raw
	_detail.original = raw
	if raw:
		return
	for i in _people.size():
		var p: Dictionary = _people[i]
		var period := float(p.period)
		var phase := float(p.phase)
		var neck_lag := .124+.017*float(i%5)
		var arm_lag := .240+.026*float(i%5)
		var lead := _lift(t,period,phase)
		var neck := _lift(t-neck_lag,period,phase)
		var arm := _lift(t-arm_lag,period,phase)
		var sway := .26*sin(t*.714+TAU*phase) - .14*_lift(t-arm_lag-.12,period,phase)
		var turn := .17*cos(t*.88+phase*TAU) + .054*neck - .105*sway
		var breeze := .67*sin(t*1.85+phase*TAU) + .22*sin(t*2.71+phase*4.) - .18*arm
		if state.has("breath"):
			lead = clampf(float(state.breath),-1.,1.)
			neck = lead
			arm = lead
			sway = 0.
			turn = 0.
			breeze = 0.
		var interval := 4.83+phase*.91+.33*float(i%3)
		var age := fposmod(t-1.02-1.16*i-phase*.37,interval*2.)
		var close := maxf(_lid(t-manual),maxf(_lid(age),_lid(age-interval+.42)))
		_blink[i] = clampf(float(state.get("closure",close)),0.,1.)
		_tempo[i] = Vector4(lead,neck,arm,sway)
		_gesture[i] = Vector4(deg_to_rad(float(p.roll)*turn),breeze,p.gain,_blink[i])
	_mat.set_shader_parameter(&"cg_pulse",_tempo)
	_mat.set_shader_parameter(&"cg_gesture",_gesture)
	_mat.set_shader_parameter(&"cg_wire",bool(state.get("wire",false)))

func details() -> Dictionary:
	var out := _detail.duplicate()
	var channels: Array = []
	for i in _people.size():
		var v := _tempo[i]
		channels.append({"shoulder":v.x,"neck":v.y,"arm":v.z,"closure":_blink[i]})
	out.channels = channels
	return out

