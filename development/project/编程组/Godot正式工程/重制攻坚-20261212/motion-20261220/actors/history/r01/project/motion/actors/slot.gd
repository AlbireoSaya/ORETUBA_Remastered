extends Node2D
## One independently clocked actor. The host owns playback, pause and stepping.

const Motion := preload("res://motion/actors/pulse.gd")
const Sheet := preload("res://motion/actors/sheet.gd")
const Mapped := preload("res://motion/actors/mapped.gd")
const Body := preload("res://motion/actors/body.gd")
const Drawing := preload("res://motion/actors/drawing.gd")
const Display := preload("res://motion/actors/display.gdshader")
const BACK := ["portrait:asu02", "portrait:asu02e", "portrait:asu02m", "portrait:asu02i", "portrait:extra_asu_035_v334"]
const CHIN := ["portrait:asu02j", "portrait:asu02c", "portrait:asu02k", "portrait:asu02g", "portrait:extra_asu_006_v499", "portrait:extra_asu_037_v319", "portrait:extra_asu_037_v332", "portrait:extra_asu_037"]
# Close-ups whose visible upper arm disagrees with the original catalog label.
# Keys remain the issued IDs. The gallery may use the action label independently.
const ARM_POSE := {
	"portrait:hiy_c14x": ["hiy03b", "前臂横放", "bcd2f2764fbcdd62290177088f1a3be20ceb22b04954f70a6b686078f3af0d83"],
	"portrait:hiy_c15x": ["hiy03", "手靠髋部", "db7e62245e90c0bcded040d7cf16022fef5b8e692cff48f2e0fa63a08873a694"],
	"portrait:hiy_e14x": ["hiy05b", "前臂横放", "df1c4a4651ab1df0835ea213a7873c8ab2c1580879a0d88802b357c5b40f8fed"],
}
# These source drawings have different shoulders, elbow positions and skin tones.
const KUR_PRELUDE := [
	"portrait:extra_pre_kur01", "portrait:extra_pre_kur01a", "portrait:extra_pre_kur01b",
	"portrait:extra_pre_kur01c", "portrait:extra_pre_kur01d", "portrait:extra_pre_kur01e",
	"portrait:extra_pre_kur01f", "portrait:extra_pre_kur01g", "portrait:extra_pre_kur01h",
	"portrait:extra_pre_kur01i", "portrait:extra_pre_kur02", "portrait:extra_pre_kur02c",
	"portrait:extra_pre_kur02d", "portrait:extra_pre_kur02h", "portrait:extra_pre_kur02i",
]
# Exact peers of the three relabelled close-ups. Other revisions keep the pose delay.
const ARM_EXPRESSIONS := {
	"portrait:hiy_c03x": ["portrait:hiy_c14x", "ad0e846bc94f7122baf9d67b4143c6432b04abcd6e74154ae7f30715b57a86f0"],
	"portrait:hiy_c12x": ["portrait:hiy_c14x", "b75a05dbc876786d05244fdbc18bf167bd0de740ffdb0e3b311f14d48c35c9e0"],
	"portrait:hiy_c01x": ["portrait:hiy_c15x", "908c7b019bd9f27638a7e53d96c4c9351945ab84e8cfca09ee32bfc434388354"],
	"portrait:hiy_c16x": ["portrait:hiy_c15x", "a7e620ba980772a11323dac8740faed0d6fded260d5c92135782becaa663ece6"],
	"portrait:hiy_e10x": ["portrait:hiy_e14x", "d6b9dafbc9d6a5ef62fc9f954a6a2e51d3b391764ee955896eb1fbb11a560c44"],
}
const WAIT := 0.150
const CHANGE := 0.230
const EPS := 1.0e-9

var anchor := Vector2(720, 1081)
var phase := 0.0
var _motion := Motion.new()
var _paint := ShaderMaterial.new()
var _shown: Drawing
var _prior: Drawing
var _next: Drawing
var _uniform: Sheet
var _rig: Variant
var _prepared: Variant
var _raised := false
var _wait := 0.0
var _age := CHANGE
var _last: Dictionary = {}
var _failure := ""
# Local expression details that extend past the registered eye and mouth boxes.
# Coordinates refer to the standard 1440 by 1080 view before the breathing offset.
const DETAIL_BOUNDS := {
	"portrait:ai_01h": [Rect2(581, 386, 56, 64)],
	"portrait:ai_02h": [Rect2(581, 386, 56, 64)],
	"portrait:ai_03h": [Rect2(563, 350, 68, 74), Rect2(823, 318, 73, 79)],
	"portrait:ai_04h": [Rect2(563, 350, 68, 74), Rect2(823, 318, 73, 79)],
	"portrait:ai_05h": [Rect2(563, 350, 68, 74), Rect2(823, 318, 73, 79)],
	"portrait:ai_06h": [Rect2(563, 350, 68, 74), Rect2(823, 318, 73, 79)],
	"portrait:aki01h": [Rect2(497, 416, 78, 83)],
	"portrait:aki02h": [Rect2(497, 416, 78, 83)],
	"portrait:aki03h": [Rect2(836, 439, 78, 77)],
	"portrait:aki04h": [Rect2(836, 439, 78, 77)],
	"portrait:asu01c": [Rect2(540, 365, 76, 79)],
	"portrait:asu01f": [Rect2(514, 363, 132, 113)],
	"portrait:asu02c": [Rect2(542, 344, 70, 86)],
	"portrait:asu02f": [Rect2(511, 347, 143, 119)],
	"portrait:asu07c": [Rect2(542, 344, 70, 86)],
	"portrait:asu07f": [Rect2(511, 347, 143, 119)],
	"portrait:asu08c": [Rect2(542, 344, 70, 86)],
	"portrait:asu08f": [Rect2(511, 347, 143, 119)],
	"portrait:asu_b19l": [Rect2(485, 436, 96, 98)],
	"portrait:asu_b19x": [Rect2(334, 461, 151, 154)],
	"portrait:asu_b22l": [Rect2(446, 417, 199, 157)],
	"portrait:asu_b22x": [Rect2(268, 432, 313, 259)],
	"portrait:chi01": [Rect2(571, 293, 244, 160)],
	"portrait:chi01a": [Rect2(571, 293, 244, 160)],
	"portrait:chi01b": [Rect2(571, 293, 244, 160)],
	"portrait:chi01c": [Rect2(571, 293, 244, 160)],
	"portrait:chi01d": [Rect2(571, 293, 244, 160), Rect2(731, 174, 119, 107)],
	"portrait:chi01e": [Rect2(571, 293, 244, 160), Rect2(731, 174, 119, 107)],
	"portrait:chi01f": [Rect2(571, 293, 244, 160), Rect2(731, 174, 119, 107)],
	"portrait:chi01g": [Rect2(571, 293, 244, 160), Rect2(731, 174, 119, 107)],
	"portrait:chi01h": [Rect2(571, 293, 244, 160), Rect2(731, 174, 119, 107)],
	"portrait:cit01f": [Rect2(455, 432, 207, 142)],
	"portrait:eri02c": [Rect2(566, 389, 64, 76)],
	"portrait:eri03c": [Rect2(566, 389, 64, 76)],
	"portrait:extra_asu_031": [Rect2(514, 363, 132, 113)],
	"portrait:extra_asu_032_v306": [Rect2(540, 365, 76, 79)],
	"portrait:extra_asu_053_v389": [Rect2(511, 347, 143, 119)],
	"portrait:extra_asu_054_v386": [Rect2(542, 344, 70, 86)],
	"portrait:extra_hiy_004_v99": [Rect2(616, 407, 60, 57)],
	"portrait:extra_hiy_024_v64": [Rect2(457, 308, 101, 120), Rect2(811, 201, 103, 116)],
	"portrait:extra_mis_001": [Rect2(478, 309, 95, 105)],
	"portrait:extra_mis_024": [Rect2(408, 230, 103, 111), Rect2(899, 130, 110, 111)],
	"portrait:extra_mis_026_v274": [Rect2(478, 309, 95, 105)],
	"portrait:extra_mis_031_v1377": [Rect2(584, 364, 69, 92)],
	"portrait:extra_miy_001_v112": [Rect2(607, 230, 126, 133), Rect2(727, 158, 96, 93)],
	"portrait:extra_miy_011_v81": [Rect2(607, 230, 126, 133), Rect2(727, 158, 96, 93)],
	"portrait:extra_pre_eri02c": [Rect2(566, 389, 64, 76)],
	"portrait:extra_pre_nar01c": [Rect2(509, 418, 88, 131), Rect2(850, 317, 87, 131)],
	"portrait:extra_pre_nar01h": [Rect2(568, 433, 75, 77), Rect2(806, 415, 64, 74)],
	"portrait:har01c": [Rect2(564, 346, 66, 68), Rect2(810, 343, 60, 71)],
	"portrait:har02c": [Rect2(564, 346, 66, 68), Rect2(810, 343, 60, 71)],
	"portrait:hiy01h": [Rect2(512, 357, 100, 104), Rect2(849, 333, 79, 89)],
	"portrait:hiy02h": [Rect2(616, 407, 60, 57)],
	"portrait:hiy03h": [Rect2(457, 308, 101, 120), Rect2(811, 201, 103, 116)],
	"portrait:hiy04h": [Rect2(457, 308, 101, 120), Rect2(811, 201, 103, 116)],
	"portrait:hiy05h": [Rect2(457, 308, 101, 120), Rect2(811, 201, 103, 116)],
	"portrait:hiy06h": [Rect2(457, 308, 101, 120), Rect2(811, 201, 103, 116)],
	"portrait:hiy07h": [Rect2(616, 407, 60, 57)],
	"portrait:hiy_e24l": [Rect2(357, 325, 142, 154), Rect2(849, 177, 138, 147)],
	"portrait:hiy_e24s": [Rect2(457, 308, 101, 120), Rect2(811, 201, 103, 116)],
	"portrait:hiy_e24x": [Rect2(161, 351, 214, 233), Rect2(919, 122, 216, 226)],
	"portrait:kab01g": [Rect2(674, 320, 72, 80)],
	"portrait:kab02g": [Rect2(674, 320, 72, 80)],
	"portrait:kin01h": [Rect2(570, 334, 65, 69)],
	"portrait:kin02h": [Rect2(802, 350, 84, 75)],
	"portrait:kin03h": [Rect2(802, 350, 84, 75)],
	"portrait:kob03m": [Rect2(525, 411, 75, 75)],
	"portrait:kob04h": [Rect2(591, 430, 58, 73)],
	"portrait:kob04m": [Rect2(498, 396, 94, 90)],
	"portrait:kob05m": [Rect2(525, 411, 75, 75)],
	"portrait:kob08m": [Rect2(527, 414, 74, 76)],
	"portrait:lr201c": [Rect2(518, 279, 136, 118), Rect2(803, 276, 102, 121), Rect2(579, 96, 73, 82), Rect2(729, 62, 104, 93)],
	"portrait:lr201h": [Rect2(542, 282, 97, 120), Rect2(798, 283, 115, 111), Rect2(565, 103, 91, 81), Rect2(709, 61, 118, 105)],
	"portrait:min01c": [Rect2(501, 421, 150, 106), Rect2(762, 432, 119, 101)],
	"portrait:min01d": [Rect2(489, 406, 130, 135), Rect2(777, 384, 138, 128)],
	"portrait:min01h": [Rect2(735, 137, 110, 180)],
	"portrait:min01j": [Rect2(731, 89, 103, 224)],
	"portrait:min01l": [Rect2(489, 406, 130, 135), Rect2(777, 384, 138, 128)],
	"portrait:mis01b_altota": [Rect2(408, 230, 103, 111), Rect2(899, 130, 110, 111)],
	"portrait:mis01c": [Rect2(408, 230, 103, 111), Rect2(899, 130, 110, 111)],
	"portrait:mis01m": [Rect2(478, 309, 95, 105)],
	"portrait:mis02b": [Rect2(408, 230, 103, 111), Rect2(899, 130, 110, 111)],
	"portrait:mis02m": [Rect2(478, 309, 95, 105)],
	"portrait:mis03m": [Rect2(584, 364, 69, 92)],
	"portrait:mis04m": [Rect2(584, 364, 69, 92)],
	"portrait:miy01l": [Rect2(607, 230, 126, 133), Rect2(727, 158, 96, 93)],
	"portrait:miy02m": [Rect2(607, 230, 126, 133), Rect2(727, 158, 96, 93)],
	"portrait:miy03l": [Rect2(769, 157, 90, 97)],
	"portrait:miy04l": [Rect2(731, 142, 103, 98), Rect2(607, 233, 133, 106)],
	"portrait:miy05l": [Rect2(735, 281, 90, 97)],
	"portrait:miy07l": [Rect2(607, 230, 126, 133), Rect2(727, 158, 96, 93)],
	"portrait:nar01c": [Rect2(509, 418, 88, 131), Rect2(850, 317, 87, 131)],
	"portrait:nar01h": [Rect2(568, 433, 75, 77), Rect2(806, 415, 64, 74)],
	"portrait:nar02c": [Rect2(509, 418, 88, 131), Rect2(850, 317, 87, 131)],
	"portrait:nar02h": [Rect2(568, 433, 75, 77), Rect2(806, 415, 64, 74)],
	"portrait:nar03c": [Rect2(571, 449, 96, 105), Rect2(785, 334, 121, 182)],
	"portrait:nar03h": [Rect2(518, 401, 93, 92), Rect2(838, 333, 77, 81)],
	"portrait:nar04c": [Rect2(571, 449, 96, 105), Rect2(785, 334, 121, 182)],
	"portrait:nar04h": [Rect2(518, 401, 93, 92), Rect2(838, 333, 77, 81)],
	"portrait:nar05c": [Rect2(509, 418, 88, 131), Rect2(850, 317, 87, 131)],
	"portrait:nar05h": [Rect2(568, 433, 75, 77), Rect2(806, 415, 64, 74)],
	"portrait:nar06c": [Rect2(509, 418, 88, 131), Rect2(850, 317, 87, 131)],
	"portrait:nar06h": [Rect2(568, 433, 75, 77), Rect2(806, 415, 64, 74)],
	"portrait:pon01c": [Rect2(481, 407, 108, 112), Rect2(872, 405, 108, 131)],
	"portrait:pon01k": [Rect2(484, 391, 115, 134)],
	"portrait:y0301c": [Rect2(576, 191, 89, 92)],
	"portrait:yuu01k": [Rect2(721, 184, 87, 110)],
	"portrait:yuu02k": [Rect2(721, 184, 87, 110)],
	"portrait:yuu03k": [Rect2(721, 184, 87, 110)],
}
const DETAIL_KEYS := [&"detail_box", &"detail_box_b", &"detail_box_c", &"detail_box_d"]
var _prior_at_half := false
# Opaque inline asset IDs are cross-checked against the issued table.
const Identity := preload("res://motion/identity.gd")
const Art := preload("res://motion/asset_io.gd")
const AFFECTED := {
	"portrait:men02":"5286fd2313064624fdb9a4b92b00afd121e4b09dd88fb329e66fb4380c4ad7f1",
	"portrait:men02a":"17b9d178b1b375cab2d70165cb20e00fe9ef9087c118a29e7a712b2da0657e13",
	"portrait:men02b":"0e2db8e01c9e78671070733ddcb03540a070022120a08f461c6eaaebe017375e",
	"portrait:lr201d":"3b4ae7a120e4e0f4a092624e067304b7d56dc39e18c89f46611c769b268ee0cf",
	"portrait:lr201f":"d4f0722d333ef6bd5e8cef394eef472ebc240a471b2d3f7e9651087a41061ba9",
	"portrait:lr201g":"6cf1096b2d4c59dd17075490d13093d0faab74d41570c24777603626a7b777e1",
	"portrait:lr201h":"6b49065eab4f2048987e5d00f8954a033a7361373a92632d27975d53aa407b75",
	"portrait:lr201i":"7db84f8a0d959b8fa04cf0df8d9f60eafcafa52d3550178e544824293a350817",
	"portrait:chi01d":"78b88fb92387f2b9a39d2f0008cce1d934dbbca32ca482c1a3c271989818c00d",
	"portrait:chi01e":"08847d0df790a1120a9f60f6453c470cdbe48ad483faee7bbc53ac4c690972a3",
	"portrait:chi01f":"3df3f38a5674c43ca60afbf9822727dca0bebc670a89fddc4b65cbc1a45e52f9",
	"portrait:chi01g":"ffa465acf5dcd32d589f2ae07e6685ee06e49f91dc6b487312999f19f94dc50d",
	"portrait:chi01h":"417e05ae579e2c8aa88ad77000401f64e2bfe3a70e4bf8ccee07371876be7811"
}
const LR := "9ef5e8c822d5576d078382dab83124266fdb1c9b7c90b6e101251f56514496f3"
const CHI := "2f74cbddc4d1c058841328a0f5357b86a79576dcd066a915d880e557ff399504"
# Only these two wider canvases lack the highest part of the hair arc.
# Each entry pairs the issued drawing with a whole arc from the identical pose.
const ARCH := {
	"portrait:yuu02": ["5c24abdd9c0560776e4750491d83821fb72f754fafa5b36a82f031484e53cdc9", "portrait:yuu02c",
		"24dd36601da489a820b0dc89dae3f64a1003cfc9e9db2319bb2c4da24e2dbda8", 304],
	"portrait:yuu02m": ["336413bcab807feeadfa31aefb8413628fedc5eddafbafaad4130678cd755cdf", "portrait:yuu02a",
		"4ff053228fa8e55ddf883107916cde700f77d44fc7da1698b1d259f190879183", 266],
}
const ARCH_ZOOM := 0.8500824
var _crowns := {}


func _reset_motion() -> void:
	_motion.clock = phase


func _init() -> void:
	_reset_motion()
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	texture_repeat = CanvasItem.TEXTURE_REPEAT_DISABLED
	_paint.shader = Display
	material = _paint


func _prepare(item: Drawing, bound: Body) -> Variant:
	if not item.animated:
		return null
	if (item.id in BACK or item.id in CHIN) and not item.body.has("formal_rect"):
		if not _uniform:
			_uniform = Sheet.new()
		return _uniform if item.native == Sheet.SIZE else Mapped.new(_uniform, item.body)
	if _shown and _rig and _same_body(item, _shown) and item.body == _shown.body:
		return _rig
	return bound if bound else Body.new(item.body)


func _cancel() -> void:
	if _next:
		_next.queue_free()
	_next = null
	_prepared = null
	_wait = 0.0


func _finish_expression() -> void:
	if _prior:
		_prior.queue_free()
	_prior = null
	_age = CHANGE
	_paint.set_shader_parameter(&"previous_face", null)
	_paint.set_shader_parameter(&"previous_live", null)
	_paint.set_shader_parameter(&"expression", 1.0)


static func arm_pose(row: Dictionary) -> Array:
	var match_row: Array = ARM_POSE.get(row.get("id", ""), [])
	if not match_row.is_empty() and row.get("eligible", false) and row.get("sha256", "") == match_row[2] \
			and row.get("file", "") == "res://motion/assets/%s.blob" % match_row[2]:
		return match_row.slice(0, 2)
	return []


func _same_body(a: Drawing, b: Drawing) -> bool:
	if ARM_POSE.has(a.id) != ARM_POSE.has(b.id):
		var fixed := a if ARM_POSE.has(a.id) else b
		var peer := b if fixed == a else a
		return fixed.has_meta(&"arm_variant") and peer.get_meta(&"arm_peer", "") == fixed.id \
			and fixed.actor == peer.actor and not fixed.actor.is_empty() and fixed.camera == "特写" \
			and fixed.camera == peer.camera and fixed.outfit == peer.outfit and not fixed.outfit.is_empty() \
			and fixed.native == peer.native and fixed.pivot == peer.pivot and fixed.zoom == peer.zoom \
			and fixed.body == peer.body
	return a.is_pose(b) and a.has_meta(&"arm_variant") == b.has_meta(&"arm_variant") \
			and (a.id in KUR_PRELUDE) == (b.id in KUR_PRELUDE)


func _registered(a: Drawing, b: Drawing) -> bool:
	if not _same_body(a, b) or not a.animated or not b.animated:
		return false
	if not a.region.has_area() or not b.region.has_area():
		return false
	for joint in ["neck", "head"]:
		var left := (Body.xy(a.body[joint]) - a.pivot) * a.zoom
		var right := (Body.xy(b.body[joint]) - b.pivot) * b.zoom
		if left.distance_to(right) > 3.5:
			return false
	return true


func _frame(item: Drawing, row: Dictionary) -> void:
	if ARM_POSE.has(item.id) and not arm_pose(row).is_empty():
		item.set_meta(&"arm_variant", true)
	elif ARM_EXPRESSIONS.has(item.id):
		var link: Array = ARM_EXPRESSIONS[item.id]
		if row.get("eligible", false) and row.get("sha256", "") == link[1] \
				and row.get("file", "") == "res://motion/assets/%s.blob" % link[1] \
				and item.pose == ARM_POSE[link[0]][0]:
			item.set_meta(&"arm_peer", link[0])
	if item.animated and ARCH.has(item.id):
		var pair: Array = ARCH[item.id]
		if row.get("sha256", "") == pair[0] and row.get("file", "") == "res://motion/assets/%s.blob" % pair[0] \
				and item.native == Vector2(2560, 1440) and item.pivot.is_equal_approx(Vector2(1275.6, 1429.17)) \
				and absf(item.zoom - 0.7086633) < 0.000001:
			_attach_crown(item, pair[1], pair[2], Rect2i(pair[3], 0, 218, 24))
		return
	if not item.animated or not AFFECTED.has(item.id) or row.get("sha256","")!=AFFECTED[item.id]:
		return
	if item.id.begins_with("portrait:men"):
		item.zoom = 1092.0 / 1200.0
		return
	var lr := item.id.begins_with("portrait:lr")
	var id := "portrait:lr201" if lr else "portrait:chi01"
	var digest := LR if lr else CHI
	var bounds := Rect2i(424,0,144,11) if lr else Rect2i(408,0,256,29)
	if _attach_crown(item, id, digest, bounds):
		item.zoom = 1032.0 / (1210.0 if lr else 1228.0)


func _attach_crown(item: Drawing, id: String, digest: String, bounds: Rect2i) -> bool:
	if not _crowns.has(id):
		var row := Identity.by_id(id)
		if not row.get("eligible",false) or row.get("sha256","") != digest:
			return false
		var donor := Art.region(row,bounds)
		if not donor or donor.get_size() != bounds.size:
			return false
		var tip := Sprite2D.new()
		tip.centered = false
		tip.show_behind_parent = true
		tip.material = _clip_material
		# The last sampled row goes behind the original opaque edge.
		tip.texture = ImageTexture.create_from_image(donor)
		tip.hide()
		add_child(tip)
		_crowns[id] = tip
	item.set_meta(&"crown",id)
	return true


func _align_crowns() -> void:
	var id: String = _shown.get_meta(&"crown","")
	for key: String in _crowns:
		var tip: Sprite2D = _crowns[key]
		tip.visible = _rig!=null and key==id
		if tip.visible:
			var extent := tip.texture.get_size()
			if ARCH.has(_shown.id):
				# The full drawing uses 1214 rows, projected to 1032 screen pixels.
				# Position the source in the target's native space before applying
				# the same two local motion samples as the original drawing.
				var ratio := ARCH_ZOOM / _shown.zoom
				var edge := Vector2(_shown.pivot.x - 130.0 * ratio, 0.0)
				var right := edge + Vector2(extent.x * ratio, 0.0)
				var origin: Vector2 = edge + _rig.offset_at(edge)
				var axis: Vector2 = (right + _rig.offset_at(right) - origin) / extent.x
				var normal := Vector2(-axis.y, axis.x)
				var rise := 1214.0 - _shown.pivot.y / ratio
				tip.transform = Transform2D(axis, normal, origin - normal * rise)
				continue
			var a := Vector2(_shown.pivot.x - (72.0 if key=="portrait:lr201" else 50.0), 0.0)
			var b := a + Vector2(extent.x,0.0)
			var p: Vector2 = a + _rig.offset_at(a)
			var ax: Vector2 = (b + _rig.offset_at(b) - p) / extent.x
			var ay := Vector2(-ax.y, ax.x)
			tip.transform = Transform2D(ax,ay,p-ay*(extent.y-1.0))


func request(row: Dictionary, data: Dictionary, immediate: bool, prepared := {}) -> void:
	_failure = ""
	var id := str(row.get("id", ""))
	if not immediate:
		if _shown and _shown.id == id:
			_cancel()
			return
		if _next and _next.id == id:
			return
	var item := Drawing.new()
	if not item.setup(row, data, prepared.get("source")):
		_failure = item.error
		item.free()
		_cancel()
		return
	_frame(item, row)
	add_child(item)
	var remaining := _wait if _next and _same_body(item, _next) else WAIT
	_cancel()
	_next = item
	_prepared = _prepare(item, prepared.get("rig"))
	if not _shown or immediate:
		_reset_motion()
		_last = {}
		_commit(false)
	elif _registered(item, _shown):
		_commit(true)
	else:
		_wait = remaining


func _commit(expression: bool) -> void:
	var previous := _shown
	var start := 0.0
	var preserve_half := false
	if expression and _prior:
		if _next.id == _prior.id:
			start = CHANGE - _age
			preserve_half = not _prior_at_half
		elif _age < CHANGE * 0.5 or (_prior_at_half and absf(_age - CHANGE * 0.5) < EPS):
			previous.queue_free()
			previous = _prior
			_prior = null
	_finish_expression()
	_shown = _next
	_next = null
	_wait = 0.0
	_rig = _prepared
	_prepared = null
	_raised = _shown.id in CHIN
	_update_layout()
	_paint.set_shader_parameter(&"portrait", _shown.base)
	_paint.set_shader_parameter(&"moving_face", _shown.get_texture() if _shown.facial else null)
	_paint.set_shader_parameter(&"moving_roi", _shown.roi)
	_paint.set_shader_parameter(&"mapped", _shown.composed)
	_paint.set_shader_parameter(&"body_map", _shown.mapping)
	_paint.set_shader_parameter(&"ink_limit", _shown.texture_clip)
	if expression and _registered(_shown, previous):
		_prior = previous
		_age = start
		_prior_at_half = preserve_half
		_register_face()
	elif previous:
		previous.queue_free()
	# The host may advance immediately or leave the new drawing paused.
	if _last.is_empty():
		_sample(phase, 0.0, 0.0)
	_present()


func _register_face() -> void:
	# Map old features to the new drawing through the shared stage pivot.
	# This also handles a padded high-resolution canvas for the same pose.
	var ratio := _shown.zoom / _prior.zoom
	var shift := _prior.pivot - _shown.pivot * ratio
	var before := Rect2((_prior.region.position - shift) / ratio, _prior.region.size / ratio)
	var area := _shown.region.merge(before)
	# Only the five aligned close-ups have cheek and lower lip edges in the feathered margin.
	if _shown.has_meta(&"arm_variant") != _prior.has_meta(&"arm_variant"):
		area = area.grow_individual(48.0, 0.0, 0.0, 32.0)
	var center := area.get_center() / _shown.native
	var radius := area.size * 0.5 / _shown.native
	var factor := _shown.native * ratio / _prior.native
	var bias := shift / _prior.native
	_paint.set_shader_parameter(&"previous_face", _prior.base)
	_paint.set_shader_parameter(&"previous_live", _prior.get_texture() if _prior.facial else null)
	_paint.set_shader_parameter(&"previous_roi", _prior.roi)
	_paint.set_shader_parameter(&"prior_mapped", _prior.composed)
	_paint.set_shader_parameter(&"prior_map", _prior.mapping)
	_paint.set_shader_parameter(&"prior_limit", _prior.texture_clip)
	_paint.set_shader_parameter(&"previous_uv", Vector4(factor.x, factor.y, bias.x, bias.y))
	_paint.set_shader_parameter(&"face_box", Vector4(center.x, center.y, radius.x, radius.y))
	# A symbol can sit outside the face box on both sides of the head. Keep
	# it on the expression clock whenever either of the two drawings uses it.
	var selected: Array[Rect2] = []
	for drawing: Drawing in [_shown, _prior]:
		for detail: Rect2 in DETAIL_BOUNDS.get(drawing.id, []):
			if not selected.has(detail):
				selected.append(detail)
	for i in DETAIL_KEYS.size():
		var zone := Vector4.ZERO
		if i < selected.size():
			var detail: Rect2 = selected[i]
			var middle := (_shown.pivot + (detail.get_center() - Vector2(720, 1081)) / _shown.zoom) / _shown.native
			var extent := detail.size * 0.5 / _shown.zoom / _shown.native
			zone = Vector4(middle.x, middle.y, extent.x, extent.y)
		_paint.set_shader_parameter(DETAIL_KEYS[i], zone)
	_paint.set_shader_parameter(&"prior_at_half", _prior_at_half)


func _sample(t: float, delta: float, mouth: float, speech := 0.0) -> void:
	_last = _motion.sample(t, delta)
	_last.smile = (1.0 - cos(1.18 * t + 0.21 * sin(0.74 * t))) * (0.146 + 0.024 * cos(0.59 * t))
	_last.mouth = mouth
	_last.speech = speech


func advance(delta: float, mouth: float, speech: float) -> void:
	_motion.clock += delta
	_sample(_motion.clock,delta,mouth,speech)
	if _next:
		_wait = maxf(0.0, _wait - delta)
		if _wait <= EPS:
			_commit(false)
			return
	if _prior:
		_age += delta
		if _age + EPS >= CHANGE:
			_finish_expression()
	_present()


func _present() -> void:
	if not _shown:
		return
	_shown.present(_last)
	if _prior:
		_prior.present(_last)
		_paint.set_shader_parameter(&"expression", smoothstep(0.0, CHANGE, _age))
	if _rig:
		_rig.sample(_last, _raised)
	if not _crowns.is_empty():
		_align_crowns()
	queue_redraw()


func _draw() -> void:
	if not _shown:
		return
	var portrait := _shown.base
	RenderingServer.canvas_item_add_triangle_array(get_canvas_item(), _rig.indices,
		_rig.points, PackedColorArray([Color.WHITE]), _rig.uv,
		PackedInt32Array(), PackedFloat32Array(), portrait.get_rid())


func stage_at(src: Vector2) -> Vector2:
	var delta: Vector2 = _rig.offset_at(src) if _rig else Vector2.ZERO
	return position + (src + delta) * scale


func snapshot() -> Dictionary:
	if not _shown:
		return {"ready": false, "id": "", "mode": "static", "error": _failure}
	var dynamic := _shown.animated
	var face := _shown.face.snapshot() if dynamic and _shown.facial else {}
	return {
		"id": _shown.id, "target": _next.id if _next else _shown.id,
		"ready": _failure.is_empty(), "mode": "dynamic" if dynamic else "static",
		"error": _failure if not _failure.is_empty() else _shown.error,
		"pose": _shown.pose, "camera": _shown.camera, "pose_pending": _next != null, "pose_wait": _wait,
		"expression_mix": smoothstep(0.0, CHANGE, _age),
		"size": _shown.native, "recipe_id": _shown.recipe, "anchor": anchor, "scale": _shown.zoom, "face": face,
		"t": _last.t, "breath": _last.breath if dynamic else 0.0,
		"blink": face.get("blink", 0.0), "mouth": face.get("mouth", 0.0),
		"vertices": _rig.uv.size() if dynamic else 0,
	}


# A calibrated drawing is placed exclusively inside the story node. Never write
# the story's transform, texture, depth, tint, clip or persistence dictionary.
var _frame_rect := Rect2()
var _local_transform := Transform2D.IDENTITY
var _suspended_frame := Transform2D.IDENTITY
var _clip_material: ShaderMaterial
var _clip_bounds := Vector4.ZERO
var _clip_on := false
var _word := 0
var _gray := 0.0
var _gamma := Vector3.ONE
var _hold_id := 0


func place(target: CanvasItem, bounds: Rect2, material_source: ShaderMaterial) -> void:
	_frame_rect = bounds
	_local_transform = target.get_transform()
	if _shown and _next == null:
		_update_layout()
	elif _shown and _next and _hold_id != _next.get_instance_id() and absf(_local_transform.determinant()) > 0.000001:
		# Stabilize an immediate authoring-offset change once. Later camera
		# movement and rotation still belong to the story and continue normally.
		transform = _local_transform.affine_inverse()*_suspended_frame
		_hold_id = _next.get_instance_id()
	var edges := Vector4.ZERO
	var clipped := false
	var word := 0
	var gray := 0.0
	var gamma := Vector3.ONE
	if material_source and target is Sprite2D:
		gray = float(material_source.get_shader_parameter(&"grayscale"))
		gamma = material_source.get_shader_parameter(&"gamma_value")
	elif material_source:
		edges = material_source.get_shader_parameter(&"clip_bounds")
		clipped = bool(material_source.get_shader_parameter(&"clip_on"))
		word = int(material_source.get_shader_parameter(&"pc_color_word"))
	if material_source != _clip_material or edges != _clip_bounds or clipped != _clip_on or word != _word or gray != _gray or gamma != _gamma:
		_clip_material = material_source
		_clip_bounds = edges
		_clip_on = clipped
		_word = word
		_gray = gray
		_gamma = gamma
		_paint.set_shader_parameter(&"vita_gray",gray)
		_paint.set_shader_parameter(&"vita_gamma",gamma)
		_paint.set_shader_parameter(&"clip_bounds",edges)
		_paint.set_shader_parameter(&"clip_on",clipped)
		_paint.set_shader_parameter(&"pc_color_word",word)
		for tip: Sprite2D in _crowns.values():
			tip.material = _clip_material


func _update_layout() -> void:
	if not _shown or not _frame_rect.has_area():
		return
	_hold_id = 0
	var ratio := _frame_rect.size / _shown.source_size
	var basis := _shown.factor * ratio
	transform = Transform2D(Vector2(basis.x,0),Vector2(0,basis.y),_frame_rect.position+_shown.offset*ratio)
	_suspended_frame = _local_transform * transform
	anchor = to_global(_shown.pivot)


func pending() -> bool:
	return _next != null or _prior != null


func is_ready_to_draw() -> bool:
	return _failure.is_empty() and _shown != null and _rig != null


func requested() -> String:
	return _next.id if _next else label()


func label() -> String:
	return _shown.id if _shown else ""
