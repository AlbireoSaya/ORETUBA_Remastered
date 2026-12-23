extends RefCounted
## Source-specific op96 owner clock. Renderer completion and source wait
## remain distinct. No use of OT flags or invented OTR setting defaults.
const Recipe=preload("res://formal/otr_effect_recipe.gd")
var active:Dictionary={}
var logical_front:Dictionary={}
var logical_spare:Dictionary={}
var visible_front:Dictionary={}
var serial:=0
var initialized:=false
func seed_from_actual_pages(front:Dictionary,spare:Dictionary,verified_live_scope:Dictionary)->bool:
 if initialized or front.is_empty()or spare.is_empty()or verified_live_scope.get("source")!="OTR"or verified_live_scope.get("actual_page_custody")!=true:return false
 logical_front=front.duplicate(true);logical_spare=spare.duplicate(true);visible_front=front.duplicate(true);initialized=true;return true
func prepare_spare(actual_frame:Dictionary)->bool:
 if not initialized or not active.is_empty()or actual_frame.is_empty():return false
 logical_spare=actual_frame.duplicate(true);return true
func _completion(cause:String)->Dictionary:
 var prior:=active
 visible_front=logical_front.duplicate(true);active={}
 return {"status":"source_effect_visible_complete","owner":prior.owner,"source_pc":prior.source_pc,"cause":cause}
func begin(raw:Array,pc:int,scope:Dictionary,now_ms:int,settings:Dictionary)->Dictionary:
 var recipe:=Recipe.from_source(raw)
 if not initialized or recipe.is_empty()or pc<0 or scope.get("source")!="OTR"or scope.get("actual_source_cursor_verified")!=true or not settings.get("source_skip_latched") is bool or not settings.get("effects_enabled") is bool or now_ms<0:
  return {"ok":false,"status":"otr_effect_source_preflight_unverified"}
 # Source review old/new wave pair: settle old effect before new registration.
 # The caller must perform the actual old native completion and rebind a new
 # prepared spare before requesting replacement; never use a stale spare.
 if not active.is_empty():return {"ok":false,"status":"otr_effect_prior_owner_needs_actual_completion","owner":active.owner}
 if not settings.effects_enabled and not settings.source_skip_latched:return {"ok":false,"status":"otr_effect_disabled_setting_path_held"}
 var old_page:=logical_front;var new_page:=logical_spare
 logical_front=new_page.duplicate(true);logical_spare=old_page.duplicate(true);serial+=1
 active={"owner":serial,"source_pc":pc,"recipe":recipe,"start_ms":now_ms,"scope":scope.duplicate(true),"old_page":old_page.duplicate(true),"new_page":new_page.duplicate(true),"last_ms":now_ms}
 if settings.source_skip_latched:
  return {"ok":true,"status":"source_effect_immediate","submit_owner":serial,"completion":_completion("actual_latched_skip")}
 return {"ok":true,"status":"source_effect_registered","submit_owner":serial,"recipe":recipe,"visible_old":visible_front.duplicate(true)}
func sample(now_ms:int,scope:Dictionary)->Dictionary:
 if active.is_empty():return {"ok":true,"status":"idle"}
 if scope!=active.scope or now_ms<int(active.last_ms):return {"ok":false,"status":"otr_effect_clock_scope_or_time_invalid"}
 active.last_ms=now_ms
 var phase:=Recipe.phase_at(active.recipe,now_ms-int(active.start_ms))
 if phase>=1.0:return {"ok":true,"status":"source_effect_natural_finish","completion":_completion("natural_clock_complete")}
 return {"ok":true,"status":"source_effect_running","owner":active.owner,"phase":phase}
func wait_original(owner:int,scope:Dictionary,source_skip_latched:Variant,pump_ok:Variant,now_ms:int)->Dictionary:
 if not source_skip_latched is bool or not pump_ok is bool:return {"ok":false,"status":"otr_effect_wait_context_unknown"}
 if active.is_empty():return {"ok":true,"status":"source_effect_wait_idle"}
 if owner!=int(active.owner)or scope!=active.scope:return {"ok":false,"status":"otr_effect_wrong_wait_owner"}
 if not pump_ok:return {"ok":false,"status":"otr_effect_source_pump_stopped","owner":owner}
 if source_skip_latched:return {"ok":true,"status":"source_effect_wait_complete","completion":_completion("actual_wait_skip")}
 return sample(now_ms,scope)
