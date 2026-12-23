extends RefCounted
## OTR native two logical groups over two physical pages. Central adapter
## owns transitions; portrait model receives physical indices only. A live
## product prior is visible evidence, NOT an invented native spare frame.
var pages:Array=[]
var logical_front:=0
var logical_spare:=1
var visible_front:=0
var scope:Dictionary={}
var active_transition:Dictionary={}
var sequence:=0
var portrait
func _blank()->Dictionary:return {"background":{},"background_verified":false,"actor_bank_verified":false,"actual_old_product_frame":{}}
func _bad(reason:String)->Dictionary:return {"ok":false,"status":reason}
func _ok(status:String,d:Dictionary={})->Dictionary:return {"ok":true,"status":status}.merged(d,true)
func _init(portrait_model=null)->void:
 portrait=portrait_model;pages=[_blank(),_blank()]
func _owner(ctx:Dictionary)->bool:
 if scope.is_empty()or ctx.get("source")!="OTR":return false
 for k:String in ["epoch","visit_id","scene","source_owner"]:
  if ctx.get(k)!=scope.get(k):return false
 return ctx.get("actual_source_owner") == true
func bind_actual_visible(ctx:Dictionary,actual_front:Dictionary)->Dictionary:
 if actual_front.get("background",{}).is_empty():return _bad("otr_page_initial_custody_unverified")
 var bound:=bind_completed_front_owner(ctx)
 if not bound.ok:return bound
 pages[0].actual_old_product_frame=actual_front.duplicate(true)
 return _ok("otr_page_bound_actual_visible_product_prior",{"native_prior_source_verified":false,"native_spare_verified":false})
func bind_completed_front_owner(ctx:Dictionary)->Dictionary:
 # Raw page custody stays empty until the already completed source scene
 # is reconstructed from both its exact background and its active slots.
 if not scope.is_empty()or ctx.get("source")!="OTR"or ctx.get("actual_source_owner")!=true or portrait==null:return _bad("otr_page_initial_custody_unverified")
 for k:String in ["epoch","visit_id","scene","source_owner"]:
  if not ctx.get(k)is String or ctx[k].is_empty():return _bad("otr_page_initial_scope_unverified")
 scope=ctx.duplicate(true);pages=[_blank(),_blank()];logical_front=0;logical_spare=1;visible_front=0;active_transition={}
 return _ok("otr_page_bound_completed_front_owner",{"native_prior_source_verified":false,"native_spare_verified":false})
func physical(group:int)->int:return logical_front if group==0 else logical_spare if group==1 else -1
func _verified(page:int)->bool:return pages[page].background_verified and pages[page].actor_bank_verified
func _frame(page:int)->Dictionary:
 if _verified(page):return {"background":pages[page].background.duplicate(true),"layers":portrait.layers(page),"layouts":{}}
 var old:Dictionary=pages[page].actual_old_product_frame
 return old.duplicate(true) if not old.is_empty() else {}
func visible_frame()->Dictionary:return _frame(visible_front)
func logical_frame(group:int)->Dictionary:
 var p:=physical(group);return _frame(p)if p>=0 else {}
func _can_change(ctx:Dictionary,group:int)->bool:
 return _owner(ctx)and ctx.get("actual_source_cursor") == true and physical(group)>=0 and active_transition.is_empty()
func prepare_background(ctx:Dictionary,group:int,asset:Dictionary,args:Dictionary)->Dictionary:
 if not _can_change(ctx,group)or asset.is_empty()or args.get("canvas")!=[800,600]:return _bad("otr_page_background_scope_unverified")
 var p:=physical(group);pages[p].background={"asset":asset.duplicate(true),"args":args.duplicate(true)};pages[p].background_verified=true
 # Once partially overwritten an unknown old product page cannot stand in
 # for a native page. Full actor-bank clear/copy is separately required.
 pages[p].actual_old_product_frame={}
 return _ok("otr_page_background_prepared",{"physical_page":p,"source_page_verified":_verified(p)})
func clear_actors(ctx:Dictionary,group:int)->Dictionary:
 if not _can_change(ctx,group):return _bad("otr_page_actor_clear_scope_unverified")
 var p:=physical(group);var q:Dictionary=portrait.clear_bank(p,-1)
 if not q.get("ok",false):return _bad("otr_page_actor_clear_failed")
 pages[p].actor_bank_verified=true;pages[p].actual_old_product_frame={}
 return _ok("otr_page_all_actors_cleared",{"physical_page":p,"source_page_verified":_verified(p)})
func copy_front(ctx:Dictionary)->Dictionary:
 if not _can_change(ctx,0)or not _verified(logical_front):return _bad("otr_page_copy_front_source_custody_unverified")
 var q:Dictionary=portrait.copy_page(logical_front,logical_spare)
 if not q.get("ok",false):return _bad("otr_page_copy_actor_tasks_unsettled")
 pages[logical_spare]=pages[logical_front].duplicate(true);pages[logical_spare].actual_old_product_frame={}
 return _ok("otr_page_copy_front_complete",{"front":logical_front,"spare":logical_spare})
func copy_background_after_actor_replace(ctx:Dictionary)->Dictionary:
 if not _can_change(ctx,0)or not _verified(logical_front):return _bad("otr_page_actor_cross_front_unverified")
 # Actor copy_replace already made its own independent visual identities.
 # Copy only the background page custody, never duplicate actor objects again.
 pages[logical_spare]=pages[logical_front].duplicate(true);pages[logical_spare].actual_old_product_frame={}
 return _ok("otr_page_actor_cross_background_prepared")
func actor_physical_page(ctx:Dictionary,group:int)->int:
 # The portrait adapter must not alter an unknown bank or visual owner.
 if not _can_change(ctx,group):return -1
 var p:=physical(group);return p if pages[p].actor_bank_verified else -1
func begin_transition(ctx:Dictionary,recipe:Dictionary)->Dictionary:
 if not _can_change(ctx,1)or recipe.is_empty()or not _verified(logical_spare):return _bad("otr_page_transition_spare_custody_unverified")
 var old:=_frame(logical_front);var incoming:=_frame(logical_spare)
 if old.is_empty()or incoming.is_empty()or portrait.active_count(logical_front)>0 or portrait.active_count(logical_spare)>0:return _bad("otr_page_transition_live_frame_or_actor_tasks_unsettled")
 var p0:=logical_front;var p1:=logical_spare;logical_front=p1;logical_spare=p0;sequence+=1
 active_transition={"owner":sequence,"scope":scope.duplicate(true),"source_pc":ctx.get("source_pc"),"recipe":recipe.duplicate(true),"old_page":p0,"new_page":p1}
 return _ok("otr_page_logical_swap_registered",{"owner":sequence,"old_frame":old,"new_frame":incoming,"visible_page":visible_front,"logical_front":logical_front,"logical_spare":logical_spare})
func finish_transition(ctx:Dictionary,owner_id:int,renderer_receipt:Dictionary)->Dictionary:
 if not _owner(ctx)or active_transition.is_empty()or int(active_transition.owner)!=owner_id or renderer_receipt.get("owner")!=owner_id or renderer_receipt.get("actual_visible_commit")!=true:return _bad("otr_page_visible_swap_receipt_unverified")
 var frame:=_frame(logical_front)
 if frame.is_empty()or renderer_receipt.get("target_frame")!=frame:return _bad("otr_page_visible_frame_readback_mismatch")
 visible_front=logical_front;var source_pc:Variant=active_transition.source_pc;active_transition={}
 return _ok("otr_page_visible_swap_complete",{"owner":owner_id,"source_pc":source_pc,"visible_front":visible_front,"logical_spare":logical_spare})
func checkpoint()->Dictionary:
 # Only for current in-memory transaction rollback, never bookmark authority.
 return {"scope":scope.duplicate(true),"pages":pages.duplicate(true),"logical_front":logical_front,"logical_spare":logical_spare,"visible_front":visible_front,"sequence":sequence,"transition":active_transition.duplicate(true),"actors":portrait.snapshot()}
func rollback_checkpoint(pin:Dictionary)->bool:
 if pin.get("scope")!=scope or not pin.get("transition",{}).is_empty()or not portrait.restore(pin.get("actors",{})):return false
 pages=pin.pages.duplicate(true);logical_front=int(pin.logical_front);logical_spare=int(pin.logical_spare);visible_front=int(pin.visible_front);sequence=int(pin.sequence);active_transition={};return true
func retire()->void:
 scope={};active_transition={};pages=[_blank(),_blank()];logical_front=0;logical_spare=1;visible_front=0
