extends RefCounted
## One disposable prediction. The worker never touches a node or a GPU resource.
## A ticket has no reference back to the stage. Only its owner can take it.
const IO := preload("res://motion/asset_io.gd")
const Body := preload("res://motion/actors/body.gd")
const MAX_BYTES := 3 * 1024 * 1024
const MAX_PIXELS := 2560 * 1440
static var _active: RefCounted

var _row: Dictionary
var _body: Dictionary
var _thread: Thread
var _loop: SceneTree
var _cancelled := Semaphore.new()
var _published := Semaphore.new()
var _ready: Dictionary = {}


func start(tree: SceneTree, row: Dictionary, body: Dictionary, bind_body: bool) -> bool:
	# A retiring gallery's single job must drain before another one can run.
	if _active:
		return false
	_row = row.duplicate(true)
	_body = body.duplicate(true)
	_thread = Thread.new()
	if _thread.start(_decode.bind(bind_body), Thread.PRIORITY_LOW) != OK:
		_thread = null
		return true
	_active = self
	_loop = tree
	_loop.process_frame.connect(_poll)
	_loop.root.tree_exiting.connect(_finish)
	return true


func _decode(bind_body: bool) -> void:
	# The authenticated archive also has imported textures. Their loader is
	# main-thread only, so never ask image() for one here.
	var rec := IO._record(_row)
	if rec.is_empty() or not str(rec[4]).is_empty() or int(rec[1]) > MAX_BYTES:
		return
	var size := Vector2i(int(rec[2]), int(rec[3]))
	if size.x <= 0 or size.y <= 0 or size.x * size.y > MAX_PIXELS \
			or not Body.accepts(_body, Vector2(size)) or _cancelled.try_wait():
		return
	# Bind first. A fast reversal can abandon this before opening the PNG.
	var rig := Body.new(_body) if bind_body else null
	if _cancelled.try_wait():
		return
	var image := IO.image(_row)
	if image and image.get_size() == size and not _cancelled.try_wait():
		_ready = {"image": image, "rig": rig}
		_published.post()


func take(row: Dictionary, body: Dictionary) -> Dictionary:
	# Never wait on input. Only this exact, immutable prediction is usable.
	if _row == row and _body == body and _published.try_wait():
		return _ready
	return {}


func cancel() -> void:
	_cancelled.post()


func _poll() -> void:
	if not _thread.is_alive():
		_finish()


func _finish() -> void:
	# Joined in the next idle frame, or once on application shutdown.
	_thread.wait_to_finish()
	_thread = null
	_loop.process_frame.disconnect(_poll)
	_loop.root.tree_exiting.disconnect(_finish)
	_loop = null
	_active = null
