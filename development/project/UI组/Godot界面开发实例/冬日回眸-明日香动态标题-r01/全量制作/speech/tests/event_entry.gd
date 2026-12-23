extends RefCounted

# Dispatch locally in the private project window. Record the first ready post-draw frame
# before PNG compression, and retain the later readback completion time separately.
const KEY := "cg:ai_07"

func click(host, point: Vector2) -> void:
	var motion := InputEventMouseMotion.new()
	motion.position = point
	motion.global_position = point
	host.root.push_input(motion, true)
	for down: bool in [true, false]:
		var event := InputEventMouseButton.new()
		event.position = point
		event.global_position = point
		event.button_index = MOUSE_BUTTON_LEFT
		event.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
		event.pressed = down
		host.root.push_input(event, true)

func arrive(host, label: String, tab: String, point: Vector2) -> Dictionary:
	var start := Time.get_ticks_usec()
	click(host, point)
	var clicked := Time.get_ticks_usec() - start
	var drawn := 0
	var first := 0
	var target := ""
	while Time.get_ticks_usec() - start < 18000000:
		await host._frames(1)
		var elapsed := Time.get_ticks_usec() - start
		drawn += 1
		if drawn == 1:
			first = elapsed
		var now: Dictionary = host.state()
		target = str(now.get("id", ""))
		if now.get("tab", "") != tab:
			break
		var stage: Dictionary = now.get("stage", {})
		if stage.get("ready", false) and stage.get("id", "") == target:
			var pixels: Image = host.root.get_texture().get_image()
			var done := Time.get_ticks_usec() - start
			var voice: Dictionary = now.get("audio", {})
			var event := tab == "cg"
			var trace := {
				"ok": not event or (target == KEY and voice.is_empty() and int(stage.get("people", 0)) > 0),
				"id": target, "dispatched_us": clicked, "first_frame_us": first, "ready_frame_us": elapsed,
				"pixels_available_us": done, "frames": drawn, "window": [pixels.get_width(), pixels.get_height()],
				"audio": voice, "stage": stage, "wire": host.gallery.wire
			}
			if event:
				host.snap(label, {"entry": trace}, pixels)
			return trace
	return {"ok": false, "target": target, "frames": drawn, "dispatched_us": clicked}

func run(host) -> Dictionary:
	var report := {"ok": false}
	var sheet = host.gallery._sheet
	var event_point := Vector2(638, 51)
	var portrait_point := Vector2(451, 51)
	if sheet._at(event_point) != "cg" or sheet._at(portrait_point) != "portraits":
		return report
	report.first = await arrive(host, "event-first", "cg", event_point)
	if not report.first.ok:
		return report
	await host._frames(3)
	report.leave = await arrive(host, "event-leave", "portraits", portrait_point)
	if not report.leave.ok:
		return report
	await host._frames(3)
	report.repeat = await arrive(host, "event-return", "cg", event_point)
	if not report.repeat.ok:
		return report
	await host.key(KEY_F4)
	if not host.state().paused:
		return report
	var rest: String = host.stamp()
	# key() sends one down frame and keeps two frames after release.
	var wire_start := Time.get_ticks_usec()
	await host.key(KEY_F3)
	var on_elapsed := Time.get_ticks_usec() - wire_start
	var wire: String = host.stamp()
	var enabled: bool = host.gallery.wire
	host.snap("event-wire", {"id": KEY, "wire": enabled})
	wire_start = Time.get_ticks_usec()
	await host.key(KEY_F3)
	var off_elapsed := Time.get_ticks_usec() - wire_start
	var restored: String = host.stamp()
	report.f3 = {"active": enabled, "before": rest, "during": wire, "after": restored, "on_key_us": on_elapsed, "off_key_us": off_elapsed, "settle_frames": 3}
	report.ok = enabled and not host.gallery.wire and host.state().id == KEY and rest != wire and rest == restored
	return report

