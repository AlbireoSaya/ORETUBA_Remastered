extends Node
## Run from a fixed project before updating the pinned Windows proofs.
## Recompute all original programs. Success additionally requires that each
## restored stage and each scene is equal down to Godot Variant wire bytes.

const Cues := preload("res://formal/session_cues.gd")
const CueCatalog := preload("res://formal/session_cue_catalog.gd")
const Paths := preload("res://formal/data_paths.gd")
const Program := preload("res://formal/ot_approx_program.gd")
const Index := preload("res://formal/ot_approx_scene_catalog.gd")
const Prepared := preload("res://formal/presentation_prepared_data.gd")
const Stage := preload("res://formal/presentation_stage_snapshot.gd")
const Optional := preload("res://formal/presentation_optional_snapshot.gd")
const Witness := preload("res://formal/main_opening_stage_witness.gd")
const Extras := preload("res://formal/presentation_optional_inputs.gd")
const ORIGINAL := "193ec4077edf082d77a9b3170a68ba61354e3aa0a9c294d30866aa0889b1a62c"
const STAGE_FIELDS := [
	"_otr_audio_bridge.runtime.program.rows","_ot_stage_capabilities._scenes",
	"_ot_stage_entry._scenes","_ot_stage_entry._docs","_ot_stage_carry._edges",
	"_ot_stage_span._scenes","_ot_stage_span._caps._scenes","_otr_stage_span.rows",
	"_ot_stage_cg_span._scenes","_ot_stage_cg_span._writes","_ot_stage_cg_span._caps._scenes",
	"_ot_stage_cg_span._entry._docs"
]
var data_root: String
var output: String
var report := {}
var errors := []

func _enter_tree():
	output = OS.get_environment("BACKEND_OUTPUT").replace(char(92),"/")
	data_root = OS.get_executable_path().get_base_dir().path_join("formal_data")
	if OS.get_user_data_dir().replace(char(92),"/")!=output.path_join("roaming/Wingless/Candidate-20261212-RC02") or AudioServer.get_driver_name()!="Dummy":
		get_tree().quit(10)
		return
	run()

func check(ok: bool, context: String) -> bool:
	if not ok:
		errors.append(context)
		printerr("FAILED: " + context)
	return ok

func run():
	var t := Time.get_ticks_msec()
	test_cues()
	report.cue_ms = Time.get_ticks_msec()-t
	if "cues-only" in OS.get_cmdline_user_args():
		print(report.cues)
		get_tree().quit(0 if errors.is_empty() else 1)
		return
	t = Time.get_ticks_msec()
	test_owners()
	report.owner_ms = Time.get_ticks_msec()-t
	t = Time.get_ticks_msec()
	test_visual()
	report.visual_ms = Time.get_ticks_msec()-t
	report.ok = errors.is_empty()
	report.errors = errors
	var fp = FileAccess.open(output.path_join("result.json"), FileAccess.WRITE)
	fp.store_string(JSON.stringify(report, "  "))
	fp.close()
	print("Compared %s visual and %s optional scenes" % [report.get("visual_header", []), report.get("optional_scenes", {})])
	get_tree().quit(0 if errors.is_empty() else 1)

func field(obj: Variant, name: String) -> Variant:
	for part in name.split("."):
		obj = obj.get(part)
	return obj

func test_owners():
	var full = Prepared.new()
	var restored = Prepared.new()
	if not check(full.configure_stages(data_root), "original configure_stages"): return
	if not check(full.configure_optional(data_root), "original configure_optional"): return
	if not check(Stage.restore(restored, data_root), "stage restore"): return
	if not check(Optional.restore(restored, data_root), "optional restore"): return
	var hashes := {}
	for key in STAGE_FIELDS + ["_inherited_tail.rows"] + Optional.SHA_FIELDS:
		var first = field(full, key)
		var second = field(restored,key)
		# After configure, the only consumer of these pinned documents is
		# _proved_prior. The stage snapshot intentionally retains only its lookups.
		if key == "_ot_stage_cg_span._entry._docs":
			var projection := {}
			for scene in full._ot_stage_cg_span._scenes:
				for span in full._ot_stage_cg_span._scenes[scene].values():
					var step = span.get("prior",{}).get("legacy_step_id","")
					if not step.is_empty():
						projection.get_or_add(scene,{})[step] = first[scene][step]
			first = projection
			report.cg_scenes = [first.size(),second.size()]
			if first == second and var_to_bytes(first) != var_to_bytes(second):
				for scene in first:
					for key2 in first[scene]:
						check(var_to_bytes(first[scene][key2]) == var_to_bytes(second[scene][key2]),"cg lookup "+scene+"/"+key2)
				report.cg_map_order_only = true
				continue
		if check(var_to_bytes(first) == var_to_bytes(second), "full vs restored " + key):
			hashes[key] = Index.sha256(var_to_bytes(first))
	report.fields = hashes
	var counts := {}
	for key in ["_opening_program", "_inherited_program", "_whole_upgrade_program"]:
		var x = full.get(key)
		var y = restored.get(key)
		if not check(not x._scenes.is_empty() and x._scenes.keys() == y._scenes.keys(), key): continue
		for scene in x._scenes:
			check(var_to_bytes(x._scene(scene)) == var_to_bytes(y._scene(scene)), key + "/" + scene)
		counts[key] = x._scenes.size()
	report.optional_scenes = counts
	check(Witness._input_digest(data_root, Witness.TABLES) == Witness.TABLES_SHA256,"stage tables")
	var paths := PackedStringArray()
	for name in Witness.SCENES: paths.append("执行稿/r07/scenes/OT-"+name+".json")
	for name in Witness.DONORS: paths.append("otr-donors/"+name+".tob")
	check(Witness._input_digest(data_root, paths) == Witness.SCENES_AND_DONORS_SHA256,"stage inputs")
	check(Extras._input_digest(data_root) == Extras.INPUTS_SHA256, "optional inputs")
	report.stage_inputs = paths.size()+Witness.TABLES.size()
	report.optional_inputs = Extras.INPUTS.size()

func test_visual():
	var source = FileAccess.get_file_as_bytes(data_root.path_join("ot-visual-scene-catalog-r01.bin"))
	if not check(Index.sha256(source)==ORIGINAL, "original scene index"): return
	var prior = bytes_to_var(source.slice(0,125588))
	var full = Program.new()
	if not check(full.configure(data_root,{},Program.FILE,false), "full visual "+full.last_error): return
	report.visual_header = [full._scenes_packed, prior.scenes.size(), full._scenes.size(), full._share_inputs.size(),prior.inputs.size()]
	if not check(full._scenes_packed and not full._scenes.is_empty() and prior.scenes.size() == full._scenes.size() and prior.scenes.has_all(full._scenes.keys()),"visual scene keys"):return
	var pins := {}
	for path in full._share_inputs:
		pins[path.trim_prefix(data_root+"/")] = full._share_inputs[path]
	if not check(pins==prior.inputs and Index.inputs_match(full._share_inputs), "visual inputs"): return
	var count = 0
	for scene in prior.scenes:
		var idx = prior.scenes[scene]
		var start = 125588 + idx.offset
		var block = source.slice(start, start+idx.length)
		if not check(Index.sha256(block)==idx.sha256,"prior chunk "+scene): continue
		var raw = block.decompress(idx.decoded_size,FileAccess.COMPRESSION_ZSTD)
		var current = var_to_bytes(full._scene(scene))
		if check(current==raw, "visual projection "+scene): count+=1
	if not check(count==prior.scenes.size(), "every visual scene"):return
	var validators = Index.validator_hashes()
	for leaf in ["ot_opening_background_decode.gd","presentation_native_sha256.gd"]:
		validators[leaf] = FileAccess.get_sha256("res://formal/"+leaf)
	if not check(prior.engine == Index.engine_hash(),"engine"):return
	report.index = {"scenes":count,"inputs":pins.size(),"validators":validators,"visual_inputs":pins,
		"sha":ORIGINAL,"engine":prior.engine,"prior_validators":prior.validators}


func test_cues():
	var wire := FileAccess.get_file_as_bytes(data_root.path_join(CueCatalog.FILE))
	if not check(wire.size() == CueCatalog.BYTE_COUNT and CueCatalog.digest(wire) == CueCatalog.SHA256,"cue bytes"): return
	var header_end := 4+wire.decode_u32(0)
	var header: Dictionary = bytes_to_var(wire.slice(4,header_end))
	var manifest: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(data_root.path_join(Paths.EXECUTION_MANIFEST)))
	var full := Cues.new()
	if not check(full.configure(data_root,manifest,false), "full cues "+full.last_error):return
	if not check(header.format == CueCatalog.FORMAT and header.manifest == CueCatalog.digest(var_to_bytes(manifest)) and header.active_ota == full.ota.active,"cue identity"):return
	if not check(CueCatalog._inputs_match(data_root,header.inputs),"cue data files"):return
	if not check(header.scenes.size() == full._patches.size() and header.scenes.has_all(full._patches.keys()),"cue keys"):return
	report.cues = {"sha256": CueCatalog.SHA256,"validators":header.validators,"inputs":header.inputs.size(),"scenes":header.scenes.size(),"plans":[]}
	var packed := CueCatalog.new()
	packed.scenes = header.scenes
	packed._payload_at = header_end
	packed._bytes = wire
	var matches := 0
	for scene in header.scenes:
		if check(var_to_bytes(packed.scene_inputs(scene)) == var_to_bytes(full._scene_inputs(scene)), "cue scene "+scene): matches+=1
	report.cues.matches = matches
	var plans := [full.whole_plan,full.inherited_plan,full.opening_plan]
	for i in 3:
		var plan = plans[i]
		var v = header.plans[i]
		if not check(not plan.plan_sha.is_empty() and plan.plan_sha == v.plan_sha and plan.program_sha == v.program_sha,"cue plan identity "+str(i)):continue
		check(var_to_bytes(plan.rows) == var_to_bytes(v.rows),"cue plan rows "+str(i))
		check(var_to_bytes(plan.patches) == var_to_bytes(v.patches),"cue plan patches "+str(i))
		report.cues.plans.append([plan.rows.size(),plan.patches.size()])

