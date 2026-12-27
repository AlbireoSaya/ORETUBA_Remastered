extends SceneTree
## Rasterize the launcher artwork from its SVG source in the isolated export project.
const MARK := '<g id="plane">'
const MONO := '<path fill="#fff" d="M162 480 844 191 419 522Z M445 542 844 191 448 796Z M515 601 844 191 733 769Z"/>'
const LAUNCH := '<path fill="#60c8e9" d="M162 480 844 191 423 542Z"/><path fill="#2d8cc2" d="M423 542 844 191 448 796Z"/><path fill="#125484" d="M517 598 844 191 448 796Z"/><path fill="#18a6c9" d="M517 598 844 191 733 769Z"/>'


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 1 or not FileAccess.file_exists("res://.stage/export.json"):
		quit(2)
		return
	var svg := FileAccess.get_file_as_string("res://icon.svg")
	var parts := svg.split(MARK)
	if parts.size() != 2:
		quit(1)
		return
	var ok := false
	if args[0] == "Android":
		# Keep the wing tips inside the 66 dp circular safe zone of a 108 dp icon.
		var plane := parts[1].get_slice("</g>", 0)
		var background := parts[0].get_slice("<path fill=\"none\"", 0) + "</svg>"
		ok = _emit("background", background, 432, true) \
			and _emit("foreground", _layer(plane), 432) \
			and _emit("mono", _layer(MONO), 432) \
			and _emit("launch", _layer(LAUNCH), 432)
	elif args[0] == "iOS":
		ok = _emit("ios", svg, 1024, true) \
			and _emit("launch2", _layer(LAUNCH), 288) \
			and _emit("launch3", _layer(LAUNCH), 432)
	quit(0 if ok else 1)


func _layer(shapes: String) -> String:
	return '<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="-275 -275 1575 1575">' + shapes + "</svg>"


func _emit(stem: String, code: String, side: int, opaque := false) -> bool:
	var png := Image.new()
	if png.load_svg_from_string(code, side / 1024.0) != OK or png.get_size() != Vector2i(side, side):
		return false
	if opaque:
		if png.detect_alpha() != Image.ALPHA_NONE:
			return false
		png.convert(Image.FORMAT_RGB8)
	return png.save_png("res://.stage/" + stem + ".png") == OK
