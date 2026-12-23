extends "res://prelude_stage_r03.gd"
## Explicit candidate source resources; no original fallback. All keys were
## verified by the source-aware candidate router before stage mutation.
var _candidate_resources:Dictionary={}
var _candidate_dispatching:=false
const CIT_ENTRY := 1456
const CIT_WAIT := 1608
const CIT_ENTRY_SPAN_SHA := "5d66bdf25569630dc775f0920a1eae7a1f21f9afbfbb1fc90c80acbba14dbe1f"
const CIT_WAIT_SHA := "0097c296acda87cc6b8a066802187e346ff7928bef124dfaecb313a541a1110a"
const CIT_ASSET := "Prelude:CHR.LPK/cit01a.elg"
const CIT_ORIGIN := Vector2(137, 116)
const CIT_SIZE := Vector2(560, 484)
const CIT_START := Vector2(800, 116)
const CIT_END := Vector2(337, 116)
const CIT_RECORDING_SHA := "98cc3aa5f9bbdecb596bea8206dbe3d7bd4911f227a44810a6804d728f0abb60"
var _cit_entry: Dictionary = {}

class CitEntryMotion extends "res://prelude_motion_task.gd":
 # Fixed positions from the same-version PC recording. The first observed
 # position is 200 ms before the visible turn. Its lead-in remains compatible.
 const APPROACH := [[0,800],[100,660],[133,621],[167,456],[200,387],[233,312],[267,278],[300,262]]
 const RETURN := [[0,262],[33,265],[67,273],[100,283],[133,296],[167,309],[200,321],[233,330],[267,335],[300,337]]

 func _init(compiled: Dictionary, start: Dictionary, geom: Dictionary) -> void:
  super(compiled, start, geom, PackedInt32Array(), true)

 func update(now_ms: int) -> Dictionary:
  var current_record := index
  var sample := super.update(now_ms)
  if current_record >= 2 or not sample.get("ok", false):
   return sample
  var segment: Dictionary = plan.records[current_record]
  var ms: int = segment.duration_ms
  var elapsed := ms if index != current_record else clampi(now_ms - start_ms, 0, ms)
  var target := Motion.target_position(segment_origin, segment.moves, geometry)
  var progress := _progress(APPROACH if current_record == 0 else RETURN, elapsed)
  var origin: Vector2i = geometry.origin
  var drawn := Vector2i(roundi(lerpf(segment_origin.x, target.x, progress)), origin.y)
  if current_record == 0:
   var distance := target.x - segment_origin.x
   var ratio := float(drawn.x - segment_origin.x) / float(distance) if distance != 0 else progress
   drawn.y = roundi(lerpf(segment_origin.y, origin.y, ratio) + 200.0 * minf(ratio, 1.0 - ratio))
  state.position = drawn
  sample["position"] = drawn
  return sample

 func _progress(track: Array, elapsed: int) -> float:
  var first: Array = track.front()
  var last: Array = track.back()
  for i: int in range(1, track.size()):
   var left: Array = track[i - 1]
   var right: Array = track[i]
   if elapsed <= right[0]:
    var weight := float(elapsed - int(left[0])) / float(int(right[0]) - int(left[0]))
    if i == 1 and track == APPROACH:
     weight = 0.5 - 0.5 * cos(PI * weight)
    var x := lerpf(left[1], right[1], weight)
    return (x - float(first[1])) / float(int(last[1]) - int(first[1]))
  return 1.0

func execute_candidate_plan(plan:Dictionary,ctx:Dictionary)->Dictionary:
 if _candidate_dispatching or plan.get("status")!="candidate_stage_dispatch_plan" or plan.get("ok")!=true or ctx.get("candidate_mode")!=true:
  return {"ok":false,"status":"candidate_stage_hold","reason":"candidate_plan_required"}
 var row:Variant=plan.get("row")
 var reach:Variant=plan.get("source_reach")
 if not row is Dictionary or not reach is Dictionary or not rows.has(int(row.get("pc",-1))) or rows[int(row.pc)]!=row or reach!=ctx or ctx.get("source_sha256")!=SourceSha:
  return {"ok":false,"status":"candidate_stage_hold","reason":"candidate_source_plan_mismatch"}
 _candidate_resources=plan.get("resources",{})
 _candidate_dispatching=true
 var local:Dictionary=ctx.duplicate(true)
 local["reference_mode"]=false
 local["allow_source_original"]=false
 var result: Dictionary
 match int(row.pc):
  CIT_ENTRY:
   result = await _play_cit_entry(row, local)
  CIT_WAIT:
   result = await _await_cit_entry(row, local)
  _:
   if row.get("method") == "actor_motion":
    result = await _play_source_actor_motion(row, local)
   else:
    result = await super.execute_pc(int(row.pc), local)
 _candidate_dispatching=false
 _candidate_resources={}
 return result


func _source_context(row: Dictionary, ctx: Dictionary, stage_pc: int, method: String) -> bool:
 var reach: Variant = ctx.get("source_reach")
 return (reach is Dictionary and bound and _gate(ctx) and ctx.get("source") == "Prelude" and ctx.get("scene") == "buru01.sob"
   and ctx.get("step") == "prelude:buru01.sob:call:%d" % stage_pc and int(ctx.get("pc", -1)) == stage_pc
   and row.get("method") == method and row.get("disposition") == "candidate"
   and ctx.get("raw_sha256") == row.get("raw_sha256")
   and reach.get("authority") == "actual_source_control" and reach.get("source_sha256") == SourceSha
   and reach.get("pc") == ctx.get("pc") and reach.get("raw_sha256") == ctx.get("raw_sha256")
   and str(ctx.get("epoch", "")) != "" and reach.get("epoch") == ctx.get("epoch")
   and str(ctx.get("visit_id", "")) != "" and reach.get("visit_id") == ctx.get("visit_id")
   and str(ctx.get("operation_id", "")) != "" and reach.get("operation_id") == ctx.get("operation_id"))


func _play_cit_entry(row: Dictionary, ctx: Dictionary) -> Dictionary:
 var index: int = _page(0)
 var motion_key := _motion_key(index, 0)
 var actor: Dictionary = pages[index].actors.get(0, {})
 if (not _source_context(row, ctx, CIT_ENTRY, "actor_motion")
   or row.get("raw_span_sha256") != CIT_ENTRY_SPAN_SHA
   or int(row.get("callee", -1)) != 89004 or int(row.args.group) != 0 or int(row.args.slot) != 0
   or row.args.motion != "__r<3 >3" or int(row.args.duration_ms) != 300
   or index != front or not transition.is_empty() or not quake.is_empty()):
  return _receipt(row, "prelude_stage_hold", "BURU01_1456_source_or_stage_mismatch")
 var prior: Variant = motions.get(motion_key, {}).get("task")
 var replacing := not _cit_entry.is_empty()
 if replacing:
  # H89004 asks H201 to retire an occupied slot before registering its
  # replacement. Keep the actually drawn pose for the compatible motion model.
  if (last_pc != CIT_ENTRY or not _cit_owns(ctx, index)
    or prior == null or prior != _cit_entry.task or not _cit_actor_matches(actor, _cit_entry)):
   return _receipt(row, "prelude_stage_hold", "BURU01_1456_unowned_reentry")
 elif last_pc != 1400 or prior != null:
  return _receipt(row, "prelude_stage_hold", "BURU01_1456_missing_prior_placement")
 elif not actor.is_empty() and (actor.get("asset_key") != CIT_ASSET or not actor.get("texture") is Texture2D
   or actor.get("origin") != CIT_ORIGIN or actor.get("size") != CIT_SIZE or actor.get("position") != CIT_START):
  return _receipt(row, "prelude_stage_hold", "BURU01_1456_source_actor_mismatch")
 var result := await _play_source_actor_motion(row, ctx)
 if not result.get("ok", false):
  return result
 var motion: Dictionary = motions.get(motion_key, {})
 if not motion.is_empty():
  var generic: RefCounted = motion.task
  motion["task"] = CitEntryMotion.new(generic.plan, generic.initial, generic.geometry)
  result["motion_sampling"] = "prelude_pc_recording_interpolated"
  result["source_recording_measurements_sha256"] = CIT_RECORDING_SHA
 _cit_entry = {"epoch": ctx.epoch, "visit_id": ctx.visit_id, "operation_id": ctx.operation_id,
   "page": index, "texture": actor.get("texture"), "alpha": actor.get("alpha"), "rank": actor.get("rank"),
   "task": motions.get(motion_key, {}).get("task")}
 return _remember_stage_result(row, result.merged({"operation_id": ctx.operation_id, "source_wait_pc": CIT_WAIT,
   "source_replaced_active_task": replacing, "source_replacement_h_call": 201 if replacing else 0}, true))


func _cit_owns(ctx: Dictionary, index: int) -> bool:
 return (not _cit_entry.is_empty() and _cit_entry.epoch == ctx.epoch and _cit_entry.visit_id == ctx.visit_id
   and _cit_entry.operation_id != ctx.operation_id and _cit_entry.page == index)


func _cit_actor_matches(actor: Dictionary, entry: Dictionary) -> bool:
 if entry.texture == null:
  return actor.is_empty()
 return (actor.get("asset_key") == CIT_ASSET and actor.get("texture") == entry.texture
   and actor.get("origin") == CIT_ORIGIN and actor.get("size") == CIT_SIZE
   and actor.get("alpha") == entry.alpha and actor.get("rank") == entry.rank)


func _await_cit_entry(row: Dictionary, ctx: Dictionary) -> Dictionary:
 var index := _page(0)
 if (not _source_context(row, ctx, CIT_WAIT, "actor_wait") or row.raw_sha256 != CIT_WAIT_SHA
   or int(row.get("callee", -1)) != 92200 or int(row.args.group) != 0 or int(row.args.slot) != 0
   or last_pc != CIT_ENTRY or index != front or not _cit_owns(ctx, index)):
  return _receipt(row, "prelude_stage_hold", "BURU01_1608_matching_actor_task_required")
 var ticket := _cit_entry.duplicate()
 var active: Variant = motions.get(_motion_key(index, 0), {}).get("task")
 if ((active != null and active != ticket.task)
   or not _cit_actor_matches(pages[index].actors.get(0, {}), ticket)):
  return _receipt(row, "prelude_stage_hold", "BURU01_1608_actor_or_task_changed")
 await _await_motion(index, 0)
 var actor: Dictionary = pages[index].actors.get(0, {})
 if (not is_inside_tree() or _cit_entry != ticket or front != index or not _cit_actor_matches(actor, ticket)
   or (not actor.is_empty() and actor.get("position") != CIT_END)):
  return _receipt(row, "prelude_stage_hold", "BURU01_1608_actor_or_endpoint_changed")
 _cit_entry.clear()
 return _remember_stage_result(row, {"motion_completed": true, "source_motion_pc": CIT_ENTRY,
   "source_motion_operation_id": ticket.operation_id, "wait_entered_while_active": active != null,
   "operation_id": ctx.operation_id, "slot": 0})


func _remember_stage_result(row: Dictionary, detail: Dictionary) -> Dictionary:
 var result := _receipt(row, "prelude_stage_complete", "", detail)
 last_pc = int(row.pc)
 source_receipts[last_pc] = result.duplicate(true)
 return result


func _play_source_actor_motion(row: Dictionary, ctx: Dictionary) -> Dictionary:
 var pc: int = int(row.pc)
 var args: Dictionary = row.args
 var slot: int = int(args.slot)
 var stack: Array = row.get("raw_stack", [])
 if (not _source_context(row, ctx, pc, "actor_motion") or row.get("callee") != 89004
   or args.group != 0 or slot < 0 or slot >= 3 or stack.size() != 4
   or stack[0] != slot or stack[1] != args.motion or stack[2] != args.duration_ms or stack[3] != 0
   or row.get("raw_span_sha256", "").is_empty()):
  return _receipt(row, "prelude_stage_hold", "BURU01_actor_source_mismatch")
 var index: int = _page(0)
 var actor: Dictionary = pages[index].actors.get(slot, {})
 if actor.is_empty():
  # The verified source helper returns without scheduling a task for an empty slot.
  return _remember_stage_result(row, {"motion_status": "source_no_actor_no_motion", "slot": slot,
    "source_motion": args.motion, "operation_id": ctx.operation_id})
 if not actor.get("texture") is Texture2D:
  return _receipt(row, "prelude_stage_hold", "BURU01_actual_actor_texture_required")
 var plan := Motion.compile_motion(args.motion, int(args.duration_ms))
 if not plan.get("ok", false):
  return _receipt(row, "prelude_stage_hold", "BURU01_verified_motion_syntax_missing")
 if ctx.get("H8_6_0_enabled", true) != true:
  return _settle_source_motion_with_effects_disabled(row, ctx, actor, index, slot, plan)
 ctx["allow_approximate_motion"] = true
 return await super.execute_pc(pc, ctx)


func _settle_source_motion_with_effects_disabled(row: Dictionary, ctx: Dictionary, actor: Dictionary,
  page: int, slot: int, plan: Dictionary) -> Dictionary:
 var initial := {"position": Vector2i(actor.position), "alpha": int(actor.alpha), "layer": null}
 var geometry := {"origin": Vector2i(actor.origin), "size": Vector2i(actor.size), "screen": Vector2i(800, 600)}
 var endpoint := Motion.endpoint(plan, initial, geometry, true)
 if not endpoint.get("ok", false):
  return _receipt(row, "prelude_stage_hold", "BURU01_disabled_effect_endpoint_missing")
 _finish_transition()
 _stop_motion(page, slot)
 actor.position = Vector2(endpoint.position)
 actor.logical_anchor = actor.position - actor.origin + Vector2(400, 0)
 actor.alpha = endpoint.alpha
 if endpoint.layer in ["f", "b"]:
  _change_rank(page, slot, endpoint.layer == "f")
 rerender(page)
 return _remember_stage_result(row, {"motion_status": "source_effects_disabled_endpoint",
   "source_motion": row.args.motion, "slot": slot, "operation_id": ctx.operation_id})


func _load_asset(key:String,context:Dictionary)->Dictionary:
 if _candidate_dispatching:
  var v:Variant=_candidate_resources.get(key,{})
  if v is Dictionary and v.get("asset_key")==key and v.get("texture") is Texture2D:return v
  return {}
 # Explicit ordinary approved path permitted, but never original QA fallback.
 var local:Dictionary=context.duplicate(true)
 local["reference_mode"]=false;local["allow_source_original"]=false
 return super._load_asset(key,local)


const PreludePictures := preload("res://formal/prelude_original_pictures.gd")


func _rect_node(texture: Texture2D, at: Vector2, native_size: Vector2) -> TextureRect:
 return PreludePictures.native_rect(texture, at, native_size)


# The ten pinned source adapters remain unchanged. Only the concrete,
# registered candidate can bind a texture that super.rerender actually drew.
const PortraitHooks := preload("res://motion/actors/hooks.gd")
const PortraitPages := preload("res://motion/actors/pages.gd")


func _portrait_rows(index: int) -> Dictionary:
	if index < 0 or index >= page_nodes.size() or index >= pages.size():
		return {}
	return PortraitPages.prelude(page_nodes[index],pages[index].actors,0)


func rerender(index: int) -> void:
	var before := PortraitHooks.close_page(page_nodes[index],index==front)
	super.rerender(index)
	if displays.size()!=2:
		return
	if index == front:
		PortraitHooks.publish_rows(self,_portrait_rows(index),before,"prelude",null,displays[index])
	if not transition.is_empty():
		_portrait_layers()


func _portrait_layers() -> void:
	PortraitHooks.mirror_rows(self,_portrait_rows(1-front),_portrait_rows(front))


func _start_transition(ms:int,kind:String,mask:Dictionary={},from_center:bool=false) -> void:
	var previous := front
	super._start_transition(ms,kind,mask,from_center)
	if previous == front or displays.size()!=2:
		return
	var old := _portrait_rows(previous)
	var current := _portrait_rows(front)
	var before := PortraitHooks.retire_rows(old,true)
	PortraitHooks.publish_rows(self,current,before,"prelude",null,displays[front],true)
	if not transition.is_empty():
		PortraitHooks.mirror_rows(self,old,current)


func _finish_transition() -> void:
	if not transition.is_empty():
		for row: Dictionary in _portrait_rows(1-front).values():
			PortraitPages.cancel(row.node)
	super._finish_transition()
