extends RefCounted
## No scene, player state, files or real slot operations. Inject only controller
## state, a known restore position and the rollback outcome. Execute the signed
## real bridge, player creation, parking and sound snapshot code.
const Bridge := preload("res://motion/bridge.gd")
const TRACK := "res://media/20/208b345cd195c49f6b76f099f589ebe45bdd06cab23e59db03cbc514713d19ed.ogg"
const OFFSET := 0.7459410429000854


class AudioOnly extends "res://formal/presentation.gd":
	func _ready() -> void:
		set_process(false)
		hide()
		mouse_filter = Control.MOUSE_FILTER_IGNORE


class Tracks extends RefCounted:
	var sample: AudioStream
	func audio(path: String) -> AudioStream:
		return sample if path == TRACK else null


class Prefs extends RefCounted:
	var values := {"motion_quality":"high"}
	var gallery := {"visible":false}
	var mode := ""
	var pending_quick_load: Variant


class Model extends Node:
	var _ui := Prefs.new()
	var _progress_modes := {"busy":false}
	var _playing := true
	var _title_data_initialized := true
	var _available := true
	var _overlay: Variant
	var _confirm := {"visible":false}
	var _navigation := {"visible":false}
	var _state: Dictionary
	var _age_rating: Variant
	var _progress_epoch := 4
	var _presentation: Variant
	var _stage_canvas: Variant
	var _restoring := false
	var _applying_route := false
	var _quick_load_owner := 0
	var _prelude_restore_pending := false
	var _force_skip_keys := {}
	var _chapter_modifier_keys := {}
	var _np_fast_input := {}

	func _reference(row: Dictionary) -> Dictionary:
		var found: Dictionary = row.reference.duplicate(false)
		found["epoch"] = row.epoch
		found["visit_id"] = row.visit_id
		return found


func _row(epoch: String) -> Dictionary:
	var ref := {"source":"OT","scene":"s03_03e.sob","step":"line-415"}
	return ref.merged({"kind":"line","reference":ref,"epoch":epoch,"visit_id":"fixture-13"})


func _reserve(p: Variant, bridge: Variant, actor: Model) -> AudioStreamPlayer:
	actor._state = _row("fixture-old")
	bridge.visit(actor._state,true)
	var gate: Callable = bridge.restored_voice_check(actor._state)
	if not gate.is_valid():
		return null
	return p._start_sound("voice",TRACK,false,OFFSET,-100.0,false,{},gate)


func _playback(host: Node, p: Variant, bridge: Variant, actor: Model, cause: String) -> Dictionary:
	var sample: AudioStreamPlayer = _reserve(p,bridge,actor)
	if sample == null:
		return {"setup":false}
	var id := sample.get_instance_id()
	var stream := sample.stream.get_instance_id()
	var prior := {"event":actor._state.duplicate(true),"reference":actor._state.reference.duplicate(true),
		"epoch":actor._state.epoch,"visit_id":actor._state.visit_id}
	bridge.pause_story(true)
	p._set_sound_movie_pause(true)
	var parked: Dictionary = p._parked_sounds.get("voice",{}).duplicate()
	await host.get_tree().process_frame
	if cause=="prelude":
		actor._prelude_restore_pending = true
	bridge.retire("restore")
	actor._prelude_restore_pending = false
	if cause!="prelude":
		actor._state = _row("fixture-rebased")
	if cause=="foreign":
		actor._state.visit_id = "other"
	if bridge.has_method("recover_slot_voice"):
		bridge.recover_previous(cause!="blocked")
		if cause!="prelude":
			bridge.recover_slot_voice(prior)
	else:
		bridge.recover_previous(cause!="blocked")
	bridge.pause_story(false)
	p._set_sound_movie_pause(false)
	await RenderingServer.frame_post_draw
	await host.get_tree().process_frame
	var active: Variant = p._audio.get("voice")
	var playing: bool = is_instance_valid(active) and active.playing
	var same: bool = playing and active.get_instance_id()==id and active.stream.get_instance_id()==stream \
		and active.get_meta("start_offset")==OFFSET and active.volume_db==-100.0 and p._audio_paths.voice==TRACK
	var record := {"setup":true,"case":cause,"captured":parked,"playing":playing,"same":same,
		"pending":not p._portrait_voice.is_empty(),"page_unchanged":p._voice_path.is_empty()}
	p.stop_voice()
	return record


func execute(host: Node, player: Variant) -> Dictionary:
	if not is_instance_valid(player) or player._playing or player._overlay!=null or not player._ui.artwork.is_visible_in_tree():
		return {"ok":false,"errors":["unsafe-entry"]}
	if host.get_tree().has_group(&"_formal_portrait_candidates") or host.get_tree().has_group(&"_formal_event_candidates"):
		return {"ok":false,"errors":["old-bindings"]}
	var src: AudioStream = player._presentation._catalog.audio(TRACK)
	if src == null:
		return {"ok":false,"errors":["track"]}
	var tracks := Tracks.new()
	tracks.sample = src.duplicate()
	if tracks.sample == null or tracks.sample.get_length() < 5.0:
		return {"ok":false,"errors":["private-copy"]}
	var actor := Model.new()
	actor._age_rating = player._age_rating
	host.add_child(actor)
	var p := AudioOnly.new()
	p._catalog = tracks
	actor._presentation = p
	actor.add_child(p)
	var bridge := Bridge.new()
	actor.add_child(bridge)
	bridge._host = actor
	bridge._mode = "high"
	var patched := bridge.has_method("recover_slot_voice")
	var errors: Array = []
	var raw := {}
	var initial: AudioStreamPlayer = _reserve(p,bridge,actor)
	if initial == null:
		errors.append("reserve")
	else:
		raw.valid_before = p._active_sound_snapshot().get("voice",{}).duplicate()
		bridge.enter_fast()
		raw.stale_snapshot = p._active_sound_snapshot().has("voice")
		p._set_sound_movie_pause(true)
		raw.parked_after_seek = p._parked_sounds.has("voice")
		p._set_sound_movie_pause(false)
		await host.get_tree().process_frame
		raw.audible_after_seek = p._audio.has("voice") and p._audio.voice.playing
		if raw.valid_before.get("position")!=OFFSET or raw.stale_snapshot==patched or raw.parked_after_seek==patched or raw.audible_after_seek:
			errors.append("stale-snapshot")
		p.stop_voice()
		bridge._seek(false)
		for reason: String in ["same","prelude","foreign","blocked"]:
			var item := await _playback(host,p,bridge,actor,reason)
			raw[reason] = item
			if not item.get("setup",false) or item.get("pending",true) or item.get("captured",{}).get("position")!=OFFSET:
				errors.append(reason+"-setup")
			elif item.same != (patched and reason in ["same","prelude"]) or item.playing != item.same or not item.page_unchanged:
				errors.append(reason+"-rollback")
		raw.loss_on_rollback = not raw.same.get("same",false)
	bridge._host = null
	actor.free()
	if player._playing or player._overlay!=null or not player._ui.artwork.is_visible_in_tree():
		errors.append("home")
	return {"ok":errors.is_empty(),"errors":errors,"patched":patched,"raw":raw,
		"scope":"injected OT outcome, real signed bridge plus audio lifecycle"}
