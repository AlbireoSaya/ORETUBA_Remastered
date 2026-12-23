extends Node2D
## Skin a continuous rectangular sheet. One common lattice for the original
## and all of its variants. Hair and fingers share edges with the same face.
const Motion := preload("res://motion/cg/paper.gdshader")
# Generated from the admitted card digest and the existing actor/eye order.
# Each side is an ordered (local y, x) polyline. The original plate supplies
# the hair outside it, including at intermediate closures.
const FINISH := {
	"10f1d3d0c25cda17481816e39d3973019188febafac81822e34a1f616043117f": {"0":{"code":1,"pad":[14.0,0.0],"left":[-12,-72,-1,-80,19,-86,27,-81],"floor":{"0":26.1}},"1":{"code":1,"right":[4,82,16,77,29,64,58,51],"keep":[0,1,2]}},
	"1235056e1294c7d25d6b6ddb1f3a9aa51db2f96a3f0f7ce92346d2e7379468da": {"0":{"code":1},"1":{"code":1,"right":[-15,30.3,-2,35.2,6,32.4,24,27.1],"keep":[0,2]}},
	"184c44749a1ac68f4a8520dc8cfebec33e0475edae3c2e5b0eefba1e69aca13e": {"0":{"code":1,"roots":[[86,106,109,33],[133,139,140,22],[164,171,173,24],[198,229,232,46],[258,290,296,48]]},"1":{"code":1,"roots":[[504,528,504,43],[555,571,551,31],[624,636,621,28],[654,674,650,39],[726,744,723,35]]}},
	"1860bd1a71cf279784c15058461847551e5eb9636340152abb0924584845ce28": {"0":{"code":1},"1":{"code":1,"pad":[0.0,2.4],"left":[-30,-42,-22,-50,-14,-53,-14,-53],"right":[9,53,40,46,40,46,40,46]}},
	"19f7fbb64a6e5edcf907e4a0ab63c3a554e3116037d3e5666c22dff930faccb4": {"0":{"code":1,"left":[-32,-46.7,-11,-54.7,5,-54.4,57,-42.2],"keep":[0,1,2,3],"floor":{"13":59.8}},"1":{"code":1,"floor":{"11":68.1,"12":64.8,"13":58.1}}},
	"227a348a815876e4e9a85147a0f179a71e823f634c31f15af43690b0e4459bf1": {"0":{"code":1,"left":[15,-69,43,-56.8,64,-45.8,92,-22.6]},"1":{"code":1,"right":[-14,65,15,78,31,74,59,50],"keep":[0,1,2,4]}},
	"296088205db488aada0cfb3fc368e06d4edc0aa5c6e37aa954cd8afd649de111": {"0":{"code":1},"1":{"code":1,"floor":{"1":26.5,"2":33.5,"3":43.5,"12":45.1,"13":40.6,"14":35.9}}},
	"2e4d1fb577978ce89e9f7c16b7ee5294bb3ab645a5fb65a82303d7e49f4b158f": {"0":{"code":1},"1":{"code":1,"floor":{"1":26.5,"2":33.5,"3":43.5,"12":45.1,"13":40.6,"14":35.9}}},
	"2efeba435ce0435993634a5b589f626866e61be4ddfebe1922f99e67c1e1a7f3": {"0":{"code":1,"pad":[9.0,0.0],"left":[-10,-37,-2,-42,13,-47,16,-40],"floor":{"0":16.2}},"1":{"code":1}},
	"3df63f9b0a867da6f8aa4b98f07f50e691ea37772e70e96c36d6cd9a41d33663": {"0":{"code":1},"1":{"code":1,"floor":{"11":46.7,"12":42.7,"13":40.0}}},
	"46ee7dd41b4e3f5cc5234e2dd9b8ee707e75ac030dccd2fd4eacaeadd9916a7f": {"0":{"code":1},"1":{"code":1,"brow":[-54,-37.3,-39,-38.8,-13,-43.3,14,-47.4],"brow_width":1.95}},
	"4854c07eb05a94521b043943a0811b025539023b96d52070a3bcbef1e8a0904b": {"0":{"code":1},"1":{"code":1,"floor":{"12":56.4}}},
	"4a1662a7e6bd0d9349e57a37c16a9f6021917f4cd008178de6c218da555603d9": {"0":{"code":1,"left":[-30,-72,-13,-67,-6,-70,1,-81],"keep":[0,1,2]},"1":{"code":1,"right":[-9,95,18,88,53,67,87,44],"keep":[0,1,3,4]}},
	"4ebd5892a15adfb967c182f9785bbbc525ea084c34b49fd07635058e98dd436e": {"0":{"code":1,"roots":[[83,92,91,19],[119,134,131,23],[143,154,154,19],[163,168,169,16]]},"1":{"code":1,"roots":[[248,253,251,15],[267,273,273,15],[282,289,287,16],[306,312,309,14],[348,353,349,12]]}},
	"4ebf3439e24ece6b5c21e8247d87d1f700eefad96f0a73627f9c4eccbf82f0d7": {"0":{"code":1},"1":{"code":1},"2":{"code":1},"3":{"code":1}},
	"563f9ac955ef521c02909259c056f61f98a7911a3e7b95476f0dfac1e8dceefc": {"0":{"code":1},"1":{"code":1}},
	"5bd3e038078ba521fa4210ddd0f4bec2fec4d1c3aeda5625bed2eaf6d069abf0": {"0":{"code":1,"pad":[0.0,8.0],"left":[-16,-38,-1,-45,7,-40,24,-34],"keep":[1],"top":{"15":-12.5,"16":-11.0}},"1":{"code":1},"2":{"code":1,"pad":[0.0,5.5]},"3":{"code":1}},
	"605c61758e0e84b6bcd970ecbb9af19a26dc5d9127ea18280c5501fd339e1214": {"0":{"code":1,"roots":[[106,136,107,34],[170,179,169,17],[289,298,295,18],[316,327,314,23],[349,356,356,15]],"right":[126,352,151,354,185,348,264,331]}},
	"64296488e6cb3351517a36cc557368ab9f22f07884aa01ae18111da695222f30": {"0":{"code":1,"pad":[0.0,5.0],"left":[-17,-48,1,-51,24,-43,42,-37],"keep":[0,2,3],"floor":{"16":3.5}},"1":{"code":1},"2":{"code":1,"pad":[0.0,5.5],"floor":{"16":3.5}},"3":{"code":1}},
	"649d39d13fd59789032819ac85bb7483b47cf86bc40477934ba15a70b00ab858": {"0":{"code":1,"left":[-30,-72,-13,-67,-6,-70,1,-81],"keep":[0,1,2]},"1":{"code":1,"right":[-9,95,18,88,53,67,87,44],"keep":[0,1,3,4]},"2":{"code":1}},
	"727f44d62548a421d4a35c1886f6392c9f66bf0c89264d8838966a4b7725d11a": {"0":{"code":1,"right":[-31,45,-1,66,26,57,63,47],"keep":[1,2,3]},"1":{"code":1,"pad":[0.0,10.0],"right":[-29,48,-17,54,-8,54,0,44]},"2":{"code":1,"right":[-19,53,-5,64,9,65,54,43]}},
	"8790d0c1454a03a804c13e5837efbb1e1e479549c903dfef7e7d2ebbc987d53e": {"0":{"code":1},"1":{"code":1,"left":[-33,-33,-19,-41,-6,-50,6,-57],"keep":[1],"brow":[-57,-40.3,-43,-39.1,-28,-39.7,-6,-46.5],"brow_width":2.25}},
	"88cee42911352e35fe6eceae3b5951051b2c3dced02d99aa9b299e596f5cacdd": {"0":{"code":1,"pad":[14.0,0.0],"left":[-12,-72,-1,-80,19,-86,27,-81],"floor":{"0":26.1}},"1":{"code":1,"right":[3,82,18,72,30,63,61,50],"keep":[0,1,2]}},
	"8a3569ff5ce1261e92a8de70ae403b4f04bf7401bfa9055545d11501b04d297b": {"0":{"code":1},"1":{"code":1,"middle":{"3":22.8,"4":24.7}}},
	"96204907f21c126ee9bd02e82329348799bd3d2709a56bea5cb9d0d5d59b91ae": {"0":{"code":1,"left":[-19,-39,-8,-43,13,-47,44,-40],"keep":[0,1,2,4]},"1":{"code":1,"pad":[0.0,2.4],"left":[-28,-46,-18,-50,-12,-54,-12,-54],"right":[-12,43,4,54,15,54,43,37],"keep":[1,2,3,4]}},
	"969bdfc2374e7ee873243a7459d0c7de6286b1df786e153b38a7b5584d30c991": {"0":{"code":1,"left":[-40,-56.5,-17,-64.8,6,-65.6,67,-50.9],"keep":[0,1,2,3]},"1":{"code":1}},
	"98d520745cc08632758cf986c6da1905504df966196372d9f18315e1bf51cb26": {"0":{"code":1,"pad":[0.0,6.0],"left":[-9,-42,6,-41,25,-37,25,-37],"floor":{"15":12.5,"16":12.8}},"1":{"code":1}},
	"9c61ac8a5594bfe4859c49e0ab6d840d20d00278a13843bdf0a0cb97950a8911": {"0":{"code":1},"1":{"code":1,"floor":{"10":54.9,"11":50.2,"12":44.8,"13":40.9,"14":36.2}}},
	"9f7ec441e5f025a005c932b884c96743eac59060b440524a99976ef3a2b80b6c": {"0":{"code":1},"1":{"code":1,"right":[7,92,24,84,43,77,72,60],"keep":[0,1,2,3]}},
	"ac097ec9f7b30582e67ba6ffec9aeb300b0a8687f0d6e377378208071ee72b8d": {"0":{"code":1,"left":[-33,-74,-4,-76,10,-82,22,-89],"keep":[0,1,2,4]},"1":{"code":1,"right":[22,95,32,91,60,84,79,79],"floor":{"12":48.4}}},
	"adc3c0e5e206f281fc4f524baf6a942bdbf22dfc8e0257668526260e26d9cefd": {"0":{"code":1},"1":{"code":1,"floor":{"11":58.0,"12":52.8}}},
	"b6e8697dfba2f41c78e26c3b70091ee023d960cd3bf048b4d0769fc661a8687f": {"0":{"code":1,"left":[-16,-37,4,-41,17,-34,44,-27],"keep":[0,1,3]},"1":{"code":1}},
	"baf5502446111c95120688c5f524778a1b804ecd8f2e585e9288c52507d3bab1": {"0":{"code":1,"keep":[1,2,3],"top":{"6":-34.05,"7":-36.8,"8":-38.25,"9":-39.8,"10":-40.3,"11":-39.2,"12":-37.4,"13":-35.5,"14":-32.4}},"1":{"code":1,"right":[-22,30,-3,42,12,42,44,22],"keep":[1,2,3]}},
	"bc1300ae6fac8d9fda0349fc72013d1f46c6db733219ca273070b59cffaad610": {"0":{"code":1,"left":[-40,-52,-22,-61,0,-75,12,-82],"keep":[1,2,3,4]},"1":{"code":1}},
	"bf4276364927e1c803d37cb9e083577fdbd6b0dc2416647198128cf45781a52c": {"0":{"code":1,"left":[15,-69,41,-56.8,61,-46.3,88,-23.5]},"1":{"code":1,"right":[-14,65,15,78,31,74,59,50],"keep":[0,1,2,4]}},
	"c5df2b88d102dfb3ffed45fc47cf38ee04ded4e52ecd2b5addfb61863704f395": {"0":{"code":1},"1":{"code":1,"right":[-12,66,1,63,18,56,43,49],"keep":[0,1,3]}},
	"deee3b3be2dcf97889fcfba6f5204096f26b975fa717301c11e9e01ec6ceb526": {"0":{"code":1,"roots":[[53,75,72,34],[106,119,121,27],[138,144,145,23],[230,234,230,10],[288,299,282,22]]},"1":{"code":1,"roots":[[480,518,480,48],[539,574,532,46],[616,638,616,34],[642,664,648,34],[700,716,701,27]]}},
	"f3dc04ff1a3482806ca5c1c5d490a09a901d498d907451abbeb8a4a5fe96ff61": {"0":{"code":1,"left":[11,-43,28,-36,39,-28,51,-17]},"1":{"code":1,"right":[-19,25,3,39,16,39,42,23],"keep":[1,2,3]},"2":{"code":1,"left":[-20,-27,-7,-24,14,-20,35,-16],"brow":[-19,-39.2,-6,-33,5,-29.3,22,-27.5],"brow_width":1.55},"3":{"code":1}}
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
	var brows := _v4s(2*MAX_EYES)
	var margins := _v4s(MAX_EYES)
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
			var pad: Array = adjust.get("pad",[0.,0.])
			margins[k] = Vector4(pad[0],pad[1],0.,0.)
			var floor_y: Dictionary = adjust.get("floor",{})
			var top_y: Dictionary = adjust.get("top",{})
			var middle_y: Dictionary = adjust.get("middle",{})
			if adjust.has("roots"):
				fringe = []
				for root_line: Array in adjust.roots:
					fringe.append(root_line+[0.,0.,0.])
			var brow: Array = adjust.get("brow",[])
			if brow.size()==8:
				brows[2*k] = Vector4(brow[0],brow[1],brow[2],brow[3])
				brows[2*k+1] = Vector4(brow[4],brow[5],brow[6],brow[7])
			if adjust.has("keep"):
				var kept: Array = []
				for point in adjust.keep:
					kept.append(fringe[int(point)])
				fringe = kept
			finishes[k] = Vector4(adjust.get("code",0),1. if adjust.has("left") else 0.,1. if adjust.has("right") else 0.,adjust.get("brow_width",0.))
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
				curves[k*SAMPLES+j] = Vector4(top_y.get(str(j),v[0]),v[1],floor_y.get(str(j),v[2]),middle_y.get(str(j),v[3]))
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
	_mat.set_shader_parameter(&"cg_brow",brows)
	_mat.set_shader_parameter(&"cg_margins",margins)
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

