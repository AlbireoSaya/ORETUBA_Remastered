extends "res://prelude_stage_r03.gd"
## Explicit candidate source resources; no original fallback. All keys were
## verified by the source-aware candidate router before stage mutation.
var _candidate_resources:Dictionary={}
var _candidate_dispatching:=false
const FROZEN_ENTRY := 1456
const FROZEN_WAIT := 1608
const FROZEN_ENTRY_SPAN_SHA := "5d66bdf25569630dc775f0920a1eae7a1f21f9afbfbb1fc90c80acbba14dbe1f"
const FROZEN_WAIT_SHA := "0097c296acda87cc6b8a066802187e346ff7928bef124dfaecb313a541a1110a"
var _frozen_cit_task: Dictionary = {}
var _frozen_buru01_slots: Dictionary = {}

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
  FROZEN_ENTRY:
   result = _land_frozen_cit_actor(row, local)
  FROZEN_WAIT:
   result = await _retire_frozen_cit_actor(row, local)
  _:
   if int(row.pc) > FROZEN_WAIT and row.get("method") == "actor_motion":
    result = _freeze_following_actor_motion(row, local)
   elif int(row.pc) > FROZEN_WAIT and row.get("method") == "actor_wait":
    result = await _finish_following_actor_wait(row, local)
   else:
    result = await super.execute_pc(int(row.pc),local)
 _candidate_dispatching=false
 _candidate_resources={}
 return result


func _frozen_context(row: Dictionary, ctx: Dictionary, stage_pc: int, method: String) -> bool:
 var reach: Dictionary = ctx.get("source_reach", {})
 return (bound and _gate(ctx) and ctx.get("source") == "Prelude" and ctx.get("scene") == "buru01.sob"
   and ctx.get("step") == "prelude:buru01.sob:call:%d" % stage_pc and int(ctx.get("pc", -1)) == stage_pc
   and row.get("method") == method and row.get("disposition") == "candidate"
   and ctx.get("raw_sha256") == row.get("raw_sha256")
   and reach.get("authority") == "actual_source_control" and reach.get("source_sha256") == SourceSha
   and reach.get("pc") == ctx.get("pc") and reach.get("raw_sha256") == ctx.get("raw_sha256")
   and str(ctx.get("epoch", "")) != "" and reach.get("epoch") == ctx.get("epoch")
   and str(ctx.get("visit_id", "")) != "" and reach.get("visit_id") == ctx.get("visit_id")
   and str(ctx.get("operation_id", "")) != "" and reach.get("operation_id") == ctx.get("operation_id"))


func _land_frozen_cit_actor(row: Dictionary, ctx: Dictionary) -> Dictionary:
 var index: int = _page(0)
 var actor: Dictionary = pages[index].actors.get(0, {})
 if (not _frozen_context(row, ctx, FROZEN_ENTRY, "actor_motion")
   or row.get("raw_span_sha256") != FROZEN_ENTRY_SPAN_SHA
   or int(row.get("callee", -1)) != 89004 or int(row.args.group) != 0 or int(row.args.slot) != 0
   or row.args.motion != "__r<3 >3" or int(row.args.duration_ms) != 300
   or not _frozen_cit_task.is_empty() or last_pc != 1400 or index != front
   or not transition.is_empty() or not quake.is_empty() or motions.has(_motion_key(index, 0))
   or actor.get("asset_key") != "Prelude:CHR.LPK/cit01a.elg" or not actor.get("texture") is Texture2D
   or actor.get("origin") != Vector2(137, 116) or actor.get("size") != Vector2(560, 484)
   or actor.get("position") != Vector2(800, 116)):
  return _receipt(row, "prelude_stage_hold", "frozen_BURU01_1456_source_or_actor_mismatch")
 # Retain the actual actor and image data. Apply only the admitted right anchor.
 if not _place(index, 0, 2, 0):
  return _receipt(row, "prelude_stage_hold", "frozen_BURU01_1456_static_placement_failed")
 _frozen_cit_task = {"epoch": ctx.epoch, "visit_id": ctx.visit_id, "operation_id": ctx.operation_id,
   "page": index, "texture": actor.texture}
 return _remember_frozen(row, {"motion_status": "source_motion_frozen_static_endpoint",
   "source_motion": row.args.motion, "from_rect": [800, 116, 560, 484],
   "final_rect": [337, 116, 560, 484], "logical_anchor": [600, 0], "slot": 0,
   "alpha": actor.alpha, "rank": actor.rank, "sampled_motion_frames": 0,
   "operation_id": ctx.operation_id, "source_wait_pc": FROZEN_WAIT})


func _retire_frozen_cit_actor(row: Dictionary, ctx: Dictionary) -> Dictionary:
 if (not _frozen_context(row, ctx, FROZEN_WAIT, "actor_wait") or row.raw_sha256 != FROZEN_WAIT_SHA
   or int(row.get("callee", -1)) != 92200 or int(row.args.group) != 0 or int(row.args.slot) != 0
   or _frozen_cit_task.is_empty() or last_pc != FROZEN_ENTRY or _frozen_cit_task.epoch != ctx.epoch
   or _frozen_cit_task.visit_id != ctx.visit_id or _frozen_cit_task.operation_id == ctx.operation_id):
  return _receipt(row, "prelude_stage_hold", "frozen_BURU01_1608_matching_actor_task_required")
 var ticket := _frozen_cit_task.duplicate()
 # Use the ordinary wait's frame handback without inventing task duration.
 await _await_motion(int(ticket.page), 0)
 if not is_inside_tree() or _frozen_cit_task != ticket:
  return _receipt(row, "prelude_stage_hold", "frozen_BURU01_1608_wait_owner_retired")
 var actor: Dictionary = pages[int(ticket.page)].actors.get(0, {})
 if (actor.get("texture") != ticket.texture or actor.get("position") != Vector2(337, 116)):
  return _receipt(row, "prelude_stage_hold", "frozen_BURU01_1608_actor_changed")
 _frozen_cit_task.clear()
 return _remember_frozen(row, {"motion_status": "source_frozen_motion_wait_released", "motion_completed": true,
   "frozen_source_pc": FROZEN_ENTRY, "source_motion_operation_id": ticket.operation_id,
   "operation_id": ctx.operation_id, "slot": 0})


func _remember_frozen(row: Dictionary, detail: Dictionary) -> Dictionary:
 var result := _receipt(row, "prelude_stage_complete", "", detail)
 last_pc = int(row.pc)
 source_receipts[last_pc] = result.duplicate(true)
 return result


func _settled_anchor(plan: Dictionary) -> String:
 var anchor := ""
 var remaining := Vector2i.ZERO
 for segment: Dictionary in plan.get("records", []):
  for term: Dictionary in segment.get("moves", []):
   var units: int = term.magnitude
   match term.op:
    "l", "c", "r":
     anchor = term.op
     remaining = Vector2i.ZERO
    "<": remaining.x -= units
    ">": remaining.x += units
    "-": remaining.y -= units
    "+": remaining.y += units
    _: anchor = ""
 return anchor if remaining == Vector2i.ZERO else ""


func _motion_rect(actor: Dictionary) -> Array:
 return [actor.position.x, actor.position.y, actor.size.x, actor.size.y]


func _freeze_following_actor_motion(row: Dictionary, ctx: Dictionary) -> Dictionary:
 var pc: int = int(row.pc)
 var slot: int = int(row.args.slot)
 if (not _frozen_context(row, ctx, pc, "actor_motion") or row.get("callee") != 89004
   or row.args.group != 0 or slot < 0 or slot >= 3):
  return _receipt(row, "prelude_stage_hold", "frozen_BURU01_actor_source_mismatch")
 var index: int = _page(0)
 if motions.has(_motion_key(index, slot)):
  return _receipt(row, "prelude_stage_hold", "frozen_BURU01_unexpected_running_actor_task")
 var old: Dictionary = _frozen_buru01_slots.get(slot, {})
 if not old.is_empty() and (old.epoch != ctx.epoch or old.visit_id != ctx.visit_id):
  return _receipt(row, "prelude_stage_hold", "frozen_BURU01_old_task_wrong_visit")
 var actor: Dictionary = pages[index].actors.get(slot, {})
 if actor.is_empty():
  _frozen_buru01_slots.erase(slot)
  return _remember_frozen(row, {"motion_status": "source_frozen_motion_no_actor",
    "source_motion": row.args.motion, "slot": slot, "operation_id": ctx.operation_id, "sampled_motion_frames": 0})
 var plan := Motion.compile_motion(row.args.motion, int(row.args.duration_ms))
 if not plan.get("ok"):
  return _receipt(row, "prelude_stage_hold", "frozen_BURU01_motion_arguments_unbound")
 var before := _motion_rect(actor)
 var anchor := _settled_anchor(plan)
 var order: Variant = plan.get("last_layer")
 if not anchor.is_empty():
  var x: int = {"l": 200, "c": 400, "r": 600}[anchor]
  actor.logical_anchor = Vector2(x, 0)
  actor.position = actor.origin + Vector2(x - 400, 0)
 if order in ["b", "f"]:
  _change_rank(index, slot, order == "f")
 if not anchor.is_empty() or order in ["b", "f"]:
  rerender(index)
 _frozen_buru01_slots[slot] = {"pc": pc, "operation_id": ctx.operation_id,
   "epoch": ctx.epoch, "visit_id": ctx.visit_id}
 return _remember_frozen(row, {"motion_status": "source_motion_frozen_static_endpoint" if not anchor.is_empty()
   else "source_motion_frozen_current_position", "source_motion": row.args.motion, "slot": slot,
   "operation_id": ctx.operation_id, "asset_key": actor.asset_key, "from_rect": before, "final_rect": _motion_rect(actor),
   "exact_absolute_anchor": anchor, "applied_layer_order": order, "alpha": actor.alpha, "rank": actor.rank,
   "retired_earlier_frozen_operation": old.get("operation_id"), "sampled_motion_frames": 0})


func _finish_following_actor_wait(row: Dictionary, ctx: Dictionary) -> Dictionary:
 var pc: int = int(row.pc)
 var slot: int = int(row.args.slot)
 if (not _frozen_context(row, ctx, pc, "actor_wait") or row.get("callee") != 92200
   or row.args.group != 0 or slot < 0 or slot >= 3 or row.args.get("initial_yield") != true):
  return _receipt(row, "prelude_stage_hold", "frozen_BURU01_wait_source_mismatch")
 var ticket: Dictionary = _frozen_buru01_slots.get(slot, {})
 if not ticket.is_empty() and (ticket.epoch != ctx.epoch or ticket.visit_id != ctx.visit_id or ticket.pc >= pc):
  return _receipt(row, "prelude_stage_hold", "frozen_BURU01_wait_wrong_visit")
 await _await_motion(_page(0), slot)
 if not is_inside_tree() or _frozen_buru01_slots.get(slot, {}) != ticket:
  return _receipt(row, "prelude_stage_hold", "frozen_BURU01_wait_owner_retired")
 _frozen_buru01_slots.erase(slot)
 return _remember_frozen(row, {"motion_status": "source_frozen_motion_wait_idle" if ticket.is_empty()
   else "source_frozen_motion_wait_released", "motion_completed": true,
   "source_motion_operation_id": ticket.get("operation_id"), "frozen_source_pc": ticket.get("pc"),
   "operation_id": ctx.operation_id, "slot": slot})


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
