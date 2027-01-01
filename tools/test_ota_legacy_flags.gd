extends SceneTree
## Recover only the original G0 writes that precede this legacy line.
## We replay ordinary actions with position-only receipts. No media or
## player progress is loaded, and all changes stay in a private Session.
const Session := preload("res://formal/session.gd")
const Menu := preload("res://formal/cleared_chapter_select.gd")
var session := Session.new()
var checks := 0
var errors := 0


func _check(value: bool, label: String) -> void:
	checks += 1
	if not value:
		printerr("OTA legacy flags failed ", label)
		errors += 1


func _initialize() -> void:
	if not session._prepare():
		quit(2)
		return
	for scene in ["31_1", "24_1b", "41_3", "11_1a", "11_1b"]:
		var pair := _pages(scene, 32129 if scene == "11_1b" else 1441)
		if not pair.has("after"):
			_check(false, "missing page " + scene)
			continue
		if scene in ["11_1a", "11_1b"]:
			if not pair.has("before"):
				_check(false, "missing preceding page " + scene)
				continue
			_restore(pair.before, scene == "11_1b", false)
		_restore(pair.after, scene in ["11_1a", "11_1b"], scene == "11_1b")
		# Modern snapshots carry the real page and never need legacy inference.
		_restore(pair.after, false, false, false)
		if scene == "31_1":
			_compatibility(pair.after)
			_mismatches(pair.after)
	print("OTA legacy flags ", checks, " checks, errors ", errors)
	quit(1 if errors else 0)


func _pages(scene: String, site: int) -> Dictionary:
	session.load_profile({})
	var ticket := session.cleared_chapter_selection("OTA:" + scene, Menu.DOMAIN)
	if not ticket.has("bookmark"):
		return {}
	var event := session.restore(ticket.bookmark.runtime, true)
	var pair := {}
	for i in 1600:
		if event.get("scene") != scene:
			break
		if event.get("kind") == "line" and event.has("ota_source_line"):
			if event.ota_source_line.literal_pc > site:
				pair["after"] = session.snapshot()
				break
			if not pair.has("before"):
				pair["before"] = session.snapshot()
			event = _advance(event)
		elif event.get("kind") == "action" and event.action.command in [
				"audio.ota_chapter", "ota.chapter_visual", "ota.chapter_message"]:
			event = session.complete(event.token, {"ok": true, "site": event.action.origin.site.offset})
		else:
			break
	return pair


func _advance(event: Dictionary) -> Dictionary:
	return session.advance({"confirmed": true, "ota_wait_pc": event.ota_source_line.wait_pc}, true)


func _restore(source: Dictionary, g207: bool, g32: bool, legacy := true) -> void:
	var saved := source.duplicate(true)
	var scene: String = saved.reference.scene
	var label: String = scene + "/" + saved.reference.step
	var flags: Dictionary = saved.state.side.OTA.flags
	for key in ["207", "32"]:
		flags.erase(key)
		saved.state.profile.get("side_ota", {}).erase(key)
	if legacy:
		saved.event.erase("ota_source_line")
		saved.event.erase("native_cursor")
		saved.native_cursor = {}
	var before := var_to_bytes(saved)
	session.load_profile({})
	var event := session.restore(saved)
	if event.get("kind") != "line" or event.get("reference") != saved.reference:
		_check(false, "wrong line " + label)
		return
	_check(event.ota_source_line.wait_pc == source.event.ota_source_line.wait_pc, "wait " + label)
	var rewritten := session.snapshot()
	var after: Dictionary = rewritten.state.side.OTA.flags
	_check(after.get("207", 0) == int(g207), "G207 " + label)
	_check(after.get("32", 0) == int(g32), "G32 " + label)
	_check(rewritten.event.get("native_cursor") == rewritten.native_cursor and not rewritten.native_cursor.is_empty(),
			"event cursor " + label)
	var reloaded := session.restore(rewritten)
	_check(reloaded.get("kind") == "line" and reloaded.get("reference") == saved.reference \
			and reloaded.get("native_cursor") == source.native_cursor \
			and reloaded.get("epoch") != event.epoch, "resave " + label)
	_check(before == var_to_bytes(saved), "changed bookmark " + label)
	if scene in ["31_1", "24_1b"]:
		if reloaded.get("kind") != "line":
			return
		var next := _advance(reloaded)
		for i in 90:
			if next.get("kind") == "line":
				next = _advance(next)
			elif next.get("kind") == "action" and next.action.command in [
					"audio.ota_chapter", "ota.chapter_visual", "ota.chapter_message"]:
				next = session.complete(next.token, {"ok": true, "site": next.action.origin.site.offset})
			else:
				break
		_check(next.get("kind") != "blocked", "advance " + label)
		_check(not session.profile().get("side_ota", {}).has("207"), "persistent G207 " + label)


func _compatibility(source: Dictionary) -> void:
	for version in ["old_site", "migrated", "empty_event_cursor"]:
		var prior := source.duplicate(true)
		prior.state.side.OTA.flags.merge({"207": 1, "32": 1}, true)
		match version:
			"old_site":
				prior.event.erase("ota_source_line")
				prior.native_cursor.erase("record_sha256")
				prior.event.native_cursor = prior.native_cursor.duplicate(true)
			"migrated":
				prior.event.erase("native_cursor")
			"empty_event_cursor":
				prior.event.native_cursor = {}
		var restored := session.restore(prior)
		_check(restored.get("kind") == "line" and restored.get("native_cursor") == source.native_cursor,
				"repair " + version)
		var flags: Dictionary = session.snapshot().state.side.OTA.flags
		_check(flags.get("207") == 1 and flags.get("32") == 1, "lost inherited flags " + version)


func _mismatches(source: Dictionary) -> void:
	for key in ["scene", "site", "record_sha256"]:
		var bad := source.duplicate(true)
		bad.native_cursor[key] = "foreign"
		bad.event.native_cursor = bad.native_cursor.duplicate(true)
		_check(not session.validate_snapshot(bad), "wrong cursor " + key)
		bad.event.erase("native_cursor")
		_check(not session.validate_snapshot(bad), "wrong migrated cursor " + key)
		bad.event.erase("ota_source_line")
		bad.event.native_cursor = bad.native_cursor.duplicate(true)
		_check(not session.validate_snapshot(bad), "wrong legacy cursor " + key)
	for key in ["wait_pc", "message", "wait_sha256"]:
		var bad := source.duplicate(true)
		bad.event.ota_source_line[key] = []
		_check(not session.validate_snapshot(bad), "invalid page " + key)
	var missing := source.duplicate(true)
	missing.state.side.OTA.flags = []
	_check(not session.validate_snapshot(missing), "invalid flag bank")
	for key in ["product_id", "epoch", "native_cursor", "wait"]:
		var bad := source.duplicate(true)
		match key:
			"product_id":
				bad.product_id = "main"
			"epoch":
				bad.state.side.OTA.epoch = "stale"
			"native_cursor":
				bad.event.native_cursor.site += 1
			"wait":
				bad.event.ota_source_line.wait_pc += 1
		var before := session.current()
		_check(session.restore(bad).get("kind") == "blocked" and session.current() == before,
				"replaced current line " + key)
