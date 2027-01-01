extends SceneTree
## Use the released Misaki chapter, cue lists and stage. The two media probes
## supply availability only, so the test needs no soundtrack or save profile.
const Session := preload("res://formal/session.gd")
const Chapters := preload("res://formal/cleared_chapter_select.gd")
const Host := preload("res://formal/presentation.gd")
const Paths := preload("res://formal/data_paths.gd")
const SCENE := "M01_01"


class MusicProbe extends "res://formal/otv_bgm_program.gd":
	var unavailable := ""

	func scene_preflight(scene: String, _check: Callable) -> bool:
		return scene != unavailable and super.scene_preflight(scene, func(_track): return true)


class EffectProbe extends "res://formal/otv_se_program.gd":
	func scene_preflight(scene: String, _check: Callable) -> bool:
		return super.scene_preflight(scene, func(_track): return true)


var session := Session.new()
var host := Host.new()
var dialogue := Control.new()
var music := MusicProbe.new()
var checks := 0
var failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _check(ok: bool, label: String) -> bool:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ", label)
	return ok


func _run() -> void:
	root.add_child(host)
	root.add_child(dialogue)
	if _check(_prepare(), "installed Misaki chapter and stage"):
		await _exercise()
	host.queue_free()
	dialogue.queue_free()
	await process_frame
	await process_frame
	print("OTV failed load: %d checks, %d failures" % [checks, failures])
	quit(int(failures != 0))


func _prepare() -> bool:
	if not session._prepare() or not host.configure(Paths.root(), true):
		return false
	var binding := host.open_otv_source_route(dialogue, Paths.root())
	if binding.is_empty():
		return false
	var view = binding.view
	var effects := EffectProbe.new()
	music.program = view.bgm_plan.program
	for field: String in ["scenes", "tracks", "pins"]:
		music.set(field, view.bgm_plan.get(field))
		effects.set(field, view.se_plan.get(field))
	view.bgm_plan = music
	view.se_plan = effects
	session.set_otv_source_loader(host.open_otv_source_route.bind(dialogue, Paths.root()))
	host.set_paused(false)
	return true


func _ref(state: Dictionary) -> Dictionary:
	return state.reference.merged({"epoch": state.epoch, "visit_id": state.visit_id}, true)


func _reject(target: Dictionary, original: Dictionary, name: String) -> void:
	var frame := host.snapshot()
	var state := session.restore(target)
	_check(state.get("kind") == "blocked", name + " rejected")
	if name == "media":
		_check(str(state.get("reason", "")).contains("音效"), "report missing audio")
	_check(session.snapshot() == original, name + " retained the line and visit")
	_check(host.snapshot() == frame, name + " retained the picture")


func _exercise() -> void:
	var ticket := session.cleared_chapter_selection("OTV:" + SCENE, Chapters.DOMAIN)
	var other := session.cleared_chapter_selection("OTV:M02_01", Chapters.DOMAIN)
	if not _check(ticket.has("bookmark") and other.has("bookmark"), "chapter tickets"):
		return
	var state := session.restore(ticket.bookmark.runtime, true)
	if not _check(state.get("kind") == "action" and host.restore(ticket.bookmark.presentation, false, {}, _ref(state)), "enter chapter"):
		return
	for index in 12:
		if state.get("kind") == "line":
			break
		if not _check(state.get("action", {}).get("command") == "otv.stage_pilot", "opening picture"):
			return
		var outcome: Dictionary = await host._execute(_ref(state), state.action)
		state = session.complete(state.token, outcome)
	if not _check(state.get("step") == "line-2", "opening dialogue"):
		return
	dialogue.show()
	host.otv_source_message(_ref(state))
	var saved := session.snapshot()
	var picture := host.snapshot()
	if not _check(session.validate_snapshot(saved) and host.stage_entry_validate_snapshot(saved, picture), "save line"):
		return
	var empty := picture.duplicate(true)
	empty.otv_source_stage.front.clear()
	_check(not host.stage_entry_validate_snapshot(saved, empty), "missing body page")
	var future := picture.duplicate(true)
	future.otv_source_stage.front["910"].origin.id = "otv-stage:M01_01:13668"
	_check(not host.stage_entry_validate_snapshot(saved, future), "future picture on current line")
	var damaged := saved.duplicate(true)
	damaged.state.side.OTV.ack = []
	_check(not session.validate_snapshot(damaged), "invalid parent receipt")
	damaged = saved.duplicate(true)
	damaged.otv_source_prefix.entry = true
	_check(not session.validate_snapshot(damaged), "line cannot become chapter entry")
	damaged = saved.duplicate(true)
	damaged.otv_source_prefix.completed.reverse()
	_reject(damaged, saved, "reordered prefix")
	music.unavailable = "M02_01"
	_reject(other.bookmark.runtime, saved, "media")
	music.unavailable = ""
	state = session.advance({}, true)
	if not _check(state.get("step") == "otv-bgm:M01_01:3216", "original music request after rejection"):
		return
	state = session.complete(state.token, {"ok": true, "status": "otv_bgm_test"})
	for index in 30:
		if state.get("kind") != "line":
			break
		state = session.advance({}, true)
	if not _check(state.get("step") == "otv-stage:M01_01:4141", "next cue after rejection"):
		return
	var next: Dictionary = await host._execute(_ref(state), state.action)
	_check(next.get("ok") == true and session.complete(state.token, next).get("kind") != "blocked", "original stage still owns the cue")
	state = session.restore(saved)
	_check(state.get("step") == "line-2" and state.epoch != saved.epoch and host.restore(picture, false, {}, _ref(state)),
		"successful load starts a fresh visit")
