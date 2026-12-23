extends Node2D
## Skin a continuous rectangular sheet. One common lattice for the original
## and all of its variants. Hair and fingers share edges with the same face.
const Motion := preload("res://motion/cg/paper.gdshader")
# Generated from the admitted card digest and the existing actor/eye order.
# Each side is an ordered (local y, x) polyline. The original plate supplies
# the hair outside it, including at intermediate closures.
const FINISH := {
	"1051b380dbd5a5b4370a525e297dc957e6d8f1519dbe0d8c78dcb9f123341728": {"0":{"code":1,"floor":{"2":71.0,"10":65.0,"11":54.0,"12":46.0,"13":38.0,"14":30.0}}},
	"13560c063cf5dbbf5300b1f685e3817e0786506dc1d746bcbbf1bcdf66ad63db": {"0":{"code":1},"1":{"code":3,"right":[-26,55,-3,49.5,15,44.8,65,35.3]},"2":{"code":1,"right":[1,88,17,80.5,47,80.5,47,80.5]}},
	"1c4efecdbb5f84a624b4487142b55f7f6a52cca920d8127d39ec59bcea6b44cd": {"0":{"code":1},"1":{"code":1}},
	"2586b7ad4df5b1bf3ce7e64cf15841ea8a80e9087b5f37cb79c7f8195904353e": {"0":{"code":1},"1":{"code":1}},
	"263687b285db4ade6e4a6d4b20d7de5320dadec0f5deead0b4eeb428ba11f027": {"0":{"code":1},"1":{"code":1}},
	"28d052f3a7b2a77b08cbe317180adc2f1b62a9b9cb258ae0447da638ef3dae57": {"0":{"code":1},"1":{"code":2,"right":[-30,55,-5,49,12,41,41,31],"keep":[0,3]}},
	"37ac4386edf6fe14d52ba6e463e0cd01ef03c0aff5c855be432dff2cc0348c2f": {"0":{"code":1},"1":{"code":1,"right":[-10,44,3,35,10,29,32,25.1]},"2":{"code":1,"left":[0,-28.5,12,-25.5,23,-21.7,31,-19.5]},"3":{"code":1}},
	"434c879cd48e0483dfcb6a471c2fda4ef858d23b2ab3b7ec18723e837900daf9": {"0":{"code":1,"left":[-9,-53.4,0,-50.3,23,-44.1,52,-37.2]},"1":{"code":1}},
	"7361635f9500c2a809eca915f145ec4510d99606326172e6360671f2c8c38e06": {"0":{"code":1},"1":{"code":1,"right":[0,39.8,13,34,39,26.8,39,26.8]}},
	"7b0e771bb23d01eef2a494edb75bfad8a28504b14bc5b6c2a8ea558674cf0e3a": {"0":{"code":1},"1":{"code":1}},
	"8ece719f0f40209e0ead11f19c74e1cd055e7ba45ca762dfde942f37a834834e": {"0":{"code":1},"1":{"code":1}},
	"a667f6321ca2ab3f1433457b3611a4599d08cb9e0ce890607005b94f01645e6b": {"0":{"code":1},"1":{"code":1,"right":[-11,44,2,36,11,30,34,25.7]},"2":{"code":1,"left":[0,-28.5,12,-25.5,23,-21.7,31,-19.5]},"3":{"code":1}},
	"b1d4400cd57d796431eb9b8f79e767b38c9b218203cd36beac77998eef958f9e": {"0":{"code":1},"1":{"code":1},"2":{"code":1},"3":{"code":1,"right":[-2,28.5,8,25.9,20,21.6,31,14.4]}},
	"b680cd1b395b93b2a51fa8e781a95248a73339f8acef771084d3c8156ae26d34": {"0":{"code":1,"floor":{"1":29.0,"2":37.0,"3":36.0,"10":35.0,"11":30.0,"12":28.5,"14":24.0,"16":13.5}}},
	"b824a8c1d4545eefeda9627dd77f0d4e805d19ca225209e2bc120d60dda26058": {"0":{"code":1},"1":{"code":1,"right":[0,49,15,46,35,44,35,44]},"2":{"code":1,"left":[0,-37,10,-32,21,-28.4,37,-23.8]},"3":{"code":1}},
	"b83f6f39b8c2ebe01c4a72d45ac3ec4966c36babf9cbb163987f8a6a7a7d8456": {"0":{"code":1},"1":{"code":1,"right":[-7,36,9,30.7,32,25.1,32,25.1]}},
	"ba9cd23f7dd03ec1b577ecd982cfc25ad3a6413a6bca6f03dc50b52c3c086a7a": {"0":{"code":1},"1":{"code":1,"right":[-4,55,11,51.2,27,44.8,47,33.5]}},
	"d9e6b0cded283be4a96e4fe22f9866c03ab4321083bd73994fbb4102b9c1caa4": {"0":{"code":1},"1":{"code":1,"right":[0,39.8,13,34,39,26.8,39,26.8]}},
	"df0b78c920930446137571cd233ee8b509c19f2cecb159bd268d79c8d044ee13": {"0":{"code":1},"1":{"code":1}},
	"f770d843d6bc2b8a1caa1076120cb843cdce9dcd8773220737463047976a61f2": {"0":{"code":1},"1":{"code":1,"right":[0,39.8,13,34,39,26.8,39,26.8]}},
	"ff3da1a6aee78c3fc953100bb632cbd9d0f8dbe0568206a545c0a28e96a77071": {"0":{"code":1},"1":{"code":1},"2":{"code":1}}
}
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
	var corrections: Dictionary = FINISH.get(card.get("sha256",""),{})
	var finishes := _v4s(MAX_EYES)
	var edges := _v4s(4*MAX_EYES)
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
			var adjust: Dictionary = corrections.get(str(k),{})
			var floor_y: Dictionary = adjust.get("floor",{})
			if adjust.has("keep"):
				var kept: Array = []
				for point in adjust.keep:
					kept.append(fringe[int(point)])
				fringe = kept
			finishes[k] = Vector4(adjust.get("code",0),1. if adjust.has("left") else 0.,1. if adjust.has("right") else 0.,0.)
			for side in 2:
				var path: Array = adjust.get("left" if side==0 else "right",[])
				if path.size()==8:
					edges[4*k+side*2] = Vector4(path[0],path[1],path[2],path[3])
					edges[4*k+side*2+1] = Vector4(path[4],path[5],path[6],path[7])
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
				curves[k*SAMPLES+j] = Vector4(v[0],v[1],floor_y.get(str(j),v[2]),v[3])
			eye_count += 1
	_tempo = _v4s(MAX_ACTORS)
	_gesture = _v4s(MAX_ACTORS)
	_blink.resize(MAX_ACTORS)
	_blink.fill(0.0)
	_mesh.texture = art
	_mesh.scale = art.get_size()
	_people = pose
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
	_mat.set_shader_parameter(&"cg_finish",finishes)
	_mat.set_shader_parameter(&"cg_hair_edges",edges)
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

