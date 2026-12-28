extends SceneTree
## Compare every NP move_bustshot in the mounted program with local stock
## BGI 1.539 motion samples. The actor's image is a geometry-only fixture.

var stage
var result: Dictionary
var failures: Array = []
var checks := 0
var positions := 0
var cases := 0
var maximum := 0.0
var samples: Array = []

func _initialize() -> void:
	call_deferred("_run")


func _check(ok: bool, detail: String) -> void:
	checks += 1
	if not ok:
		failures.append(detail)


func _begin(row: Dictionary, options: Dictionary) -> void:
	var materials: Array[Dictionary] = []
	result = await stage._actor_call({"node":row.site}, "move_bustshot", row.operands, materials, options)


func _check_motion(row: Dictionary, refs: Array) -> void:
	var key := str(int(row.slot))
	var label := String(row.site)
	var actor := TextureRect.new()
	actor.z_index = 23
	stage._layers.add_child(actor)
	stage._actor_nodes[key] = actor
	var start := Vector2(row.start[0], row.start[1])
	var goal := Vector2(row.goal[0], row.goal[1])
	var offset := Vector2(25,-9)
	var spec := {"point":row.start, "opacity":0.75, "row":{"use_id":127, "geometry":{"native_origin":[25,-9]}}}
	var duration := int(row.ms)
	stage._actors[key] = spec
	stage._clock_ms = 0.0
	result = {}
	_begin(row,{})
	var ticks: Array = []
	if int(row.bend) != 0:
		ticks = refs[int(row.reference)].lifecycle.normal
	else:
		for ms in [0,16,int(duration / 2.0),duration]:
			ticks.append({"tick":ms})
	var peak := 0.0
	for tick: Dictionary in ticks:
		var ms := mini(int(tick.tick),duration)
		stage._clock_ms = float(ms)
		await process_frame
		await process_frame
		var p := float(ms)/duration
		var expected := start.lerp(goal,p)
		if tick.has("position16"):
			expected = Vector2(float(tick.position16[0])/65536.0, float(tick.position16[1])/65536.0 - 359.0)
		var actual := Vector2(spec.point[0],spec.point[1])
		var error := actual.distance_to(expected)
		maximum = maxf(maximum,error)
		peak = maxf(peak,actual.y-start.y)
		positions += 1
		_check(error < 0.00012,"%s t%d %s != %s"%[label,ms,actual,expected])
		_check(actor.position.distance_to(actual+offset)<0.0001 and actor.z_index==23,label+" placement/depth changed")
		var opacity := lerpf(0.75,1.0,p) if row.operands[7]==256 else 0.75
		_check(absf(actor.modulate.a-opacity)<0.0001,label+" opacity changed")
		_check(result.is_empty() == (ms<duration),label+" completion clock")
	_check(result.get("ok",false) and result.get("slot")==int(row.slot) and result.get("new_file_loads")==0,label+" completion receipt")
	_check(actor.position.distance_to(goal+offset)<0.0001,label+" endpoint")
	samples.append({"node":label,"ticks":ticks.size(),"peak_y_change":peak})
	# Preserve the effective duration override and cancellation semantics.
	spec.point = row.start
	result = {}
	_begin(row,{"source_state":{"visual_duration_ms":0}})
	_check(result.get("ok",false) and actor.position.distance_to(goal+offset)<0.0001,label+" immediate")
	spec.point = row.start
	result = {}
	_begin(row,{})
	var prior := actor.position
	stage._generation += 1
	stage._clock_ms += 300.0
	await process_frame
	await process_frame
	_check(result.get("status")=="np_actor_motion_cancelled" and prior==actor.position,label+" cancellation")
	stage._actors.erase(key)
	stage._actor_nodes.erase(key)
	actor.free()
	cases += 1


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	for i in range(3):
		if args[i] != "-" and not ProjectSettings.load_resource_pack(args[i],true):
			quit(2)
			return
	var source := "res://formal/np_r10_presentation.gd"
	stage = load(source).new()
	stage.size = Vector2(1280,720)
	root.add_child(stage)
	stage.set_process(false)
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(args[4]))
	for row: Dictionary in data.calls:
		await _check_motion(row,data.refs)
	stage.free()
	var summary := {"cases":cases,"checks":checks,"positions":positions,"max_position_error":maximum,
		"failures":failures,"samples":samples,"presentation_sha":FileAccess.get_sha256(source)}
	var out := FileAccess.open(args[3],FileAccess.WRITE)
	out.store_string(JSON.stringify(summary,"\t"))
	out.close()
	print("NP motion ",cases," cases ",checks," checks ",positions," positions, max error ",maximum,", failures ",failures.size())
	quit(0 if failures.is_empty() else 1)
