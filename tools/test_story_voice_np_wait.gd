extends SceneTree
## Run in headless mode with the installed beta1 data, as for audit_story_voice.gd.
## Real NP audio is decoded into the Dummy mixer. No game profile or display is used.
const Session := preload("res://formal/session.gd")
const Paths := preload("res://formal/data_paths.gd")
const Catalog := preload("res://formal/presentation_catalog.gd")
const Media := preload("res://formal/np_r10_media_access.gd")
const Stage := preload("res://formal/np_r10_presentation.gd")
const Audio := preload("res://formal/np_r10_audio.gd")
const Presentation := preload("res://formal/presentation.gd")
const Reader := preload("res://formal/ui/h12_reader.gd")
const PRINT := "a03_a0/CODE/5896"
const USE_ID := 725223


class Host:
	var _state: Dictionary
	var _presentation: Presentation
	var _extra_voice = null
	func _prelude_active() -> bool: return false
	func _chapter_voice_busy() -> bool: return _presentation.chapter_voice_playing()
	func _reference(state: Dictionary) -> Dictionary: return state.reference


func _initialize() -> void:
	call_deferred("_run")


func _finalize() -> void:
	Catalog.FastArt.release()


func _run() -> void:
	quit(1)
	if AudioServer.get_driver_name() != "Dummy" or DisplayServer.get_name() != "headless":
		printerr("Use the headless display and Dummy mixer.")
		return
	var session := Session.new()
	var catalog = Catalog.open(Paths.root())
	if not catalog.error.is_empty() or not session._prepare() or not session._prepare_np_r10():
		return
	var media := Media.new()
	media.configure(catalog)
	var row := media.material(USE_ID)
	var line := {}
	var location := {"source": "NP", "scene": row.scene, "step": PRINT}
	var manifest: Dictionary = Catalog.FastData.document(Paths.manifest_path())
	for pin: Dictionary in manifest.scenes:
		if pin.source != "NP" or pin.scene != row.scene:
			continue
		var doc := session._load_target_scene(pin, false, false, Audio.GRAPH_SHA)
		for step: Dictionary in doc.steps:
			if step.id == PRINT:
				line = session._store.read_line(doc, step)
				break
		break
	if line.get("np_line", {}).get("voice_setup_use_id") != USE_ID:
		printerr("Unbound test page ", PRINT)
		return
	var audio := Audio.new()
	audio.configure(root, media.audio)
	var request := {"graph_sha256": Audio.GRAPH_SHA, "node": row.node, "request": "test",
		"epoch": "test", "visit_id": "1", "frame_id": ""}
	var action := {"command": "np.r10.device", "np_request": request, "args": {
		"receipt_kind": "voice.original_1a8", "resources": [row], "node": row.node,
		"semantics": session._np_node(row.node).semantics}}
	var receipt := audio.run({"source": "NP", "step": row.node}, action)
	if not receipt.ok or not audio.voice_status(USE_ID).active or not audio.voice_status(USE_ID).matched:
		printerr("No active NP test voice ", receipt.status)
		return
	var host := Host.new()
	var stage := Stage.new()
	stage._audio = audio
	var display := Presentation.new()
	display._np_stage = stage
	host._presentation = display
	host._state = {"kind": "line", "np_r10_sha256": Audio.GRAPH_SHA, "reference": location,
		"np_prior_read": true, "line": line}
	var reader := Reader.new()
	reader.host = host
	reader.ui = {"values": {"auto_voice": true}}
	var page := {"retirement_input": "auto", "effective_instant": true, "pref_wait": false}
	var original: Dictionary = line.np_line
	var checks := {
		"native_ready_seen": display.np_r10_can_retire_page(location, original, page),
		"auto_waits_seen": reader.wait_for_voice(),
		"manual_allowed": display.np_r10_can_retire_page(location, original, {"retirement_input": "manual"}),
		"fast_allowed": display.np_r10_can_retire_page(location, original, {"fast_input": true}),
	}
	host._state.np_prior_read = false
	page.effective_instant = false
	checks.native_waits_unseen = not display.np_r10_can_retire_page(location, original, page)
	checks.auto_waits_unseen = reader.wait_for_voice()
	reader.ui.values.auto_voice = false
	checks.opt_out = not reader.wait_for_voice()
	reader.ui.values.auto_voice = true
	line.np_line = original.merged({"voice_setup_use_id": USE_ID + 1}, true)
	checks.foreign_voice = not reader.wait_for_voice()
	line.np_line = {}
	checks.unvoiced = not reader.wait_for_voice()
	line.np_line = original
	host._state.erase("line")
	host._state.np_line = original
	checks.flat_page = reader.wait_for_voice()
	var saved := audio.snapshot()
	audio.reset()
	checks.retired = not reader.wait_for_voice()
	checks.restore = audio.restore(saved) and reader.wait_for_voice()
	audio.reset()
	checks.reset = not reader.wait_for_voice()
	reader.reading_note._question.free()
	reader.reading_note._measure.free()
	reader.reading_note.free()
	stage.free()
	display.free()
	print(PRINT, " ", receipt.audio_length_ms, " ms ", JSON.stringify(checks))
	if not checks.values().has(false):
		quit(0)
