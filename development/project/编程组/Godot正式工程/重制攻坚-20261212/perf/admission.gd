extends Node
const Catalog := preload("res://formal/session_cue_catalog.gd")
const Index := preload("res://formal/ot_approx_scene_catalog.gd")
const Stage := preload("res://formal/main_opening_stage_witness.gd")
const Optional := preload("res://formal/presentation_optional_inputs.gd")
const Opening := preload("res://formal/main_opening_player.gd")
const Domain := preload("res://formal/progress_domain.gd")
const Paths := preload("res://formal/data_paths.gd")
const Cue := preload("res://formal/session_cues.gd")

var checks := {}
var errors := []
func check(ok, label):
	checks[label] = ok
	if not ok: errors.append(label)

func _ready():
	var root := Paths.root().simplify_path()
	var manifest: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(Paths.manifest_path()))
	var cue := Cue.new()
	check(cue.configure(root,manifest) and cue._catalog != null and cue._patches.size() == 419,"actual cue")
	var raw := FileAccess.get_file_as_bytes(root.path_join(Catalog.FILE))
	var table: Dictionary = bytes_to_var(raw.slice(4,4+raw.decode_u32(0)))
	var validators: Dictionary = table.validators.duplicate()
	validators[Catalog.VALIDATORS[0]] = "wrong"
	check(not Catalog._validators_match(validators),"mutated cue validator")
	var wrong: Dictionary = table.inputs.duplicate()
	wrong[wrong.keys()[0]] = "wrong"
	check(not Catalog._inputs_match(root,wrong),"mutated cue input")
	var changed := manifest.duplicate()
	changed["extra"] = "not admitted"
	check(not Catalog.new().open(root,changed,cue.ota.active,[]),"mutated manifest")
	var visual = Index.open_catalog(root)
	check(visual != null and visual._scenes.size() == 383 and visual.inputs.size() == 385,"actual visual")
	var bytes := FileAccess.get_file_as_bytes(root.path_join(Index.FILE))
	var head: Dictionary = bytes_to_var(bytes.slice(0,Index.DIRECTORY_BYTES))
	var source: Dictionary = head.validators.duplicate()
	source[Index.VALIDATORS[1]] = "wrong"
	check(not Index.validators_match(source),"mutated visual validator")
	var input = root.path_join(head.inputs.keys()[0])
	check(not Index.inputs_match({input:"wrong"}),"mutated visual input")
	var known := Stage.matches(root)
	check(known,"actual stage")
	check(known and Optional.matches(root),"actual optional")
	check(not Stage.matches(root+"/..") and not Optional.matches(root+"/.."),"noncanonical path")
	check(not Stage.matches(root+"/other") and not Optional.matches(root+"/other"),"different root")
	var directory := Domain.PERSONAL_ROOT
	var test_profile := OS.get_environment("APPDATA").replace("\\","/")+"/Wingless/Candidate-20261212"
	if OS.get_user_data_dir().replace("\\","/") != test_profile or not FileAccess.file_exists(OS.get_environment("PERF_GUARD")):
		errors.append("unexpected test profile")
	elif not Opening.save_root_absent(directory):
		errors.append("profile already populated")
	else:
		check(DirAccess.make_dir_absolute(directory) == OK and Opening.blank_save_directory(directory),"empty directory")
		var file := FileAccess.open(directory.path_join(".hidden"),FileAccess.WRITE)
		file.store_line("changed during visit")
		file.close()
		check(not Opening.blank_save_directory(directory) and not Opening.save_root_absent(directory),"new file before handoff")
	print("STRESS ",JSON.stringify({"checks":checks,"errors":errors}))
	get_tree().quit(0 if errors.is_empty() else 1)
