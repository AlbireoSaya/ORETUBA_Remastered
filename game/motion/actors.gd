extends Node
## A single story clock drives all admitted actors. No input, save mutations,
## audio playback, global viewport capture or speculative image loading.
const Motion := preload("res://motion/bridge.gd")
const Poses := preload("res://motion/actors/poses.gd")
const Identity := preload("res://motion/identity.gd")
const Art := preload("res://motion/asset_io.gd")
const Slot := preload("res://motion/actors/slot.gd")
const Hooks := preload("res://motion/actors/hooks.gd")
var _host: Node
var _enabled := false
var _paused := false
var _seeking := false
var _ambient := 1.0/24.0
var _actors := {}
var _holding := {}
var _sequence := 0


func setup(host: Node) -> void:
	_host = host
	set_process(false)


func configure(policy: Dictionary) -> void:
	_enabled = bool(policy.get("actors",false)) and policy.get("mode","static") != "static"
	_ambient = 1.0 / clampf(float(policy.get("ambient_hz",24)),6.0,60.0)
	if not _enabled:
		reset("disabled")


func set_paused(value: bool) -> void:
	_paused = value
	set_process(not value and (not _actors.is_empty() or not _holding.is_empty()))


func set_seeking(value: bool) -> void:
	_seeking = value
	if value:
		reset("seek")


func _exit_tree() -> void:
	reset("exit")


func _dispose(entry: Dictionary) -> void:
	var slot: Slot = entry.slot if is_instance_valid(entry.slot) else null
	if not is_instance_valid(slot):
		return
	slot.hide()
	if slot.is_inside_tree():
		slot.queue_free()
	else:
		slot.free()


func _unlink(index: int, keep: bool) -> void:
	var entry: Dictionary = _actors.get(index,{})
	if entry.is_empty():
		return
	_actors.erase(index)
	var node: CanvasItem = entry.node if is_instance_valid(entry.node) else null
	var slot: Slot = entry.slot if is_instance_valid(entry.slot) else null
	if is_instance_valid(node) and is_instance_valid(slot) and slot.get_parent() == node:
		node.self_modulate = entry.tint
		node.remove_child(slot)
		if keep and not _paused and not _seeking:
			var key: String = entry.track
			if _holding.has(key):
				_dispose(_holding[key])
			entry.node = null
			entry.asset = {}
			entry.texture = null
			_holding[key] = entry
			return
	_dispose(entry)


func retire(node: Node, keep := true) -> void:
	_unlink(node.get_instance_id(),keep)


func _flush() -> void:
	for entry: Dictionary in _holding.values():
		_dispose(entry)
	_holding.clear()


func reset(_reason: String) -> void:
	for index: int in _actors.keys():
		_unlink(index,false)
	_flush()
	_sequence = 0
	set_process(false)


func rebind() -> void:
	if not _enabled or _seeking or not is_inside_tree():
		return
	for node: Node in get_tree().get_nodes_in_group(Hooks.GROUP):
		if node is CanvasItem and not node.is_queued_for_deletion() and node.has_meta(Hooks.META):
			var link: Dictionary = node.get_meta(Hooks.META)
			var owner: Node = link.owner.get_ref()
			if owner and Motion.service(owner,"actors") == self:
				display(node,link)


func _bounds(node: CanvasItem) -> Rect2:
	if node is TextureRect:
		if node.stretch_mode == TextureRect.STRETCH_SCALE and not node.flip_h and not node.flip_v:
			return Rect2(Vector2.ZERO,node.size)
	elif node is Sprite2D:
		if not node.region_enabled and not node.flip_h and not node.flip_v and node.hframes == 1 and node.vframes == 1:
			return node.get_rect()
	return Rect2()


func _supported(node: CanvasItem, link: Dictionary) -> bool:
	if node.is_queued_for_deletion() or not node.is_inside_tree() or not node.get("texture") \
			or node.get("texture") != link.texture.get_ref() or node.use_parent_material:
		return false
	if node.material:
		if not node.material is ShaderMaterial or not link.clip or node.material.shader != link.clip.get_ref():
			return false
	return _bounds(node).has_area()


# Preserve animation phase only for a two-sided, pre-verified unique handoff.
func move_for_scene(node: CanvasItem, owner: Node, kind: String, next_key: String) -> void:
	var entry: Dictionary = _actors.get(node.get_instance_id(),{})
	if not entry.is_empty() and entry.link.owner.get_ref() == owner and entry.link.kind == kind:
		entry.track = "%s/%s/%s" % [owner.get_instance_id(),kind,next_key]


func display(node: CanvasItem, link: Dictionary, scene_cut := false) -> void:
	var index := node.get_instance_id()
	var owner: Node = link.owner.get_ref()
	if not owner or not _enabled or _seeking or not _supported(node,link):
		_unlink(index,false)
		return
	var context := Motion.story_context(owner)
	if context.is_empty() or not Art.available():
		_unlink(index,false)
		return
	var original := Identity._unpack(link.asset)
	if not original.is_empty() and (original.get("source") != context.get("source") \
			or original.get("scene") != context.get("scene")):
		_unlink(index,false)
		return
	# The previous request may still be waiting on a static-only page when
	# the supplemental package becomes available again (menu or quality).
	var held: Variant = node.get_node_or_null(Hooks.Pages.HOLD)
	if held != null:
		held.resume_service = weakref(self)
		return
	var source: Texture2D = node.get("texture")
	var entry: Dictionary = _actors.get(index,{})
	var track := "%s/%s/%s" % [owner.get_instance_id(),link.kind,link.key]
	if not entry.is_empty() and entry.track == track and entry.texture == source \
			and entry.asset == link.asset and entry.epoch == context.get("epoch") \
			and entry.scene == context.get("scene") and entry.origin == context.get("source"):
		entry.link = link
		entry.slot.place(node,_bounds(node),node.material)
		return
	var data := Poses.resolve(context,link.asset,Vector2i(source.get_size()))
	var id := str(data.get("id",""))
	var speaker := str(data.get("character_id",""))
	if id.is_empty() or speaker.is_empty() or data.get("face_only",false):
		_unlink(index,false)
		return
	var row := Identity.by_id(id)
	if not row.get("eligible",false) or row.get("id","") != id:
		_unlink(index,false)
		return
	if not entry.is_empty() and (entry.character != speaker or entry.track != track or entry.epoch != context.get("epoch") \
			or entry.origin != context.get("source") or entry.scene != context.get("scene")):
		_unlink(index,false)
		entry = {}
	if entry.is_empty() and _holding.has(track):
		var old: Dictionary = _holding[track]
		_holding.erase(track)
		if old.character == speaker and old.epoch == context.get("epoch") \
				and old.scene == context.get("scene") and old.origin == context.get("source"):
			entry = old
		else:
			_dispose(old)
	Hooks.Pages.cancel(node)
	if entry.is_empty():
		_sequence += 1
		var fresh := Slot.new()
		fresh.name = "MotionPortrait"
		fresh.phase = float((_sequence-1)*137%431)*0.01
		fresh.set_meta(&"_story_service",weakref(self))
		entry = {"slot":fresh,"track":track,"character":speaker,"lag":0.0,
			"epoch":context.get("epoch"),"origin":context.source,"scene":context.scene,"order":_sequence,"driven":false}
	var slot: Slot = entry.slot if is_instance_valid(entry.slot) else null
	if slot.get_parent() == null:
		entry.tint = node.self_modulate
		slot.set_meta(&"_story_tint",entry.tint)
		node.add_child(slot,false,Node.INTERNAL_MODE_BACK)
		slot.self_modulate = entry.tint
	entry.node = node
	entry.asset = link.asset
	entry.texture = source
	entry.link = link
	_actors[index] = entry
	if not data.has("body") or not data.has("facial"):
		var merged := Identity.profile(id).duplicate()
		merged.merge(data,true)
		data = merged
	if entry.lag > 0.0 and slot.is_ready_to_draw():
		slot.advance(float(entry.lag),0.0,0.0)
		entry.lag = 0.0
	if slot.requested() != id:
		entry.started = Engine.get_process_frames()
	# Physical publication may follow a fully elapsed two-page transition.
	# Never reveal the former drawing again at the end of that transfer.
	var published := Hooks.age(owner,str(link.key)) if link.kind in ["stage","otv"] else 0
	if scene_cut:
		published = maxi(published,150)
	slot.request(row,data,not slot.is_ready_to_draw(),{"source":source,"published_ms":published})
	if not slot.is_ready_to_draw():
		_unlink(index,false)
		return
	slot.place(node,_bounds(node),node.material)
	var invisible: Color = entry.tint
	invisible.a = 0.0
	node.self_modulate = invisible
	set_process(not _paused)


func _visible(entry: Dictionary) -> bool:
	var node: CanvasItem = entry.node if is_instance_valid(entry.node) else null
	if not is_instance_valid(node) or not node.is_visible_in_tree() or node.modulate.a <= 0.0:
		return false
	if entry.link.page:
		var page: CanvasItem = entry.link.page.get_ref()
		if not page or not page.is_visible_in_tree() or page.modulate.a <= 0.0:
			return false
	return true


func _process(delta: float) -> void:
	_flush()
	if _seeking or not _enabled or _paused:
		return
	if _actors.is_empty():
		set_process(false)
		return
	var current := Motion.story_context(_host)
	if current.is_empty():
		reset("blocked")
		return
	var voice: Variant = Motion.service(_host,"voice")
	var line: Dictionary = voice.snapshot() if voice != null else {}
	_advance_visible(delta,current,line)


func _advance_visible(delta: float, current: Dictionary, line: Dictionary) -> void:
	var speaker := str(line.get("character_id","")) if line.get("active",false) else ""
	var selected := -1
	var order := -1
	for index: int in _actors.keys():
		var entry: Dictionary = _actors[index]
		var node: CanvasItem = entry.node if is_instance_valid(entry.node) else null
		if not is_instance_valid(node) or not is_instance_valid(entry.slot) or not _supported(node,entry.link) \
				or current.get("epoch") != entry.epoch or current.get("source") != entry.origin \
				or current.get("scene") != entry.scene:
			_unlink(index,false)
			continue
		if entry.character == speaker and _visible(entry) and entry.order > order:
			selected = index
			order = entry.order
	for index: int in _actors:
		var entry: Dictionary = _actors[index]
		var slot: Slot = entry.slot if is_instance_valid(entry.slot) else null
		var active := index == selected
		var now: bool = active or entry.driven or slot.pending()
		entry.driven = active
		if not now and not _visible(entry):
			continue
		if entry.started != Engine.get_process_frames():
			entry.lag += delta
		if not now and entry.lag < _ambient:
			continue
		var node: CanvasItem = entry.node if is_instance_valid(entry.node) else null
		slot.place(node,_bounds(node),node.material)
		var mouth := clampf(float(line.get("mouth",0)),0,1) if active else 0.0
		var speech := clampf(float(line.get("speech",0)),0,1) if active else 0.0
		slot.advance(float(entry.lag),mouth,speech)
		entry.lag = 0.0


func active_count() -> int:
	if _paused or _seeking or not _enabled:
		return 0
	var count := 0
	for entry: Dictionary in _actors.values():
		if _visible(entry):
			count += 1
	return count


func snapshot() -> Dictionary:
	var lines := []
	for entry: Dictionary in _actors.values():
		if is_instance_valid(entry.slot) and _visible(entry):
			var data: Dictionary = entry.slot.snapshot()
			data.merge({"key":entry.link.key,"kind":entry.link.kind,"character_id":entry.character})
			lines.append(data)
	return {"enabled":_enabled,"paused":_paused,"seeking":_seeking,"count":lines.size(),"actors":lines}
