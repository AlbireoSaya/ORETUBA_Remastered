extends SceneTree
## Construct fresh panels with the production theme. The elapsed time through
## the first draw is inclusive. Layout and pixel hashes are taken separately.
const H := preload("res://formal/ui/h12.gd")
const Flow := preload("res://flowchart/flow_screen.gd")
const Speech := preload("res://formal/ui/speech_log.tscn")
const Settings := preload("res://formal/ui/preferences.tscn")
const Storage := preload("res://formal/ui/storage.tscn")
const Motion := preload("res://system/motion_sheet.gd")


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	H.install_theme()
	var drawing := DisplayServer.get_name() != "headless" and RenderingServer.render_loop_enabled
	var report := {"build_us": {}, "draw_us": {}, "layout": {}, "screen": {}}
	var owner := Settings.instantiate()
	root.add_child(owner)
	owner.hide()
	for group in ["flow", "log", "settings", "storage", "motion"]:
		var build := []
		var draw := []
		for trial in (4 if group == "settings" else 6):
			await process_frame
			var start := Time.get_ticks_usec()
			var page
			match group:
				"flow": page = Flow.new()
				"log": page = Speech.instantiate()
				"settings": page = Settings.instantiate()
				"storage": page = Storage.instantiate()
				"motion": page = Motion.new()
			root.add_child(page)
			if group == "settings":
				page._ensure_pages()
				page._refresh()
			elif group == "motion":
				page.position = Vector2(120, 100)
				page._build(owner)
			page.show()
			var elapsed := Time.get_ticks_usec() - start
			if drawing:
				await RenderingServer.frame_post_draw
			if trial > 0:
				build.append(elapsed)
				if drawing:
					draw.append(Time.get_ticks_usec() - start)
			if trial == 1:
				await process_frame
				report.layout[group] = _layout(page)
				if drawing:
					await RenderingServer.frame_post_draw
					var digest := HashingContext.new()
					digest.start(HashingContext.HASH_SHA256)
					digest.update(root.get_texture().get_image().get_data())
					report.screen[group] = digest.finish().hex_encode()
			page.free()
		report.build_us[group] = build
		report.draw_us[group] = draw
	owner.free()
	await process_frame
	print("UI_BUILD ", JSON.stringify(report))
	quit()


func _layout(page: Control) -> String:
	var positions := []
	for node: Control in page.find_children("*", "Control", true, false):
		var label := str(node.text) if node is Label or node is Button else ""
		positions.append([node.position, node.size, node.get_combined_minimum_size(), node.visible, label])
	return JSON.stringify(positions).sha256_text()
