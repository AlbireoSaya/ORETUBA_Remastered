extends SceneTree
## Read-only NP actor sequence against the shipped asset catalogue.
## Drive only presentation requests and their local clock, never a recording or save.

var stage
var data: Dictionary
var issues: Array = []
var checks := 0
var observed: Array = []
var result := {}
var epoch := "np-batch"
var serial := 0
var catalog_class
var legacy: Dictionary = {}
var rows := {}
var round_trips := 0

func _initialize() -> void:
	call_deferred("_run")

func _finalize() -> void:
	if catalog_class != null:
		catalog_class.FastArt.release()

func _check(ok: bool, why: String) -> void:
	checks += 1
	if not ok:
		issues.append(why)

func _slot(key: String) -> Dictionary:
	var row: Dictionary = stage._actors.get(key,{})
	if row.is_empty():
		return {}
	var node: TextureRect = stage._actor_nodes[key]
	return {"use":row.row.use_id,"key":row.row.asset_key,"p":row.point,"a":row.opacity,"z":node.z_index,
		"texture":node.texture.get_size() if node.texture != null else Vector2.ZERO,
		"rect":[node.position.x,node.position.y,node.size.x,node.size.y]}

func _record(pc: int, ms: int) -> Dictionary:
	var pending := {}
	for k in stage._pending:
		pending[k] = stage._pending[k].row.use_id
	var o := {"pc":pc,"elapsed":ms,"pending":pending,"s3":_slot("3"),"s5":_slot("5"),"done":not result.is_empty()}
	observed.append(o)
	return o

func _call(a: Dictionary, options: Dictionary = {}) -> void:
	serial += 1
	var t := {"graph_sha256":stage._media.GRAPH_SHA,"node":a.site,"request":str(serial),
		"epoch":epoch,"visit_id":"v1","frame_id":"f1"}
	var loc := {"source":"NP","scene":"np-v101-bgi1539:data01100.arc:a03_a0","step":a.site,"epoch":epoch,"visit_id":"v1"}
	var args := {"semantics":a.semantics,"source_state":options}
	result = await stage.run(stage,loc,{"np_request":t,"args":args},null)

func _drive(row: Dictionary) -> void:
	var pc := int(row.pc)
	result = {}
	var start: float = stage._clock_ms
	_call(row)
	_record(pc,0)
	var ms := 0
	while result.is_empty() and ms<900:
		ms += 10
		stage._clock_ms = start + ms
		await process_frame
		await process_frame
		if ms in [100,150,200,300,600]:
			_record(pc,ms)
	var q := _record(pc,ms)
	_check(result.get("ok",false),"%d failed %s"%[pc,str(result.get("status"))])
	var a: Array = row.semantics.source_push_order
	if row.rule in ["draw_bustshot","move_bustshot","fade_bustshot"]:
		var time := 0 if int(a[-1]) else int(a[-2])
		_check(ms==time,"%d duration %d vs %d"%[pc,ms,time])
	if pc in [7040,15184,15448,11004]:
		_check(q.pending.is_empty(),"%d unconsumed draw"%pc)
	if pc in [6836,10664,10868]:
		_check(not q.pending.is_empty(),"%d draw not queued"%pc)
	if pc==7040:
		_check(q.s5.get("use")==717272 and q.s3.get("use")==717273,"paired entrance")
	if pc==9304:
		_check(not q.s3.is_empty() and not q.s5.is_empty(),"premature fade")
	if pc==9416 or pc==9912:
		_check(q.s3.is_empty() and q.s5.is_empty() and q.pending.is_empty(),"%d stale actor"%pc)
	if pc==11004:
		_check(q.s5.get("use")==717292 and q.s3.get("use")==717293,"scene pair")
	if pc==14980:
		_check(q.s5.get("use")==717314 and q.pending.get("5")==717321,"wrong outgoing or pending")
	if pc in [15184,15316,15448]:
		_check(q.s5.get("use")==717321 and q.s3.get("use")==717322,"%d changed wrong actor"%pc)
		if pc!=15448:
			_check(q.s5.p[0]==50 and q.s3.p[0]==-300,"%d moved too early"%pc)
		else:
			_check(q.s5.p[0]==250 and q.s3.p[0]==-250,"parallel endpoints")
	for o: Dictionary in observed:
		if o.pc!=pc:
			continue
		if pc==7040 and o.elapsed==150:
			_check(not o.s5.is_empty() and absf(o.s3.a-0.5)<0.001 and absf(o.s5.a-0.5)<0.001,"opening opacity")
		if pc==9416 and o.elapsed==150:
			_check(not o.s5.is_empty() and absf(o.s3.a-0.5)<0.001 and absf(o.s5.a-0.5)<0.001,"fade opacity")
		if pc==15448 and o.elapsed==100:
			_check(absf(o.s5.p[1]-o.s3.p[1])<0.0001 and o.s3.p[1]>49.7,"parallel motion")
	if pc in [6836,9304,10664,10868,14980,15316]:
		var saved: Dictionary = stage.snapshot()
		if pc in [9304,15316]:
			_check(saved.has("queued_actor"),"%d queue not saved"%pc)
			if saved.has("queued_actor"):
				var invalid := saved.duplicate(true)
				invalid.queued_actor.use_id = -1
				_check(not stage.validate_snapshot(invalid),"wrong queue binding accepted")
				invalid = saved.duplicate(true)
				invalid.queued_actor.values.pop_back()
				_check(not stage.validate_snapshot(invalid),"bad queue operands accepted")
		_check(stage.validate_snapshot(saved) and stage.restore(saved),"%d pending restore"%pc)
		round_trips += 1
	if pc==8300:
		legacy = stage.snapshot()


func _regress(previous: String) -> void:
	if not previous.is_empty():
		var saved: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(previous))
		_check(not saved.has("queued_actor") and saved.pending.has("5"),"legacy fixture")
		_check(stage.validate_snapshot(saved) and stage.restore(saved),"legacy restore")
		_check(_slot("5").get("use")==717278,"legacy pose before")
		await _drive(rows[8660])
		_check(_slot("5").get("use")==717278,"legacy pose rewound")
	for pair: Array in [[9304,9416],[15316,15448]]:
		_check(stage.restore(legacy),"reset fixture")
		result = {}
		_call(rows[pair[0]])
		_check(result.get("ok",false) and result.get("deferred_until_actor_submit",false),"first slot waited")
		result = {}
		_call(rows[pair[1]],{"visual_duration_ms":0})
		_check(result.get("ok",false) and not stage.snapshot().has("queued_actor"),"batch skip")
		_check(stage.restore(legacy),"reset fixture")
		result = {}
		_call(rows[pair[0]])
		result = {}
		_call(rows[pair[1]])
		stage.reset()
		await process_frame
		await process_frame
		_check(not result.get("ok",true) and stage._actors.is_empty() and stage._pending.is_empty(),"reset cancellation")

func _run() -> void:
	var args := OS.get_cmdline_user_args()
	for i in range(3):
		if args[i] != "-" and not ProjectSettings.load_resource_pack(args[i],true):
			quit(2)
			return
	var source := "res://formal/np_r10_presentation.gd"
	data = JSON.parse_string(FileAccess.get_file_as_string(args[4]))
	stage = load(source).new()
	stage.size = Vector2(1280,720)
	root.add_child(stage)
	stage.set_process(false)
	stage.show()
	catalog_class = load("res://formal/presentation_catalog.gd")
	var catalog = catalog_class.open(args[5],false)
	print("catalog ",catalog.error," ",catalog.picture_library_sha256())
	stage._media.configure(catalog)
	print("index ",stage._media._rows.size())
	for rec: Dictionary in data.program:
		rows[int(rec.pc)] = rec
		await _drive(rec)
	if args[6] == "-":
		var old := FileAccess.open(args[3].get_base_dir().path_join("legacy.json"),FileAccess.WRITE)
		old.store_string(JSON.stringify(legacy))
		old.close()
	else:
		await _regress(args[6])
	stage.free()
	var summary := {"checks":checks,"failures":issues,"samples":observed,"cases":data.program.size(),"restores":round_trips,
		"presentation_sha":FileAccess.get_sha256(source)}
	var out := FileAccess.open(args[3],FileAccess.WRITE)
	out.store_string(JSON.stringify(summary,"\t"))
	out.close()
	print("Batch checks ",checks,", failures ",issues)
	quit(0 if issues.is_empty() else 1)
