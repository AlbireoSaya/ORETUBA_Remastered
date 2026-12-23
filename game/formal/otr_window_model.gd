extends RefCounted
## Native OTR 114/115 actual widget owner and clock. This source-specific
## candidate keeps the product navigation toolbar independent of absent
## original native shortcut widgets. No text/choice control altered.
var ui
var pending:Dictionary={}
var generation:=0
var owner:Dictionary={}
func attach(widget_owner)->bool:
 if widget_owner==null or not widget_owner.attached():return false
 ui=widget_owner;return true
func _same_owner(ctx:Dictionary)->bool:
 return not owner.is_empty()and ctx.get("source")=="OTR"and ctx.get("epoch")==owner.epoch and ctx.get("visit_id")==owner.visit_id and ctx.get("scene")==owner.scene and ctx.get("source_owner")==owner.source_owner
func bind_owner(ctx:Dictionary)->bool:
 if ui==null or not ui.attached()or not pending.is_empty()or ctx.get("source")!="OTR"or ctx.get("verified_actual_source_owner")!=true:return false
 for k:String in ["epoch","visit_id","scene","source_owner"]:
  if not ctx.get(k)is String or ctx[k].is_empty():return false
 owner=ctx.duplicate(true);return true
func _bad(reason:String)->Dictionary:return {"ok":false,"status":reason}
func _ok(status:String,d:Dictionary={})->Dictionary:return {"ok":true,"status":status,"fidelity":"source visibility and clock exact, target widget projection approximate"}.merged(d,true)
func _alpha(a:int)->void:
 ui.dialogue.modulate.a=float(clampi(a,0,255))/255.0
 if is_instance_valid(ui.shortcuts):ui.shortcuts.modulate.a=ui.dialogue.modulate.a
func _hide()->void:
 ui.dialogue.hide();ui.nameplate.hide()
 if ui.choice_active:ui.choice.hide()
 if is_instance_valid(ui.shortcuts):ui.shortcuts.hide()
func _word(x:Variant,v:int)->bool:
 return (x is int or x is float)and is_finite(float(x))and float(x)==float(v)
func begin(row:Dictionary,ctx:Dictionary)->Dictionary:
 if not _same_owner(ctx)or ctx.get("verified_actual_source_cursor")!=true or ctx.get("source_pc")!=row.get("origin_site",{}).get("start")or row.get("scene")!=ctx.scene or ui==null or not ui.attached()or not pending.is_empty():return _bad("otr_window_actual_source_owner_or_cursor_unverified")
 var native:String=row.get("origin_site",{}).get("native","");var raw:Variant=row.get("source_operand_values")
 if not raw is Array:return _bad("otr_window_raw_source_args_unverified")
 if native=="op115"and raw.size()==1 and _word(raw[0],0):_hide();return _ok("otr_window_immediate_complete",{"source_pc":ctx.source_pc,"native":native})
 if native!="op114"or raw.size()!=3 or not _word(raw[0],0)or not _word(raw[2],1)or (raw[1]!=null and not _word(raw[1],1000)):return _bad("otr_window_native_op_unmapped")
 var settings:Dictionary=ctx.get("source_settings",{})
 if not settings.get("source_skip_latched")is bool or not settings.get("pump_ok")is bool:return _bad("otr_window_source_setting_or_pump_unknown")
 if not settings.pump_ok:return _bad("otr_window_source_pump_stopped")
 if settings.source_skip_latched:_hide();_alpha(255);return _ok("otr_window_fade_complete",{"source_pc":ctx.source_pc,"native":native,"source_skip":true})
 # Fade-out existing visibility, not a new show. Native endpoint alpha=0
 # can be drawn while the old objects remain visible until pump succeeds.
 pending={"row":row.duplicate(true),"elapsed_ms":0.0,"duration_ms":300 if raw[1]==null else int(raw[1]),"endpoint_drawn":false,"text":ui.message.text}
 _alpha(255);return _ok("otr_window_fade_pending")
func tick(delta_ms:float,ctx:Dictionary)->Dictionary:
 if pending.is_empty()or not _same_owner(ctx)or not is_finite(delta_ms)or delta_ms<0.0:return _bad("otr_window_fade_owner_or_clock_unverified")
 var settings:Dictionary=ctx.get("source_settings",{})
 if not settings.get("source_skip_latched")is bool or not settings.get("pump_ok")is bool:return _bad("otr_window_source_setting_or_pump_unknown")
 if ui.message.text!=pending.text:return _bad("otr_window_text_owner_changed")
 if pending.endpoint_drawn:
  if not settings.pump_ok:return _bad("otr_window_source_pump_stopped_at_endpoint")
  var row:Dictionary=pending.row;pending={};_hide();_alpha(255);return _ok("otr_window_fade_complete",{"source_pc":row.origin_site.start,"native":"op114"})
 if not settings.pump_ok:return _bad("otr_window_source_pump_stopped")
 pending.elapsed_ms=float(pending.duration_ms) if settings.source_skip_latched else minf(float(pending.duration_ms),float(pending.elapsed_ms)+delta_ms)
 var t:=float(pending.elapsed_ms)/float(pending.duration_ms);_alpha(int(255.0*(1.0-t)));pending.endpoint_drawn=t>=1.0
 return _ok("otr_window_fade_pending",{"alpha_word":int(255.0*(1.0-t)),"endpoint_drawn":pending.endpoint_drawn})
func retire()->void:
 generation+=1;pending={};owner={}
 if ui!=null and ui.attached():_alpha(255)
