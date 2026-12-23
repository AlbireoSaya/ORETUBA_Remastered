extends Node
## A mesh may cover the currently authorized texture. It never owns the story
## node, changes its material, substitutes another drawing, or starts audio.
const Beat := preload("res://motion/events/beat.gd")
const Motion := preload("res://motion/bridge.gd")
const Hooks := preload("res://motion/events/hooks.gd")
const Media := preload("res://motion/asset_io.gd")
const Contract := preload("res://motion/events/contract.gd")
const DIR := "res://motion/events/"
const SKIN := "res://routes/eyes/skin.gdshaderinc"
const LIMIT := 4
static var _catalog_map: Dictionary = {}
static var _catalog_attempted := false
var _live := {}
var _links := {}
var _items := {}
var _ordinary_loaded := false
var _surface: Script
var _enabled := false
var _paused := false
var _seeking := false
var _period := 1.0 / 24.0
var _sample_lids := false
var _host: Node
var _elapsed := 0.0

func setup(host: Node) -> void:
	_host = host
	process_priority = 920
	set_process(false)

func configure(policy: Dictionary) -> void:
	_enabled = policy.get("events") == true and policy.get("mode") in ["low","standard","high"]
	_period = 1.0 / clampi(int(policy.get("ambient_hz",24)),12,30)
	_sample_lids = _enabled and policy.get("mode") in ["standard","high"]
	if not _enabled:
		reset("disabled")

func set_paused(value: bool) -> void:
	if _paused == value:
		return
	_paused = value
	for key: int in _live.keys():
		var record: Dictionary = _live[key]
		var node: Variant = record.node.get_ref()
		if not record.marker.is_empty() or not _same_view(node,record,not value):
			_drop(key)
			continue
		if value:
			var layer: Variant = record.layer.get_ref()
			if is_instance_valid(layer):
				layer.hide()
		elif not _open() or not _current(node,record):
			_drop(key)
	set_process(not value and not _live.is_empty())

static func _same_view(node: Variant, record: Dictionary, check_access: bool) -> bool:
	if not is_instance_valid(node) or not node.is_inside_tree() or node.is_queued_for_deletion() or not node.is_visible_in_tree():
		return false
	if not node is TextureRect or node.texture == null or node.texture.get_instance_id() != record.image:
		return false
	var verify: Callable = record.verify
	return verify.is_valid() and verify.call(check_access) == true

func set_seeking(value: bool) -> void:
	_seeking = value
	if value:
		reset("seek")

func _open() -> bool:
	return _enabled and not _paused and not _seeking and is_instance_valid(_host) and is_inside_tree()

func _exit_tree() -> void:
	reset("exit")

func reset(_reason: String) -> void:
	for key: int in _live.keys():
		_drop(key)
	set_process(false)
	if RenderingServer.frame_pre_draw.is_connected(_guard):
		RenderingServer.frame_pre_draw.disconnect(_guard)
	_elapsed = 0.0
	_surface = null
	_links = {}
	_items = {}
	_ordinary_loaded = false

func active_count() -> int:
	var count := 0
	if _open():
		for record: Dictionary in _live.values():
			var layer: Variant = record.layer.get_ref()
			if is_instance_valid(layer) and layer.is_visible_in_tree():
				count += 1
	return count

static func _file(path: String, digest: String) -> Dictionary:
	var file := FileAccess.open(path,FileAccess.READ)
	if file == null or file.get_length() <= 0 or file.get_length() > 1048576:
		return {}
	var bytes := file.get_buffer(file.get_length())
	var hash := HashingContext.new()
	if hash.start(HashingContext.HASH_SHA256) != OK or hash.update(bytes) != OK or hash.finish().hex_encode() != digest:
		return {}
	var loaded: Variant = JSON.parse_string(bytes.get_string_from_utf8())
	return loaded if loaded is Dictionary else {}

func _available() -> bool:
	if not _links.is_empty():
		return true
	var data := _file(DIR+"links.json",Contract.LINKS)
	if data.get("v") != 1 or not data.get("story") is Dictionary or not data.get("gallery") is Dictionary or not data.get("gallery_scope") is Dictionary:
		return false
	_links = data
	return true

func _prepare(id: String) -> bool:
	if _items.is_empty():
		var data := _file(DIR+"index.json",Contract.INDEX)
		if not data.get("items") is Dictionary:
			return false
		_items = data.items
	# New records describe geometry only. They own no image, file path or unlock.
	# The scene/album still has to provide the verified, live texture.
	var ordinary := id.begins_with("ordinary:")
	if ordinary and not _ordinary_loaded:
		if not Media.available():
			return false
		var appendix := _file(DIR+"lids.json",Contract.LIDS)
		if appendix.is_empty():
			return false
		for key: String in appendix:
			if not key.begins_with("ordinary:") or _items.has(key):
				return false
			var item: Variant = appendix[key]
			if not item is Dictionary or key != "ordinary:"+str(item.get("sha256","")):
				return false
		_items.merge(appendix,false)
		_ordinary_loaded = true
	var card: Dictionary = _items.get(id,{})
	if card.get("mode") != "motion":
		return false
	if ordinary:
		if not Media.available() or id != "ordinary:"+str(card.get("sha256","")):
			return false
		if card.has("legacy") and Media.digest_for(str(card.legacy)) != card.legacy_sha:
			return false
	elif card.get("sha256") != Media.digest_for(id):
		return false
	if _surface == null:
		if FileAccess.get_sha256(DIR+"surface.gd") != Contract.SURFACE \
				or FileAccess.get_sha256("res://fast/expressions.gd") != Contract.EXPRESSION \
				or FileAccess.get_sha256("res://fast/data.gd") != Contract.READER \
				or FileAccess.get_sha256("res://fast/integrity.gd") != Contract.DIGEST \
				or FileAccess.get_sha256(DIR+"paper.gdshader") != Contract.SHADER \
				or FileAccess.get_sha256(SKIN) != Contract.SKIN:
			return false
		_surface = load(DIR+"surface.gd") as Script
	return _surface != null and _surface.can_instantiate()

# A JSON integer can be exposed by Godot as a float. No text conversions,
# partial dictionary matches or rounding of site/use_id are allowed.
static func _same(a: Variant,b: Variant) -> bool:
	if a is int or a is float:
		return (b is int or b is float) and a == b
	if typeof(a) != typeof(b):
		return false
	if a is Dictionary:
		if a.size() != b.size():
			return false
		for k: String in a:
			if not b.has(k) or not _same(a[k],b[k]):
				return false
		return true
	if a is Array:
		if a.size() != b.size():
			return false
		for index: int in a.size():
			if not _same(a[index],b[index]):
				return false
		return true
	return a == b

static func _size_ok(tex: Texture2D, dims: Array) -> bool:
	return tex is ImageTexture and dims.size() == 2 and tex.get_width() == dims[0] and tex.get_height() == dims[1]

static func _scope(context: Dictionary,req: Dictionary) -> bool:
	return Motion.valid_reference(context) and context.source == req.get("source") and context.scene == req.get("scene")

func rebind() -> void:
	if not _open():
		return
	for node: Node in get_tree().get_nodes_in_group(Hooks.GROUP):
		if node is CanvasItem and Motion.service(node,"events") == self:
			observe(node,false)

func observe(node: CanvasItem, fresh: bool = true) -> void:
	if not _open() or not node.is_inside_tree() or not node.has_meta(Hooks.TAG):
		return
	var marker: Dictionary = node.get_meta(Hooks.TAG)
	var req: Dictionary = marker.request
	var ref := Motion.story_context(node)
	if not _scope(ref,req):
		return
	var tex: Texture2D = node.get("texture")
	if tex == null or marker.image != tex.get_instance_id() or not _available():
		return
	var entry: Dictionary
	if marker.has("prelude"):
		entry = _links.get("prelude",{}).get(marker.prelude,{})
		for field: String in ["source_sha256","raw_sha256","admission_index_sha256","processing_word"]:
			if not marker.has(field) or not entry.has(field) or not _same(marker[field],entry[field]):
				return
	else:
		entry = _links.story.get(str(int(req.use_id)),{})
	if entry.is_empty() or not _same(req,entry.request) or not _size_ok(tex,entry.size):
		return
	if tex.get_meta(Hooks.VERIFIED,"") != "sha256:"+entry.sha:
		return
	_watch(node,tex,entry,ref,marker)
	# Only the live OT canvas notices this fresh, approved background assignment.
	# Rebind, gallery and deferred promotion of back pages retain the original guard.
	if fresh and req.source=="OT" and req.role=="named_cg_or_overlay" and node is TextureRect:
		var key:=node.get_instance_id()
		if _live.has(key) and node.get_parent().get("_background")==node and _visible(node,marker):
			_stage_mesh.call_deferred(key,_live[key])

func _stage_mesh(key: int, record: Dictionary) -> void:
	# The message queue settles same-frame replacements before the canvas draw.
	# Records hold weak references, so clearing and reusing a node cannot revive it.
	if not _open() or not is_same(_live.get(key),record) or is_instance_valid(record.layer.get_ref()):
		return
	var node: TextureRect = record.node.get_ref()
	if not _current(node,record):
		_drop(key)
		return
	if node.get_parent().get("_background")!=node or not _visible(node,record.marker):
		return
	var layer:=_mount(node,record)
	if layer==null:
		_drop(key)
		return
	layer.scale=node.size/node.texture.get_size()
	# _guard remains connected and checks identity and final compositing every frame.

# Only the catalogue and viewer pass already entitled rows. Capability
# describes a signed drawing and is never a substitute for live access.
static func _gallery_entry(data: Dictionary, row: Dictionary) -> Dictionary:
	var key: Variant = row.get("id")
	if not key is String or row.size() != 8:
		return {}
	var entry: Dictionary = data.gallery.get(key,{})
	if entry.is_empty() or entry.kind != row.get("kind") or not _same(entry.image,row.get("image")):
		return {}
	var scope: Dictionary = data.gallery_scope.get(key,{})
	if scope.size() != 5:
		return {}
	for field: String in scope:
		if not _same(scope[field],row.get(field)):
			return {}
	return entry

static func gallery_capable(row: Dictionary) -> bool:
	if not _catalog_attempted:
		_catalog_attempted = true
		var data := _file(DIR+"links.json",Contract.LINKS)
		if data.get("v") != 1 or not data.get("gallery") is Dictionary or not data.get("gallery_scope") is Dictionary:
			return false
		_catalog_map = {"gallery":data.gallery,"gallery_scope":data.gallery_scope}
	return not _catalog_map.is_empty() and not _gallery_entry(_catalog_map,row).is_empty()

func gallery_state(node: TextureRect) -> String:
	if not is_instance_valid(node):
		return "inactive"
	var record: Dictionary = _live.get(node.get_instance_id(),{})
	if record.is_empty() or not record.marker.is_empty() or not _same_view(node,record,false):
		return "inactive"
	if _paused:
		return "paused"
	if not _open():
		return "inactive"
	var layer: Variant = record.layer.get_ref()
	if not is_instance_valid(layer):
		return "pending"
	return "playing" if layer.get_parent()==node and layer.is_visible_in_tree() else "paused"

func gallery_stop(node: TextureRect) -> void:
	if not is_instance_valid(node):
		return
	var key := node.get_instance_id()
	if _live.has(key) and _live[key].marker.is_empty():
		_drop(key)

func gallery(node: TextureRect, row: Dictionary, verify: Callable) -> void:
	# Discard before lookup, including when the next selection is static.
	gallery_stop(node)
	if not _open() or not is_instance_valid(node) or not node.is_inside_tree() or node.texture == null:
		return
	if not verify.is_valid() or verify.call(true) != true or not _available():
		return
	var entry := _gallery_entry(_links,row)
	if not entry.is_empty() and _size_ok(node.texture,entry.image.size):
		_watch(node,node.texture,entry,{},{},verify)

func _watch(node: CanvasItem, tex: Texture2D, entry: Dictionary, ref: Dictionary, marker: Dictionary, verify: Callable = Callable()) -> void:
	var key := node.get_instance_id()
	if _live.has(key):
		var prior: Dictionary = _live[key]
		if prior.image == tex.get_instance_id() and is_same(prior.marker,marker) and _current(node,prior):
			return
		_drop(key)
	if _live.size() >= LIMIT:
		return
	_live[key] = {"node":weakref(node),"layer":WeakRef.new(),"image":tex.get_instance_id(),
		"entry":entry,"marker":marker,"verify":verify,"epoch":ref.get("epoch"),"visit":ref.get("visit_id"),
		"time":0.0,"state":{} if entry.mode=="motion" else {"closure":0.0}}
	if not RenderingServer.frame_pre_draw.is_connected(_guard):
		RenderingServer.frame_pre_draw.connect(_guard)
	set_process(true)

func _drop(key: int) -> void:
	var record: Dictionary = _live[key]
	var node: Variant = record.node.get_ref()
	var layer: Variant = record.layer.get_ref()
	if is_instance_valid(node) and is_instance_valid(layer) and layer.get_parent()==node:
		Hooks.discard(node)
	_live.erase(key)

func _current(node: CanvasItem, record: Dictionary) -> bool:
	if not is_instance_valid(node) or not node.is_inside_tree() or node.is_queued_for_deletion():
		return false
	var tex: Texture2D = node.get("texture")
	if tex == null or tex.get_instance_id() != record.image or Motion.service(node,"events") != self:
		return false
	if record.marker.is_empty():
		return _same_view(node,record,false)
	if not is_same(node.get_meta(Hooks.TAG,{}),record.marker) or tex.get_meta(Hooks.VERIFIED,"")!="sha256:"+record.entry.sha:
		return false
	var ref := Motion.story_context(node)
	return _scope(ref,record.entry.request) and ref.get("epoch")==record.epoch and ref.get("visit_id")==record.visit

static func _visible(node: CanvasItem, marker: Dictionary) -> bool:
	if not node.is_visible_in_tree() or node.self_modulate != Color.WHITE or node.use_parent_material:
		return false
	# The source remains in place so capture and transition code can use it.
	# Suppress the overlay throughout alpha fades, clipping and non-neutral FX.
	var part: Node = node
	while part is CanvasItem:
		if part.modulate.a < 1.0:
			return false
		part = part.get_parent()
	if node is TextureRect and marker.has("prelude"):
		return Hooks.prelude_ready(node,marker)
	if node is Sprite2D:
		var check: Variant = marker.get("front")
		return (not node.region_enabled and not node.flip_h and not node.flip_v and node.hframes==1 and node.vframes==1
				and check is Callable and check.is_valid() and check.call()==true)
	return (node is TextureRect and node.material==null and not node.flip_h and not node.flip_v
			and node.stretch_mode==TextureRect.STRETCH_SCALE and node.size.x>0 and node.size.y>0)

func _mount(node: CanvasItem, record: Dictionary) -> Node2D:
	var entry: Dictionary = record.entry
	if not _prepare(entry.id):
		return null
	var layer: Variant = _surface.new()
	layer.name = "MotionEvent"
	node.add_child(layer,false,Node.INTERNAL_MODE_BACK)
	var card: Dictionary = _items[entry.id].duplicate(false)
	card.rect = entry.rect
	if record.marker.has("prelude") and entry.request.asset_key == "Prelude:PIC.LPK/miy55.elg":
		card.performance_scene = entry.request.scene
		card.concert_mono = entry.processing_word == 1
		record.concert_scene = card.performance_scene
	if entry.has("eye_bias"):
		card.eye_bias=entry.eye_bias
	var plate: Dictionary = entry.get("image",entry)
	card.display_sha = plate.get("sha",plate.get("sha256",""))
	card.fixed_expression = entry.mode=="breath" and record.state.get("closure",-1.0)==0.0
	layer.bind_art(card,node.get("texture"))
	if layer.details().mode != "dynamic":
		Hooks.discard(node)
		return null
	record.layer = weakref(layer)
	record.state.t = record.time
	if record.has("concert_scene"):
		record.state.concert_beat = Beat.sample(node,record.concert_scene)
	layer.apply_frame(record.state,-10.0)
	return layer

func _process(delta: float) -> void:
	var step := minf(delta,0.1)
	_elapsed += step
	var tick := _elapsed >= _period
	if tick:
		_elapsed = fmod(_elapsed,_period)
	for record: Dictionary in _live.values():
		var layer: Variant = record.layer.get_ref()
		if is_instance_valid(layer) and layer.visible:
			record.time += step
			if not tick:
				if _sample_lids and record.entry.mode=="motion" and not record.state.has("closure") and not record.state.get("original",false):
					layer.sample_lids(record.time)
				continue
			record.state.t = record.time
			if record.has("concert_scene"):
				record.state.concert_beat = Beat.sample(record.node.get_ref(),record.concert_scene)
			layer.apply_frame(record.state,-10.0)

func _guard() -> void:
	# Read the final state after stage tweens, window resize and viewer zoom.
	for key: int in _live.keys():
		var record: Dictionary = _live[key]
		var node: Variant = record.node.get_ref()
		if _paused:
			if not _same_view(node,record,false):
				_drop(key)
			continue
		if not _open() or not _current(node,record):
			_drop(key)
			continue
		var layer: Variant = record.layer.get_ref()
		if not _visible(node,record.marker):
			if is_instance_valid(layer):
				layer.hide()
			continue
		if not is_instance_valid(layer):
			layer = _mount(node,record)
			if layer == null:
				_drop(key)
				continue
		if node is TextureRect:
			layer.scale = node.size/node.texture.get_size()
		else:
			layer.position = node.get_rect().position
		layer.show()
	if _live.is_empty():
		set_process(false)
		RenderingServer.frame_pre_draw.disconnect(_guard)
