extends SceneTree

const Session = preload("res://formal/session.gd")
const Store = preload("res://formal/vendor/execution_store.gd")
const DataPaths = preload("res://formal/data_paths.gd")
var failures := 0


func _initialize() -> void:
	call_deferred("_run")


func _run() -> void:
	if OS.get_cmdline_user_args().has("--side-natural-ota"):
		_natural_ota()
		quit(0 if failures == 0 else 1)
		return
	if OS.get_cmdline_user_args().has("--side-natural-misaki"):
		_natural_misaki()
		quit(0 if failures == 0 else 1)
		return
	for row in range(4):
		_np(row)
	_ota()
	_ota_final(false)
	_ota_final(true)
	_misaki()
	quit(0 if failures == 0 else 1)


func _np(ordinal: int) -> void:
	var session := Session.new()
	var event := session.boot("np-asuka")
	var choices := 0
	var lines := 0
	var scenes := {}
	for tick in range(15000):
		scenes[event.get("scene", "").get_slice(":", 2)] = true
		match event.get("kind"):
			"line":
				lines += 1
				event = session.advance()
			"action":
				event = session.complete(event["token"], _fixture(event))
			"choice":
				choices += 1
				var row := ordinal if choices < 3 else ordinal % 2
				var id := "row-" + str(row)
				var original := session.snapshot()
				if session.restore(original).get("kind") != "choice":
					_fail("NP choice bookmark restore")
					return
				event = session.choose(id)
			"end":
				if not scenes.has("a06_b" + str(ordinal + 1)) or choices != (2 if ordinal < 2 else 3) or lines < 700 or session.profile().get("np_asuka_clear") != true:
					_fail("Unexpected NP closure: " + str([ordinal, choices, lines, scenes.keys()]))
					return
				print("SIDE_NP_PATH branch=%d choices=%d lines=%d scenes=%d controlled_cue_receipts=true" % [ordinal, choices, lines, scenes.size()])
				return
			_:
				_fail("NP stop: " + str([ordinal, event.get("scene"), event.get("step"), event.get("reason")]))
				return
	_fail("NP did not stop at its bounded ending")


func _ota() -> void:
	var session := Session.new()
	var event := session.boot("after-story")
	var lines := 0
	var choices := 0
	var cold_movie := false
	var completed_first := false
	for tick in range(18000):
		match event.get("kind"):
			"line":
				lines += 1
				event = session.advance()
			"action":
				if event.get("action", {}).get("command") == "movie.start":
					cold_movie = event.get("scene") == "50_1"
				event = session.complete(event["token"], _fixture(event))
			"choice":
				var scene := String(event["scene"])
				if scene == "title" and choices > 1:
					completed_first = session.profile().get("side_ota", {}).get("0") == 1
					break
				var id := "ota:11_1a" if scene == "title" else ("row-1" if scene == "11_3b0" else "row-0")
				choices += 1
				event = session.choose(id)
			_:
				_fail("OTA stop: " + str([event.get("scene"), event.get("step"), event.get("reason")]))
				return
	if not cold_movie or not completed_first or lines < 1000:
		_fail("Unexpected OTA coverage " + str([cold_movie, completed_first, lines, choices]))
		return
	print("SIDE_OTA_PATH cold_opening=true title_return=true lines=%d choices=%d controlled_cue_receipts=true" % [lines, choices])


func _ota_final(high: bool) -> void:
	var session := Session.new()
	session.load_profile({"side_ota": {"249": 1, "10": 1}})
	var event := session.boot("after-story")
	var scored_choices := 0
	var outro := ""
	var sites := {}
	var saw_credits := false
	for tick in range(13000):
		var scene := String(event.get("scene", ""))
		sites[scene] = true
		match event.get("kind"):
			"line":
				if scene in ["24_5b", "24_5c"]:
					outro = scene
				event = session.advance()
			"action":
				if event["action"].get("args", {}).get("service") == "ota-story-credits":
					saw_credits = true
				event = session.complete(event["token"], _fixture(event))
			"choice":
				if scene == "title" and scored_choices > 0:
					if outro != ("24_5b" if high else "24_5c") or saw_credits != high or scored_choices != (13 if high else 12):
						_fail("After Story score gate: " + str([high, outro, saw_credits, scored_choices]))
						return
					print("SIDE_OTA_SCORE high=%s scenes=%d final=%s choices=%d controlled_unlock_and_cue_receipts=true" % [high, sites.size(), outro, scored_choices])
					return
				if scene == "title":
					event = session.choose("extra")
				elif scene == "extra":
					event = session.choose("ota:24_1a")
				else:
					scored_choices += 1
					event = session.choose("row-1" if scored_choices == 11 or (scored_choices == 12 and not high) else "row-0")
			_:
				_fail("After Story score stop: " + str([high, scene, event.get("reason")]))
				return
	_fail("After Story did not return after the final selection gate " + str([high, event.get("scene"), event.get("step"), scored_choices]))


func _misaki() -> void:
	var session := Session.new()
	var event := session.boot("main")
	while event.get("kind") == "action":
		var start_receipt := _fixture(event)
		start_receipt["status"] = "complete"
		start_receipt["state"] = "ended"
		event = session.complete(event["token"], start_receipt)
	var bookmark := session.snapshot()
	var store := Store.new()
	if not store.open_manifest(DataPaths.manifest_path(), DataPaths.text_root()) or bookmark.is_empty():
		_fail("Misaki gate case could not load its original start state")
		return
	var gate := store.load_scene("OT", "s01_14i.sob")
	bookmark["reference"] = {"source":"OT","scene":gate["scene"],"step":gate["entry"]}
	bookmark["event"] = {}
	bookmark["resume"] = {}
	bookmark["entry_pending"] = true
	bookmark["state"]["ot"]["flags"]["791"] = 3
	event = session.restore(bookmark)
	var lines := 0
	var scenes := {}
	var seen := {}
	for tick in range(40000):
		var scene := String(event.get("scene", ""))
		scenes[scene] = true
		match event.get("kind"):
			"line":
				lines += 1
				event = session.advance()
			"action":
				var action: Dictionary = event["action"]
				seen[action["command"]] = true
				var receipt := _fixture(event)
				if action["command"] == "flow.retire_source":
					var stale := receipt.duplicate(true)
					stale["epoch"] = "retired-epoch"
					if session.complete(event["token"], stale).get("token") != event["token"]:
						_fail("A stale OTV transfer receipt finished an active handoff")
						return
					receipt["owners_retired"] = true
				if action["command"] == "system.persist_profile":
					receipt["status"] = "persisted"
				if action["command"] != "movie.start" and action["command"] not in ["flow.retire_source", "flow.donor_tail", "system.persist_profile"]:
					receipt["status"] = "complete"
					receipt["state"] = "ended"
				event = session.complete(event["token"], receipt)
			"end":
				if scene != "M09_02" or not seen.has("flow.donor_tail") or not seen.has("movie.start") or not scenes.has("s01_14j2.sob") or not scenes.has("M01_01") or session.profile().get("otv_misaki_clear") != true:
					_fail("Unexpected Misaki terminal: " + str([scene, lines, scenes.keys()]))
					return
				print("SIDE_MISAKI_PATH lines=%d scenes=%d same_epoch_handoff=true native_film_fence=true terminal=%s controlled_gate_entry_and_cue_receipts=true" % [lines, scenes.size(), scene])
				return
			_:
				_fail("Misaki stop: " + str([event.get("scene"), event.get("step"), event.get("reason"), lines, scenes.keys()]))
				return
	_fail("Misaki did not reach the ending within the bounded input sequence")


func _natural_ota() -> void:
	var session := Session.new()
	var event := session.boot("after-story")
	var root_order := ["11_1a","12_1a","13_1a","14_1a","34_1","41_1","42_1","24_1a"]
	var selected: Array[String] = []
	var lines := 0
	var extra_choices := 0
	var stage := ""
	for tick in range(60000):
		var scene := String(event.get("scene", ""))
		match event.get("kind"):
			"line":
				lines += 1
				event = session.advance()
			"action":
				event = session.complete(event["token"], _fixture(event))
			"choice":
				if scene == "title" and selected.size() == root_order.size():
					print("SIDE_OTA_NATURAL lines=%d entries=%s read_slots=%d credits_choice_rows=%d controlled_media=true" %
						[lines, selected, session.profile().get("side_ota_read_count", 0), extra_choices])
					return
				var id := "row-0"
				if scene in ["title", "extra"]:
					stage = root_order[selected.size()]
					if scene == "title" and selected.size() >= 4:
						id = "extra"
					else:
						id = "ota:" + stage
						selected.append(stage)
				elif stage == "24_1a":
					extra_choices += 1
					if extra_choices == 11:
						id = "row-1"
				var choices: Array = event["options"]
				if choices.filter(func(row: Dictionary) -> bool: return row["enabled"] and row["id"] == id).is_empty():
					_fail("After Story original entitlement not present " + str([id, selected, session.profile().get("side_ota")]))
					return
				event = session.choose(id)
			_:
				_fail("After Story normal continuation stopped " + str([scene, event.get("step"), event.get("reason"), lines, selected]))
				return
	_fail("After Story exceeded normal ordered input sweep " + str([lines, stage, selected, extra_choices]))


func _natural_misaki() -> void:
	var session := Session.new()
	var event := session.boot("main")
	var chosen := {}
	var lines := 0
	var last_scene := ""
	var preferred := {"s01_02c.sob":"row-1","s01_02e.sob":"row-1","s01_03b.sob":"row-0","s01_04e.sob":"row-0",
		"s01_04l.sob":"row-1","s02_06f.sob":"row-1","s03_03b.sob":"row-1","s03_03i.sob":"row-0","s03_05c.sob":"row-1",
		"s01_08c0.sob":"row-1","s01_09c0.sob":"row-2"}
	for tick in range(100000):
		var scene := String(event.get("scene", ""))
		if last_scene != scene and scene.begins_with("s04_"):
			print("MISAKI_NATURAL_ROUTE ", [scene, lines])
		last_scene = scene
		match event.get("kind"):
			"line":
				lines += 1
				event = session.advance()
			"action":
				var receipt := _fixture(event)
				match event["action"]["command"]:
					"flow.retire_source":
						receipt["owners_retired"] = true
					"flow.donor_tail", "movie.start":
						pass
					"system.persist_profile":
						receipt["status"] = "persisted"
					_:
						receipt["status"] = "complete"
						receipt["state"] = "ended"
				event = session.complete(event["token"], receipt)
			"choice":
				var options: Array = event["options"].filter(func(row: Dictionary) -> bool: return row["enabled"])
				if options.is_empty():
					_fail("No enabled choice: " + str(event.get("scene")))
					return
				var id := String(options[0]["id"])
				for row: Dictionary in options:
					if row["id"] == preferred.get(scene):
						id = row["id"]
				chosen[scene] = id
				event = session.choose(id)
			"end":
				if scene == "M09_02":
					print("SIDE_MISAKI_NATURAL lines=%d choices=%s controlled_media=true" % [lines, chosen])
					return
				_fail("Alternate natural route terminated at " + str([scene, lines, chosen]))
				return
			_:
				_fail("Misaki natural route stopped " + str([scene, event.get("step"), event.get("reason"), lines, chosen]))
				return
	_fail("Misaki route exceeded bounded inputs " + str([last_scene, lines, chosen]))


func _fixture(event: Dictionary) -> Dictionary:
	var args: Dictionary = event["action"].get("args", {}).merged(event["action"].get("media", {}), true)
	var result := {"ok": true, "status": "natural", "epoch": event["epoch"], "visit_id": event["visit_id"], "released": true, "did_start": true, "did_attempt_open": true}
	if event.has("operation_id"):
		result["operation_id"] = event["operation_id"]
	for key: String in ["asset_key", "use_id"]:
		if args.has(key):
			result[key] = args[key]
	return result


func _fail(message: String) -> void:
	failures += 1
	printerr(message)

