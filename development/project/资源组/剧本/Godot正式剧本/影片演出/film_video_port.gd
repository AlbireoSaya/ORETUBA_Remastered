extends VideoStreamPlayer

signal start_acknowledged(token: String, source_writes: Array)
signal resume_ready(token: String, continuation: Dictionary)
signal playback_held(token: String, message: String)

var _controller: RefCounted
var _token := ""
var _frame: Dictionary = {}
var _wait_fence: Dictionary = {}
var _observed_fence: Dictionary = {}
var _finish_reason := ""
var _started := false
var _parent_boundary_ack := false


func _ready() -> void:
	finished.connect(_natural_end)
	loop = false
	set_process(false)


func attach_film(controller: RefCounted, plan: Dictionary, frame: Dictionary, mp4_stream_factory := Callable()) -> bool:
	if not _token.is_empty() or plan.get("disposition") != "start" or plan.get("mode") == "native_credits":
		return false
	_controller = controller
	_token = plan["token"]
	_frame = frame.duplicate(true)
	_wait_fence = plan["playback"].get("wait_fence", {})
	var path: String = plan.get("resource_path", "")
	var film: VideoStream
	if plan.get("backend") == "mp4_plugin":
		if mp4_stream_factory.is_valid():
			film = mp4_stream_factory.call(path, plan) as VideoStream
		elif ResourceLoader.exists(path, "VideoStream"):
			film = ResourceLoader.load(path, "VideoStream") as VideoStream
	elif path.get_extension().to_lower() == "ogv" and FileAccess.file_exists(path):
		var theora := VideoStreamTheora.new()
		theora.file = path
		film = theora
	elif ResourceLoader.exists(path, "VideoStream"):
		film = ResourceLoader.load(path, "VideoStream") as VideoStream
	if film == null:
		playback_held.emit(_token, "Compatible VideoStream could not be loaded")
		return false
	stream = film
	play()
	if not is_playing():
		playback_held.emit(_token, "Video player did not start")
		return false
	set_process(true)
	return true


func _process(_delta: float) -> void:
	if _started or _token.is_empty() or not is_playing() or stream_position <= 0.0:
		return
	var texture := get_video_texture()
	if texture == null or texture.get_width() <= 0 or texture.get_height() <= 0:
		return
	var result: Dictionary = _controller.started(_token, _frame, true)
	if result.is_empty():
		set_process(false)
		playback_held.emit(_token, _controller.last_error)
		return
	_started = true
	set_process(false)
	start_acknowledged.emit(_token, result["writes"])


func reach_wait_fence(cursor: Dictionary) -> bool:
	if _token.is_empty() or _wait_fence.is_empty() or not _controller.same_cursor(cursor, _wait_fence):
		return false
	_observed_fence = cursor.duplicate(true)
	_maybe_return()
	return true


func acknowledge_parent_boundary() -> void:
	_parent_boundary_ack = true
	_maybe_return()


func try_skip(input: String, original_input_ack: bool) -> bool:
	if _token.is_empty() or not _finish_reason.is_empty():
		return false
	if not _controller.request_skip(_token, _frame, input, original_input_ack):
		return false
	_release("skipped")
	return true


func abandon() -> void:
	if _token.is_empty():
		return
	_controller.abandon(_token, _frame)
	stop()
	stream = null
	_clear()


func _natural_end() -> void:
	if not _token.is_empty() and _finish_reason.is_empty():
		_release("ended")


func _release(reason: String) -> void:
	stop()
	stream = null
	_finish_reason = reason
	_maybe_return()


func _maybe_return() -> void:
	if _token.is_empty() or _finish_reason.is_empty() or (not _wait_fence.is_empty() and _observed_fence.is_empty()):
		return
	var previous_token := _token
	var result: Dictionary = _controller.finish(_token, _frame, {"reason": _finish_reason,
		"released": true, "fence": _observed_fence, "original_parent_boundary_ack": _parent_boundary_ack})
	if result.is_empty():
		playback_held.emit(_token, _controller.last_error)
		return
	_clear()
	resume_ready.emit(previous_token, result)


func _clear() -> void:
	set_process(false)
	_token = ""
	_frame = {}
	_wait_fence = {}
	_observed_fence = {}
	_finish_reason = ""
	_started = false
	_parent_boundary_ack = false
	_controller = null
