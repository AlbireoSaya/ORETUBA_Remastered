extends RefCounted
## The two temporary source pages keep their own background, mask and clock.
## One ordinary stage track draws a verified actor on both sides of a cut.
## The physical page and its save descriptor remain owned by the story.
const Hooks := preload("res://motion/actors/hooks.gd")

var _pairs := {}
var _bindings := {}
var _origin := {}


func _attach(stage, row: Dictionary, key: String, immediate := false) -> bool:
	var node: TextureRect = row.node
	Hooks.offer(stage,node,row.asset,key,"stage",stage._canvas_clip_shader,null,immediate)
	var slot: Variant = node.get_node_or_null(Hooks.CHILD)
	if not slot or not slot.is_ready_to_draw():
		Hooks.drop(node,false)
		return false
	_bindings[key] = node
	return true


func _eligible(row: Dictionary, context: Dictionary) -> bool:
	if row.is_empty() or row.asset.has("aya06_tone"):
		return false
	var node: TextureRect = row.node
	return is_instance_valid(node) and node.texture != null and not Hooks.Pages.Poses.resolve(
		context,row.asset,Vector2i(node.texture.get_size())).is_empty()


func begin(stage, former: Dictionary, incoming: Dictionary, cuts: Dictionary) -> void:
	var context := Hooks.Motion.stock_context(stage)
	if context.get("source") != "OTR" or context != Hooks.Motion.story_context(stage):
		return
	if Hooks.Motion.service(stage,"actors") == null:
		return
	_origin = context
	var slots := former.duplicate()
	slots.merge(incoming)
	for raw: String in slots:
		var key := "0:" + raw
		var left: Dictionary = former.get(raw,{})
		var right: Dictionary = incoming.get(raw,{})
		var cut := cuts.has(key)
		if not left.is_empty() and not _eligible(left,context):
			continue
		if not right.is_empty():
			if cut:
				# The source has parked the old texture on both pages until
				# its 150 ms cut. Resolve the actual, still parked target.
				if right.asset.has("aya06_tone") or Hooks.Pages.Poses.resolve(
						context,right.asset,Vector2i(cuts[key][0].get_size())).is_empty():
					continue
			elif not _eligible(right,context):
				continue
		var pair := not left.is_empty() and not right.is_empty()
		if pair:
			if left.word != right.word or left.node.get_transform() != right.node.get_transform() or left.node.size != right.node.size:
				continue
			if not cut:
				var change := Hooks.Pages.mode(context,Hooks.Pages.previous(left.node,left.asset),right.node,right.asset)
				if change not in ["expression","same"]:
					continue
		if not left.is_empty():
			# A donor in screen space must be placed on the native page
			# before a pending pose can hold its preceding transform.
			var physical: TextureRect = stage._sprite_nodes.get(key)
			if is_instance_valid(physical) and physical.get_meta(Hooks.META,{}).get("asset") == left.asset:
				Hooks.release(physical,true)
			if not _attach(stage,left,key):
				continue
		if not cut and not right.is_empty():
			if pair:
				Hooks.drop(left.node,true)
				_bindings.erase(key)
			if not _attach(stage,right,key):
				continue
		if pair:
			var echo: TextureRect = right.node if cut else left.node
			Hooks.Pages.mirror(echo,_bindings[key])
			if not echo.has_node(Hooks.Pages.ECHO):
				Hooks.drop(_bindings[key],false)
				_bindings.erase(key)
				continue
			_pairs[key] = {"echo":echo,"incoming":right,"cut":cut}


func cut_to_target(stage) -> void:
	if _pairs.is_empty():
		return
	var now := Hooks.Motion.story_context(stage)
	for key: String in _pairs:
		var pair: Dictionary = _pairs[key]
		if not pair.cut:
			continue
		var node: TextureRect = _bindings[key]
		var valid := not now.is_empty()
		for field: String in ["source","scene","epoch","visit_id"]:
			if now.get(field) != _origin.get(field):
				valid = false
		var mirror: Variant = pair.echo.get_node_or_null(Hooks.Pages.ECHO)
		if not valid or not mirror or not _attach(stage,{"node":node,"asset":pair.incoming.asset},key,true):
			Hooks.Pages.cancel(pair.echo)
			Hooks.drop(node,false)
			_bindings.erase(key)
			continue
		mirror.refresh()


func release(commit: bool) -> void:
	for pair: Dictionary in _pairs.values():
		Hooks.Pages.cancel(pair.echo)
	for node: TextureRect in _bindings.values():
		Hooks.drop(node,commit)
	_pairs.clear()
	_bindings.clear()
	_origin = {}
