extends RefCounted
## Explicit companion, not a new script command. Host must forward lifecycle
## only from source-pinned actions, and own the actual transition compositor.
const Groups=preload("res://ot_portrait_groups.gd")
const Motion=preload("res://ot_motion_model.gd")
const CANVAS:=Vector2(800,600)
var model=Groups.new()
var _stage:Control
var _canvas:Control
var _catalog:Variant
var _assets:Dictionary={}
var _textures:Dictionary={}
var _nodes:Dictionary={}
var _clock:Variant=null
var paused:=false
var approximate_preview:=false

func _fail(reason:String)->Dictionary:
	return {"ok":false,"reason":reason}

func attach(stage:Control,catalog)->Dictionary:
	if is_instance_valid(_canvas):return _fail("already_attached")
	if not is_instance_valid(stage) or not is_instance_valid(stage.get("_layers")):
		return _fail("stage_not_ready")
	if not stage.get("_sprite_data").is_empty() or stage.get("_layers").get_child_count()!=0:
		return _fail("legacy_layer_ownership_conflict")
	_stage=stage
	_catalog=catalog
	_canvas=Control.new()
	_canvas.clip_contents=true
	_canvas.mouse_filter=Control.MOUSE_FILTER_IGNORE
	_stage.get("_layers").add_child(_canvas)
	_stage.resized.connect(_layout)
	_layout()
	return {"ok":true}

func _owns_layers()->bool:
	return is_instance_valid(_canvas) and is_instance_valid(_stage) and _canvas.get_parent()==_stage.get("_layers") and _stage.get("_sprite_data").is_empty() and _stage.get("_layers").get_child_count()==1

func detach()->void:
	if is_instance_valid(_canvas):
		if is_instance_valid(_stage) and _stage.resized.is_connected(_layout):_stage.resized.disconnect(_layout)
		if _canvas.get_parent()!=null:_canvas.get_parent().remove_child(_canvas)
		_canvas.queue_free()
	_canvas=null
	_stage=null
	_nodes={}
	_assets={}
	_textures={}
	model=Groups.new()
	_clock=null
	paused=false

func _layout()->void:
	if not is_instance_valid(_canvas):return
	var factor:=minf(_stage.size.x/CANVAS.x,_stage.size.y/CANVAS.y)
	_canvas.size=CANVAS
	_canvas.position=(_stage.size-CANVAS*factor)*0.5
	_canvas.scale=Vector2.ONE*factor

func _vec(v:Variant)->Vector2i:
	if not v is Array or v.size()!=2:return Vector2i.ZERO
	return Vector2i(int(v[0]),int(v[1]))

func _decode(asset:Dictionary)->Dictionary:
	var geo:Variant=asset.get("geometry")
	if not geo is Dictionary:return _fail("missing_native_geometry")
	for key in ["native_origin","native_size","raster_size"]:
		if not geo.get(key) is Array or geo[key].size()!=2:return _fail("missing_geometry:"+key)
	var size:=_vec(geo.native_size)
	var raster:=_vec(geo.raster_size)
	if size.x<=0 or size.y<=0 or raster.x<=0 or raster.y<=0:return _fail("invalid_geometry")
	var t:Texture2D=_catalog.texture(asset)
	if t==null or Vector2i(t.get_size())!=raster:return _fail("asset_decode_or_raster_geometry_mismatch")
	return {"ok":true,"texture":t,"origin":_vec(geo.native_origin),"size":size}

func actor(group:int,slot:int,key:String,asset:Dictionary,order:String,g905:int=0)->Dictionary:
	if not _owns_layers():return _fail("layer_ownership_lost")
	if g905!=0:return model.set_actor(group,slot,key,Vector2i.ZERO,Vector2i.ZERO,order,g905)
	if key in ["","0"]:return _sync(model.clear_actor(group,slot,g905))
	if _assets.has(key) and _assets[key]!=asset:return _fail("source_identity_conflicting_binding")
	var d:=_decode(asset)
	if not d.ok:return d
	var r:Dictionary=model.set_actor(group,slot,key,d.origin,d.size,order,g905)
	if r.ok:
		_assets[key]=asset.duplicate(true)
		_textures[key]=d.texture
	return _sync(r)

func place(group:int,slot:int,placement:int,offstage:int,g905:int=0)->Dictionary:
	if not _owns_layers():return _fail("layer_ownership_lost")
	return _sync(model.place(group,slot,placement,offstage,g905))

func layer(group:int,slot:int,direction:String,g905:int=0)->Dictionary:
	if not _owns_layers():return _fail("layer_ownership_lost")
	return _sync(model.set_layer(group,slot,direction,g905))

func copy_front_to_back(g905:int=0)->Dictionary:
	if not _owns_layers():return _fail("layer_ownership_lost")
	return _sync(model.copy_front_to_back(g905))

func clear_group(group:int,g905:int=0)->Dictionary:
	if not _owns_layers():return _fail("layer_ownership_lost")
	if group not in [0,1]:return _fail("invalid_group")
	if g905!=0:return {"ok":true,"status":"source_restore_gate"}
	var g:Dictionary=model.physical[model.logical_to_physical[group]]
	if not g.tasks.is_empty():return _fail("finish_previous_motion_before_group_clear")
	for slot in range(6):
		model.clear_actor(group,slot)
	return _sync({"ok":true,"status":"group_cleared"})

func begin_publication(g905:int=0)->Dictionary:
	if not _owns_layers():return _fail("layer_ownership_lost")
	return _sync(model.start_publication(g905))

func finish_publication()->Dictionary:
	if not _owns_layers():return _fail("layer_ownership_lost")
	return _sync(model.finish_publication())

func set_approximate_preview(enabled:bool)->Dictionary:
	# Explicit opt-in. Never toggle fidelity while a task is active.
	for g:Dictionary in model.physical:
		if not g.tasks.is_empty():return _fail("motion_preview_mode_change_during_active_task")
	approximate_preview=enabled
	return {"ok":true,"fidelity":"approximate_preview" if enabled else "source_exact_only"}

func motion_proof(plan:Dictionary,state:Dictionary)->Dictionary:
	if not plan.get("ok",false):return _fail("invalid_motion_plan")
	if plan.synchronous:return {"ok":true,"status":"verified_synchronous_endpoint","fidelity":"source_exact_endpoint"}
	var from:Vector2i=state.position
	var reasons:Array=[]
	var geometry:Dictionary={"origin":state.native_origin,"size":state.native_size}
	for rec:Dictionary in plan.records:
		if not rec.timed:continue
		var target:=Motion.target_position(from,rec.moves,geometry)
		if rec.duration_ms>2:
			if not rec.swings.is_empty():
				if not approximate_preview:return _fail("native_swing_kernel_unavailable")
				if not reasons.has("native_swing_turning_kernel_approximated"):reasons.append("native_swing_turning_kernel_approximated")
			if rec.easing==null and target!=from:
				if not approximate_preview:return _fail("native_default_easing_table_unavailable")
				if not reasons.has("native_default_position_table_approximated"):reasons.append("native_default_position_table_approximated")
		from=target
	return {"ok":true,"status":"verified_live_samples" if reasons.is_empty() else "approximate_live_samples",
		"fidelity":"source_exact" if reasons.is_empty() else "approximate_preview","approximation_reasons":reasons}

func motion(group:int,slot:int,source_text:String,default_ms:int,g905:int=0)->Dictionary:
	if not _owns_layers():return _fail("layer_ownership_lost")
	if g905!=0:return model.start_motion(group,slot,{},PackedInt32Array(),g905)
	var state:Dictionary=model.slot_state(group,slot)
	if state.is_empty():return _fail("invalid_group_or_slot")
	if not state.occupied:return {"ok":true,"status":"empty_actor_early_return"}
	var plan:=Motion.compile_motion(source_text,default_ms)
	var proof:=motion_proof(plan,state)
	if not proof.ok:return proof
	var r:Dictionary=model.start_motion(group,slot,plan,PackedInt32Array(),g905,approximate_preview)
	if r.ok:r["motion_fidelity"]=proof
	if r.ok and plan.synchronous and plan.last_layer!=null:
		model.set_layer(group,slot,"front" if plan.last_layer=="f" else "back")
	return _sync(r)

func force_motion_end(group:int,slot:int)->Dictionary:
	if not _owns_layers():return _fail("layer_ownership_lost")
	return _sync(model.force_motion_end(group,slot))

func task_active(group:int,slot:int)->bool:
	if group not in [0,1] or slot not in range(6):return false
	return model.physical[model.logical_to_physical[group]].tasks.has(slot)

func tick(now_ms:int)->Dictionary:
	# now_ms is host's monotonic *unpaused* local time. Freeze while paused.
	if not _owns_layers():return _fail("layer_ownership_lost")
	if paused:return {"ok":true,"status":"paused"}
	if _clock!=null and now_ms<int(_clock):return _fail("nonmonotonic_clock")
	# Defensive rollback if runtime ever encounters unproved numeric frame.
	var before:Dictionary=model.snapshot()
	var receipts:Array=[]
	for ix in range(2):
		for r:Dictionary in model.tick_physical(ix,now_ms):
			if not r.receipt.get("ok",false) or not r.receipt.get("numeric_complete",false):
				model.restore_snapshot(before)
				return _fail("numeric_frame_unproved")
			r["physical"]=ix
			receipts.append(r)
	_clock=now_ms
	return _sync({"ok":true,"receipts":receipts})

func _sync(r:Dictionary)->Dictionary:
	if not r.get("ok",false):return r
	var live:Dictionary={}
	var ordered:Array=[]
	# Both physical groups have independent native renderer nodes. Only current
	# DrawContext is visible. The transition adapter may sample either group;
	# this module intentionally does not encode a cross compositor.
	for ix in range(2):
		var slots:Array=model.physical[ix].slots
		for a:Dictionary in slots:
			if not a.occupied:continue
			var id:int=a.renderer_id
			live[id]=true
			var node:TextureRect=_nodes.get(id)
			if node==null:
				node=TextureRect.new()
				node.expand_mode=TextureRect.EXPAND_IGNORE_SIZE
				node.stretch_mode=TextureRect.STRETCH_SCALE
				node.mouse_filter=Control.MOUSE_FILTER_IGNORE
				_canvas.add_child(node)
				_nodes[id]=node
			node.texture=_textures[a.asset_key]
			node.position=Vector2(a.position)
			node.size=Vector2(a.native_size)
			node.modulate.a=float(a.alpha)/255.0
			node.z_index=0
			ordered.append({"id":id,"rank":a.rank,"physical":ix})
			node.visible=ix==model.visible_index
	for id in _nodes.keys():
		if not live.has(id):
			var n:TextureRect=_nodes[id]
			_canvas.remove_child(n)
			n.queue_free()
			_nodes.erase(id)
	# Use sibling ordering, not global positive z_index (which could paint over
	# Stage's later eye/fade nodes or external story controls).
	ordered.sort_custom(func(a:Dictionary,b:Dictionary)->bool:
		return int(a.rank)>int(b.rank) if a.physical==b.physical else int(a.physical)<int(b.physical))
	for i in ordered.size():
		_canvas.move_child(_nodes[ordered[i].id],i)
	# Keep bindings for model snapshots only when used by occupied slots.
	for key in _assets.keys():
		var used:=false
		for g:Dictionary in model.physical:
			for a:Dictionary in g.slots:
				if a.occupied and a.asset_key==key:used=true
		if not used:
			_assets.erase(key)
			_textures.erase(key)
	return r

func reset()->Dictionary:
	# Host's session clear hook, not an original group-clear operation.
	if not _owns_layers():return _fail("layer_ownership_lost")
	model=Groups.new()
	_clock=null
	paused=false
	return _sync({"ok":true})

func set_paused(value:bool)->void:
	paused=value

func snapshot()->Dictionary:
	return {"schema":"ot-portrait-stage-adapter/1","model":model.snapshot(),"assets":_assets.duplicate(true),"clock":_clock,"paused":paused,"approximate_preview":approximate_preview}

func restore(value:Dictionary)->Dictionary:
	if not _owns_layers():return _fail("layer_ownership_lost")
	if value.get("schema")!="ot-portrait-stage-adapter/1" or not value.get("assets") is Dictionary:return _fail("invalid_snapshot")
	var saved_preview:=bool(value.get("approximate_preview",false))
	if saved_preview and not approximate_preview:return _fail("approximate_snapshot_requires_explicit_preview_opt_in")
	var candidate=Groups.new()
	if not candidate.restore_snapshot(value.get("model",{})):return _fail("invalid_model")
	var textures:Dictionary={}
	var ids:Dictionary={}
	for g:Dictionary in candidate.physical:
		for a:Dictionary in g.slots:
			if not a.occupied:continue
			if ids.has(a.renderer_id) or not value.assets.has(a.asset_key):return _fail("invalid_renderer_or_binding")
			ids[a.renderer_id]=true
			var d:=_decode(value.assets[a.asset_key])
			if not d.ok or d.origin!=a.native_origin or d.size!=a.native_size:return _fail("snapshot_geometry_mismatch")
			textures[a.asset_key]=d.texture
		for slot in g.tasks:
			var t:Variant=g.tasks[slot]
			# Reevaluate from task initial state, not its intermediate frame.
			var a:Dictionary=g.slots[int(slot)].duplicate(true)
			if not a.occupied or t.geometry.origin!=a.native_origin or t.geometry.size!=a.native_size:return _fail("snapshot_task_owner_mismatch")
			a.position=t.initial.position
			if t.approximate_preview and not approximate_preview:return _fail("approximate_snapshot_task_requires_opt_in")
			if not motion_proof(t.plan,a).ok:return _fail("snapshot_unproved_motion")
	model=candidate
	_assets=value.assets.duplicate(true)
	_textures=textures
	_clock=value.get("clock")
	paused=bool(value.get("paused",false))
	return _sync({"ok":true})
