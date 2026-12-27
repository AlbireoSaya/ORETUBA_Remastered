extends SceneTree
## Godot 4.7.2 --headless --path game --script /absolute/path/tools/test_arrival.gd
## The worker receives only a blank synthetic image. No gameplay media or files.
const Arrival := preload("res://fast/arrival.gd")
const Art := preload("res://fast/art.gd")
const KEY := "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
const PATH := "/synthetic/image-library/objects/01/" + KEY + ".png"
const BYTES := 512 * 512 * 4


class Gate extends Arrival.Request:
	var before := false
	var entered := Semaphore.new()
	var proceed := Semaphore.new()
	var timed_out := Semaphore.new()

	func _hold() -> void:
		entered.post()
		var until := Time.get_ticks_msec() + 3000
		while not proceed.try_wait():
			if Time.get_ticks_msec() > until:
				timed_out.post()
				return
			OS.delay_msec(1)

	func acquire() -> Art.DecodeTask:
		if before:
			_hold()
		var current := super.acquire()
		if not before:
			_hold()
		return current


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var arrival := Arrival.new()
	root.add_child(arrival)
	paused = true
	for scenario in ["queued", "in_flight", "complete", "transferred"]:
		if not await _check(arrival, scenario):
			printerr("Failed arrival cancellation test ", scenario)
			arrival.free()
			quit(1)
			return
		print("Arrival PASS ", scenario)
	paused = false
	arrival.free()
	quit(0)


func _schedule(arrival: Arrival, before: bool) -> Dictionary:
	var task := Art.DecodeTask.new()
	task.path = PATH
	task.row = [0, 512, 512, 4, 0, "", "", [], 0]
	task.cost = BYTES
	# Supplying the decoded patch exercises Art._work without file I/O.
	task.demand.patch = Image.create_empty(512, 512, false, Image.FORMAT_RGBA8)
	var gate := Gate.new(task)
	gate.before = before
	task.id = WorkerThreadPool.add_task(Arrival._work.bind(gate))
	arrival._jobs[PATH] = gate
	arrival._bytes = task.cost
	return {"gate":gate, "id":task.id, "image":weakref(task.demand.patch)}


func _check(arrival: Arrival, scenario: String) -> bool:
	var sample := _schedule(arrival, scenario == "queued")
	var gate: Gate = sample.gate
	var until := Time.get_ticks_msec() + 3000
	while not gate.entered.try_wait():
		if Time.get_ticks_msec() > until:
			return false
		await process_frame
	if scenario == "transferred":
		var original := Art._table
		Art._table = {KEY: gate.task.row}
		arrival._transfer(PATH)
		Art._table = original
		if not Art._running.has(PATH) or Art._budget != BYTES:
			return false
	if scenario == "complete":
		gate.proceed.post()
		while not WorkerThreadPool.is_task_completed(sample.id):
			await process_frame
	arrival.notification(MainLoop.NOTIFICATION_OS_MEMORY_WARNING)
	arrival.discard()
	if scenario != "complete":
		# A callback waiting for the worker cannot reach this point until
		# the gate times out. A queued job must already release its payload.
		if gate.timed_out.try_wait() or (sample.image.get_ref() == null) != (scenario == "queued"):
			return false
		gate.proceed.post()
		while not WorkerThreadPool.is_task_completed(sample.id):
			await process_frame
	if scenario == "transferred":
		Art._join(PATH, false)
		var intact := gate.task.image != null and gate.task.image.get_size() == Vector2i(512, 512)
		return intact and Art._budget == 0 and Art._running.is_empty() and arrival._bytes == 0
	# The tree stays paused. Only a lightweight accounting entry may survive.
	if sample.image.get_ref() != null or not arrival._jobs.is_empty():
		return false
	arrival._reap(false)
	return arrival._drain.is_empty() and arrival._bytes == 0
