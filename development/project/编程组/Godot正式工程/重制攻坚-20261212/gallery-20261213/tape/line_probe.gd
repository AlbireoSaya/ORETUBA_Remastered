extends SceneTree
const H := preload("res://formal/ui/h12.gd")
const Notes := preload("res://formal/ui/h12_notes.gd")
const Pages := preload("res://dialogue/h12_pages.gd")

func _initialize() -> void:
	run.call_deferred()

func rows(b: Label) -> Array:
	var harvest := []
	var x := 0.
	var pos := 0
	for i in b.text.length():
		var r := b.get_character_bounds(i)
		if r.size.x <= 0: continue
		if r.position.x < x:
			harvest.append(b.text.substr(pos,i-pos))
			pos = i
		x = r.position.x
	harvest.append(b.text.substr(pos))
	return harvest

func run() -> void:
	var parent := Control.new()
	root.add_child(parent)
	for name in ["Dialogue","Choice"]:
		var stub := Control.new()
		stub.name = name
		parent.add_child(stub)
	var sheet := preload("res://formal/ui/h12_reading_note.gd").new()
	sheet.attach(parent)
	var b: Label = sheet.get_node("Body")
	var bad := 0
	await process_frame
	for key in Notes.NOTES:
		sheet.present(Notes.NOTES[key])
		var cuts := rows(b)
		print(key," mode=",b.autowrap_mode," col=",b.size.x," rows=",b.get_line_count()," cuts=",cuts)
		for i in range(1,cuts.size()):
			var a: String = cuts[i-1][-1]
			var c: String = cuts[i][0]
			if a in Pages.NO_LINE_END or c in Pages.NO_LINE_START or (a.to_lower()!=a.to_upper() and c.to_lower()!=c.to_upper()):
				bad += 1
				print("BAD ",key," ",a," / ",c)
	parent.free()
	print("Illegal starts, ends or Latin breaks: ",bad)
	quit(1 if bad else 0)
