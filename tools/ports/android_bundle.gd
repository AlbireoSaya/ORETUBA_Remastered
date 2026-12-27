extends "res://ports/start.gd"
## In the signed offline edition the game data stays inside the installed APK.
## Only the app's private user:// tree is writable.
const BUNDLED_ROOT := "res://wingless-data"


func _startup() -> void:
	_content = BUNDLED_ROOT
	# The builder replaces the 16 size checks in its private staging copy.
	# Avoid parsing or hashing the entire media manifest at launch.
	if OS.has_feature("android") and OS.has_feature("wingless_apk") \
			and Install.existing_beta(_content) and Paths.select_content(_content):
		_launch()
		return
	push_error("Wingless offline resources are unavailable.")
	var info := Label.new()
	info.theme = preload("res://formal/ui/h12.gd").GAME_THEME
	info.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	info.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	info.add_theme_font_size_override("font_size", 30)
	info.add_theme_color_override("font_color", Color("#87323d"))
	info.text = "无法读取安装包中的游戏数据。\n请校验 APK 后，使用相同签名的完整安装包覆盖安装。\n请勿卸载或清除应用数据，以免丢失存档。"
	add_child(info)
	info.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
