extends RefCounted
## Reuse the real confirmation sheet with safe, local handlers. No file writes or slot operations.
## Inject only the fixture controller
## state, a known restore position and the rollback outcome. Execute the signed
## real bridge, player creation, parking and sound snapshot code.
const Bridge := preload("res://motion/bridge.gd")
const Domain := preload("res://formal/progress_domain.gd")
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
	var _confirm: Variant = {"visible":false}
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


func _after(host: Node) -> void:
	await RenderingServer.frame_post_draw
	await host.get_tree().process_frame


func _draw_required(gate: Callable) -> int:
	# No fake renderer. Ask the production queue to wait one real draw for
	# this private audio fixture even though the story has already retired.
	var state: int = gate.call()
	return 1 if state == 0 else state


func _confirm_action(bridge: Variant, answer: Dictionary) -> void:
	answer.count += 1
	bridge.retire("title")


func _held(p: Variant, id: int) -> bool:
	var src: Variant = p._audio.get("voice")
	return is_instance_valid(src) and src.get_instance_id() == id and not src.playing \
		and p._portrait_voice.get("player") == id and not p._portrait_voice.has("callback") \
		and not p._portrait_voice.has("queued") and p._active_sound_snapshot().get("voice",{}).get("position") == OFFSET


func _active(p: Variant, id: int, stream: int) -> bool:
	var src: Variant = p._audio.get("voice")
	return is_instance_valid(src) and src.get_instance_id() == id and src.playing \
		and src.stream != null and src.stream.get_instance_id() == stream \
		and src.get_meta("start_offset") == OFFSET and src.volume_db == -100.0 \
		and p._audio_paths.get("voice") == TRACK and p._portrait_voice.is_empty()


func _dialogs(host: Node, player: Variant, p: Variant, bridge: Variant, actor: Model) -> Dictionary:
	# Borrow the real title confirmation without invoking home, quit, settings,
	# saves or route commands. Its accepted callback only retires our fixture.
	var out := {"ok":true}
	var sheet: Variant = player._confirm
	if sheet.visible or player._confirmation_task.is_valid():
		return {"ok":false,"error":"preexisting-dialog"}
	actor._confirm = sheet
	sheet.visibility_changed.connect(bridge._sync_pause)
	for reason: String in ["cancel", "same-frame", "pending-draw", "close-audio-first", "close-ask-first", "accept", "same-accept"]:
		var sample: AudioStreamPlayer = _reserve(p,bridge,actor)
		if sample == null:
			out.ok = false
			break
		var id := sample.get_instance_id()
		var stream := sample.stream.get_instance_id()
		var armed := true
		var stale: Callable
		if reason == "pending-draw":
			p._portrait_voice.check = _draw_required.bind(p._portrait_voice.check)
			p._resume_portrait_voice(id)
			stale = p._portrait_voice.get("callback",Callable())
			armed = stale.is_valid() and RenderingServer.frame_post_draw.is_connected(stale)
		var answer := {"count":0}
		var accept := reason in ["accept","same-accept"]
		var instant := reason in ["same-frame","same-accept"]
		var mixed := reason in ["close-audio-first","close-ask-first"]
		player._ask("回到上一选项？", _confirm_action.bind(bridge,answer))
		var open: bool = sheet.visible and bridge._paused and not p._audio_suspended and not sample.playing
		if stale.is_valid():
			armed = armed and not RenderingServer.frame_post_draw.is_connected(stale)
			stale.call()
		if mixed:
			bridge.pause_story(true)
			p._set_sound_movie_pause(true)
		var waiting := true
		if not instant:
			await _after(host)
			waiting = _held(p,id)
		if reason=="close-audio-first":
			bridge.pause_story(false)
			p._set_sound_movie_pause(false)
			await _after(host)
			waiting = waiting and bridge._paused and not p._audio_suspended and _held(p,id)
		sheet._finish(accept)
		if reason=="close-ask-first":
			await _after(host)
			waiting = waiting and bridge._paused and p._audio_suspended and _held(p,id)
			bridge.pause_story(false)
			p._set_sound_movie_pause(false)
		var deferred: bool = not sheet.visible and not bridge._paused and not sample.playing
		await _after(host)
		var settled: bool = _active(p,id,stream) if not accept else p._portrait_voice.is_empty() and not p._audio.has("voice")
		var frame: int = p._audio.voice.get_meta("start_frame",-1) if settled and not accept else -1
		if stale.is_valid():
			stale.call()
		await _after(host)
		var once: bool = (not p._audio.has("voice")) if accept else _active(p,id,stream) and p._audio.voice.get_meta("start_frame",-1)==frame
		var ok: bool = armed and open and waiting and deferred and settled and once and answer.count==int(accept)
		out[reason] = {"ok":ok, "opened":open, "armed":armed,"kept":waiting, "deferred":deferred, "settled":settled,
			"confirmed":answer.count, "single":once,"started":frame}
		out.ok = out.ok and ok
		p.stop_voice()
	if sheet.visible:
		sheet._finish(false)
	sheet.visibility_changed.disconnect(bridge._sync_pause)
	actor._confirm = {"visible":false}
	return out


func _source_switch(host: Node, p: Variant, bridge: Variant, actor: Model) -> Dictionary:
	# Mutate only the fixture. The actual domain is read once and never switched.
	var source: String = Domain.active_mode()
	var other := "cleared" if source == "personal" else "personal"
	var out := {"ok":true,"source":source}
	for install: bool in [false,true]:
		actor._progress_modes = {"busy":false,"_source_mode":source,"_ticket":{}}
		actor._navigation["_history"] = {"progress_mode":source}
		bridge._profile_domain = source
		bridge._profile_epoch = actor._progress_epoch
		var sample: AudioStreamPlayer = _reserve(p,bridge,actor)
		if sample == null:
			return {"ok":false,"error":"reserve-source"}
		var id := sample.get_instance_id()
		var stream := sample.stream.get_instance_id()
		actor._progress_modes.busy = true
		bridge._progress_changed({"busy":true})
		var saved: Dictionary = p._active_sound_snapshot().get("voice",{})
		var valid: bool = saved.get("path")==TRACK and saved.get("position")==OFFSET
		var denied := {}
		for key: String in ["source","profile","history","selector","ticket","epoch","profile-epoch"]:
			actor._progress_modes._source_mode = other if key in ["source","selector"] else source
			actor._navigation._history.progress_mode = other if key in ["history","selector"] else source
			bridge._profile_domain = other if key in ["profile","selector"] else source
			actor._progress_modes._ticket = {"to":other} if key=="ticket" else {}
			if key=="epoch":
				actor._progress_epoch += 1
			if key=="profile-epoch":
				bridge._profile_epoch += 1
			denied[key] = not p._active_sound_snapshot().has("voice")
			if key=="epoch":
				actor._progress_epoch -= 1
			if key=="profile-epoch":
				bridge._profile_epoch -= 1
		await _after(host)
		var held: bool = actor._progress_modes.busy and _held(p,id)
		if install:
			actor._progress_epoch += 1
			actor._navigation._history.progress_mode = other
			bridge._profile_epoch = actor._progress_epoch
			bridge._profile_domain = other
		actor._progress_modes.busy = false
		bridge._progress_changed({"busy":false})
		await _after(host)
		var result: bool = _active(p,id,stream) if not install else p._portrait_voice.is_empty() and not p._audio.has("voice")
		var ok: bool = valid and held and not denied.values().has(false) and result
		out["changed" if install else "canceled"] = {"ok":ok,"held":held,"saved":saved,"rejected":denied,"outcome":result}
		out.ok = out.ok and ok
		p.stop_voice()
	actor._progress_modes = {"busy":false}
	return out


func _rebuild(host: Node, p: Variant, bridge: Variant, actor: Model) -> Dictionary:
	# Late stage failure can require a replacement player. Exercise the real
	# admission, start and rejection paths with a transient captured receipt.
	var out := {"ok":true}
	for reason: String in ["same","wrong-offset","wrong-visit","stage-failed"]:
		var original: AudioStreamPlayer = _reserve(p,bridge,actor)
		if original == null:
			return {"ok":false,"error":"reserve-rebuild"}
		var prior := {"event":actor._state.duplicate(true),"reference":actor._state.reference.duplicate(true),
			"epoch":actor._state.epoch,"visit_id":actor._state.visit_id}
		var visual: Dictionary = {"sounds":p._active_sound_snapshot()}
		var untouched: Dictionary = visual.sounds
		if not untouched.has("voice"):
			return {"ok":false,"error":"missing-source"}
		if reason=="wrong-offset":
			visual.sounds = visual.sounds.duplicate(true)
			visual.sounds.voice.position = 0.0
		bridge.retire("restore")
		p.stop_voice()
		actor._state = _row("rebased")
		if reason=="wrong-visit":
			actor._state.visit_id = "other"
		var check: Callable = bridge.rebuilt_voice_check(prior,actor._state,visual)
		var changed := reason in ["wrong-offset","wrong-visit"]
		var routed: bool = check.is_valid() == (not changed) and visual.sounds.has("voice") == (not changed)
		var id := 0
		var stream := 0
		if routed and not changed:
			var voice: Dictionary = visual.sounds.voice
			var target: AudioStreamPlayer = p._start_sound("voice",voice.path,voice.loop,voice.position,voice.volume_db,false,{},check)
			id = target.get_instance_id()
			stream = target.stream.get_instance_id()
			routed = not target.playing and id!=original.get_instance_id()
		if reason=="stage-failed":
			bridge.reject_recovery()
		bridge.visit(actor._state,true)
		bridge.recover_previous(false)
		await _after(host)
		var result: bool = _active(p,id,stream) if reason=="same" else not p._audio.has("voice") and p._portrait_voice.is_empty()
		var sound_ok: bool = untouched.get("voice",{}).get("position")==OFFSET
		var ok: bool = routed and result and sound_ok
		out[reason] = {"ok":ok,"admitted":check.is_valid(),"old_receipt":sound_ok,"outcome":result}
		out.ok = out.ok and ok
		p.stop_voice()
		bridge.recovery_installed()
	return out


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
		raw.modal = await _dialogs(host,player,p,bridge,actor)
		raw.domain = await _source_switch(host,p,bridge,actor)
		raw.rebuilt = await _rebuild(host,p,bridge,actor)
		for scope: String in ["modal","domain","rebuilt"]:
			if not raw[scope].ok:
				errors.append(scope)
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
		"scope":"injected OT and domain outcomes, real confirmation sheet, signed bridge, private audio lifecycle"}
