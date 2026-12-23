extends RefCounted
const FastArt := preload("res://fast/art.gd")
const Pictures := preload("res://formal/ot_picture_calls.gd")
const SOURCE_SHA="15458c8ded46857b43c50f4c4987fecd0a3c655ba585faf5930d84e6eb43b6b5"
const PCS=[50732,50796,50836,50932,50980,51052,51092]
const SUPPRESS=["native-audio-50932","ot.se:s03c_04b.sob:50980"]
# Ephemeral target-stage owner receipt only. Never use it across a restore,
# different Stage object, intervening visual mutation, or original G905 skip.
static func tail_owner(host,location:Dictionary)->Dictionary:
 if location.get("source")!="OT" or location.get("scene")!="s03c_04b.sob" or not location.get("epoch") is String or not location.get("visit_id") is String:return {}
 var stage=host._stage
 if stage==null or stage._ot_approx_host==null:return {}
 var owner=stage._ot_approx_host
 var scope:Dictionary={"source":"OT","scene":"s03c_04b.sob","visit_id":location.visit_id}
 if not owner.active() or owner.scope!=scope or stage._ot_visual_scope!=scope or owner.transition.is_active() or not stage._previous_data.is_empty() or not stage._sprite_nodes.is_empty():return {}
 var descriptor:Dictionary=stage._background_data.get("asset",{})
 if descriptor.get("asset_key")!="OT:PIC.LPK/bg72b.elg" or descriptor.get("files",{}).get("main")!="res://media/7a/7ae1148e0f8b4365347b8ef8e8459af78add80403a39f0326743f41f6a7a4eea.png":return {}
 return {"schema":"ot-04b-tail-live-owner/1","source":"OT","scene":"s03c_04b.sob","epoch":location.epoch,"visit_id":location.visit_id,"stage_instance":stage.get_instance_id(),"owner_serial":owner.transition.port.clock.serial,"background":stage._background_data.duplicate(true),"service_final_wait_pc":51092}

static func tail_owner_matches(host,receipt:Variant,location:Dictionary)->bool:
 if not receipt is Dictionary or receipt.is_empty():return false
 return receipt==tail_owner(host,location)

static func _bad(identity:Dictionary,status:String)->Dictionary:return identity.merged({"ok":false,"status":status})
static func _sample(provider:Variant)->Dictionary:
 var ctx:Variant=provider.call() if provider is Callable and provider.is_valid() else provider
 return ctx if ctx is Dictionary else {}
static func audio_context(provider:Variant,flags:Dictionary)->Dictionary:
 var ctx:=_sample(provider)
 var configured:Variant=ctx.get("source_service_audio",{})
 if configured is Dictionary and configured.get("sound_enabled") is bool and configured.get("base_volume_db") is float:
  ctx["sound_enabled"]=configured.sound_enabled
  ctx["base_volume_db"]=configured.base_volume_db
  ctx["reference_mode"]="reference_approximate"
 var fx:Variant=ctx.get("effects_reference",{})
 if fx is Dictionary and fx.get("H564_held") is bool:ctx["skip_held"]=fx.H564_held
 for k:String in ["905","914","915"]:ctx["G"+k]=flags[k]
 return ctx
static func run(host,program:Dictionary,identity:Dictionary,args:Dictionary,location:Dictionary,provider:Variant)->Dictionary:
 if program.get("schema")!="wingless-ot-04b-source-reconciliation/1" or program.get("source_sha256")!=SOURCE_SHA or program.get("scene")!="s03c_04b.sob":return _bad(identity,"source_04b_program_mismatch")
 if args.get("source")!="OT" or args.get("scene")!="s03c_04b.sob" or args.get("source_interval")!=[50716,51128] or location.get("source")!="OT" or location.get("scene")!="s03c_04b.sob" or location.get("step")!="r-aya-branch-04b-50716":return _bad(identity,"source_04b_control_mismatch")
 var wait:Variant=args.get("source_wait")
 if not wait is Dictionary or wait.get("source")!="OT" or wait.get("scene")!="s03c_04b.sob" or wait.get("pc")!=50676 or wait.get("guard_pc")!=50700 or wait.get("result")!="normal_success" or wait.get("epoch")!=location.get("epoch") or wait.get("visit")!=location.get("visit_id"):return _bad(identity,"source_04b_previous_wait_unproved")
 var flags:Variant=args.get("source_flags")
 if not flags is Dictionary:return _bad(identity,"source_04b_flags_unbound")
 for k:String in ["905","914","915"]:
  if not flags.get(k) is int:return _bad(identity,"source_04b_flags_unbound")
 var rows:Variant=program.get("commands")
 if not rows is Array or rows.size()!=PCS.size():return _bad(identity,"source_04b_program_invalid")
 for i:int in range(PCS.size()):
  if int(rows[i].get("pc",-1))!=PCS[i]:return _bad(identity,"source_04b_program_order_invalid")
 # Raw helpers all have original G905 restoration gate; 50932 additionally
 # has direct scene branch before G783 write. No fake presentation in seek.
 if flags["905"]!=0:
  return identity.merged({"ok":true,"state":"ended","status":"ended","did_start":true,"released":true,"source_04b_receipt_schema":"ot-04b-source-receipt/1","source_04b_guard_skipped":true,"source_04b_pcs":PCS,"source_04b_skip_cues":SUPPRESS,"source_04b_writes":[]})
 var ctx:=audio_context(provider,flags)
 if not ctx.get("sound_enabled") is bool or not ctx.get("skip_held") is bool or ctx.get("reference_mode")!="reference_approximate" or not (ctx.get("base_volume_db") is float or ctx.get("base_volume_db") is int):return _bad(identity,"source_04b_audio_options_unbound")
 if not ctx.get("effects_reference") is Dictionary:return _bad(identity,"source_04b_visual_options_unbound")
 if not host._source_ui.attached():return _bad(identity,"source_04b_textbox_unbound")
 # Preflight all original selected objects before the first stage task.
 rows=rows.duplicate(true)
 if Pictures.enabled(host._catalog):
  for command:Dictionary in rows:
   if command.kind!="stage":continue
   for op:Dictionary in command.row.operations:
    var approved:=Pictures.bind_operation(host._catalog,location.scene,command.row.origin_site,op)
    if not approved.ok:return _bad(identity,approved.status).merged({"picture":approved})
    op.bindings=approved.bindings
    for asset:Dictionary in op.bindings.values():
     if host._catalog.texture(asset)==null:return _bad(identity,"source_04b_image_unavailable")
 for asset:Dictionary in program.assets.values():
  if Pictures.enabled(host._catalog) and asset.path.ends_with(".png"):continue
  var path:String=host._catalog.physical_path(asset.path)
  if path.is_empty() or FastArt.source_sha(path)!=asset.sha256:return _bad(identity,"source_04b_media_unavailable")
  if asset.path.ends_with(".png"):
   if host._catalog.texture({"files":{"main":asset.path}})==null:return _bad(identity,"source_04b_image_unavailable")
  elif host._catalog.audio(asset.path)==null:return _bad(identity,"source_04b_sound_unavailable")
 var generation:int=host._generation
 var receipts:Array=[]
 for item:Dictionary in rows:
  var receipt:Dictionary={}
  var ref:Dictionary=location.duplicate(true)
  match item.kind:
   "ui":
    receipt=await host._source_ui.run(host,int(item.helper),item.raw_stack,flags,provider)
   "stage":
    ref.step=item.row.id
    receipt=await host._stage.apply_ot_approx(item.row,host._catalog,host._source_effect_location(ref,provider),flags)
    if receipt.get("status")!="ot_stage_approx_complete":return _bad(identity,"source_04b_stage_unavailable:"+str(receipt.get("reason","")))
   "bgm_stop":
    ref.step=item.action.id
    receipt=await host._execute(ref,item.action,provider)
   "se":
    ref.step=item.action.id
    # Optional extra SE augmentation mode is not the source-service audio
    # setting. Derive source options only from actual configured Player.
    var live=func()->Dictionary:return audio_context(provider,flags)
    receipt=await host._execute(ref,item.action,live)
   _:
    return _bad(identity,"source_04b_operation_unknown")
  if not receipt.get("ok",false):return _bad(identity,"source_04b_action_failed:"+str(receipt.get("status","")))
  if generation!=host._generation:return _bad(identity,"superseded")
  receipts.append({"pc":int(item.pc),"status":receipt.get("status"),"receipt":receipt})
 return identity.merged({"ok":true,"state":"ended","status":"ended","did_start":true,"released":true,"source_04b_receipt_schema":"ot-04b-source-receipt/1","source_04b_guard_skipped":false,"source_04b_pcs":PCS,"source_04b_skip_cues":SUPPRESS,"source_04b_writes":[{"pc":50896,"flag":783,"value":0}],"source_04b_receipts":receipts,"source_04b_tail_owner":tail_owner(host,location)})
