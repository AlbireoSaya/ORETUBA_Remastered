extends SceneTree
## Run with godot --headless --path game --script ../tools/test_cue.gd
const Cue := preload("res://fast/cue.gd")

# Script errors during finalization otherwise leave the exit code unchanged.
class Errors extends Logger:
	var failed := false
	func _log_error(_function: String, _file: String, _line: int, _code: String,
			_rationale: String, _notify: bool, _type: int, _traces: Array[ScriptBacktrace]) -> void:
		failed = true


func _check_worker(explicit_close: bool) -> bool:
	var cue := Cue.new()
	cue._pending = Cue.Song.new()
	cue._desired = cue._pending
	cue.standby_bytes = 1
	# Stand in for WAV preparation without requiring audio files or WinglessRaster.
	var done := Semaphore.new()
	cue._job = WorkerThreadPool.add_task(func():
		OS.delay_msec(35)
		done.post()
	)
	var job := cue._job
	if job < 0:
		return false
	if explicit_close:
		cue.close()
		cue.close()
		if cue._job != -1 or cue._pending != null or cue._desired != null \
				or cue.retired != 1 or cue.standby_bytes != 0:
			return false
	cue = null
	if not done.try_wait():
		WorkerThreadPool.wait_for_task_completion(job)
		return false
	return true


func _initialize() -> void:
	var errors := Errors.new()
	OS.add_logger(errors)
	var cue := Cue.new()
	cue = null
	var closed := _check_worker(true)
	var released := _check_worker(false)
	OS.remove_logger(errors)
	print("Cue explicit close ", closed, ", automatic release ", released, ", errors ", errors.failed)
	quit(0 if closed and released and not errors.failed else 1)
