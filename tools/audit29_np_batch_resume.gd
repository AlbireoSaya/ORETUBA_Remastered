extends SceneTree
## Replay verified DrawBS combinations and serialize actual old runtime states.
## Uses isolated presentation, a private command clock and original textures.
var stage
var catalog_class
var data: Dictionary
var result := {}
var serial := 0
var checks := 0
var issues: Array = []
var samples: Array = []
var snaps := {}
var folder: String
var variant: String

func _initialize() -> void:
	call_deferred("_run")

func _finalize() -> void:
	if catalog_class != null:
		catalog_class.FastArt.release()

func _check(pass_test: bool, why: String) -> void:
	checks += 1
	if not pass_test:
		issues.append(why)

func _reset() -> void:
	stage.reset()
	stage.show()

func _call(a: Dictionary, skip: bool) -> void:
	serial += 1
	var ticket := {"graph_sha256":stage._media.GRAPH_SHA, "node":a.site, "request":str(serial),
		"epoch":"batch", "visit_id":"v1", "frame_id":"f1"}
	var loc := {"source":"NP", "scene":a.scene, "step":a.site, "epoch":"batch", "visit_id":"v1"}
	var opts := {"visual_duration_ms":0} if skip else {}
	var payload := {"np_request":ticket, "args":{"semantics":a.sem,"source_state":opts}}
	result = await stage.run(stage,loc,payload,null)

func _ids(table: Dictionary) -> Dictionary:
	var out := {}
	for key in table:
		out[key] = int(table[key].row.use_id)
	return out

func _sample(label: String) -> void:
	var pts := {}
	for key in stage._actors:
		pts[key] = stage._actors[key].point.duplicate()
	samples.append({"at":label, "actors":_ids(stage._actors), "points":pts, "pending":_ids(stage._pending),
		"shakes":stage._sprite_motion.duplicate(true), "batch":stage.snapshot().get("queued_actor",{})})

func _drive(a: Dictionary, skip := false, sample_move := false) -> int:
	result = {}
	_call(a,skip)
	var ms := 0
	while result.is_empty() and ms < 3000:
		stage._process(0.01)
		ms += 10
		await process_frame
		await process_frame
		if ms == 100 and sample_move:
			_sample("15448 +100")
			var s3: Array = stage._actors["3"].point
			var s5: Array = stage._actors["5"].point
			_check(absf(s3[1] - s5[1]) < 0.0001 and s3[1] > 49.7,"parallel bend")
	_check(result.get("ok",false), a.site + " " + str(result.get("status","timeout")))
	return ms

func _row(pc: int) -> Dictionary:
	return data.rows[str(pc)]

func _resume(snap: Dictionary, label: String) -> void:
	var original := JSON.stringify(snap)
	_check(stage.validate_snapshot(snap) and stage.restore(snap),"resume "+label)
	_check(original == JSON.stringify(snap),"mutated snapshot "+label)
	var once: Dictionary = stage.snapshot()
	var expected := JSON.stringify(once)
	_check(stage.restore(once),"second restore "+label)
	_check(expected == JSON.stringify(stage.snapshot()),"second restore changed "+label)
	_sample(label)

func _store(path: String, value: Dictionary) -> void:
	var out := FileAccess.open(path,FileAccess.WRITE)
	out.store_string(JSON.stringify(value,"\t"))
	out.close()

func _read(path: String) -> Dictionary:
	return JSON.parse_string(FileAccess.get_file_as_string(path))

func _old_states() -> void:
	_reset()
	for pc in [6836,7040,7592,7952,8300,8660,9304,9416]:
		await _drive(_row(pc))
		snaps[str(pc)] = stage.snapshot()
		_sample("old "+str(pc))
	_reset()
	for pc in [14128,14260,14552,14632]:
		await _drive(_row(pc))
	stage._process(0.1)
	for pc in [14980,15184,15316,15448,15796]:
		await _drive(_row(pc))
		snaps[str(pc)] = stage.snapshot()
		_sample("old "+str(pc))
	if variant == "base":
		_check(JSON.stringify(snaps["6836"]) == JSON.stringify(snaps["9416"]),"old 6836 vs 9416")
	else:
		_check(snaps["15448"].sprite_motion.has("3"),"missing old timer")
		stage._process(0.15)
	_store(folder.path_join("states.json"),snaps)

func _pose(id3: int, id5: int, x3: float, x5: float, label: String) -> void:
	_check(_ids(stage._actors) == {"3":id3,"5":id5} and stage._pending.is_empty(),label+" slots")
	_check(stage._actors.get("3",{}).get("point") == [x3,0.0] and stage._actors.get("5",{}).get("point") == [x5,0.0],label+" points")

func _saved_draws(old: Dictionary, last: Dictionary, reviewer: String) -> void:
	for pc in [6836,7040,7592,7952,8300,8660,9304,9416]:
		var source: Dictionary = old[str(pc)]
		if pc in [7040,8660,9416]:
			var external := _read(reviewer.path_join("old%d.json" % pc))
			_check(source == external,"independent old fixture "+str(pc))
			source = external
		_resume(source,"restore "+str(pc))
		if pc == 6836:
			_check(stage._actors.is_empty() and _ids(stage._pending) == {"5":717272},"dropped 6836")
			await _drive(_row(7040))
			_pose(717273,717272,-250,250,"after 6836")
		elif pc == 7040:
			_pose(717273,717272,-250,250,"after 7040")
		elif pc in [7592,7952,8300,8660]:
			_pose(717273 if pc==7592 else 717280 if pc==8660 else 717276,717274 if pc<8300 else 717278,-250,250,str(pc))
		if pc < 8660:
			continue
		if pc == 8660:
			await _drive(_row(9304))
		if pc <= 9304:
			await _drive(_row(9416))
			_sample("fade from "+str(pc))
			_check(stage._actors.is_empty() and stage._pending.is_empty(),"fade stale "+str(pc))
		await _drive(_row(9912))
		_sample("9912 from "+str(pc))
		_check(stage._actors.is_empty() and stage._pending.is_empty(),"scene stale "+str(pc))
	for pc in [14980,15184,15316,15448,15796]:
		_resume(old[str(pc)],"restore "+str(pc))
		if pc == 14980:
			_check(_ids(stage._pending) == {"5":717321} and stage._sprite_motion.has("3"),"dropped 14980")
			await _drive(_row(15184))
			_pose(717322,717321,-300,50,"after 14980")
		elif pc == 15184:
			_pose(717322,717321,-300,50,"old 15184")
		elif pc == 15316:
			_pose(717322,717321,-300,250,"old 15316")
		else:
			_pose(717322,717321 if pc==15448 else 717328,-250,250,"old "+str(pc))
	_resume(last["15448"],"r03 fast timer")
	_pose(717322,717321,-250,250,"r03 fast restore")
	stage._process(0.15)
	_pose(717322,717321,-250,250,"r03 fast +150")
	_sample("r03 fast +150")
	_resume(last["15796"],"r03 expired fast timer")
	_pose(717322,717328,-250,250,"r03 expired fast timer")

func _replay_moves(old: Dictionary, last: Dictionary) -> void:
	for era: String in ["base","r03"]:
		var states := old if era == "base" else last
		for pc in [14980,15184,15316,15448,15796]:
			for skip: bool in [false,true]:
				var note := "%s %d skip=%s" % [era,pc,str(skip)]
				_resume(states[str(pc)],"replay "+note)
				# Include a serialized round trip after the in-memory restore.
				var encoded := JSON.stringify(stage.snapshot())
				var again: Dictionary = JSON.parse_string(encoded)
				_check(again.has("paired_pose_version") == (pc>=15184),"pose version "+note)
				var invalid := again.duplicate(true)
				invalid["paired_pose_version"] = 1 if pc==14980 else 2
				_check(not stage.validate_snapshot(invalid),"wrong pose version "+note)
				_check(stage.restore(again),"serialized restore "+note)
				if pc == 15316:
					_pose(717322,717321,-300,250 if era=="base" else 50,"before +50 "+note)
					_check(stage._queued_actor.is_empty() == (era=="base"),"pending first move "+note)
				for next in [15184,15316,15448]:
					if next > pc:
						await _drive(_row(next),skip)
				stage._process(0.45)
				_pose(717322,717328 if pc==15796 else 717321,-250,250,"resumed "+note)
				_sample("resumed "+note)

func _fast_moves() -> void:
	for delay: int in [0,1,100,199,200,399,400,401,500]:
		for skip: bool in [false,true]:
			var note := "%d ms skip=%s" % [delay,str(skip)]
			_reset()
			for pc in [14128,14260,14552,14632]:
				await _drive(_row(pc))
			stage._process(delay/1000.0)
			_check(stage._sprite_motion.has("3") == (delay<400),"timer before "+note)
			_sample("before "+note)
			for pc in [14980,15184,15316]:
				await _drive(_row(pc))
				if pc == 14980:
					_check(stage._sprite_motion.has("3") == (delay<400),"early replacement "+note)
				else:
					_check(not stage._sprite_motion.has("3"),"stale timer "+note)
			var ms := await _drive(_row(15448),skip,true)
			_check(ms == (0 if skip else 200),"duration "+note)
			_pose(717322,717321,-250,250,"final "+note)
			_sample("after "+note)
			stage._process(0.15)
			_pose(717322,717321,-250,250,"late "+note)
			_sample("late "+note)
			stage._process(0.4)
			_pose(717322,717321,-250,250,"rest "+note)

func _other_sequences() -> void:
	for group in data.scenes:
		_reset()
		var target := {}
		for index in range(group.size()-1):
			var a: Dictionary = group[index]
			var key := str(int(a.sem.source_push_order[0]))
			target[key] = int(a.sem.asset_uses[0])
			await _drive(a)
			_resume(stage.snapshot(),"pending "+a.site)
			_check(stage._actors.is_empty() and _ids(stage._pending) == target,"scene queue "+a.site)
		await _drive(group[-1])
		_check(stage._pending.is_empty() and _ids(stage._actors) == target,"scene commit "+group[-1].site)
		_sample("scene "+group[-1].site)
	for group in data.shakes:
		_reset()
		for a in group:
			await _drive(a)
			if a.sem.rule == "shake_bustshot":
				stage._process(0.05)
				_resume(stage.snapshot(),"shake "+a.site)
				_check(stage._sprite_motion.size()==1,"missing shake "+a.site)
			elif a.sem.rule == "stop_bustshot_shake":
				_check(stage._sprite_motion.is_empty(),"sustained shake "+a.site)
		_check(stage._sprite_motion.is_empty(),"other shake "+group[-1].site)
		_sample("other "+group[-1].site)

func _run() -> void:
	var args := OS.get_cmdline_user_args()
	for i in 3:
		if not ProjectSettings.load_resource_pack(args[i],true):
			quit(2)
			return
	var source := "res://formal/np_r10_presentation.gd"
	stage = load(source).new()
	stage.size = Vector2(1280,720)
	root.add_child(stage)
	stage.set_process(false)
	catalog_class = load("res://formal/presentation_catalog.gd")
	var catalog = catalog_class.open(args[5],false)
	stage._media.configure(catalog)
	data = _read(args[4])
	folder = args[3].get_base_dir()
	variant = args[6]
	if variant in ["base","r03"]:
		await _old_states()
	else:
		await _saved_draws(_read(args[7]),_read(args[8]),args[9])
		await _replay_moves(_read(args[7]),_read(args[8]))
		await _fast_moves()
		await _other_sequences()
	stage.free()
	_store(args[3],{"presentation_sha":FileAccess.get_sha256(source),"checks":checks,"failures":issues,"samples":samples})
	print(variant," checks ",checks," failures ",issues)
	quit(0 if issues.is_empty() else 1)
