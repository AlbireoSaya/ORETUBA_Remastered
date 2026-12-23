extends RefCounted
const Manuscript := preload("res://formal/manuscript.gd")

const Dynamic := preload("res://formal/np_legacy_dynamic_visual.gd")
const Retiming := preload("res://formal/np_legacy_retime.gd")

const MediaAccess := preload("res://formal/np_r10_media_access.gd")
const VIEWS := "res://formal/np_r10_data/legacy_ordinary_visual_r01.json"
const VIEWS_SHA := "9d1baba1bdf743f0686593e7c90e2bac9e5a2a04ea73f1b86d9518d814293581"
const CANVAS := Vector2(1280, 720)
const PREFIX := "np-v101-bgi1539:data01100.arc:"
const LEGACY_SCENES := ["a04_a1", "a04_b0", "a05_a0", "a05_e0", "a05_b0", "a05_b1", "a06_a0", "a06_b1"]

var _loaded := false
var _views: Dictionary = {}
var _view: Control
var _frame: Dictionary = {}
var _visible_scene := ""
var _epoch := ""
var _visit := ""
var _step := ""
var _dynamic := Dynamic.new()
var _retime := Retiming.new()


func _load_views() -> void:
	if _loaded:
		return
	_loaded = true
	if not FileAccess.file_exists(VIEWS) or FileAccess.get_sha256(VIEWS) != VIEWS_SHA:
		push_warning("NP legacy ordinary stage data failed its release fingerprint.")
		return
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(VIEWS))
	if parsed is Dictionary and parsed.get("schema") == "np-legacy-ordinary-stage/1" \
			and parsed.get("graph_sha256") == MediaAccess.GRAPH_SHA:
		_views = parsed


func update(host: Node, event: Dictionary, snapshot: Callable) -> bool:
	if source_action_phase(event) >= 0:
		return true
	if _dynamic.update(host, event, _owner_for_event.bind(event, snapshot)):
		_clear_ordinary()
		return true
	var scene := String(event.get("scene", ""))
	if event.get("source") != "NP" or event.has("np_r10_sha256") or not scene.begins_with(PREFIX) \
			or not LEGACY_SCENES.has(scene.trim_prefix(PREFIX)):
		clear()
		return false
	if event.get("kind") != "line":
		if _continues_sound_only(event, scene):
			return true
		clear()
		return false
	_load_views()
	var group: Dictionary = _views.get("scenes", {}).get(scene, {})
	var page: Dictionary = group.get("pages", {}).get(event.get("step", ""), {})
	var body: Dictionary = event.get("line", event)
	if page.is_empty() or not Manuscript.matches_legacy_page(event, body, page) \
			or not snapshot.is_valid() or not _matches_owner(event, snapshot.call(), group["legacy_owner"]):
		clear()
		return false
	var stage: Control = host._stage
	if not is_instance_valid(stage) or not stage.is_node_ready():
		clear()
		return false
	if is_instance_valid(_view) and _view.get_parent() == stage and _frame == page["frame"]:
		_remember(event)
		return true
	var native: Control = host._np_r10
	var next := _build(native, page["frame"])
	if next == null:
		clear()
		push_warning("NP legacy ordinary stage material unavailable at %s/%s." % [scene, event.get("step")])
		return false
	clear()
	stage.add_child(next)
	stage.move_child(next, stage._layers.get_index() + 1)
	_view = next
	_frame = page["frame"]
	_remember(event)
	stage.resized.connect(_fit)
	_fit()
	return true


func _owner_for_event(event: Dictionary, snapshot: Callable) -> bool:
	_load_views()
	var group: Dictionary = _views.get("scenes", {}).get(event.get("scene", ""), {})
	return not group.is_empty() and snapshot.is_valid() and _matches_owner(event, snapshot.call(), group["legacy_owner"])


func source_action_phase(event: Dictionary) -> int:
	var location := [_visible_scene, _epoch, _visit] if is_instance_valid(_view) else []
	if event.get("source") == "NP" and not event.has("np_r10_sha256"):
		_retime.open()
		_dynamic.attach_retiming(_retime.data)
		var early := _retime.early_phase(event, _step, location)
		if early >= 0:
			return early
	return _dynamic.bridge_phase(event, _step, location)


func run_source_action(host: Node, event: Dictionary, phase: int) -> Dictionary:
	if source_action_phase(event) != phase or phase < 0:
		return {}
	if phase == Retiming.EARLY:
		return _retime.run_early(host, event)
	var receipt: Dictionary = await _dynamic.run_bridge(host, event, phase)
	if receipt.get("ok") == true:
		_clear_ordinary()
		if not _retime.data.is_empty():
			return await _retime.after_draw(host, _dynamic, receipt)
	return receipt


func prepared_audio_donor_id(runtime: Dictionary, presentation: Dictionary) -> String:
	if runtime.get("reference", {}).get("source") != "NP" or runtime.has("np_r10_sha256"):
		return ""
	_retime.open()
	var target := _retime.donor_id(runtime, presentation)
	return target if not target.is_empty() and _retime_owner(runtime) else ""


func retime_bookmark(runtime: Dictionary, presentation: Dictionary, history: RefCounted, prepared_line: Dictionary = {}) -> Dictionary:
	if runtime.get("reference", {}).get("source") != "NP" or runtime.has("np_r10_sha256"):
		return presentation
	_retime.open()
	return _retime.bookmark_audio(runtime, presentation, history, _retime_owner, prepared_line)


func _retime_owner(saved: Dictionary) -> bool:
	_load_views()
	var event: Dictionary = saved.get("event", {})
	var group: Dictionary = _views.get("scenes", {}).get(event.get("scene", ""), {})
	var page: Dictionary = group.get("pages", {}).get(event.get("step", ""), {})
	if page.is_empty() and not group.is_empty():
		_dynamic._load_table()
		page = _dynamic._table.get("scenes", {}).get(event.get("scene", ""), {}).get(event.get("step", ""), {})
	var body: Dictionary = event.get("line", event)
	return not page.is_empty() and Manuscript.matches_legacy_page(event, body, page) \
		and _matches_owner(event, saved, group["legacy_owner"])


func retime_after_bookmark(host: Node, runtime: Dictionary, presentation: Dictionary) -> void:
	if runtime.get("reference", {}).get("source") == "NP" and _retime_owner(runtime):
		_retime.after_bookmark(host, runtime, presentation)


func capture_retimed_audio(host: Node, runtime: Dictionary, presentation: Dictionary) -> void:
	if runtime.get("reference", {}).get("source") == "NP" and not _retime.data.is_empty() and _retime_owner(runtime):
		_retime.capture_bookmark(host, runtime, presentation)


func set_paused(paused: bool) -> void:
	_dynamic.set_paused(paused)


func _matches_owner(event: Dictionary, saved: Dictionary, gate: Dictionary) -> bool:
	var epoch: String = event.get("epoch", "")
	var visit: String = event.get("visit_id", "")
	if epoch.is_empty() or visit.is_empty() or saved.get("schema") != "wingless-session/1" \
			or saved.get("scene_tree") != _views.get("scene_tree") or saved.get("product_id") != "np-asuka" \
			or saved.get("epoch") != epoch or saved.get("visit_id") != visit or saved.has("np_r10_sha256") \
			or saved.get("stack") != [] or saved.get("native_cursor") != {}:
		return false
	var location: Dictionary = saved.get("reference", {})
	if location != {"source": "NP", "scene": event.get("scene"), "step": event.get("step")}:
		return false
	var local: Dictionary = saved.get("state", {}).get("side", {}).get("NP", {})
	var last_choice: Dictionary = local.get("last_choice", {})
	if local.get("epoch") != epoch or local.get("work_index") != 1 or local.get("outfit") != 0 \
			or local.get("phase") != "playing" or local.get("entry_tag") != "" \
			or local.get("parent_pc") != gate.get("parent_pc") \
			or last_choice.get("site") != gate["last_choice"].get("site") \
			or last_choice.get("row") != gate["last_choice"].get("row"):
		return false
	var declared: Dictionary = gate.get("frame", {})
	var actual: Dictionary = local.get("frame", {})
	if declared.is_empty():
		return actual.is_empty()
	var call: int = int(declared["caller_call_ex"])
	var resume: Dictionary = actual.get("resume", {})
	return actual.get("caller_call_ex") == call and actual.get("mode_argument") == declared.get("mode_argument") \
		and actual.get("epoch") == epoch and actual.get("visit_id") == visit \
		and actual.get("stack_frame_id") == "%s:NP:%d" % [visit, call] \
		and actual.get("callee") == {"source": "NP", "scene": location["scene"]} \
		and resume.get("source") == "NP" and resume.get("scene") == declared["resume"]["scene"] \
		and resume.get("coordinate") == "BCS_CODE" and resume.get("site") == declared["resume"]["site"]


func _build(native: Control, frame: Dictionary) -> Control:
	var canvas := Control.new()
	canvas.name = "NPLegacyOrdinaryStage"
	canvas.mouse_filter = Control.MOUSE_FILTER_IGNORE
	canvas.clip_contents = true
	canvas.size = CANVAS
	native._colored(Color.BLACK, canvas)
	if not _add_picture(native, canvas, int(frame["background"]), "scene_main", Vector2.ZERO, 1.0):
		canvas.free()
		return null
	for actor: Dictionary in frame["actors"]:
		var point: Array = actor["point"]
		if not _add_picture(native, canvas, int(actor["use_id"]), "bustshot", Vector2(point[0], point[1]), actor["opacity"]):
			canvas.free()
			return null
	return canvas


func _add_picture(native: Control, canvas: Control, use_id: int, role: String, point: Vector2, opacity: float) -> bool:
	var expected: Dictionary = _views["materials"].get(str(use_id), {})
	var actual: Dictionary = native._media.material(use_id)
	if actual.is_empty() or expected.is_empty() or expected.get("role") != role:
		return false
	for key: String in expected:
		if expected[key] != actual.get(key):
			return false
	var texture: Texture2D = native._media.texture(actual)
	if texture == null:
		return false
	var sprite: TextureRect = native._picture(canvas)
	native._set_picture(sprite, actual, texture, point)
	sprite.modulate.a = opacity
	return true


func _continues_sound_only(event: Dictionary, scene: String) -> bool:
	if not is_instance_valid(_view) or event.get("kind") != "action" or scene != _visible_scene \
			or event.get("epoch") != _epoch or event.get("visit_id") != _visit:
		return false
	var command := String(event.get("action", {}).get("command", ""))
	return command in ["audio.bgm_play", "audio.se_play"]


func _remember(event: Dictionary) -> void:
	_visible_scene = event["scene"]
	_epoch = event["epoch"]
	_visit = event["visit_id"]
	_step = event["step"]


func _fit() -> void:
	var stage: Control = _view.get_parent()
	var factor := minf(stage.size.x / CANVAS.x, stage.size.y / CANVAS.y)
	_view.scale = Vector2.ONE * factor
	_view.position = (stage.size - CANVAS * factor) * 0.5


func clear() -> void:
	_dynamic.clear()
	_clear_ordinary()


func _clear_ordinary() -> void:
	if is_instance_valid(_view):
		var stage: Control = _view.get_parent()
		if is_instance_valid(stage):
			stage.resized.disconnect(_fit)
			stage.remove_child(_view)
		_view.queue_free()
	_view = null
	_frame = {}
	_visible_scene = ""
	_epoch = ""
	_visit = ""
	_step = ""
