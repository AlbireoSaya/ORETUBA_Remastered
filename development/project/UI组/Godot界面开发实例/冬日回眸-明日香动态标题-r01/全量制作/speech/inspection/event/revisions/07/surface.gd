extends Node2D
## Skin a continuous rectangular sheet. One common lattice for the original
## and all of its variants. Hair and fingers share edges with the same face.
const Motion := preload("res://motion/cg/paper.gdshader")
# Generated from the admitted card digest and the existing actor/eye order.
# Each side is an ordered (local y, x) polyline. The original plate supplies
# the hair outside it, including at intermediate closures.
const FINISH := {
	"0c1dd7946307c8db39401c143ccf8a5fbd322051aad8815cd5e5abd2d479b653": {"0":{"code":1,"left":[-37,-81,-14,-80,9,-90,20,-96]},"1":{"code":1,"right":[18,106,33,101,63,96,96,84],"floor":{"11":72.8,"12":61.5,"15":34.0,"16":33.5}}},
	"13560c063cf5dbbf5300b1f685e3817e0786506dc1d746bcbbf1bcdf66ad63db": {"0":{"code":1},"1":{"code":3,"right":[-25,59,-7,54,12,47,65,35.3]},"2":{"code":1,"right":[1,88,17,80.5,47,80.5,47,80.5]}},
	"16566b6c598a05fb4747268a99c7c3076fb446faf7d923b6988f07b1f474c525": {"0":{"code":1,"left":[-24,-50,-5,-51,11,-60,45,-52]},"1":{"code":1,"right":[-24,38,8,55,18,54,42,38]},"2":{"code":1,"left":[0,-55,14,-44,55,-37,55,-37]},"3":{"code":1,"pad":[0.0,9.0],"right":[-13,68,11,78,25,67,60,61],"floor":{"15":28.9,"16":24.5}}},
	"167a71b540519d13e6bd2b91d62d5bf341cc26b29a768c9caa3ab6c4fb46bdc0": {"0":{"code":1},"1":{"code":1}},
	"184c44749a1ac68f4a8520dc8cfebec33e0475edae3c2e5b0eefba1e69aca13e": {"0":{"code":1,"roots":[[86,106,109,33],[133,139,140,22],[164,171,173,24],[198,229,232,46],[258,290,296,48]]},"1":{"code":1,"roots":[[504,528,504,43],[555,571,551,31],[624,636,621,28],[654,674,650,39],[726,744,723,35]]}},
	"2335786e65919617f642feb1eb34f33642678839f985b6b3d849e4c9861c5bbd": {"0":{"code":1,"pad":[1.65,0.0],"top":{"0":-12.1,"1":-12.9,"2":-13.5}},"1":{"code":1,"pad":[0.0,2.1],"top":{"14":-12.45,"15":-12.63,"16":-12.75}}},
	"2e959f574a1ffe813a8f4853dda73ffd1f2ae627486da582c8ac7ce2176379af": {"0":{"code":1}},
	"3c33f92048ec701acb1212afb933b07db6cea43ff69d7a8e6b22e3e8daa17121": {"0":{"code":1},"1":{"code":1}},
	"434c879cd48e0483dfcb6a471c2fda4ef858d23b2ab3b7ec18723e837900daf9": {"0":{"code":1,"left":[-9,-53.4,0,-50.3,23,-44.1,52,-37.2]},"1":{"code":1}},
	"4ebd5892a15adfb967c182f9785bbbc525ea084c34b49fd07635058e98dd436e": {"0":{"code":1,"roots":[[83,92,91,19],[119,134,131,23],[143,154,154,19],[163,168,169,16]]},"1":{"code":1,"roots":[[248,253,251,15],[267,273,273,15],[282,289,287,16],[306,312,309,14],[348,353,349,12]]}},
	"563f9ac955ef521c02909259c056f61f98a7911a3e7b95476f0dfac1e8dceefc": {"0":{"code":1},"1":{"code":1}},
	"5bd3e038078ba521fa4210ddd0f4bec2fec4d1c3aeda5625bed2eaf6d069abf0": {"0":{"code":1,"pad":[0.0,11.0],"left":[-16,-38,-1,-45,7,-40,24,-34],"keep":[1],"top":{"15":-19.2,"16":-19.1},"floor":{"16":16.7}},"1":{"code":1},"2":{"code":1,"pad":[5.2,5.5],"left":[-13,-37,-4,-41.5,3,-41.5,13,-36]},"3":{"code":1}},
	"605c61758e0e84b6bcd970ecbb9af19a26dc5d9127ea18280c5501fd339e1214": {"0":{"code":1,"roots":[[106,136,107,34],[170,179,169,17],[289,298,295,18],[316,327,314,23],[349,356,356,15]],"right":[126,352,151,354,185,348,264,331]}},
	"64296488e6cb3351517a36cc557368ab9f22f07884aa01ae18111da695222f30": {"0":{"code":1,"pad":[0.0,5.0],"left":[-17,-48,1,-51,24,-43,42,-37],"keep":[0,2,3],"floor":{"16":3.5}},"1":{"code":1},"2":{"code":1,"pad":[5.2,5.5],"left":[-13,-37,-4,-41.5,3,-41.5,13,-36],"top":{"0":-12.8},"floor":{"16":3.5}},"3":{"code":1}},
	"6ba6a01e375a76cfa6ed1da2133099ea91eb3518e74bee4e6dca2ff6ae9786ee": {"0":{"code":1,"left":[-23,-48,8,-63,20,-52,59,-42]},"1":{"code":1,"right":[-18,87,11,104,25,109,50,86]}},
	"6d85ee06cabe182d565d01446f9468eaec56769110fff64e675c66bd446e9184": {"0":{"code":5,"left":[-24,-63.7,24,-86.6,48,-70,104,-56.5],"keep":[0,1,3,4],"floor":{"2":44.0,"3":46.5,"4":48.0,"5":47.0}},"1":{"code":1}},
	"85d660fb137603f73e7ba2f0b399c86b9fc1e00271a6fbab1c35c0a5d86f23c1": {"0":{"code":1,"left":[-18,-50,5,-62,21,-68,63,-43]},"1":{"code":3,"right":[-20,49,-4,45,14,39,54,31.8]}},
	"8790d0c1454a03a804c13e5837efbb1e1e479549c903dfef7e7d2ebbc987d53e": {"0":{"code":1,"pad":[8.0,0.0],"left":[-14,-57,-3,-70,16,-69.5,35,-53],"floor":{"0":25.2}},"1":{"code":1,"left":[-33,-33,-19,-41,-6,-50,6,-57],"keep":[1],"brow":[-57,-40.3,-43,-39.1,-28,-39.7,-6,-46.5],"brow_width":2.25}},
	"892ba07ba958a18d93c7cdaae3a1354b77f3187e15d258901ee49d176bf3e82c": {"0":{"code":1,"left":[-13,-34,2,-41,10,-37,27,-29]},"1":{"code":1},"2":{"code":1,"left":[-16,-30,-4,-36,8,-31,24,-25]},"3":{"code":1,"keep":[0,1,2],"top":{"12":-26,"13":-23.8,"14":-20.1,"15":-14.9,"16":-8.4}}},
	"9da6452e4f9f1e882778fa651169743ceba488eea540fd0841c0c14cd5591fba": {"0":{"code":1,"floor":{"13":233.4,"14":224.4}},"1":{"code":1}},
	"b8a81bb7b3c1d8f0ada1f611adb405ee3678d2d6bbbf84f0c537e49105b55aab": {"0":{"code":1,"left":[5,-35,17,-32,17,-32,17,-32]},"1":{"code":4,"right":[-11,42,-2,46.5,7,46,19,43],"top":{"3":-8.45,"4":-9.05,"8":-11.9,"13":-9.9},"floor":{"13":14.4,"14":14.1}}},
	"b9aa67455dca22fc52cdd267937edf033125eabe44cb730f4751f7044a1ebfb9": {"0":{"code":1},"1":{"code":1}},
	"c72452a2712458e77cc380ebed3cfd158b12875ac5f67ec6749167169b9f195b": {"0":{"code":1},"1":{"code":1},"2":{"code":1},"3":{"code":1},"4":{"code":1},"5":{"code":1},"6":{"code":1},"7":{"code":1}},
	"deee3b3be2dcf97889fcfba6f5204096f26b975fa717301c11e9e01ec6ceb526": {"0":{"code":1,"roots":[[53,75,72,34],[106,119,121,27],[138,144,145,23],[230,234,230,10],[288,299,282,22]]},"1":{"code":1,"roots":[[480,518,480,48],[539,574,532,46],[616,638,616,34],[642,664,648,34],[700,716,701,27]]}},
	"eba4474ff4b85738c530c72cc3e07ca6a295451ab3c7fc7fcc1a87d2adbcff88": {"0":{"code":1,"roots":[[84,89,91,21],[109,120,125,28],[201,204,198,14],[213,229,217,27],[249,259,244,26]]},"1":{"code":1,"roots":[[414,424,404,28],[463,479,457,39],[487,495,475,33],[507,526,487,46],[542,549,524,41]],"right":[152,583,200,576,246,568,263,559]}},
	"f670023a386ae5b2a7cf3e935d2db514adb4c19ac9e8282350de01dbb87bae89": {"0":{"code":1,"floor":{"14":191,"15":181.6}},"1":{"code":1}}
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


const ApprovedMedia := preload("res://motion/asset_io.gd")
const LASH_PAIR := {"184c44749a1ac68f4a8520dc8cfebec33e0475edae3c2e5b0eefba1e69aca13e":{"eligible":true,"file":"res://motion/assets/09625060e46746159138ad63ebfa3ace170da3b48ebf6f5f6b1197d39c1d448c.blob","id":"cg:kob27a","sha256":"09625060e46746159138ad63ebfa3ace170da3b48ebf6f5f6b1197d39c1d448c"},"4ebd5892a15adfb967c182f9785bbbc525ea084c34b49fd07635058e98dd436e":{"eligible":true,"file":"res://motion/assets/8f002e4c197153dfa5a5ee16e8f1360800217630c5d8247859a3d9939f44f09a.blob","id":"cg:kob28a","sha256":"8f002e4c197153dfa5a5ee16e8f1360800217630c5d8247859a3d9939f44f09a"},"605c61758e0e84b6bcd970ecbb9af19a26dc5d9127ea18280c5501fd339e1214":{"eligible":true,"file":"res://motion/assets/613630c83f089ee4db483bbe84c159c1fe571698e166bd8973ade0322f659df6.blob","id":"cg:cg_miy05a","sha256":"613630c83f089ee4db483bbe84c159c1fe571698e166bd8973ade0322f659df6"},"deee3b3be2dcf97889fcfba6f5204096f26b975fa717301c11e9e01ec6ceb526":{"eligible":true,"file":"res://motion/assets/8e68fb0ab48e6fe9df6dfc0244aa168ab0fb7d4f7e3deeef6d41f47d85652ff3.blob","id":"cg:nar13c","sha256":"8e68fb0ab48e6fe9df6dfc0244aa168ab0fb7d4f7e3deeef6d41f47d85652ff3"},"eba4474ff4b85738c530c72cc3e07ca6a295451ab3c7fc7fcc1a87d2adbcff88":{"eligible":true,"file":"res://motion/assets/e9ffc7301b44adc495bc1d39fcea629f920c21f2fe450745ae7ce136c4c10be4.blob","id":"cg:nar25a","sha256":"e9ffc7301b44adc495bc1d39fcea629f920c21f2fe450745ae7ce136c4c10be4"}}

func _lash_reference(card:Dictionary) -> void:
	var ref:Dictionary=LASH_PAIR.get(card.get("sha256",""),{})
	var lens:Texture2D=null
	var start:=Time.get_ticks_usec()
	if not ref.is_empty():
		lens=ApprovedMedia.texture(ref)
		if lens!=null and lens.get_size()!=Vector2(card.size[0],card.size[1]):
			lens=null
	_mat.set_shader_parameter(&"cg_original_lid",lens)
	_mat.set_shader_parameter(&"cg_has_lid",lens!=null)
	_detail.closed_brush=ref.id if lens!=null else ""
	_detail.lid_us=Time.get_ticks_usec()-start if lens!=null else 0

func bind_art(card: Dictionary, art: Texture2D) -> void:
	_original.texture = art
	_original.visible = true
	_mesh.visible = false
	_mesh.texture = null
	_people = []
	_detail = {"reason":str(card.get("reason","")), "mode":"static", "people":0, "eyes":0,
		"group":str(card.get("group","")), "size":card.get("size",[])}
	_lash_reference(card)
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
			margins[k] = Vector4(pad[0],pad[1],e.get("side",0.),0.)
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

