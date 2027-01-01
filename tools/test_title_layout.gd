extends SceneTree
## Early layout can change font metrics and icon alignment. Compare to the
## normal in-tree build on this platform, including an immediate open.

var _checked := 0


func _initialize() -> void:
	_run.call_deferred()


func _same(a: Node, b: Node) -> bool:
	_checked += 1
	if a.get_child_count() != b.get_child_count() or a.get_class() != b.get_class() \
			or (not str(a.name).begins_with("@") and a.name != b.name):
		printerr("Different node structure at ", a.get_path())
		return false
	if a is Control:
		var fields := ["position", "size", "visible", "mouse_filter", "focus_mode", "tooltip_text"]
		if a is Button:
			fields.append_array(["disabled", "button_pressed", "text", "icon_alignment"])
		elif a is Label:
			fields.append_array(["text", "horizontal_alignment"])
		elif a is Range:
			fields.append_array(["min_value", "max_value", "step", "value"])
		for field: String in fields:
			if a.get(field) != b.get(field):
				printerr("Different ", field, " at ", a.get_path(), " ", a.get(field), " / ", b.get(field))
				return false
	for i in a.get_child_count():
		if not _same(a.get_child(i), b.get_child(i)):
			return false
	return true


func _run() -> void:
	var ok := true
	for panel in ["storage", "preferences"]:
		var scene := load("res://formal/ui/%s.tscn" % panel) as PackedScene
		var direct := scene.instantiate()
		var staged := scene.instantiate()
		var left := Control.new()
		var right := Control.new()
		left.size = Vector2(1440, 1080)
		right.size = left.size
		left.add_child(direct)
		right.add_child(staged)
		staged.prepare_layout()
		staged.prepare_layout()
		root.add_child(left)
		root.add_child(right)
		await process_frame
		ok = _same(direct, staged) and ok
		for instance in [direct, staged]:
			if panel == "storage":
				instance.open_storage("load", [])
			else:
				instance.open_settings("对白")
		for i in 12:
			await process_frame
		ok = _same(direct, staged) and ok
		for instance in [direct, staged]:
			if panel == "storage":
				instance._change_page(1)
			else:
				instance._activate(7)
		await process_frame
		ok = _same(direct, staged) and ok
		direct.close()
		staged.close()
		left.free()
		right.free()
	for i in 4:
		await process_frame
	print("Title panel layout ", "PASS" if ok else "FAIL", " nodes checked ", _checked)
	quit(0 if ok else 1)
