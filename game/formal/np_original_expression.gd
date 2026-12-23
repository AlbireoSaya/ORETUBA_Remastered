extends RefCounted
const Reuse := preload("res://formal/portrait_reuse.gd")
## Samples the admitted master everywhere except the original expression tile.

const Sheet := preload("res://formal/pc_native_portrait_texture.gd")
const Region := preload("res://formal/np_original_expression_region.gd")
const CANVAS := Vector2i(1280, 720)
const FACE := Rect2(480, 0, 400, 380)
const MASTER_SIZE := Vector2(1936, 1089)
const LEGACY_MARKER := "np_original_expression_request"
const EXPRESSION_USES := [716905, 716906, 717804, 717805, 717814, 717817, 717957, 717960, 717962, 718152, 718155, 718157]
const ORIGINAL_FILES := {
	"np-v101-bgi1539:data02100.arc:146":"res://media/fa/fad07f1c1cd3e5359b51daa02bbf1c171489b339fa727efbec227dc62b900938.png",
	"np-v101-bgi1539:data02100.arc:155":"res://media/3d/3d82a2f0684ec6f32aafeef04cd4bc55e7669423ecb62abe2f8801b9673ce0ce.png",
	"np-v101-bgi1539:data02100.arc:275":"res://media/1d/1d9d7505b9b4ba22000610d9f3770128177765c1dfa650a1496289d9bfef5c5f.png",
}

var reuse_store: Variant
var _rows := {}
var _recipes := {}
var _sheets := {}
var _texture_part: Callable
var _approved_path := ""
var _approved_sha := ""


func configure(path: String, approved_sha: String, texture_part: Callable) -> void:
	var fixed := FileAccess.file_exists(path) and FileAccess.get_sha256(path) == approved_sha
	if fixed and path == _approved_path and approved_sha == _approved_sha:
		_texture_part = texture_part
		return
	_rows = {}
	_recipes = {}
	_sheets = {}
	_approved_path = ""
	_approved_sha = ""
	if not fixed:
		return
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not data is Dictionary or data.get("schema") != "np-original-expression-runtime/1":
		return
	_rows = data["rows"]
	_recipes = data["recipes"]
	_texture_part = texture_part
	_approved_path = path
	_approved_sha = approved_sha


func owns_material(row: Dictionary) -> bool:
	return _owned_use(row.get("use_id")) or (row.get("asset_key") in ORIGINAL_FILES and row.get("operation") != "no_new_load")


func owns_legacy_row(row: Dictionary) -> bool:
	var ref: Dictionary = row.get("reference", {})
	return _owned_use(ref.get("use_id")) or ref.get("asset_key") in ORIGINAL_FILES


func owns_old_file(asset: Dictionary) -> bool:
	return asset.get("files", {}).get("main") in ORIGINAL_FILES.values()


static func _owned_use(use: Variant) -> bool:
	return (use is int or use is float) and int(use) in EXPRESSION_USES


func body(row: Dictionary) -> Texture2D:
	var request := _request(row, "bustshot")
	return _sheet(request) if not request.is_empty() else null


func face(row: Dictionary, native: Array, context: Dictionary) -> Texture2D:
	var request := _request(row, "synchronized_face_crop")
	if request.is_empty() or context.get("request_use") != row.get("use_id") \
			or context.get("overlay") != 0 or native.size() != 4 or _rect(native) != FACE:
		return null
	var owner: Dictionary = context.get("owner", {})
	var gate: Dictionary = request["face_gate"]
	if owner.get("alias") != gate["alias"] or owner.get("branch") != gate["branch"] \
			or owner.get("speaker_sha") != gate["speaker"] \
			or context.get("original_member_sha") != gate["original_member_sha"]:
		return null
	var registration: Array = owner.get("registration", [])
	if registration.size() != 2 or registration[0] != gate["registration"] or registration[1] != 380:
		return null
	if context.has("saved_face"):
		if not _exact_saved_face(row, gate, context["saved_face"]):
			return null
	else:
		if owner.get("node") != gate["node"]:
			return null
		if gate["branch"] == "ordinary_slot_fallback" and (owner.get("slot") != gate["slot"] \
				or owner.get("deferred", false) != gate["deferred"]):
			return null
	var sheet := _sheet(request)
	return Region.new(sheet, FACE) if sheet != null else null


func legacy_marker(row: Dictionary) -> Dictionary:
	var ref: Dictionary = row.get("reference", {})
	var dependencies: Dictionary = row.get("native_dependency", {})
	var id: Variant = ref.get("use_id")
	if not (id is int or id is float) or ref.get("source") != "NP":
		return {}
	var known: Dictionary = _rows.get(str(int(id)), {})
	if known.is_empty():
		return {}
	var request: Dictionary = known["request"]
	var pc := int(request["site"]["CODE"])
	if (id != request.get("use_id") or ref.get("scene") != request["scene"] or ref.get("asset_key") != request["asset_key"] \
			or ref.get("step_id") != "native-%d" % pc or dependencies.get("requires_original_dispatch") != true \
			or dependencies.get("when", {}).get("at_original_cursor") != pc):
		return {}
	var command := "character.draw" if request["role"] == "bustshot" else "text.display_wait"
	if dependencies.get("command") != command or not _legacy_file(row, known):
		return {}
	return request.duplicate(true)


func legacy_texture(asset: Dictionary) -> Texture2D:
	var request: Dictionary = asset.get(LEGACY_MARKER, {})
	var id: Variant = request.get("use_id")
	if not (id is int or id is float):
		return null
	var known: Dictionary = _rows.get(str(int(id)), {})
	if known.is_empty() or request != known["request"] or not _legacy_file(asset, known):
		return null
	return _sheet(known)


static func _legacy_file(asset: Dictionary, known: Dictionary) -> bool:
	var sha: String = known["original_png_sha256"]
	var files: Dictionary = asset.get("files", {})
	var geometry: Dictionary = asset.get("geometry", {})
	var size: Array = geometry.get("native_size", [])
	return asset.get("operation", "file") == "file" and files.size() == 1 \
		and files.get("main") == "res://media/%s/%s.png" % [sha.left(2),sha] \
		and size.size() == 2 and size[0] == CANVAS.x and size[1] == CANVAS.y


static func _exact_saved_face(row: Dictionary, gate: Dictionary, face: Dictionary) -> bool:
	var bounds: Array = face.get("bounds", [])
	return face.get("node") == row.get("node") and face.get("status") == "displayed_original" \
		and face.get("highres") == false and face.get("use_id") == row.get("use_id") \
		and face.get("material_use_id") == row.get("use_id") and face.get("asset_key") == row.get("asset_key") \
		and face.get("source_canonical_id") == row.get("canonical_id") and face.get("original_branch") == gate["branch"] \
		and face.get("alias") == gate["alias"] and face.get("speaker_sha") == gate["speaker"] \
		and bounds.size() == 4 and bounds[0] == 0 and bounds[1] == 416 and bounds[2] == 320 and bounds[3] == 304


func _request(row: Dictionary, role: String) -> Dictionary:
	var id: Variant = row.get("use_id")
	if not (id is int or id is float):
		return {}
	var expected: Dictionary = _rows.get(str(int(id)), {})
	var req: Dictionary = expected.get("request", {})
	if id != req.get("use_id") or req.get("role") != role or row.get("role") != role or row.get("source") != "NP" \
			or row.get("scene") != req.get("scene") or row.get("site") != req.get("site") \
			or row.get("asset_key") != req.get("asset_key") or row.get("node") != req.get("node") \
			or row.get("canonical_id") != expected.get("canonical_id"):
		return {}
	var size: Array = row.get("geometry", {}).get("native_size", [])
	var original: Array = row.get("parts", [])
	if size.size() != 2 or size[0] != CANVAS.x or size[1] != CANVAS.y or original.size() != 1 \
			or original[0].get("sha256") != expected.get("original_png_sha256") \
			or original[0].get("image", {}).get("rgba8_sha256") != expected.get("original_rgba8_sha256"):
		return {}
	return expected


func _sheet(request: Dictionary) -> Texture2D:
	var key: String = request["recipe"]
	if _sheets.has(key):
		return Reuse.display(reuse_store,request.request.merged({"source":"NP"}),_sheets[key])
	var recipe: Dictionary = _recipes[key]
	var rect := _rect(recipe["rect"])
	if not FACE.encloses(rect) or not rect.has_area() or not _texture_part.is_valid():
		return null
	var master: Texture2D = _texture_part.call(recipe["master"])
	var expression: Texture2D = _texture_part.call(recipe["piece"])
	if master == null or master.get_size() != MASTER_SIZE or expression == null or expression.get_size() != rect.size:
		return null
	var exact_core := _rect(recipe["exact_core"])
	if not rect.encloses(exact_core) or not exact_core.has_area() or rect.position == exact_core.position or rect.end == exact_core.end:
		return null
	var visual_piece := _match_shared_border(master, expression, rect, exact_core)
	if visual_piece == null:
		return null
	var fragments: Array[Dictionary] = [{"texture": visual_piece, "rect": rect}]
	var render_fallback := _render_fallback.bind(master,visual_piece,Rect2i(rect))
	var sheet: Texture2D = Sheet.new(CANVAS, master, Rect2(Vector2.ZERO, MASTER_SIZE), fragments, render_fallback)
	_sheets[key] = sheet
	return Reuse.display(reuse_store,request.request.merged({"source":"NP"}),sheet)


static func _render_fallback(master: Texture2D, piece: Texture2D, patch: Rect2i) -> Texture2D:
	var canvas := master.get_image()
	var expression := piece.get_image()
	if canvas == null or expression == null:
		return null
	canvas.convert(Image.FORMAT_RGBA8)
	canvas.resize(CANVAS.x,CANVAS.y,Image.INTERPOLATE_BILINEAR)
	canvas.blit_rect(expression, Rect2i(Vector2i.ZERO, patch.size), patch.position)
	return ImageTexture.create_from_image(canvas)


static func _match_shared_border(master: Texture2D, expression: Texture2D, rect: Rect2, exact_core: Rect2) -> ImageTexture:
	# Every pixel where the two original assets differ is inside exact_core.
	# The common border compensates for the sampling difference at the transition only.
	var source := expression.get_image()
	var approved := master.get_image()
	if source == null or approved == null:
		return null
	source.convert(Image.FORMAT_RGBA8)
	var ratio := MASTER_SIZE / Vector2(CANVAS)
	for y in source.get_height():
		for x in source.get_width():
			var point := rect.position + Vector2(x, y)
			if exact_core.has_point(point):
				continue
			var wx := _edge_mix(point.x, rect.position.x, rect.end.x, exact_core.position.x, exact_core.end.x)
			var wy := _edge_mix(point.y, rect.position.y, rect.end.y, exact_core.position.y, exact_core.end.y)
			var uv := (point + Vector2(0.5, 0.5)) * ratio - Vector2(0.5, 0.5)
			source.set_pixel(x, y, _bilinear(approved, uv).lerp(source.get_pixel(x,y), minf(wx, wy)))
	return ImageTexture.create_from_image(source)


static func _edge_mix(p: float, start: float, end: float, core_start: float, core_end: float) -> float:
	if p < core_start:
		return smoothstep(start, core_start, p)
	if p >= core_end:
		return 1.0 - smoothstep(core_end - 1.0, end - 1.0, p)
	return 1.0


static func _bilinear(image: Image, uv: Vector2) -> Color:
	var top_left := Vector2i(uv.floor())
	var weight := uv - Vector2(top_left)
	var top := image.get_pixel(top_left.x, top_left.y).lerp(image.get_pixel(top_left.x + 1, top_left.y), weight.x)
	var bottom := image.get_pixel(top_left.x, top_left.y + 1).lerp(image.get_pixel(top_left.x + 1, top_left.y + 1), weight.x)
	return top.lerp(bottom, weight.y)


static func _rect(values: Array) -> Rect2:
	return Rect2(float(values[0]), float(values[1]), float(values[2]), float(values[3]))
