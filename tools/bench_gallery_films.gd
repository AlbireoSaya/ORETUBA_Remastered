extends SceneTree
## Refresh a hidden gallery. Do not play movies or present the covers.
const Gallery := preload("res://gallery/gallery.gd")
const Library := preload("res://formal/ui/ending/library.gd")
var _panel := Gallery.new()
var _gap := 0
var _first_cover := 0
var _keys: Array


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.add_child(_panel)
	_panel._tab = "movies"
	var page := 1 if "--openings" in OS.get_cmdline_user_args() else 0
	_keys = Library.FEATURES if page == 1 else Gallery.ORDER
	_panel._view().page = page
	_panel._domain = "personal"
	_panel._refresh()
	await process_frame
	_panel._domain = "cleared"
	var ids := []
	var times := []
	var setup := []
	var reuse := []
	var opening := Time.get_ticks_usec()
	for pass_id in 5:
		var start := Time.get_ticks_usec()
		_panel._refresh()
		setup.append((Time.get_ticks_usec() - start) / 1000.0)
		var current := await _wait_for_covers()
		times.append((Time.get_ticks_usec() - start) / 1000.0)
		if current.size() != _keys.size():
			printerr("Missing covers at pass ", pass_id)
			_panel.free()
			quit(1)
			return
		if pass_id:
			var same := 0
			for i in ids.size():
				same += int(ids[i] == current[i])
			reuse.append(same)
		ids = current
		await process_frame
	var first: float = times.pop_front()
	times.sort()
	_panel._view().page = 1 - page
	_panel._refresh()
	for frame in 2:
		await process_frame
	_panel._view().page = page
	var back := Time.get_ticks_usec()
	_panel._refresh()
	var return_setup := (Time.get_ticks_usec() - back) / 1000.0
	var returned := await _wait_for_covers()
	var reopen := (Time.get_ticks_usec() - back) / 1000.0
	var kept := 0
	for id: int in returned:
		kept += int(id in ids)
	_panel.free()
	for frame in 3:
		await process_frame
	var retained := 0
	for id: int in returned:
		retained += int(is_instance_id_valid(id))
	var first_setup: float = setup.pop_front()
	setup.sort()
	print("FILMS ", JSON.stringify({"first_ms": first, "refresh_ms": (times[1] + times[2]) * .5,
		"reuse": reuse, "return_ms": reopen, "warm": kept, "retained": retained,
		"first_setup_ms": first_setup, "refresh_setup_ms": (setup[1] + setup[2]) * .5,
		"first_cover_ms": (_first_cover - opening) / 1000.0,
		"return_setup_ms": return_setup, "max_wait_gap_ms": _gap / 1000.0}))
	quit(0 if retained <= 2 and returned.size() == _keys.size() else 1)


func _wait_for_covers() -> Array:
	var previous := Time.get_ticks_usec()
	var deadline := previous + 10000000
	while previous < deadline:
		var ready := _ids()
		if not ready.is_empty():
			return ready
		await process_frame
		var now := Time.get_ticks_usec()
		_gap = maxi(_gap, now - previous)
		previous = now
	return []


func _ids() -> Array:
	var ids := []
	for key: String in _keys:
		var crop := _panel._content.get_node_or_null("Movie_" + key + "/Crop")
		if crop == null or crop.get_child_count() != 1:
			continue
		var art := crop.get_child(0) as TextureRect
		if art == null or art.texture == null:
			continue
		if _first_cover == 0:
			_first_cover = Time.get_ticks_usec()
		ids.append(art.texture.get_instance_id())
	return ids if ids.size() == _keys.size() else []
