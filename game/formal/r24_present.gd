extends RefCounted
const FastSound := preload("res://fast/sound.gd")

const Story := preload("res://formal/r24_story.gd")
const Source := preload("res://formal/r24_coda_program.gd")
var _stage_class:GDScript
const Audio := preload("res://formal/otr_audio_runtime.gd")
const AudioBridge := preload("res://formal/otr_audio_bridge.gd")
const Bookmark := preload("res://formal/r24_bookmark.gd")
const BookmarkAudio := preload("res://formal/r24_bookmark_audio.gd")

var _source := Source.new()
var _stage:RefCounted
var _audio := Audio.new()
var _owner: Dictionary = {}
var _clock := 0.0
var _data := ""
var _clock_status: Dictionary = {}


func execute(host, location: Dictionary, action: Dictionary, provider: Variant, data: String) -> Dictionary:
	var a: Dictionary = action.get("args", {})
	var owner: Dictionary = a.get("cursor", {})
	var frame: Dictionary = a.get("frame", {})
	var raw := int(owner.get("source_pc", -1))
	for key: String in ["source", "scene", "epoch", "visit_id"]:
		if owner.get(key) != location.get(key):
			return _fail("r24_cursor_changed")
	if raw < 146 or a.get("operation_id") == null or owner.get("source") != "OTR" or owner.get("scene") != Story.R24:
		return _fail("r24_device_request")
	if not _configure(data):
		return _fail("r24_source_media_contract")
	var row: Dictionary = _source._records.get(raw, {})
	if row.is_empty() or row.get("sha256") != owner.get("record_sha256"):
		return _fail("r24_source_media_record_owner")
	if raw == Story.TITLE_SITE:
		retire(host)
		var fade: Color = host._stage._fade.color
		if frame.get("role") == "ordinary" and fade == Color.BLACK and host._stage._sprite_nodes.is_empty():
			# R23A has actually finished its black fade. Transfer those already
			# visible pixels into the incoming physical front before its own cross.
			if not host._stage._set_background({"solid_color":0},{"canvas":[800,600],"rect":[0,0,800,600]},host._catalog):
				return _fail("r24_previous_black_stage_unavailable")
			host._stage._fade.color = Color(0,0,0,0)
		if not _audio.bind_owner(owner.epoch, owner.source_owner) or not _stage.bind(host._stage, host._catalog,
			data.path_join("otr-r24/r24-picture-donor-evidence.json"), owner):
			return _fail("r24_previous_scene_did_not_release_the_stage")
		_owner = owner.duplicate(true)
		return _complete(a, "r24_native_scene_label_entered")
	if not _same_visit(owner):
		return _fail("r24_presentation_owner_missing")
	if _clock_status.get("ok", true) != true:
		return _clock_status
	var op := int(row.op)
	if op in Story.ORIGINAL_AUDIO:
		var base: Dictionary = action.get("otr_source_audio_context", {})
		var result := await _source.run_audio(_audio,host,frame,owner,Callable(self,"_audio_context").bind(base,provider))
		return _complete(a, str(result.get("status")), result) if result.get("ok") == true else result
	if op in Story.STAGE_OPERATIONS:
		var outcome := _run_visual(row, owner, provider, host)
		while outcome.get("busy",false):
			await host.get_tree().process_frame
			if not _same_visit(owner):
				return _fail("r24_visual_wait_retired")
			if host._stage._paused:
				continue
			outcome = _run_visual(row, owner, provider, host)
		return _complete(a, str(outcome.get("status")), outcome) if outcome.get("ok") == true else outcome
	if op == 25:
		var voice: Dictionary = a.get("voice",{})
		if not _prepare_voice(host, location, owner, row, voice):
			return _fail("r24_original_voice_binding_unavailable")
		return _complete(a,"r24_original_voice_armed",{"voice_sha256":voice.sha256})
	if op == 115:
		var ui = host._source_ui
		if not ui.attached():
			return _fail("r24_original_textbox_unavailable")
		var hide := func(visible: bool) -> bool:
			ui._visibility(visible, true)
			return ui.logical_visible == visible
		var result := _source.run_textbox_hide(frame,owner,hide)
		return _complete(a,"r24_original_textbox_hidden") if not result.is_empty() else _fail("r24_original_textbox_failed")
	if raw == Story.TAIL_GATE:
		if not _stage._visual.render.active.is_empty() or _stage._quake != null or not _audio.fades.is_empty():
			return _fail("r24_original_waits_are_still_active")
		retire(host)
		return _complete(a,"r24_source_stage_audio_released",{"actual_release":true})
	return _fail("r24_original_device_not_supported")


func _prepare_voice(host, location: Dictionary, owner: Dictionary, row: Dictionary, voice: Dictionary) -> bool:
	if voice.get("source_display_sha256") != row.sha256 or voice.get("r_display_pc") != owner.source_pc \
			or voice.get("original_name") != row.args[1] or voice.get("status") != "exact_voice":
		return false
	var path: String = voice.get("uri", "")
	var digest: String = voice.get("sha256", "")
	if digest.length() != 64 or path != "res://media/%s/%s.ogg" % [digest.left(2),digest]:
		return false
	var physical: String = host._catalog.physical_path(path)
	if FastSound.hash_file(physical) != digest or host._catalog.audio(path) == null:
		return false
	host._armed_voice = {"source":location.source,"scene":location.scene,"step":location.step,"path":path}
	return true


func _run_visual(row: Dictionary, cursor: Dictionary, provider: Variant, host) -> Dictionary:
	var live: Variant = provider.call() if provider is Callable and provider.is_valid() else provider
	var effects: Dictionary = live.get("effects_reference", {}) if live is Dictionary else {}
	if not effects.get("effects_enabled") is bool or not effects.get("H564_held") is bool:
		return _fail("r24_source_effect_settings_unavailable")
	return _stage.dispatch(row,cursor,int(_clock),{"effects_enabled":effects.effects_enabled,
		"source_skip_latched":effects.H564_held,"actor_animation_enabled":effects.effects_enabled,
		"pump_ok":not host._stage._paused})


func _audio_context(base: Dictionary, provider: Variant) -> Dictionary:
	var bridge := AudioBridge.new()
	var context := bridge._provider(base,provider)
	if context.is_empty() or base.get("source_pc") != 6730:
		return context
	# In this fresh source sequence @6599 clears lane 8 and @6698 admits a
	# new nonlooping SE907. @6730 is the first such source wait. Use the live
	# original wait modifier, and leave stock projection's independent
	# original system skip configuration disabled for this first visit.
	var lane: Dictionary = _audio.lanes.get(8,{})
	if lane.get("script_source_pc") != 6698 or lane.get("script_mode_word") != null:
		return {}
	return context.merged({"ctx_64F2_slot8":0,"ctx_755C":0,"ctx_4F4":false},true)


func tick(delta: float, host) -> void:
	if _owner.is_empty() or host._stage._paused:
		return
	_clock += maxf(0.0, delta * 1000.0)
	_clock_status = _stage.tick(int(_clock), _owner)


func retire(host) -> void:
	if _stage!=null:
		_stage.retire()
		_stage=_stage_class.new()
	_audio.clear(host)
	_owner = {}
	_clock = 0.0
	_clock_status = {}


func _complete(args: Dictionary, status: String, detail: Dictionary = {}) -> Dictionary:
	return detail.merged({"ok": true, "state":"ended", "did_start":true, "released":true, "status":status,
		"operation_id":args.operation_id,"epoch":args.epoch,"visit_id":args.visit_id,
		"r24_source_pc":args.cursor.source_pc,"r24_source_sha256":args.cursor.record_sha256,
		"r24_frame":args.cursor.frame_id}, true)


func _fail(status: String) -> Dictionary:
	return {"ok":false, "status":status}


func _same_visit(cursor: Dictionary) -> bool:
	if _owner.is_empty():
		return false
	for key: String in ["epoch","visit_id","source_owner","frame_id"]:
		if cursor.get(key) != _owner.get(key):
			return false
	return true


func _acquire()->bool:
	if _stage_class==null:
		_stage_class=preload("res://fast/shelf.gd").obtain("res://formal/r24_stage.gd")
	return _stage_class!=null


func _configure(data: String) -> bool:
	if not _acquire():return false
	if _stage==null:_stage=_stage_class.new()
	if _data == data:
		return not _data.is_empty()
	if not _source.configure(data.path_join("otr-r24/source-evidence.json"), data.path_join("otr-donors")):
		_data = ""
		return false
	_data = data
	return true


func capture_reading(runtime: Dictionary, value: Dictionary, owner: Dictionary) -> void:
	if owner.is_empty() or not _same_visit(owner) or not _clock_status.get("ok", true):
		return
	var stage_state:Dictionary = _stage.capture_reading()
	if stage_state.is_empty():
		return
	var run: Dictionary = runtime.state.otr.r24_coda
	value[Bookmark.KEY] = {"schema":Bookmark.KEY,"frame":run.frame.duplicate(true),
		"step":runtime.reference.step,"next":run.next,"reads":run.source_wait_order.duplicate(),
		"pc":owner.source_pc,"clock":_clock,"stage":stage_state,"audio":BookmarkAudio.capture(_audio,value.sounds)}


func preflight_reading(host, runtime: Dictionary, value: Dictionary, owner: Dictionary, data: String) -> Dictionary:
	if not Bookmark.pair_matches(runtime, value):
		return {"reason":"r24_bookmark_source_pair_invalid"}
	if not Bookmark.targets(runtime):
		return {"ok":true}
	if owner.is_empty() or not _configure(data):
		return {"reason":"r24_bookmark_original_position_invalid"}
	var saved: Dictionary = value[Bookmark.KEY]
	var clock: Variant = saved.get("clock")
	var voice: Variant = value.get("voice")
	var playing: Variant = value.get("sounds", {}).get("voice")
	var path: String = owner.voice
	var digest := path.get_file().get_basename()
	if not (clock is int or clock is float) or not is_finite(float(clock)) or clock < 0.0 \
			or not saved.get("stage") is Dictionary or not saved.get("audio") is Dictionary \
			or not voice is String or voice not in ["",path] \
			or (playing != null and (not playing is Dictionary or playing.get("path") != path or voice != path)) \
			or not value.get("armed_voice", {}).is_empty() \
			or FastSound.hash_file(host._catalog.physical_path(path)) != digest or host._catalog.audio(path) == null:
		return {"reason":"r24_bookmark_device_payload_invalid"}
	var stage:RefCounted = _stage_class.new()
	if not stage.prepare_reading(host._stage, host._catalog, data.path_join("otr-r24/r24-picture-donor-evidence.json"),
			saved.stage, value.stage, _source, owner, float(clock)):
		return {"reason":"r24_bookmark_source_stage_unavailable"}
	var audio := BookmarkAudio.prepare(host, saved.audio, value.sounds, _source, owner)
	if audio.is_empty():
		return {"reason":"r24_bookmark_source_audio_unavailable"}
	return {"ok":true,"state":saved,"stage":stage,"audio":audio,"owner":owner}


func apply_reading(host, plan: Dictionary) -> bool:
	if not _owner.is_empty() or not plan.get("ok", false) or not plan.get("epoch") is String \
			or str(plan.epoch).is_empty() or not plan.has_all(["state","stage","audio","owner"]):
		return false
	var owner: Dictionary = plan.owner.merged({"epoch":plan.epoch}, true)
	if not _acquire() or not plan.stage is RefCounted or plan.stage.get_script()!=_stage_class:return false
	var stage:RefCounted = plan.stage
	if not stage.restore_reading(owner):
		return false
	_stage = stage
	if not BookmarkAudio.apply(host, _audio, plan.audio, owner):
		retire(host)
		return false
	_owner = owner
	_clock = float(plan.state.clock)
	_clock_status = {}
	return true
