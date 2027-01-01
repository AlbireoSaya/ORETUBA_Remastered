extends SceneTree
## An immediate fade schedules its return for the end of the frame.
## Loading a different visit in the meantime must leave its textbox alone.
class Recorder:
	extends "res://formal/player.gd"
	var results := []

	func _complete_host_action(token: Variant, _action: Dictionary, result: Dictionary) -> void:
		results.append([token, result.status])


var player := Recorder.new()
var checks := 0
var failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _check(value: bool, label: String) -> void:
	checks += 1
	if not value:
		printerr("Dialogue fade failed ", label)
		failures += 1


func _begin(ota: bool, token: String, immediate: bool) -> void:
	player._action_token = token
	player._dialogue.show()
	if ota:
		player._force_skip_keys = {"ctrl": true} if immediate else {}
		player._force_skip_advanced = immediate
		var action := {"command": "ota.gallery_message_fade", "origin": {"site": {"opcode": 113, "offset": 13153}},
			"args": {"duration_ms": 750, "owner": "ota-gallery-message-window"}}
		player._state = {"source": "OTA", "scene": "sc_04", "action": action}
		player._begin_ota_message_fade(token, action)
	else:
		var action := {"command": "ot.chapter01_dialogue_fade",
			"args": {"duration_ms": 350, "immediate": immediate, "chapter_pc": 5700}}
		player._state = {"source": "OT", "scene": "s01_01a.sob", "action": action}
		player._begin_chapter_dialogue_fade(token, action)


func _run() -> void:
	player._dialogue = Control.new()
	player.add_child(player._dialogue)
	for ota in [false, true]:
		var scene := "sc_04" if ota else "s01_01a"
		for token in ["other", "same"]:
			player.results.clear()
			_begin(ota, "same", true)
			_begin(ota, token, false)
			var current := player._ota_message_fade if ota else player._chapter_fade
			await process_frame
			await process_frame
			_check(player.results.is_empty(), scene + " stale return " + token)
			_check(player._dialogue.visible and not current.is_empty() and current.elapsed == 0.0
					and is_same(current, player._ota_message_fade if ota else player._chapter_fade),
					scene + " hid replacement " + token)
			if not player.results.is_empty():
				continue
			if ota:
				current.elapsed = 0.75
				player._retire_ota_message_fade("natural", "")
			else:
				player._tick_chapter_dialogue_fade(0.35)
				player._tick_chapter_dialogue_fade(0.01)
			_check(player.results == [[token, "natural" if ota else "complete"]]
					and not player._dialogue.visible, scene + " natural return")
		player.results.clear()
		_begin(ota, "fast", true)
		await process_frame
		await process_frame
		_check(player.results == [["fast", "fast_entry" if ota else "complete"]]
				and not player._dialogue.visible, scene + " immediate return")
	player.free()
	print("Dialogue fades ", checks, " checks, failures ", failures)
	quit(1 if failures else 0)
