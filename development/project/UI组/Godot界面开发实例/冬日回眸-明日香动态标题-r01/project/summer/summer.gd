extends Node2D

# ASU21. The stage owns the original painting and applies breathing to the
# completed composite. These coordinates refer to the original 800 x 600 page.
const Locks := preload("res://summer/tresses.gdshader")
const FaceShader := preload("res://summer/expression.gdshader")
const Quiet := preload("res://art/summer_a.png")
const Laugh := preload("res://art/summer_b.png")

var _hair_materials: Array[ShaderMaterial] = []
var _guides: Array[MeshInstance2D] = []
var _bundles: Array[MeshInstance2D] = []
var _face: ShaderMaterial
var _face_patch: Polygon2D


# Build the strips once. A cross-section is a list of (position, travel, lag).
# The zero-travel rails are stationary. The other rails follow individual locks.
class Weave:
	var coords := PackedVector2Array()
	var motion := PackedVector2Array()
	var facets := PackedInt32Array()
	var edges := PackedInt32Array()
	var flyaway := PackedVector3Array()
	var vertical: bool
	var _columns := 0

	func _init(falls_down: bool) -> void:
		vertical = falls_down

	func begin() -> void:
		_columns = 0

	func section(depth: float, rails: Array) -> void:
		var width := rails.size()
		assert(width > 2 and (_columns == 0 or width == _columns))
		var start := coords.size()
		for n: int in width:
			var rail: Vector3 = rails[n]
			assert(n == 0 or rail.x > rails[n - 1].x)
			coords.append(Vector2(rail.x, depth) if vertical else Vector2(depth, rail.x))
			motion.append(Vector2(rail.y, rail.z))
			var k := start + n
			if n > 0:
				edges.append_array(PackedInt32Array([k - 1, k]))
			if _columns > 0:
				edges.append_array(PackedInt32Array([k - width, k]))
				if n > 0:
					facets.append_array(PackedInt32Array([
						k - width - 1, k - width, k, k - width - 1, k, k - 1,
					]))
		_columns = width

	func strip(controls: Array, phase: float, delay: float) -> void:
		begin()
		var is_flyaway := vertical and coords.is_empty()
		for row: Array in controls:
			var at := float(row[0])
			var lo := float(row[1])
			var hi := float(row[2])
			var reach := float(row[3])
			if is_flyaway:
				flyaway.append(Vector3(at, lo, hi))
			var lag := phase + (at - float(controls[0][0])) * delay
			var margin := 1.24 * absf(reach) + 0.85
			section(at, [
				Vector3(lo - margin, 0.0, lag), Vector3(lo, reach, lag),
				Vector3(hi, reach, lag), Vector3(hi + margin, 0.0, lag),
			])

	func make_mesh(wire: bool) -> ArrayMesh:
		var data := []
		data.resize(Mesh.ARRAY_MAX)
		data[Mesh.ARRAY_VERTEX] = coords
		data[Mesh.ARRAY_TEX_UV] = motion
		data[Mesh.ARRAY_INDEX] = edges if wire else facets
		var mesh := ArrayMesh.new()
		var type := Mesh.PRIMITIVE_LINES if wire else Mesh.PRIMITIVE_TRIANGLES
		mesh.add_surface_from_arrays(type, data)
		return mesh


func setup(art: Texture2D) -> void:
	var falling := Weave.new(true)
	var flying := Weave.new(false)
	_left_fan(falling)
	_sky_arc(flying)
	_right_fan(flying)
	_short_locks(flying)
	var limits := _flyaway_limits(falling.flyaway)
	_place(falling, art, limits)
	_place(flying, art, limits)

	_face = ShaderMaterial.new()
	_face.shader = FaceShader
	_face.set_shader_parameter(&"original", art)
	_face.set_shader_parameter(&"thoughtful", Quiet)
	_face.set_shader_parameter(&"laughing", Laugh)
	_face_patch = Polygon2D.new()
	_face_patch.name = "Expression"
	_face_patch.polygon = PackedVector2Array([
		Vector2(173.0, 77.0), Vector2(270.0, 77.0),
		Vector2(270.0, 169.0), Vector2(173.0, 169.0),
	])
	_face_patch.material = _face
	_face_patch.hide()
	add_child(_face_patch)


func _flyaway_limits(rows: PackedVector3Array) -> ImageTexture:
	# Only 600 pairs of coordinates. The two sides sample stationary cloud
	# colours when the thin vertical strand exposes a portion of the sky.
	var lut := Image.create(1, 600, false, Image.FORMAT_RGF)
	for i: int in range(1, rows.size()):
		var a := rows[i - 1]
		var b := rows[i]
		for y: int in range(int(a.x), mini(int(b.x), 600)):
			var mix_row := a.lerp(b, (y + 0.5 - a.x) / (b.x - a.x))
			lut.set_pixel(0, y, Color(mix_row.y, mix_row.z, 0.0))
	return ImageTexture.create_from_image(lut)


func _place(loom: Weave, art: Texture2D, limits: ImageTexture) -> void:
	for debug: bool in [false, true]:
		var mat := ShaderMaterial.new()
		mat.shader = Locks
		mat.set_shader_parameter(&"original", art)
		mat.set_shader_parameter(&"limits", limits)
		mat.set_shader_parameter(&"axis", Vector2.RIGHT if loom.vertical else Vector2.DOWN)
		mat.set_shader_parameter(&"show_rails", debug)
		_hair_materials.append(mat)
		var group := MeshInstance2D.new()
		group.name = ("Falling" if loom.vertical else "Flying") + ("Rails" if debug else "Hair")
		group.mesh = loom.make_mesh(debug)
		group.material = mat
		group.z_index = 1 if debug else 0
		add_child(group)
		group.hide()
		if debug:
			_guides.append(group)
		else:
			_bundles.append(group)


func set_leaf_source(page: Texture2D, flying: bool) -> void:
	for mat: ShaderMaterial in _hair_materials:
		mat.set_shader_parameter(&"original",page)
		mat.set_shader_parameter(&"leaves_lifted",flying)


func apply_frame(p: Dictionary) -> void:
	var t := float(p.get("t", 0.0))
	var wind := clampf(float(p.get("wind", 0.0)), -1.0, 1.0)
	var hair := clampf(float(p.get("hair", 1.0)), 0.0, 1.5)
	var strength := 1.48 * wind * hair
	var wire := bool(p.get("wire", false))
	for mat: ShaderMaterial in _hair_materials:
		mat.set_shader_parameter(&"elapsed", t)
		mat.set_shader_parameter(&"force", strength)
	for node: MeshInstance2D in _guides:
		node.visible = wire
	for node: MeshInstance2D in _bundles:
		node.visible = not is_zero_approx(strength)
	var joy := clampf(float(p.get("joy", 0.0)), 0.0, 1.0)
	var blink := clampf(float(p.get("blink", 0.0)), 0.0, 1.0)
	var smile := clampf(float(p.get("smile", 0.0)), 0.0, 1.0)
	var gaze: Vector2 = p.get("gaze", Vector2.ZERO)
	# A short, quieter beat between greetings. Never enter it on a zero pose.
	var beat := fposmod(t, 26.65)
	var pause := smoothstep(11.02, 11.65, beat) * (1.0 - smoothstep(12.28, 13.28, beat))
	var quiet := pause * smoothstep(0.0, 0.05, smile) * (1.0 - smoothstep(0.2, 0.54, smile))
	_face_patch.visible = wire or joy > 0.0 or blink > 0.0 or smile > 0.0 or not gaze.is_zero_approx()
	_face.set_shader_parameter(&"show_rails", wire)
	_face.set_shader_parameter(&"gaze", gaze)
	_face.set_shader_parameter(&"blink", blink)
	_face.set_shader_parameter(&"smile", smile)
	_face.set_shader_parameter(&"quiet", quiet * (1.0 - joy))
	_face.set_shader_parameter(&"joy", joy)


func _left_fan(loom: Weave) -> void:
	# Backlit flyaway. The bend at the lower end passes behind the small
	# foreground leaf. Its free end exits through the bottom of the page.
	loom.strip([
		[214, 183, 191, 0], [230, 184, 191, 0.5], [246, 181, 188, 1.5],
		[270, 172, 179, 3.9], [294, 160, 167, 6.2], [318, 147, 152, 8.6],
		[342, 134, 139, 10.5], [366, 120, 125, 12.2], [390, 106, 112, 13.8],
		[414, 93, 100, 15.0], [438, 80, 89, 15.8], [454, 73, 82, 16.2],
		[470, 67, 76, 16.5], [486, 62, 72, 16.0], [502, 58, 68, 14.6],
		[518, 57, 66, 11.2], [534, 57, 66.5, 7.1], [546, 59, 69, 4.0],
		[558, 62.6, 71.4, 1.4], [565, 65.2, 74.2, 0.45], [573, 69.5, 78, 1.4],
		[582, 76.4, 84.5, 4.9], [588, 83, 91.2, 7.8], [594, 92, 101, 10.5],
		[598, 102, 109, 12.9], [602, 112, 121, 14],
	], 0.41, 0.0083)
	# The wider lock is partly trapped under the hand. Keep the fingers free,
	# including in reverse wind at 150 percent. The tip opens out again.
	loom.strip([
		[334, 181, 208, 0], [350, 175, 202, 0.25], [366, 167, 193.2, 0.8],
		[382, 158, 186.4, 1.7], [398, 150.2, 178.8, 3.0], [414, 142, 171.3, 4.1],
		[430, 133.5, 164.5, 5.25], [446, 126.5, 157.6, 6.6], [462, 120.3, 151.4, 7.9],
		[478, 115.4, 146.2, 8.5], [494, 112.3, 142.2, 7.1], [510, 111.6, 138.4, 4.8],
		[520, 111.8, 137.1, 2.1], [527, 112.3, 136.3, 0.75], [538, 113.4, 135.7, 0.56],
		[545, 115.2, 136.0, 1.4], [552, 117.0, 137.4, 3.7], [561, 120.1, 139.3, 6.7],
		[574, 125.2, 143.8, 9.5], [588, 133.3, 151.5, 11.5], [602, 145, 162, 12.6],
	], 2.44, 0.0102)
	# Lines inside the shadowed hair. Both outer contours stay attached to
	# the arm, the dress and the static green leaf at (260, 380).
	loom.strip([
		[390, 251, 269, 0], [408, 244, 271, 0.84], [432, 237, 270, 1.53],
		[454, 231, 271, 2.34], [472, 226, 274, 2.08], [492, 225, 276, 1.55],
		[507, 231, 274, 0.73], [515, 232, 273, 0],
	], 1.87, 0.011)
	loom.strip([
		[532, 217, 236, 0], [545, 211, 240, 1.0], [564, 217, 244, 2.3],
		[579, 226, 245, 2.5], [591, 232, 244, 1.3], [602, 240, 242, 0],
	], 2.56, 0.018)


func _sky_arc(loom: Weave) -> void:
	# The fine upper arc disappears behind the broad one at x=696. Use a
	# common set of rails there so their contact and the emerging tip hold.
	# Section: x, sky, thin start/end, main start/end, sky, amplitude A/B.
	loom.begin()
	for row: Array in [
		[560, 82, 87, 94, 144, 157, 162, 0, 0],
		[575, 78, 82, 89, 138, 152, 159, 0.5, 0.18],
		[590, 73, 79, 87, 132, 146, 156, 2.1, 0.64],
		[605, 70, 78, 85, 126, 142, 153, 3.3, 1.2],
		[620, 68, 77, 84, 120, 137, 149, 5.1, 2.1],
		[635, 67, 78, 85, 116, 134, 147, 6.8, 3.2],
		[650, 69, 80.5, 87, 112, 130, 146, 7.9, 4.35],
		[665, 74, 85, 91, 109, 128, 145, 8.0, 5.68],
		[680, 81, 92, 98, 108, 126, 144, 7.57, 7.05],
		[690, 89, 100, 105, 108, 126, 144, 7.84, 7.84],
		[700, 94, 107, 111, 114, 130, 148, 8.74, 8.74],
		[710, 95, 108, 112, 115, 137, 153, 9.65, 9.65],
		[720, 96, 110, 114, 117, 145, 159, 10.55, 10.55],
		[730, 98, 113, 116, 119, 149, 163, 11.25, 11.25],
		[745, 102, 119, 122, 125, 135, 152, 12.0, 12.0],
		[755, 106, 124, 127, 130, 139, 156, 12.6, 12.6],
		[765, 113, 131.5, 135, 138, 145, 162, 13.0, 13.0],
		[775, 123, 141, 144, 147, 153, 170, 12.9, 12.9],
		[785, 136, 154, 157, 160, 163, 178, 11.1, 11.1],
		[790, 146, 164, 166, 168, 171, 182.5, 9.1, 9.1],
		[795, 157, 175, 178, 181, 184, 192.5, 6.8, 6.8],
		[801, 161, 179, 181, 183, 185, 193.5, 6.4, 6.4],
	]:
		var x := float(row[0])
		var lag := 0.19 + (x - 560.0) * 0.0143
		var plume := lag + (1.0 - smoothstep(646.0, 690.0, x)) * 1.34
		loom.section(x, [
			Vector3(row[1], 0, lag), Vector3(row[2], -row[7], plume),
			Vector3(row[3], -row[7], plume), Vector3(row[4], -row[8], lag),
			Vector3(row[5], -row[8], lag), Vector3(row[6], 0, lag),
		])


func _right_fan(loom: Weave) -> void:
	# Four diverging locks share the material in the gaps. At the junction
	# with the skirt the inner locks are fixed until they have cleared it.
	loom.begin()
	for row: Array in [
		[681, 157, 164, 177, 178, 210, 211, 255, 272, 285, 288],
		[693, 154, 164, 177.3, 179.9, 211.1, 212, 258.7, 278, 290, 292],
		[705, 154, 165, 178.2, 182.2, 213.5, 214.3, 261.3, 279, 294, 295],
		[720, 154, 166.3, 180.2, 185.9, 217.9, 219.3, 265.4, 282, 298, 299],
		[735, 155, 168.5, 183, 190.5, 223.0, 225.9, 271.7, 286, 301, 302],
		[750, 156, 171.6, 186.4, 198.1, 229.8, 235.0, 278.4, 292, 308, 309],
		[760, 160, 175.1, 189.1, 203.4, 234.8, 242.4, 284.8, 296.5, 313.6, 315.5],
		[770, 165, 180, 192.4, 210.1, 240.4, 250.5, 291.7, 302.2, 317.5, 324],
		[780, 170, 186.4, 196.7, 218.8, 247.6, 260.2, 299.5, 309.8, 323.7, 336],
		[790, 181, 194.1, 201.8, 232.8, 256.0, 272.5, 310.5, 321.8, 331.8, 346],
		[795, 187.2, 198.3, 205.1, 243.9, 262.2, 281.0, 317.1, 330.5, 337.5, 352],
		[801, 193, 204.1, 210.0, 260.6, 272.2, 292.0, 329.1, 341, 348.5, 365],
	]:
		var x := float(row[0])
		var lag := 1.24 + (x - 681.0) * 0.020
		var a := -9.1 * smoothstep(681.0, 807.0, x)
		var b := -9.4 * smoothstep(690.0, 810.0, x)
		var c := -8.4 * smoothstep(694.0, 809.0, x)
		var d := -9.0 * smoothstep(756.0, 807.0, x)
		var contact := smoothstep(705.0, 774.0, x)
		var leaf := 1.0 - 0.80 * smoothstep(709.0, 747.0, x) * (1.0 - smoothstep(771.0, 800.0, x))
		loom.section(x, [
			Vector3(row[1], 0, lag), Vector3(row[2], a, lag),
			Vector3(row[3], a, lag), Vector3(row[4], b, lag + 0.63),
			Vector3(row[5], b, lag + 0.63),
			Vector3(row[6], lerpf(b, c, contact), lag + 0.63 + 0.55 * contact),
			Vector3(row[7], c * leaf, lag + 1.18), Vector3(row[8], d, lag + 2.42),
			Vector3(row[9], d, lag + 2.42), Vector3(row[10], 0, lag),
		])
	# The three shorter tips emerge below the skirt separately.
	loom.strip([
		[761, 350.7, 371, 0], [767, 355, 375, -0.6], [773, 360, 379, -1.6],
		[779, 368, 384, -3.4], [783, 376, 389, -4.5], [786, 387, 394, -5.4],
		[792, 392, 398, -5.8],
	], 0.28, 0.046)
	loom.strip([
		[737, 383, 394, 0], [744, 389, 399, -1.2], [751, 398, 405, -2.6],
		[757, 406, 411, -3.9], [764, 415, 421, -4.7],
	], 2.86, 0.055)
	loom.strip([
		[727, 401, 431, 0], [733, 409, 436, -0.38], [740, 419, 442, -1.2],
		[747, 428, 442, -2.1], [753, 441, 445, -2.6],
	], 3.74, 0.042)


func _short_locks(loom: Weave) -> void:
	# Forelocks over the shoulder. The two fine ends spread away from the
	# fixed brim. No deformation reaches the hand, ribbon or eyes.
	loom.strip([
		[307, 119, 141, 0], [315, 124, 148, -0.25], [325, 130, 150, -0.84],
		[335, 135, 153, -1.65], [345, 139, 155, -2.48], [356, 141, 155, -3.12],
		[369, 143, 151, -3.37],
	], 2.7, 0.038)
	loom.strip([
		[178, 182, 191, 0], [191, 185, 201, -0.50], [206, 187, 209, -0.94],
		[218, 192, 215.5, -1.51], [229, 196, 215.4, -1.86], [239, 202, 209, -2.10],
		[248, 206, 208, 0],
	], 1.42, 0.029)
	loom.strip([
		[197, 223, 231, 0], [206, 226, 235, -0.73], [215, 230, 237, -1.35],
		[225, 233.4, 238, -2.12], [234, 235.3, 238.4, -2.51],
	], 1.82, 0.054)
	# Interior highlights behind the upper body and the folded dress.
	loom.strip([
		[364, 179, 183, 0], [377, 181, 209, -0.86], [393, 184, 225, -1.85],
		[415, 185, 245, -2.7], [436, 190, 248, -3.35], [455, 192, 241, -3.44],
		[472, 193, 228, -3.3], [490, 192, 212, -2.54], [508, 190, 199, -1.26],
		[519, 189, 192, 0],
	], 1.06, 0.019)
