extends SceneTree
## Same script for both revisions. Time UI work without decoding media.
## The only audio is a silent in-memory stream played through Dummy.
const Listen := preload("res://gallery/listen.gd")
var _marks := {}


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if AudioServer.get_driver_name() != "Dummy":
		quit(2)
		return
	if "--scan-gallery" in OS.get_cmdline_user_args():
		var passed := true
		for count in [8, 64, 256, 1024]:
			passed = await _gallery(count) and passed
		quit(0 if passed else 1)
		return
	# Warm up the UI font and icon caches before the measured lists.
	var ok := await _measure(8, "voice", false) and await _measure(8, "music", false)
	for count in [64, 256, 1024]:
		ok = await _measure(count, "voice", true) and ok
	ok = await _measure(64, "music", true) and ok
	for frame in 16:
		await process_frame
	quit(0 if ok else 1)


func _measure(count: int, mode: String, report: bool) -> bool:
	var rows := []
	_marks.clear()
	for i in count:
		var id := "sample" + str(i)
		rows.append({"id": id, "text": "%d " % i + "示例文本 ".repeat(1 + i % 31),
			"speaker": "reader", "code": "track " + str(i), "sources": ["test"]})
		_marks[id] = true
	var panel := Control.new()
	root.add_child(panel)
	var listen := Listen.new()
	panel.add_child(listen)
	var before := get_node_count()
	var memory := OS.get_static_memory_usage()
	var start := Time.get_ticks_usec()
	listen.open(panel, null, mode, rows, func(id): return _marks.has(id), Callable(), {"only": false}, Callable())
	var opening := Time.get_ticks_usec() - start
	var bytes := OS.get_static_memory_usage() - memory
	for frame in 3:
		await process_frame
	var nodes := get_node_count() - before
	var samples := PackedByteArray()
	samples.resize(480000)
	samples.fill(0)
	var clip := AudioStreamWAV.new()
	clip.mix_rate = 48000
	clip.data = samples
	listen._player.stream = clip
	listen._player.play()
	var ok := true
	var toggles := []
	for i in 4:
		start = Time.get_ticks_usec()
		listen._choose(0)
		toggles.append(Time.get_ticks_usec() - start)
		for frame in 2:
			await process_frame
		ok = ok and listen._player.stream == clip and listen._player.stream_paused == (i % 2 == 0)
	var turns := []
	for i in 10:
		start = Time.get_ticks_usec()
		listen.step_page(1 if i < 5 else -1)
		turns.append(Time.get_ticks_usec() - start)
		await process_frame
		if report and i == 4:
			ok = ok and listen._scroll.scroll_vertical > 0
	ok = ok and listen._scroll.scroll_vertical == 0
	toggles.sort()
	turns.sort()
	if report:
		print(mode.to_upper() + str(count), " ", JSON.stringify({"entries": count, "nodes": nodes,
			"open_ms": opening / 1000.0, "static_mib": bytes / 1048576.0,
			"toggle_ms": (toggles[1] + toggles[2]) / 2000.0, "page_ms": (turns[4] + turns[5]) / 2000.0}))
	listen.stop()
	panel.free()
	for frame in 2:
		await process_frame
	return ok


# Supply already authorized rows and take the full-scan path. Measure the
# gallery shell, wrapping and list binding without reading any real history.
class Archive:
	var rows := []
	var _ui := {"favorites": {}}
	var _history:
		get: return self
	var _navigation:
		get: return self

	func favorite_positions(_marks, _prelude): return null
	func history_size() -> int: return rows.size()
	func prelude_log_size() -> int: return 0
	func _age_log_row(i: int, _prelude: bool, _brief := false) -> Dictionary: return rows[i]


class Gallery extends "res://gallery/gallery.gd":
	var resolved_at := 0
	var ready_at := 0

	func _resolve_voice(_row: Dictionary) -> Dictionary:
		resolved_at = Time.get_ticks_usec()
		return {"available": true}

	func _hint(symbol: String, text: String) -> void:
		super(symbol, text)
		ready_at = Time.get_ticks_usec()


func _gallery(count: int) -> bool:
	var archive := Archive.new()
	for i in count:
		var id := "sample" + str(i)
		archive.rows.append({"id": id, "favorite_key": id, "speaker": "reader",
			"text": "%d " % i + "示例文本 ".repeat(1 + i % 31)})
		archive._ui.favorites[id] = true
	var gallery := Gallery.new()
	root.add_child(gallery)
	gallery.bind_player(archive)
	gallery._tab = "voice"
	gallery.show()
	var start := Time.get_ticks_usec()
	gallery._refresh()
	var first := Time.get_ticks_usec() - start
	var frames := 0
	while not gallery.ready_at and frames < 1000:
		await process_frame
		frames += 1
	var ok := gallery.ready_at > 0 and gallery._voices_ready and gallery._sound._rows.size() == count
	for frame in 3:
		await process_frame
	archive._ui.favorites.erase("sample2")
	var removal := Time.get_ticks_usec()
	gallery._sound.update_favorites()
	removal = Time.get_ticks_usec() - removal
	ok = ok and gallery._sound._rows.size() == count - 1
	if count > 8:
		print("SCAN" + str(count), " ", JSON.stringify({"switch_ms": first / 1000.0,
			"finish_ms": (gallery.ready_at - gallery.resolved_at) / 1000.0, "frames": frames,
			"wall_ms": (gallery.ready_at - start) / 1000.0, "remove_ms": removal / 1000.0}))
	gallery.close()
	gallery.free()
	for frame in 3:
		await process_frame
	return ok
