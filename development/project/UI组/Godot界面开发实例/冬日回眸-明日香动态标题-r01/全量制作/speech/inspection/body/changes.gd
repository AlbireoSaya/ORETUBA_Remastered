extends RefCounted
## Drive the original pose stage off the gallery clock. Mark actual displayed
## RGB in the very first post-draw frame of each sampled step.
const Stage := preload("res://motion/actors/stage.gd")
const DT := 1.0/60.0
const START := 0.80
const MARKS := [1,8,9]
var _host: SceneTree
var _stage: Stage
var _errors: Array = []
var _failed := 0
var _stream: FileAccess
var _data := {"groups":0,"multi":0,"expressions":0,"single":0,"cross":0,"cancel":0,
	"supersede":0,"steps":0,"rgb":0,"directed":0,"outside":0,"actors":{}}


func _check(ok: bool, label: String) -> void:
	if not ok:
		_failed += 1
		if _errors.size() < 30:
			_errors.append(label)


func _mark(step: int, elapsed: float) -> Dictionary:
	_stage.tick(elapsed, {"t": START+step*DT, "voice":true, "speech":0.77,
		"mouth":0.12+0.053*step, "blink":false})
	return _stage.snapshot()


func _fire(id: String, immediate := false) -> void:
	_stage.select(_host.rows[id], immediate)


func _rgb(count := 1) -> String:
	await _host._frames(count)
	return _host.stamp()


func _route(n: int) -> Array:
	# Each ordered pair is one edge of this closed walk.
	var edges := []
	for i in n:
		var out := []
		for j in n:
			if j != i:
				out.append(j)
		edges.append(out)
	var route := []
	var stack := [0]
	while not stack.is_empty():
		var i := int(stack.back())
		if edges[i].is_empty():
			route.push_front(stack.pop_back())
		else:
			stack.append(edges[i].pop_front())
	_check(route.size() == n*(n-1)+1 and route.front()==0 and route.back()==0, "walk")
	return route


func _compare(id: String, step: int, expected: String, label: String) -> String:
	var observed := await _rgb()
	_data.rgb += 1
	_check(observed == expected, "%s %s step %d" % [label,id,step])
	return observed


func _exercise(key: String, ids: Array, cross: bool) -> void:
	var baseline := {}
	for j in range(ids.size()-1,-1,-1):
		var id: String = ids[j]
		_fire(id, true)
		var stamps := []
		for step: int in MARKS:
			var pure := _mark(step,0.0)
			_check(pure.ready and pure.id==id and not pure.pose_pending, "pure "+id)
			stamps.append(await _rgb(2))
		baseline[id] = stamps
	_stream.store_line(JSON.stringify({"group":key,"cross":cross,"pure":baseline}))
	# An early second press that returns to the visible pose cancels the first.
	_mark(0,0.0)
	_fire(ids[1])
	_mark(3,3*DT)
	_fire(ids[0])
	var same := _mark(8,5*DT)
	_check(same.id==ids[0] and not same.pose_pending and same.expression_mix==1.0, "cancel "+key)
	var held := await _compare(ids[0],8,baseline[ids[0]][1],"cancel")
	_stream.store_line(JSON.stringify({"group":key,"cancel":ids[0],"frame8":held}))
	_data.cancel += 1
	var walk := _route(ids.size())
	for k in range(1, walk.size()):
		var a: String = ids[walk[k-1]]
		var b: String = ids[walk[k]]
		var replaced := ""
		if k==1 and ids.size()>2:
			_mark(-3,0.0)
			replaced = ids[2] if ids[2]!=b else ids[1]
			_fire(replaced)
			_mark(0,3*DT)
			_data.supersede += 1
		else:
			_mark(0,0.0)
		_fire(b)
		var start := _stage.snapshot()
		_check(start.ready and start.id==a and start.target==b and start.pose_wait==0.15, "start "+a+">"+b)
		var frames := []
		var observed := []
		for n in range(1,10):
			if n==4:
				_fire(b)
			var info := _mark(n,DT)
			var expected: String = a if n<9 else b
			_check(info.id==expected and info.target==b and info.pose_pending==(n<9)
				and absf(info.pose_wait-(9-n)*DT)<0.000001 and info.expression_mix==1.0
				and _stage._slots[0]._prior==null, "pending "+a+">"+b+" at "+str(n))
			_data.steps += 1
			observed.append(info.id)
			if n in MARKS:
				frames.append(await _compare(expected,n,baseline[expected][MARKS.find(n)],a+">"+b))
		_stream.store_line(JSON.stringify({"group":key,"cross":cross,"old":a,"new":b,
			"superseded":replaced,"ids":observed,"rgb":frames}))
		if cross:
			_data.outside += 1
		else:
			_data.directed += 1
	_stream.flush()


func _constant(key: String, ids: Array) -> void:
	var a: String = ids[0]
	_fire(a,true)
	var initial := _mark(0,0.0)
	var expected := await _rgb(2)
	_fire(a)
	var repeated := _mark(0,0.0)
	_check(initial.ready and repeated.ready and repeated.id==a and not repeated.pose_pending, "repeat "+a)
	var unchanged := await _compare(a,0,expected,"single")
	var rec := {"group":key,"repeat":a,"pure0":expected,"first0":unchanged}
	if ids.size()==1:
		_data.single += 1
	else:
		var b: String = ids[1]
		_fire(b)
		var half := _mark(7,0.115)
		_check(half.id==b and not half.pose_pending and absf(half.expression_mix-0.5)<0.000001, "same pose "+a)
		var full := _mark(14,0.115)
		_check(full.id==b and not full.pose_pending and full.expression_mix==1.0, "same pose end "+b)
		var blended := await _rgb()
		_fire(b,true)
		_mark(14,0.0)
		var target := await _rgb(2)
		_check(blended==target,"residual face after 230ms "+b)
		_data.rgb += 1
		_data.expressions += 1
		rec.merge({"face":b,"mid":half.expression_mix,"end":blended,"pure14":target})
	_stream.store_line(JSON.stringify(rec))


func run(host: SceneTree) -> Dictionary:
	_host = host
	var groups := {}
	var people := {}
	var began := Time.get_ticks_usec()
	for id: String in host.rows:
		if not id.begins_with("portrait:"):
			continue
		var row: Dictionary = host.rows[id]
		if not row.get("eligible",false):
			continue
		var key := JSON.stringify([row.actor_id,row.outfit,row.camera])
		if not groups.has(key):
			groups[key] = {}
		var choices: Dictionary = groups[key]
		if not choices.has(row.pose_id):
			choices[row.pose_id] = []
		if id=="portrait:"+str(row.pose_id):
			choices[row.pose_id].push_front(id)
		else:
			choices[row.pose_id].append(id)
		if not people.has(row.actor_id):
			people[row.actor_id] = {}
		people[row.actor_id][key] = id
	_check(groups.size()==120 and people.size()==35, "roster and camera group count")
	var half := 0 if host.cases.has("half0") else (1 if host.cases.has("half1") else -1)
	var pilot: bool = host.cases.has("firstgroups")
	var name: String = host.out+"/body-switch.jsonl"
	_stream = FileAccess.open(name,FileAccess.WRITE)
	_stage = Stage.new()
	host.root.add_child(_stage)
	var index := 0
	for key: String in groups:
		index += 1
		if half>=0 and index%2!=half:
			continue
		var poses: Dictionary = groups[key]
		if pilot and ((poses.size()>1 and _data.multi>=2) or (poses.size()==1 and poses.values()[0].size()==1 and _data.single>0)
				or (poses.size()==1 and poses.values()[0].size()>1 and _data.expressions>0)):
			continue
		var actor: String = host.rows[poses.values()[0][0]].actor_id
		_data.actors[actor] = int(_data.actors.get(actor,0))+1
		_data.groups += 1
		if poses.size()==1:
			await _constant(key,poses.values()[0])
		else:
			var ids := []
			for variants: Array in poses.values():
				ids.append(variants[0])
			await _exercise(key,ids,false)
			_data.multi += 1
	for actor: String in people:
		var other: Dictionary = people[actor]
		if other.size() < 2:
			continue
		index += 1
		if half>=0 and index%2!=half:
			continue
		if pilot and _data.cross>0:
			break
		var ids := [other.values().front(),other.values().back()]
		await _exercise(actor,ids,true)
		_data.cross += 1
	_stream.close()
	var ref := weakref(_stage) as WeakRef
	_stage.queue_free()
	await host._frames(3)
	_check(not ref.get_ref(),"released")
	_data.failures = _errors
	_data.error_count = _failed
	_data.ok = _failed==0
	_data.sha256 = FileAccess.get_sha256(name)
	_data.elapsed_ms = (Time.get_ticks_usec()-began)*0.001
	return _data
