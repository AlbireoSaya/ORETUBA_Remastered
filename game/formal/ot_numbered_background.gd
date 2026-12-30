extends RefCounted
## OT FUNC_LIB +42448 (0xA5D0) initializes X/Y at 0xA7C0/0xA7CC.
## Eleven numbered branches change one component before 0xD7D4 calls
## +60772 [group, y, x] / H415. This is a viewport on the full native
## bitmap. Never move the source image or change its geometry or binding.
const EFFECTS := "ot_approx_bg_effects"

# Spare prepares followed by publication or a relative movement. Leave
# independent absolute placements on their existing exact/preview paths.
# The whole-owner +6916 row also prepares before its processing word.
const SPARES := {
	"s01_03a.sob": [11100],
	"s01_04b2.sob": [1048],
	"s01_04g.sob": [6916],
	"s01_05b.sob": [712],
	"s01_07c.sob": [25280],
	"s01_10d.sob": [28052],
	"s02_03i.sob": [736, 20548, 30140],
	"s02_05k.sob": [21696],
	"s02_10e.sob": [20904],
	"s02_10f.sob": [29488],
	"s02_11a.sob": [32364],
	"s02_11b.sob": [15176],
	"s02_12a.sob": [6008],
	"s02_13a.sob": [9856],
	"s02_14a.sob": [43212],
	"s02_14d.sob": [5964],
	"s02_14f.sob": [12472],
	"s02_15c.sob": [62076],
	"s03_02a.sob": [9576],
	"s03_03i.sob": [26544, 28108],
	"s03_11a.sob": [5036],
	"s03_12a.sob": [24312],
	"s03_12c.sob": [8804, 17264],
	"s03_12j.sob": [1232],
	"s03_13a.sob": [25376],
	"s03c_03a.sob": [5036],
	"s03c_04c.sob": [1048],
	"s04_01a.sob": [8288],
	"s04_01b2.sob": [956, 4028, 5796],
	"s04_03d.sob": [10976],
	"s04_03g.sob": [4784],
	"s04_03h.sob": [2508],
	"s04_06l.sob": [1420],
	"s04_07a.sob": [13332],
	"s04_08a.sob": [13752],
	"s04_08c.sob": [700, 6208],
	"s04_26d.sob": [11276],
}


static func origin(background: Dictionary, number: int, variant: int) -> Array:
	var size: Array
	var offset: Array
	match number:
		2, 19, 39, 44, 45, 64, 65:
			size = [800, 1200]
			offset = [0, 600]
		3, 4, 63:
			size = [1200, 600]
			offset = [400, 0]
		50:
			# 0xCC30 writes 0x20, not the bottom of the 900-pixel image.
			size = [800, 900]
			offset = [0, 32]
		_:
			return []
	# BG45 uses C for both evening variants. BG50/63/64/65 bind
	# one filename independent of the variant word.
	if variant < 0 or variant > 4:
		return []
	var suffix: String = ["", "a", "b", "c", "d"][variant]
	if number == 45 and variant != 0:
		suffix = "c"
	elif number in [50, 63, 64, 65]:
		suffix = ""
	var asset: Dictionary = background.get("asset", {})
	var geometry: Dictionary = asset.get("geometry", {})
	var native: Array = geometry.get("native_size", [])
	var top: Array = geometry.get("native_origin", [])
	var args: Dictionary = background.get("args", {})
	var rect: Array = args.get("rect", [])
	if asset.get("asset_key") != "OT:PIC.LPK/bg%02d%s.elg" % [number, suffix] \
			or asset.get("operation") != "file" or args.has("ot_bg_effects") \
			or native.size() != 2 or native[0] != size[0] or native[1] != size[1] \
			or top.size() != 2 or top[0] != 0 or top[1] != 0 \
			or args.get("canvas") != [800, 600] or rect.size() != 4 \
			or rect[0] != 0 or rect[1] != 0 or rect[2] != size[0] or rect[3] != size[1]:
		return []
	return offset


static func set_initial_view(background: Dictionary, number: int, variant: int) -> void:
	if background.get("args", {}).has(EFFECTS):
		return
	var offset := origin(background, number, variant)
	if not offset.is_empty():
		background.args[EFFECTS] = {"pan_origin": offset}


static func prepare_spare(background: Dictionary, row: Dictionary, scene: String) -> void:
	var site: Dictionary = row.get("origin_site", {})
	var pc := int(site.get("offset", -1))
	if pc not in SPARES.get(scene, []) or row.get("id") != "ot-approx:%s:%d" % [scene, pc]:
		return
	var raw: Array = row.get("raw_stack", [])
	if site.get("callee") == 42448 and raw.size() == 3 and raw[0] == 1:
		set_initial_view(background, int(raw[2]), int(raw[1]))
	elif site.get("callee") == 108336 and raw.size() == 6 and raw[1] != 0:
		set_initial_view(background, int(raw[5]), int(raw[4]))
