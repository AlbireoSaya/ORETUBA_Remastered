extends RefCounted
const Manuscript := preload("res://formal/manuscript.gd")

const Media := preload("res://formal/np_r10_media_access.gd")
const PATH := "res://formal/np_r10_data/legacy_dynamic_visual_r02.json"
const SHA := "d1eb3212f0a81508f29fc31c44f64963832716b9c82c8a0940db64f4da99866c"
const SCENES := ["a05_a0", "a05_b0", "a05_b1", "a06_a0", "a06_b1"]

var _loaded := false
var _table: Dictionary = {}
var _renderer: Control
var _paused := false
var _owner := ""
var _line := ""
var _location: Array = []
var _draw_phase := 0
var _retime_windows: Dictionary = {}
var _retime_materials: Dictionary = {}


func _load_table() -> void:
	if _loaded:
		return
	_loaded = true
	if not FileAccess.file_exists(PATH) or FileAccess.get_sha256(PATH) != SHA:
		push_warning("NP legacy dynamic stage data failed its release fingerprint.")
		return
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(PATH))
	if data is Dictionary and data.get("schema") == "np-legacy-dynamic-stage/1" \
			and data.get("graph_sha256") == Media.GRAPH_SHA:
		_table = data


func _old_scope(event: Dictionary) -> bool:
	return event.get("source") == "NP" and not event.has("np_r10_sha256") \
		and String(event.get("scene", "")).begins_with("np-v101-bgi1539:data01100.arc:") \
		and SCENES.has(String(event.get("scene", "")).get_slice(":", 2))


func update(host: Node, event: Dictionary, owner_matches: Callable) -> bool:
	if not _old_scope(event):
		clear()
		return false
	_load_table()
	if event.get("kind") == "action" and _owns_visible_frame(event):
		var action: Dictionary = event.get("action", {})
		if action.get("command") in ["audio.bgm_play", "audio.se_play"]:
			return true
		var carry: Dictionary = _table.get("carry_actions", {}).get(event.get("step", ""), {})
		if not carry.is_empty() and carry.get("scene") == event.get("scene") and carry.get("effect_owner") == _owner \
				and carry.get("after_page") == _line and _exact_action(action, carry["legacy"]):
			return true
	var step := String(event.get("step", ""))
	var page: Dictionary = _table.get("scenes", {}).get(event.get("scene", ""), {}).get(step, {})
	var body: Dictionary = event.get("line", event)
	if event.get("kind") != "line" or page.is_empty() or not Manuscript.matches_legacy_page(event, body, page) \
			or not owner_matches.is_valid() or owner_matches.call() != true:
		clear()
		return false
	var frame: Dictionary = page["frame"].duplicate(true)
	if _owns_visible_frame(event) and _owner == page.get("effect_owner"):
		if _line == step:
			return true
		_carry_phase(frame, page["effect"])
	if not _show(host, frame):
		clear()
		return false
	_location = _at(event)
	_owner = page["effect_owner"]
	_line = step
	_draw_phase = 0
	return true


func _carry_phase(frame: Dictionary, effect: String) -> void:
	match effect:
		"quake":
			frame["quake"] = _renderer._quake_state.duplicate(true)
		"scroll":
			frame["scroll"] = _renderer._scroll.duplicate(true)
			frame["background"]["point"] = _renderer._background["point"].duplicate()
		"sprite_motion":
			var recorded: Dictionary = frame["sprite_motion"]
			for slot: String in recorded:
				if _renderer._sprite_motion.has(slot):
					recorded[slot]["elapsed_ms"] = _renderer._sprite_motion[slot]["elapsed_ms"]
				else:
					frame["actors"][slot]["point"] = recorded[slot]["origin"]
					recorded.erase(slot)


func attach_retiming(data: Dictionary) -> void:
	_retime_windows = data.get("windows", {})
	_retime_materials = data.get("visual_materials", {})


func _bridge_window(scene: String) -> Dictionary:
	if _retime_windows.has(scene):
		return _retime_windows[scene]
	return _table.get("verified_action_window", {})


func bridge_phase(event: Dictionary, previous_page: String, previous_location: Array) -> int:
	if not _old_scope(event) or event.get("kind") != "action":
		return -1
	_load_table()
	var window := _bridge_window(String(event.get("scene", "")))
	if window.get("scene") != event.get("scene"):
		return -1
	var action: Dictionary = event.get("action", {})
	var phases: Array = window["phases"]
	for i: int in phases.size():
		var spec: Dictionary = phases[i]["legacy"]
		if event.get("step") != spec.get("id") or not _exact_action(action, spec):
			continue
		if i == 0 and previous_page == window.get("after_legacy_page") and previous_location == _at(event) and _draw_phase == 0:
			return i
		if i == 1 and _draw_phase == 1 and _owns_visible_frame(event):
			return i
	return -1


func run_bridge(host: Node, event: Dictionary, phase: int) -> Dictionary:
	var window := _bridge_window(String(event.get("scene", "")))
	var spec: Dictionary = window["phases"][phase]
	if phase == 0 and not _show(host, window["initial_frame"]):
		clear()
		return {}
	if spec.get("reserve_stage") == true:
		_location = _at(event)
		_line = ""
		_owner = ""
		_draw_phase = 1
		return {"ok":true,"status":"complete","np_legacy_visual_reserved":event["step"]}
	var renderer := _renderer
	var rows: Array[Dictionary] = []
	for use_id: Variant in spec["uses"]:
		var material := _material(int(use_id))
		if material.is_empty():
			clear()
			return {}
		rows.append(material)
	_location = _at(event)
	_line = ""
	_owner = ""
	var result: Dictionary = await renderer._draw_scene({"node": spec["original_node"]}, "draw_scene", spec["operands"], rows, {})
	if not is_instance_valid(renderer) or renderer != _renderer:
		return {}
	if result.get("ok") != true or result.get("scene_capture_released") != true:
		clear()
		return {}
	_draw_phase = phase + 1
	return {"ok": true, "status": "complete", "np_legacy_original_draw": spec["original_node"],
		"background_use_id": result.get("background_use_id"), "wipe_use_id": result.get("wipe_use_id"),
		"duration_ms": spec["operands"][7]}


func _show(host: Node, frame: Dictionary) -> bool:
	var stage: Control = host._stage
	if not is_instance_valid(stage) or not stage.is_node_ready():
		return false
	var Native:=preload("res://fast/shelf.gd").obtain("res://formal/np_r10_presentation.gd")
	if Native==null:return false
	if not is_instance_valid(_renderer):
		var renderer:Control = Native.new()
		renderer.name = "NPLegacyDynamicStage"
		# This visual-only child shares the already verified store and has no audio engine.
		renderer._media = host._np_media
		stage.add_child(renderer)
		stage.move_child(renderer, stage._eye_top.get_index())
		renderer.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		renderer.set_paused(_paused)
		_renderer = renderer
	var background: Dictionary = frame["background"].duplicate(true)
	background["row"] = _material(int(background["use_id"]))
	if background["row"].is_empty():
		return false
	var actors: Dictionary = frame["actors"].duplicate(true)
	for slot: String in actors:
		var actor: Dictionary = actors[slot]
		actor["row"] = _material(int(actor["use_id"]))
		if actor["row"].is_empty():
			return false
	var visual := {"schema": Native.SNAPSHOT_SCHEMA, "graph_sha256": Media.GRAPH_SHA, "visible": true,
		"background": background, "actors": actors, "pending": {}, "film": frame["film"], "wave": {},
		"eye": {}, "scroll": frame["scroll"], "sprite_motion": frame["sprite_motion"], "quake": frame["quake"],
		"face_state": {}, "meta": {}, "font": {}, "audio": {}}
	if not _renderer.restore(visual):
		return false
	if not _paused:
		_renderer._process(0.0)
	return true


func _material(use_id: int) -> Dictionary:
	var expected: Dictionary = _retime_materials.get(str(use_id), _table.get("materials", {}).get(str(use_id), {}))
	var row: Dictionary = _renderer._media.material(use_id)
	if expected.is_empty() or row.is_empty():
		return {}
	for key: String in expected:
		if row.get(key) != expected[key]:
			return {}
	return row


func _exact_action(action: Dictionary, expected: Dictionary) -> bool:
	for key: String in expected:
		if action.get(key) != expected[key]:
			return false
	return true


func _at(event: Dictionary) -> Array:
	return [event.get("scene"), event.get("epoch"), event.get("visit_id")]


func _owns_visible_frame(event: Dictionary) -> bool:
	return is_instance_valid(_renderer) and _renderer.visible and _location == _at(event)


func set_paused(paused: bool) -> void:
	_paused = paused
	if is_instance_valid(_renderer):
		_renderer.set_paused(paused)


func clear() -> void:
	if is_instance_valid(_renderer):
		_renderer.reset()
		# A pending native coroutine observes the changed generation on the next
		# process frame. Keep its node in the tree until the normal queue free.
		_renderer.queue_free()
	_renderer = null
	_owner = ""
	_line = ""
	_location = []
	_draw_phase = 0
