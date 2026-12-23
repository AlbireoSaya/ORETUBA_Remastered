extends "res://prelude_stage02_next.gd"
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


func _source_entry_ok(context: Dictionary) -> bool:
 if context.get("reference_mode") == true:
  return super._source_entry_ok(context)
 return _candidate_dispatching and context.get("scene") == scene_id   and PreludePictures.stage02_source_entry(entry_spec, context)


func _render_effect(index: int, node: Control) -> void:
 super._render_effect(index, node)
 if not effect_tasks.has(index) or effect_tasks[index].get("kind") != "paper":
  return
 # Position and rectangle are native. The atlas region is in raster pixels.
 for sprite: TextureRect in effect_nodes[index].nodes:
  var atlas := sprite.texture as AtlasTexture
  var physical: Vector2 = atlas.atlas.get_size()
  atlas.region = Rect2(Vector2.ZERO, Vector2(physical.x / 24.0, physical.y))
  atlas.filter_clip = true
 _sample_effect(index)
