extends SceneTree

# Exact read-only build16 scripts are placed beside this check by verify_consumption.py.
const Store = preload("res://execution_store.gd")
const Cues = preload("res://session_cues.gd")
const Catalog = preload("res://presentation_catalog.gd")
const Restorer = preload("res://chapter_av_restore.gd")
const SOURCE := "OT"
const SCENE := "s01_01a.sob"


func _initialize() -> void:
	var values := OS.get_cmdline_user_args()
	if values.size() != 4:
		fail("expected manifest, Chinese text root, data root and receipt")
		return
	var store := Store.new()
	if not store.open_manifest(values[0], values[1]):
		fail(store.last_error)
		return
	var original := store.load_scene(SOURCE, SCENE)
	if original.is_empty():
		fail(store.last_error)
		return
	var diagnostic: Dictionary = read_object(values[2].path_join("chapter-contract.json"))
	var cue_reader := Cues.new()
	if not cue_reader.configure(values[2], read_object(values[0])):
		fail(cue_reader.last_error)
		return
	var scene := cue_reader.apply(original)
	if scene.is_empty():
		fail(cue_reader.last_error)
		return
	var catalog := Catalog.open(values[2])
	if not catalog.error.is_empty():
		fail(catalog.error)
		return
	var report := check_scene(store, scene, catalog, diagnostic)
	if report.is_empty():
		return
	var restorer := Restorer.new()
	restorer.configure(values[2])
	var repaired: Dictionary = restorer.repair({"stage": {}, "sounds": {}},
		{"source": SOURCE, "scene": SCENE, "step": "line-13"}, {"905": 0})
	var restore_bg: Dictionary = repaired.get("stage", {}).get("background", {}).get("asset", {})
	if not check(restore_bg.get("canonical_id") == diagnostic["assets"]["4966"]["canonical_id"],
			"read-only old-anchor EF05A restore data"):
		return
	report["old_first_line_visual_resolve"] = restore_bg["canonical_id"]
	report["engine"] = Engine.get_version_info()
	report["scene"] = SCENE
	report["scope"] = "Store, SessionCues, Catalog, static legacy fallback repair; no game scene, cue dispatch or AV output."
	var receipt := FileAccess.open(values[3], FileAccess.WRITE)
	if receipt == null:
		fail("cannot write receipt")
		return
	receipt.store_string(JSON.stringify(report, "\t") + "\n")
	receipt.close()
	print("Build16 read-only consume: 52 lines, 50 voice decodes, 2 BGM decodes, 1 image read")
	quit(0)


func check_scene(store: RefCounted, scene: Dictionary, catalog: RefCounted, contract: Dictionary) -> Dictionary:
	var expected: Dictionary = {}
	for original_pc: String in contract["lines"]:
		expected[contract["lines"][original_pc]["id"]] = contract["lines"][original_pc]
	var location := {"source": SOURCE, "scene": SCENE}
	var line_receipts: Array[Dictionary] = []
	var cues: Array[Dictionary] = []
	var suppressed: Array[String] = []
	var decoded_bgm: Array[String] = []
	var follow: Dictionary = {}
	var image_checked := false
	for step: Dictionary in scene["steps"]:
		location["step"] = step["id"]
		match step["kind"]:
			"line":
				if not check(expected.has(step["id"]), "unexpected line " + step["id"]):
					return {}
				var original: Dictionary = expected[step["id"]]
				var line: Dictionary = store.read_line(scene, step)
				if not check(line.has("text") and not String(line["text"]).is_empty() and
						step["origin"]["site"]["source_address"] == original["text_operand_pc"],
						"Chinese line or original operand " + step["id"]):
					return {}
				var row := {"id": step["id"], "operand_pc": original["text_operand_pc"],
					"wait_pc": original["wait_pc"], "text_sha256": String(line["text"]).sha256_text()}
				if original["voice_use_id"] != null:
					var target: Dictionary = contract["assets"][str(int(original["voice_use_id"]))]
					var media: Dictionary = catalog.find(location, line["voice"], "audio")
					if not check(media.get("canonical_id") == target["canonical_id"],
							"voice original asset ID " + step["id"]):
						return {}
					var path: String = media["files"]["main"]
					if not check(decodable(catalog, path), "voice bytes " + step["id"]):
						return {}
					row["voice_use_id"] = original["voice_use_id"]
					row["voice_canonical_id"] = media["canonical_id"]
				elif not check(not line.has("voice") and not line.has("voice_request"), "silent line " + step["id"]):
					return {}
				line_receipts.append(row)
			"action":
				if step.get(Cues.LEGACY_SKIP) == true:
					suppressed.append(step["id"])
				elif step.get(Cues.VERIFIED_CUE) == true:
					cues.append({"pc": step["origin"]["site"]["offset"], "wait": step["wait"],
						"command": step["command"], "id": step["id"]})
					if step["origin"]["site"]["offset"] == 868:
						for part: String in ["intro", "loop"]:
							var path: String = step["args"][part]
							if not check(decodable(catalog, path), "BGM " + part):
								return {}
							decoded_bgm.append(path)
				elif step["id"] == "ot:s01_01a.sob:628":
					var target: Dictionary = contract["assets"]["4966"]
					var media: Dictionary = catalog.find(location, step["media"], "image")
					if not check(media.get("canonical_id") == target["canonical_id"], "EF05A original asset ID"):
						return {}
					var path: String = catalog.physical_path(media["files"]["main"])
					var image := Image.load_from_file(path)
					if not check(image != null and image.get_size() == Vector2i(1920, 1440) and
							media["geometry"]["native_size"] == [800.0, 600.0] and
							media["geometry"]["native_origin"] == [0.0, 0.0], "EF05A geometry"):
						return {}
					image_checked = true
			"jump":
				follow = store.next_reference(scene, step["id"])
				if not check(follow == contract["ordinary_existing_target"], "next scene jump"):
					return {}
				var next: Dictionary = store.load_scene(follow["source"], follow["scene"])
				var previous_target: Dictionary = store.step_at(next, follow["step"])
				var next_first: Dictionary = store.step_at(next, "line-10")
				if not check(not previous_target.is_empty() and next_first.get("kind") == "line" and
						next_first["origin"]["site"]["source_address"] == 1008 and
						not store.read_line(next, next_first).is_empty(), "next scene original entry and line-10"):
					return {}
	if not check(line_receipts.size() == 52 and suppressed.size() == 2 and
			decoded_bgm.size() == 2 and image_checked and not follow.is_empty(), "scene accounting"):
		return {}
	var cue_positions: Array = []
	for cue: Dictionary in cues:
		cue_positions.append(int(cue["pc"]))
	if not check(cue_positions == [772, 868, 5796, 5828, 5868, 5900], "cue order"):
		return {}
	if not check([cues[2]["wait"], cues[3]["wait"], cues[4]["wait"], cues[5]["wait"]] ==
			["none", "none", "complete", "complete"], "independent white/audio barriers"):
		return {}
	return {"lines": line_receipts, "cues": cues, "suppressed_legacy": suppressed,
		"decoded_bgm": decoded_bgm, "ef05a_cpu_image": image_checked, "normal_target": follow}


func decodable(catalog: RefCounted, path: String) -> bool:
	var stream: AudioStream = catalog.audio(path)
	return stream != null and stream.get_length() > 0.0


func read_object(path: String) -> Dictionary:
	return JSON.parse_string(FileAccess.get_file_as_string(path))


func check(value: bool, reason: String) -> bool:
	if not value:
		fail(reason)
	return value


func fail(reason: String) -> void:
	printerr(reason)
	quit(1)
