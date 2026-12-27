
extends RefCounted
const FastChecks:=preload("res://fast/checks.gd")
const Paint:=preload("res://fast/paint.gd")
const FastSound := preload("res://fast/sound.gd")
const FastArchive := preload("res://fast/archive.gd")
const FastData := preload("res://fast/data.gd")
const FastArt := preload("res://fast/art.gd")
const CreditStrip := preload("res://ports/credit_strip.gd")
const Reuse := preload("res://formal/portrait_reuse.gd")
## Picture identity and decoded texture ownership, independent of stage coordinates.

const INDEX_SCHEMA := "wingless-image-rendition-index/2"
const SCENE_SCHEMA := "wingless-image-rendition-scene/2"
const SCENES_LIMIT := 6
const INDEX_FILE := "index.json"
const DEFAULT_DIRECTORY := "image-library"
const CACHE_LIMIT := 20
const RETAINED_TEXTURE_BYTES := 96 * 1024 * 1024
const COMPOSITION_BASE_BYTES := 48 * 1024 * 1024
const VERIFIED_RASTER_ID := &"_wingless_verified_raster_id"
const SolidSource := preload("res://formal/solid_source_options.gd")
const OTVView := preload("res://formal/otv_shared_portrait_view.gd")
const PlatformView := preload("res://formal/platform_original_view.gd")
const CrossNameView := preload("res://formal/cross_name_original_view.gd")
const OpeningBackgrounds := preload("res://formal/ot_opening_background_decode.gd")

var _root := ""
var _scene_pins: Dictionary = {}
var _loaded_scenes: Dictionary = {}
var _scene_order: Array[String] = []
var _parts: Dictionary = {}
var _aliases: Dictionary = {}
var _scoped_hd_aliases: Dictionary = {}
var _platform_restore: Array = []
var _retired_portrait_recipes: Dictionary = {}
var _verified_files: Dictionary = {}
var _textures: Dictionary = {}
var _recent: Dictionary = {}
var _order: Array[String] = []
var _configured := false
var _index_sha := ""
var _composition_base: Image
var _composition_base_key := ""
var _composition_base_bytes := 0
var _evictions_since_weak_sweep := 0
var error := ""


func configure(data_root: String) -> void:
	_root = data_root.path_join(DEFAULT_DIRECTORY)
	var explicit := false
	for arg: String in OS.get_cmdline_user_args():
		if arg.begins_with("--image-library-root="):
			var path := arg.trim_prefix("--image-library-root=")
			if explicit or not path.is_absolute_path():
				error = "invalid_image_library_root"
				return
			explicit = true
			_root = path.simplify_path()
	var index := _root.path_join(INDEX_FILE)
	if not FastArchive.file_exists(index):
		if explicit:
			error = "image_selection_index_missing"
		return
	var packet := FastData.checked(index)
	var document: Variant = packet.get("value")
	if not document is Dictionary or document.get("schema") != INDEX_SCHEMA:
		error = "invalid_image_selection_index"
		return
	if not document.get("scenes") is Array:
		error = "invalid_image_selection_rows"
		return
	for row: Variant in document["scenes"]:
		if (not row is Dictionary or not row.get("source") is String or not row.get("scene") is String
				or not _relative_json(row.get("file")) or not _digest(row.get("sha256"))
				or not _integral(row.get("rows")) or row["rows"] < 0):
			error = "invalid_image_scene_pin"
			break
		var key := _scene_key(row["source"], row["scene"])
		if _scene_pins.has(key):
			error = "duplicate_image_scene_pin"
			break
		_scene_pins[key] = row
	for part: Variant in document.get("objects", []):
		if not _add_part(part):
			error = "inconsistent_image_object"
			break
	var alias_pin: Variant = document.get("restore_aliases")
	if alias_pin != null:
		var alias_doc := _read_pinned_json(alias_pin)
		if (alias_doc.get("schema") != "wingless-image-restore-aliases/2" or not alias_doc.get("aliases") is Array
				or not _integral(alias_pin.get("rows")) or int(alias_pin["rows"]) != alias_doc["aliases"].size()):
			error = "invalid_image_restore_pin"
		else:
			_add_aliases(alias_doc["aliases"])
			_add_aliases(alias_doc.get("pending_exact_scoped_aliases", []), true)
			_add_scoped_hd_aliases(alias_doc.get("scoped_hd_aliases", []))
	var platform_pin: Variant = document.get("r14_platform_view_restore")
	if platform_pin != null:
		var platform_doc := _read_pinned_json(platform_pin)
		if platform_doc.get("schema") != PlatformView.RESTORE_SCHEMA or not platform_doc.get("aliases") is Array \
				or platform_doc.get("works_only_after_verified_saved_source_and_visual_channel") != true:
			error = "invalid_platform_view_restore_pin"
		else:
			_platform_restore = platform_doc["aliases"]
	var portrait_pin: Variant = document.get("retired_portrait_recipes")
	if portrait_pin != null and error.is_empty():
		var portrait_doc := _read_pinned_json(portrait_pin)
		if (portrait_doc.get("schema") != "wingless-retired-portrait-recipes/1" or not portrait_doc.get("rows") is Array
				or not _integral(portrait_pin.get("rows")) or int(portrait_pin["rows"]) != portrait_doc["rows"].size()):
			error = "invalid_retired_portrait_recipe_index"
		else:
			for row: Variant in portrait_doc.rows:
				if not _add_retired_portrait_recipe(row):
					error = "invalid_retired_portrait_recipe"
					break
	if not error.is_empty():
		_retired_portrait_recipes.clear()
		_scene_pins.clear()
		_platform_restore.clear()
		_parts.clear()
		_aliases.clear()
		_scoped_hd_aliases.clear()
	else:
		_configured = true
		_index_sha = packet.sha


func _add_retired_portrait_recipe(row: Variant) -> bool:
	if not row is Dictionary or row.get("source") not in ["OT", "OTA", "OTR", "Prelude"]:
		return false
	var previous: Variant = row.get("previous")
	var current: Variant = row.get("current")
	if not _portrait_recipe_descriptor(previous) or not _portrait_recipe_descriptor(current):
		return false
	var old_geometry: Dictionary = previous.geometry
	var geometry: Dictionary = current.geometry
	if ((old_geometry.get("native_size") != geometry.get("native_size"))
			or old_geometry.get("native_origin") != geometry.get("native_origin")
			or previous.get("runtime_binding") != current.get("runtime_binding")):
		return false
	var base_sha := _recipe_part_sha(current.files.base)
	var patch_sha := _recipe_part_sha(current.files.patch)
	if (base_sha.is_empty() or patch_sha.is_empty() or not _parts.has(base_sha) or not _parts.has(patch_sha)
			or _parts[base_sha].raster_size != geometry.get("raster_size")):
		return false
	var rect: Array = geometry.patch_rect
	if [rect[2] - rect[0], rect[3] - rect[1]] != _parts[patch_sha].raster_size:
		return false
	var key := JSON.stringify([row.source, previous])
	if _retired_portrait_recipes.has(key):
		return false
	_retired_portrait_recipes[key] = current
	return true


func _portrait_recipe_descriptor(value: Variant) -> bool:
	if not value is Dictionary or value.get("operation") != "replace_rgba" or not value.get("files") is Dictionary:
		return false
	var geometry: Variant = value.get("geometry")
	var files: Dictionary = value.files
	if (files.size() != 2 or _recipe_part_sha(files.get("base")).is_empty()
			or _recipe_part_sha(files.get("patch")).is_empty() or not geometry is Dictionary
			or not _dimensions(geometry.get("raster_size"))):
		return false
	var box: Variant = geometry.get("patch_rect")
	if not box is Array or box.size() != 4:
		return false
	return (_coordinate_pair(box.slice(0, 2)) and _coordinate_pair(box.slice(2, 4))
		and box[0] >= 0 and box[1] >= 0 and box[0] < box[2] and box[1] < box[3]
		and box[2] <= geometry.raster_size[0] and box[3] <= geometry.raster_size[1])


static func _recipe_part_sha(value: Variant) -> String:
	if not value is String or not value.begins_with("res://media/") or not value.ends_with(".png"):
		return ""
	var hash: String = value.get_file().get_basename()
	return hash if _digest(hash) and value.get_base_dir().get_file() == hash.left(2) else ""


func restore_retired_portrait_recipe(asset: Dictionary, source: String) -> Dictionary:
	if status() != "active" or source.is_empty() or asset.has("image_selection_request"):
		return asset
	var previous := {"operation": asset.get("operation"), "geometry": asset.get("geometry"), 
		"files": asset.get("files"), "runtime_binding": asset.get("runtime_binding")}
	var current: Dictionary = _retired_portrait_recipes.get(JSON.stringify([source, previous]), {})
	if current.is_empty():
		return asset
	return asset.merged(current, true)


func status() -> String:
	if not error.is_empty():
		return "invalid"
	return "active" if _configured else "absent"


func index_sha256() -> String:
	return _index_sha if status() == "active" else ""


func _add_aliases(rows: Variant, scoped_only := false) -> void:
	if not rows is Array:
		error = "invalid_image_restore_table"
		return
	for row: Variant in rows:
		if (not row is Dictionary or not row.get("old_uri") is String
				or not _digest(row.get("old_sha256")) or not _digest(row.get("target_sha256"))
				or row.get("relation") not in ["byte_equal", "pixel_equal", "old_source_to_approved_hd"]
				or row.get("restore_scope", "") == ""):
			error = "invalid_image_restore_alias"
			return
		if scoped_only and (row["relation"] != "pixel_equal" or not _scoped_pixel_alias(row)):
			error = "invalid_scoped_image_restore_alias"
			return
		var key := JSON.stringify([row["old_uri"], row["old_sha256"], row.get("role", ""), row["relation"]])
		if _aliases.has(key) and _aliases[key] != row:
			error = "conflicting_image_restore_alias"
			return
		if not _add_part(row.get("target")) or row["target"].get("sha256") != row["target_sha256"]:
			error = "unbound_image_restore_object"
			return
		_aliases[key] = row


func _add_scoped_hd_aliases(rows: Variant) -> void:
	if not rows is Array:
		error = "invalid_scoped_hd_restore_table"
		return
	for row: Variant in rows:
		if (not row is Dictionary or not row.get("old_uri") is String or not _digest(row.get("old_sha256"))
				or row.get("relation") != "old_source_to_approved_hd"
				or row.get("evidence") != "fixed_original_pixels_and_exact_source_selection"
				or not row.get("restore_scope") is String or str(row["restore_scope"]).is_empty() or not _scoped_original_alias(row)
				or row.get("requires_current_original_selection_gate") != true
				or row.get("expected_original_gate") != {"kind": "exact_original_dispatch", "requires_original_gate": true}
				or not _digest(row.get("target_sha256"))
				or not _add_part(row.get("target")) or row["target"].get("sha256") != row["target_sha256"]):
			error = "invalid_scoped_hd_restore_alias"
			return
		var key := JSON.stringify([row["old_uri"], row["old_sha256"]])
		if _scoped_hd_aliases.has(key) and _scoped_hd_aliases[key] != row:
			error = "conflicting_scoped_hd_restore_alias"
			return
		_scoped_hd_aliases[key] = row


func has_scoped_hd_alias(uri: String, sha: String) -> bool:
	return _scoped_hd_aliases.has(JSON.stringify([uri, sha]))


func restore_scoped_hd(uri: String, sha: String, geometry: Dictionary, request: Dictionary, verified_snapshot_origin := false) -> Dictionary:
	if not verified_snapshot_origin:
		return {}
	var alias: Dictionary = _scoped_hd_aliases.get(JSON.stringify([uri, sha]), {})
	if alias.is_empty() or request_key(request) != request_key(alias["expected_request"]):
		return {}
	for field: String in ["native_origin", "native_size", "raster_size"]:
		if not _same_coordinates(geometry.get(field), alias["expected_snapshot_geometry"].get(field)):
			return {}
	# The saved fingerprint proves the retired original. The approved master
	# still has to be the current selected object for this exact original use.
	var current := selection(request, {"original_site_admitted": true})
	var parts: Array = current.get("rendition", {}).get("parts", [])
	if (current.get("status") != "admitted_rendition" or current.get("gate_policy") != alias.get("expected_original_gate")
			or current.get("rendition", {}).get("operation") != "file" or parts.size() != 1
			or parts[0].get("role") != "main" or parts[0].get("sha256") != alias["target_sha256"]):
		return {}
	var target := canonical_part(alias["target_sha256"])
	return target if not target.is_empty() and _single(target) != null else {}


func _scene_rows(source: String, scene: String) -> Dictionary:
	var key := _scene_key(source, scene)
	if not _scene_pins.has(key):
		return {}
	if _loaded_scenes.has(key):
		_scene_order.erase(key)
		_scene_order.append(key)
		return _loaded_scenes[key]
	var pin: Dictionary = _scene_pins[key]
	if (_pass!=null and _pass.key==key) or _ahead!=null:
		var accelerated:=_take_scene_index(key,pin)
		if not accelerated.is_empty():return _publish_scene(key,accelerated)
	var doc := _read_pinned_json(pin)
	if (doc.get("schema") != SCENE_SCHEMA or doc.get("source") != source
			or doc.get("scene") != scene or not doc.get("selections") is Array
			or doc["selections"].size() != int(pin["rows"])):
		error = "invalid_image_scene_data"
		return {}
	var calls := {}
	for row: Variant in doc["selections"]:
		if not row is Dictionary or not row.get("request") is Dictionary or not row.get("gate_policy") is Dictionary:
			error = "invalid_image_selection_row"
			return {}
		var request: Dictionary = row["request"]
		var request_id := request_key(request)
		if request_id.is_empty() or calls.has(request_id) or request.get("source") != source or request.get("scene") != scene:
			error = "duplicate_or_invalid_image_request"
			return {}
		calls[request_id] = row
		if row.get("status") not in ["admitted_rendition", "approved_original_only"]:
			continue
		var rendition: Variant = row.get("rendition")
		if not rendition is Dictionary or not rendition.get("parts") is Array:
			error = "invalid_image_rendition_parts"
			return {}
		for part: Variant in rendition["parts"]:
			if not _add_part(part):
				error = "inconsistent_image_object"
				return {}
	_index_calls(key, calls)
	return _publish_scene(key,calls)


func _publish_scene(key:String,calls:Dictionary)->Dictionary:
	_loaded_scenes[key] = calls
	_scene_order.append(key)
	if _scene_order.size() > SCENES_LIMIT:
		var evicted: String = _scene_order.pop_front()
		_loaded_scenes.erase(evicted)
		_asset_sites.erase(evicted)
		_ordered_calls.erase(evicted)
	return calls


func _read_pinned_json(pin: Variant) -> Dictionary:
	if not pin is Dictionary or not _relative_json(pin.get("file")) or not _digest(pin.get("sha256")):
		return {}
	var path := _root.path_join(pin["file"])
	var doc: Variant = FastData.document(path,pin["sha256"])
	return doc if doc is Dictionary else {}


static func _scene_key(source: String, scene: String) -> String:
	return JSON.stringify([source, scene])


static func _relative_json(value: Variant) -> bool:
	if not value is String or not value.ends_with(".json") or value.is_absolute_path() or '\\' in value or ':' in value:
		return false
	for part: String in value.split("/"):
		if part in ["", ".", ".."]:
			return false
	return true


func _add_part(part: Variant) -> bool:
	if not part is Dictionary or not _digest(part.get("sha256")) or not part.get("path") is String \
			or not _dimensions(part.get("raster_size")) or not _integral(part.get("bytes")):
		return false
	var identity: String = part["sha256"]
	var physical := {"sha256": identity, "path": part["path"], "bytes": part["bytes"], "raster_size": part["raster_size"]}
	if _parts.has(identity) and _parts[identity] != physical:
		return false
	_parts[identity] = physical
	return true


static func request_key(request: Dictionary) -> String:
	var source: Variant = request.get("source")
	var scene: Variant = request.get("scene")
	var asset_key: Variant = request.get("asset_key")
	var site: Variant = request.get("site")
	var use_id: Variant = request.get("use_id")
	var role: Variant = request.get("role")
	if (not source is String or source.is_empty() or not scene is String or scene.is_empty()
			or not asset_key is String or asset_key.is_empty() or not role is String or role.is_empty()):
		return ""
	var coordinate := _site_key(site)
	if coordinate.is_empty():
		return ""
	if use_id != null and (not _integral(use_id) or int(use_id) < 0):
		return ""
	return JSON.stringify([source, scene, coordinate, int(use_id) if use_id != null else null, asset_key, role])


static func _site_key(site: Variant) -> String:
	if site is String and not site.is_empty():return JSON.stringify(site)
	if site is Dictionary and not site.is_empty():
		return JSON.stringify(JSON.parse_string(JSON.stringify(site)))
	return JSON.stringify(int(site)) if _integral(site) and site >= 0 else ""


func exact_requests_at(source: String, scene: String, site: Variant, asset_key: String) -> Array[Dictionary]:
	var matches: Array[Dictionary] = []
	var coordinate := _site_key(site)
	if coordinate.is_empty() or asset_key.is_empty():
		return matches
	if _scene_rows(source, scene).is_empty():
		return matches
	var lookup: Dictionary = _asset_sites.get(_scene_key(source, scene), {})
	for request: Dictionary in lookup.get(asset_key, {}).get(coordinate, []):
		matches.append(request.duplicate(true))
	return matches


func selection_record(request: Dictionary) -> Dictionary:
	if not request.get("source") is String or not request.get("scene") is String:
		return {}
	return _scene_rows(request["source"], request["scene"]).get(request_key(request), {})


func selection(request: Dictionary, context: Dictionary = {}) -> Dictionary:
	var row := selection_record(request)
	if row.get("status") not in ["admitted_rendition", "approved_original_only"] or not row.get("rendition") is Dictionary:
		return {}
	if context.get("original_site_admitted") != true:
		return {}
	var policy: Dictionary = row.get("gate_policy", {})
	match policy.get("kind"):
		"exact_original_dispatch":
			var solid: bool = row["rendition"].get("binding_provider") == SolidSource.PROVIDER
			if (solid != row.has("solid_source_view") or (solid and not SolidSource.area(row).has_area())):
				return {}
			var platform: bool = row["rendition"].get("binding_provider") == PlatformView.PROVIDER
			if (platform or row.has("platform_native_view")) and not PlatformView.row_is_valid(row):
				return {}
			var cross_name: bool = row["rendition"].get("binding_provider") == CrossNameView.PROVIDER
			if (cross_name or row.has("cross_name_native_view")) and not CrossNameView.can_select(row, context):
				return {}
			if row.get("source_crop") != null or row["rendition"].get("binding_provider") == "r09-conditional":
				return {}
		"np_active_original_raster", "np_active_original_raster_zero_overlay":
			if (policy.get("requires_original_gate") != true or context.get("original_gate_accepted") != true
					or not _digest(policy.get("expected_rgba")) or policy.get("expected_active_key") != request.get("asset_key")
					or context.get("active_key") != policy.get("expected_active_key")
					or context.get("active_rgba") != policy.get("expected_rgba")
					or not row.get("source_crop") is Dictionary):
				return {}
			if policy["kind"] == "np_active_original_raster_zero_overlay":
				var selector: Variant = context.get("face_overlay_selector")
				if not _integral(selector) or selector != 0 or policy.get("expected_face_overlay_selector") != 0:
					return {}
		OTVView.GATE:
			if not OTVView.allows(row, context):
				return {}
		"ota_lr201_shared_native_crop":
			if policy.get("requires_original_gate") != true or not _ota_lr201_view_region(row).has_area():
				return {}
		"transparent_local_transform":
			if (policy.get("requires_original_gate") != true or context.get("no_explicit_rect") != true
					or context.get("no_hit_region_effect") != true or not _transparent_layout(row, context)):
				return {}
		_:
			return {}
	return row


# Remember only successful decodes, never GPU resources. A new preflight
# gets a fresh verified_paths map even for the same scene and save slot.
const PREFLIGHT_LIMIT := 256
var _preflight_decoded := {}


# A batch owns only its own jobs. No SceneTree or texture access in workers.
func preflight_workers() -> int:
	if not Thread.is_main_thread() or not _root.is_absolute_path() or _root.begins_with("res://") \
			or _root.begins_with("user://") or OS.has_feature("nothreads") or OS.get_processor_count() < 3:
		return 0
	var configured := int(ProjectSettings.get_setting("threading/worker_pool/max_threads", -1))
	return _preflight_worker_limit(OS.get_processor_count(), configured)


static func _preflight_worker_limit(cpu: int, configured: int) -> int:
	return 0 if cpu < 3 or configured in [0,1] else mini(2, cpu - 2)


func preflight_job(row: Dictionary) -> OpeningBackgrounds.Job:
	var rendition: Dictionary = row.get("rendition", {})
	if row.get("gate_policy", {}).get("kind") != "exact_original_dispatch" \
			or rendition.get("binding_provider") not in ["r09","exact-source-art-gap-r01"] \
			or rendition.get("operation") != "file" or row.has("platform_native_view") \
			or row.has("cross_name_native_view") or row.has("solid_source_view"):
		return null
	var parts: Variant = rendition.get("parts")
	if not parts is Array or parts.size() != 1 or not parts[0] is Dictionary or parts[0].get("role") != "main" \
			or _preflight_decoded.has(var_to_bytes([rendition, row.get("composition", {})])):
		return null
	var part: Dictionary = parts[0]
	var sha: Variant = part.get("sha256")
	if not _digest(sha) or not _dimensions(part.get("raster_size")) or not _integral(part.get("bytes")):
		return null
	var job := checkpoint_background_job(sha)
	if job == null and status() == "active" and _parts.has(sha) and int(part.bytes) >= 65536 and int(part.bytes) < OpeningBackgrounds.MIN_PNG_BYTES:
		var known: Dictionary = _parts[sha]
		if known.path == "objects/%s/%s.png" % [sha.left(2), sha] and int(known.bytes) == int(part.bytes) \
				and int(known.raster_size[0]) <= 4096 and int(known.raster_size[1]) <= 4096:
			job = PackedJob.new(_root.path_join(known.path), known)
	if job == null or job.path != _root.path_join(str(part.get("path", ""))) or job.bytes != int(part.bytes) \
			or job.raster != Vector2i(int(part.raster_size[0]), int(part.raster_size[1])):
		return null
	return job


# The owner thread alone touches these queues, checks, caches and textures.
# A worker owns one immutable path/pin and writes its private decoded Image.
# Each queued job is joined once before reading it or abandoning this scope.
class RasterWindow extends RefCounted:
	var batch: RestoreHints
	var fresh: FastChecks
	var planned:=false
	var workers := 0
	var queue: Array = []
	var ids: Array[int] = []
	var at := 0
	var raster_bytes := 0
	var file_bytes := 0

	var _owner: WeakRef

	func _leased() -> bool:
		var lease: RefCounted = _owner.get_ref() if _owner != null else null
		return lease != null and lease.permits(self)

	func close() -> void:
		if fresh!=null:
			fresh.close()
			fresh=null
		if batch!=null:
			batch.finish()
			batch=null
		workers = 0
		for task: int in ids:
			if task >= 0:
				WorkerThreadPool.wait_for_task_completion(task)
		ids.clear()
		queue.clear()
		raster_bytes = 0
		file_bytes = 0

	func _fill() -> void:
		if not _leased():
			close()
			return
		while ids.size() < workers and at + ids.size() < queue.size():
			var job: OpeningBackgrounds.Job = queue[at + ids.size()]
			var size := job.raster.x * job.raster.y * 4
			if raster_bytes + size > 48 * 1024 * 1024 or file_bytes + job.bytes > 24 * 1024 * 1024:
				break
			var task := WorkerThreadPool.add_task(job.decode, false, "Decode approved OT raster")
			if task < 0:
				close()
				return
			ids.append(task)
			raster_bytes += size
			file_bytes += job.bytes

	func prepare(sha: String) -> bool:
		if not _leased() or workers < 1 or at >= queue.size() or queue[at].sha != sha:
			close()
			return false
		_fill()
		if ids.is_empty():
			close()
			return false
		return true

	# Called only after normal path, permission, size and fresh SHA checks.
	func claim(sha: String) -> OpeningBackgrounds.Job:
		if ids.is_empty() or ids[0] < 0 or queue[at].sha != sha:
			close()
			return null
		var task: int = ids[0]
		var job: OpeningBackgrounds.Job = queue[at]
		var begin := Time.get_ticks_usec()
		var status := WorkerThreadPool.wait_for_task_completion(task)
		ids[0] = -1
		if status != OK or job.image == null:
			close()
			return null
		if Time.get_ticks_usec() - begin > 450000:
			close()
		return job

	# A warmed, failed or unexpected request must also drain its work.
	func advance(ok: bool) -> void:
		if not ok or ids.is_empty() or ids[0] >= 0:
			close()
			return
		var job: OpeningBackgrounds.Job = queue[at]
		raster_bytes -= job.raster.x * job.raster.y * 4
		file_bytes -= job.bytes
		queue[at] = null
		ids.pop_front()
		at += 1
		job = null
		if at >= queue.size():
			close()
		else:
			_fill()


# RefCounted destruction is not a cancellation protocol. A synchronous
# stack frame owns each queue. A caller may drop every one of its references
# and still cannot strand a task. No work can be issued outside invoke().
class RasterOwner extends RefCounted:
	var _open := false
	var _windows: Array[RasterWindow] = []

	func permits(window: RasterWindow) -> bool:
		return _open and _windows.has(window)

	func issue() -> RasterWindow:
		if not _open:
			return null
		var item := RasterWindow.new()
		item._owner = weakref(self)
		_windows.append(item)
		return item

	func cancel() -> void:
		_open = false
		for item: RasterWindow in _windows:
			item.close()
		_windows.clear()

	func invoke(operation: Callable) -> Variant:
		if _open or not operation.is_valid() or not Thread.is_main_thread():
			return null
		var pin: RasterOwner = self
		pin._open = true
		var answer: Variant = operation.call(pin)
		pin.cancel()
		return answer


func start_verification(scene:String,window:RasterWindow,checked:Dictionary)->void:
	if not window._leased() or window.fresh!=null:return
	var rows:Array=_ordered_calls.get(_scene_key("OT",scene),[])
	if rows.size()!=2:return
	window.fresh=FastChecks.new()
	window.fresh.begin(_root,rows[0],checked,window.workers)


func preflight_ot_selection(row: Dictionary, verified_paths: Dictionary, window: RasterWindow = null, fresh:FastChecks=null) -> bool:
	var rendition: Dictionary = row.get("rendition", {})
	if (row.get("gate_policy", {}).get("kind") != "exact_original_dispatch"
			or rendition.get("binding_provider") not in ["r09", "exact-source-art-gap-r01"]
			or rendition.get("operation") not in ["file", "replace_rgba"]
			or row.has("platform_native_view") or row.has("cross_name_native_view") or row.has("solid_source_view")):
		return texture_for(row) != null
	var parts: Variant = rendition.get("parts")
	if not parts is Array or parts.size() not in [1, 2]:
		return false
	for part: Variant in parts:
		if not part is Dictionary:
			return false
		var located := _locate_object(part, verified_paths,fresh)
		if located.is_empty():
			return false
		var path: String = located.path
		if not verified_paths.has(path):
			# The ordinary texture cache trusts a previous open. A saved
			# scene must also reject replaced files, even at the same size.
			if FastArt.source_sha(path) != located.sha256:
				return false
			verified_paths[path] = located.sha256
		elif verified_paths[path] != located.sha256:
			return false
	# Only immutable source parts that have just passed the live file
	# checks can use the original-pixel receipts. Keep the decode cache
	# separate; these items have not been uploaded to this device.
	if Paint.approved(_root,row,verified_paths):
		return true
	# Use the complete texture recipe, including native dimensions and
	# composition. Call-site identity and eligibility were checked upstream.
	var key := var_to_bytes([rendition, row.get("composition", {})])
	if _preflight_decoded.has(key):
		return true
	# Fail closed on the same checks above, even after a successful speculation.
	# A complete single-file hit is published via the existing main-thread path.
	var hold: Texture2D
	if window != null and parts.size() == 1 and rendition.get("operation") == "file" and parts[0].get("role") == "main":
		var job: OpeningBackgrounds.Job = window.claim(parts[0].sha256)
		if job != null and job.path == _root.path_join(parts[0].path) and job.bytes == int(parts[0].bytes) \
				and job.raster == Vector2i(int(parts[0].raster_size[0]), int(parts[0].raster_size[1])):
			var located := _locate_object(parts[0])
			if located.is_empty():
				return false
			hold = _single(located, job.image)
			if hold == null:
				return false
	# While checking a complete scene use the approved restore order.
	# Do not also speculate along the interactive reading cursor.
	var texture:=_texture_for(row) if row.get("request",{}).get("source")=="OT" else texture_for(row)
	if texture == null:
		return false
	if _preflight_decoded.size() >= PREFLIGHT_LIMIT:
		_preflight_decoded.erase(_preflight_decoded.keys()[0])
	_preflight_decoded[key] = true
	return true


func texture_for(selection_row: Dictionary) -> Texture2D:
	var prior := _texture_for(selection_row)
	if prior != null:
		_look_ahead(selection_row.get("request", {}))
	var request: Dictionary = selection_row.get("request",{})
	if request.get("source") == "OTV":
		return Reuse.display(self,request,prior)
	return prior


func _texture_for(selection_row: Dictionary) -> Texture2D:
	var rendition: Dictionary = selection_row.get("rendition", {})
	var parts: Variant = rendition.get("parts")
	if not parts is Array or parts.size() not in [1, 2]:
		return null
	var cross_name: bool = rendition.get("binding_provider") == CrossNameView.PROVIDER
	if (cross_name or selection_row.has("cross_name_native_view")) and not CrossNameView.valid_row(selection_row):
		return null
	var by_role := {}
	for part: Variant in parts:
		if not part is Dictionary or not part.get("role") is String or by_role.has(part["role"]):
			return null
		var located := _locate_object(part)
		if located.is_empty():
			return null
		by_role[part["role"]] = located
	var composition: Variant = rendition.get("composition", selection_row.get("composition", {}))
	var rect: Variant = composition.get("patch_rect") if composition is Dictionary else null
	var texture := part_texture(by_role, rendition.get("operation", ""), rect)
	if texture == null:
		return null
	if selection_row.get("rendition", {}).get("binding_provider") == SolidSource.PROVIDER:
		return _solid_source_view(texture, selection_row)
	if cross_name:
		var view := CrossNameView.region(selection_row)
		return _registered_image_view(texture, view, "r15_cross_name:" + str(rendition.target_id))
	if selection_row.has("platform_native_view"):
		return _atlas_platform_view(texture, selection_row["platform_native_view"])
	match selection_row.get("gate_policy", {}).get("kind"):
		OTVView.GATE:
			var cache_key := "otv_original_portrait_view:" + str(rendition.get("target_id", ""))
			if OTVView.has_local_parts(selection_row):
				if OTVView.local_rects(selection_row).size() < 2:
					return null
				cache_key += JSON.stringify(OTVView.local_parts(selection_row))
				var edge := _existing(cache_key)
				if edge != null:
					return edge
				var wrapped := OTVView.local_apply(texture, selection_row, _otv_local_texture)
				return _remember(cache_key, wrapped) if wrapped != null else null
			var cached := _existing(cache_key)
			if cached is AtlasTexture and cached.atlas == texture:
				return cached
			var view := OTVView.apply(texture, selection_row)
			return _remember(cache_key, view) if view != null else null
		"transparent_local_transform":
			return _transparent_view(texture, selection_row["coordinate_transform"])
		"ota_lr201_shared_native_crop":
			return _ota_lr201_atlas(texture, selection_row)
	return texture


func _atlas_platform_view(texture: Texture2D, view: Variant) -> Texture2D:
	var region := PlatformView.view_region(view)
	if not region.has_area() or texture.get_size() != Vector2(1936, 960):
		return null
	return _registered_image_view(texture, region, "r14_bg63_native_atlas:" + PlatformView.BG63_MASTER)


func _registered_image_view(texture: Texture2D, region: Rect2, key: String) -> Texture2D:
	var full := Rect2(Vector2.ZERO, texture.get_size())
	if region == full:
		return texture
	if not region.has_area() or not full.encloses(region):
		return null
	var cached := _existing(key)
	if cached is AtlasTexture and cached.atlas == texture and cached.region == region:
		return cached
	var atlas := AtlasTexture.new()
	atlas.atlas = texture
	atlas.region = region
	atlas.filter_clip = true
	return _remember(key, atlas)


func platform_snapshot_texture(asset: Dictionary, source: String, channel: String) -> Texture2D:
	for alias: Dictionary in _platform_restore:
		if not PlatformView.restore_match(alias, asset, source, channel):
			continue
		var part: Dictionary = alias.get("target", {})
		var target := canonical_part(part.get("sha256", ""))
		if target.is_empty() or part.get("bytes") != target.get("bytes") or part.get("raster_size") != target.get("raster_size"):
			return null
		var texture := _single(target)
		if texture == null or alias.get("replacement_view") == null:
			return texture
		return _atlas_platform_view(texture, alias.get("replacement_view"))
	return null


func _solid_source_view(texture: Texture2D, row: Dictionary) -> Texture2D:
	var region := SolidSource.area(row)
	if not region.has_area() or not Rect2(Vector2.ZERO, texture.get_size()).encloses(region):
		return null
	var key := "solid_native_259_570:" + str(row.solid_source_view.replacement_png_sha256)
	var cached := _existing(key)
	if cached is AtlasTexture and cached.atlas == texture and cached.region == region:
		return cached
	var atlas := AtlasTexture.new()
	atlas.atlas = texture
	atlas.region = region
	atlas.filter_clip = true
	return _remember(key, atlas)


static func _ota_lr201_view_region(row: Dictionary) -> Rect2:
	var request: Dictionary = row.get("request", {})
	if request.get("source") != "OTA" or request.get("role") not in ["foreground_image", "portrait_image"]:
		return Rect2()
	var key: Variant = request.get("asset_key")
	if not key in ["ota:chr.lpk:lr201.elg", "ota:chr.lpk:lr201a.elg", "ota:chr.lpk:lr201b.elg", "ota:chr.lpk:lr201c.elg"]:
		return Rect2()
	var rendition: Dictionary = row.get("rendition", {})
	var parts: Variant = rendition.get("parts")
	var crop: Variant = row.get("source_crop")
	if (rendition.get("operation") != "file" or not parts is Array or parts.size() != 1
			or not parts[0] is Dictionary or not crop is Dictionary):
		return Rect2()
	var part: Dictionary = parts[0]
	var size: Variant = part.get("raster_size")
	if (part.get("role") != "main" or part.get("sha256") != crop.get("parent_sha256") or not _dimensions(size)
			or crop.get("kind") != "ota_lr201_shared_native_crop" or crop.get("filter_clip") != true
			or not _same_coordinates(crop.get("native_full_size"), [536, 612])
			or not _same_coordinates(crop.get("native_child_size"), [536, 600])
			or not _same_coordinates(crop.get("full_origin"), [152, -5])
			or not _same_coordinates(crop.get("child_origin"), [152, 0])
			or not _same_coordinates(crop.get("original_crop_ltrb"), [0, 5, 536, 605])):
		return Rect2()
	var scale_y := float(size[1]) / 612.0
	if float(size[0]) / 536.0 != scale_y or scale_y < 2.0:
		return Rect2()
	var selected := Rect2(0, 5 * scale_y, size[0], 600 * scale_y)
	var declared: Variant = crop.get("atlas_region_xywh")
	if not declared is Array or declared.size() != 4:
		return Rect2()
	var exact := [selected.position.x, selected.position.y, selected.size.x, selected.size.y]
	for i: int in range(exact.size()):
		if (not (declared[i] is int or declared[i] is float)
				or not is_finite(float(declared[i])) or float(declared[i]) != exact[i]):
			return Rect2()
	return selected


func _ota_lr201_atlas(texture: Texture2D, row: Dictionary) -> Texture2D:
	var area := _ota_lr201_view_region(row)
	if not area.has_area() or not Rect2(Vector2.ZERO, texture.get_size()).encloses(area):
		return null
	var key := "ota_lr201_atlas:" + str(row.source_crop.parent_sha256)
	var cached := _existing(key)
	if cached is AtlasTexture and cached.atlas == texture and cached.region == area:
		return cached
	var atlas := AtlasTexture.new()
	atlas.atlas = texture
	atlas.region = area
	atlas.filter_clip = true
	return _remember(key, atlas)

func begin_part_checks(requests:Array) -> FastChecks:
	var batch:=FastChecks.new()
	var workers:=preflight_workers()
	if workers<=0 or requests.size()<4:return batch
	var candidates:=[]
	for query:Array in requests:
		var row:Dictionary=query[1]
		if row.is_empty():continue
		var parts:Variant=row.get("rendition",{}).get("parts")
		if not parts is Array or parts.is_empty():continue
		candidates.append_array(parts)
		if OTVView.has_local_parts(row) and OTVView.local_rects(row).size()>=2:
			candidates.append_array(OTVView.local_parts(row))
	batch.begin_parts(_root,candidates,_verified_files,workers)
	return batch


func selection_files_available(selection_row: Dictionary, batch:FastChecks=null) -> bool:
	var parts: Variant = selection_row.get("rendition", {}).get("parts")
	if not parts is Array or parts.is_empty():
		return false
	for part: Variant in parts:
		if not part is Dictionary or _locate_object(part,null,batch).is_empty():
			return false
	if OTVView.has_local_parts(selection_row):
		if OTVView.local_rects(selection_row).size() < 2:
			return false
		for local: Dictionary in OTVView.local_parts(selection_row):
			if _locate_object(local,null,batch).is_empty():
				return false
	return true


var _first_images:Dictionary={}


func start_opening_backgrounds(selections: Dictionary) -> Dictionary:
	var once:=_first_images
	_first_images={}
	return OpeningBackgrounds.start(_root,selections,once)


func opening_background_texture(selection_row: Dictionary, job: OpeningBackgrounds.Job) -> Texture2D:
	var part := OpeningBackgrounds.part_for(selection_row)
	if (part.get("sha256") != job.sha or part.get("bytes") != job.bytes
			or _root.path_join(part["path"]) != job.path or not FastArt.exists(job.path)):
		return null
	var image := job.decoded_image()
	if image == null:
		# The file may have become readable after the speculative decode.
		return texture_for(selection_row)
	_verified_files[job.path] = {"sha256": job.sha, "bytes": job.bytes}
	var verified := {"path": job.path, "identity": "sha256:" + job.sha, "raster_size": part["raster_size"]}
	# Keep the backing alive through the ordinary selection path, including any atlas view.
	var backing := _single(verified, image)
	return texture_for(selection_row) if backing != null else null


func checkpoint_background_job(sha: String) -> OpeningBackgrounds.Job:
	if status() != "active" or not _digest(sha):
		return null
	var part: Dictionary = _parts.get(sha, {})
	if part.get("path") != "objects/%s/%s.png" % [sha.left(2), sha]:
		return null
	var size: int = part.get("bytes", 0)
	var raster: Variant = part.get("raster_size")
	if size < OpeningBackgrounds.MIN_PNG_BYTES or size > OpeningBackgrounds.MAX_PNG_BYTES or not _dimensions(raster):
		return null
	if raster[0] > 4096 or raster[1] > 4096:
		return null
	return PackedJob.new(_root.path_join(part.path), part)


func materialize_checkpoint_background(part: Dictionary, job: OpeningBackgrounds.Job) -> Dictionary:
	if not Thread.is_main_thread() or job == null:
		return {}
	var verified := _locate_object(part)
	if (verified.get("path") != job.path or verified.get("sha256") != job.sha
			or verified.get("bytes") != job.bytes or Vector2i(verified.raster_size[0], verified.raster_size[1]) != job.raster
			or FastArt.source_sha(job.path) != job.sha):
		return {}
	var image := job.decoded_image()
	return {"texture": _single(verified, image) if image != null else null}


func _otv_local_texture(part: Dictionary) -> Texture2D:
	var located := _locate_object(part)
	if located.is_empty():
		return null
	return part_texture({"main": located}, "file")


static func _transparent_layout(row: Dictionary, context: Dictionary) -> bool:
	var transform: Variant = row.get("coordinate_transform")
	if not transform is Dictionary or not transform.get("source_canvas") is Dictionary:
		return false
	var canvas: Dictionary = transform["source_canvas"]
	var local: Variant = transform.get("local_transform")
	var visible: Variant = local.get("source_visible_rect_ltrb") if local is Dictionary else null
	return (local is Dictionary and local.get("kind") == "transparent_crop"
		and _dimensions(canvas.get("native_size")) and _coordinate_pair(canvas.get("native_origin"))
		and _coordinate_pair(local.get("master_to_source_translation")) and visible is Array and visible.size() == 4
		and _coordinate_pair(visible.slice(0, 2)) and _coordinate_pair(visible.slice(2, 4))
		and _same_coordinates(context.get("native_origin"), canvas["native_origin"])
		and _same_coordinates(context.get("native_size"), canvas["native_size"]))


static func _transparent_view(texture: Texture2D, transform: Dictionary) -> Texture2D:
	var local: Dictionary = transform["local_transform"]
	var canvas: Array = transform["source_canvas"]["native_size"]
	var offset: Array = local["master_to_source_translation"]
	var visible: Array = local["source_visible_rect_ltrb"]
	var original := Vector2(canvas[0], canvas[1])
	var placement := Rect2(Vector2(offset[0], offset[1]), texture.get_size())
	if (not _same_coordinates(local.get("master_full_rect_ltrb"), [0, 0, placement.size.x, placement.size.y])
			or not _same_coordinates(visible, [placement.position.x, placement.position.y, placement.end.x, placement.end.y])
			or not Rect2(Vector2.ZERO, original).encloses(placement)):
		return null
	if placement.position == Vector2.ZERO and placement.size == original:
		return texture
	var view := AtlasTexture.new()
	view.atlas = texture
	view.region = Rect2(Vector2.ZERO, placement.size)
	view.margin = Rect2(placement.position, original - placement.size)
	view.filter_clip = true
	return view


func part_texture(parts: Dictionary, operation: String, rect: Variant = null) -> Texture2D:
	if operation == "file" and parts.size() == 1 and parts.has("main"):
		return _single(parts["main"])
	if operation in ["replace_rgba", "source_over"] and parts.size() == 2 and parts.has_all(["base", "patch"]):
		return _composed(parts["base"], parts["patch"], rect, operation)
	return null


func canonical_part(sha: String) -> Dictionary:
	return _locate_object(_parts.get(sha, {}))


func verified_source_part(relative: String, sha: String, byte_count: Variant, raster: Variant) -> Dictionary:
	if status() != "active":
		return {}
	return _locate_object({"path": relative, "sha256": sha, "bytes": byte_count, "raster_size": raster})


func verified_part(path: String, sha: String, byte_count: Variant, raster: Variant) -> Dictionary:
	if not _digest(sha):
		return {}
	var canonical := canonical_part(sha)
	if not canonical.is_empty():
		if (raster == null or _same_coordinates(canonical["raster_size"], raster)) and (byte_count == null or canonical["bytes"] == byte_count):
			return canonical
		return {}
	return _verified(path, sha, byte_count, raster) if raster == null or _dimensions(raster) else {}


func verified_texture(path: String, sha: String, byte_count: Variant, raster: Variant) -> Texture2D:
	var located := verified_part(path, sha, byte_count, raster)
	return _single(located) if not located.is_empty() else null


func legacy_texture(path: String, patch_path := "", rect: Variant = null, operation := "file") -> Texture2D:
	if path.is_empty():
		return null
	var base := _legacy_part(path)
	if operation == "file":
		return _single(base)
	if patch_path.is_empty() or operation not in ["replace_rgba", "source_over"]:
		return null
	return _composed(base, _legacy_part(patch_path), rect, operation)


func _legacy_part(path: String) -> Dictionary:
	var part := canonical_part(path.get_file().get_basename())
	if not part.is_empty() and part["path"] == path:
		return part
	return {"path": path, "identity": "file:" + path}


func restored_picture(old_uri: String, old_sha: String, role: String, geometry: Dictionary, relation: String,
		source := "", context: Dictionary = {}) -> Dictionary:
	if not _digest(old_sha):
		return {}
	var alias: Dictionary = _aliases.get(JSON.stringify([old_uri, old_sha, role, relation]), {})
	if alias.is_empty() and relation == "byte_equal":
		alias = _aliases.get(JSON.stringify([old_uri, old_sha, "", relation]), {})
	if alias.is_empty() or alias.get("evidence", "") == "":
		return {}
	var target := canonical_part(alias["target_sha256"])
	if target.is_empty():
		return {}
	match relation:
		"byte_equal":
			return target if target["sha256"] == old_sha and alias.get("restore_scope") == "exact_bytes" else {}
		"pixel_equal":
			if (not _scoped_pixel_alias(alias) or alias.get("source") != source
					or context.get("verified_snapshot_origin") != true or not context.get("request") is Dictionary
					or request_key(context["request"]) != request_key(alias["expected_request"])
					or not _same_coordinates(geometry.get("raster_size"), alias.get("old_raster_size"))
					or not _same_coordinates(target["raster_size"], alias.get("old_raster_size"))):
				return {}
			for field: String in ["native_origin", "native_size", "raster_size"]:
				if not _same_coordinates(geometry.get(field), alias["expected_snapshot_geometry"].get(field)):
					return {}
			var texture := _single(target)
			if texture == null:
				return {}
			var image := texture.get_image()
			image.convert(Image.FORMAT_RGBA8)
			var hash := HashingContext.new()
			hash.start(HashingContext.HASH_SHA256)
			hash.update(image.get_data())
			return target if hash.finish().hex_encode() == alias["rgba8_sha256"] else {}
		"old_source_to_approved_hd":
			return target if (
				alias.get("restore_scope") == "verified_natural_image_role_preserve_saved_logical_geometry"
				and alias.get("source") == source and not source.is_empty()
				and alias.get("expected_asset_key") == geometry.get("asset_key") and _dimensions(alias.get("old_native_size"))
				and _same_coordinates(alias.get("old_native_size"), geometry.get("native_size"))) else {}
	return {}


static func _scoped_pixel_alias(alias: Dictionary) -> bool:
	return _scoped_original_alias(alias) and _digest(alias.get("rgba8_sha256"))


static func _scoped_original_alias(alias: Dictionary) -> bool:
	var request: Variant = alias.get("expected_request")
	var geometry: Variant = alias.get("expected_snapshot_geometry")
	return (alias.get("requires_verified_snapshot_origin") == true and request is Dictionary
		and not request_key(request).is_empty() and request.get("source") == alias.get("source")
		and request.get("role") == alias.get("role") and geometry is Dictionary
		and _coordinate_pair(geometry.get("native_origin")) and _dimensions(geometry.get("native_size"))
		and _dimensions(geometry.get("raster_size"))
		and (alias.get("relation") != "old_source_to_approved_hd"
			or _digest(alias.get("original_rgba8_sha256_from_frozen_old_file"))))


func _locate_object(part: Dictionary, checked: Variant = null, fresh:FastChecks=null) -> Dictionary:
	var sha: Variant = part.get("sha256")
	var relative: Variant = part.get("path")
	var byte_count: Variant = part.get("bytes")
	var raster: Variant = part.get("raster_size")
	if not _digest(sha) or not relative is String or not _dimensions(raster):
		return {}
	if not _integral(byte_count) or int(byte_count) <= 0:
		return {}
	if relative != "objects/%s/%s.png" % [sha.left(2), sha]:
		return {}
	return _verified(_root.path_join(relative), sha, byte_count, raster, checked,fresh)


func _verified(path: String, sha: String, byte_count: Variant, raster: Variant, checked: Variant = null, fresh:FastChecks=null) -> Dictionary:
	if path.ends_with(".ogg") and FastSound.locate(path)>=0:
		if raster!=null or sha!=path.get_file().get_basename():return {}
		if not _verified_files.has(path):
			if FastSound.hash_file(path)!=sha:return {}
			_verified_files[path]={"sha256":sha,"bytes":FastSound.length(path)}
		var count:int=_verified_files[path]["bytes"]
		if count<=0 or (byte_count!=null and (not _integral(byte_count) or int(byte_count)!=count)):return {}
		return {"path":path,"identity":"sha256:"+sha,"sha256":sha,"bytes":count,"raster_size":raster}
	if path.is_empty() or not FastArt.exists(path):
		return {}
	var encoded := FastArt.info(path)
	if not encoded.is_empty():
		if sha != path.get_file().get_basename() or (byte_count != null and (not _integral(byte_count) or int(byte_count) != int(encoded[0]))):
			return {}
		if raster != null and (not _dimensions(raster) or int(raster[0]) != int(encoded[1]) or int(raster[1]) != int(encoded[2])):
			return {}
		if checked is Dictionary and not checked.has(path):
			# One fresh read verifies both the encoded part and its base.
			# A running prefetch or previous texture can never satisfy it.
			if fresh!=null:
				if not fresh.verified(path,encoded,checked):return {}
			elif not FastArt.verified(path,encoded,true):return {}
			checked[path]=sha
			_verified_files[path]={"sha256":sha,"bytes":int(encoded[0])}
		elif not _verified_files.has(path):
			if fresh!=null:
				if not fresh.verified(path,encoded,_verified_files,false):return {}
			elif not FastArt.verified(path, encoded):
				return {}
			_verified_files[path] = {"sha256": sha, "bytes": int(encoded[0])}
		return {"path":path, "identity":"sha256:" + sha, "sha256":sha, "bytes":int(encoded[0]), "raster_size":raster}
	if not FastArchive.file_exists(path):
		return {}
	if not _verified_files.has(path):
		var file := FileAccess.open(path, FileAccess.READ)
		if file == null:
			return {}
		var actual_length := file.get_length()
		file.close()
		if FastArchive.get_sha256(path) != sha:
			return {}
		_verified_files[path] = {"sha256": sha, "bytes": actual_length}
	var actual: Dictionary = _verified_files[path]
	if actual["sha256"] != sha or (byte_count != null and (not _integral(byte_count) or int(byte_count) != actual["bytes"])):
		return {}
	return {"path": path, "identity": "sha256:" + sha, "sha256": sha, "bytes": actual["bytes"], "raster_size": raster}


var _standby_owner:WeakRef

func _single(part: Dictionary, decoded: Image = null) -> Texture2D:
	var key: String = part["identity"]
	var hit := _existing(key)
	if hit != null:
		return hit if _right_raster(hit.get_size(), part.get("raster_size")) else null
	if decoded==null and _composition_base_key!=key and _standby_owner!=null and Thread.is_main_thread():
		var owner:Variant=_standby_owner.get_ref()
		if owner!=null:
			var prepared:ImageTexture=owner.claim(self,part)
			if prepared!=null:
				prepared.set_meta(VERIFIED_RASTER_ID,key)
				return _remember(key,prepared)
	var image := decoded
	if image == null:
		image = _composition_base if _composition_base_key == key else _decoded_part(part)
	if image == null or not _right_raster(image.get_size(), part.get("raster_size")):
		return null
	# The NP strip exceeds GL_MAX_TEXTURE_SIZE even on some recent devices.
	if OS.has_feature("mobile") and CreditStrip.matches(image.get_size()):
		var strip := CreditStrip.new()
		if not strip.upload(image):
			return null
		if key.begins_with("sha256:"):
			strip.set_meta(VERIFIED_RASTER_ID, key)
		return _remember(key, strip)
	var texture := ImageTexture.create_from_image(image)
	FastArt.published(texture,image,part.get("path",""))
	if key.begins_with("sha256:"):
		texture.set_meta(VERIFIED_RASTER_ID, key)
	return _remember(key, texture)


const OpeningCaptions:=preload("res://fast/caption_batch.gd")
var _opening_batch:OpeningCaptions


func start_caption_reads(directory:String)->bool:
	if _opening_batch!=null or not Thread.is_main_thread():return false
	var work:=OpeningCaptions.new()
	if not work.begin(directory):return false
	_opening_batch=work
	return true


func finish_caption_reads()->void:
	if _opening_batch!=null:
		_opening_batch.finish()
		_opening_batch=null


func _decoded_part(part: Dictionary) -> Image:
	if Thread.is_main_thread() and _opening_batch!=null:
		var prepared:=_opening_batch.verified_image(part)
		if prepared!=null:return prepared
	var image := _image(part["path"])
	if image == null or image.is_empty() or not _right_raster(image.get_size(), part.get("raster_size")):
		return null
	return image


func _composition_source(part: Dictionary) -> Image:
	var key: String = part["identity"]
	if _composition_base_key == key:
		return _composition_base if _right_raster(_composition_base.get_size(), part.get("raster_size")) else null
	_composition_base = null
	_composition_base_key = ""
	_composition_base_bytes = 0
	var storage: WeakRef = _textures.get(key)
	var published: Texture2D = storage.get_ref() as Texture2D if storage != null else null
	var image := FastArt.cached_image(part.get("path", ""))
	if image == null:
		image = published.get_image() if published != null else _decoded_part(part)
	if image == null or image.is_empty() or not _right_raster(image.get_size(), part.get("raster_size")):
		return null
	var bytes := image.get_width() * image.get_height() * 4
	if image.has_mipmaps():
		bytes = ceili(bytes * (4.0 / 3.0))
	if bytes <= COMPOSITION_BASE_BYTES:
		_composition_base = image
		_composition_base_key = key
		_composition_base_bytes = bytes
	return image


func _composed(base: Dictionary, patch: Dictionary, rect: Variant, operation: String) -> Texture2D:
	if not rect is Array or rect.size() != 4:
		return null
	for value: Variant in rect:
		if not _integral(value):
			return null
	var origin := Vector2i(rect[0], rect[1])
	var size := Vector2i(rect[2], rect[3]) - origin
	if (size.x <= 0 or size.y <= 0 or origin.x < 0 or origin.y < 0
			or not _right_raster(Vector2(size), patch.get("raster_size"))):
		return null
	var key := JSON.stringify([operation, base["identity"], patch["identity"], [int(rect[0]), int(rect[1]), int(rect[2]), int(rect[3])]])
	var hit := _existing(key)
	if hit != null:
		return hit if _right_raster(hit.get_size(), base.get("raster_size")) else null
	var source_image := _composition_source(base)
	var overlay := _decoded_part(patch)
	if (source_image == null or overlay == null or size != overlay.get_size()
			or not Rect2i(Vector2i.ZERO, source_image.get_size()).encloses(Rect2i(origin, size))):
		return null
	var target := source_image.duplicate() as Image if source_image == _composition_base else source_image
	target.convert(Image.FORMAT_RGBA8)
	overlay.convert(Image.FORMAT_RGBA8)
	var source := Rect2i(Vector2i.ZERO, size)
	if operation == "source_over":
		target.blend_rect(overlay, source, origin)
	else:
		target.blit_rect(overlay, source, origin)
	var texture := ImageTexture.create_from_image(target)
	FastArt.published(texture,target)
	if String(base["identity"]).begins_with("sha256:") and String(patch["identity"]).begins_with("sha256:"):
		texture.set_meta(VERIFIED_RASTER_ID, key)
	return _remember(key, texture)


func _image(path: String) -> Image:
	if path.begins_with("res://") and ResourceLoader.exists(path):
		var imported := ResourceLoader.load(path) as Texture2D
		if imported != null:
			return imported.get_image()
	return preload("res://fast/arrival.gd").decode(path)


func _existing(key: String) -> Texture2D:
	var storage: WeakRef = _textures.get(key)
	if storage == null:
		return null
	var texture := storage.get_ref() as Texture2D
	if texture == null:
		_textures.erase(key)
		return null
	return _remember(key, texture)


func _remember(key: String, texture: Texture2D) -> Texture2D:
	# Share the verified identity between measure and display. The stage
	# alone owns the roll so reset, skip and driver cleanup release it.
	if texture is CreditStrip:
		_textures[key] = weakref(texture)
		return texture
	_order.erase(key)
	_order.append(key)
	if _recent.get(key) == texture:
		return texture
	_textures[key] = weakref(texture)
	_recent[key] = texture
	while _order.size() > CACHE_LIMIT or _retained_texture_bytes() > RETAINED_TEXTURE_BYTES:
		_recent.erase(_order.pop_front())
		_evictions_since_weak_sweep += 1
	if _evictions_since_weak_sweep >= CACHE_LIMIT:
		_evictions_since_weak_sweep = 0
		# The stage owns visible textures, even after the recent cache drops them.
		for stale_key: String in _textures.keys():
			if _textures[stale_key].get_ref() == null:
				_textures.erase(stale_key)
	return texture


func trim_cache() -> void:
	# Discard only the strong cache references. The stage owns its visible
	# textures and _existing can still find them through the weak index.
	_recent.clear()
	_order.clear()
	_composition_base = null
	_composition_base_key = ""
	_composition_base_bytes = 0


func _retained_texture_bytes() -> int:
	var seen := {}
	var bytes := 0
	for texture: Texture2D in _recent.values():
		var backing := texture
		while backing is AtlasTexture:
			backing = backing.atlas
		if backing == null or seen.has(backing.get_instance_id()):
			continue
		seen[backing.get_instance_id()] = true
		bytes += backing.get_width() * backing.get_height() * 4
	return bytes


static func _right_raster(size: Vector2, expected: Variant) -> bool:
	return expected == null or (_dimensions(expected) and size == Vector2(expected[0], expected[1]))


static func _dimensions(value: Variant) -> bool:
	return _coordinate_pair(value) and value[0] > 0 and value[1] > 0


static func _coordinate_pair(value: Variant) -> bool:
	return value is Array and value.size() == 2 and _integral(value[0]) and _integral(value[1])


static func _same_coordinates(left: Variant, right: Variant) -> bool:
	if not left is Array or not right is Array or left.size() != right.size():
		return false
	for i: int in range(left.size()):
		if not _integral(left[i]) or not _integral(right[i]) or left[i] != right[i]:
			return false
	return true


static func _integral(value: Variant) -> bool:
	return (value is int or value is float) and is_finite(float(value)) and float(value) == floorf(float(value))


static func _digest(value: Variant) -> bool:
	return value is String and value.length() == 64 and value == value.to_lower() and value.is_valid_hex_number()



# Parallel work only sees validated file descriptors, never the player's
# cursor, branch state, live texture cache or permission checks.
class PackedJob extends OpeningBackgrounds.Job:
	func _init(file_path: String, part: Dictionary) -> void:
		super(file_path, part)

	func decode() -> void:
		var record := FastArt.info(path)
		if record.is_empty():
			super.decode()
			return
		if path.get_file().get_basename() != sha or int(record[0]) != bytes or Vector2i(record[1], record[2]) != raster:
			return
		image = preload("res://fast/arrival.gd").decode(path)


var _asset_sites := {}
var _ordered_calls := {}
var _anticipate := ""
var _anticipate_at := 0


static func _cursor_number(request: Dictionary) -> int:
	var site: Variant = request.get("site")
	if site is Dictionary:
		return int(site.get("pc", site.get("offset", 0)))
	if site is String:
		if site.begins_with("Task"):
			return int(site.get_slice(":", 0).trim_prefix("Task"))
		return int(site.get_slice(":", site.count(":")))
	return int(site)


func _index_calls(key: String, calls: Dictionary) -> void:
	var lookup := {}
	var ordered := []
	for id: String in calls:
		var row: Dictionary = calls[id]
		var request: Dictionary = row.request
		var points: Dictionary = lookup.get_or_add(request.asset_key, {})
		var list: Array = points.get_or_add(_site_key(request.site), [])
		list.append(request)
		if row.get("status") in ["admitted_rendition", "approved_original_only"] and row.get("rendition") is Dictionary:
			ordered.append([_cursor_number(request), id, row])
	_asset_sites[key] = lookup
	ordered.sort_custom(func(left, right): return left[0] < right[0] or (left[0] == right[0] and left[1] < right[1]))
	var positions := {}
	for i in ordered.size():
		positions[ordered[i][1]] = i
	_ordered_calls[key] = [ordered, positions]


func _look_ahead(request: Dictionary) -> void:
	if not Thread.is_main_thread() or request.is_empty() or request.get("scene") == "op.sob":
		return
	var key := _scene_key(request.get("source", ""), request.get("scene", ""))
	if not _ordered_calls.has(key):
		return
	var bundle: Array = _ordered_calls[key]
	var from: int = bundle[1].get(request_key(request), -1)
	if from < 0 or (key == _anticipate and from == _anticipate_at):
		return
	_anticipate = key
	_anticipate_at = from
	FastArt.poll()
	var ordered: Array = bundle[0]
	# Position the next visible portrait above disposable base sheets in
	# the existing LRU. Reverse traversal favours the closest cue.
	if not _textures.is_empty():
		for i in range(mini(from+6,ordered.size()-1),from,-1):
			var next:Dictionary=ordered[i][2]
			if next.request.get("role") not in ["portrait_set","portrait_pose","portrait_expression","portrait_image"]:continue
			for part:Dictionary in next.rendition.parts:
				var ref:WeakRef=_textures.get("sha256:"+part.sha256)
				if ref==null:continue
				var holder:Texture2D=ref.get_ref()
				if holder!=null and holder.get_width()*holder.get_height()>=1048576:
					FastArt.touch_picture(holder)
	var submitted := 0
	for i in range(from + 1, mini(from + 7, ordered.size())):
		var row: Dictionary = ordered[i][2]
		var spec: Dictionary = Reuse.SPECS.get(row.request.asset_key, {})
		if not spec.is_empty():
			# A still-live display view already owns its joined expression.
			# A new original is always revalidated by Reuse.display on use.
			var held:WeakRef=Reuse._live.get(row.request.asset_key)
			if held!=null and held.get_ref()!=null:spec={}
		for part: Dictionary in spec.get("parts", []):
			if part.get("packed", false):
				if preload("res://fast/arrival.gd").warm(Reuse.donor_path(_root,part.sha256)):
					submitted += 1
			elif _parts.has(part.sha256):
				if preload("res://fast/arrival.gd").warm(_root.path_join(_parts[part.sha256].path)):
					submitted += 1
		for part: Dictionary in row.rendition.parts:
			if part.get("bytes", 0) < 65536 or not _parts.has(part.sha256):
				continue
			var live: WeakRef = _textures.get("sha256:" + part.sha256)
			if live != null and live.get_ref() != null:
				continue
			if preload("res://fast/arrival.gd").warm(_root.path_join(_parts[part.sha256].path)):
				submitted += 1
		if submitted >= 2:
			return


# Inherited-scene verification already walks every permitted picture operation.
# Use the same ordered descriptors to issue CPU-only work ahead of the current
# request. Selection, fresh file authentication, composition and GPU upload stay
# in the original preflight call. Cancellation joins exactly this window's jobs.
class RestoreHints extends RefCounted:
	var paths:={}
	var order:Array=[]
	var owned:={}
	var at:=0
	var consumed:={}

	func start()->void:
		order=paths.keys()
		FastArt.poll()
		pump()

	func pump()->void:
		if not consumed.is_empty():
			for path:String in consumed.keys():
				var task:Variant=FastArt._running.get(path)
				if task==null or owned.get(path)!=task.id:
					consumed.erase(path)
				elif WorkerThreadPool.is_task_completed(task.id):
					FastArt._join(path,true)
					consumed.erase(path)
		while at<order.size():
			var path:String=order[at]
			if FastArt._resident.has(path) or FastArt._running.has(path):
				at+=1
				continue
			if not preload("res://fast/arrival.gd").warm(path,true):
				# Only defer for other outstanding work. A lone miss, such
				# as a low memory budget, must never block the rest.
				if not FastArt._running.is_empty():return
				at+=1
				continue
			owned[path]=FastArt._running[path].id
			at+=1

	func finish()->void:
		for path:String in owned:
			var task:Variant=FastArt._running.get(path)
			if task!=null and task.id==owned[path]:
				FastArt._join(path,false)
		owned.clear()
		paths.clear()
		consumed.clear()
		order.clear()


func _note_parts(row:Dictionary, plan:RestoreHints, reached:bool)->void:
	var rendition:Dictionary=row.get("rendition",{})
	if row.get("gate_policy",{}).get("kind")!="exact_original_dispatch" or rendition.get("binding_provider") not in ["r09","exact-source-art-gap-r01"] \
			or rendition.get("operation") not in ["file","replace_rgba"] or row.has("platform_native_view") or row.has("cross_name_native_view") or row.has("solid_source_view"):
		return
	var parts:Variant=rendition.get("parts")
	if not parts is Array or parts.size() not in [1,2]:return
	if not reached and _preflight_decoded.has(var_to_bytes([rendition,row.get("composition",{})])):return
	for piece:Variant in parts:
		if not piece is Dictionary:continue
		var key:Variant=piece.get("sha256")
		if not _digest(key) or not _parts.has(key):continue
		var known:Dictionary=_parts[key]
		if known.path!="objects/%s/%s.png"%[key.left(2),key] or piece.get("path")!=known.path:continue
		var path:=_root.path_join(known.path)
		if reached:
			if plan.owned.has(path) and FastArt._running.has(path):plan.consumed[path]=true
			continue
		if plan.paths.has(path) or plan.paths.size()>=128 or FastArt._resident.has(path) or preload("res://fast/arrival.gd").staged(path):continue
		var encoded:=FastArt.info(path)
		if encoded.is_empty() or (int(encoded[4])<24576 and encoded[6]=="") or int(encoded[0])!=int(known.bytes):continue
		if int(encoded[1])*int(encoded[2])*4 > (32 if FastArt._capture else 84)*FastArt.MIB:continue
		var live:WeakRef=_textures.get("sha256:"+key)
		if live!=null and live.get_ref()!=null:continue
		plan.paths[path]=true


# Rebuild a single picture index alongside the current script load. Never
# expose data to a subsequent restore, even on cancellation or invalid input.
class ScenePass extends RefCounted:
	var scratch:RefCounted
	var key:String
	var pin:Dictionary
	var job:=-1
	var ready:=false
	var adopted:=false

	func build()->void:
		ready=not scratch._scene_rows(pin.source,pin.scene).is_empty()

	func join()->void:
		if job<0:return
		if WorkerThreadPool.wait_for_task_completion(job)!=OK:ready=false
		job=-1

	func finish()->void:
		join()
		scratch=null
		ready=false


var _pass:ScenePass
var _ahead:WeakRef


func start_scene_index(ref:Variant)->ScenePass:
	if _pass!=null or not Thread.is_main_thread() or OS.get_processor_count()<4 or OS.has_feature("nothreads"):return null
	if not ref is Dictionary or not ref.get("source") is String or not ref.get("scene") is String:return null
	if ref.source not in ["OT","OTV","OTA","OTR","NP"]:return null
	var key:=_scene_key(ref.source,ref.scene)
	if _loaded_scenes.has(key) or not _scene_pins.has(key):return null
	var pin:Dictionary=_scene_pins[key]
	# Only known release files need a head start. A scene reference never
	# supplies a physical path, byte range, or a new trust decision.
	if not _integral(pin.get("rows")) or pin.rows<8 or not _relative_json(pin.get("file")):return null
	if pin.get("source")!=ref.source or pin.get("scene")!=ref.scene or not _digest(pin.get("sha256")):return null
	var absolute:=_root.path_join(pin.file)
	var split:=FastData._location(absolute)
	if split<=0 or not _root.is_absolute_path() or _root.begins_with("res://") or _root.begins_with("user://"):return null
	var record:Array=FastData._documents.get(absolute.substr(split+1),[])
	if record.size()!=7 or record[1]!=pin.sha256 or record[6]!=1 or record[4]>8*1048576 or FileAccess.file_exists(absolute):return null
	if not error.is_empty() or preload("res://fast/pressure.gd").headroom()<512*1048576:return null
	var work:=ScenePass.new()
	work.scratch=get_script().new()
	work.scratch._root=_root
	work.key=key
	work.pin=pin.duplicate(true)
	work.scratch._scene_pins[key]=work.pin
	work.job=WorkerThreadPool.add_task(work.build,true,"Current chapter picture index")
	if work.job<0:return null
	_pass=work
	return work


func finish_scene_index(work:ScenePass)->void:
	if work==null:return
	work.finish()
	if work==_pass:_pass=null
	if _ahead!=null and _ahead.get_ref()==work:_ahead=null


# A line read-ahead may finish long before the first visual cue. Lend only
# its completed private result. A chapter restore still has its own slot.
func offer_scene_index(work:ScenePass)->bool:
	if work==null or work!=_pass or work.job>=0 or not work.ready or work.adopted:return false
	if work.scratch==null or not work.scratch.error.is_empty() or not error.is_empty():return false
	if _loaded_scenes.has(work.key) or _scene_pins.get(work.key)!=work.pin:return false
	_pass=null
	_ahead=weakref(work)
	return true


func _take_scene_index(key:String,pin:Dictionary)->Dictionary:
	var lease:=_pass
	if lease==null or lease.key!=key:
		if _ahead==null:return {}
		lease=_ahead.get_ref() as ScenePass
		if lease==null or lease.key!=key or lease.job>=0:return {}
	lease.join()
	if not lease.ready or lease.pin!=pin or lease.adopted:return {}
	var scratch:=lease.scratch
	if scratch==null or scratch._root!=_root or not scratch.error.is_empty():return {}
	if not scratch._loaded_scenes.has(key) or not scratch._asset_sites.has(key) or not scratch._ordered_calls.has(key):return {}
	var absolute:=_root.path_join(pin.file)
	if FileAccess.file_exists(absolute) or FastData.document_sha(absolute)!=pin.sha256:return {}
	# The private store rejects internal conflicts already. Also reject any
	# disagreement with the parts known to the destination, before publishing.
	for sha:String in scratch._parts:
		if _parts.has(sha) and _parts[sha]!=scratch._parts[sha]:return {}
	_parts.merge(scratch._parts,true)
	_asset_sites[key]=scratch._asset_sites[key]
	_ordered_calls[key]=scratch._ordered_calls[key]
	lease.adopted=true
	return scratch._loaded_scenes[key]
