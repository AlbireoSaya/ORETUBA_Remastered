extends RefCounted
## One instance per source drawing. The director alone supplies time, gaze,
## blink and speech, including the nine frames before a delayed pose cut.

const IO := preload("res://motion/asset_io.gd")
const Portrait := preload("res://motion/faces/portrait.gdshader")
const Companion := preload("res://motion/faces/companion.gd")
const Speech := preload("res://motion/faces/speech.gd")
const ASUKA := "res://motion/actors/asuka/face.gd"
const SHUT := "res://art/actor/face/asu02n_face.png"
const FRINGE := "res://art/actor/face/asu02a_fringe.png"
# Per-picture registration measured in portraits/asu02-registration.json.
# Only the eyelids are shared. Each drawing retains its own eyebrows and lips.
const LID_MAP := {
	"portrait:asu02b": Vector3(1.0,0,0), "portrait:asu02f": Vector3(1.0,0,0),
	"portrait:asu02m": Vector3(1.0,0,0),
	"portrait:asu02g": Vector3(1.1795353,730.0798,142.0702),
	"portrait:asu02i": Vector3(1.18,729.96,142.0),
	"portrait:asu02l": Vector3(1.18,729.86,141.8),
}
const ORIGINAL := {"portrait:asu02": 0, "portrait:asu02j": 1, "portrait:asu02c": 2}
const ALIGNED := ["portrait:asu02", "portrait:asu02a", "portrait:asu02b",
	"portrait:asu02f", "portrait:asu02j", "portrait:asu02c"]
const SAMPLES := 128

var _node: CanvasItem
var _paint: ShaderMaterial
var _original: Node2D
var _expression := -1
var _can_speak := false
var _eyes := 0
var _blink_eyes := 0
var _gaze_eyes := 0
var _closed := ""
var _fringe := ""
var _fringe_status := "original"
var _profile_lips := {}
var _speech := 0.0
var _opening := 0.0
var _blink := 0.0
var _gaze := Vector2.ZERO


func clear() -> void:
	if is_instance_valid(_original):
		_original.hide()
		_original.queue_free()
	if is_instance_valid(_node) and _node.material == _paint:
		_node.material = null
	_original = null
	_paint = null
	_node = null
	_expression = -1
	_eyes = 0
	_blink_eyes = 0
	_gaze_eyes = 0
	_closed = ""
	_fringe = ""
	_fringe_status = "original"
	_can_speak = false
	_profile_lips = {}
	_speech = 0.0
	_opening = 0.0
	_blink = 0.0
	_gaze = Vector2.ZERO


static func _four(values: Variant) -> Vector4:
	if not values is Array or values.size() != 4:
		return Vector4.ZERO
	for v in values:
		if not (v is float or v is int) or not is_finite(v):
			return Vector4.ZERO
	return Vector4(values[0],values[1],values[2],values[3])


static func _valid(box: Vector4, size: Vector2) -> bool:
	return box.x >= 0.0 and box.y >= 0.0 and box.z >= 4.0 and box.w >= 1.0 \
		and box.x+box.z <= size.x and box.y+box.w <= size.y


static func _point(values: Array, u: float) -> float:
	var off := (values.size()-1)*u
	var i := mini(floori(off),values.size()-2)
	return lerpf(values[i],values[i+1],off-i)


static func _profile(image: Image, row: int, eye: Dictionary, box: Vector4, tilt: float, strands: int) -> void:
	var upper: Array = eye.get("upper",[])
	var lower: Array = eye.get("lower",[])
	var traced := upper.size() >= 2 and upper.size() == lower.size()
	for i in SAMPLES:
		var u := float(i)/(SAMPLES-1)
		var x := 2.0*u-1.0
		var y := box.y+box.w*0.5+x*box.z*0.5*tan(tilt)
		var aperture := sqrt(maxf(0.0,1.0-x*x))
		var hi := _point(upper,u) if traced else y-box.w*(0.163+0.337*aperture)
		var lo := _point(lower,u) if traced else y+box.w*(0.12+0.38*aperture)
		# A shallow closed brush independent of glint, pupil or gaze motion.
		var shut := y+box.w*(0.311-0.269*x*x)
		shut = maxf(shut,hi+0.06*(lo-hi))
		var hair := float((strands >> roundi(32.0*u)) & 1)
		image.set_pixel(i,row,Color(hi,lo,shut,hair))


func _bind_eyes(facial: Dictionary, size: Vector2) -> void:
	var id := str(facial.get("id",""))
	if id in ["portrait:men01","portrait:men01a","portrait:men01b","portrait:men02","portrait:men02a","portrait:men02b"]:
		_paint.set_shader_parameter(&"motion_fold_self",true)
		_paint.set_shader_parameter(&"motion_fold_dense",id.ends_with("a"))
	if id in ["portrait:men01","portrait:men01a","portrait:men01b"]:
		_paint.set_shader_parameter(&"motion_inner_rim",226.5)
	var profiles := Image.create(SAMPLES,2,false,Image.FORMAT_RGBAF)
	_paint.set_shader_parameter(&"motion_size",size)
	_paint.set_shader_parameter(&"motion_eye0",Vector4.ZERO)
	_paint.set_shader_parameter(&"motion_eye1",Vector4.ZERO)
	for eye in facial.get("eyes",[]):
		if _eyes == 2:
			break
		if not eye is Dictionary or not eye.get("visible",false) or eye.get("closed",false):
			continue
		var rect := _four(eye.get("rect"))
		var iris := _four(eye.get("iris"))
		if not _valid(rect,size):
			continue
		var blink := bool(eye.get("blink",false))
		var gaze := bool(eye.get("gaze",false)) and iris.z > 1.0 and iris.w > 1.0
		if not blink and not gaze:
			continue
		var tilt := clampf(float(eye.get("tilt",0.0)),-0.68,0.68)
		_profile(profiles,_eyes,eye,rect,tilt,Companion.fringe(str(facial.get("id","")),_eyes))
		var flags := Vector4(float(blink),float(gaze),cos(tilt),sin(tilt))
		_paint.set_shader_parameter("motion_eye%d"%_eyes,rect)
		_paint.set_shader_parameter("motion_iris%d"%_eyes,iris)
		_paint.set_shader_parameter("motion_flags%d"%_eyes,flags)
		_eyes += 1
		_blink_eyes += int(blink)
		_gaze_eyes += int(gaze)
	if _eyes:
		_paint.set_shader_parameter(&"motion_lids",ImageTexture.create_from_image(profiles))


func bind_eyes(material: ShaderMaterial, facial: Dictionary, size: Vector2) -> bool:
	# For a caller whose own shader includes eyes.gdshaderinc.
	clear()
	_paint = material
	_bind_eyes(facial,size)
	apply_frame({})
	return _eyes > 0


func _bind_original(node: CanvasItem, facial: Dictionary, size: Vector2) -> bool:
	var id := str(facial.get("id",""))
	if size != Vector2(946,1082) or not ALIGNED.has(id) or not ResourceLoader.exists(ASUKA):
		return false
	var expr := int(facial.get("asuka_expression",ORIGINAL.get(id,-1)))
	if expr < 0 or expr > 2:
		return false
	# CUT-v1's eyes remain on their own expression layer. In the gallery
	# the moving mouth belongs only to the original drawing underneath.
	var script := load(ASUKA) as Script
	if not script:
		return false
	_original = script.new()
	_original.name = "CutExpression"
	node.add_child(_original)
	if not _original.call("setup",0):
		_original.free()
		_original = null
		return false
	(_original.get_node("Portrait") as CanvasItem).hide()
	_expression = expr
	_can_speak = true
	_eyes = 2
	_blink_eyes = 2
	_gaze_eyes = 2
	_closed = "portrait:asu02n"
	if expr == int(ORIGINAL.get(id,-1)):
		_paint = ShaderMaterial.new()
		_paint.shader = Portrait
		_paint.set_shader_parameter(&"motion_size",size)
		_profile_lips = Speech.bind(_paint,id,size)
		# Keep the upper expression on an asset failure too. The lower part
		# belongs to this portrait and must never fall back to CUT lips.
		var patch := _original.get_node("Expression") as Polygon2D
		var edges := patch.polygon
		for i in edges.size():
			edges[i].y = minf(edges[i].y,148.0)
		patch.polygon = edges
		_can_speak = not _profile_lips.is_empty()
		if _can_speak:
			node.material = _paint
		else:
			_paint = null
	apply_frame({})
	return true


# A sob does not acquire the smile of a cheerful closed-eye pose.
# The offsets are fractions of the original eye height in thousandths.
# They move the actor's own lash towards the lower corner of the wet eye.
const LOW_KOB_1 := [
	[0,0,0,80,180,250,265,245,218,155,0],
	[0,80,155,221,265,244,177,62,0,0,0],
]
const LOW_KOB_3 := [
	[0,0,0,41,186,380,435,407,295,154,0],
	[0,36,198,359,432,441,390,262,116,0,0],
]
const LOW_PON := [
	[0,0,0,32,110,185,206,128,18,0,0],
	[0,10,111,224,283,234,144,15,0,0,0],
]
const LOW_LID := {
	"portrait:kob01l": LOW_KOB_1, "portrait:kob02l": LOW_KOB_1,
	"portrait:kob06l": LOW_KOB_1, "portrait:kob03l": LOW_KOB_3,
	"portrait:kob05l": LOW_KOB_3, "portrait:kob08l": LOW_KOB_3,
	"portrait:extra_kob_020_v239": LOW_KOB_3, "portrait:pon01f": LOW_PON,
}
const BRANCH_TIPS := [
	"portrait:kob01d", "portrait:kob01h", "portrait:kob01l",
	"portrait:kob02d", "portrait:kob02h", "portrait:kob02l",
	"portrait:kob06d", "portrait:kob06h", "portrait:kob06l",
]
const JOINS := "res://motion/faces/joins.json"
static var _joins := {}
static var _joins_ready := false


func _bind_joins(key: String, facial: Dictionary, size: Vector2) -> void:
	if _closed.is_empty():
		return
	if not _joins_ready:
		_joins_ready = true
		if FileAccess.file_exists(JOINS):
			var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(JOINS))
			if data is Dictionary:
				_joins = data
	if not _joins.has(key):
		return
	var entry: Variant = _joins[key]
	if entry is Dictionary and entry.has("cover"):
		_fringe = Companion.bind_cover(_paint,facial,size,entry.cover)
		_fringe_status = "matched" if not _fringe.is_empty() else "held"
		_paint.set_shader_parameter(&"motion_keep_open",_fringe.is_empty())
	if entry is Dictionary and entry.has("tears"):
		var wet: Array = entry["tears"]
		if wet.size() == 2:
			_paint.set_shader_parameter(&"motion_tear0",_four(wet[0]))
			_paint.set_shader_parameter(&"motion_tear1",_four(wet[1]))
	var rows: Array = entry["guides"] if entry is Dictionary else entry
	if rows.size() != _eyes:
		return
	if key.begins_with("portrait:extra_kaz_016"):
		_paint.set_shader_parameter(&"motion_lock",Vector2(473.9,-0.395))
	if key.begins_with("portrait:extra_kaz_017_"):
		_paint.set_shader_parameter(&"motion_lock",Vector2(410.9,-0.395))
	if key=="portrait:extra_kaz_013_v60":
		_paint.set_shader_parameter(&"motion_lock",Vector2(479.3,-0.441))
	if key.begins_with("portrait:kaz04"):
		var offset := 130.0 if key.ends_with("f") else (0.0 if key.ends_with("h") else 74.0)
		_paint.set_shader_parameter(&"motion_lock",Vector2(offset+1.0,1.0 if key.ends_with("f") or key.ends_with("h") else 0.0))
	_paint.set_shader_parameter(&"motion_arch",1.0 if key=="portrait:ten01d" else (2.0 if key in ["portrait:sak01h","portrait:sak02h"] else 0.0))
	var tip := 0.0
	if key in ["portrait:hiy02c","portrait:hiy07c"] and _closed=="portrait:hiy02a":
		tip=1.0
	elif key in ["portrait:hiy03d","portrait:hiy04d"] and _closed=="portrait:hiy03a":
		tip=3.0
	elif key in ["portrait:kob04j","portrait:kob04b","portrait:kob04h"] and _closed=="portrait:kob04e":
		tip=4.0
	elif key in ["portrait:kob04g","portrait:kob04n"] and _closed=="portrait:kob04e":
		tip=5.0
	# Matched points on the same cheek in the two paintings. Only the
	# distance below the registered lash is remapped. Never stamp a colour.
	var mark := Vector4.ZERO
	if _closed == "portrait:hiy02a" and key in ["portrait:hiy02c","portrait:hiy07c"]:
		mark = Vector4(447.0,305.5,444.7,319.4)
	elif _closed == "portrait:hiy_c02x" and key in ["portrait:hiy_c07x","portrait:hiy_c13x","portrait:hiy_c22x"]:
		mark = Vector4(1454.1,392.0,1453.5,437.3)
	elif _closed == "portrait:hiy_c02l" and key in ["portrait:hiy_c07l","portrait:hiy_c13l","portrait:hiy_c22l"]:
		mark = Vector4(1329.5,396.3,1329.5,425.2)
	elif _closed == "portrait:hiy_c02s" and key in ["portrait:hiy_c07s","portrait:hiy_c13s","portrait:hiy_c22s"]:
		mark = Vector4(1315.6,394.7,1315.6,414.7)
	elif _closed == "portrait:asu_c15x" and key == "portrait:asu_c08x":
		mark = Vector4(1474.1,500.5,1471.5,526.7)
	elif key in ["portrait:har01g","portrait:har02g"]:
		mark = Vector4(537.0,274.2,535.9,282.5) if key.ends_with("01g") else Vector4(536.6,282.2,536.0,290.0)
	elif key == "portrait:eri01f":
		mark = Vector4(597.9,318.9,595.7,327.3)
	elif key in ["portrait:nar01f","portrait:nar02f"]:
		mark = Vector4(473.9,340.3,471.3,349.9)
	elif key == "portrait:extra_miy_002":
		mark = Vector4(462.8,406.9,458.5,421.7)
	elif (_closed=="portrait:miy04e" or _closed=="portrait:miy05e") and not (key.ends_with("c") or key.ends_with("j")):
		mark = Vector4(520.1,264.3,523.8,270.2) if _closed=="portrait:miy04e" else Vector4(570.5,476.1,566.0,486.3)
	_paint.set_shader_parameter(&"motion_cheek",mark)
	var blush := key.begins_with("portrait:extra_hiy_024_") or key.begins_with("portrait:hiy_c16") or key.begins_with("portrait:hiy_c20") or key.begins_with("portrait:hiy_c22") or key.begins_with("portrait:hiy_c25") or key.begins_with("portrait:hiy_c10") or key.begins_with("portrait:hiy_c11") or key in ["portrait:hiy03c","portrait:hiy04c","portrait:asu01b","portrait:extra_asu_026_v307","portrait:extra_asu_032_v310","portrait:extra_asu_042_v348","portrait:extra_asu_046_v366","portrait:extra_asu_040_v351","portrait:extra_asu_044_v369","portrait:asu_b16l","portrait:asu_b18l","portrait:asu_b19l","portrait:asu_b22l","portrait:asu_b26l"]
	var cheek := 1.0 if blush else 0.0
	if key in ["portrait:extra_asu_051","portrait:extra_asu_039_v346","portrait:extra_asu_043_v364","portrait:extra_asu_044_v369","portrait:extra_asu_032_v310","portrait:extra_hiy_024_v1204","portrait:extra_asu_026_v307"]:
		cheek = 2.0
	if key in ["portrait:asu_b01x","portrait:asu_g01x","portrait:asu_b16x"]:
		cheek = 3.0
	if key in ["portrait:asu03d","portrait:asu04d","portrait:asu03l","portrait:asu_c05x","portrait:asu_c05l","portrait:asu_d05x","portrait:asu_d05l"]:
		cheek = 3.0
	_paint.set_shader_parameter(&"motion_limit",Vector2(tip,cheek))
	var socket := 0.0
	if key == "portrait:kaz06i":
		socket = 1.0
	elif key in ["portrait:extra_mis_030_v1369","portrait:mis03i","portrait:mis04i","portrait:mis03c","portrait:mis04c","portrait:mis03d","portrait:mis04d","portrait:mis03j","portrait:mis04j"]:
		socket = 2.0
	elif key in ["portrait:asu03g", "portrait:asu04g"]:
		socket = 3.0
	elif key in ["portrait:min01","portrait:min01e","portrait:min01i","portrait:min01n"]:
		socket = 4.0
	elif key in ["portrait:har01g","portrait:har02g"]:
		_paint.set_shader_parameter(&"motion_mole",Vector2(544.5,272.5 if key.ends_with("01g") else 280.5))
	elif key in ["portrait:sak01","portrait:sak02","portrait:sak01g","portrait:sak02g"]:
		socket = 5.0
	elif key in ["portrait:eri02h","portrait:eri03h","portrait:extra_pre_eri02h","portrait:extra_pre_eri03h"]:
		socket = 6.0
	elif key.begins_with("portrait:kaz04"):
		socket = 7.0
		if key.ends_with("d"):
			socket = 8.0
		elif key.ends_with("i"):
			socket = 9.0
		elif key.ends_with("f"):
			socket = 10.0
		elif key.ends_with("h"):
			socket = 11.0
	_paint.set_shader_parameter(&"motion_socket",socket)
	var temple := Vector3.ZERO
	if key.begins_with("portrait:asu_b") or key.begins_with("portrait:asu_g") or key.begins_with("portrait:asu_a"):
		if key.ends_with("x"):
			temple = Vector3(971.6,449.0,0.429)
		elif key.ends_with("l"):
			temple = Vector3(1087.5,432.0,0.429)
		elif key.ends_with("s"):
			temple = Vector3(1146.5,434.0,0.429)
	elif (key.begins_with("portrait:asu_c") or key.begins_with("portrait:asu_d")) and key.ends_with("x"):
		temple = Vector3(996.8,453.0,0.36)
	elif key.begins_with("portrait:hiy_c"):
		if key.ends_with("x"):
			temple = Vector3(971.3,425.0,0.528)
		elif key.ends_with("l"):
			temple = Vector3(1019.2,414.0,0.528)
		elif key.ends_with("s"):
			temple = Vector3(1101.5,408.0,0.528)
	elif key.begins_with("portrait:hiy03") or key.begins_with("portrait:hiy04"):
		temple = Vector3(310.5,257.0,0.535)
	elif key.begins_with("portrait:miy03"):
		temple = Vector3(465.0,269.0,-0.441)
	elif key in ["portrait:extra_asu_032_v300","portrait:extra_asu_032_v310"]:
		temple = Vector3(860.7,327.0,0.423)
	elif key == "portrait:extra_asu_032_v306":
		temple = Vector3(574.5,219.0,0.423)
	elif socket == 2.0:
		if key.begins_with("portrait:mis03"):
			temple = Vector3(153.2,319.0,0.51)
		elif key.begins_with("portrait:mis04"):
			temple = Vector3(137.2,319.0,0.51)
		else:
			temple = Vector3(140.2,290.0,0.51)
	_paint.set_shader_parameter(&"motion_temple",temple)
	var feature := 1.0 if key=="portrait:lr201" else (2.0 if key=="portrait:lr201b" else (3.0 if key=="portrait:miy03c" else 0.0))
	var wet_tip := 1.0 if key == "portrait:kob04l" else (2.0 if key == "portrait:pon01f" else 0.0)
	_paint.set_shader_parameter(&"motion_detail", Vector2(feature,wet_tip))
	var guides := Image.create(49,4,false,Image.FORMAT_RGBAF)
	var correction: Array = LOW_LID.get(key,[])
	for i in rows.size():
		var tracks: Array = rows[i]
		if tracks.size() < 5 or tracks.size() > 7:
			return
		for line in tracks:
			if not line is Array or line.size() != 49:
				return
		for x in 49:
			var u := clampf(float(x)*1.24/48.0-0.12,0.0,1.0)
			var down := _point(correction[i],u)*0.001 if correction else 0.0
			var serious := key.begins_with("portrait:hiy_c07") or key.begins_with("portrait:hiy_c22")
			var startled := _closed.ends_with("a") and key in ["portrait:aki01g","portrait:aki02g","portrait:aki03g","portrait:aki04g","portrait:har01g","portrait:har02g"]
			if serious or startled:
				var a := clampf((u-0.5)*1.72,-1.0,1.0)
				down = (0.119 if serious else 0.212)*(1.0-a*a)
			var thickness := float(tracks[5][x])*0.001 if tracks.size()>5 else 0.105
			var axis := float(tracks[6][x])*0.001 if tracks.size()>6 else (float(x-24)*1.24/24.0)
			guides.set_pixel(x,i+2,Color(down,tracks[4][x]*0.001,thickness,axis))
			guides.set_pixel(x,i,Color(tracks[0][x]*0.001,tracks[1][x]*0.001,
				tracks[2][x]*0.001,tracks[3][x]*0.001))
	_paint.set_shader_parameter(&"motion_joins",ImageTexture.create_from_image(guides))
	_paint.set_shader_parameter(&"motion_painted",true)


func _hold_eyes() -> void:
	# Keep the painted eyes when a registered lid or hair strip is unavailable.
	# The independent lip pass may still have its own valid source.
	_eyes = 0
	_blink_eyes = 0
	_gaze_eyes = 0
	_closed = ""
	_fringe = ""
	_fringe_status = "held"
	_paint.set_shader_parameter(&"motion_eye0",Vector4.ZERO)
	_paint.set_shader_parameter(&"motion_eye1",Vector4.ZERO)
	_paint.set_shader_parameter(&"motion_keep_open",true)
	_paint.set_shader_parameter(&"motion_painted",false)


func _bind_story_eyes(facial: Dictionary, texture_size: Vector2) -> void:
	var story_id := str(facial.get("id",""))
	var reg: Vector3 = LID_MAP.get(facial.get("id",""),Vector3.ZERO)
	var native := Vector2(946,1082) if reg.x == 1.0 else Vector2(2560,1440)
	var use_asuka := reg.x > 0.0 and _blink_eyes == 2 and texture_size == native
	var shut: Texture2D = IO.small(SHUT) if use_asuka else null
	var fringe: Texture2D = IO.small(FRINGE) if use_asuka else null
	if ORIGINAL.has(story_id) and texture_size == Vector2(946,1082):
		_hold_eyes()
		return
	if reg.x > 0.0 and _blink_eyes == 2 and (not shut or not fringe):
		_hold_eyes()
		return
	if shut and fringe:
		_paint.set_shader_parameter(&"motion_asuka",reg)
		var trim := {"portrait:asu02f": 1.0, "portrait:asu02m": 0.39, "portrait:asu02l": 1.0, "portrait:asu02i": -1.0, "portrait:asu02g": -0.50}
		_paint.set_shader_parameter(&"motion_frown",float(trim.get(facial.get("id",""),0.0)))
		_paint.set_shader_parameter(&"motion_shut",shut)
		_paint.set_shader_parameter(&"motion_fringe",fringe)
		_closed = "portrait:asu02n"
	elif _blink_eyes > 0:
		_closed = Companion.bind_material(_paint,facial,texture_size)
		if _closed.is_empty() and Companion.requires_lid(story_id):
			_hold_eyes()
			return
		if _closed in ["portrait:hiy05k","portrait:hiy06k"]:
			_paint.set_shader_parameter(&"motion_k_frame",true)
		# Keep the rims registered. The low frown is part of the current drawing.
		var key := str(facial.get("id",""))
		if key in ["portrait:hiy05g","portrait:hiy06g","portrait:hiy_e08s"]:
			_paint.set_shader_parameter(&"motion_spectacles",1.0)
		elif key in ["portrait:hiy05f","portrait:hiy06f","portrait:extra_hiy_021_v642","portrait:extra_hiy_023_v69","portrait:extra_hiy_023_v271"]:
			_paint.set_shader_parameter(&"motion_spectacles",2.0)
		elif key == "portrait:hiy06l":
			_paint.set_shader_parameter(&"motion_spectacles",3.0)
	if reg.x > 0.0 and not _closed.is_empty():
		_paint.set_shader_parameter(&"motion_painted",true)
	else:
		_bind_joins(str(facial.get("id","")),facial,texture_size)
		if not _closed.is_empty() and (_fringe_status == "held" or _joins.is_empty()):
			_hold_eyes()


func bind(node: CanvasItem, facial: Dictionary, texture_size: Vector2) -> bool:
	clear()
	if facial.is_empty() or not is_instance_valid(node) or texture_size.x <= 0 or texture_size.y <= 0:
		return false
	_node = node
	if _bind_original(node,facial,texture_size):
		return true
	_paint = ShaderMaterial.new()
	_paint.shader = Portrait
	_bind_eyes(facial,texture_size)
	_bind_story_eyes(facial,texture_size)
	var lips: Dictionary = facial.get("mouth",{})
	var box := _four(lips.get("rect"))
	if _valid(box,texture_size) and lips.get("visible",false) and lips.get("speak",false):
		_profile_lips = Speech.bind(_paint,str(facial.get("id","")),texture_size)
		_can_speak = not _profile_lips.is_empty()
	if not _eyes and not _can_speak:
		_paint = null
		return false
	node.material = _paint
	apply_frame({})
	return true


func apply_frame(p: Dictionary) -> void:
	_blink = clampf(float(p.get("blink",0.0)),0.0,1.0) if _blink_eyes else 0.0
	_gaze = p.get("gaze",Vector2.ZERO) if _gaze_eyes else Vector2.ZERO
	_gaze = _gaze.clamp(-Vector2.ONE,Vector2.ONE)
	_opening = clampf(float(p.get("mouth",0.0)),0.0,1.0) if _can_speak else 0.0
	_speech = clampf(float(p.get("speech",0.0)),0.0,1.0) if _can_speak else 0.0
	var smile := clampf(float(p.get("smile",0.0)),0.0,1.0)
	if is_instance_valid(_original):
		_original.call("apply_frame",{"expression":_expression,"blink":_blink,
			"gaze":_gaze,"mouth":0.0 if _paint else _opening,"smile":smile})
	if _paint:
		if not is_instance_valid(_original):
			_paint.set_shader_parameter(&"motion_blink",_blink)
			_paint.set_shader_parameter(&"motion_gaze",_gaze)
		if _can_speak:
			_paint.set_shader_parameter(&"motion_opening",_opening)
			_paint.set_shader_parameter(&"speech_weight",_speech)


func snapshot() -> Dictionary:
	return {"eyes":_eyes,"can_speak":_can_speak,"expression":_expression,"blink":_blink,
		"speech":_speech,"speech_kind":_profile_lips.get("kind",""),
		"speech_source":_profile_lips.get("source",""),"speech_gap":_profile_lips.get("gap",0.0),
		"mouth":_opening,"gaze":_gaze,"cut":is_instance_valid(_original),
		"blink_eyes":_blink_eyes,"gaze_eyes":_gaze_eyes,"closed_source":_closed,
		"fringe_source":_fringe,"fringe_status":_fringe_status}
