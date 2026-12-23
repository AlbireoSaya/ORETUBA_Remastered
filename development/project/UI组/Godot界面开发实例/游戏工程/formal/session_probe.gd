extends SceneTree

const Session = preload("res://formal/session.gd")


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	if "--session-probe-aya" in OS.get_cmdline_user_args():
		_probe_aya()
		return
	if "--session-probe-misaki" in OS.get_cmdline_user_args():
		_probe_misaki()
		return
	if "--session-probe-sweep" in OS.get_cmdline_user_args():
		_sweep()
		return
	var session := Session.new()
	var event := session.boot("main")
	var actions := 0
	var lines := 0
	var stale_checked := false
	for i in 5000:
		match event.get("kind"):
			"action":
				actions += 1
				if not event.get("operation_id", "").is_empty():
					var wrong := session.complete("wrong-token", {"ok": true})
					if wrong.get("token") != event["token"]:
						_fail("A foreign token completed the actual cue.")
						return
					wrong = session.complete(event["token"], {"ok": true, "epoch": "stale"})
					if wrong.get("token") != event["token"]:
						_fail("An old epoch completed the actual cue.")
						return
					wrong = session.complete(event["token"], {"ok": true, "status": "submitted"})
					if wrong.get("token") != event["token"]:
						_fail("A submission receipt completed an actual wait.")
						return
					stale_checked = true
				event = session.complete(event["token"], _fixture_receipt(event))
			"line":
				lines += 1
				if lines == 1 and event.get("step") != "line-13":
					_fail("First real r07 line differs.")
					return
				event = session.advance()
			"choice":
				if lines != 709 or event.get("scene") != "s01_02c.sob" or not stale_checked:
					_fail("Unexpected first choice: %s / %d real lines" % [event.get("reference"), lines])
					return
				var bookmark := session.snapshot()
				var independent := session.snapshot()
				independent["state"]["ot"]["flags"]["808"] = -1
				if session.snapshot()["state"]["ot"]["flags"]["808"] != 0:
					_fail("A consumer mutated a live flag through its snapshot.")
					return
				var choices := {}
				for row: Dictionary in event["options"]:
					if not row["enabled"]:
						continue
					var result := session.choose(row["id"])
					choices[row["id"]] = result.get("scene")
					var restored := session.restore(bookmark)
					if restored.get("kind") != "choice" or restored.get("epoch") == bookmark["epoch"]:
						_fail("The actual choice bookmark could not be restored into a fresh epoch.")
						return
				if choices != {"row-0": "s01_02d1.sob", "row-1": "s01_02d2.sob"}:
					_fail("Observed destinations did not match the two formal branches: " + str(choices))
					return
				print("SESSION_PROBE_OK lines=%d actions=%d first_choice=%s choices=%s fixture_media=true" % [lines, actions, event["scene"], choices])
				quit(0)
				return
			_:
				_fail("Unexpected event: %s" % str(event.get("reference")) + " " + str(event.get("reason")))
				return
	_fail("The bounded session probe did not reach the actual menu.")


func _fixture_receipt(event: Dictionary) -> Dictionary:
	var receipt := {"ok": true, "status": "complete", "state": "ended",
		"epoch": event["epoch"], "visit_id": event["visit_id"], "released": true,
		"did_start": true, "did_attempt_open": true}
	if event.has("operation_id"):
		receipt["operation_id"] = event["operation_id"]
	for key in ["asset_key", "use_id"]:
		if event.get("media", {}).has(key):
			receipt[key] = event["media"][key]
	return receipt


func _sweep() -> void:
	var session := Session.new()
	for product: Dictionary in session.products():
		var event := session.boot(product["id"])
		var scenes := {}
		var lines := 0
		var actions := 0
		var choices := 0
		for turn in 15000:
			scenes[event.get("source", "") + ":" + event.get("scene", "")] = true
			match event.get("kind"):
				"line":
					lines += 1
					event = session.advance()
				"choice":
					var options: Array = event["options"].filter(func(row: Dictionary) -> bool: return row["enabled"])
					if options.is_empty():
						break
					choices += 1
					event = session.choose(options[0]["id"])
				"action":
					actions += 1
					var receipt := _fixture_receipt(event)
					receipt["status"] = "natural"
					receipt["owners_retired"] = true
					event = session.complete(event["token"], receipt)
				_:
					break
		print("SESSION_SWEEP product=%s lines=%d scenes=%d choices=%d actions=%d kind=%s at=%s reason=%s fixture_media=true" % [
			product["id"], lines, scenes.size(), choices, actions,
			event.get("kind"), event.get("reference"), event.get("reason", ""),
		])
	quit()


func _probe_aya() -> void:
	var routes := {"s02_06f.sob": "row-1", "s03_03b.sob": "row-1",
		"s03_03i.sob": "row-0", "s03_05c.sob": "row-1"}
	for choice in ["row-0", "row-1"]:
		var session := Session.new()
		var event := session.boot("main")
		var lines := 0
		var visited := {}
		var verdict := ""
		var waits: Array[int] = []
		for turn in 48000:
			var ref: Dictionary = event.get("reference", {})
			var key := str(ref.get("source", "")) + ":" + str(ref.get("scene", ""))
			visited[key] = true
			match event.get("kind"):
				"line":
					lines += 1
					if event.has("native_reference"):
						var reference: Dictionary = event["native_reference"]
						if reference.get("scene") == "s03_23a.tob":
							var restored := _reload_aya_wait(session, event)
							if restored.is_empty():
								return
							waits.append(reference["site"])
							session = restored["session"]
							event = restored["next"]
							continue
					event = session.advance()
				"choice":
					var available: Array = event["options"].filter(func(row: Dictionary) -> bool: return row["enabled"])
					if available.is_empty():
						verdict = "no_enabled_choice"
						break
					var recommended: String = routes.get(event["scene"], available[0]["id"])
					var id: String = choice if key == "OTR:s03c_01d.tob" else recommended
					event = session.choose(id)
				"action":
					var receipt := _fixture_receipt(event)
					receipt["status"] = "natural"
					receipt["owners_retired"] = true
					event = session.complete(event["token"], receipt)
				_:
					verdict = str(event.get("reason", "end"))
					break
		if event.get("kind") != "end" or not visited.has("OTR:s03c_01d.tob") \
				or (choice == "row-0" and waits != [2177, 4798]) \
				or (choice == "row-1" and (not waits.is_empty() or not visited.has("OTR:s03c_01d2.tob"))):
			_fail("Aya route did not reach its expected completion: " + str([choice, waits, event.get("reference"), verdict]))
			return
		print("SESSION_AYA choice=%s lines=%d scenes=%d admitted=%s passed_refusal=%s reload_waits=%s at=%s reason=%s fixture_media=true" % [
			choice, lines, visited.size(), visited.has("OTR:s03c_01d.tob"),
			visited.has("OTR:s03c_01d2.tob"), waits, event.get("reference"), verdict,
		])
	quit()


func _reload_aya_wait(session: RefCounted, event: Dictionary) -> Dictionary:
	var native: Dictionary = event["native_reference"]
	var expected_anchor := "line-26" if native["site"] == 2177 else "line-66"
	var bookmark: Dictionary = bytes_to_var(var_to_bytes(session.snapshot()))
	if bookmark.get("reference") != event["reference"] or bookmark["resume"]["anchor"]["step"] != expected_anchor \
			or event["text"] != "…………。" or event["speaker"] != "" or event.has("voice"):
		_fail("OTR wait has no stable display reference or canonical anchor.")
		return {}
	var loaded := Session.new()
	loaded.load_profile(session.profile())
	var wrong := bookmark.duplicate(true)
	wrong["event"]["native_reference"]["site"] = 0
	if loaded.validate_snapshot(wrong):
		_fail("An unrelated native offset passed the OTR wait check.")
		return {}
	var restored := loaded.restore(bookmark)
	if restored.get("kind") != "line" or restored.get("native_reference") != native \
			or restored["epoch"] == event["epoch"] or restored["reference"] != event["reference"]:
		_fail("OTR wait restoration changed its source identity or retained the old epoch.")
		return {}
	var canonical: Dictionary = session.advance()
	var resumed := loaded.advance()
	if canonical.get("step") != expected_anchor or canonical.has("synthetic_site") \
			or resumed.get("reference") != canonical["reference"] or resumed.get("text") != canonical["text"] \
			or loaded.snapshot()["state"]["otr"]["coda"].get("body_done") == true:
		_fail("Completing the OTR wait skipped or prematurely consumed the canonical line.")
		return {}
	return {"session": loaded, "next": resumed}


func _probe_misaki() -> void:
	var routes := {"s01_02e.sob": "row-1", "s01_04l.sob": "row-1", "s01_08c0.sob": "row-1"}
	var session := Session.new()
	session.entered.connect(func(_ref: Dictionary, bookmark: Dictionary) -> void:
		if _ref.get("source") != "OT" or not String(_ref.get("scene", "")).begins_with("s01_14"):
			return
		var globals: Dictionary = bookmark["state"]["ot"]["flags"]
		print("SESSION_MISAKI_GATE %s G791=%s G792=%s G798=%s G799=%s" % [
			_ref.get("scene"), globals["791"], globals["792"], globals["798"], globals["799"],
		]))
	var event := session.boot("main")
	var visited := {}
	var lines := 0
	for turn in 50000:
		var key := str(event.get("source", "")) + ":" + str(event.get("scene", ""))
		visited[key] = true
		match event.get("kind"):
			"line":
				lines += 1
				event = session.advance()
			"choice":
				var available: Array = event["options"].filter(func(row: Dictionary) -> bool: return row["enabled"])
				if available.is_empty():
					break
				event = session.choose(routes.get(event["scene"], available[0]["id"]))
			"action":
				var receipt := _fixture_receipt(event)
				receipt["status"] = "persisted" if event.get("command") == "system.persist_profile" else "natural"
				receipt["owners_retired"] = true
				event = session.complete(event["token"], receipt)
			_:
				break
	print("SESSION_MISAKI lines=%d scenes=%d donor=%s first=%s at=%s reason=%s fixture_media=true" % [
		lines, visited.size(), visited.has("OTV:S01_14J2"), visited.has("OTV:M01_01"),
		event.get("reference"), event.get("reason", event.get("kind")),
	])
	quit()


func _fail(reason: String) -> void:
	printerr(reason)
	quit(1)
