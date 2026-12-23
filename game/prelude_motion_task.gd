extends RefCounted
const Motion=preload("res://prelude_motion_model.gd")
var plan:Dictionary
var geometry:Dictionary
var initial:Dictionary
var state:Dictionary
var table:PackedInt32Array
var index:=0
var started:=false
var start_ms:=0
var last_tick:Variant=null
var segment_origin:=Vector2i.ZERO
var segment_alpha:=255
var active:=true
var forced_pending_retire:=false
var last_numeric_complete:=true
var pending_reason:=""
var layer_events:Array=[]
var approximate_preview:=false
var used_approximation:=false
var sample_fidelity:="source_exact"
var approximation_reasons:Array=[]
func _init(compiled:Dictionary, start:Dictionary, geom:Dictionary, curve:PackedInt32Array=PackedInt32Array(), preview:bool=false):
	approximate_preview=preview
	plan=compiled;initial=start.duplicate(true);state=start.duplicate(true);geometry=geom.duplicate(true);table=curve
	active=compiled.get("ok",false)
	if active and compiled.get("synchronous",false):
		var final=Motion.endpoint(plan,initial,geometry,true)
		for k in ["position","alpha","layer"]:
			state[k]=final[k]
		active=false
func _receipt() -> Dictionary:
	return {"ok":plan.get("ok",false),"active":active,"record_index":index,
		"position":state.position,"alpha":state.alpha,"layer":state.get("layer",null),
		"numeric_complete":last_numeric_complete,"pending_reason":pending_reason,
		"layer_events":layer_events.duplicate(true),"fidelity":sample_fidelity,
		"used_approximation":used_approximation,"approximation_id":Motion.APPROXIMATION_ID if used_approximation else "",
		"approximation_reasons":approximation_reasons.duplicate(true)}
func update(now_ms:int) -> Dictionary:
	layer_events=[]
	if not active:
		return _receipt()
	if last_tick!=null and now_ms<int(last_tick):
		return {"ok":false,"reason":"nonmonotonic_clock"}
	last_tick=now_ms
	if forced_pending_retire:
		active=false
		return _receipt()
	while index<plan.records.size():
		var rec:Dictionary=plan.records[index]
		if not started:
			for control:Dictionary in rec.controls:
				if control.op=="layer":
					state.layer=control.value
					layer_events.append(control.value)
			if not rec.timed:
				index+=1
				continue
			segment_origin=state.position
			segment_alpha=state.alpha
			start_ms=now_ms
			started=true
		var sample:=Motion.sample_segment(rec,segment_origin,segment_alpha,now_ms-start_ms,geometry,table,approximate_preview)
		if not sample.get("ok",false):
			return sample
		state.position=sample.position
		state.alpha=sample.alpha
		last_numeric_complete=sample.numeric_complete
		pending_reason=sample.get("reason","")
		sample_fidelity=sample.get("fidelity","unresolved" if not sample.numeric_complete else "source_exact")
		for why in sample.get("approximation_reasons",[]):
			if not approximation_reasons.has(why):approximation_reasons.append(why)
		if sample_fidelity=="approximate_preview":used_approximation=true
		if sample.finished:
			index+=1
			started=false
		# Even when elapsed leaps, never process a second timed segment this frame.
		return _receipt()
	active=false
	last_numeric_complete=true
	pending_reason=""
	return _receipt()
func force_end() -> Dictionary:
	layer_events=[]
	if not active:
		return _receipt()
	var final:=Motion.endpoint(plan,initial,geometry,true)
	# No fade control means preserve current alpha; a concurrent explicit alpha
	# change is not wiped. Any last control f/b is applied immediately.
	state.position=final.position
	if plan.last_fade!=null:
		state.alpha=final.alpha
	if plan.last_layer!=null:
		state.layer=final.layer
		layer_events.append(final.layer)
	forced_pending_retire=true
	index=plan.records.size()
	started=false
	last_numeric_complete=true
	pending_reason=""
	sample_fidelity="source_exact_endpoint"
	var r:=_receipt()
	r["slot_cleared"]=true
	r["manager_retirement_pending"]=true
	return r

func shift_clock(delta_ms:int)->void:
	# For a host that pauses while saving and resumes on a new monotonic clock.
	# Caller must prove its own clock origin; this is not original save semantics.
	if last_tick!=null:last_tick=int(last_tick)+delta_ms
	if started:start_ms+=delta_ms

func _state_json(s:Dictionary)->Dictionary:
	var result:=s.duplicate(true)
	var p:Vector2i=s.position
	result.position=[p.x,p.y]
	return result

func snapshot()->Dictionary:
	var g:=geometry.duplicate(true)
	for key in ["origin","size","screen"]:
		if g.has(key):
			var p:Vector2i=g[key]
			g[key]=[p.x,p.y]
	return {"schema":"ot-motion-task-model/1","plan":plan.duplicate(true),"geometry":g,
		"initial":_state_json(initial),"state":_state_json(state),"table":Array(table),
		"index":index,"started":started,"start_ms":start_ms,"last_tick":last_tick,
		"segment_origin":[segment_origin.x,segment_origin.y],"segment_alpha":segment_alpha,
		"active":active,"forced_pending_retire":forced_pending_retire,
		"last_numeric_complete":last_numeric_complete,"pending_reason":pending_reason,
		"approximate_preview":approximate_preview,"used_approximation":used_approximation,
		"sample_fidelity":sample_fidelity,"approximation_reasons":approximation_reasons.duplicate(true)}

func restore_snapshot(s:Dictionary)->bool:
	if s.get("schema")!="ot-motion-task-model/1" or not s.get("plan",{}).get("ok",false):
		return false
	if not s.get("geometry") is Dictionary or not s.get("state") is Dictionary or not s.get("initial") is Dictionary:
		return false
	var restored_plan:Dictionary=s.plan.duplicate(true)
	# Godot JSON number storage may be float; restore exactly bounded integers
	# for timer math and source movement terms.
	for rec:Dictionary in restored_plan.records:
		if rec.timed:
			rec.duration_ms=int(rec.duration_ms)
			if rec.easing!=null:rec.easing=int(rec.easing)
			for terms in [rec.moves,rec.swings]:
				for t:Dictionary in terms:t.magnitude=int(t.magnitude)
	var iidx:=int(s.get("index",-1))
	if iidx<0 or iidx>restored_plan.records.size():
		return false
	var restored_geo:Dictionary=s.geometry.duplicate(true)
	for key in ["origin","size","screen"]:
		if restored_geo.has(key):
			var v:Variant=restored_geo[key]
			if not v is Array or v.size()!=2:return false
			restored_geo[key]=Vector2i(int(v[0]),int(v[1]))
	var restored_initial:Dictionary=s.initial.duplicate(true)
	var restored_state:Dictionary=s.state.duplicate(true)
	for v in [restored_initial,restored_state]:
		if not v.get("position") is Array or v.position.size()!=2:return false
		v.position=Vector2i(int(v.position[0]),int(v.position[1]))
		v.alpha=int(v.alpha)
	var so:Variant=s.get("segment_origin")
	if not so is Array or so.size()!=2:return false
	plan=restored_plan;geometry=restored_geo;initial=restored_initial;state=restored_state
	table=PackedInt32Array(s.get("table",[]))
	index=iidx;started=bool(s.started);start_ms=int(s.start_ms)
	last_tick=null if s.last_tick==null else int(s.last_tick)
	segment_origin=Vector2i(int(so[0]),int(so[1]));segment_alpha=int(s.segment_alpha)
	active=bool(s.active);forced_pending_retire=bool(s.forced_pending_retire)
	last_numeric_complete=bool(s.last_numeric_complete);pending_reason=str(s.pending_reason)
	approximate_preview=bool(s.get("approximate_preview",false))
	used_approximation=bool(s.get("used_approximation",false))
	sample_fidelity=str(s.get("sample_fidelity","source_exact"))
	approximation_reasons=s.get("approximation_reasons",[]).duplicate(true)
	if used_approximation and not approximate_preview:return false
	layer_events=[]
	return true
