extends SceneTree
## Exercise the gallery's real selection, filter and player lifecycle.
## Only synthetic rows and silence in the Dummy mixer are used.
const Listen := preload("res://gallery/listen.gd")


class Host:
	var _log_voice_gain := Callable()
	var available := true
	var _navigation:
		get: return self
	var _presentation:
		get: return self
	var _catalog:
		get: return self

	func _log_prelude_player(): return null
	func _ensure_full_presentation() -> bool: return available
	func restored_page_voice_payload(_path, _ref) -> Dictionary: return {}

	func audio(_path) -> AudioStreamWAV:
		var silent := PackedByteArray()
		silent.resize(480000)
		silent.fill(0)
		var clip := AudioStreamWAV.new()
		clip.data = silent
		clip.mix_rate = 48000
		return clip


var _host := Host.new()
var _marks := {}


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if AudioServer.get_driver_name() != "Dummy":
		quit(2)
		return
	var ok := true
	for mode in ["music", "voice"]:
		var panel := Control.new()
		root.add_child(panel)
		var listen := Listen.new()
		panel.add_child(listen)
		_open(panel, listen, mode, 24)
		ok = await _playback(listen) and ok
		listen.stop()
		panel.free()
	for frame in 12:
		await process_frame
	print("Gallery playback, removal, selection and pause ", "PASS" if ok else "FAIL")
	quit(0 if ok else 1)


func _open(panel: Control, listen: Listen, mode: String, count: int) -> void:
	var rows := []
	_marks.clear()
	_host.available = true
	for i in count:
		var id := str(i)
		_marks[id] = true
		rows.append({"id": id, "text": "word ".repeat(11 * (i % 7) + 1), "speaker": "reader",
			"code": "track", "path": "test", "sources": ["unit"]})
	listen.open(panel, _host, mode, rows, func(key): return _marks.has(key), Callable(), {"only": true},
		func(row): return {"kind": "presentation", "path": row.path, "reference": {}})


func _playback(listen: Listen) -> bool:
	var player := listen._player
	listen._begin(8)
	await process_frame
	var original := player.stream
	if original == null or not player.playing or listen._view.page != 1:
		return false
	_marks.erase("2")
	listen.update_favorites()
	await process_frame
	if listen._index != 7 or listen._rows[7].id != "8" or listen._view.selection != 7 \
			or listen._view.page != 0 or player.stream != original or not player.playing:
		return false
	listen._choose(7)
	_marks.erase("19")
	listen.update_favorites()
	await process_frame
	if not player.stream_paused or player.stream != original or listen._index != 7:
		return false
	listen._choose(7)
	if player.stream_paused or player.stream != original or not player.playing:
		return false
	_marks.erase("8")
	listen.update_favorites()
	if player.playing or player.stream != null or listen._rows[listen._index].id != "9":
		return false
	listen._begin(1)
	_host.available = false
	listen._begin(2)
	if player.stream != null or listen.is_processing():
		return false
	_marks.clear()
	listen.update_favorites()
	return listen._rows.is_empty() and listen._index == -1 and listen._view.selection == 0
