extends SceneTree
const Notes := preload("res://formal/ui/h12_notes.gd")
const H := preload("res://formal/ui/h12.gd")
const Sheet := preload("res://formal/ui/h12_reading_note.gd")
var errors := 0
var total := 0
var captures := []

func _initialize() -> void:
	run.call_deferred()

func check(valid: bool, label: String) -> void:
	total += 1
	if not valid:
		errors += 1
		print("FAIL ",label)

func shape(item: Control, rel: Control) -> PackedVector2Array:
	var corners := PackedVector2Array([Vector2.ZERO, Vector2(item.size.x,0),item.size,Vector2(0,item.size.y)])
	var x := rel.get_global_transform().affine_inverse()*item.get_global_transform()
	return x*corners

func overlaps(a: Control,b: Control,rel: Control) -> bool:
	return not Geometry2D.intersect_polygons(shape(a,rel),shape(b,rel)).is_empty()

func feed(pos: Vector2,down: bool) -> void:
	var motion := InputEventMouseMotion.new()
	motion.position = pos
	root.push_input(motion,true)
	var mouse := InputEventMouseButton.new()
	mouse.pressed = down
	mouse.position = pos
	mouse.button_index = MOUSE_BUTTON_LEFT
	root.push_input(mouse,true)

func run() -> void:
	# Use the real Dialogue and Choice nodes (including native Actions). Isolate
	# the component from the player's input and menu relay during this probe.
	var player = load("res://formal/player.tscn").instantiate()
	root.add_child(player)
	await player.ready_to_play
	await process_frame
	player.process_mode = Node.PROCESS_MODE_DISABLED
	player.get_node("Title").hide()
	var story: Control = player.get_node("Story")
	story.show()
	var window: Control = player.get_node("Story/Dialogue")
	window.show()
	var ink: ShaderMaterial = window.get_node("InkGlass").material
	var actions = window.get_node("Actions")
	actions.set_note("随句查看")
	var msg: RichTextLabel = window.get_node("Message")
	msg.position.y = 33.
	var sheet: Sheet = story.get_node("ReadingNote")
	for conn in sheet.detail_requested.get_connections():
		sheet.detail_requested.disconnect(conn.callable)
	sheet.expose(true)
	sheet.detail_requested.connect(func(note: String) -> void: captures.append(note))
	var body: Label = sheet.get_node("Body")
	var question: Button = sheet.get_node("Question")
	var tape: Control = sheet.get_node("Tape")
	var paper: ColorRect = sheet.get_node("Paper")
	await process_frame
	print("Frame ",window.get_rect()," body ",msg.get_rect()," button ",actions._buttons[0].get_rect())
	check(window.position == Vector2(64,681) and window.size == Vector2(1152,242) and is_equal_approx(window.rotation_degrees,-.65),"reader reference")
	print("Label character support: ",body.has_method("get_character_bounds"))
	check(not sheet.visible and not sheet.is_processing(),"initially off")
	check(sheet.get_mouse_filter_with_override() == Control.MOUSE_FILTER_IGNORE and
		body.get_mouse_filter_with_override() == Control.MOUSE_FILTER_IGNORE and
		tape.get_mouse_filter_with_override() == Control.MOUSE_FILTER_IGNORE and
		paper.get_mouse_filter_with_override() == Control.MOUSE_FILTER_IGNORE,"pass-through stock")
	check(question.get_mouse_filter_with_override() == Control.MOUSE_FILTER_STOP and
		question.get_focus_mode_with_override() == Control.FOCUS_NONE and
		question.icon == H.icon("help",26),"flow help button")
	for stock in [Color("#fffaf0f5"),Color("#12293e91"),Color("#f5fbffdf"),Color("#fffaf000"),Color.WHITE]:
		H.contrast = stock == Color.WHITE
		ink.set_shader_parameter("stock",stock)
		sheet.style(stock,stock == Color("#12293e91"))
		check(paper.material.shader == ink.shader and paper.material.get_shader_parameter("stock") == ink.get_shader_parameter("stock")
			and paper.material.get_shader_parameter("border") <= -.55,"reader style %s" % stock)
	H.contrast = false
	H.reduced = true
	sheet.style(Color("#fffaf0f5"),false)
	for key in Notes.NOTES:
		var note: String = Notes.NOTES[key]
		sheet.present(note)
		var initial := sheet.size
		await process_frame
		var lines := body.get_line_count()
		var heights := []
		for i in lines:
			heights.append(body.get_line_height(i))
		print(key," size=",initial," col=",body.size," rows=",lines," visible=",body.get_visible_line_count()," h=",heights)
		check(body.text==note and body.get_visible_line_count()==lines and lines<=4 and initial==sheet.size,key+" stable rows")
		check(sheet.modulate.a == 1. and sheet.visible and sheet.scale == Vector2.ONE and body.get_theme_font_size("font_size")==21, key+" natural scale")
		check(sheet.size.x <= 404 and sheet.size.y < 197 and sheet.size==paper.size,key+" compact")
		check(question.get_rect().end.x <= sheet.size.x and not overlaps(question,body,sheet) and not overlaps(tape,body,sheet),key+" ink clear")
		var t := shape(tape,window)
		var base := shape(sheet,window)
		check(t[0].y<0 and t[1].y<0 and t[2].y>8 and t[3].y>8 and base[2].y>0 and base[3].y>0 and base[3].x>600,key+" bridge")
		check(not overlaps(tape,msg,window) and not overlaps(sheet,msg,window),key+" dialogue clear")
		for idx in [0,1,11]:
			var b: Button = actions._buttons[idx]
			check(not overlaps(tape,b,window) and not overlaps(sheet,b,window),key+" clear "+str(idx))
		var center := question.get_global_transform_with_canvas()*(question.size*.5)
		check(sheet.hits_question(center) and not sheet.hits_question(body.get_global_transform_with_canvas()*(body.size*.5)),key+" hotspot")
	print("Tape to window ",shape(tape,window))
	var first: String = Notes.NOTES[Notes.BOKU]
	sheet.present(first)
	var start := sheet.shown_at
	var hit := question.get_global_transform_with_canvas()*(question.size*.5)
	actions.set_note("下一句")
	feed(hit,true)
	feed(hit,false)
	check(captures == [first] and sheet.shown_at==start,"opens visible original without resetting timer")
	feed(hit,true)
	sheet.present("替换便笺。")
	feed(hit,false)
	check(captures == [first],"replacement cancels press")
	sheet.present(first)
	feed(hit,true)
	sheet.expose(false)
	check(not sheet.hits_question(hit),"conceal hotspot")
	sheet.expose(true)
	feed(hit,false)
	check(captures == [first],"hide cancels press")
	sheet.retire()
	H.reduced = false
	sheet.present(first)
	sheet.shown_at -= 80
	sheet._process(0.)
	var half := sheet.modulate.a
	check(half>.4 and half<.6,"entering")
	sheet.present("替换。")
	check(absf(half-sheet.modulate.a)<.05,"retains opacity")
	sheet.shown_at -= 2840
	sheet._process(0.)
	check(sheet.modulate.a>.4 and sheet.modulate.a<.6,"leaving")
	sheet.shown_at -= 200
	sheet._process(0.)
	check(not sheet.is_processing() and sheet.shown_at == -1 and body.text.is_empty() and not sheet.visible,"retired")
	player.queue_free()
	await process_frame
	await process_frame
	print("E5 tape ",total-errors,"/",total," checks. Errors ",errors)
	quit(1 if errors else 0)
