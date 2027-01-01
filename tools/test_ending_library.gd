extends SceneTree
## Verify the installed index and JPEGs. Damage only temporary copies.
## No original art is displayed.
const Library := preload("res://formal/ui/ending/library.gd")
const Paths := preload("res://formal/data_paths.gd")
var _errors := 0
var _pixels := 0


func _initialize() -> void:
	_run.call_deferred()


func _check(ok: bool, label: String) -> void:
	if not ok:
		_errors += 1
		printerr("FAIL ending library ", label)


func _run() -> void:
	_check_permissions()
	var real := Paths.root()
	var saved := Paths._selected
	var temp := DirAccess.create_temp("ending-test")
	if temp == null or temp.make_dir("ending-r12") != OK or not _index():
		printerr("FAIL cannot read immutable ending metadata or create temporary directory")
		quit(1)
		return
	var worker := Thread.new()
	var started := worker.start(_index)
	_check(started == OK, "worker start")
	_check(_index(), "main index")
	if started == OK:
		_check(worker.wait_to_finish() == true, "worker index")
	_check(_revalidate(real, temp.get_current_dir()), "replacement and recovery")
	Paths._selected = saved
	var ids := _covers(real)
	for frame in 3:
		await process_frame
	var retained := 0
	for id in ids:
		retained += int(is_instance_id_valid(id))
	_check(retained <= 2, "released page still retained")
	print("Ending covers ", ids.size(), " retained ", retained, " pixel checks ", _pixels, " errors ", _errors)
	quit(0 if _errors == 0 else 1)


func _check_permissions() -> void:
	for value in [null, 0, 1, 1.0, 0.5, -1, INF, NAN, false, true, "1", "true", {}, []]:
		var profile := {"ot_flags": {"0": value, "0:1": value}, "side_ota": {"movie_v25": value},
				"np_asuka_clear": value}
		var expected := is_same(value, 1) or is_same(value, 1.0)
		for key: String in ["op1", "op2", "ota"]:
			_check(Library.feature_allowed(key, profile, "personal") == expected, "numeric flag " + key)
		_check(Library.feature_allowed("np", profile, "personal") == is_same(value, true), "boolean flag")
	var damaged := {"ot_flags": true, "side_ota": [], "np_asuka_clear": 1}
	for key: String in Library.FEATURES:
		_check(not Library.feature_allowed(key, damaged, "personal"), "malformed bank " + key)
		_check(Library.feature_allowed(key, {}, "cleared"), "cleared " + key)
		var profile := damaged.duplicate(true)
		Library.mark(profile, Library.SEEN, key)
		_check(Library.feature_allowed(key, profile, "personal"), "seen " + key)
	_check(not Library.feature_allowed("unknown", {}, "cleared"), "unknown feature")


func _index() -> bool:
	var index := Library.data()
	if index.get("music", []).size() != 162 or index.get("films", {}).size() != 13:
		return false
	return index.is_read_only() and index.films.is_read_only() and index.photos.is_read_only() \
			and index.music.is_read_only() and index.music[0].is_read_only() \
			and index.music[0].visits.is_read_only() and Library.film("asuka").is_read_only()


func _write(path: String, bytes: PackedByteArray) -> bool:
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		return false
	file.store_buffer(bytes)
	file.close()
	return FileAccess.get_file_as_bytes(path) == bytes


func _revalidate(real: String, scratch: String) -> bool:
	var film := Library.film("asuka")
	var texture := Library.photo("asuka")
	if film.is_empty() or texture == null:
		return false
	var ref := {"source": "OT", "scene": film.trigger}
	var wanted := {"asset_key": film.key, "use_id": film.use}
	var index := "ending-r12/library.json"
	var jpg := "ending-r12/" + Library.PHOTOS.asuka + ".jpg"
	var original := FileAccess.get_file_as_bytes(real.path_join(index))
	var art := FileAccess.get_file_as_bytes(real.path_join(jpg))
	if art.is_empty():
		return false
	Paths._selected = scratch
	var path := scratch.path_join(index)
	var image := scratch.path_join(jpg)
	if not Library.data().is_empty() or Library.photo("asuka") != null:
		return false
	if not _write(path, original) or Library.match_cue(ref, wanted) != "asuka" or Library.photo("asuka") != null:
		return false
	if not _write(image, art) or Library.photo("asuka") != texture:
		return false
	var altered := original.get_string_from_utf8().replace('"file"', '"filE"').to_utf8_buffer()
	if altered == original or altered.size() != original.size() or not _write(path, altered):
		return false
	if not Library.film("asuka").is_empty() or Library.photo("asuka") != null \
			or Library.match_cue(ref, wanted) != "":
		return false
	var corrupt := art.duplicate()
	corrupt[corrupt.size() >> 1] ^= 1
	if not _write(path, original):
		return false
	# Warm cards may skip another digest. A same-length change before
	# either preparation or publication must still revoke that texture.
	var cards := Library.finish_photos(Library.prepare_photos(["asuka"], true))
	if cards.get("asuka") == null:
		return false
	var warm := Library.prepare_photos(["asuka"], true)
	if not _write(image, corrupt) or not Library.finish_photos(warm).is_empty():
		return false
	if not Library.finish_photos(Library.prepare_photos(["asuka"], true)).is_empty():
		return false
	if not _write(image, art) or Library.finish_photos(Library.prepare_photos(["asuka"], true)) != cards:
		return false
	var invalid := Library.prepare_photos(["asuka"], true)
	if not _write(path, altered) or not Library.finish_photos(invalid).is_empty() or not _write(path, original):
		return false
	var pending := Library.prepare_photos(["asuka"])
	pending.join()
	if not _write(image, corrupt) or not Library.finish_photos(pending).is_empty() or Library.photo("asuka") != null:
		return false
	if not _write(image, art) or Library.photo("asuka") != texture:
		return false
	pending = Library.prepare_photos(["asuka"])
	pending.join()
	return _write(path, altered) and Library.finish_photos(pending).is_empty() \
			and _write(path, original) and Library.film("asuka") == film


func _covers(real: String) -> Array[int]:
	var keys: Array[String] = []
	keys.assign(Library.PEOPLE)
	keys.append_array(["asuka", "unknown"])
	var result := Library.photos(keys)
	var covers := Library.finish_photos(Library.prepare_photos(keys, true))
	_check(result.size() == Library.PEOPLE.size() and not result.has("unknown"), "page contents")
	_check(covers.size() == result.size() and not covers.has("unknown"), "card contents")
	var ids: Array[int] = []
	for key: String in Library.PEOPLE:
		var texture := result.get(key) as Texture2D
		var cover := covers.get(key) as Texture2D
		if texture == null or cover == null:
			_check(false, "missing " + key)
			continue
		ids.append(texture.get_instance_id())
		ids.append(cover.get_instance_id())
		_check(texture == Library.photo(key), "visible reuse " + key)
		_check(cover != texture and cover.get_size() * 2 == texture.get_size(), "half-resolution card " + key)
		var original := Image.load_from_file(real.path_join("ending-r12/" + Library.PHOTOS[key] + ".jpg"))
		_check(original != null and texture.get_size() == Vector2(original.get_size()), "size " + key)
		if DisplayServer.get_name() != "headless" and original != null:
			original.generate_mipmaps()
			var expected := ImageTexture.create_from_image(original).get_image()
			var actual := texture.get_image()
			_check(actual != null and expected != null and actual.has_mipmaps() \
					and actual.get_format() == expected.get_format() and actual.get_data() == expected.get_data(),
					"pixel and mipmap comparison " + key)
			var card := cover.get_image()
			_check(card != null and expected != null and card.has_mipmaps() \
					and card.get_format() == expected.get_format() \
					and card.get_data() == expected.get_data().slice(expected.get_mipmap_offset(1)),
					"card mipmap comparison " + key)
			_pixels += 2
	return ids
