extends RefCounted
const FastArt := preload("res://fast/art.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")
## Exact source-bound prelude after actual Gallery selection, before product body.
## Candidate renderer uses existing approximate Stage and original BGM adapter.
const FILE="replay-prefix-plan.candidate.json"
const SHA="8c204b438e93053350aa7bc792fe3d8006e48569f5c196ee9ac1a537e81f7aee"
var _table:Dictionary={}
func configure(data_root:String)->bool:
 _table.clear()
 var path:=data_root.path_join(FILE)
 if not FastArt.exists(path) or FastArt.source_sha(path)!=SHA:return false
 var d:Variant=JSON.parse_string(FileAccess.get_file_as_string(path))
 if not d is Dictionary or d.get("schema")!="wingless-ot-gallery-replay-prefix/1" or d.get("rows",[]).size()!=4:return false
 _table=d
 return true
func has(scene:String)->bool:
 return not _find(scene).is_empty()
func _find(scene:String)->Dictionary:
 for row:Dictionary in _table.get("rows",[]):
  if row.scene==scene:return row
 return {}
func prepare(state:Dictionary,epoch:String,visit:String,catalog)->Dictionary:
 var ot:Dictionary=state.get("ot",{})
 var c:Dictionary=ot.get("replay_context",{})
 var row:=_find(str(c.get("scene","")))
 if row.is_empty():return _bad("source_replay_prefix_unbound")
 var flags:Dictionary=ot.get("flags",{})
 var parent:Dictionary=ot.get("parent",{})
 var slot:Dictionary=row.gallery_slot
 if c.get("schema")!="ot-gallery-replay-reference/1" or c.get("epoch")!=epoch or c.get("visit_id")!=visit or c.get("source_sha256")!=row.source_sha256 or c.get("G911")!=slot.target or c.get("G805")!=slot.target or c.get("page")!=int(slot.page) or c.get("index")!=int(slot.index) or c.get("mode")!=7 or c.get("H699_action")!=int(slot.action) or c.get("entry_pc")!=int(row.continuation_pc) or c.get("return_pc")!=int(row.source_return.ret_pc):return _bad("source_replay_prefix_context_mismatch")
 if parent.get("source")!="OT" or parent.get("scene")!="main.sob" or parent.get("offset")!=1364 or parent.get("epoch")!=epoch or parent.get("stack_frame_id")!="OT:gallery:1364:"+visit:return _bad("source_replay_prefix_parent_mismatch")
 for key:String in ["892","905","910","914","915","787","788"]:
  if not flags.get(key) is int:return _bad("source_replay_prefix_flag_unbound")
 if flags["892"]!=1 or flags["905"]!=0 or flags["910"]!=0:return _bad("source_replay_prefix_guard_unproved")
 var profile:Dictionary=state.get("profile",{}).get("ot_flags",{})
 var unlocked:Variant=profile.get(str(int(slot.unlock_flag)),0)
 if not (unlocked is int or unlocked is float) or unlocked!=int(unlocked) or int(unlocked)<=0:return _bad("source_replay_prefix_unlock_unproved")
 row=row.duplicate(true)
 for command:Dictionary in row.commands:
  var paths:Array=[]
  if command.kind=="audio_bgm":
   paths=[command.action.args.intro,command.action.args.loop]
  else:
   for op:Dictionary in command.row.operations:
    var approved:=Pictures.bind_operation(catalog,row.scene,command.row.origin_site,op)
    if not approved.ok:return _bad(approved.status).merged({"picture":approved})
    op.bindings=approved.bindings
    for desc:Dictionary in op.bindings.values():
     if desc.get(Pictures.MARKER)==true:
      if catalog.texture(desc)==null:return _bad("source_replay_prefix_picture_unavailable").merged({"picture":desc.image_selection_request})
     else:paths.append_array(desc.files.values())
  for path:String in paths:
   var object:Dictionary=_table.media.get(path,{})
   var physical:String=catalog.physical_path(path)
   if object.is_empty() or physical.is_empty() or FastArt.source_sha(physical)!=object.sha256:return _bad("source_replay_prefix_media_unavailable")
 return {"ok":true,"status":"source_replay_prefix_prepared","row":row.duplicate(true),"epoch":epoch,"visit_id":visit,"flags_before":flags.duplicate(true)}
func execute(host,state:Dictionary,epoch:String,visit:String,context_provider:Callable)->Dictionary:
 var plan:=prepare(state,epoch,visit,host._catalog)
 if not plan.ok:return plan
 var row:Dictionary=plan.row
 var snap:Dictionary=host._stage.snapshot()
 for field:String in ["background","pending_background","previous_background","layers","previous_motion","fade_motion","eye_motion","eye_asset"]:
  if not snap.get(field,{}).is_empty():return _bad("source_replay_prefix_initial_stage_not_blank")
 if snap.has("ot_approx_stage") or snap.has("ot_stage_scope"):return _bad("source_replay_prefix_stage_owner_present")
 if not host._audio.is_empty():return _bad("source_replay_prefix_initial_audio_owner_present")
 if not context_provider.is_valid():return _bad("source_replay_prefix_options_unbound")
 var actual:Variant=context_provider.call()
 if not actual is Dictionary or not actual.get("effects_reference") is Dictionary:return _bad("source_replay_prefix_options_unbound")
 var flags:Dictionary=plan.flags_before.duplicate(true)
 var staged_writes:Array=[]
 var receipts:Array=[]
 var generation:int=host._generation
 for command:Dictionary in row.commands:
  for write:Dictionary in row.writes:
   if int(write.pc)<int(command.pc) and not write in staged_writes:
    flags[str(int(write.flag))]=int(write.value)
    staged_writes.append(write)
  var loc:Dictionary={"source":"OT","scene":row.scene,"epoch":epoch,"visit_id":visit}
  var receipt:Dictionary
  if command.kind=="audio_bgm":
   loc.step=command.action.id
   receipt=await host._execute(loc,command.action,context_provider)
   if not receipt.ok or receipt.status not in ["playing","retained"]:
    host.clear_presentation(true)
    return _bad("source_replay_prefix_bgm_unavailable")
  else:
   loc.step=command.row.id
   receipt=await host._stage.apply_ot_approx(command.row,host._catalog,host._source_effect_location(loc,context_provider),flags)
   if receipt.get("status")!="ot_stage_approx_complete":
    host.clear_presentation(true)
    return _bad("source_replay_prefix_visual_unavailable:"+str(receipt.get("reason","")))
  if host._generation!=generation:return _bad("source_replay_prefix_superseded")
  receipts.append({"pc":command.pc,"kind":command.kind,"receipt":receipt})
 return {"ok":true,"status":"source_replay_prefix_complete","source_sha256":row.source_sha256,"scene":row.scene,"epoch":epoch,"visit_id":visit,"continuation_pc":int(row.continuation_pc),"first_line":row.first_line,"source_writes":staged_writes,"source_receipts":receipts,"normal_only_old_owner_ids":row.normal_only_old_owner_ids,"retained_first_line_g850":row.retained_first_line_g850}
func _bad(s:String)->Dictionary:return {"ok":false,"status":s}
