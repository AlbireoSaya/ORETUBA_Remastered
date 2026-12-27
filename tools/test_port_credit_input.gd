extends SceneTree
## Exercise the touch overlay and the actual NP input gate without starting a story.
const Stage := preload("res://formal/np_r10_presentation.gd")
const Touch := preload("res://ports/touch.gd")

class Probe extends Node:
	var stage: Stage

	func _input(event: InputEvent) -> void:
		if event is InputEventMouseButton:
			stage.source_input(event)

var stage := Stage.new()
var touch := Touch.new()
var checks := 0
var errors := 0


func _initialize() -> void:
	call_deferred("_run")


func _finger(down: bool, index := 0, cancel := false) -> void:
	var event := InputEventScreenTouch.new()
	event.position = Vector2(60, 50)
	event.pressed = down
	event.index = index
	event.canceled = cancel
	Input.parse_input_event(event)


func _check(enabled: bool, label: String) -> void:
	Input.flush_buffered_events()
	await process_frame
	Input.flush_buffered_events()
	await process_frame
	var receipt: Dictionary = stage._waiter.accepted
	var skipped: bool = (receipt.get("intent") == "motion_confirm"
		and receipt.get("gesture") == "mouse:-1:1" and receipt.get("motion_row_gate") == true)
	if not (skipped if enabled else receipt.is_empty()):
		printerr("FAIL ", label, " gate=", stage._waiter.roll_gate)
		errors += 1
	stage._waiter.accepted = {}
	checks += 1


func _run() -> void:
	root.add_child(stage)
	var probe := Probe.new()
	probe.stage = stage
	root.add_child(probe)
	root.add_child(touch)
	for allowed: bool in [false, true]:
		_finger(true)
		Input.flush_buffered_events()
		await process_frame
		stage._waiter = {"frame": Engine.get_process_frames(), "mode": "credits_roll",
			"accepted": {}, "roll_gate": allowed}
		await process_frame
		_finger(false)
		await _check(false, "touch started before the roll")
		var drag := InputEventScreenDrag.new()
		drag.position = Vector2(100, 70)
		_finger(true)
		Input.parse_input_event(drag)
		_finger(false)
		await _check(false, "drag")
		_finger(true)
		_finger(true, 1)
		_finger(false)
		_finger(false, 1)
		await _check(false, "two fingers")
		_finger(true)
		Input.flush_buffered_events()
		touch._start_ms = Time.get_ticks_msec() - 510
		_finger(false)
		await _check(false, "hold")
		_finger(true)
		_finger(false, 0, true)
		await _check(false, "canceled")
		stage._paused = true
		_finger(true)
		_finger(false)
		await _check(false, "paused")
		stage._paused = false
		_finger(true)
		_finger(false)
		await _check(allowed, "tap")
		stage._waiter = {}
	print("Mobile end credits ", "PASS" if not errors else "FAIL", " checks=", checks)
	quit(1 if errors else 0)
