extends SceneTree
## Exercise the display side of shake tasks. The user's setting must not
## cancel a running task, skip a wait or change an unrelated camera pan.
const Options := preload("res://system/visual_options.gd")
const Stage := preload("res://formal/presentation_stage.gd")
const OT := preload("res://formal/ot_approx_background_effects.gd")
const OTA := preload("res://formal/ota_stage_ops.gd")
const OTR := preload("res://formal/otr_aya06_runtime.gd")
const OTV := preload("res://formal/otv_full_stage_host.gd")
const Prelude := preload("res://prelude_full_flow_shell.gd")
var failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _check(value: bool, label: String) -> void:
	if not value:
		printerr("FAIL ", label)
		failures += 1


func _ot(stage: Control) -> void:
	var fx := OT.new(stage)
	var origin := Vector2(12, -25)
	stage._background.position = origin
	var command := {"op":"quake", "x":30, "y":30, "duration_ms":500}
	var location := {"source":"OT", "scene":"s01_02a.sob", "visit_id":"test", "source_guard_verified":true}
	_check((await fx.apply(command, null, location)).get("ok", false), "OT request")
	fx._sample_cameras(30)
	_check(stage._background.position != origin and stage._layers.position != Vector2.ZERO, "OT active")
	Options.shake = false
	fx._sample_cameras(30)
	_check(not fx.camera.is_empty() and stage._background.position.is_equal_approx(origin)
		and stage._layers.position.is_zero_approx(), "OT muted")
	Options.shake = true
	fx._sample_cameras(30)
	_check(stage._layers.position != Vector2.ZERO, "OT resume")
	fx._sample_cameras(410)
	_check(fx.camera.is_empty() and stage._background.position.is_equal_approx(origin)
		and stage._layers.position.is_zero_approx(), "OT endpoint")


func _ota() -> void:
	var pages := [{}, {}]
	var job := OTA.object_quake(108, [50,50,2,1000,null,null,1,1,1], 42)
	OTA.set_object_quake(pages, 0, job)
	OTA.tick_object_quakes(pages, 0)
	OTA.tick_object_quakes(pages, 200)
	_check(OTA.object_offset(pages[1]) != Vector2.ZERO, "OTA active")
	Options.shake = false
	var moved := OTA.tick_object_quakes(pages, 0)
	_check(moved.has(1) and pages[1].has("object_quake") and OTA.object_offset(pages[1]) == Vector2.ZERO, "OTA muted")
	Options.shake = true
	OTA.tick_object_quakes(pages, 20)
	_check(OTA.object_offset(pages[1]) != Vector2.ZERO, "OTA resume")
	OTA.tick_object_quakes(pages, 780)
	_check(not pages[1].has("object_quake") and OTA.object_offset(pages[1]) == Vector2.ZERO, "OTA endpoint")


func _otr(stage: Control) -> void:
	var fx := OTR.new()
	var host := {"_stage":stage, "_generation":1}
	fx._owner = {"generation":1}
	fx._overlay = TextureRect.new()
	var mat := ShaderMaterial.new()
	mat.shader = OTR.QuakeShader
	fx._overlay.material = mat
	fx._active = {"effect":{"type":-4,"a":20,"b":10}, "start":0, "ms":500}
	fx.tick(0.02, host)
	_check(mat.get_shader_parameter("displacement") != Vector2.ZERO, "OTR active")
	Options.shake = false
	fx.tick(0.02, host)
	_check(mat.get_shader_parameter("displacement") == Vector2.ZERO and is_equal_approx(fx._clock, 40.0), "OTR muted")
	Options.shake = true
	fx.tick(0.02, host)
	_check(mat.get_shader_parameter("displacement") != Vector2.ZERO, "OTR resume")
	fx._overlay.free()


func _otv() -> void:
	var stage := OTV.new()
	stage.hide()
	root.add_child(stage)
	stage._quake = {"raw":{"Param":[30,30,1,1,1,1]}, "elapsed":0.0, "duration":0.5}
	stage._process(0.1)
	_check(stage._mat.get_shader_parameter("quake_offset") != Vector2.ZERO, "OTV active")
	Options.shake = false
	stage._process(0.1)
	_check(stage._mat.get_shader_parameter("quake_offset") == Vector2.ZERO and not stage._quake.is_empty(), "OTV muted")
	Options.shake = true
	stage._process(0.1)
	_check(stage._mat.get_shader_parameter("quake_offset") != Vector2.ZERO, "OTV resume")
	stage._process(0.2)
	_check(stage._mat.get_shader_parameter("quake_offset") == Vector2.ZERO and stage._quake.is_empty(), "OTV endpoint")
	stage.free()


func _prelude() -> void:
	var shell: Script = Prelude
	var pins: Dictionary = shell.get_script_constant_map().get("PRODUCT_ADAPTER_SHA", {})
	for adapter: String in ["buru01","buru234","p01","p020304","p04zoom","p04trans69","02","03","03fill"]:
		var script := load("res://candidate_stage_%s.gd" % adapter) as Script
		var base := script.get_base_script().resource_path
		if not OS.has_feature("template"):
			_check(FileAccess.get_sha256(base) == pins.get(base.get_file()), adapter + " digest")
		var stage: Control = script.new()
		stage.size = Vector2(800, 600)
		root.add_child(stage)
		var display: Control = stage.displays[stage.front]
		var origin := display.position
		stage.quake = {"x":20, "y":10, "start":0, "duration_ms":500}
		stage.clock_ms = 15.0
		stage._update_transition()
		_check(display.position != origin, adapter + " active")
		Options.shake = false
		stage.clock_ms = 30.0
		stage._update_transition()
		_check(display.position == origin and not stage.quake.is_empty(), adapter + " muted")
		Options.shake = true
		stage.clock_ms = 45.0
		stage._update_transition()
		_check(display.position != origin, adapter + " resume")
		stage.clock_ms = 500.0
		stage._update_transition()
		_check(display.position == origin and stage.quake.is_empty(), adapter + " endpoint")
		if adapter in ["02", "03", "03fill"]:
			stage.quake = {"x":20, "y":10, "start":500, "duration_ms":500}
			var special: Control
			match adapter:
				"02":
					stage.quake.merge({"background_only":true, "owner_page":stage.front})
					special = stage.page_nodes[stage.front].get_child(0)
				"03":
					stage.quake["active_source_horizontal_reference"] = true
					stage._prepare_horizontal_reference()
					special = stage._sideways_image
				"03fill":
					stage.quake["fill_word"] = 1
					special = stage.quake_fill_composite
			origin = special.position
			stage.clock_ms = 515.0
			stage._update_transition()
			_check(special.position != origin, adapter + " special active")
			Options.shake = false
			stage.clock_ms = 530.0
			stage._update_transition()
			_check(special.position == origin, adapter + " special muted")
			Options.shake = true
		stage.free()


func _run() -> void:
	var previous := Options.shake
	Options.shake = true
	var stage := Stage.new()
	stage.size = Vector2(800,600)
	root.add_child(stage)
	await _ot(stage)
	_ota()
	_otr(stage)
	stage.free()
	_otv()
	_prelude()
	Options.shake = previous
	print("Screen shake settings failures=", failures)
	quit(0 if failures == 0 else 1)
