extends SceneTree
## Use --main-pack Wingless.pck on a Linux desktop in a fresh XDG_DATA_HOME.
## The test runs only the install screen. No game files are needed.
var _errors := 0


func _initialize() -> void:
	_check("--choose-content" in OS.get_cmdline_user_args(), "test requires --choose-content")
	if _errors:
		quit(2)
		return
	_run.call_deferred()


func _check(ok: bool, description: String) -> void:
	if not ok:
		printerr("FAIL ", description)
		_errors += 1


func _test_documents() -> void:
	var app := load("res://ports/start.gd") as Script
	var inbox := "user://导入分卷"
	var top := "user://first.wld"
	var inside := inbox.path_join("copy.WLD")
	var other := inbox.path_join("untouched.txt")
	if DirAccess.dir_exists_absolute(inbox) or FileAccess.file_exists(inbox) or FileAccess.file_exists(top):
		_check(false, "require an empty test documents directory")
		return
	app._prepare_inbox()
	for path in [top, inside, other]:
		var out := FileAccess.open(path, FileAccess.WRITE)
		if not out:
			_check(false, "write document fixture")
			return
		out.store_string("fixture")
		out.close()
	app._prepare_inbox()
	var files: PackedStringArray = app._document_volumes()
	_check(files.size() == 2 and files.has(top) and files.has(inside), "Files and Finder volume discovery")
	for path in [top, inside, other]:
		_check(FileAccess.get_file_as_string(path) == "fixture", "original document preserved")
		DirAccess.remove_absolute(path)
	DirAccess.remove_absolute(inbox)


func _run() -> void:
	_test_documents()
	var app: Node = load("res://ports/start.gd").new()
	var prior := OS.low_processor_usage_mode
	root.add_child(app)
	for i in 10:
		await process_frame
	var screen := DisplayServer.screen_get_usable_rect(root.current_screen)
	var view: Control = app._view
	_check(view._total == 12 and view._complete == 0, "initial 12-volume plan")
	_check(not DirAccess.dir_exists_absolute(app.PICKER_MARKER), "fresh picker state")
	if _errors == 0:
		_check(DirAccess.make_dir_absolute(app.PICKER_MARKER) == OK, "mark external picker")
		var partial := {"ok": true, "ready": false, "completed": 1, "total": 12, "next_file": "Wingless-002.wld"}
		app._refresh(partial, app._take_picker_marker())
		_check(view._complete == 1 and view._status.text.contains("中断") \
			and view._status.text.contains("002.wld"), "resume after picker process loss")
		_check(not app._take_picker_marker(), "interrupted selection notice is one-shot")
		app._refresh(app.Install.status(app._content))
		_check(not view._status.text.contains("中断"), "clean startup")
	_check(OS.low_processor_usage_mode, "low-activity setup")
	for button: Button in [view._folder, view._volumes]:
		# get_screen_transform() on an embedded popup uses logical units.
		# Compare the physical client area after the window's stretch.
		var rect := root.get_final_transform() * button.get_global_transform_with_canvas() * Rect2(Vector2.ZERO, button.size)
		rect.position += Vector2(root.position)
		print("Display ", screen, " / ", root.size, " / ", button.text, " ", rect)
		_check(button.is_visible_in_tree() and not button.disabled, "enabled action")
		if DisplayServer.get_name() != "headless":
			_check(Rect2(screen).encloses(rect), "first-run button outside usable screen")
	app._dropped(PackedStringArray([OS.get_user_data_dir()]))
	_check(not app._starting and view._status.text.contains("没有找到"), "invalid folder")
	var bad := "user://test_invalid_volume.tmp"
	_check(not FileAccess.file_exists(bad), "require isolated directory")
	if _errors == 0:
		var file := FileAccess.open(bad, FileAccess.WRITE)
		file.store_line("Wrong volume")
		file.close()
		app._dropped(PackedStringArray([bad]))
		_check(view._cancel.visible and not view._volumes.visible, "busy controls")
		for i in 240:
			if not app._busy():
				break
			await process_frame
		_check(not app._busy() and not app._starting, "worker exited")
		_check(view._status.text.contains("001.wld") and view._complete == 0, "invalid volume")
		_check(not DirAccess.dir_exists_absolute(app._content), "invalid data was not installed")
		# A conflicting content folder must not be reported as a selection error.
		var batch := PackedStringArray([bad, bad])
		_check(app._install(batch, true).error.contains("连续分卷"), "invalid selection")
		if DirAccess.make_dir_absolute(app._content) == OK:
			var conflict: Dictionary = app.Install.status(app._content)
			_check(not conflict.ok and app._install(batch, true).error == conflict.error,
				"multiple selection preserves the original install error")
			_check(DirAccess.remove_absolute(app._content) == OK, "empty conflict fixture")
		else:
			_check(false, "create conflicting content folder")
		DirAccess.remove_absolute(ProjectSettings.globalize_path(bad))
		app._record(3500000000, 7000000000, true)
		view.report(app._done, app._total, app._verifying)
		_check(view._count.text.contains("50%"), "64-bit verification progress")
	app.free()
	await process_frame
	_check(OS.low_processor_usage_mode == prior, "restore power mode")
	if not _errors:
		print("PASS setup, desktop controls, invalid content and verification progress")
	quit(1 if _errors else 0)
