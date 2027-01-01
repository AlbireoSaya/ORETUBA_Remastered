extends SceneTree
## Real index and rules, simulated file presence. Never display original art.
const Paths := preload("res://formal/data_paths.gd")
const Index := preload("res://formal/gallery_catalog.gd")
const Rating := preload("res://formal/age_rating.gd")
const PanelUI := preload("res://formal/ui/gallery.gd")
const Notice := preload("res://formal/ui/h12_new_picture.gd")
var _errors := 0


class MockCatalog:
	extends "res://formal/gallery_catalog.gd"
	var missing := {}

	func present(row: Dictionary) -> bool:
		return not _root.is_empty() and not missing.has(row.id)

	func texture_for(_row: Dictionary) -> Texture2D:
		return null


func _initialize() -> void:
	_run.call_deferred()


func _check(ok: bool, detail: String) -> void:
	if not ok:
		printerr("FAIL ", detail)
		_errors += 1


func _run() -> void:
	var scratch := DirAccess.create_temp("wingless-gallery")
	var data := Paths.root()
	var rating := Rating.new()
	var catalog := MockCatalog.new()
	if scratch == null or not rating.configure(data):
		printerr("Gallery data unavailable")
		quit(1)
		return
	var worker := Thread.new()
	var guide := Index.new()
	if worker.start(guide.configure.bind(data)) != OK:
		printerr("Cannot start catalog worker")
		quit(1)
		return
	var ready := catalog.configure(data)
	var other: Variant = worker.wait_to_finish()
	if not ready or other != true:
		printerr("Cannot read gallery index")
		quit(1)
		return
	_check(is_same(catalog.rows()[0], guide.rows()[0]), "concurrent copies")
	_check_unlocks(catalog, rating)
	_check_files(catalog, data, scratch.get_current_dir())
	_check(guide._root == data and guide.rows().size() == 1186, "shared mutable roots")
	for frame in 5:
		await process_frame
	print("Gallery catalog ", "PASS" if _errors == 0 else "FAIL")
	quit(0 if _errors == 0 else 1)


func _check_unlocks(catalog: MockCatalog, rating: Rating) -> void:
	var notice := Notice.new()
	notice.catalog = catalog
	var rows := catalog.rows()
	var flags := {}
	var full := {"ot_flags": {}}
	for row: Dictionary in rows:
		if row.kind != "cg":
			continue
		for gate: Array in row.gates:
			if gate.size() == 2 and gate[0] == "ot_flags":
				flags[int(gate[1])] = true
				full.ot_flags[str(int(gate[1]))] = 1
	_check(rows.size() == 1186 and flags.size() == 355, "pinned catalog coverage")
	_check(rows.all(_sealed), "writable catalog entry")
	var original := var_to_bytes(full)
	_check(notice.newly_available(-1, {"ot_flags": {"-1": 1}}, "personal", rating, false).is_empty(),
			"unknown receipt")
	_check(notice.newly_available(0, {"ot_flags": null}, "personal", rating, false).is_empty(),
			"malformed bank")
	var checked := 0
	for flag: int in flags:
		var single := {"ot_flags": {str(flag): 1}}
		for mode in 4:
			var profile: Dictionary = full if mode == 2 else single
			var restricted := mode == 1
			var expected := _scan(catalog, rows, profile, flag, rating, restricted)
			if mode == 3 and not expected.is_empty():
				catalog.missing[expected.id] = true
				expected = _scan(catalog, rows, profile, flag, rating, restricted)
			var actual := notice.newly_available(flag, profile, "personal", rating, restricted)
			_check(actual == expected, "unlock %s case %s" % [flag, mode])
			catalog.missing.clear()
			checked += 1
		_check(notice.newly_available(flag, single, "cleared", rating, false).is_empty(), "cleared")
	_check(var_to_bytes(full) == original, "changed player flags")
	rows.clear()
	_check(catalog.rows().size() == 1186, "mutable list alias")
	print("Gallery unlock comparisons ", checked)


func _sealed(value: Variant) -> bool:
	if value is Array:
		return value.is_read_only() and value.all(_sealed)
	if value is Dictionary:
		return value.is_read_only() and value.values().all(_sealed)
	return true


func _scan(catalog: MockCatalog, rows: Array[Dictionary], profile: Dictionary, flag: int,
		rating: Rating, restricted: bool) -> Dictionary:
	# Independent linear walk, removing just this receipt from a copy.
	var before := profile.duplicate(true)
	before.ot_flags.erase(str(flag))
	for row: Dictionary in rows:
		if row.kind != "cg":
			continue
		for gate: Array in row.gates:
			if gate.size() != 2 or gate[0] != "ot_flags" or int(gate[1]) != flag:
				continue
			if restricted and not rating.allows_gallery_entry(row.id, "picture"):
				break
			if catalog.available(row, profile, "personal", Callable()) \
					and not catalog.available(row, before, "personal", Callable()):
				return row
	return {}


func _write(path: String, text: String) -> bool:
	var f := FileAccess.open(path, FileAccess.WRITE)
	if not f:
		return false
	var written := f.store_string(text)
	f.close()
	return written


func _check_files(catalog: MockCatalog, data: String, scratch: String) -> void:
	var path := scratch.path_join(Index.FILE)
	var text := FileAccess.get_file_as_string(data.path_join(Index.FILE))
	var changed := text.replace('"gates"', '"gateS"')
	if changed == text or DirAccess.make_dir_recursive_absolute(path.get_base_dir()) != OK \
			or DirAccess.copy_absolute(data.path_join(Rating.RULES), scratch.path_join(Rating.RULES)) != OK \
			or not _write(path, text):
		_check(false, "scratch index")
		return
	var page := PanelUI.new()
	page._originals = catalog
	page.bind_profile(func(): return {}, func(): return "cleared")
	root.add_child(page)
	var previous := Paths._selected
	Paths._selected = scratch
	page.open_gallery()
	var count := page._rows.size()
	var id := "recall:OT:" + Index.CODA
	var entry := page.recall_entry(id)
	_check(count == 1186 and not entry.is_empty(), "open and recall")
	if not entry.is_empty() and not entry.image.is_read_only():
		entry.image.file = "modified"
		_check(page.recall_entry(id).image.file != "modified", "mutable recall alias")
	else:
		_check(false, "recall should return a writable copy")
	_check(_write(path, changed), "replace index")
	_check(page.recall_entry(id).is_empty(), "replay after replacement")
	page.age_mode_changed()
	_check(page._rows.is_empty() and catalog.rows().is_empty() and catalog.recall(id).is_empty(),
			"stale gallery after replacement")
	_check(not Index.new().configure(scratch), "other owner accepted replacement")
	_check(_write(path, text), "restore index")
	page.bind_age_mode(func(): return true)
	page.age_mode_changed()
	_check(not page._rows.is_empty() and page._rows.size() < count, "restore with age filter")
	for row: Dictionary in page._rows:
		_check(page._allowed_by_rating(row), "age filter")
	_check(DirAccess.rename_absolute(path, path + ".absent") == OK, "move scratch index")
	page.age_mode_changed()
	_check(page._rows.is_empty() and catalog.recall(id).is_empty(), "missing index")
	_check(DirAccess.rename_absolute(path + ".absent", path) == OK, "restore scratch index")
	page.bind_age_mode(func(): return false)
	page.age_mode_changed()
	_check(page._rows.size() == count and not page.recall_entry(id).is_empty(), "restored gallery")
	_check(not catalog.configure(scratch.path_join("missing")) and catalog.rows().is_empty()
			and catalog.recall(id).is_empty(), "failed root retained previous rows")
	page.close()
	page.queue_free()
	Paths._selected = previous
