extends SceneTree
## Interrupt real Misaki cues at a frame boundary. No playlist or audio is needed.
const Paths := preload("res://formal/data_paths.gd")
const Stage := preload("res://formal/otv_full_stage_host.gd")
const Source := preload("res://formal/otv_route_owner.gd")
const Ledger := preload("res://fast/ledger.gd")

var stage := Stage.new()
var dialogue := Control.new()
var errors := 0
var count := 0


func _initialize() -> void:
	_run.call_deferred()


func _check(ok: bool, name: String) -> void:
	count += 1
	if not ok:
		errors += 1
		printerr("FAIL ", name)


func _run() -> void:
	root.add_child(stage)
	root.add_child(dialogue)
	stage.bind_window(dialogue)
	var story: Variant = Ledger.document(Paths.root().path_join(Source.STAGE_FILE))
	if not story is Dictionary or not story.get("scenes") is Array:
		printerr("Missing OTV stage program")
		quit(2)
		return
	var samples := {}
	for scene: Dictionary in story.scenes:
		for row: Dictionary in scene.rows:
			if row.kind not in ["Window", "FadeIn", "FadeOut", "Flash"] or samples.has(row.kind):
				continue
			var fields: Dictionary = row.fields_first_occurrence
			if fields.get("Time", 1) <= 0 or fields.get("InTime", 1) <= 0:
				continue
			samples[row.kind] = {"scene":scene.scene,"row":row}
	_check(samples.size() == 4, "window, fade in, fade out, flash")
	for sample: Dictionary in samples.values():
		await _interrupt(sample, false)
		await _interrupt(sample, true)
	# An instant callback has no frame boundary at which to notice retirement.
	var writes := []
	var record := func(t: float): writes.append(t)
	_check(not await stage._anim(0.0, stage._epoch - 1, record) and writes.is_empty(), "retired instant update")
	writes.clear()
	stage.set_paused(false)
	_check(await stage._anim(0.0, stage._epoch, record) and writes == [1.0], "current instant update")
	_check(await stage._anim(0.035, stage._epoch, record) and writes.size() > 1 and writes.back() == 1.0,
		"replacement animation reaches its target")
	stage.queue_free()
	dialogue.queue_free()
	await process_frame
	await process_frame
	print("OTV interrupted cues: %d checks, %d errors" % [count, errors])
	quit(int(errors != 0))


func _play(location: Dictionary, row: Dictionary, result: Dictionary) -> void:
	result.merge(await stage.run(location, row))


func _interrupt(sample: Dictionary, paused: bool) -> void:
	var row: Dictionary = sample.row
	var location := {"source":"OTV","scene":sample.scene,"epoch":"old","visit_id":"3","step":row.id}
	var label := "%s %s paused=%s" % [row.id, row.kind, paused]
	stage.clear()
	stage.show_message()
	stage.set_paused(false)
	stage._entry = location
	stage._scene_rows = [row]
	stage._cover.color = Color(0, 0, 0, 0.65)
	var result := {}
	_play(location, row, result)
	_check(result.is_empty(), label + " started")
	stage.set_paused(paused)
	stage.clear()
	stage._entry = location.merged({"epoch":"new"},true)
	stage._cover.color = Color(1, 0, 0, 0.33)
	stage._flash.color = Color(0, 1, 0, 0.55)
	dialogue.modulate.a = 0.77
	var initial := [stage._cover.color, stage._flash.color, dialogue.modulate]
	await process_frame
	await process_frame
	_check(result.get("ok") == false and result.get("status") == "superseded", label + " retired")
	_check(stage._cursor == 0 and stage._scene_receipts.is_empty(), label + " receipts")
	var current := [stage._cover.color, stage._flash.color, dialogue.modulate]
	_check(current == initial, label + " changed the next scene")
