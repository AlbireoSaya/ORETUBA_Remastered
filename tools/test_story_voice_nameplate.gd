extends SceneTree
## Run with installed story data. The label and caption use the production
## reader and controls without opening a player window or loading a profile.
const Book := preload("res://formal/manuscript.gd")
const Reader := preload("res://formal/ui/h12_reader.gd")
const Speaker := preload("res://formal/speaker_display.gd")
const Text := preload("res://formal/script_text_format.gd")
const Controls := preload("res://dialogue/dialogue_controls.gd")
const SCENE := "s04_06k.sob"


func _initialize() -> void:
	quit(1)
	var reader := Reader.new()
	var label := Label.new()
	var controls := Controls.new()
	controls._caption = Button.new()
	reader.host = {"_speaker": label}
	reader.ui = {"actions": controls}
	var failures := 0
	for step: String in ["line-16", "line-18", "line-21", "line-108"]:
		var row := Book.line("OT", SCENE, step)
		if row.get("anonymous") != true or row.get("speaker") != "\u3000":
			failures += 1
			continue
		label.text = Speaker.label(row.speaker)
		label.visible = not row.speaker.strip_edges().is_empty()
		reader.plate()
		var shown := Text.visible_text("OT", row.text, row.speaker, "OT:" + SCENE, step)
		var expected := Text.visible_text("OT", row.text, "", "OT:" + SCENE, step)
		if controls._caption.visible or label.visible or shown != expected or not shown.begins_with("「") \
				or Book.line("OT", SCENE, step).speaker != "\u3000":
			printerr("FAIL OT:", SCENE, " ", step)
			failures += 1
	# Leave ordinary names and non-dialogue quotes unchanged. The current
	# manuscript row must still prove the literal before quote projection.
	for speaker: String in ["甲　乙", " 甲 ", "？？？", "旁白"]:
		label.text = Speaker.label(speaker)
		label.show()
		reader.plate()
		if not controls._caption.visible or label.text != speaker:
			failures += 1
	var literal := "“test”"
	for speaker: String in ["", "\u3000", "旁白"]:
		if Text.visible_text("OT", literal, speaker, "OT:" + SCENE, "line-16") != literal:
			failures += 1
	reader.reading_note._question.free()
	reader.reading_note._measure.free()
	reader.reading_note.free()
	controls._caption.free()
	controls.free()
	label.free()
	print("OT anonymous names and control cases, failures ", failures)
	if not failures:
		quit(0)
