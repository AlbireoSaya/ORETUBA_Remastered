extends SceneTree
## Time both creation and the first draw of a new row. No stories or media.
const Paper := preload("res://formal/ui/ending/paper.gd")
const TITLES := ["CG 鉴赏", "场景回想", "音乐", "影片", "语音收藏", "结局鉴赏"]
const SPANS := [158, 165, 115, 115, 165, 165]


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var canvas := Control.new()
	root.add_child(canvas)
	var callback := func(): pass
	var visible := DisplayServer.get_name() != "headless"
	var errors := 0
	for mode in ["tab", "action", "control"]:
		var setup := []
		var drawn := []
		for sample in 10:
			await process_frame
			var start := Time.get_ticks_usec()
			for i in TITLES.size():
				var bounds := Rect2(20 + 205 * (i % 3), 30 + 64 * (i / 3), SPANS[i], 46)
				match mode:
					"tab":
						Paper.tab(canvas, TITLES[i], bounds, callback, i == 3)
					"action":
						Paper.action(canvas, TITLES[i], bounds, callback, "flat", "heart", 23)
					"control":
						Paper.control(canvas, TITLES[i], bounds, callback, "heart", 23)
			var elapsed := Time.get_ticks_usec() - start
			if visible:
				await RenderingServer.frame_post_draw
			if sample:
				setup.append(elapsed / 1000.0)
				if visible:
					drawn.append((Time.get_ticks_usec() - start) / 1000.0)
			for i in TITLES.size():
				var button := canvas.get_child(0) as Button
				if not button.clip_text or button.size != Vector2(SPANS[i], 46) or button.text != TITLES[i]:
					errors += 1
				button.free()
		setup.sort()
		drawn.sort()
		print("CAPTIONS ", mode, " setup_ms ", setup[4], " through_draw_ms ", drawn[4] if visible else "n/a")
	canvas.free()
	quit(1 if errors else 0)
