extends SceneTree
## Exercise the actual deferred callbacks without installing a player or
## loading progress. Keep a record even after queue_free() has run.

class Handoff:
	extends "res://formal/title_startup.gd"

	var calls: Array[String] = []
	var held := false

	func _enter_tree() -> void:
		Input.joy_connection_changed.connect(_opening.joy_connection_changed)

	func _ready() -> void:
		set_process(false)

	func _has_pressed_button() -> bool:
		return held

	func _request_player() -> bool:
		calls.append("requested")
		return true

	func _take_player() -> Node:
		calls.append("installed")
		return null

	func _show_load_failure() -> void:
		_load_failed = true


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var scene := load("res://formal/title_startup.tscn") as PackedScene
	var draw := RenderingServer.render_loop_enabled
	var can_draw := draw and DisplayServer.window_can_draw(root.get_window_id())
	var failures := 0
	for mode in ["normal", "no_draw", "release", "close_held", "remove", "reenter", "queued", "opening"]:
		var title := scene.instantiate() as Control
		title.set_script(Handoff)
		root.add_child(title)
		var calls: Array = title.calls
		var expected := []
		if mode == "no_draw":
			RenderingServer.render_loop_enabled = false
		if mode == "opening":
			title._request_player_after_bg01()
			if not can_draw:
				expected.append("requested")
		else:
			title.held = mode in ["release", "close_held"]
			title._install_after_title_frame()
		if title.held:
			for frame in 2:
				await process_frame
			if not calls.is_empty():
				printerr("Handoff while an input was held in ", mode)
				failures += 1
			title.held = false
		if mode in ["remove", "reenter", "close_held", "opening"]:
			root.remove_child(title)
			if mode == "reenter":
				root.add_child(title)
		elif mode == "queued":
			title.queue_free()
		else:
			expected.append("installed")
		for frame in 4:
			await process_frame
		if calls != expected:
			printerr("Title handoff ", mode, " got ", calls, " expected ", expected)
			failures += 1
		if is_instance_valid(title):
			title.free()
		RenderingServer.render_loop_enabled = draw
	print("Title handoff 8 cases, drawing ", can_draw, ", errors ", failures)
	quit(0 if not failures else 1)
