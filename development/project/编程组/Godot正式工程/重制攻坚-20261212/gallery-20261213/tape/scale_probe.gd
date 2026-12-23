extends SceneTree
const Notes := preload("res://formal/ui/h12_notes.gd")
const Sheet := preload("res://formal/ui/h12_reading_note.gd")
var opened := []
var errors := 0
var count := 0

func _initialize() -> void:
	run.call_deferred()

func expect(ok: bool, context: String) -> void:
	count += 1
	if not ok:
		errors += 1
		print("FAIL ",context)

func click(at: Vector2) -> void:
	var move := InputEventMouseMotion.new()
	move.position = at
	root.push_input(move,true)
	for down in [true,false]:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT
		event.position = at
		event.pressed = down
		root.push_input(event,true)

func run() -> void:
	var layer := CanvasLayer.new()
	root.add_child(layer)
	layer.transform = Transform2D(0.,Vector2(18,10))
	var story := Control.new()
	layer.add_child(story)
	story.size = Vector2(1280,960)
	var window := Control.new()
	window.name = "Dialogue"
	story.add_child(window)
	window.position = Vector2(64,681)
	window.size = Vector2(1152,242)
	window.pivot_offset = window.size*.5
	window.rotation_degrees = -.65
	var choice := Control.new()
	choice.name = "Choice"
	story.add_child(choice)
	var sheet := Sheet.new()
	sheet.attach(story)
	sheet.detail_requested.connect(func(note: String) -> void: opened.append(note))
	var question: Control = sheet.get_node("Question")
	var body: Label = sheet.get_node("Body")
	var tape: Control = sheet.get_node("Tape")
	await process_frame
	for factor in [.625,.8,1.]:
		story.scale = Vector2.ONE*factor
		for key in Notes.NOTES:
			sheet.present(Notes.NOTES[key])
			var center := question.get_global_transform_with_canvas()*(question.size*.5)
			var pos := window.get_global_transform_with_canvas().affine_inverse()*tape.get_global_transform_with_canvas()
			expect(sheet.hits_question(center) and not sheet.hits_question(body.get_global_transform_with_canvas()*(body.size*.5)),key+" region")
			expect((pos*Vector2.ZERO).y < 0 and (pos*tape.size).y>8 and (pos*tape.size).x<1019,key+" tape")
			var n := opened.size()
			click(center)
			expect(opened.size()==n+1 and opened.back()==Notes.NOTES[key],key+" click")
	print("SCALE ",count-errors,"/",count)
	layer.free()
	quit(1 if errors else 0)
