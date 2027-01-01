extends SceneTree
## Exercise the real filters and texture uploads using a synthetic source.
## --large-portrait-cache uses the dimensions of a full-height OT actor.
const Catalog := preload("res://formal/presentation_catalog.gd")
const Pictures := preload("res://formal/unified_picture_store.gd")
const Art := preload("res://fast/art.gd")


class Samples extends Pictures:
	var source: ImageTexture
	var available := true

	func selection(request: Dictionary, _context: Dictionary = {}) -> Dictionary:
		return request

	func texture_for(_row: Dictionary) -> Texture2D:
		return source if available else null


var _catalog := Catalog.new()
var _pictures := Samples.new()


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	_catalog._pictures = _pictures
	_catalog.publish_prepared()
	var large := "--large-portrait-cache" in OS.get_cmdline_user_args()
	var size := Vector2i(1980, 3486) if large else Vector2i(29, 17)
	var sample := Image.create(size.x, size.y, false, Image.FORMAT_RGBA8)
	sample.fill(Color(0.25, 0.55, 0.7, 0.75))
	_pictures.source = ImageTexture.create_from_image(sample)
	Art.published(_pictures.source, sample)
	var ok := await _check(sample.get_data_size())
	Catalog.trim_active_cache()
	Art.release()
	print("Portrait cache ", "PASS" if ok else "FAIL")
	quit(0 if ok else 1)


func _render(id: int, word := 5, width := 660) -> Texture2D:
	_pictures.source.set_meta(Pictures.VERIFIED_RASTER_ID, "synthetic:" + str(id))
	return _catalog.texture({"image_selection_request":{"source":"OT", "asset_key":"sample"},
		"geometry":{"native_size":[width, 1162]}, "ot_portrait_effect_word":word})


func _check(bytes: int) -> bool:
	var capacity := mini(Catalog.MAX_TEXTURES, Catalog.MAX_TONE_BYTES / bytes)
	if capacity < 2:
		return false
	var count := maxi(20, capacity * 2 + 1)
	var samples: Array[WeakRef] = []
	var visible: Texture2D
	for index in count:
		var picture := _render(index)
		if picture == null or picture.get_size() != _pictures.source.get_size():
			return false
		if index == 0:
			visible = picture
		samples.append(weakref(picture))
		if index + 1 == capacity and _render(0) != visible:
			return false
		# The touch moved zero to the end. One must now be the oldest.
		if index == capacity and (samples[1].get_ref() != null or not _catalog._released.is_empty()):
			return false
		if _catalog._tone_bytes > Catalog.MAX_TONE_BYTES or _catalog._textures.size() > Catalog.MAX_TEXTURES:
			return false
		picture = null
		if index % 4 == 3:
			await process_frame
	var alive := samples.filter(func(item: WeakRef) -> bool: return item.get_ref() != null).size()
	print("TONES ", JSON.stringify({"uploads":count, "retained":_catalog._textures.size(),
		"bytes":_catalog._tone_bytes, "live":alive}))
	if alive != capacity + 1 or _catalog._tone_bytes != capacity * bytes or _catalog._released.size() != 1:
		return false
	# Even a live texture cannot satisfy a missing selection or a different
	# effect or native canvas. A matching page reuses the same object.
	_pictures.available = false
	if _render(0) != null:
		return false
	_pictures.available = true
	if _render(0) != visible or not _different(visible, _render(0, 6)) or not _different(visible, _render(0, 5, 661)):
		return false
	var input: Callable = visible.get_meta(&"_baked_portrait_input")
	if input.call() != _pictures.source:
		return false
	Catalog.trim_active_cache()
	if not _catalog._textures.is_empty() or not _catalog._released.is_empty() or _catalog._tone_bytes != 0:
		return false
	visible = null
	return samples.all(func(item: WeakRef) -> bool: return item.get_ref() == null)


func _different(visible: Texture2D, other: Texture2D) -> bool:
	return other != null and other != visible and other.get_size() == visible.get_size()
