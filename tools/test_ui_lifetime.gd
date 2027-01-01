extends SceneTree
## Cancelling a prepared scene must release its controls even if _ready()
## never ran. Weak references also work in release builds without monitors.
const SCENES := [
	"dialogue/sidebar", "dialogue/speech_log", "formal/player", "formal/title_startup",
	"formal/ui/preferences", "formal/ui/speech_log", "formal/ui/storage", "formal/ui/title",
	"formal/ui/title_panel", "settings_overlay", "system/settings", "system/storage",
]
const OWNERS := {
	"formal/navigation": ["_arrival"],
	"gallery/listen": ["_player"],
	"formal/ui/player_ui": ["system_hub", "feedback", "feedback_timer", "capture"],
	"formal/ui/h12_reader": ["reading_note"],
	"formal/ui/h12_reading_note": ["_measure", "_question"],
	"formal/ui/h12_chapter": ["_card", "_passage"],
	"formal/ui/h12_canvas": ["_first", "_last"],
	"formal/ot_mirror_steam": ["_cover", "_backdrop"],
	"gallery/gallery": [], "formal/ui/gallery": [],
	"dialogue/dialogue_controls": ["_caption"], "system/reading_preview": ["bubble"],
}


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var ok := await _settings_frames()
	quit(1)
	for path: String in SCENES:
		var fields := ["_voice"] if path == "formal/ui/speech_log" else []
		ok = _discard(path + ".tscn", fields) and ok
	for path: String in OWNERS:
		ok = _discard(path + ".gd", OWNERS[path]) and ok
	ok = _reading_note() and ok
	print("UI lifetime ", "PASS" if ok else "FAIL", " detached cases ", SCENES.size() + OWNERS.size(), " x 3")
	if ok:
		quit(0)


func _settings_frames() -> bool:
	var scene := preload("res://formal/ui/preferences.tscn")
	var retired := scene.instantiate()
	# The first listener may remove the panel in the same emission that
	# would otherwise resume warming it. Check the engine log for errors.
	process_frame.connect(retired.free, CONNECT_ONE_SHOT)
	root.add_child(retired)
	await process_frame
	if is_instance_valid(retired):
		retired.free()
		return false
	var panel := scene.instantiate()
	root.add_child(panel)
	var ok: bool = panel._pages.size() == 1
	for count in range(2, panel.TABS.size() + 1):
		await process_frame
		ok = ok and panel._pages.size() == count
	panel.free()
	return ok


func _discard(path: String, fields: Array) -> bool:
	var resource := load("res://" + path)
	if resource == null:
		return false
	var before := int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var refs: Array[WeakRef] = []
	for i in 3:
		var instance: Object = resource.instantiate() if resource is PackedScene else resource.new()
		refs.append(weakref(instance))
		for field: String in fields:
			if instance.get(field) is Node:
				refs.append(weakref(instance.get(field)))
		if instance is Node:
			instance.free()
		instance = null
	var delta := int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)) - before
	if delta or refs.any(func(ref: WeakRef): return ref.get_ref() != null):
		printerr("Retained controls in ", path, " orphan delta ", delta)
		return false
	return true


func _reading_note() -> bool:
	var parent := Control.new()
	root.add_child(parent)
	var note := preload("res://formal/ui/h12_reading_note.gd").new()
	var requests: Array[String] = []
	note.detail_requested.connect(func(value: String): requests.append(value))
	note.attach(parent)
	note.configure({"note_fade": false, "note_interval": 0.25})
	note.present("first")
	note._question.button_down.emit()
	note.present("one\ntwo\nthree")
	note._question.pressed.emit()
	var ok := requests.is_empty() and note._current == 0 and note._pages.size() == 2
	note._question.button_down.emit()
	note._question.pressed.emit()
	note._process(0.14)
	note._process(0.14)
	ok = ok and requests == ["one\ntwo\nthree"] and note._current == 1
	var measured := note._pages[0].get_theme_stylebox("normal")
	note.configure({"note_fade": false, "note_interval": 0.25, "note_opacity": 0.5})
	ok = ok and note._pages[0].get_theme_stylebox("normal") == measured and note._current == 1 \
		and note._pages[1].visible and is_equal_approx(note._elapsed, 0.28)
	note._process(0.14)
	note._process(0.14)
	ok = ok and not note.visible and not note.is_processing()
	note.present("one\ntwo\nthree")
	note._question.button_down.emit()
	note._process(0.14)
	note._process(0.14)
	note.present("one\ntwo\nthree")
	note._question.pressed.emit()
	ok = ok and requests.size() == 1 and note._current == 0 and note._pages[0].visible \
		and not note._pages[1].visible and note._elapsed == 0.0
	note.configure({"note_interval": 0.75, "note_size": 32, "note_outline": 3, "note_pages": false})
	ok = ok and not note._folio.visible and note._duration == 1.5 \
		and note._pages[0].get_theme_constant("outline_size") == 6 \
		and note._pages[0].get_theme_font_size("normal_font_size") == roundi(32 * note.K)
	note.configure({"note_mode": "仅图标", "note_duration": 1.5})
	ok = ok and not note.visible
	note.present("short", true)
	note.configure({"note_mode": "仅图标", "note_duration": 2.5})
	ok = ok and note.visible and note._pages[0].text == "short" and note._pages[1].text.is_empty() \
		and note._duration == 2.5
	note.configure({"dialogue_notes": false})
	ok = ok and not note.visible and not note.is_processing()
	if not ok:
		printerr("Reading note layout, timing or input ownership failed")
	parent.free()
	return ok and not is_instance_valid(note)
