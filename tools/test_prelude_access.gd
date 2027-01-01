extends SceneTree
## Synthetic save data and service panels. No media or player profile.
const UI := preload("res://formal/ui/player_ui.gd")
const SCENE := "Prelude:chapter.sob"
const ROW := 3
const KEY := "quick"


class Player:
	extends "res://formal/player.gd"
	var payload := {}

	func _read_slot(_key: String) -> Dictionary:
		return {"payload": payload}


class Chapter:
	extends Node
	var attempts := 0

	func active() -> bool:
		return true

	func current_chapter_row() -> int:
		return ROW

	func restore_read_checkpoint(_mark: Dictionary, _voice: bool) -> bool:
		attempts += 1
		return true


class Bridge:
	extends "res://motion/bridge.gd"
	var retires := 0

	func retire(_why: String) -> void:
		retires += 1


class Picker:
	extends "res://formal/prelude_opening.gd"
	var starts := []

	func _enter_selected_chapter(plan: Dictionary, _id: int, _mark := {}, _play := false) -> void:
		starts.append(plan.chapter_row)

	func _run_original_opening(_id: int) -> void:
		starts.append(-1)


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var errors := 0
	var cases := ["row", "chapter", "legacy", "legacy_scene", "step", "background",
			"not_ready", "other_chapter", "next_step", "ordinary", "off", "cancel"]
	for version: String in [Player.PreludeGate.CHECKPOINT, Player.PreludeGate.CHECKPOINT_MOTION]:
		for scenario: String in cases:
			if not _check(version, scenario):
				printerr("FAIL ", version, " ", scenario)
				errors += 1
	print("Prelude quick restore guards ", cases.size() * 2, " errors ", errors)
	if not _check_checkpoint():
		printerr("FAIL shared Prelude checkpoint guard")
		errors += 1
	var lifecycle := ["ordinary", "paused", "retired", "no_frame", "repeat", "resume",
			"visit", "frame", "generation", "replacement", "close"]
	for prologue in [false, true]:
		for scenario: String in lifecycle:
			if not await _check_picker(prologue, scenario):
				printerr("FAIL picker ", prologue, " ", scenario)
				errors += 1
	print("Prelude picker cases ", lifecycle.size() * 2, " total errors ", errors)
	quit(0 if errors == 0 else 1)


func _check(version: String, scenario: String) -> bool:
	var player := Player.new()
	player._ui = UI.new()
	player.add_child(player._ui)
	player._ui.system_hub = UI.Hub.new()
	player.add_child(player._ui.system_hub)
	var opening := Chapter.new()
	player._prelude_opening = opening
	player.add_child(opening)
	var bridge := Bridge.new()
	player._motion_bridge = bridge
	player.add_child(bridge)
	var rating := player._age_rating
	rating.ready = scenario != "not_ready"
	player._all_ages = scenario != "off"
	var row := ROW + 1 if scenario in ["other_chapter", "cancel"] else ROW
	player.payload = {"schema": version, "identity": {"chapter_row": row},
		"reference": {"source": "Prelude", "scene": "chapter.sob", "step": "line-7"},
		"stage": {"pages": [{"background": {"source": {"parts": {"asset_key": "picture"}}}}]}}
	match scenario:
		"row", "other_chapter", "off":
			rating._prelude_chapter_ids[str(row)] = true
		"chapter":
			rating._chapter_ids[SCENE] = true
		"legacy", "legacy_scene":
			player.payload.identity["scene" if scenario == "legacy_scene" else "source_scene"] = "prior.sob"
			rating._chapter_ids["Prelude:prior.sob"] = true
		"step", "next_step":
			rating._scenes[SCENE] = {"full": false, "by_step": {"line-7": {"start": "line-7"}}}
			if scenario == "next_step":
				player.payload.reference.step = "line-8"
		"background":
			rating._protected_gallery_assets.picture = true
	var allow := scenario in ["next_step", "ordinary", "off"]
	var saved := player.payload.duplicate(true)
	player._held_gestures["joy-1-0"] = true
	var result := player._quick_load(KEY)
	if scenario == "cancel":
		var id := player._quick_load_owner
		var queued: bool = result.status == "accepted" and id != 0 and result.request_id == id \
				and player._ui.quick_held.has("joy-1-0") and player._held_gestures.is_empty() \
				and not player.cancel_quick_storage(id + 1) and player.cancel_quick_storage(id)
		player._finish_quick_input(false)
		var cancelled := player._quick_load_owner == 0 and not player._storage_busy and opening.attempts == 0
		player.free()
		return queued and cancelled
	var ok: bool = result.status == ("loaded" if allow else "denied") and player.payload == saved \
			and opening.attempts == int(allow) and bridge.retires == int(allow) and player._quick_load_owner == 0
	if not allow:
		ok = ok and result.message == Player.AgeRating.SAVE_NOTE and player._held_gestures.has("joy-1-0") \
				and player._ui.quick_held.is_empty()
	player.free()
	return ok


func _check_checkpoint() -> bool:
	var player := Player.new()
	player._navigation = Player.Navigation.new()
	player.add_child(player._navigation)
	player._age_rating.ready = true
	player._age_rating._prelude_chapter_ids["0"] = true
	var picker := Picker.new()
	picker._checkpoint_locked = player._prelude_begin_options({}).checkpoint_locked
	# An existing engine-readable packet stands in for both tiny source
	# records. Exercise the ordinary file checks without loading a scene.
	var pin := {"file": "eyes.idx", "sha256": FileAccess.get_sha256("res://fast/eyes.idx")}
	var entry := {"scene": "chapter.sob", "source_sha256": pin.sha256}
	picker._chapter_routes._contract = {"chapter_table": [{"entry": entry}]}
	picker._shell.base = "res://fast"
	picker._shell.scene_index[entry.scene] = entry.merged({"stage_adapter": "p01",
			"execution": pin, "stage_program": pin})
	var mark := {"schema": Player.PreludeGate.CHECKPOINT, "identity": {"chapter_row": 0},
			"reference": {"source": "Prelude", "scene": entry.scene, "step": "line-7"}}
	var ok: bool = not pin.sha256.is_empty() and not picker._checkpoint_item(mark, 0).is_empty()
	player._all_ages = true
	ok = ok and picker._checkpoint_item(mark, 0).is_empty()
	player._all_ages = false
	ok = ok and not picker._checkpoint_item(mark, 0).is_empty()
	player.free()
	ok = ok and picker._checkpoint_item(mark, 0).is_empty()
	picker.free()
	return ok


func _check_picker(prologue: bool, scenario: String) -> bool:
	var owner := Picker.new()
	root.add_child(owner)
	var panel := Control.new()
	owner.add_child(panel)
	owner._service_panel = panel
	owner._active = scenario != "retired"
	owner._product_chapters = true
	owner._six_gate._contract = {"chapters": [{"scene": "chapter.sob"}]}
	owner._flags["63"] = 0
	owner._visit = "one"
	if scenario != "no_frame":
		owner._frames.append({"visit_id": owner._visit})
	if scenario == "paused":
		owner.set_paused(true)
	if prologue:
		owner._pick_product_prologue(panel, owner._generation)
	else:
		owner._pick_product_chapter(0, false, panel, owner._generation)
	var replacement: Control
	match scenario:
		"repeat":
			owner._pick_product_chapter(0, false, panel, owner._generation)
			owner._pick_product_prologue(panel, owner._generation)
		"resume":
			owner.set_paused(true)
		"visit":
			owner._next_visit()
		"frame":
			owner._frames[0] = owner._frames[0].duplicate()
		"generation":
			owner._generation += 1
		"replacement":
			replacement = Control.new()
			owner.add_child(replacement)
			owner._service_panel = replacement
		"close":
			owner._active = false
	await process_frame
	await process_frame
	var ok := true
	if scenario == "resume":
		ok = owner.starts.is_empty()
		owner.set_paused(false)
		await process_frame
		await process_frame
	if scenario in ["paused", "retired", "no_frame"]:
		ok = ok and is_instance_valid(panel) and panel == owner._service_panel
	elif scenario == "replacement":
		ok = ok and is_instance_valid(replacement) and replacement == owner._service_panel
	if scenario in ["ordinary", "repeat", "resume"]:
		ok = ok and owner.starts == [-1 if prologue else 0]
	else:
		ok = ok and owner.starts.is_empty() and owner._product_row == -1 and owner._product_chapters
	owner.free()
	return ok
