extends Node

var game: Control
var trial: String
var expected_scene: String
var output: String
var deadline: int

func _ready() -> void:
	run.call_deferred()

func click(control: Control) -> void:
	var center := control.get_global_rect().get_center()
	for down: bool in [true, false]:
		var e := InputEventMouseButton.new()
		e.position = center
		e.global_position = center
		e.button_index = MOUSE_BUTTON_LEFT
		e.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
		e.pressed = down
		get_viewport().push_input(e, true)
		await get_tree().process_frame

func run() -> void:
	var args := OS.get_cmdline_user_args()
	trial = args[0].trim_prefix("--check-trial=")
	expected_scene = "s01_01a.sob" if trial == "trial-ot-s01" else "11_1a"
	output = OS.get_user_data_dir()
	deadline = Time.get_ticks_msec() + 40000
	game = get_parent()
	var row: VBoxContainer = game.get_node("Title/Card/Products")
	while row.get_child_count() < 5 and Time.get_ticks_msec()<deadline:
		await get_tree().process_frame
	# The diagnostic enters its explicit test list without changing the title Start action.
	game.get_node("Title").show_products()
	var button: Button
	for item: Button in row.get_children():
		if item.get_meta("product_id") == trial:
			button = item
	if not button or not button.is_visible_in_tree() or button.disabled:
		printerr("Title button unavailable")
		get_tree().quit(5)
		return
	await get_tree().process_frame
	await click(button)
	var seen := []
	var body: RichTextLabel = game.get_node("Story/Dialogue/Message")
	while Time.get_ticks_msec()<deadline and seen.size()<3:
		await get_tree().process_frame
		var event: Dictionary = game.current_state()
		if event.get("kind") == "blocked":
			printerr("Blocked: ",event.get("reason"))
			break
		if event.get("kind") != "line" or event.get("scene") != expected_scene or not body.is_visible_in_tree():
			continue
		var id := str(event.get("step"))
		if body.visible_characters >= 0 or body.get_parsed_text().is_empty():
			continue
		if seen.is_empty() or seen.back().step != id:
			seen.append({"step":id,"text":body.get_parsed_text()})
			if seen.size()==3:
				break
			await click(body)
	if seen.size()!=3:
		printerr("Did not reach three lines: ",seen," last=",game.current_state().get("step")," kind=",game.current_state().get("kind"))
		get_tree().quit(6)
		return
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png(output.path_join("dialogue.png"))
	var file := FileAccess.open(output.path_join("receipt.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify({"button":button.text,"scene":expected_scene,"lines":seen}, "  "))
	file.close()
	print("Title click and dialogue advance OK ",trial," ",seen.map(func(x):return x.step))
	get_tree().quit(0)
