extends SceneTree
## Exercise shipped branch chains against the real stage and catalog.
## No player, save files or off-stage substitutions.
var stage
var catalog
var program
var gate
var fixture: Dictionary
var bad := []
var checks := 0

func _initialize() -> void:
	call_deferred("_run")

func _check(ok: bool, key: String) -> void:
	checks += 1
	if not ok:
		bad.append(key)

func _run() -> void:
	var argv := OS.get_cmdline_user_args()
	for i: int in 3:
		if not ProjectSettings.load_resource_pack(argv[i],true):
			quit(2)
			return
	var data: String = load("res://formal/data_paths.gd").root()
	catalog = load("res://formal/presentation_catalog.gd").open(data)
	fixture = JSON.parse_string(FileAccess.get_file_as_string(argv[3]))
	gate = load("res://formal/ot_branch_entry_gate.gd").new()
	program = load("res://formal/ot_approx_program.gd").new()
	_check(program.configure(data, {}, program.FILE), "configure")
	var stage_type = load("res://formal/presentation_stage.gd")
	stage = stage_type.new()
	root.add_child(stage)
	stage.size = Vector2(1440,1080)
	for scene: String in gate.BRANCHES:
		for prior: String in gate.BRANCHES[scene][0]:
			for mode: String in ["normal","restore","missing","invisible","wrong_pose","wrong_visit","wrong_flags","unknown","broken","alien_epoch","alien_visit","wrong_receipt","wrong_scene","moved","replay","bad_chain","not_wait","stale_receipt","wrong_effect","wrong_depth","wrong_bg","busy","wrong_source","wrong_wait_pin"]:
				_run_case(scene,prior,mode)
			if prior in ["s01_08c1.sob","s01_08c2.sob"]:
				_run_case(scene,prior,"bookmark")
				_run_case(scene,prior,"wrong_file")
			if fixture[scene][-1].has("source_scope_required_flags"):
				_run_case(scene,prior,"missing_normal_scope")
	print("checks=",checks," failed=",bad.size()," ",bad)
	stage.free()
	load("res://formal/presentation_catalog.gd").FastArt.release()
	quit(0 if bad.is_empty() else 1)

func _run_case(scene: String, prior: String, mode: String) -> void:
	var test := prior + ">" + scene + "/" + mode
	stage.clear()
	var page: Dictionary = fixture.pages[prior]
	var slot: String = page.layers.keys()[0]
	var previous := {"source":"OT","scene":prior,"step":"prior","epoch":"epoch1","visit_id":"90"}
	var start := page.duplicate(true)
	if mode in ["bookmark","wrong_file","untagged"]:
		start.background.asset.erase("image_selection_request")
		start.background.asset.erase("ot_unified_picture")
	stage.restore(start,catalog,previous)
	if mode=="wrong_file":
		stage._background_data.asset.files.main="res://unknown.png"
	if stage._ot_approx_host == null:
		stage._ot_approx_host = stage.ApproxStageHost.new(stage)
	stage._ot_approx_host.catalog = catalog
	_check(stage._ot_approx_host._adopt(previous), test+" adopt")
	if mode=="restore":
		var saved: Dictionary = stage.snapshot()
		stage.clear()
		stage.restore(saved,catalog,previous)
	if mode=="wrong_visit":
		stage._ot_visual_scope.visit_id = "87"
	if mode=="missing":
		stage._destroy_sprite(slot)
	if mode=="invisible":
		stage._sprite_nodes[slot].hide()
	if mode=="wrong_pose":
		stage._sprite_data[slot].asset.image_selection_request.use_id = 0
	if mode=="moved":
		stage._sprite_data[slot].rect[0] += 1.0
	if mode=="wrong_effect":
		stage._sprite_data[slot].asset.ot_portrait_effect_word = 3
	if mode=="wrong_depth":
		stage._sprite_data[slot].z = 7
	if mode=="wrong_bg":
		stage._background_data.asset.image_selection_request.use_id = 0
	if mode=="busy":
		stage._ot_approx_host.model.publication_pending = true
	var wait_result := {}
	var last := int(fixture[scene].size()) - 1
	for i: int in last + 1:
		if mode=="broken" and i==3:
			continue
		var a: Dictionary = fixture[scene][i].duplicate(true)
		var loc := {"source":"OT","scene":scene,"step":a.id,"epoch":"epoch1","visit_id":"91"}
		if mode=="alien_epoch" and i==last-1:
			loc.epoch="epoch2"
		if mode=="alien_visit" and i==last-1:
			loc.visit_id="99"
		if mode=="wrong_scene" and i==last-1:
			loc.scene="s03_05c.sob"
		a.epoch=loc.epoch
		a.visit_id=loc.visit_id
		a.source_flags={"864":0,"905":0,"892":0}
		if a.has("source_scope_required_flags") and not (mode=="missing_normal_scope" and i==last):
			a.source_scope_receipt={"schema":"ot-normal-G892-visit/1","scene":scene,"epoch":loc.epoch,"visit_id":loc.visit_id,"G892":0}
		if mode=="wrong_source" and i==last:
			loc.source="OTR"
		if mode=="wrong_wait_pin" and i==last:
			a.origin.site.offset += 4
		if mode=="wrong_flags" and i==last:
			a.source_flags["905"]=1
		if mode=="unknown" and i==last:
			a.source_flags.erase("864")
		var approved: Dictionary = program.resolve(loc,a,catalog)
		if mode=="wrong_receipt" and i==2:
			approved.program_id="other"
		if mode=="stale_receipt" and i==last:
			approved.reason="ot_approx_context_metadata_mismatch"
		if mode=="replay" and i==last:
			a["ot_recall_visit"]={}
		if mode=="bad_chain" and i==last:
			a.approx_chain.pop_back()
		if mode=="not_wait" and i==last:
			a.wait="none"
		var result: Dictionary = gate.resolve(loc,a,approved,stage,catalog)
		if i<last:
			_check(result==approved,test+" prefix")
		else:
			wait_result=result
			_check(gate.resolve(loc,a,approved,stage,catalog)==approved,test+" duplicate")
	var expected := mode in ["normal","restore","bookmark"]
	_check((wait_result.get("status")==gate.SKIP)==expected,test+" receipt")
	_check((stage._ot_visual_scope.get("scene")==scene)==expected,test+" scope")
	if expected:
		_check(stage._sprite_data[slot].asset.asset_key==page.layers[slot].asset.asset_key,test+" front")
		var target: Dictionary = stage.snapshot()
		stage.clear()
		stage.restore(target,catalog,{"source":"OT","scene":scene,"step":"line-19","epoch":"epoch2","visit_id":"91"})
		_check(stage._ot_visual_scope.get("scene")==scene and stage._ot_approx_host.active(),test+" adopted")
		for key: String in page.layers:
			var actual: Dictionary = stage._sprite_data.get(key,{})
			_check(gate._placed(actual.get("rect"),page.layers[key].rect) and
				actual.get("asset",{}).get("asset_key")==page.layers[key].asset.asset_key, test+" round trip "+key)
