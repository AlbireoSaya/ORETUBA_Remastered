extends SceneTree
## godot --headless --path game --script ../tools/test_age_background.gd -- --formal-data-root=/path/to/formal_data
## Exercise the shipped rating ranges and visual guards without loading media.
const Paths := preload("res://formal/data_paths.gd")
const Rating := preload("res://formal/age_rating.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Session := preload("res://formal/session.gd")
const RESUMES := {
	"s02_14e.sob": [[60892, 60940, 61024, 61072, 61112], "line-1377"],
	"s03_15g.sob": [[55328, 55368], "line-1223"],
	"s03_21b.sob": [[46820, 46860], "line-1027"],
}
const PREVIOUS := {"s02_14e.sob":"s02_14d.sob", "s03_15g.sob":"s03_15f.sob", "s03_21b.sob":"s03_21a.sob"}
var rating := Rating.new()
var menu := Menu.new()
var session := Session.new()


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	var ok := rating.configure(Paths.root()) and menu.configure(Paths.flow_dir(), Paths.root().path_join("prelude-chapters"))
	session.set_age_rating(rating, true)
	for scene: String in RESUMES:
		if not ok or not _check(scene, scene) or not _check(scene, PREVIOUS[scene]):
			printerr("Age visual resume failed: ", scene)
			quit(1)
			return
	print("Age visual resumes PASS")
	quit(0)


func _check(scene: String, entry: String) -> bool:
	var mark: Dictionary = menu.selection("OT:" + entry, null, {}).get("bookmark", {})
	if mark.is_empty():
		return false
	var state := session.restore(mark.runtime)
	if not rating.protected_interval(mark.runtime.reference).is_empty():
		state = session.protect_restored_age_content(mark.runtime.reference)
	var resumed := false
	var actions := []
	for n in 1500:
		if state.get("scene") not in [entry, scene]:
			printerr("Unexpected scene or failure: ", state.get("kind"), " ", state.get("reason", ""))
			return false
		var step: String = state.get("step", "")
		if state.kind != "age_intermission" and not rating.protected_interval(state.reference).is_empty():
			return false
		match state.kind:
			"age_intermission":
				if resumed or not state.can_continue or state.scene != scene:
					return false
				if session.confirm_age_intermission("stale") != state:
					return false
				resumed = true
				state = session.confirm_age_intermission(state.token)
			"line":
				if resumed:
					print(entry, " -> ", scene, " ", actions, " ", step)
					return actions == RESUMES[scene][0] and step == RESUMES[scene][1]
				state = session.advance({}, true)
			"action":
				var action: Dictionary = state.action
				if rating.stage_has_protected_asset(action):
					return false
				var receipt := {"ok": true}
				if action.command == "ot.stage_approx":
					if resumed:
						var needs_pair := entry == "s03_15f.sob"
						if action.has("age_visual_pair") != needs_pair or not _check_guards(action):
							return false
						actions.append(int(step.get_slice(":", 2)))
					receipt.merge({"status":"ot_stage_approx_complete", "program_id":action.id})
				state = session.complete(state.token, receipt)
			_:
				printerr("Unexpected event: ", state.kind, " ", step, " ", state.get("reason", ""))
				return false
	return false


func _check_guards(action: Dictionary) -> bool:
	# Only a verified descendant of the resumed action can use its guard.
	var unrelated := action.merged({"approx_source_predecessor":"line-0"}, true)
	var unverified := action.merged({"verified_source_cue":false}, true)
	var missing := action.merged({"approx_chain":action.approx_chain + ["ot-approx:" + session._reference.scene + ":0"]}, true)
	return session._approx_step_ready(action) and not session._approx_step_ready(unrelated) \
		and not session._approx_step_ready(unverified) and not session._approx_step_ready(missing) \
		and session._cg_source_predecessor.get("step") != action.approx_source_predecessor
