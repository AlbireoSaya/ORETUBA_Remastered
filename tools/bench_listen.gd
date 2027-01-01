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
