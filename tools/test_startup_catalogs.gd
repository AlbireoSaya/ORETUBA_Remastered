extends SceneTree
## Metadata only. Compare every indexed scene with the ordinary parsers.
## godot --headless --path game --script ../tools/test_startup_catalogs.gd -- --formal-data-root=/absolute/path/formal_data
const Paths := preload("res://formal/data_paths.gd")
const Program := preload("res://formal/ot_approx_program.gd")
const Cue := preload("res://formal/session_cues.gd")
const Data := preload("res://formal/presentation_prepared_data.gd")
const Fast := preload("res://fast/data.gd")
const Graph := preload("res://formal/np_r10_graph.gd")


func _initialize() -> void:
	var folder := Paths.root()
	var ok := _check_engines() and _check_program(folder) and _check_cues(folder) \
		and _check_prepared(folder) and _check_menu_entries()
	print("Verified startup catalogs ", ok)
	quit(0 if ok else 1)


func _check_engines() -> bool:
	var version := Engine.get_version_info().duplicate()
	var both := ["x86_64", "arm64"]
	var targets := {"Linux":both, "macOS":both, "Windows":["x86_64"], "Android":both, "iOS":both}
	for platform: String in targets:
		for arch: String in targets[platform]:
			if not Data.StageInputs._runtime_matches(platform, arch, version, true):
				return false
	if Data.StageInputs._runtime_matches("Android", "arm32", version, true) \
			or Data.StageInputs._runtime_matches("iOS", "arm32", version, true) \
			or Data.StageInputs._runtime_matches("Windows", "arm64", version, true) \
			or Data.StageInputs._runtime_matches("iOS", "arm64", version, false):
		return false
	version.hash = "different-build"
	return not Data.StageInputs._runtime_matches("Linux", "x86_64", version, true)


func _check_program(folder: String) -> bool:
	var cached := Program.new()
	var parsed := Program.new()
	var start := Time.get_ticks_usec()
	if not cached.configure(folder):
		printerr("Visual program could not be configured in ", folder)
		return false
	if cached._scene_catalog == null:
		printerr("Visual catalog fell back to a full parse. Check its data and test_startup_sources.py")
		return false
	var middle := Time.get_ticks_usec()
	if not parsed.configure(folder, {}, Program.FILE, false):
		return false
	print("Visual catalog vs full parse (ms) ",(middle-start)/1000.0," vs ",(Time.get_ticks_usec()-middle)/1000.0)
	if cached._scene_catalog._scenes.size() != 383 or parsed._scenes.size() != 383:
		return false
	var bad_input := {Paths.manifest_path(): "invalid"}
	if Program.SceneCatalog.inputs_match(bad_input):
		return false
	for scene: String in parsed._scenes:
		if not cached._has_scene(scene) or cached._scene(scene) != parsed._scene(scene) or cached._scene_catalog == null:
			printerr("Visual mismatch ",scene)
			return false
	print("Verified ", parsed._scenes.size(), " visual scenes")
	return true


func _check_cues(folder: String) -> bool:
	var manifest: Dictionary = Fast.document(Paths.manifest_path())
	var cached := Cue.new()
	var parsed := Cue.new()
	var start := Time.get_ticks_usec()
	if not cached.configure(folder, manifest):
		printerr("Scene cues could not be configured in ", folder)
		return false
	if cached._catalog == null:
		printerr("Cue catalog fell back to a full parse. Check its data and test_startup_sources.py")
		return false
	var middle := Time.get_ticks_usec()
	if not parsed.configure(folder, manifest, false):
		return false
	print("Cue catalog vs full parse (ms) ",(middle-start)/1000.0," vs ",(Time.get_ticks_usec()-middle)/1000.0)
	if cached._patches.size() != 419 or parsed._patches.size() != 419:
		return false
	if Cue.Catalog._inputs_match(folder, {Paths.EXECUTION_MANIFEST: "invalid"}):
		return false
	for key: String in parsed._patches:
		if cached._scene_inputs(key) != parsed._scene_inputs(key):
			printerr("Cue mismatch ",key)
			return false
	for field: String in ["whole_plan", "inherited_plan", "opening_plan"]:
		var a = cached.get(field)
		var b = parsed.get(field)
		if a.plan_sha != b.plan_sha or a.program_sha != b.program_sha or a.rows.is_empty() \
				or a.rows.size() != b.rows.size() or a.patches.size() != b.patches.size():
			printerr("Plan mismatch ",field)
			return false
		for scene: String in b.rows:
			if a.scene_pin(scene) != b.scene_pin(scene) or a.scene_patches("OT:" + scene) != b.scene_patches("OT:" + scene):
				printerr("Plan scene mismatch ",field," ",scene)
				return false
	print("Verified ",parsed._patches.size()," cue scenes and three plans")
	return true


func _stages(data: RefCounted) -> Array:
	# During configure(), the full parser reads every step to prove the
	# fallback anchors. At runtime _proved_prior needs only these steps.
	var prior := {}
	var cg = data._ot_stage_cg_span
	for scene: String in cg._scenes:
		prior[scene] = {}
		for span: Dictionary in cg._scenes[scene].values():
			var id: String = span.get("prior", {}).get("legacy_step_id", "")
			if not id.is_empty():
				prior[scene][id] = cg._entry._step(scene, id)
	return [data._otr_audio_bridge.runtime.program.rows, data._ot_stage_capabilities._scenes,
		data._ot_stage_entry._scenes, data._ot_stage_entry._docs, data._ot_stage_carry._edges,
		data._ot_stage_span._scenes, data._ot_stage_span._caps._scenes, data._otr_stage_span.rows,
		data._ot_stage_cg_span._scenes, data._ot_stage_cg_span._writes, data._ot_stage_cg_span._caps._scenes,
		prior]


func _check_prepared(folder: String) -> bool:
	var cached := Data.new()
	var parsed := Data.new()
	var start := Time.get_ticks_usec()
	if not Data.StageInputs.matches(folder):
		printerr("Stage snapshot mismatch: data/runtime=", Data.StageInputs._data_matches(folder),
			", validator scripts=", Data.StageInputs._validators_match(OS.get_name() == "Windows"))
		return false
	if not Data.OptionalInputs.matches(folder):
		printerr("Optional snapshot mismatch: data=", Data.OptionalInputs._input_digest(folder) == Data.OptionalInputs.INPUTS_SHA256,
			", validator scripts=", Data.OptionalInputs._code_matches(OS.get_name() == "Windows"))
		return false
	if not Data.StageSnapshot.restore(cached, folder) or not Data.OptionalSnapshot.restore(cached, folder):
		printerr("Cannot restore matching stage or optional snapshot")
		return false
	var middle := Time.get_ticks_usec()
	if not parsed.configure_optional(folder) or not parsed.configure_stages(folder):
		return false
	print("Owner snapshots vs full parse (ms) ",(middle-start)/1000.0," vs ",(Time.get_ticks_usec()-middle)/1000.0)
	var expected := _stages(parsed)
	if _stages(cached) != expected or cached._ot_stage_cg_span._entry._docs != expected.back() \
			or cached._inherited_tail.rows != parsed._inherited_tail.rows:
		printerr("Stage data mismatch")
		return false
	for field: String in Data.OptionalSnapshot.SHA_FIELDS:
		if cached.get(field) != parsed.get(field):
			printerr("Program identity mismatch ",field)
			return false
	for field: String in ["_opening_program", "_inherited_program", "_whole_upgrade_program"]:
		var a = cached.get(field)
		var b = parsed.get(field)
		if a._scenes.size() != b._scenes.size() or a._scenes.is_empty():
			return false
		for scene: String in b._scenes:
			if a._scene(scene) != b._scene(scene):
				printerr("Program scene mismatch ",field," ",scene)
				return false
	print("Verified stage data and runtime prior steps, three optional programs and inherited tail")
	return true


func _check_menu_entries() -> bool:
	var source := Graph.new()
	var menu := Graph.new()
	if not menu.configure(Graph.DEFAULT_ROOT, true) or not menu._uses.is_empty() or not menu._delta.is_empty():
		return false
	if not source.configure() or source._uses.is_empty() or source._delta.is_empty():
		return false
	for scene: String in source._index.scenes:
		var entry := menu.menu_entry(scene)
		if entry.is_empty() or entry != source.load_scene(scene).get("entry"):
			printerr("Menu destination changed in ", scene)
			return false
		source._scenes.clear()
		source._steps.clear()
	if not menu._scenes.is_empty() or menu._packed_input("uses.json", "invalid"):
		return false
	print("Verified ", source._index.scenes.size(), " NP menu destinations")
	return true
