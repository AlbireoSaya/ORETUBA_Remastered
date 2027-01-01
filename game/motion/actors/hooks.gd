extends RefCounted
## Story stages continue owning their original texture, clip, visibility and layout.
## A binding holds only the presentation request and weak links to the actual node.
const Pages := preload("res://motion/actors/pages.gd")
const Motion := preload("res://motion/bridge.gd")
const META := &"_formal_portrait_request"
const GROUP := &"_formal_portrait_candidates"
const CHILD := ^"MotionPortrait"
const ROLES := {
	"OT":["portrait_set","portrait_pose"],"OTA":["portrait_image","foreground_image"],
	"OTR":["character_image"],"OTV":["character_pose","character_staged_pose"],
	"NP":["bustshot"],"Prelude":["character_image"]
}


static func _applicable(asset: Dictionary) -> bool:
	var q: Variant = asset.get("image_selection_request",asset.get("request",asset))
	if asset.has("source_bookmark_picture"):
		var record: Variant = asset.source_bookmark_picture
		q = record.get("request") if record is Dictionary else null
	if not q is Dictionary:
		return false
	if q.has("role"):
		return q.role in ROLES.get(q.get("source"),[])
	# Complete original descriptors and restored markers are checked by Identity.
	return asset.has("files") or asset.has("scoped_pc_portrait") or asset.has("np_original_expression_request")


static func offer(owner: Node, node: CanvasItem, asset: Dictionary, key: String,
		kind: String, clip: Shader = null, page: CanvasItem = null, scene_cut := false) -> void:
	if not is_instance_valid(node):
		return
	if asset.is_empty() or not _applicable(asset) or not node.get("texture") is Texture2D or not is_instance_valid(owner):
		drop(node,false)
		return
	var request := asset
	if asset.has("source_bookmark_picture"):
		request = {"source_bookmark_picture":asset.source_bookmark_picture}
	elif asset.has("texture"):
		request = asset.duplicate()
		request.erase("texture")
	var link := {"owner":weakref(owner),"key":key,"kind":kind,"asset":request.duplicate(true),
		"texture":weakref(node.get("texture")),"clip":weakref(clip) if clip else null,
		"page":weakref(page) if page else null}
	node.set_meta(META,link)
	if not node.is_in_group(GROUP):
		node.add_to_group(GROUP)
	var service: Variant = Motion.service(owner,"actors")
	if service != null:
		service.display(node,link,scene_cut)
	else:
		release(node,false)


static func release(node: Node, keep: bool) -> void:
	var child := node.get_node_or_null(CHILD)
	if child and child.has_meta(&"_story_service"):
		var service: Variant = child.get_meta(&"_story_service").get_ref()
		if service != null:
			service.retire(node,keep)


static func drop(node: Node, keep := true) -> void:
	Pages.cancel(node as CanvasItem)
	if not is_instance_valid(node) or not node.has_meta(META):
		return
	release(node,keep)
	node.remove_meta(META)
	if node.is_in_group(GROUP):
		node.remove_from_group(GROUP)


static func still(node: Node) -> Node:
	# A transition capture belongs to the native renderer and has no clock.
	var child := node.get_node_or_null(CHILD)
	if child:
		node.remove_child(child)
	var delayed := node.get_node_or_null(Pages.HOLD)
	var mirror := node.get_node_or_null(Pages.ECHO)
	for layer: Node in [delayed,mirror]:
		if layer:
			node.remove_child(layer)
	var copy := node.duplicate()
	for layer: Variant in [delayed,mirror]:
		if layer:
			node.add_child(layer,false,Node.INTERNAL_MODE_BACK)
			(copy as CanvasItem).self_modulate = layer.saved_tint
			layer.rewatch()
	if child:
		node.add_child(child,false,Node.INTERNAL_MODE_BACK)
	if child and child.has_meta(&"_story_tint"):
		(copy as CanvasItem).self_modulate = child.get_meta(&"_story_tint")
	if copy.has_meta(META):
		copy.remove_meta(META)
	if copy.is_in_group(GROUP):
		copy.remove_from_group(GROUP)
	return copy


static func age(owner: Node, key: String) -> int:
	var published: Variant = owner.get_meta(&"_portrait_publish_ms",{})
	if not published is Dictionary:
		return 0
	published = published.get(key,0)
	return maxi(int(published),0) if published is int or published is float else 0


static func retire_rows(rows: Dictionary, keep: bool) -> Dictionary:
	var old := {}
	for key: String in rows:
		var row: Dictionary = rows[key]
		if not is_instance_valid(row.node):
			continue
		if keep:
			old[key] = Pages.previous(row.node,row.asset)
		drop(row.node,keep)
	return old


static func publish_rows(owner: Node, rows: Dictionary, prior: Dictionary, kind: String,
		clip: Shader = null, page: CanvasItem = null, paired := false) -> void:
	var context := {}
	var checked := false
	for key: String in rows:
		var row: Dictionary = rows[key]
		offer(owner,row.node,row.asset,key,kind,clip,page)
		if prior.has(key) and not row.node.has_node(CHILD):
			var previous: Dictionary = prior[key]
			if previous.is_empty() or (previous.texture == row.node.texture and previous.asset == row.asset):
				continue
			if not checked:
				checked = true
				context = Motion.stock_context(owner)
			var change := Pages.mode(context,previous,row.node,row.asset)
			Pages.retain(context,previous,row.node,row.asset,change,age(owner,key),paired)


static func mirror_rows(owner: Node, old: Dictionary, rows: Dictionary) -> void:
	if old.is_empty() or rows.is_empty():
		return
	var context := Motion.stock_context(owner)
	if context.is_empty():
		return
	for key: String in old:
		var row: Dictionary = old[key]
		var current: Dictionary = rows.get(key,{})
		if current.is_empty() or not is_instance_valid(row.node) or not is_instance_valid(current.node):
			continue
		var change := Pages.mode(context,Pages.previous(row.node,row.asset),current.node,current.asset)
		if change in ["pose","expression"] or (change == "same" and current.node.has_node(CHILD) \
				and row.node.get_transform().is_equal_approx(current.node.get_transform())):
			Pages.cancel(row.node)
			Pages.mirror(row.node,current.node)


static func classify(owner: Node, old: Dictionary, current: CanvasItem, asset: Dictionary) -> String:
	return Pages.mode(Motion.stock_context(owner),old,current,asset)


static func close_page(root: Node, keep: bool) -> Dictionary:
	var cast := root.get_node_or_null("SourceCast")
	if cast != null:
		root = cast
	# Before rerender the logical page already contains the next request.
	# Identify the outgoing actors from their still attached physical links.
	var rows := {}
	for node: Node in root.get_children():
		if node is TextureRect and node.has_meta(META):
			var link: Dictionary = node.get_meta(META)
			if link.kind == "prelude":
				rows[link.key] = {"node":node,"asset":link.asset}
	return retire_rows(rows,keep)


# Only a unique actor on each of the two real pages can cross native slots.
# Do not infer identity from the filename, order, outfit, or screen position.
static func _scene_keys(context: Dictionary, rows: Dictionary) -> Dictionary:
	var keys := {}
	for key: String in rows:
		var row: Dictionary = rows[key]
		var node := row.get("node") as TextureRect
		if not is_instance_valid(node) or not node.texture or not node.is_inside_tree() or node.is_queued_for_deletion():
			return {}
		var data := Pages.Poses.resolve(context,row.asset,Vector2i(node.texture.get_size()))
		if data.is_empty():
			return {}
		var actor := str(data.actor_id)
		keys[actor] = "" if keys.has(actor) else key
	return keys


static func scene_pairs(context: Dictionary, old: Dictionary, incoming: Dictionary,
		crossed: bool) -> Dictionary:
	if context.is_empty() or old.is_empty() or incoming.is_empty():
		return {}
	var prior := _scene_keys(context,old)
	var present := _scene_keys(context,incoming)
	var result := {}
	for actor: String in prior:
		var before := str(prior[actor])
		var next := str(present.get(actor,""))
		if before.is_empty() or next.is_empty() or crossed != (before != next):
			continue
		var left: Dictionary = old[before]
		var right: Dictionary = incoming[next]
		if left.node.modulate.a<=0 or right.node.modulate.a<=0:
			continue
		var mode := Pages.Poses.pair(context,left.asset,Vector2i(left.node.texture.get_size()),
			right.asset,Vector2i(right.node.texture.get_size()))
		if mode == "pose":
			result[next]=[left.merged({"key":before}),right.merged({"key":next})]
	return result


static func scene_actor(owner: Node, pair: Array, kind: String, page: CanvasItem, after: bool) -> void:
	var actor: Dictionary = pair[1 if after else 0]
	var copy: Dictionary = pair[0 if after else 1]
	if not is_instance_valid(actor.node) or not is_instance_valid(copy.node):
		return
	Pages.cancel(actor.node)
	if after and copy.node.has_meta(META):
		var live: Variant = copy.node.get_node_or_null(CHILD)
		if live and live.has_meta(&"_story_service"):
			var service: Variant = live.get_meta(&"_story_service").get_ref()
			if service != null:
				service.move_for_scene(copy.node,owner,kind,actor.key)
	drop(copy.node,after)
	# Once the source transition has changed sides, hand the speaker and his
	# existing clock to the one active instance. Never restart a pose delay.
	offer(owner,actor.node,actor.asset,actor.key,kind,null,page,after)
	Pages.mirror(copy.node,actor.node)


static func release_scene(pairs: Dictionary) -> void:
	for pair: Array in pairs.values():
		for item: Dictionary in pair:
			if is_instance_valid(item.node):
				drop(item.node,false)
	pairs.clear()
