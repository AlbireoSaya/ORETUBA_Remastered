extends Control
## One background decode at a time. A completed job owns no canvas objects.
## Only a successful current-generation upload replaces the previous artwork.
const Reader := preload("res://motion/asset_io.gd")
const ArtSurface := preload("res://motion/cg/surface.gd")
const INDEX_PATH := "res://motion/cg/index.json"
const CANVAS := Vector2(1440, 1080)

var _cards: Dictionary = {}
var _sheet: ArtSurface
var _queue: Dictionary = {}
var _job: Thread
var _generation := 0
var _requested := ""
var _shown := ""
var _error := ""
var _frame: Dictionary = {"t": 0.0}
var _decoded := 0
var _discarded := 0
var _decode_ms := 0.0
var _manual := -10.0
var _clock := 0.0

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	clip_contents = true
	size = CANVAS
	_open_index()

func _open_index() -> void:
	if not _cards.is_empty():
		return
	if FileAccess.file_exists(INDEX_PATH):
		var doc: Variant = JSON.parse_string(FileAccess.get_file_as_string(INDEX_PATH))
		if doc is Dictionary and str(doc.get("schema", "")) == "wings-cg-v1":
			_cards = doc.get("items", {})

func select(row: Dictionary, immediate: bool = false) -> void:
	_open_index()
	_generation += 1
	_queue = {}
	_error = ""
	_requested = str(row.get("id", ""))
	_manual = -10.0
	var card: Dictionary = _cards.get(_requested, {})
	if card.is_empty():
		_error = "未通过普通事件核查"
		return
	var digest := str(card.get("sha256", ""))
	var path := "res://motion/assets/%s.blob" % digest
	if digest.length() != 64 or str(row.get("file", "")) != path or str(row.get("sha256", digest)) != digest:
		_error = "图号与素材记录不符"
		return
	if _shown == _requested and is_instance_valid(_sheet):
		return
	var request := {"id":_requested, "generation":_generation, "row":row.duplicate(true)}
	if immediate:
		_join_and_discard()
		_accept(_decode(request))
	else:
		_queue = request
		_pump()

static func _decode(request: Dictionary) -> Dictionary:
	var started := Time.get_ticks_usec()
	var raw: Image = Reader.image(request.row)
	return {"id":request.id, "generation":request.generation, "image":raw,
		"cost":float(Time.get_ticks_usec() - started) * .001}

func _pump() -> void:
	if _job != null and not _job.is_alive():
		var result: Variant = _job.wait_to_finish()
		_job = null
		if result is Dictionary:
			_accept(result)
		elif _queue.is_empty():
			_error = "读取线程异常"
	if _job == null and not _queue.is_empty():
		var request := _queue
		_queue = {}
		_job = Thread.new()
		if _job.start(_decode.bind(request)) != OK:
			_job = null
			_accept(_decode(request))

func _accept(result: Dictionary) -> void:
	_decoded += 1
	if int(result.generation) != _generation or str(result.id) != _requested:
		_discarded += 1
		return
	var raw: Image = result.image
	_decode_ms = float(result.cost)
	if raw == null or raw.is_empty():
		_error = "原画无法读取"
		return
	var card: Dictionary = _cards[_requested]
	if raw.get_size() != Vector2i(int(card.size[0]), int(card.size[1])):
		_error = "构图尺寸不符"
		return
	var art := ImageTexture.create_from_image(raw)
	if art == null:
		_error = "原画上传失败"
		return
	if not is_instance_valid(_sheet):
		_sheet = ArtSurface.new()
		add_child(_sheet)
	var fit := minf(CANVAS.x / art.get_width(), CANVAS.y / art.get_height())
	_sheet.position = (CANVAS - art.get_size() * fit) * .5
	_sheet.scale = Vector2.ONE * fit
	_sheet.bind_art(card, art)
	_sheet.apply_frame(_frame, _manual)
	_shown = _requested

func tick(_delta: float, state: Dictionary) -> void:
	_frame = state
	var t := float(state.get("t",0.0))
	if t < _clock - 0.00001:
		_manual = -10.0
	_clock = t
	if state.get("blink",false) == true:
		_manual = t - (.154 if state.get("paused",false) else 0.0)
	_pump()
	if is_instance_valid(_sheet):
		_sheet.apply_frame(state, _manual)

func snapshot() -> Dictionary:
	var info := {"ready":not _shown.is_empty() and _shown == _requested and _error.is_empty(),
		"id":_shown, "requested":_requested, "error":_error, "mode":"static",
		"loading":_job != null or not _queue.is_empty(), "people":0,
		"decode_ms":_decode_ms, "decoded":_decoded, "discarded":_discarded}
	if is_instance_valid(_sheet):
		info.merge(_sheet.details(),true)
	return info

func _join_and_discard() -> void:
	if _job != null:
		_job.wait_to_finish()
		_job = null
		_discarded += 1

func clear() -> void:
	_generation += 1
	_queue = {}
	_join_and_discard()
	_requested = ""
	_shown = ""
	_error = ""
	_manual = -10.0
	if is_instance_valid(_sheet):
		_sheet.queue_free()
		_sheet = null

func _exit_tree() -> void:
	_join_and_discard()

