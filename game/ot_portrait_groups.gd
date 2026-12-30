extends RefCounted
## Logical group/slot model, separate from renderer. All positions in original
## 800x600 native coordinates, never HD raster dimensions. No active install.
## Sources: 3141, 3154, 3124 startup and original func_lib+95508/97928/98984.
const SCREEN:=Vector2i(800,600)
const SLOT_COUNT:=6
const Motion=preload("res://ot_motion_model.gd")
const MotionTask=preload("res://ot_motion_task.gd")
var physical:Array=[]
var logical_to_physical:Array=[0,1]
var visible_index:=0
var publication_pending:=false
var next_renderer_id:=1
var next_image_id:=1

func _init():
	for i in 2:
		var slots:Array=[]
		for j in SLOT_COUNT:
			slots.append(_empty_slot(j))
		physical.append({"slots":slots,"tasks":{},"retiring_tasks":[]})

func _empty_slot(rank:int)->Dictionary:
	return {"occupied":false,"asset_key":"","image_id":0,"renderer_id":0,
		"layout":Vector2i(400,0),"position":Vector2i.ZERO,"native_origin":Vector2i.ZERO,
		"native_size":Vector2i.ZERO,"alpha":255,"rank":rank,"effect_word":0}

func _valid(group:int,slot:int)->bool:
	return group>=0 and group<2 and slot>=0 and slot<SLOT_COUNT

func _g(group:int)->Dictionary:
	return physical[logical_to_physical[group]]

func slot_state(group:int,slot:int)->Dictionary:
	if not _valid(group,slot):return {}
	return _g(group).slots[slot].duplicate(true)

func _canvas_position(a:Dictionary)->Vector2i:
	return Vector2i(a.layout.x+a.native_origin.x-400,a.layout.y+a.native_origin.y)

func _layout_from_canvas(a:Dictionary,p:Vector2i)->Vector2i:
	return Vector2i(p.x-a.native_origin.x+400,p.y-a.native_origin.y)

## Caller chooses ordering policy only when proven at site. Same-name reuses
## existing image/render IDs; changed name creates independent renderer while
## preserving the previous slot layout. Unverified native promotion of new
## slots must be modeled with an explicit front/back request, never guessed.
func set_actor(group:int,slot:int,asset_key:String,origin:Vector2i,size:Vector2i,order_policy:String="preserve",g905:int=0,default_effect_word:int=0)->Dictionary:
	if not _valid(group,slot):return {"ok":false,"reason":"invalid_group_or_slot"}
	if g905!=0:return {"ok":true,"status":"source_restore_gate"}
	if asset_key in ["","0"]:return clear_actor(group,slot,g905)
	if size.x<=0 or size.y<=0:return {"ok":false,"reason":"invalid_native_geometry"}
	if not order_policy in ["preserve","front","back"]:return {"ok":false,"reason":"unproved_order_policy"}
	var g:=_g(group)
	var a:Dictionary=g.slots[slot]
	if a.occupied and a.asset_key==asset_key and int(a.get("effect_word",0))==0 and default_effect_word==0:
		if a.native_origin!=origin or a.native_size!=size:
			return {"ok":false,"reason":"same_source_identity_with_conflicting_geometry"}
		return {"ok":true,"status":"same_asset_retained","image_id":a.image_id,"renderer_id":a.renderer_id}
	if g.tasks.has(slot):
		return {"ok":false,"reason":"finish_previous_motion_before_replacement"}
	var old_renderer:int=a.renderer_id
	var old_image:int=a.image_id
	a.occupied=true
	a.asset_key=asset_key
	a.native_origin=origin
	a.native_size=size
	a.effect_word=default_effect_word
	a.image_id=next_image_id
	next_image_id+=1
	a.renderer_id=next_renderer_id
	next_renderer_id+=1
	a.position=_canvas_position(a)
	if order_policy!="preserve":set_layer(group,slot,order_policy,g905)
	return {"ok":true,"status":"new_or_replaced","image_id":a.image_id,"renderer_id":a.renderer_id,
		"retired_image":old_image,"retired_renderer":old_renderer}

func clear_actor(group:int,slot:int,g905:int=0)->Dictionary:
	if not _valid(group,slot):return {"ok":false,"reason":"invalid_group_or_slot"}
	if g905!=0:return {"ok":true,"status":"source_restore_gate"}
	var g:=_g(group)
	var a:Dictionary=g.slots[slot]
	if g.tasks.has(slot):
		return {"ok":false,"reason":"finish_previous_motion_before_destroy"}
	g.slots[slot]=_empty_slot(a.rank)
	return {"ok":true,"status":"cleared","retired_image":a.image_id,"retired_renderer":a.renderer_id}

## Source +95508 itself: placement sentinel -1 goes through rightmost branch.
## Distinguish +115772 pose wrapper's keep semantics, which skip this call.
func place(group:int,slot:int,placement:int,offstage:int,g905:int=0)->Dictionary:
	if not _valid(group,slot) or not offstage in [0,1]:return {"ok":false,"reason":"invalid_place_args"}
	if not placement in [0,1,2,4294967295,-1]:return {"ok":false,"reason":"unreviewed_placement_word"}
	if g905!=0:return {"ok":true,"status":"source_restore_gate"}
	var a:Dictionary=_g(group).slots[slot]
	if not a.occupied:return {"ok":true,"status":"empty_actor_early_return"}
	var o:Vector2i=a.native_origin
	var s:Vector2i=a.native_size
	var x:=600
	var y:=0
	match placement:
		0:
			x=400
			if offstage==1:y=SCREEN.y-o.y
		1:
			x=200
			if offstage==1:x=400-s.x-o.x
		_:
			if offstage==1:x=400+SCREEN.x-o.x
	a.layout=Vector2i(x,y)
	a.position=_canvas_position(a)
	return {"ok":true,"status":"placed","layout":a.layout,"position":a.position}

## +97928 moves selected rank to 0, shifts ranks before it upward.
## +98984 moves it to 5, shifts following ranks downward.
## Other group and renderer IDs/ongoing motion stay untouched.
func set_layer(group:int,slot:int,direction:String,g905:int=0)->Dictionary:
	if not _valid(group,slot) or not direction in ["front","back"]:
		return {"ok":false,"reason":"invalid_layer_args"}
	if g905!=0:return {"ok":true,"status":"source_restore_gate"}
	return _set_layer_physical(logical_to_physical[group],slot,direction)

func _set_layer_physical(ix:int,slot:int,direction:String)->Dictionary:
	var a:Dictionary=physical[ix].slots[slot]
	if not a.occupied:return {"ok":true,"status":"empty_actor_early_return"}
	var old:int=a.rank
	var new:=0 if direction=="front" else 5
	if old==new:return {"ok":true,"status":"rank_retained"}
	for j in SLOT_COUNT:
		if j==slot:continue
		var other:Dictionary=physical[ix].slots[j]
		if direction=="front" and int(other.rank)<old:
			other.rank+=1
		elif direction=="back" and int(other.rank)>old:
			other.rank-=1
	a.rank=new
	return {"ok":true,"status":"reordered"}

## Submission copies current group as a distinct renderer group with shared
## immutable images. We do not claim copying an in-flight task is exact: stop
## or wait first, or retain source site pending until ownership proof exists.
func copy_front_to_back(g905:int=0)->Dictionary:
	if g905!=0:return {"ok":true,"status":"source_restore_gate"}
	if publication_pending:return {"ok":false,"reason":"settle_previous_publication"}
	var front:=_g(0);var back:=_g(1)
	if not front.tasks.is_empty() or not back.tasks.is_empty():
		return {"ok":false,"reason":"task_copy_ownership_unproved"}
	var slots:Array=[]
	for a:Dictionary in front.slots:
		var d:=a.duplicate(true)
		if d.occupied:
			d.renderer_id=next_renderer_id
			next_renderer_id+=1
		slots.append(d)
	back.slots=slots
	return {"ok":true,"status":"copied_independent_renderers"}

## Original script logical indices swap at request registration.
## DrawContext remains old until transition completion.
func start_publication(g905:int=0)->Dictionary:
	if g905!=0:return {"ok":true,"status":"source_restore_gate"}
	if publication_pending:return {"ok":false,"reason":"settle_previous_publication"}
	logical_to_physical=[logical_to_physical[1],logical_to_physical[0]]
	publication_pending=true
	return {"ok":true,"status":"logical_swap","visible_index":visible_index,"new_logical_front":logical_to_physical[0]}

func finish_publication()->Dictionary:
	if publication_pending:
		visible_index=logical_to_physical[0]
		publication_pending=false
	return {"ok":true,"status":"physical_draw_context_swapped"}

func visible_layers()->Array:
	var layers:Array=[]
	for j in SLOT_COUNT:
		var a:Dictionary=physical[visible_index].slots[j]
		if a.occupied:
			var layer:=a.duplicate(true)
			layer.slot=j
			layer.z=20-int(a.rank)
			layers.append(layer)
	layers.sort_custom(func(a:Dictionary,b:Dictionary)->bool:return int(a.rank)>int(b.rank))
	return layers

## Motion belongs to the physical renderer, not to logical group labels
## which may swap while a transition is active.
func start_motion(group:int,slot:int,plan:Dictionary,curve:PackedInt32Array=PackedInt32Array(),g905:int=0,approximate_preview:bool=false)->Dictionary:
	if not _valid(group,slot):return {"ok":false,"reason":"invalid_group_or_slot"}
	if g905!=0:return {"ok":true,"status":"source_restore_gate"}
	var g:=_g(group)
	var a:Dictionary=g.slots[slot]
	if not a.occupied:return {"ok":true,"status":"empty_actor_early_return"}
	if not plan.get("ok",false):return {"ok":false,"reason":"invalid_motion"}
	if g.tasks.has(slot):return {"ok":false,"reason":"finish_or_cancel_previous_motion"}
	var task:=MotionTask.new(plan,{"position":a.position,"alpha":a.alpha,"layer":null},
		{"origin":a.native_origin,"size":a.native_size},curve,approximate_preview)
	if not task.active:
		var r:=task.update(0)
		# func_lib +100040 consumes H217's final f/b byte at +101080/+101200.
		# The synchronous endpoint has no tick to emit that layer change.
		if r.layer != null:
			r.layer_events.append(r.layer)
		_apply_motion_receipt(logical_to_physical[group],slot,r)
		return {"ok":true,"status":"synchronous_completion","receipt":r}
	g.tasks[slot]=task
	return {"ok":true,"status":"registered"}

func tick_physical(ix:int,now_ms:int)->Array:
	# source tick adapter. A nonnumeric receipt is not rendered by this model.
	var result:Array=[]
	for retired: RefCounted in physical[ix].retiring_tasks:
		result.append({"status":"cancelled_manager_retired","receipt":retired.update(now_ms)})
	physical[ix].retiring_tasks=[]
	for slot in physical[ix].tasks.keys():
		var task:Variant=physical[ix].tasks[slot]
		var r:Dictionary=task.update(now_ms)
		result.append({"slot":slot,"receipt":r})
		_apply_motion_receipt(ix,int(slot),r)
		if r.get("ok",false) and not r.active:physical[ix].tasks.erase(slot)
	return result

func _apply_motion_receipt(ix:int,slot:int,r:Dictionary)->void:
	if not r.get("ok",false):return
	var a:Dictionary=physical[ix].slots[slot]
	if r.numeric_complete:
		a.position=r.position
		a.layout=_layout_from_canvas(a,a.position)
		a.alpha=r.alpha
	for event in r.layer_events:
		_set_layer_physical(ix,slot,"front" if event=="f" else "back")

func force_motion_end(group:int,slot:int)->Dictionary:
	if not _valid(group,slot):return {"ok":false,"reason":"invalid_group_or_slot"}
	var ix:int=logical_to_physical[group]
	if not physical[ix].tasks.has(slot):return {"ok":true,"status":"no_task"}
	var t:Variant=physical[ix].tasks[slot]
	var r:Dictionary=t.force_end()
	_apply_motion_receipt(ix,slot,r)
	# source call-slot clears immediately. Manager's retirement timing is retained
	# in receipt, engine task object is removed from this logical owner table.
	physical[ix].tasks.erase(slot)
	physical[ix].retiring_tasks.append(t)
	return r

func snapshot()->Dictionary:
	var ps:Array=[]
	for g:Dictionary in physical:
		var slots:Array=[]
		for a:Dictionary in g.slots:
			var saved:=a.duplicate(true)
			for key in ["layout","position","native_origin","native_size"]:
				var v:Vector2i=saved[key]
				saved[key]=[v.x,v.y]
			slots.append(saved)
		var tasks:Dictionary={}
		for j in g.tasks:tasks[str(j)]=g.tasks[j].snapshot()
		var retiring:Array=[]
		for t in g.retiring_tasks:retiring.append(t.snapshot())
		ps.append({"slots":slots,"tasks":tasks,"retiring_tasks":retiring})
	return {"schema":"ot-portrait-groups-model/1","physical":ps,
		"logical_to_physical":logical_to_physical.duplicate(),"visible_index":visible_index,
		"publication_pending":publication_pending,"next_renderer_id":next_renderer_id,
		"next_image_id":next_image_id}

func restore_snapshot(s:Dictionary)->bool:
	if s.get("schema")!="ot-portrait-groups-model/1" or not s.get("physical") is Array or s.physical.size()!=2:
		return false
	var map:Variant=s.get("logical_to_physical")
	if not map is Array or map.size()!=2 or not (int(map[0]) in [0,1] and int(map[1]) in [0,1]) or int(map[0])==int(map[1]):
		return false
	var vi:=int(s.get("visible_index",-1))
	if vi not in [0,1]:return false
	var new_groups:Array=[]
	for g:Dictionary in s.physical:
		if not g.get("slots") is Array or g.slots.size()!=SLOT_COUNT:
			return false
		var slots:Array=[]
		var ranks:Dictionary={}
		for a:Dictionary in g.slots:
			var restored:=a.duplicate(true)
			for key in ["layout","position","native_origin","native_size"]:
				var v:Variant=a.get(key)
				if not v is Array or v.size()!=2:return false
				restored[key]=Vector2i(int(v[0]),int(v[1]))
			restored["effect_word"]=int(restored.get("effect_word",0))
			if restored.effect_word<0 or (restored.effect_word&65535)>6 or (restored.effect_word>>16) not in [0,2,4,8]:return false
			for key in ["image_id","renderer_id","alpha","rank"]:
				restored[key]=int(restored[key])
			if restored.rank not in range(SLOT_COUNT) or ranks.has(restored.rank):return false
			ranks[restored.rank]=true
			slots.append(restored)
		var tasks:Dictionary={}
		for j in g.get("tasks",{}):
			if int(j) not in range(SLOT_COUNT):return false
			var t:=MotionTask.new({},{"position":Vector2i.ZERO,"alpha":255},{})
			if not t.restore_snapshot(g.tasks[j]):return false
			tasks[int(j)]=t
		var retiring:Array=[]
		for x in g.get("retiring_tasks",[]):
			var t:=MotionTask.new({},{"position":Vector2i.ZERO,"alpha":255},{})
			if not t.restore_snapshot(x):return false
			retiring.append(t)
		new_groups.append({"slots":slots,"tasks":tasks,"retiring_tasks":retiring})
	physical=new_groups;logical_to_physical=[int(map[0]),int(map[1])]
	visible_index=vi;publication_pending=bool(s.publication_pending)
	next_renderer_id=int(s.next_renderer_id);next_image_id=int(s.next_image_id)
	return true
