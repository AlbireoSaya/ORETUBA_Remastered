extends RefCounted
const Bitmap:=preload("res://fast/filters.gd")
## OTA character bitmap blur (75) and active-row cancellation (86).

const BLUR_RADII := [1, 2, 4]
const CACHE_LIMIT := 12
const WORK_BITMAP_CACHE_LIMIT := 8
const RETIRED := "actor_style_retired"

static var _blur_textures: Dictionary = {}
static var _work_bitmaps: Dictionary = {}


static func apply(pages: Array, front: int, pc: int, opcode: int, values: Array, catalog,
		complete_task: Callable) -> Dictionary:
	match opcode:
		75:
			return _apply_blur(pages, front, pc, values, catalog, complete_task)
		86:
			return _apply_cancel(pages, front, pc, values, complete_task)
	return _failure(pc, "ota_actor_style_opcode_unbound")


static func _apply_blur(pages: Array, front: int, pc: int, values: Array, catalog,
		complete_task: Callable) -> Dictionary:
	if (values.size() != 4 or not values[0] is int or values[0] not in range(5)
			or values[1] not in BLUR_RADII or values[2] not in [0, 1] or values[3] != null):
		return _failure(pc, "ota_actor_blur_arguments_unbound")
	var page: int = front if values[2] == 0 else 1 - front
	var slot: int = values[0]
	var key := str(slot)
	var rows: Dictionary = pages[page]["rows"].duplicate(true)
	var row: Dictionary = rows.get(key, {})
	var asset: Dictionary = row.get("asset", {})
	if asset.is_empty():
		return _success(pc, "source_empty_row", [])

	var already_blurred: bool = row.has("actor_blur_radius")
	if not already_blurred:
		var texture: Texture2D = original_bitmap(catalog, asset)
		if _blur_texture(texture, row.get("dimensions", []), values[1]) == null:
			return _failure(pc, "ota_actor_blur_native_bitmap_unbound")

	var dirty := [page]
	var peer_page := 1 - page
	var peer_rows: Dictionary = {}
	var bitmap_id: String = row.get("bitmap_identity", "")
	var peer: Dictionary = pages[peer_page]["rows"].get(key, {})
	if not bitmap_id.is_empty() and peer.get("bitmap_identity") == bitmap_id:
		# The other page keeps a copy of the unchanged original bitmap.
		peer_rows = pages[peer_page]["rows"].duplicate(true)
		peer = peer_rows[key]
		if not _retire(peer_rows, slot, peer, complete_task):
			return _failure(pc, "ota_actor_blur_peer_task_unbound")
		peer["bitmap_identity"] = "%s/copy-%d-%d" % [bitmap_id, pc, peer_page]
		dirty.append(peer_page)

	if not _retire(rows, slot, row, complete_task):
		return _failure(pc, "ota_actor_blur_task_unbound")
	if not already_blurred:
		row["actor_blur_radius"] = values[1]
		row["visible"] = true
	pages[page]["rows"] = rows
	if not peer_rows.is_empty():
		pages[peer_page]["rows"] = peer_rows
	return _success(pc, "retained_blur" if already_blurred else "applied_blur", dirty)


static func _apply_cancel(pages: Array, front: int, pc: int, values: Array,
		complete_task: Callable) -> Dictionary:
	if (values.size() != 3 or values[0] not in [null, 0, 1, 2, 3]
			or values[1] != null or values[2] != null):
		return _failure(pc, "ota_actor_cancel_arguments_unbound")
	var slot := 0 if values[0] == null else int(values[0])
	var source_rows: Dictionary = pages[front]["rows"]
	if not source_rows.has(str(slot)):
		return _success(pc, "source_empty_row", [])
	var rows := source_rows.duplicate(true)
	var row: Dictionary = rows[str(slot)]
	var active := row.has("job")
	if not _retire(rows, slot, row, complete_task):
		return _failure(pc, "ota_actor_cancel_task_unbound")
	pages[front]["rows"] = rows
	return _success(pc, "actor_terminal_key" if active else "actor_idle", [front] if active else [])


static func _retire(rows: Dictionary, slot: int, row: Dictionary, complete_task: Callable) -> bool:
	if row.has("job"):
		if not complete_task.is_valid() or not complete_task.call(rows, slot, row) or row.has("job"):
			return false
		row[RETIRED] = true
	row["dirty"] = false
	return true


static func release_tasks(pages: Array) -> void:
	for page: Dictionary in pages:
		for row: Dictionary in page["rows"].values():
			row.erase(RETIRED)


static func original_bitmap(catalog, asset: Dictionary) -> Texture2D:
	var typed: Texture2D = catalog.ota_ban_source_pixels(asset)
	if typed != null:
		return typed
	var native: Texture2D = catalog.pc_miy_source_pixels(asset)
	if native == null:
		native = catalog.pc_five_source_pixels(asset)
	if native != null:
		return native
	var source := asset.duplicate()
	source.erase("image_selection_request")
	var size: Variant = source.get("geometry", {}).get("native_size")
	var bitmap: Texture2D = catalog.texture(source)
	if bitmap != null and size is Array and size.size() == 2 \
			and bitmap.get_size() == Vector2(size[0], size[1]):
		return bitmap
	return _native_work_bitmap(catalog, asset, size)


static func _native_work_bitmap(catalog, asset: Dictionary, size: Variant) -> Texture2D:
	var request: Variant = asset.get("image_selection_request")
	if not request is Dictionary or request.get("source") != "OTA" \
			or request.get("role") != "foreground_image" or not size is Array or size.size() != 2 \
			or size[0] <= 0 or size[1] <= 0:
		return null
	var selected: Dictionary = catalog.picture_selection(request, {"original_site_admitted": true})
	var identity: String = selected.get("evidence", {}).get("native_identity", "")
	if (selected.get("selection_grade") != "selected_hd"
			or selected.get("gate_policy", {}).get("kind") != "exact_original_dispatch"
			or selected.get("source_crop") != null
			or not identity.begins_with("rgba8:%dx%d:1:" % [size[0], size[1]])):
		return null
	var rendition: Dictionary = selected.get("rendition", {})
	var target: String = rendition.get("target_id", "")
	if target.is_empty() or rendition.get("operation") not in ["file", "replace_rgba"]:
		return null
	var key := "%s/%s" % [target, identity]
	if _work_bitmaps.has(key):
		return _work_bitmaps[key]
	# Assemble the admitted expression before sampling its full logical ELG
	# rectangle. Only the VM bitmap operation uses this in-memory raster.
	var approved: Texture2D = catalog.picture_selection_texture(selected)
	if approved == null:
		return null
	var image := Bitmap.Art.pixels(approved)
	if image == null or image.is_empty() or (image.is_compressed() and image.decompress() != OK):
		return null
	var width := image.get_width()
	var height := image.get_height()
	if (width < size[0] or height < size[1]
			or absf(width * float(size[1]) - height * float(size[0])) > maxf(float(size[0]), float(size[1]))):
		return null
	image.convert(Image.FORMAT_RGBA8)
	image.resize(int(size[0]), int(size[1]), Image.INTERPOLATE_LANCZOS)
	var working := ImageTexture.create_from_image(image)
	_work_bitmaps[key] = working
	if _work_bitmaps.size() > WORK_BITMAP_CACHE_LIMIT:
		_work_bitmaps.erase(_work_bitmaps.keys()[0])
	return working


static func texture_for_row(source: Texture2D, row: Dictionary) -> Texture2D:
	if not row.has("actor_blur_radius"):
		return source
	return _blur_texture(source, row.get("dimensions", []), int(row["actor_blur_radius"]))


static func _blur_texture(source: Texture2D, dimensions: Array, radius: int) -> Texture2D:
	if (source == null or dimensions.size() != 2 or radius not in BLUR_RADII
			or source.get_width() != dimensions[0] or source.get_height() != dimensions[1]):
		return null
	var key := "%d/%d" % [source.get_instance_id(), radius]
	if _blur_textures.has(key):
		return _blur_textures[key]
	var image := Bitmap.Art.pixels(source)
	if image == null or image.is_empty() or (image.is_compressed() and image.decompress() != OK):
		return null
	image.convert(Image.FORMAT_RGBA8)
	var result := ImageTexture.create_from_image(blur_rgba8(image, radius))
	_blur_textures[key] = result
	if _blur_textures.size() > CACHE_LIMIT:
		_blur_textures.erase(_blur_textures.keys()[0])
	return result


static func blur_rgba8(source: Image, radius: int) -> Image:
	if radius>=0 and radius<=4:
		var accelerated:=Bitmap.render(source,7,radius)
		if accelerated!=null:return accelerated
	var width := source.get_width()
	var height := source.get_height()
	var raw := source.get_data()
	# Pack four channels in 16-bit lanes. Even a 9-by-9 window cannot
	# overflow a lane, allowing horizontal and vertical sliding sums.
	var horizontal := PackedInt64Array()
	horizontal.resize(width * height)
	for y in height:
		var start := y * width
		var total := 0
		for x in mini(width, radius + 1):
			total += _packed_pixel(raw, (start + x) * 4)
		for x in width:
			horizontal[start + x] = total
			if x >= radius:
				total -= _packed_pixel(raw, (start + x - radius) * 4)
			if x + radius + 1 < width:
				total += _packed_pixel(raw, (start + x + radius + 1) * 4)

	var reciprocal := PackedInt32Array()
	reciprocal.resize((radius * 2 + 1) ** 2 + 1)
	for count in range(1, reciprocal.size()):
		@warning_ignore("integer_division")
		reciprocal[count] = 65536 / count

	var output := PackedByteArray()
	output.resize(raw.size())
	for x in width:
		var used_x := mini(width, x + radius + 1) - maxi(0, x - radius)
		var total := 0
		for y in mini(height, radius + 1):
			total += horizontal[y * width + x]
		for y in height:
			var count := (mini(height, y + radius + 1) - maxi(0, y - radius)) * used_x
			var at := (y * width + x) * 4
			var round_bias := count >> 1
			for channel in 4:
				var sum := (total >> (16 * channel)) & 65535
				output[at + channel] = ((sum + round_bias) * reciprocal[count]) >> 16
			if y >= radius:
				total -= horizontal[(y - radius) * width + x]
			if y + radius + 1 < height:
				total += horizontal[(y + radius + 1) * width + x]
	return Image.create_from_data(width, height, false, Image.FORMAT_RGBA8, output)


static func _packed_pixel(raw: PackedByteArray, offset: int) -> int:
	return raw[offset] | (raw[offset + 1] << 16) | (raw[offset + 2] << 32) | (raw[offset + 3] << 48)


static func _success(pc: int, status: String, dirty: Array) -> Dictionary:
	return {"ok": true, "site": pc, "status": status, "dirty_pages": dirty}


static func _failure(pc: int, reason: String) -> Dictionary:
	return {"ok": false, "site": pc, "status": reason}
