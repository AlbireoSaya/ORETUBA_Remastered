extends SceneTree
## This test writes and damages synthetic slots. Require a fresh test
## profile even when launched manually. On Linux set XDG_DATA_HOME to
## an empty directory created with mktemp -d -t WinglessBench-XXXXXXXX.
const Bench := preload("bench_slots.gd")
const Store := preload("res://formal/player_storage.gd")
const Domain := Store.Domain
const Hub := preload("res://system/hub.gd")
const Manuscript := preload("res://formal/manuscript.gd")
const Player := preload("res://formal/player.gd")
const PlayerUI := preload("res://formal/ui/player_ui.gd")
const Grid := preload("res://formal/ui/storage.gd")
const MODE := Domain.PERSONAL
var _hub := Hub.new()


func _initialize() -> void:
	if not Bench.isolated():
		printerr("Refusing to write outside a fresh WinglessBench- test profile")
		_hub.free()
		quit(2)
		return
	_hub.ui = {"values": {"quick_count": 3}}
	if "--continue-refresh" in OS.get_cmdline_user_args():
		_title.call_deferred()
		return
	var ok := true
	for check: Callable in [_stamps, _ties, _recovery, _rotation, _domains, _staged, _pending, _previews]:
		if not check.call():
			printerr("FAIL storage ", check.get_method())
			ok = false
			break
	if ok and "--stress-player-storage" in OS.get_cmdline_user_args():
		ok = _check_cache()
		if not ok:
			printerr("FAIL revision cache")
	Domain.finish_autosave()
	_hub.free()
	if ok:
		print("PASS slot order, recovery, marks, quick rotation, autosave snapshot, progress domains and previews")
	quit(0 if ok else 1)


func _put(key: String, stamp: int) -> bool:
	return Store.write(key, {"key": key, "stamp": stamp}, {"saved_msec": stamp}, MODE)


func _title() -> void:
	_hub.free()
	if change_scene_to_file("res://formal/title_startup.tscn") != OK:
		quit(2)
		return
	var deadline := Time.get_ticks_msec() + 90000
	var ok := false
	while Time.get_ticks_msec() < deadline:
		await process_frame
		if current_scene != null and current_scene.name == "FormalPlayer" and current_scene._title_data_initialized:
			ok = await _continue_refresh(current_scene._ui)
			current_scene.notification(Node.NOTIFICATION_WM_CLOSE_REQUEST)
			current_scene.queue_free()
			break
	for i in 12:
		await process_frame
	print("Continue refresh ", "PASS" if ok else "FAIL")
	quit(0 if ok else 1)


func _button_ready(ui: PlayerUI, enabled: bool) -> bool:
	var deadline := Time.get_ticks_msec() + 10000
	while ui._slot_scan != null and Time.get_ticks_msec() < deadline:
		await process_frame
	var button: Button = ui.artwork.get_node("Menu/Button2")
	return ui._slot_scan == null and not ui._slot_poll.is_valid() and not ui.artwork._busy[1] \
		and button.disabled != enabled and button.tooltip_text.is_empty() == enabled


func _continue_refresh(ui: PlayerUI) -> bool:
	if not await _button_ready(ui, false):
		return false
	ui.sync_continue()
	var scan := ui._slot_scan
	if scan == null or not _put("slot-01", 1):
		return false
	for i in 8:
		ui.sync_continue()
	if scan != ui._slot_scan or not await _button_ready(ui, true):
		return false
	# Switch before the pending result can be observed. The button should
	# disable immediately, then reflect only the new domain's files.
	for mode: String in [Domain.CLEARED, MODE]:
		ui.sync_continue()
		var switch := Store.prepare_mode_switch(mode)
		if switch.is_empty() or not Store.commit_mode_switch(switch):
			return false
		ui.sync_continue()
		if not ui.artwork.get_node("Menu/Button2").disabled or not await _button_ready(ui, mode == MODE):
			return false
	if not _damage(Store._path("slot-01", "a"), false):
		return false
	ui.sync_continue()
	return await _button_ready(ui, false)


func _damage(path: String, truncate: bool) -> bool:
	var bytes := FileAccess.get_file_as_bytes(path)
	if bytes.size() <= Store.HEADER_BYTES:
		return false
	if truncate:
		bytes.resize(Store.HEADER_BYTES - 1)
	else:
		# Same header, same length. An earlier successful read proves
		# nothing about a later read until the payload bytes agree.
		bytes[-1] ^= 1
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		return false
	var ok := file.store_buffer(bytes)
	file.close()
	return ok


func _stamps() -> bool:
	# A damaged optional timestamp must not make the only readable save
	# disappear from Continue, even with a positive local UTC offset.
	var key := "slot-119"
	var summary := {"time": "2024-02-30 16:04:07", "saved_msec": -1, "damaged": "bad", "title": {}}
	if not Store.write(key, {"slot": key}, summary, MODE) or _hub.latest_slot() != key:
		return false
	var record := Store.metadata(key, MODE, false)
	if record.is_empty() or record.has("damaged") or record.has("title"):
		return false
	var fallback := FileAccess.get_modified_time(record.path) * 1000
	if Hub.Ranking._stamp(record) != fallback:
		return false
	record.erase("saved_msec")
	for date in ["2024-13-11T12:00:00", "2024-11-01T25:00:00", "2023-02-29T01:20:00",
			"2100-02-29 16:15:14", "2021-09-00 16:15:14", "not a valid date/time"]:
		record.time = date
		if Hub.Ranking._stamp(record) != fallback:
			return false
	for date in ["2000-02-29 08:38:01", "2024-02-29T16:04:07", "2024-12-31 23:59:59"]:
		record.time = date
		if Hub.Ranking._stamp(record) != Time.get_unix_time_from_datetime_string(date) * 1000 \
				- Time.get_time_zone_from_system().bias * 60000:
			return false
	return Store.annotate(key, "remove", true, 1, MODE)


func _ties() -> bool:
	# Exercise both the single worker and parallel header scans.
	for i in 65:
		if not _put(Store.slot_key(i + 1), 100 if i % 4 == 0 else 90):
			return false
		if i in [15, 16, 31, 32, 64] and _hub.latest_slot() != "slot-01":
			return false
	# Slot 17 has the highest header, but its readable backup should
	# lose to the first equally recent slot after payload validation.
	return _put("slot-17", 500) and _hub.latest_slot() == "slot-17" \
		and _damage(Store._path("slot-17", "b"), false) and _hub.latest_slot() == "slot-01"


func _recovery() -> bool:
	var key := "slot-01"
	if not Store.annotate(key, "memo", "   sample   ", 1, MODE) or not Store.annotate(key, "starred", true, 1, MODE) \
			or not Store.annotate(key, "protected", true, 1, MODE) or _put(key, 200) \
			or Store.annotate(key, "remove", true, 1, MODE) or not Store.annotate(key, "protected", false, 1, MODE):
		return false
	if not _put(key, 300):
		return false
	var current := Store.metadata(key, MODE, false)
	if current.get("memo") != "sample" or not current.starred or current.sequence != 2:
		return false
	var expected := Store.slot_expectation(key, current, MODE)
	if not _damage(current.path, false) or Store.write(key, {"stale": true}, {}, MODE, expected):
		return false
	var backup := Store.metadata(key, MODE, false)
	var read := Store.read_slot(key, {})
	if backup.get("sequence") != 1 or not backup.backup_recovered or backup.damaged_peer \
			or read.get("payload") != {"key": key, "stamp": 100} or not read.backup_recovered:
		return false
	# Clearing a backup must retire the failed newer generation too.
	if not Store.annotate(key, "remove", true, 1, MODE) or Store.has_revision(key) or not _put(key, 400):
		return false
	var fresh := Store.metadata(key, MODE, false)
	return fresh.get("sequence") == 3 and fresh.memo.is_empty() and not fresh.starred


func _rotation() -> bool:
	if not _put("quick", 10) or not Store.annotate("quick", "protected", true, 1, MODE) \
			or not _put("quick-02", 20) or not _put("quick-02", 30):
		return false
	var path := Store._path("quick-02", "b")
	if not _damage(path, true):
		return false
	var digest := FileAccess.get_sha256(path)
	var cell := Store.metadata("quick-02", MODE, false)
	if not cell.get("damaged_peer") or cell.backup_recovered or _hub.next_quick() != "quick-03" \
			or _put("quick-02", 40) or Store.annotate("quick-02", "remove", true, 1, MODE):
		return false
	if not _put("quick-03", 50) or _hub.next_quick() != "quick-03" or _hub.latest_quick() != "quick-03":
		return false
	if not _damage(Store._path("quick-03", "a"), false):
		return false
	return _hub.next_quick().is_empty() and _hub.latest_quick() == "quick-02" \
		and FileAccess.get_sha256(path) == digest and not _put("quick-03", 60)


func _domains() -> bool:
	var navigation := Player.Navigation.new()
	var walk := navigation.reached_choices
	walk.begin("run")
	var ref := {"source": "OT", "scene": "first", "step": "1"}
	var event := {"kind": "choice", "reference": ref, "options": [{"id": "a"}, {"id": "b"}]}
	walk.note_menu({"product": "main", "presentation": {}, "runtime": {"epoch": "run",
		"product_id": "main", "event": event, "reference": ref}})
	walk.leave_menu("a")
	var expected := var_to_bytes(navigation.export_history(true))
	var snapshot := {"history": navigation._history_for_write(), "progress": {"n": 1}}
	navigation.free()
	if not snapshot.history.has(Player.ChoiceWalk.KEY) or var_to_bytes(snapshot.history) != expected:
		return false
	var receipt := {}
	var done := func(report: Dictionary, _notify: bool) -> void: receipt.merge(report)
	if not Store.post_auto("auto-01", snapshot, {}, MODE, "test", done):
		return false
	walk.resume(walk.target(-1)[Player.ChoiceWalk.CURSOR], "changed", event)
	walk.leave_menu("b")
	if walk.snapshot().entries[0].accepted != "b" or var_to_bytes(snapshot.history) != expected:
		return false
	snapshot.progress.n = 2
	var switch := Store.prepare_mode_switch(Domain.CLEARED)
	var profile := Store.read("profile")
	var slot := Store.read("auto-01")
	if switch.is_empty() or not receipt.get("slot") or not receipt.get("profile") \
			or profile.get("progress") != {"n": 1} or slot.get("progress") != {"n": 1} \
			or var_to_bytes(profile.get("history")) != expected or var_to_bytes(slot.get("history")) != expected:
		return false
	if _put("slot-01", 999) or not Store.commit_mode_switch(switch) or _put("slot-01", 500) \
			or not _hub.latest_slot().is_empty() or not Store.write("slot-01", {"new": true}):
		return false
	switch = Store.prepare_mode_switch(MODE)
	return not switch.is_empty() and Store.commit_mode_switch(switch) and Store.active_mode() == MODE \
		and Store.read("slot-01").get("stamp") == 400 and Store.read("slot-01", Domain.CLEARED) == {"new": true}


func _staged() -> bool:
	# A valid replacement from a different write cannot authorize a
	# rename. Check ordinary commits and receipt-bearing migrations.
	if not _put("slot-66", 7) or not _put("slot-67", 8):
		return false
	var path := Store._path("slot-66", "a")
	var other := Store._path("slot-67", "a")
	var bytes := FileAccess.get_file_as_bytes(path)
	var offset := Store.HEADER_BYTES + bytes.decode_u32(4)
	var encoded := bytes.slice(Store.HEADER_BYTES, offset)
	var payload := bytes.slice(offset)
	for capture in [false, true]:
		var staged := Store._verify_staged_file(path, encoded, payload, capture)
		if staged.is_empty() or staged.header.saved_msec != 7 \
				or staged.digest != (FileAccess.get_sha256(path) if capture else "") \
				or not Store._verify_staged_file(other, encoded, payload, capture).is_empty():
			return false
		var wrong := payload.duplicate()
		wrong[-1] ^= 1
		if not Store._verify_staged_file(path, encoded, wrong, capture).is_empty():
			return false
		var changed: Dictionary = bytes_to_var(encoded)
		changed.saved_msec = 8
		if not Store._verify_staged_file(path, var_to_bytes(changed), payload, capture).is_empty():
			return false
	return _damage(path, false) and Store._verify_staged_file(path, encoded, payload, false).is_empty()


func _pending() -> bool:
	# The writer's own bytes must still be decoded once. A malformed
	# legacy container is a valid Variant with an unreadable history.
	var bad := {"history": {"schema": Store.LegacyNavigation.LEGACY_SCHEMA, "rows": "broken"}}
	var key := "slot-68"
	if not Store.write(key, bad):
		return false
	var header := Store._read_metadata(Store._path(key, "a"))
	var cache := Store._readability_key(header)
	var entries := Store._verified_revisions
	if not entries.has(cache) or entries[cache].parsed or entries[cache].wire.is_empty() \
			or not Store.metadata(key, MODE, false).is_empty() or not Store._is_rejected_revision(header) or entries.has(cache):
		return false
	key = "slot-69"
	if not _put(key, 8):
		return false
	header = Store._read_metadata(Store._path(key, "a"))
	cache = Store._readability_key(header)
	return entries.has(cache) and not entries[cache].parsed and Store.metadata(key, MODE, false).get("sequence") == 1 \
			and entries[cache].parsed and _bounded()


func _bounded() -> bool:
	var used := 0
	for entry: Store.Revision in Store._verified_revisions.values():
		if entry.wire.size() > Store.VERIFIED_WIRE_LIMIT:
			return false
		used += entry.wire.size()
	return used == Store._verified_wire_bytes and used <= Store.VERIFIED_WIRE_BUDGET \
		and Store._verified_revisions.size() <= Store.VERIFIED_REVISION_LIMIT


func _previews() -> bool:
	var player := Player.new()
	var ui := PlayerUI.new()
	ui.host = player
	ui.storage = Grid.new()
	var ok := _preview_cases(ui, player)
	ui.storage.free()
	ui.free()
	player.free()
	return ok


func _preview_cases(ui: PlayerUI, player: Player) -> bool:
	var ref := {"source": "OT", "scene": "s01_01a.sob", "step": "line-17"}
	var other := ref.merged({"step": "line-18"}, true)
	var payload := {"schema": Store.Custody.SLOT, "bookmark": {"runtime": {"reference": ref}}}
	var image := Image.create(32, 24, false, Image.FORMAT_RGB8)
	image.fill(Color.SKY_BLUE)
	var summary := {"source_reference": ref, "age_preview_safe": true, "preview_hidden": true,
		"thumbnail": image.save_jpg_to_buffer(),
		"speaker": "speaker", "chapter_title": "chapter", "memo": "note", "line": "sample"}
	var first := Store.slot_key(116)
	if not Store.write(first, payload, summary, MODE) \
			or not Store.write(Store.slot_key(117), payload, summary.merged({"source_reference": other}, true), MODE):
		return false
	player._all_ages = true
	player._age_rating.ready = true
	# A normal preview still resolves the manuscript and decodes its JPEG.
	var first_record := ui._record(115)
	Store.attach_thumbnail(first_record)
	if not first_record.get("texture") is Texture2D:
		return false
	player._age_rating._scenes["OT:s01_01a.sob"] = {"full": false, "by_step": {"line-17": {"start": "line-17"}}}
	# A restricted reference, a stale summary on first read, then a changed
	# same-length summary over an already verified and cached payload.
	ui.storage._scan = Store.DirectoryView.new()
	var path := Store._path(first, "a")
	for i in [115, 116, 115]:
		Manuscript.last_error = "not queried"
		var hidden := ui._record(i)
		Store.attach_thumbnail(hidden)
		if not hidden.get("preview_hidden", false) or hidden.has("thumbnail") or hidden.has("texture") \
				or hidden.has("speaker") or hidden.has("chapter_title") or hidden.has("memo") \
				or Manuscript.last_error != "not queried":
			return false
		if i == 116 and not _change_preview_reference(path, other):
			return false
	if Store.read(first, MODE) != payload:
		return false
	# A slot with an incomplete location can still be loaded for validation,
	# but no preview should be decoded or offered in this mode.
	var broken := summary.merged({"source_reference": {}, "thumbnail": PackedByteArray([1, 2, 3])}, true)
	var no_ref := {"schema": Store.Custody.SLOT, "bookmark": {"runtime": {"reference": {}}}}
	if not Store.write(Store.slot_key(118), no_ref, broken, MODE) or not ui._record(117).get("preview_hidden", false):
		return false
	player._all_ages = false
	var readable := ui._record(115)
	Store.attach_thumbnail(readable)
	if not readable.get("texture") is Texture2D:
		return false
	# A JPEG with a valid signature but only part of its header can
	# otherwise produce an empty Image, even on an OK decoder result.
	var partial := image.save_jpg_to_buffer().slice(0, 64)
	var damaged := Store.slot_key(120)
	if not Store.write(damaged, payload, {"thumbnail": partial}, MODE):
		return false
	var record := Store.metadata(damaged, MODE)
	return not record.is_empty() and not record.has("texture") and Store.read(damaged, MODE) == payload


func _change_preview_reference(path: String, ref: Dictionary) -> bool:
	var file := FileAccess.open(path, FileAccess.READ_WRITE)
	if file == null:
		return false
	file.seek(4)
	var length := file.get_32()
	file.seek(Store.HEADER_BYTES)
	var header: Dictionary = bytes_to_var(file.get_buffer(length))
	header.source_reference = ref
	var bytes := var_to_bytes(header)
	file.seek(Store.HEADER_BYTES)
	var ok := bytes.size() == length and file.store_buffer(bytes)
	file.close()
	return ok


func _check_cache() -> bool:
	# More than one full cache of poorly compressible slots. Exercise
	# retained bytes, parser-only entries, FIFO eviction and rejection.
	var noise := Crypto.new().generate_random_bytes(Store.VERIFIED_WIRE_LIMIT + 4096)
	if noise.size() <= Store.VERIFIED_WIRE_LIMIT:
		return false
	var chunk := noise.slice(0, 768 * 1024)
	var first := {}
	var last := {}
	for i in range(70, 110):
		var key := Store.slot_key(i)
		if not Store.write(key, {"i": i, "data": chunk}):
			return false
		last = Store.metadata(key, MODE, false)
		if last.is_empty() or not _bounded():
			return false
		if i == 70:
			first = last
	var entries := Store._verified_revisions
	if entries.has(Store._readability_key(first)) or entries[Store._readability_key(last)].wire.is_empty():
		return false
	if not entries[Store._readability_key(Store._read_metadata(Store._path("slot-80", "a")))].wire.is_empty():
		return false
	for key in ["slot-80", "slot-109"]:
		if not _damage(Store._path(key, "a"), false) or not Store.metadata(key, MODE, false).is_empty():
			return false
	Store._remember_rejected(last)
	if not _bounded() or entries.has(Store._readability_key(last)):
		return false
	if not Store.write("slot-110", {"data": noise}):
		return false
	var large := Store.metadata("slot-110", MODE, false)
	if large.is_empty() or not entries[Store._readability_key(large)].wire.is_empty() or not _bounded():
		return false
	print("Verified revision cache ", entries.size(), " entries, ", Store._verified_wire_bytes, " bytes")
	return _damage(large.path, false) and Store.metadata("slot-110", MODE, false).is_empty()
