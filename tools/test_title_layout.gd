extends SceneTree
## Early layout can change font metrics and icon alignment. Compare to the
## normal in-tree build on this platform, including an immediate open.

const H := preload("res://formal/ui/h12.gd")
const ORIGINAL_FONTS := {
	"storage": ["Microsoft YaHei", "Noto Sans CJK SC", "SimHei"],
	"preferences": ["Microsoft YaHei", "Microsoft YaHei UI", "Noto Sans CJK SC", "SimHei"],
	"sans": ["Microsoft YaHei", "Microsoft YaHei UI", "Noto Sans SC", "Noto Sans CJK SC", "DengXian", "SimHei"]
}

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


func _matches_face(key: String, face: Font) -> bool:
	var original := SystemFont.new()
	original.font_names = PackedStringArray(ORIGINAL_FONTS[key])
	if face == null or original.get_font_name() != face.get_font_name():
		printerr("Different font family for ", key)
		return false
	for size in [18, 20, 22]:
		var sample := "确定・返回　読み込み 012Abc"
		if original.get_string_size(sample, HORIZONTAL_ALIGNMENT_LEFT, -1, size) != \
				face.get_string_size(sample, HORIZONTAL_ALIGNMENT_LEFT, -1, size):
			printerr("Different font metrics for ", key, " at ", size)
			return false
	return true


func _run() -> void:
	# Loading scripts for export or on a worker must not replace the authored
	# styles. The first panel installs the runtime theme on the main thread.
	var theme := H.GAME_THEME
	var ok := not theme.has_stylebox("panel", "TooltipPanel")
	if not ok:
		printerr("Runtime tooltip already installed before any UI was built")
	ok = _matches_face("sans", H.sans()) and ok
	var body := H.GAME_THEME.default_font as SystemFont
	# A missing font should keep its own fallback list. If a game font is
	# installed, a second request for that family should not load it again.
	var missing := PackedStringArray(["Wingless nonexistent test font"])
	var fallback := H.system_face(missing) as SystemFont
	ok = ok and fallback != null and fallback != body and fallback.font_names == missing
	for family in body.font_names:
		if not OS.get_system_font_path(family).is_empty():
			ok = ok and H.system_face(PackedStringArray([family])) == body
			break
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
		var tooltip := theme.get_stylebox("panel", "TooltipPanel")
		ok = ok and theme.has_stylebox("panel", "TooltipPanel") and theme.get_font("font", "TooltipLabel") == H.sans()
		ok = ok and staged.theme.get_font("font", "TooltipLabel") == H.sans()
		staged.prepare_layout()
		ok = _matches_face(panel, staged.theme.default_font) and ok
		root.add_child(left)
		root.add_child(right)
		await process_frame
		ok = ok and theme.get_stylebox("panel", "TooltipPanel") == tooltip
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
