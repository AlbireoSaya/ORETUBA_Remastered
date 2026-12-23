extends "res://prelude_stage_staff.gd"
## Explicit candidate source resources; no original fallback. All keys were
## verified by the source-aware candidate router before stage mutation.
var _candidate_resources:Dictionary={}
var _candidate_dispatching:=false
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
 var result:Dictionary=await super.execute_pc(int(row.pc),local)
 _candidate_dispatching=false
 _candidate_resources={}
 return result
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


func _source_random_bg(row: Dictionary, context: Dictionary) -> Dictionary:
 if not _candidate_dispatching:
  return super._source_random_bg(row, context)
 if not _candidate_resources.values().any(func(p: Dictionary) -> bool: return p.get("unified_original_picture") == true):
  return super._source_random_bg(row, context)
 var projected: Dictionary = context.get("prelude_staff_visual_choice", {})
 var is_projected := preload("res://formal/prelude_staff_visual_choice.gd").matches(projected, context)
 var report: Dictionary = projected if is_projected else context.get("native_visual_choice_receipt", {})
 var index: Variant = report.get("index")
 if row.scene != "staff.sob" or row.pc != 2136 or not index is int or index not in range(8):
  return {"ok": false, "reason": "source selector result absent"}
 var key: String = row.args.source_random_choices[index]
 var picture := _load_asset(key, context)
 if picture.is_empty() or picture.get("unified_original_picture") != true:
  return {"ok": false, "reason": "selected original background missing"}
 var id: String = "%s/%s/%d" % [context.epoch, context.visit_id, int(row.pc)]
 if visual_random_choices.has(id) and int(visual_random_choices[id].index) != index:
  return {"ok": false, "reason": "source visit random selection mismatch"}
 var fidelity := "godot_original_H75_visual_domain" if is_projected else "actual_native_visual_choice_receipt"
 visual_random_choices[id] = {"index": index, "fidelity": fidelity, "asset_key": key}
 return {"ok": true, "tex": picture, "asset_key": key, "index": index, "fidelity": fidelity}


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


func _start_transition(ms:int,kind:String,mask:Dictionary={},rule_width:int=32,direction:int=2,from_center:bool=false) -> void:
 var previous := front
 super._start_transition(ms,kind,mask,rule_width,direction,from_center)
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
