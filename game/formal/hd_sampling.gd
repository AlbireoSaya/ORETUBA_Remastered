extends RefCounted
## Non-blocking display copies for the eight small PC backgrounds. Never
## replace the source texture used by the stage, effects, slots or saves.
const Frame := preload("res://formal/hd_frame.gd")
const SERVICE := &"wingless_hd_backgrounds"
const PICK := &"wingless_hd_source"
const READY := &"wingless_hd_sample"
const SIZES := [Vector2i(800,600), Vector2i(800,1200), Vector2i(1200,600)]
var _pending := {}
var _work := -1
var _source := 0
var _last: WeakRef
var _image: Image
var _tree: SceneTree


static func request(node: TextureRect, enabled: bool) -> void:
	if DisplayServer.get_name() == "headless":
		return
	var texture := node.texture
	var wanted := enabled and texture is ImageTexture and Vector2i(texture.get_size()) in SIZES
	var key := texture.get_instance_id() if wanted else 0
	if node.get_meta(PICK, 0) == key:
		return
	node.set_meta(PICK, key)
	if node.has_meta(READY):
		node.remove_meta(READY)
		node.queue_redraw()
	if not wanted:
		return
	if node.is_inside_tree():
		_enqueue(node, key)
	else:
		node.tree_entered.connect(_enqueue.bind(node, key), CONNECT_ONE_SHOT)


static func _enqueue(node: TextureRect, key: int) -> void:
	if not _matches(node, key):
		return
	var window := node.get_window()
	if not window.has_meta(SERVICE):
		var owner := new()
		owner._tree = node.get_tree()
		window.set_meta(SERVICE, owner)
		window.tree_exiting.connect(owner._close, CONNECT_ONE_SHOT)
	var service = window.get_meta(SERVICE)
	# A front and a spare can share the same exact texture. Hold only a
	# weak reference, so dropping the last visible page releases its copy.
	if service._work < 0 and service._source == key and service._last != null:
		var drawn: Texture2D = service._last.get_ref()
		if drawn != null:
			_publish(node, drawn)
			return
	service._pending[node.get_instance_id()] = [weakref(node), key]
	if not node.get_tree().process_frame.is_connected(service._poll):
		node.get_tree().process_frame.connect(service._poll)


static func _matches(node: TextureRect, key: int) -> bool:
	return is_instance_valid(node) and node.is_inside_tree() and not node.is_queued_for_deletion() \
			and node.get_meta(PICK, 0) == key and node.texture != null and node.texture.get_instance_id() == key


func _poll() -> void:
	var done := 0
	var completed: Texture2D
	if _work >= 0:
		if not WorkerThreadPool.is_task_completed(_work):
			return
		done = _source
		if WorkerThreadPool.wait_for_task_completion(_work) == OK:
			completed = ImageTexture.create_from_image(_image)
			_last = weakref(completed)
		_image = null
		_work = -1
	var next: TextureRect
	for id in _pending.keys():
		var pair: Array = _pending[id]
		var node: TextureRect = pair[0].get_ref()
		var key: int = pair[1]
		if not _matches(node, key) or not Frame.is_wide(node):
			_pending.erase(id)
		elif key == done:
			_pending.erase(id)
			if completed != null:
				_publish(node, completed)
		elif next == null:
			next = node
	if next == null:
		_tree.process_frame.disconnect(_poll)
		return
	# One private CPU buffer at a time. A fast sequence replaces queued
	# requests from the same control. Never read a GPU object on the worker.
	_source = next.texture.get_instance_id()
	_last = null
	_image = next.texture.get_image()
	if _image != null and not _image.is_empty():
		var target := Vector2i((next.texture.get_size() * 2.4).round())
		_work = WorkerThreadPool.add_task(_image.resize.bind(target.x, target.y, Image.INTERPOLATE_LANCZOS),
				false, "Wingless background interpolation")
	if _work < 0:
		_pending.erase(next.get_instance_id())
		_image = null


static func _publish(node: TextureRect, picture: Texture2D) -> void:
	node.set_meta(READY, picture)
	var callback := _draw.bind(node)
	if not node.draw.is_connected(callback):
		node.draw.connect(callback)
	node.queue_redraw()
	var viewport := node.get_viewport()
	if viewport is SubViewport and viewport.render_target_update_mode == SubViewport.UPDATE_DISABLED:
		viewport.render_target_update_mode = SubViewport.UPDATE_ONCE


static func _draw(node: TextureRect) -> void:
	# Replace only the plain TextureRect draw command, once. Drawing a second
	# opaque copy on top would change alpha during fades. Native materials,
	# animation bindings, rotated views and temporarily replaced textures win.
	if not node.has_meta(READY) or node.material != null or node.has_meta(&"_formal_event_request") \
			or node.stretch_mode != TextureRect.STRETCH_SCALE or node.flip_h or node.flip_v \
			or not is_zero_approx(node.rotation) or not _matches(node, node.get_meta(PICK, 0)):
		return
	RenderingServer.canvas_item_clear(node.get_canvas_item())
	node.draw_texture_rect(node.get_meta(READY), Rect2(Vector2.ZERO, node.size), false)


func _close() -> void:
	if _tree.process_frame.is_connected(_poll):
		_tree.process_frame.disconnect(_poll)
	if _work >= 0:
		WorkerThreadPool.wait_for_task_completion(_work)
	_work = -1
	_image = null
	_pending.clear()
	_tree = null
