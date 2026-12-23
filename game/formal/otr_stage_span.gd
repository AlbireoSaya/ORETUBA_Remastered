extends RefCounted
const FastTables := preload("res://fast/extra.gd")
const FastArchive := preload("res://fast/archive.gd")
const FastArt := preload("res://fast/art.gd")
const D=preload("res://formal/otr_visual_dispatcher.gd")
const A=preload("res://formal/otr_portrait_model.gd")
const WindowModel=preload("res://formal/otr_window_model.gd")
const WindowProjection=preload("res://formal/otr_window_projection.gd")
const FILE:="presentation-otr-stage-spans-v1.json"
const SHA:="ff15afb77d3d3b48b2a3e8d4d0012f967a15de4643556f6d0e118d74141430ba"
var rows:Dictionary={}
var last_error:=""
func _hash(b:PackedByteArray)->String:
 var h=HashingContext.new();h.start(HashingContext.HASH_SHA256);h.update(b);return h.finish().hex_encode()
func _bad(reason:String)->bool:last_error=reason;rows={};return false
func configure(root:String)->bool:
 rows={};last_error="";var p:=root.path_join(FILE)
 if not FastArt.exists(p):return true
 if FastArt.source_sha(p)!=SHA:return _bad("otr_closed_span_program_pin_unverified")
 var v:Variant=FastTables.document(p);var m:Variant=JSON.parse_string(FastArchive.get_file_as_string(root.path_join("执行稿/r07/manifest.json")))
 if not v is Dictionary or v.get("schema")!="wingless-otr-stage-span/3"or not m is Dictionary or v.get("scene_tree_sha256")!=m.get("scene_tree_sha256")or not v.get("spans")is Array or v.spans.size()!=97:return _bad("otr_closed_span_table_unverified")
 var pins:Dictionary={}
 for s:Dictionary in m.scenes:
  if s.get("source")=="OTR":pins[s.scene]=s.sha256
 for r:Dictionary in v.spans:
  if r.get("source")!="OTR"or r.get("scene_sha256")!=pins.get(r.scene)or rows.has(r.id)or r.get("no_local_ingress")!=true or r.get("wait")!="complete":return _bad("otr_closed_span_scene_unverified")
  var path:=root.path_join("otr-donors").path_join(r.scene)
  if not FastArt.exists(path)or FastArt.source_sha(path)!=r.source_sha256:return _bad("otr_closed_span_original_donor_unavailable")
  var raw:=FastArchive.get_file_as_bytes(path);var site:Dictionary=r.origin_site;var start:=int(site.offset);var end:=int(site.end)
  if _hash(raw.slice(start,end))!=site.record_sha256:return _bad("otr_closed_span_exact_range_hash_unverified")
  var cursor:=start
  for x:Dictionary in r.source_records:
   var s:Dictionary=x.origin_site;var b:=raw.slice(int(s.start),int(s.end))
   if int(s.start)!=cursor or s.coordinate!="TOB_FILE"or _hash(b)!=s.sha256 or b.hex_encode()!=x.source_record_hex or x.get("source_condition",{}).get("kind")!="always":return _bad("otr_closed_span_source_record_unverified")
   cursor=int(s.end)
  if cursor!=end or r.source_records.size()!=int(r.exact_source_ops):return _bad("otr_closed_span_original_record_partition_invalid")
  rows[r.id]=r
 return true
func _fallback(id:String,reason:String)->Dictionary:return {"ok":true,"status":"otr_stage_span_fallback","span_id":id,"reason":reason}
func _context(location:Dictionary,action:Dictionary,r:Dictionary)->Dictionary:
 if location.get("source")!="OTR"or location.get("scene")!=r.scene or location.get("step")!=r.id or action.get("id")!=r.id or action.get("command")!="otr.stage_span"or action.get("wait")!="complete"or action.get("verified_source_cue")!=true or action.get("origin",{}).get("site")!=r.origin_site or action.get("args")!=r.args:return {}
 var q:Dictionary=action.get("otr_source_span_context",{})
 if q.get("schema") not in ["otr-fresh-owner-span/1","otr-restored-owner-span/1"]or q.get("source")!="OTR"or q.get("scene")!=r.scene or q.get("epoch")!=location.get("epoch")or q.get("visit_id")!=location.get("visit_id")or not q.get("source_owner")is String or q.source_owner.is_empty()or q.get("manual_predecessor")!=r.args.source_predecessor:return {}
 return {"source":"OTR","scene":r.scene,"epoch":location.epoch,"visit_id":location.visit_id,"source_owner":q.source_owner,"actual_source_owner":true,"actual_source_cursor":true,"source_now_ms":0,"source_entry_schema":q.schema}
func _settings(provider:Variant)->Dictionary:
 var r:Variant=provider.call() if provider is Callable and provider.is_valid()else provider
 if not r is Dictionary:return {}
 var c:Dictionary=r.get("effects_reference",{})
 # Explicit actual target Manual Reference mode, not a fabricated native
 # ctx+4F4/4F5 or original OTR settings snapshot. Normal projected source
 # durations/owner exact; actual configured modifier supplies reference skip.
 if c.get("reference_mode")!="reference_normal"or c.get("H9_0_13")!=0 or c.get("effects_enabled")!=true or not c.get("H564_held")is bool:return {}
 return {"effects_enabled":true,"source_skip_latched":bool(c.H564_held),"pump_ok":true,"source_setting_grade":"actual_target_manual_reference_projection_not_native_flags"}
func _media_ok(catalog,r:Dictionary)->bool:
 for x:Dictionary in r.source_records:
  for d:Dictionary in x.get("bindings",{}).values():
   for res:Variant in d.get("files",{}).values():
    if not res is String:return false
    var p:String=catalog.physical_path(res)
    if p.is_empty()or not FastArt.exists(p)or FastArt.source_sha(p)!=res.get_file().get_basename():return false
   if catalog.texture(d)==null:return false
 return true
func _rollback(id:String,reason:String,host,dispatcher,before:Dictionary,ui_pin:Dictionary,generation:int)->Dictionary:
 dispatcher.retire()
 if host._generation!=generation:return _fallback(id,"otr_closed_span_superseded")
 host._stage.clear();host._stage.restore(before,host._catalog)
 if not ui_pin.is_empty():WindowProjection.rollback(host._source_ui,ui_pin)
 return _fallback(id,reason).merged({"rollback_grade":"visible_stage_checkpoint_restored"if host._stage.snapshot()==before else "visible_checkpoint_restore_approximate_metadata"},true)
func run(location:Dictionary,action:Dictionary,host,provider:Variant)->Dictionary:
 var id:=str(action.get("id",""));var row:Dictionary=rows.get(id,{})
 if row.is_empty():return _fallback(id,"otr_closed_span_unbound")
 var ctx:=_context(location,action,row);var settings:=_settings(provider)
 if ctx.is_empty()or settings.is_empty():return _fallback(id,"otr_closed_span_actual_owner_or_manual_settings_unverified")
 if not _media_ok(host._catalog,row):return _fallback(id,"otr_closed_span_exact_media_unavailable")
 if row.args.get("source_ui_prefix")==true:return await _run_ui_prefix(id,row,ctx,host,provider)
 var has_ui:bool=row.args.get("source_window_visibility")==0
 if has_ui and not WindowProjection.preflight(host._source_ui):return _fallback(id,"otr_closed_span_window_owner_unverified")
 var generation:int=host._generation;var before:Dictionary=host._stage.snapshot();var dispatcher=D.new(host._stage,A.new(),host._catalog);var q:=dispatcher.bind_live_visible(ctx)
 if not q.ok:return _fallback(id,"otr_closed_span_actual_prior_stage_unsettled")
 var receipts:Array=[];var ui_pin:Dictionary={};var elapsed:=0.0
 for x:Dictionary in row.source_records:
  if host._generation!=generation:return _rollback(id,"otr_closed_span_superseded",host,dispatcher,before,ui_pin,generation)
  settings=_settings(provider)
  if settings.is_empty():return _rollback(id,"otr_closed_span_live_reference_setting_changed",host,dispatcher,before,ui_pin,generation)
  var s:Dictionary=x.origin_site;ctx.source_pc=s.start;ctx.record_sha256=s.sha256;ctx.source_now_ms=floori(elapsed);ctx.source_settings=settings
  var native:String=s.native
  if native=="op115":
   var w:=WindowProjection.begin_hide(host._source_ui)
   if not w.ok:return _rollback(id,"otr_closed_span_window_hide_failed",host,dispatcher,before,ui_pin,generation)
   if ui_pin.is_empty():ui_pin=w.checkpoint
   receipts.append({"source_pc":s.start,"native":native,"status":w.status,"fidelity":w.fidelity});continue
  # Source renderer uses the exact pinned per-record cursor and operand
  # table; lexical receipt is derived from verified actual source gap.
  var call:=x.duplicate(false);call["scene"]=row.scene
  q=dispatcher.run(call,ctx)
  if not q.get("ok",false):return _rollback(id,"otr_closed_span_source_call_failed:"+str(q.get("status","")),host,dispatcher,before,ui_pin,generation)
  if native=="op91":
   while not dispatcher.render.active.is_empty():
    await host.get_tree().process_frame
    if host._generation!=generation:return _rollback(id,"otr_closed_span_superseded",host,dispatcher,before,ui_pin,generation)
    if host._stage._paused:continue
    elapsed+=maxf(0.0,host.get_process_delta_time()*1000.0);ctx.source_now_ms=floori(elapsed);settings=_settings(provider)
    if settings.is_empty():return _rollback(id,"otr_closed_span_live_reference_setting_changed",host,dispatcher,before,ui_pin,generation)
    ctx.source_settings=settings;q=dispatcher.run(call,ctx)
    if not q.get("ok",false):return _rollback(id,"otr_closed_span_actual_wait_failed:"+str(q.get("status","")),host,dispatcher,before,ui_pin,generation)
   if dispatcher.model.visible_front!=dispatcher.model.logical_front:return _rollback(id,"otr_closed_span_wait_owner_unsettled",host,dispatcher,before,ui_pin,generation)
  receipts.append({"source_pc":s.start,"native":native,"status":q.status,"receipt":q})
 if not dispatcher.render.active.is_empty()or not dispatcher.model.active_transition.is_empty()or dispatcher.model.visible_front!=dispatcher.model.logical_front or not dispatcher.render._visible_matches(dispatcher.model.visible_frame()):return _rollback(id,"otr_closed_span_final_actual_stage_readback_failed",host,dispatcher,before,ui_pin,generation)
 if has_ui and (host._source_ui.dialogue.visible or host._source_ui.nameplate.visible or host._source_ui.message.text!=ui_pin.text):return _rollback(id,"otr_closed_span_final_window_readback_failed",host,dispatcher,before,ui_pin,generation)
 dispatcher.retire();host._stage._chapter_visual()._pending={}
 return {"ok":true,"status":"otr_stage_span_complete","span_id":id,"epoch":location.epoch,"visit_id":location.visit_id,"source_receipts":receipts,"source_entry_schema":ctx.source_entry_schema,"fidelity":row.fidelity}

func _run_ui_prefix(id:String,row:Dictionary,ctx:Dictionary,host,provider:Variant)->Dictionary:
 # Original first record only, no Stage copy, no legacy action suppression,
 # no inference of native hidden settings. Actual same-owner widget receipt.
 if row.source_records.size()!=1 or not WindowProjection.preflight(host._source_ui):return _fallback(id,"otr_window_prefix_owner_unverified")
 var x:Dictionary=row.source_records[0].duplicate(false);x["scene"]=row.scene;var native:String=x.origin_site.native
 if native not in ["op114","op115"] or not row.legacy_action_pins.is_empty():return _fallback(id,"otr_window_prefix_program_invalid")
 var ui=host._source_ui;var generation:int=host._generation;var body_text:String=ui.message.text
 var saved:Dictionary={"dialogue":ui.dialogue.visible,"nameplate":ui.nameplate.visible,"choice":ui.choice.visible,"alpha":ui.dialogue.modulate.a,"shortcut":is_instance_valid(ui.shortcuts)}
 if saved.shortcut:saved["shortcut_visible"]=ui.shortcuts.visible;saved["shortcut_alpha"]=ui.shortcuts.modulate.a
 var win=WindowModel.new();var owner:Dictionary=ctx.duplicate(true);owner["verified_actual_source_owner"]=true;owner["verified_actual_source_cursor"]=true;owner["source_pc"]=x.origin_site.start;owner["source_settings"]=_settings(provider)
 if not win.attach(ui) or not win.bind_owner(owner):return _fallback(id,"otr_window_prefix_actual_owner_unverified")
 var q:Dictionary=win.begin(x,owner)
 while q.get("ok")==true and not win.pending.is_empty():
  await host.get_tree().process_frame
  if host._generation!=generation:return _fallback(id,"otr_window_prefix_superseded")
  if host._stage._paused:continue
  owner.source_settings=_settings(provider)
  if owner.source_settings.is_empty():q={"ok":false,"status":"otr_window_prefix_reference_changed"};break
  q=win.tick(maxf(0.0,host.get_process_delta_time()*1000.0),owner)
 if host._generation!=generation:return _fallback(id,"otr_window_prefix_superseded")
 if q.get("ok")!=true or ui.message.text!=body_text or ui.dialogue.visible or ui.nameplate.visible or ui.choice.visible!=saved.choice:
  win.retire()
  if ui.attached()and ui.message.text==body_text:
   ui.dialogue.visible=saved.dialogue;ui.nameplate.visible=saved.nameplate;ui.choice.visible=saved.choice;ui.dialogue.modulate.a=saved.alpha
   if saved.shortcut and is_instance_valid(ui.shortcuts):ui.shortcuts.visible=saved.shortcut_visible;ui.shortcuts.modulate.a=saved.shortcut_alpha
  return _fallback(id,"otr_window_prefix_actual_draw_failed:"+str(q.get("status")))
 return {"ok":true,"status":"otr_stage_span_complete","span_id":id,"epoch":ctx.epoch,"visit_id":ctx.visit_id,"source_receipts":[{"source_pc":x.origin_site.start,"native":native,"status":q.status,"receipt":q}],"source_entry_schema":ctx.source_entry_schema,"fidelity":row.fidelity}
