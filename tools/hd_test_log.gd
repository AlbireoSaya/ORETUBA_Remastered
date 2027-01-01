extends Logger
## An interrupted coroutine can leave the runner's ordinary assertion count
## at zero failures. Fail the test on engine, script and shader errors too.
var failed := false


func _log_error(_function: String, _file: String, _line: int, _code: String,
		_rationale: String, _notify: bool, kind: int, _traces: Array[ScriptBacktrace]) -> void:
	if kind != ERROR_TYPE_WARNING:
		failed = true
