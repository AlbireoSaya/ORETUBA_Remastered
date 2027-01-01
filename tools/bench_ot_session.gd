extends SceneTree
## Drive six all-ages chapter entries without a presentation or media.
## Measure the session only. Include complete event, state and profile
## records in the digest, replacing just the random per-restore epoch.
const Paths := preload("res://formal/data_paths.gd")
const Session := preload("res://formal/session.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
const Rating := preload("res://formal/age_rating.gd")
const CHAPTERS := ["s01_04l", "s01_04m1", "s01_04m2", "s01_04o", "s01_05", "s01_05a"]
const FULL := "ceffc623e4d6f09ddca8a887357f81fc7a29750a8402b98cb2cd23d79e60ef85"
const MINIMAL := "2d8adab3f06ad97ccdec4e52ff38ebd4dca80d430871b62c718e46127e3130d4"

var _session := Session.new()
var _trace := HashingContext.new()
var _minimal := false
var _eyes := 0
var _times: Array[int] = []
var _total := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	_minimal = "--minimal-receipt" in OS.get_cmdline_user_args()
	var menu := Menu.new()
	var rating := Rating.new()
	if not menu.configure(Paths.flow_dir(), Paths.root().path_join("prelude-chapters")) \
			or not rating.configure(Paths.root()) or not _session._prepare():
		printerr("Cannot prepare OT benchmark")
		quit(1)
		return
	_session.set_age_rating(rating, true)
	_trace.start(HashingContext.HASH_SHA256)
	for index in CHAPTERS.size():
		var chapter := "OT:%s.sob" % CHAPTERS[index]
		var mark: Dictionary = menu.selection(chapter, _session._store, {}).get("bookmark", {})
		if rating.chapter_locked(chapter) or mark.is_empty() or not rating.protected_interval(mark.runtime.reference).is_empty() \
				or not _walk(mark.runtime, index + 1):
			printerr("Unexpected OT sequence at ", chapter)
			quit(1)
			return
	_times.sort()
	var digest := _trace.finish().hex_encode()
	print("OT calls ", _times.size(), " total_us ", _total, " median_us ", _times[_times.size() >> 1],
			" p95_us ", _times[floori(.95 * _times.size())], " eyecatches ", _eyes)
	print("OT event, state and profile digest ", digest)
	quit(0 if digest == (MINIMAL if _minimal else FULL) else 1)


func _walk(runtime: Dictionary, number: int) -> bool:
	var event := _session.restore(runtime, true)
	var epoch := _session._epoch.to_ascii_buffer().hex_encode()
	var token := ("%032d" % number).to_ascii_buffer().hex_encode()
	for i in 1400:
		if event.kind in ["choice", "age_intermission"]:
			break
		var previous := event
		var receipt := _receipt(event.action) if event.kind == "action" else {}
		var start := Time.get_ticks_usec()
		if event.kind == "line":
			event = _session.advance({}, true)
		elif event.kind == "action":
			event = _session.complete(event.token, receipt)
		else:
			return false
		var elapsed := Time.get_ticks_usec() - start
		_total += elapsed
		_times.append(elapsed)
		if previous == event:
			return false
		_record(previous, epoch, token)
	_record(event, epoch, token)
	return true


func _record(event: Dictionary, epoch: String, token: String) -> void:
	var data := var_to_bytes([event, _session._state, _session._profile])
	_trace.update(data.hex_encode().replace(epoch, token).hex_decode())


func _receipt(action: Dictionary) -> Dictionary:
	if not _minimal and action.get("command") == "ot.stage_approx" and action.get("verified_source_cue") == true:
		var skipped: bool = action.get("approx_guard_skip") == true
		return {"ok": true, "program_id": action.id,
				"status": "ot_stage_approx_guard_skipped" if skipped else "ot_stage_approx_complete"}
	if action.get("command") == "ot.native_eyecatch":
		_eyes += 1
		var child: Dictionary = action.args.child
		return {"ok": true, "status": "complete", "child": child, "request_pc": child.request_pc,
				"yield_pc": child.yield_pc, "resume_pc": child.resume_pc, "child_ret_pc": 10624,
				"child_returned": true, "black_committed": true}
	return {"ok": true}
