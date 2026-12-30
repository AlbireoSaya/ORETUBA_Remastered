extends RefCounted
const FastData := preload("res://fast/data.gd")
## Candidate shell, not source VM or formal activation. No native receipt synthesis.
const Store=preload("res://execution_store.gd")
const MainGate=preload("res://prelude_main_gate.gd")
const REG_SHA="e0339d45ce0aae9aa65b6dc336e5fdea5047b47a2d27df631a14db3cef94bdc6"
var store:=Store.new()
var main_gate:=MainGate.new()
var base:=""
var registry:Dictionary={}
var scene_index:Dictionary={}
var last_error:=""
var scene_name:=""
var _configured_registry_path := ""
var _registered_scene := ""
var _checkpoint_read: CheckpointSceneRead
var _checkpoint_scene := ""

# Each worker owns its store and reads only files named by this configured registry.
class CheckpointSceneRead:
 var store := Store.new()
 var task := -1
 var execution_path: String
 var execution_sha: String
 var manifest_path: String
 var manifest_sha: String
 var document: Dictionary

 func read(scene: String, text_root: String) -> void:
  if store.open_manifest(manifest_path, text_root, manifest_sha):
   document = store.load_registered_scene("Prelude", scene, execution_path, execution_sha)

var document:Dictionary={}
var stage_rows:Dictionary={}
var stage_bindings:Dictionary={}
var steps:Dictionary={}
var receipt_verifier:Callable
var external_review:Dictionary={}
var external_rows:Dictionary={}
func hold(reason:String)->Dictionary:
 last_error=reason
 return {"ok":false,"status":"prelude_candidate_hold","reason":reason,"advances":false,"formal_activation":false}
func _pin(p:Dictionary)->bool:
 var f:String=p.get("file","")
 if f.is_empty() or f.is_absolute_path() or f.contains(".."):return false
 var path:=base.path_join(f)
 if OS.has_feature("wingless_portable") and f.ends_with(".gd") and not FileAccess.file_exists(path):
  var receipt:="res://ports/receipts/prelude-source/"+f+".bin"
  return FileAccess.file_exists(receipt) and FileAccess.get_sha256(receipt)==p.get("sha256")
 return FastData.document_sha(path)==p.get("sha256")
func configure(prelude_root:String,registry_file:String,live_receipt_verifier:Callable=Callable())->bool:
 discard_checkpoint_read()
 _configured_registry_path = ""
 _registered_scene = ""
 registry={};scene_index={};scene_name="";document={};steps={};stage_rows={};stage_bindings={};external_review={};external_rows={}
 store.clear_registered_scene()
 base=prelude_root;receipt_verifier=live_receipt_verifier
 var d:Variant=preload("res://fast/ledger.gd").registry(registry_file,REG_SHA,true)
 if not d is Dictionary or d.get("schema")!="prelude-full-flow-shell/1" or d.get("activation")!=false or d.get("scenes",[]).size()!=55:return false
 if not _pin(d.execution_manifest) or not _pin(d.mapping) or not _pin(d.main_gate):return false
 for g:Dictionary in d.adapter_groups.values():
  if not _pin(g):return false
  var file: String = String(g.file).get_file()
  var resource: String = "res://" + file
  if OS.has_feature("template"):
   # The export receipt pins source bytes before compiling .gdc modules.
   var adapter := ResourceLoader.load(resource, "GDScript") as Script
   if adapter == null or not adapter.can_instantiate():return false
  else:
   var digest := FileAccess.get_sha256(resource)
   if digest.is_empty() or digest not in [g.sha256, IMAGE_ADAPTER_SHA.get(file), PRODUCT_ADAPTER_SHA.get(file)]:return false
 var ep:Dictionary=d.get("external_owner_override_review",{})
 if ep.get("scene")!="buru01.sob" or ep.get("override_count")!=6 or not _pin(ep.get("review",{})) or not _pin(ep.get("source_program",{})):return false
 var ext:Variant=JSON.parse_string(FileAccess.get_file_as_string(base.path_join(ep.review.file)))
 if not ext is Dictionary or ext.get("schema")!="prelude-external-owner-routing-review/1" or ext.get("activation")!=false or ext.get("scene")!="buru01.sob" or ext.get("source_program_file_sha256")!=ep.source_program.sha256 or ext.get("rows",[]).size()!=6:return false
 external_review=ext
 if not store.open_manifest(base.path_join(d.execution_manifest.file),base.path_join("integration/full-pack/text"),d.execution_manifest.sha256):return false
 for r:Dictionary in d.scenes:
  if scene_index.has(r.scene) or not d.adapter_groups.has(r.stage_adapter) or r.unbound_stage_rows!=0:return false
  scene_index[r.scene]=r
 registry=d
 _configured_registry_path = registry_file
 return true
func start_checkpoint_read(scene: String) -> void:
 if _configured_registry_path.is_empty() or not scene_index.has(scene) or _checkpoint_read != null:
  return
 if OS.has_feature("nothreads") or not Thread.is_main_thread():
  return
 var entry: Dictionary = scene_index[scene].execution
 if _early_read!=null and scene==_early_scene and _early_read.execution_path==base.path_join(entry.file) and _early_read.execution_sha==entry.sha256 and _early_read.manifest_path==base.path_join(registry.execution_manifest.file) and _early_read.manifest_sha==registry.execution_manifest.sha256:
  _checkpoint_scene=scene
  _checkpoint_read=_early_read
  _early_read=null
  return
 var job := CheckpointSceneRead.new()
 job.execution_path = base.path_join(entry.file)
 job.execution_sha = entry.sha256
 job.manifest_path = base.path_join(registry.execution_manifest.file)
 job.manifest_sha = registry.execution_manifest.sha256
 job.task = WorkerThreadPool.add_task(job.read.bind(scene, base.path_join("integration/full-pack/text")), false, "Prelude checkpoint scene")
 if job.task >= 0:
  _checkpoint_read = job
  _checkpoint_scene = scene

func discard_checkpoint_read() -> void:
 if _checkpoint_read != null:
  WorkerThreadPool.wait_for_task_completion(_checkpoint_read.task)
  _checkpoint_read = null
  _checkpoint_scene = ""

func _read_registered_scene(scene: String, path: String, sha: String) -> Dictionary:
 var job := _checkpoint_read if scene == _checkpoint_scene else null
 if job != null:
  _checkpoint_read = null
  _checkpoint_scene = ""
  WorkerThreadPool.wait_for_task_completion(job.task)
  if job.manifest_sha != registry.execution_manifest.sha256 or not _pin(registry.execution_manifest):
   return {}
  if not job.document.is_empty() and job.execution_path == path and job.execution_sha == sha \
    and FastData.document_sha(path) == sha:
   store = job.store
   return job.document
 return store.load_registered_scene("Prelude", scene, path, sha)

func register(scene:String)->Dictionary:
 # Only registry metadata. Does not authorize entering/starting a scene.
 _registered_scene = ""
 last_error=""
 scene_name="";document={};steps={};stage_rows={};stage_bindings={};external_rows={}
 store.clear_registered_scene()
 if not scene_index.has(scene):return hold("scene_not_registered")
 var r:Dictionary=scene_index[scene]
 var execution_file:String=r.execution.get("file","")
 if execution_file.is_empty() or execution_file.is_absolute_path() or execution_file.contains("..") or not _pin(r.stage_program):return hold("immutable_scene_or_stage_digest_mismatch")
 var doc:=_read_registered_scene(scene,base.path_join(execution_file),r.execution.sha256)
 if doc.is_empty() and (store.last_error.begins_with("Scene registration differs") or store.last_error.begins_with("Execution scene digest mismatch") or store.last_error.begins_with("Cannot open execution JSON")):return hold("immutable_scene_or_stage_digest_mismatch")
 var prog:Variant=_stage_program(scene,r)
 if doc.is_empty() or not prog is Dictionary or prog.get("source_sha256")!=r.source_sha256 or doc.get("entry")!=r.entry or prog.get("scene")!=scene or prog.get("rows",[]).size()!=r.stage_rows:return hold("scene_registration_mismatch")
 var by_step:Dictionary={};var by_pc:Dictionary={};var by_step_stage:Dictionary={}
 for step:Dictionary in doc.steps:by_step[step.id]=step
 for row:Dictionary in prog.rows:
  if by_pc.has(int(row.pc)):return hold("duplicate_stage_pc")
  by_pc[int(row.pc)]=row
 for b:Dictionary in r.stage_source_bindings:
  var row:Dictionary=by_pc.get(int(b.pc),{})
  var step:Dictionary=by_step.get(b.step,{})
  var e:Dictionary=_event(step)
  if row.is_empty() or e.is_empty() or by_step_stage.has(b.step) or e.get("pc")!=b.pc or e.get("source_site",{}).get("sha256")!=b.raw_sha256 or e.get("callee",{}).get("value")!=b.callee or row.get("raw_sha256")!=b.raw_sha256 or row.get("disposition")!=b.disposition:return hold("stage_source_row_not_exact")
  by_step_stage[b.step]=row
 if by_step_stage.size()!=by_pc.size():return hold("incomplete_stage_registration")
 var ex:Dictionary={}
 if scene=="buru01.sob":
  if external_review.get("source_sha256")!=r.source_sha256 or external_review.get("stage_program_file_sha256")!=r.stage_program.sha256:return hold("external_owner_review_source_pin_mismatch")
  for q:Dictionary in external_review.rows:
   var row:Dictionary=by_step_stage.get(q.step_id,{})
   var step:Dictionary=by_step.get(q.step_id,{})
   var e:Dictionary=_event(step)
   var rec:Dictionary=q.get("recommendation",{})
   if ex.has(q.step_id) or row.is_empty() or q.scene!=scene or q.source_sha256!=r.source_sha256 or q.pc!=row.pc or q.raw_sha256!=row.raw_sha256 or q.raw_span_sha256!=row.raw_span_sha256 or q.callee!=row.callee or row!=q.old_stage_row or e!=q.raw_source_event or row.disposition!="hold" or rec.get("stage_disposition")!="external" or rec.get("activation")!=false or rec.get("owner","").is_empty() or rec.get("method","").is_empty():return hold("external_owner_row_not_exact")
   ex[q.step_id]=q
  if ex.size()!=6:return hold("external_owner_row_count_mismatch")
 _registered_scene = scene
 scene_name=scene;document=doc;steps=by_step;stage_rows=by_pc;stage_bindings=by_step_stage;external_rows=ex
 return {"ok":true,"status":"registered_not_entered","scene":scene,"source_sha256":r.source_sha256,"entry":r.entry,"stage_adapter":r.stage_adapter,"stage_rows":by_pc.size(),"external_owner_overrides":ex.size(),"formal_activation":false}
func new_stage(media_root:String="")->Control:
 # The product host must explicitly provide page custody when switching adapters.
 if not scene_index.has(scene_name):return null
 var r:Dictionary=scene_index[scene_name]
 var a:Dictionary=registry.adapter_groups[r.stage_adapter]
 var script:=load("res://"+String(a.file).get_file()) as Script
 if script==null or not script.can_instantiate():return null
 var node:Control=script.new()
 if not node.configure(base.path_join(r.stage_program.file),base.path_join(registry.mapping.file),media_root,Callable(),_stage_copy):
  node.free();return null
 return node
func _event(step:Dictionary)->Dictionary:
 var args:Variant=step.get("args")
 var event:Variant=args.get("source_event") if args is Dictionary else null
 if event is Dictionary:return event
 var fallback:Variant=step.get("prelude_source")
 return fallback if fallback is Dictionary else {}
func _origin(step:Dictionary)->Dictionary:
 var e:Dictionary=_event(step)
 var o:Dictionary=step.get("origin",{})
 var z:Dictionary=e.get("source_site",o.get("site",o))
 var w:Dictionary=step.get("args",{}).get("guard",{}).get("branch",step.get("args",{}).get("origin",{}))
 # Compact wait-branch source is separately pinned at branch instruction,
 # rather than inventing a call coordinate when it is not explicit.
 if z.is_empty():z=w
 return {"pc":z.get("pc",z.get("offset",-1)),"raw_sha256":z.get("sha256",z.get("raw_sha256",""))}
func _live(step:Dictionary,ctx:Dictionary,kind:String)->bool:
 if ctx.get("source")!="Prelude" or ctx.get("scene")!=scene_name or ctx.get("step")!=step.get("id") or ctx.get("source_sha256")!=scene_index[scene_name].source_sha256 or ctx.get("epoch","").is_empty() or ctx.get("visit_id","").is_empty() or ctx.get("candidate_mode")!=true:return false
 var o:=_origin(step)
 if o.pc<0 or o.raw_sha256.is_empty() or ctx.get("pc")!=o.pc or ctx.get("raw_sha256")!=o.raw_sha256:return false
 return receipt_verifier.is_valid() and receipt_verifier.call(kind,ctx,step)==true
func _asset_keys(a:Variant,keys:Array)->void:
 if a is Dictionary:
  for k:Variant in a:_asset_keys(a[k],keys)
 elif a is Array:
  for v:Variant in a:_asset_keys(v,keys)
 elif a is String and a.begins_with("Prelude:") and a.contains(".LPK/") and a not in keys:keys.append(a)
func plan_stage(step_id:String,ctx:Dictionary,resource_resolver:Callable=Callable())->Dictionary:
 var step:Dictionary=steps.get(step_id,{})
 if step.is_empty() or not _live(step,ctx,"reached"):return hold("actual_same_visit_source_reach_required")
 var row:Dictionary=stage_bindings.get(step_id,{})
 if row.is_empty():return hold("stage_operation_unbound")
 if external_rows.has(step_id):return hold("exact_external_owner_required:"+String(external_rows[step_id].recommendation.owner))
 if row.disposition=="external":return hold("external_audio_ui_control_owner_required")
 if row.disposition=="hold":return hold("stage_semantics_held:"+str(row.get("hold_reason","unknown")))
 var keys:Array=[]
 _asset_keys(row.args,keys)
 var media:Dictionary={}
 for k:String in keys:
  if not resource_resolver.is_valid():return hold("candidate_resource_unbound:"+k)
  # Resolver must verify actual source call identity + physical bytes. A path
  # or unchecked descriptor alone is deliberately insufficient.
  var resolved:Variant=resource_resolver.call(k,scene_name,int(row.pc),row.raw_sha256,ctx.source_sha256,true,scene_index[scene_name].stage_program.sha256)
  if not resolved is Dictionary or resolved.get("asset_key")!=k or not resolved.get("texture") is Texture2D or resolved.get("sha256","").length()!=64:return hold("candidate_resource_unbound:"+k)
  media[k]=resolved
 return {"ok":true,"status":"candidate_stage_dispatch_plan","row":row.duplicate(true),"resources":media,"source_reach":ctx.duplicate(true),"requires_actual_stage_receipt":true,"formal_activation":false}
func route(step_id:String,ctx:Dictionary,observed:Dictionary={})->Dictionary:
 var step:Dictionary=steps.get(step_id,{})
 if step.is_empty() or not _live(step,ctx,"reached"):return hold("actual_same_visit_source_reach_required")
 var kind:String=step.kind
 if external_rows.has(step_id) and not _external_completed(step_id,ctx,observed):return hold("actual_external_owner_completion_required")
 var target:Dictionary={}
 if kind=="return":
  # External MAIN or native lexical frame semantics require actual native owner.
  # Returning an unverified next scene is never allowed.
  return hold("actual_native_parent_return_owner_required")
 if kind in ["end","blocked"]:return hold("source_terminal_or_blocked")
 if kind!="jump":
  if not receipt_verifier.call("completion",observed,step)==true or observed.get("epoch")!=ctx.epoch or observed.get("visit_id")!=ctx.visit_id or observed.get("step")!=step.id or observed.get("raw_sha256")!=ctx.raw_sha256 or observed.get("scene")!=scene_name or observed.get("ok")!=true:return hold("actual_source_completion_required")
 match kind:
  "jump":target=store.next_reference(document,step_id)
  "branch":
   var case_id:Variant=observed.get("case_id")
   if not case_id is String:return hold("actual_branch_case_required")
   if step.get("resolver") in ["prelude.native_wait_result","prelude.native_choice_result","prelude.native_choice_wait_result"]:
    var word:Variant=observed.get("source_result")
    if not (word is int or word is float) or word!=int(word) or case_id!=("zero" if word==0 else "nonzero"):return hold("actual_source_wait_word_required")
   target=store.next_reference(document,step_id,case_id)
  "choice":
   var option:Variant=observed.get("option_id")
   if not option is String or option not in observed.get("live_offered_option_ids",[]) or observed.get("row_enabled")!=true:return hold("actual_live_menu_choice_required")
   target=store.next_reference(document,step_id,option)
  "dispatch","call":
   var raw:Variant=observed.get("target")
   if not raw is Dictionary:return hold("actual_native_dispatch_target_required")
   target=store.accept_host_target(document,step_id,raw)
  "action","line","parallel":target=store.next_reference(document,step_id)
  _:return hold("source_step_kind_unhandled")
 if target.is_empty():return hold("target_outside_original_contract")
 if target.get("source")!="Prelude" or not scene_index.has(target.get("scene")):return hold("external_target_requires_native_owner")
 var moving:bool=target.scene!=scene_name
 return {"ok":true,"status":"exact_source_route_plan","target":target,"cross_scene":moving,"requires_actual_page_audio_custody":moving,"advances":false,"formal_activation":false}
func new_candidate_stage(media_root:String="")->Control:
 if not scene_index.has(scene_name):return null
 var r:Dictionary=scene_index[scene_name]
 var script:=load("res://candidate_stage_"+String(r.stage_adapter)+".gd") as Script
 if script==null or not script.can_instantiate():return null
 var node:Control=script.new()
 if not node.configure(base.path_join(r.stage_program.file),base.path_join(registry.mapping.file),media_root,Callable(),_stage_copy):
  node.free();return null
 return node
## Only used while building an unpublished checkpoint owner.
func new_checkpoint_stage() -> Control:
 if _registered_scene.is_empty() or _registered_scene != scene_name or _configured_registry_path.is_empty():
  return null
 if FileAccess.get_sha256(_configured_registry_path) != REG_SHA:
  return null
 var entry: Dictionary = scene_index.get(scene_name, {})
 if entry.get("stage_adapter") != "p01":
  return new_candidate_stage()
 var script := load("res://candidate_stage_p01.gd") as Script
 if script == null or not script.can_instantiate():
  return null
 var node: Control = script.new()
 if not node.configure_checkpoint(scene_name, base.path_join(entry.stage_program.file),
   base.path_join(registry.mapping.file), registry.mapping.sha256, entry.source_sha256, stage_rows):
  node.free()
  return null
 return node

func dispatch_candidate_stage(stage:Control,step_id:String,ctx:Dictionary,resource_resolver:Callable)->Dictionary:
 if not is_instance_valid(stage) or not stage.has_method("execute_candidate_plan") or not scene_index.has(scene_name):return hold("candidate_stage_adapter_not_bound")
 var r:Dictionary=scene_index[scene_name]
 if stage.get_script().resource_path!="res://candidate_stage_"+String(r.stage_adapter)+".gd" or stage.program_path!=base.path_join(r.stage_program.file):return hold("candidate_stage_scene_or_adapter_mismatch")
 var plan:=plan_stage(step_id,ctx,resource_resolver)
 if plan.get("ok")!=true:return plan
 var out:Dictionary=await stage.execute_candidate_plan(plan,ctx)
 if out.get("ok")!=true:return hold("actual_candidate_stage_held:"+str(out.get("reason","unknown")))
 return {"ok":true,"status":"candidate_stage_executed","receipt":out,"advances":false,"formal_activation":false}

func plan_external(step_id:String,ctx:Dictionary)->Dictionary:
 var step:Dictionary=steps.get(step_id,{})
 if step.is_empty() or not _live(step,ctx,"reached"):return hold("actual_same_visit_source_reach_required")
 if not external_rows.has(step_id):return hold("external_owner_override_not_bound")
 var r:Dictionary=external_rows[step_id]
 return {"ok":true,"status":"exact_external_owner_dispatch_plan","owner":r.recommendation.owner,"method":r.recommendation.method,"source":"Prelude","scene":scene_name,"step":step_id,"source_sha256":r.source_sha256,"pc":r.pc,"raw_sha256":r.raw_sha256,"raw_span_sha256":r.raw_span_sha256,"callee":r.callee,"source_event":r.raw_source_event.duplicate(true),"epoch":ctx.epoch,"visit_id":ctx.visit_id,"requires_actual_external_owner_receipt":true,"advances":false,"formal_activation":false}
func _external_completed(step_id:String,ctx:Dictionary,observed:Dictionary)->bool:
 var r:Dictionary=external_rows[step_id]
 var x:Variant=observed.get("external_owner_receipt")
 if not x is Dictionary or x.get("ok")!=true or x.get("completed")!=true or x.get("reference_fixture",false)==true:return false
 var expected={"owner":r.recommendation.owner,"method":r.recommendation.method,"source":"Prelude","scene":scene_name,"step":step_id,"source_sha256":r.source_sha256,"pc":r.pc,"raw_sha256":r.raw_sha256,"raw_span_sha256":r.raw_span_sha256,"callee":r.callee,"epoch":ctx.epoch,"visit_id":ctx.visit_id}
 for field:Variant in expected:
  if x.get(field)!=expected[field]:return false
 # Mandatory independent owner verification. Generic source-completion
 # approval alone does not confer external-owner authority.
 return receipt_verifier.is_valid() and receipt_verifier.call("external_completion",x,steps[step_id])==true

# The external source registry is always verified separately. The product
# adapters include the high-resolution view and runtime accessibility settings.
const PRODUCT_ADAPTER_SHA := {
 "prelude_stage02_next.gd": "41bc436a401ab84899d27559eaafcb6981243d9fee5d2d097454227fccc98574",
 "prelude_stage_03.gd": "834592dec45c3fcaf3afcdc7cf3041c900d5e16d56d88cca0f27da9cc43f76e3",
 "prelude_stage_03_fill.gd": "09736a2f567e3ddfb92c665b60f462afa43cb575345c05ba5fc9e50c56c9db9a",
 "prelude_stage_buru234_paper.gd": "4c9e170da15e0dc572d704ef07fcb4d1e186fa30cdfccbfedc3f66bcae92ed6f",
 "prelude_stage_chapters_wide.gd": "234277d0e608d718db2759d1106ee1a1157c21fed78d5d0c38b16fa389553e03",
 "prelude_stage_p01.gd": "0a6a50665bea1bbf9ace29219c92452b5f069777d03cbbad528c8586efce19a0",
 "prelude_stage_r03.gd": "dbe3aa103d130f6091e1f1d7e08d014a4144065058487a26b444cee38ebfcae1",
 "prelude_stage_staff.gd": "f7a3662dbb9ec44386daeaa0377ec3dc066dde99b16f7cce426fd9e6f32ae31f",
 "prelude_stage_trans69.gd": "8b087e9ee7632059a3a2004bd5f0739330fa386e844b9ade0cba53636a586699",
 "prelude_stage_zoom.gd": "0e53a3e9aba901497b5839ae6ab12e9bbe6452a5f1c8dee4893532c518f94c7a"
}

const IMAGE_ADAPTER_SHA := {"prelude_stage_03.gd": "4aace1341a84aa31585f290e77738ce388ee1d2c4cffea4c790d53870e18590b", "prelude_stage_03_fill.gd": "efe37894a41e5874c95fb69bbc613691e03e5cd4536fcbbee9e6c9dea9a94860"}


const StageProgram:=preload("res://fast/stage_program.gd")
var _early_read:CheckpointSceneRead
var _early_scene:=""
var _early_stage:StageProgram
var _stage_copy:StageProgram


func start_directory_read(root:String,confirmed:Dictionary)->void:
 if not Thread.is_main_thread() or OS.has_feature("nothreads") or not OS.has_feature("template") or OS.get_processor_count()<4:return
 if OS.has_environment("WINGLESS_CAPTURE_MANAGED") or REG_SHA!=StageProgram.REGISTRY or _early_read!=null or _early_stage!=null:return
 var available:=preload("res://fast/pressure.gd").headroom()
 if available>=0 and available<896*1048576:return
 var ref:Variant=confirmed.get("reference")
 if not ref is Dictionary or not ref.get("scene") is String:return
 var scene:String=ref.scene
 var row:Array=StageProgram.ROWS.get(scene,[])
 if row.size()!=4:return
 # Read only the known build paths. A bookmark can neither inject a path
 # nor supply the digest that admits the result to the live store.
 var job:=CheckpointSceneRead.new()
 job.execution_path=root.path_join(row[0])
 job.execution_sha=row[1]
 job.manifest_path=root.path_join(StageProgram.MANIFEST[0])
 job.manifest_sha=StageProgram.MANIFEST[1]
 job.task=WorkerThreadPool.add_task(job.read.bind(scene,root.path_join("integration/full-pack/text")),false,"Prelude registered chapter")
 if job.task<0:return
 _early_read=job
 _early_scene=scene
 _early_stage=StageProgram.new()
 _early_stage.begin(root.path_join(row[2]),row[3])


func finish_directory_read()->void:
 if _early_read!=null:
  WorkerThreadPool.wait_for_task_completion(_early_read.task)
  _early_read=null
 if _early_stage!=null:
  _early_stage.join()
  _early_stage=null
 _early_scene=""
 _stage_copy=null


func _stage_program(scene:String,r:Dictionary)->Variant:
 var path:=base.path_join(String(r.stage_program.file))
 _stage_copy=null
 if scene==_early_scene and _early_stage!=null:
  var receipt:Variant=_early_stage.registration(path,r.stage_program.sha256)
  if receipt!=null:
   _stage_copy=_early_stage
   _early_stage=null
   return receipt
 return StageProgram.read(path)
