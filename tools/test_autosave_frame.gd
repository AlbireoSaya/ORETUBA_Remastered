extends SceneTree
## Run the real frame callbacks and thumbnail capture. The fake player
## records summaries in memory, without choosing or writing disk slots.
const Store := preload("res://formal/player_storage.gd")

class Hub:
	extends "res://system/hub.gd"

	func _pick(_banks: Array, _write: bool, _all_quick := false) -> String:
		return "auto-01"


class Player:
	extends Node
	var hub := Hub.new()
	var _state := {"kind": "line"}
	var _restoring := false
	var _prelude_restore_pending := false
	var _storage_busy := false
	var _playing := true
	var _overlay: Control
	var _speaker := Label.new()
	var values := {"show_tips": false, "thumbnail": true}
	var feedback := ColorRect.new()
	var sidebar := Control.new()
	var writes: Array[Dictionary] = []

	func _init() -> void:
		for node: Control in [_speaker, feedback, sidebar]:
			add_child(node)
			node.hide()
		feedback.size = Vector2(2048, 1536)
		feedback.color = Color.RED
		hub.host = self
		hub.ui = self
		add_child(hub)

	func _ready() -> void:
		hub.set_process(false)
		hub.set_process_input(false)

	func _slot_access_allowed(mode: String) -> bool:
		return mode == "save"

	func _bookmark() -> Dictionary:
		return _state

	func _write_slot(key: String, _checkpoint: Dictionary, _expected: Dictionary, _done: Callable) -> Dictionary:
		var summary := {}
		hub.enrich(key, summary)
		writes.append(summary)
		return {"status": "saved"}

	func can_save() -> bool:
		return true


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var enabled := RenderingServer.render_loop_enabled
	var drawing := enabled and DisplayServer.window_can_draw(root.get_window_id())
	var story := ColorRect.new()
	story.color = Color.GREEN
	story.size = Vector2(2048, 1536)
	root.add_child(story)
	var errors := 0
	var cases := ["normal", "feedback", "suspended", "resumed", "no_thumbnail", "remove",
		"reenter", "queued", "close", "late_close", "state", "ticket", "mode", "restore"]
	for mode: String in cases:
		var player := Player.new()
		root.add_child(player)
		var writes := player.writes
		var hub := player.hub
		hub._capture = PackedByteArray([1, 2, 3])
		hub._pending = {"state": player._state, "scene": "one", "choice": "", "mode": Store.active_mode()}
		if mode in ["suspended", "resumed"]:
			RenderingServer.render_loop_enabled = false
		if mode == "feedback":
			player.feedback.show()
		if mode == "no_thumbnail":
			player.values.thumbnail = false
		if mode == "late_close":
			var frame := RenderingServer.frame_post_draw if drawing else process_frame
			frame.connect(player.queue_free, CONNECT_ONE_SHOT)
		hub._autosave(hub._pending)
		match mode:
			"resumed": RenderingServer.render_loop_enabled = enabled
			"remove", "reenter":
				player.remove_child(hub)
				if mode == "reenter":
					player.add_child(hub)
			"queued": hub.queue_free()
			"close": player.queue_free()
			"state": player._state = player._state.duplicate()
			"ticket": hub._pending = hub._pending.duplicate()
			"mode": hub._pending.mode = "inactive"
			"restore": player._restoring = true
		for frame in 4:
			await process_frame
		var valid: bool = mode in ["normal", "feedback", "suspended", "resumed", "no_thumbnail"]
		var ok := writes.size() == int(valid)
		if ok and valid:
			if drawing and mode in ["normal", "feedback"]:
				var packet: PackedByteArray = writes[0].get("thumbnail", PackedByteArray())
				var image := Image.new()
				ok = packet.size() > 3 and image.load_jpg_from_buffer(packet) == OK
				if ok:
					# The red feedback bar must not cover the green story.
					var pixel := image.get_pixelv(image.get_size() / 2)
					ok = pixel.g > .8 and pixel.r < .2 and player.feedback.modulate == Color.WHITE
			else:
				ok = not writes[0].has("thumbnail")
		if not ok:
			printerr("Autosave frame ", mode, " writes ", writes.size())
			errors += 1
		if mode == "remove":
			hub.free()
		if is_instance_valid(player):
			player.free()
		RenderingServer.render_loop_enabled = enabled
	story.free()
	print("Autosave frame ", cases.size(), " cases, drawing ", drawing, ", errors ", errors)
	quit(0 if not errors else 1)
