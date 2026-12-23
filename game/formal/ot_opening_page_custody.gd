extends RefCounted
## Isolated reference realization of native OP terminal F117456(0,0)/(1,0).
## No generic entry reset or old bookmark inference. Source proof is separate.
const OP_SHA="55deed6d868e0dc4064da2956e089b95fc76c0bfd9c1b3abe3ef0de6f07fd444"
const STEP="OT:s00_00.sob@SOB_CODE:756:opening_movie"
static func _fallback(reason:String)->Dictionary:
 return {"ok":true,"status":"ot_opening_page_custody_baseline_unadmitted","state":"not_started","did_start":false,"released":true,"source_custody_completed":false,"reason":reason}
static func _settled_background(entry:Dictionary)->bool:
 if entry.is_empty():return true
 var args:Dictionary=entry.get("args",{})
 for k in ["source_haze","source_noise","ot_bg_effects","ot_approx_bg_effects"]:
  if args.has(k):return false
 return true
static func install(stage,catalog,location:Dictionary,args:Dictionary)->Dictionary:
 var epoch:Variant=location.get("epoch");var visit:Variant=location.get("visit_id")
 if location.get("source")!="OT" or location.get("scene")!="s00_00.sob" or location.get("step")!=STEP or not epoch is String or epoch.is_empty() or visit!="1" or args.get("source")!="OT" or args.get("scene")!="s00_00.sob" or args.get("fresh_main_epoch")!=epoch or args.get("fresh_visit_id")!=visit or args.get("source_op_sha256")!=OP_SHA or args.get("terminal_source_pcs")!=[16968,17008] or args.get("movie_return_reason")!="setting_off":
  return _fallback("opening_custody_source_pin_mismatch")
 var opening_id:String="%s/%s/%s/ot-animated-opening"%[epoch,visit,STEP]
 if args.get("opening_operation_id")!=opening_id:return _fallback("opening_custody_child_operation_mismatch")
 if stage==null or not stage.is_inside_tree() or stage._paused or not stage._ot_visual_scope.is_empty() or (stage._ot_approx_host!=null and stage._ot_approx_host.active()) or not stage._sprite_nodes.is_empty() or not stage._sprite_data.is_empty() or stage._layers.get_child_count()!=0 or not stage._eye_asset.is_empty() or not stage._previous_data.is_empty() or not stage._pending_background.is_empty() or not _settled_background(stage._background_data):
  return _fallback("opening_custody_live_stage_not_clean")
 for tween:Tween in stage._tweens.values():
  if tween!=null and tween.is_valid():return _fallback("opening_custody_live_stage_task")
 var chapter=stage._chapter_visual()
 var before:Dictionary=chapter.snapshot()
 if not before.get("prior",{}).is_empty() or not before.get("transition",{}).is_empty() or not before.get("quake",{}).is_empty() or not before.get("layouts",{}).is_empty() or not before.get("pending",{}).get("layers",{}).is_empty() or not before.get("pending",{}).get("layouts",{}).is_empty() or not _settled_background(before.get("pending",{}).get("background",{})):
  return _fallback("opening_custody_chapter01_live_owner_unsettled")
 # The original terminal calls directly replace both normal background
 # pages with color0, no visual transition. Actual target ordinary
 # actor/layer state is empty; never clear unproved unrelated actors.
 if not stage._set_background({"solid_color":0},{"canvas":[800,600],"rect":[0,0,800,600]},catalog):
  return {"ok":false,"status":"opening_custody_black_install_failed"}
 chapter._pending=chapter._capture()
 stage._fade.color=Color(0,0,0,0)
 stage._ot_visual_scope={"source":"OT","scene":"s00_00.sob","visit_id":visit}
 var front:Dictionary=stage._background_data.duplicate(true)
 var spare:Dictionary=chapter._pending.duplicate(true)
 if front.get("asset",{}).get("solid_color")!=0 or spare.get("background",{}).get("asset",{}).get("solid_color")!=0 or not spare.get("layers",{}).is_empty():
  return {"ok":false,"status":"opening_custody_black_readback_failed"}
 return {"ok":true,"status":"ot_opening_page_custody_complete","state":"ended","did_start":true,"released":true,"source_custody_completed":true,"fidelity":"source_terminal_solid_color_reference_state","terminal_source_pcs":[16968,17008],"stage_instance":stage.get_instance_id(),"source_scope":stage._ot_visual_scope.duplicate(true),"front":front,"spare":spare}
