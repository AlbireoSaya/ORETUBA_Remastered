extends Node
## Main-thread service for the currently authorized title. One worker decodes
## one verified image at a time. The caller receives a complete set or nothing.
const Assets := preload("res://motion/asset_io.gd")
const GROUPS := {
	"asu21":["summer","summer_a","summer_b"], "asu20":["asuka"],
	"miy05":["miy05","miy05a"], "nar25":["nar25","nar25a"],
	"nar13":["nar13","nar13c","nar13b"], "kob28a":["kob28a","kob28"],
	"kob27":["kob27","kob27a"]
}
const SINGLE := ["ai_36a","ai_38","hiy09","hiy10a","mis74a","mis76","miy01","tl2_bg1"]


class ImageJob:
	extends RefCounted
	var request: Dictionary
	var decoded: Image
	var task := -1
	var ticket := -1
	var key := ""

	func run() -> void:
		decoded = Assets.decode(request)

	func done() -> bool:
		return WorkerThreadPool.is_task_completed(task)

	# A scene may leave while the worker is inside the PNG decoder. Keep only this
	# CPU job alive, never a Node, held texture, user state, or presentation callback.
	func retire(keep: RefCounted) -> void:
		if done():
			WorkerThreadPool.wait_for_task_completion(task)
			decoded = null
		elif Engine.get_main_loop() is SceneTree:
			var tree := Engine.get_main_loop() as SceneTree
			tree.process_frame.connect(retire.bind(keep),CONNECT_ONE_SHOT)


var _mode := "static"
var _scene := ""
var _paused := false
var _nonce := 0
var _ticket := -1
var _queue: Array = []
var _out: Dictionary = {}
var _job: ImageJob
var _decoded_count := 0
var _rejected := 0


func setup(_host: Node) -> void:
	set_process(false)


func configure(policy: Dictionary) -> void:
	var next_mode := str(policy.get("mode","static")) if policy.get("resources",true) == true else "static"
	if not Assets.LIMITS.has(next_mode):
		next_mode = "static"
	var next_scene := ""
	if next_mode != "static" and policy.get("title",false) == true:
		next_scene = str(policy.get("title_id",""))
	if next_mode != _mode or next_scene != _scene:
		_cancel()
		_mode = next_mode
		_scene = next_scene
	Assets.configure(_mode)


func available() -> bool:
	return Assets.available()


func set_paused(value: bool) -> void:
	_paused = value


func reset(_reason: String) -> void:
	_cancel()
	_mode = "static"
	_scene = ""
	Assets.clear()
	Assets.configure("static")
	_paused = false


func _exit_tree() -> void:
	reset("exit")
	if _job != null:
		_job.retire(_job)
		_job = null
	Assets.configure("static")


func _cancel() -> void:
	_ticket = -1
	_queue.clear()
	_out = {}
	set_process(_job != null)


func cancel_title(ticket: int) -> void:
	if ticket == _ticket:
		_cancel()


func _process(_delta: float) -> void:
	# Enabled only while retiring a cancelled job. No callbacks on the idle path.
	if _job == null or _job.ticket == _ticket:
		set_process(false)
		return
	if _job.done():
		WorkerThreadPool.wait_for_task_completion(_job.task)
		_job = null
		set_process(false)


func _allowed(paths: Array) -> bool:
	if _mode == "static" or _scene.is_empty() or paths.is_empty() or paths.size() > 3:
		return false
	var stems: Array = GROUPS.get(_scene,[])
	if _scene in SINGLE:
		stems = [_scene]
	if paths.size() != stems.size():
		return false
	var root := "res://art/" if _scene in ["asu20","asu21"] else "res://art/routes/"
	for stem in stems:
		if not paths.has(root+str(stem)+".png"):
			return false
	return true


func request_title(paths: Array) -> int:
	_cancel()
	if not _allowed(paths) or not available():
		return -1
	for path in paths:
		var desc := Assets.title_descriptor(str(path))
		if desc.is_empty():
			_cancel()
			return -1
		_queue.append([str(path),desc])
	_nonce += 1
	_ticket = _nonce
	return _ticket


func _reject() -> Dictionary:
	_rejected += 1
	_cancel()
	return {}


func poll_title(ticket: int) -> Variant:
	if ticket < 0 or ticket != _ticket or _mode == "static":
		return {}
	if _paused:
		return null
	if _job != null:
		if not _job.done():
			return null
		var result := WorkerThreadPool.wait_for_task_completion(_job.task)
		var previous := _job
		_job = null
		set_process(false)
		if previous.ticket == ticket:
			if result != OK or previous.decoded == null or previous.decoded.get_size() != previous.request["size"]:
				return _reject()
			# The caller owns these after handoff. Never keep an extra LRU pin on a title.
			var texture := ImageTexture.create_from_image(previous.decoded)
			previous.decoded = null
			if texture == null:
				return _reject()
			_out[previous.key] = texture
			_decoded_count += 1
	while not _queue.is_empty():
		var row: Array = _queue.pop_front()
		var borrowed := Assets._existing(row[1])
		if borrowed != null:
			_out[row[0]] = borrowed
			continue
		var next := ImageJob.new()
		next.key = row[0]
		next.request = row[1]
		next.ticket = ticket
		next.task = WorkerThreadPool.add_task(next.run,false,"Wingless title")
		if next.task < 0:
			return _reject()
		_job = next
		return null
	var full := _out
	_out = {}
	_ticket = -1
	return full


func active_count() -> int:
	return int(Assets.stats()["entries"])


func cache_bytes() -> int:
	return int(Assets.stats()["bytes"])


func stats() -> Dictionary:
	var report := Assets.stats()
	report["pending"] = _queue.size()
	report["held_title"] = _out.size()
	report["worker_count"] = int(_job != null)
	report["decoded"] = _decoded_count
	report["rejected"] = _rejected
	return report
