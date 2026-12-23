extends RefCounted
## One small copy of a held Prelude front page. Never invokes stage dispatch.

const SCHEMA := "prelude-flow-front/1"
const NATIVE := Vector2i(800, 600)
const RASTER := Vector2i(192, 144)
const MAX_BYTES := 6144


static func capture(stage: Control, context: Dictionary, reference: Dictionary, printed_frame: int) -> Dictionary:
	if DisplayServer.get_name() == "headless" or Engine.get_frames_drawn() <= printed_frame \
			or not is_instance_valid(stage) or not stage.is_visible_in_tree():
		return {}
	if reference.get("source") != "Prelude" or context.get("scene") != reference.get("scene") \
			or context.get("step") != reference.get("step"):
		return {}
	var pages: Variant = stage.get("viewports")
	var display: Variant = stage.get("displays")
	var front: Variant = stage.get("front")
	if not pages is Array or not display is Array or pages.size() != 2 or display.size() != 2 or front not in [0, 1]:
		return {}
	var viewport: SubViewport = pages[int(front)]
	var surface: TextureRect = display[int(front)]
	if not is_instance_valid(viewport) or viewport.size != NATIVE or not is_instance_valid(surface) \
			or not surface.is_visible_in_tree() or surface.get_modulate().a < 1.0 or surface.material != null:
		return {}
	var texture := viewport.get_texture()
	if texture == null or surface.texture != texture:
		return {}
	var image := texture.get_image()
	if image == null or image.is_empty() or image.get_size() != NATIVE:
		return {}
	image.resize(RASTER.x, RASTER.y, Image.INTERPOLATE_LANCZOS)
	image.convert(Image.FORMAT_RGB8)
	var data := image.save_webp_to_buffer(true, 0.82)
	if data.size() > MAX_BYTES:
		data = image.save_webp_to_buffer(true, 0.56)
	if data.is_empty() or data.size() > MAX_BYTES:
		return {}
	var frame := {"schema": SCHEMA, "reference": reference.duplicate(false), "native": [NATIVE.x, NATIVE.y],
		"raster": [RASTER.x, RASTER.y], "source_sha256": context.get("source_sha256"),
		"record_sha256": context.get("raw_sha256"), "display_pc": context.get("pc"),
		"image_sha256": _digest(data), "image": data}
	frame["origin_binding"] = _origin_binding(frame)
	return frame if valid(frame, reference, context.get("source_sha256", "")) else {}


static func valid(frame: Variant, reference: Dictionary, expected_source_sha: String) -> bool:
	if not frame is Dictionary or frame.get("schema") != SCHEMA or frame.get("reference") != reference \
			or reference.get("source") != "Prelude" or not _hash_string(expected_source_sha) \
			or frame.get("source_sha256") != expected_source_sha or not _hash_string(frame.get("record_sha256")) \
			or not _hash_string(frame.get("image_sha256")) \
			or not frame.get("display_pc") is int or frame["display_pc"] < 0 \
			or frame.get("native") != [NATIVE.x, NATIVE.y] or frame.get("raster") != [RASTER.x, RASTER.y]:
		return false
	if not reference.get("step") is String or reference["step"].is_empty() \
			or frame.get("origin_binding") != _origin_binding(frame):
		return false
	var buffer: Variant = frame.get("image")
	return buffer is PackedByteArray and not buffer.is_empty() and buffer.size() <= MAX_BYTES \
		and frame.get("image_sha256") == _digest(buffer)


static func texture(frame: Dictionary) -> Texture2D:
	var image := Image.new()
	if image.load_webp_from_buffer(frame["image"]) != OK or image.get_size() != RASTER:
		return null
	return ImageTexture.create_from_image(image)


static func _hash_string(value: Variant) -> bool:
	if not value is String or value.length() != 64:
		return false
	for index in value.length():
		if not value[index] in "0123456789abcdef":
			return false
	return true


static func _origin_binding(frame: Dictionary) -> String:
	var reference: Dictionary = frame["reference"]
	# The held page already verified its source H455. In small chapters the
	# subtitle record ID points to the string operand, not the H455 PC.
	return _digest(JSON.stringify([reference.get("source"), reference.get("scene"), reference.get("step"),
		frame["source_sha256"], frame["display_pc"], frame["record_sha256"], frame["image_sha256"]]).to_utf8_buffer())


static func _digest(data: PackedByteArray) -> String:
	var hasher := HashingContext.new()
	hasher.start(HashingContext.HASH_SHA256)
	hasher.update(data)
	return hasher.finish().hex_encode()
