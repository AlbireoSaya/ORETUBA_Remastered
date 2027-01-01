extends RefCounted
## Optional higher-resolution still for an already verified gallery picture.
## Identity is the complete native RGBA canvas, never a filename or a
## neighbouring variant. No story state, new unlocks or additional media.
const Data := preload("res://fast/data.gd")
const Catalog := preload("res://formal/gallery_catalog.gd")
const LIBRARY := "0f17c30a466145d3c605b738487e63d7b6fdb126287b94b7cda88bf4103d861d"
const DIRECT := ["r09", "exact-prelude-full-canvas-r05", "exact-source-art-gap-r01",
		"same_original_effect_texture_logic_unchanged", "r10-reviewed-delta"]
var _root := ""
var _scenes := {}
var _visit := ""
var _files := {}


func _configure(folder: String) -> void:
	_root = folder
	_scenes.clear()
	_visit = ""
	_files.clear()
	var index: Variant = Data.document(folder.path_join("image-library/index.json"), LIBRARY)
	if index is Dictionary:
		for pin: Dictionary in index.scenes:
			_scenes[pin.source + ":" + pin.scene] = pin


func _scan(visit: String) -> void:
	# Keep one scene of file references. The actual textures belong only to
	# the visible picture. Thumbnail caching continues to use original art.
	_visit = visit
	_files.clear()
	var pin: Dictionary = _scenes[visit]
	var scene: Variant = Data.document(_root.path_join("image-library").path_join(pin.file), pin.sha256)
	if not scene is Dictionary or scene.source != pin.source or scene.scene != pin.scene:
		return
	for entry: Dictionary in scene.selections:
		if entry.get("status") != "admitted_rendition" or entry.get("selection_grade") != "selected_hd" \
				or entry.gate_policy.kind != "exact_original_dispatch" or entry.get("source_crop") != null:
			continue
		var picture: Dictionary = entry.rendition
		if picture.binding_provider not in DIRECT or picture.operation != "file" or picture.parts.size() != 1:
			continue
		var identity: Variant = entry.evidence.get("native_identity")
		var part: Dictionary = picture.parts[0]
		if not identity is String or part.role != "main":
			continue
		var sha: String = part.sha256
		if part.path != "objects/" + sha.left(2) + "/" + sha + ".png":
			continue
		var image := {"file":"image-library/" + part.path, "size":part.raster_size, "sha256":sha}
		# Fail closed if the same native picture maps to two different files.
		_files[identity] = image if _files.get(identity, image) == image else {}


func candidate(catalog: Catalog, row: Dictionary) -> Dictionary:
	var id: String = row.get("id", "")
	if row.get("kind") not in ["background", "cg", "cutin"] or not id.begins_with("picture:") \
			or catalog._by_id.get(id) != row:
		return {}
	if catalog._root != _root:
		_configure(catalog._root)
	var dimensions: Array = row.image.size
	var native := Vector2i(int(dimensions[0]), int(dimensions[1]))
	var identity := "rgba8:%dx%d:1:%s" % [native.x, native.y, id.get_slice(":", 2)]
	# Limit work per page turn. The release stores the matching artwork
	# in one of the first two visits. Additional visits are never guessed.
	for i in mini(2, row.visits.size()):
		var visit: String = row.visits[i]
		if not _scenes.has(visit) or visit.get_slice(":", 0) not in row.sources:
			continue
		if _visit != visit:
			_scan(visit)
		var image: Dictionary = _files.get(identity, {})
		if image.is_empty():
			continue
		var extent := Vector2i(int(image.size[0]), int(image.size[1]))
		if extent.x > native.x and extent.x * native.y == extent.y * native.x:
			return image
	return {}


func texture(catalog: Catalog, row: Dictionary, original: Texture2D, allowed: Callable) -> Texture2D:
	if original == null or not allowed.is_valid() or allowed.call(row) != true or not catalog.present(row):
		return null
	var image := candidate(catalog, row)
	# Use the same verified decoder, including packed art checks. A missing
	# or corrupt optional upgrade leaves the original viewer intact.
	if image.is_empty() or original.get_size() != Vector2(row.image.size[0], row.image.size[1]):
		return null
	return catalog.texture_for({"image":image})
