extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
const FastArt := preload("res://fast/art.gd")
## Exact original source-site visual projection, independent of native R
## page ownership. No source flag or formal dispatch admission is generated.
const FILE="presentation-otr-06a-haze-preview-v1.json"
const SHA="65e731fa5c29bcb4c09ec6cb80b7df9bcde2e435ab01bf1b3f932858eb700de0"
const ShaderCode=preload("res://formal/otr_06a_haze_preview.gdshader")
const AudioSettings=preload("res://formal/otr_audio_reference_context.gd")
const AudioAdmission=preload("res://formal/otr_audio_admission.gd")
const Preview=preload("res://formal/otr_effect_preview.gd")
const SCENE="s03c_06a.tob"
const ENTRY="g08:otr_s03c_06a:stage[0]"
const EXIT="g08:otr_s03c_06a:stage[1]"
const BGM="g08:otr_s03c_06a:bgm[0]"
const AUDIO_ID="otr-source:s03c_06a.tob:2352"
const AUDIO_SITE_SHA="8651e2ec501029e3576abd0b21239825a143c2fd14ed6a3f149a4e07e86cf9d8"
class ClockNode extends Node:
 var receiver:Callable
 func _process(delta:float)->void:
  if receiver.is_valid():receiver.call(delta)
var program:Dictionary={}
var owner:Dictionary={}
var deferred_bgm:Dictionary={}
var host
var material:ShaderMaterial
var draw_node:TextureRect
var clock_node:ClockNode
var _haze_rows := preload("res://formal/otr_06a_haze_rows.gd").new()
var source_elapsed_ms:=0.0
var phase_index:=0
var strength_word:=0
var last_reason:=""
func _same(a:Variant,b:Variant)->bool:
 if (a is int or a is float)and(b is int or b is float):return is_finite(float(a))and is_finite(float(b))and float(a)==float(b)
 if a is Dictionary and b is Dictionary:
  if a.size()!=b.size():return false
  for k:Variant in a:
   if not b.has(k)or not _same(a[k],b[k]):return false
  return true
 if a is Array and b is Array:
  if a.size()!=b.size():return false
  for i:int in a.size():
   if not _same(a[i],b[i]):return false
  return true
 return a==b
func _hash(b:PackedByteArray)->String:
 var h=HashingContext.new();h.start(HashingContext.HASH_SHA256);h.update(b);return h.finish().hex_encode()
func configure(root:String)->bool:
 program={};var p:=root.path_join(FILE);var raw:=root.path_join("otr-donors").path_join(SCENE)
 if not FastArt.exists(p):return true
 if FastArt.source_sha(p)!=SHA:return false
 var q:Variant=JSON.parse_string(FastArchive.get_file_as_string(p))
 if not q is Dictionary or q.get("schema")!="otr-06a-entry-haze-target-preview/1"or q.get("scene")!=SCENE or not FastArt.exists(raw)or FastArt.source_sha(raw)!=q.get("source_sha256"):return false
 var b:=FastArchive.get_file_as_bytes(raw)
 if _hash(b.slice(2159,2352))!=q.source_paths.entry_raw_sha256 or _hash(b.slice(2825,2884))!=q.source_paths.stop_raw_sha256 or not _same(q.source_haze_recipe.raw_words,[1,0,400,3000,1,null,1000,1000,null]):return false
 var aud:Dictionary=q.get("entry_audio_source_row",{})
 if aud.get("id")!=AUDIO_ID or aud.get("origin_site",{}).get("sha256")!=AUDIO_SITE_SHA or _hash(b.slice(2352,2377))!=AUDIO_SITE_SHA or not _same(aud.get("source_operand_values"),[53,null,1]):return false
 var m:Variant=JSON.parse_string(FastArchive.get_file_as_string(root.path_join("执行稿/r07/manifest.json")))
 if not m is Dictionary:return false
 var scene_ok:=false
 for x:Dictionary in m.scenes:
  if x.get("source")=="OTR"and x.get("scene")==SCENE and x.get("sha256")==q.scene_sha256:scene_ok=true;break
 if not scene_ok:return false
 program=q;return true
func _fallback(reason:String)->Dictionary:last_reason=reason;return {"applied":false,"reason":reason}
func _scope(location:Dictionary,action:Dictionary,mode:String)->bool:
 if program.is_empty()or location.get("source")!="OTR"or location.get("scene")!=SCENE:return false
 var q:Dictionary=action.get("otr_06a_haze_preview_context",{});var p:Dictionary=program.legacy_start_pin if mode=="entry"else program.legacy_bgm_pin if mode=="bgm"else program.legacy_stop_anchor_pin
 if location.get("step")!=p.id or q.get("schema")!="otr-06a-haze-fresh-owner/1"or q.get("mode")!=mode or q.get("source")!="OTR"or q.get("scene")!=SCENE or q.get("epoch")!=location.get("epoch")or q.get("visit_id")!=location.get("visit_id")or not q.get("source_owner")is String or q.source_owner.is_empty()or q.get("normal_G734")!=0:return false
 if mode=="exit"and q.get("manual_predecessor")!="line-8":return false
 for k:String in ["id","kind","command","wait","priority","origin","args","media"]:
  if not _same(action.get(k),p.get(k)):return false
 return true
func _settings(provider:Variant)->Dictionary:
 var q:Variant=provider.call()if provider is Callable and provider.is_valid()else provider
 if not q is Dictionary or q.get("otr_06a_haze_target_preview_enabled")!=true:return {}
 var c:Dictionary=q.get("effects_reference",{})
 if c.get("reference_mode")!="reference_normal"or c.get("H9_0_13")!=0 or not c.get("effects_enabled")is bool or not c.get("H564_held")is bool:return {}
 return c
func _media_ready()->bool:
 var asset:Dictionary=program.source_asset;var f:String=asset.files.main;var p:String=host._catalog.physical_path(f)
 return not p.is_empty()and FastArt.source_sha(p)==program.source_media_sha256 and host._catalog.texture(asset)!=null
func _sample(delta:float)->void:
 if owner.is_empty()or not is_instance_valid(host)or host._generation!=owner.generation or not is_instance_valid(draw_node)or draw_node.material!=material or draw_node.texture==null:
  retire("target_haze_actual_owner_lost");return
 if host._stage._paused:return
 source_elapsed_ms+=maxf(delta,0.0)*1000.0
 phase_index=floori(source_elapsed_ms*400.0/3000.0)
 strength_word=floori(512.0*clampf(source_elapsed_ms/1000.0,0.0,1.0))
 material.set_shader_parameter("source_phase_index",float(phase_index));material.set_shader_parameter("source_strength_word",float(strength_word))
 _haze_rows.publish(material,source_elapsed_ms)
func _start_clock(node:TextureRect)->void:
 material=ShaderMaterial.new();material.shader=ShaderCode;draw_node=node;draw_node.material=material
 source_elapsed_ms=0.0;phase_index=0;strength_word=0
 material.set_shader_parameter("source_phase_index",0.0);material.set_shader_parameter("source_strength_word",0.0)
 _haze_rows.publish(material,0.0)
 clock_node=ClockNode.new();clock_node.name="OTR06ASourceHazeClock";clock_node.receiver=_sample;host._stage.add_child(clock_node)
func retire(reason:String="target_haze_retired")->void:
 if is_instance_valid(draw_node)and draw_node.material==material:draw_node.material=null
 if is_instance_valid(clock_node):clock_node.receiver=Callable();clock_node.queue_free()
 clock_node=null;draw_node=null;material=null;owner={};last_reason=reason
func _same_visit(loc:Dictionary)->bool:
 return not owner.is_empty()and loc.get("source")=="OTR"and loc.get("scene")==SCENE and loc.get("epoch")==owner.epoch and loc.get("visit_id")==owner.visit_id
func before_action(loc:Dictionary,action:Dictionary)->void:
 if owner.is_empty():return
 if not _same_visit(loc):retire("target_haze_visit_changed");return
 var cmd:String=action.get("command","")
 if action.get("id")==EXIT and cmd=="audio.se_play":return
 if action.has("actions")or cmd.begins_with("stage.")or cmd.begins_with("background.")or cmd.begins_with("transition.")or cmd.begins_with("movie.")or cmd in ["otr.stage_span","control.service","video.play"]:retire("target_haze_unmapped_visual_owner_changed")
func on_line(loc:Dictionary)->void:
 if not deferred_bgm.is_empty():
  if loc.get("source")=="OTR"and loc.get("scene")==SCENE and loc.get("epoch")==deferred_bgm.loc.epoch and loc.get("visit_id")==deferred_bgm.loc.visit_id:
   _play_deferred_legacy.call_deferred("source_entry_manual_line_before_expected_stage")
  else:deferred_bgm={}
 if not owner.is_empty()and not _same_visit(loc):retire("target_haze_visit_changed")
func _restore_failure(snapshot:Dictionary,reason:String,generation:int)->Dictionary:
 retire(reason)
 if is_instance_valid(host)and host._generation==generation:
  host._stage.clear();host._stage.restore(snapshot,host._catalog)
 return _fallback(reason)
func run_entry(h,loc:Dictionary,action:Dictionary,provider:Variant)->Dictionary:
 if action.get("id")!=ENTRY:return {}
 if not _scope(loc,action,"entry"):return _fallback("target_haze_fresh_entry_unverified")
 var effects:=_settings(provider)
 if effects.is_empty():return _fallback("target_haze_explicit_reference_setting_unbound")
 host=h
 if not Preview.new(host._stage)._stage_ready()or not _media_ready()or not owner.is_empty():return _fallback("target_haze_actual_stage_or_media_unverified")
 var stage=host._stage;var generation:int=host._generation;var before:Dictionary=stage.snapshot();var args:Dictionary={"canvas":[800,600],"rect":[0,0,800,600]}
 # Source 2159+2183 independent physical current black and all actor clear.
 var q:Dictionary=await stage.apply("stage.background",args,{"solid_color":0},host._catalog,false)
 if not q.ok:return _restore_failure(before,"target_haze_black_source_projection_failed",generation)
 q=await stage.apply("stage.sprite_remove",{"all":true},{},host._catalog,false)
 if not q.ok:return _restore_failure(before,"target_haze_actor_clear_projection_failed",generation)
 # Source 2206/2241 prepare EF05C and independent empty spare; native spare
 # is not persisted by this product-only visual projection.
 q=await stage.apply("background.prepare",args,program.source_asset,host._catalog,false)
 if not q.ok:return _restore_failure(before,"target_haze_exact_background_prepare_failed",generation)
 owner={"source":"OTR","scene":SCENE,"epoch":loc.epoch,"visit_id":loc.visit_id,"source_owner":action.otr_06a_haze_preview_context.source_owner,"generation":generation,"effect_enabled":effects.effects_enabled}
 q=await stage.apply("transition.cross",{"duration_ms":0 if effects.H564_held else 2000},{},host._catalog,false)
 if not q.ok:return _restore_failure(before,"target_haze_source_cross_registration_failed",generation)
 if effects.effects_enabled:_start_clock(stage._background)
 await stage.wait_transition()
 if host._generation!=generation or owner.is_empty() or stage.snapshot().get("background",{}).get("asset",{}).get("files",{}).get("main")!=program.source_asset.files.main or not stage.snapshot().get("layers",{}).is_empty():return _restore_failure(before,"target_haze_actual_entry_endpoint_unverified",generation)
 return {"ok":true,"applied":true,"status":"otr_06a_target_haze_entry_preview_complete","source_pcs_preview":[2159,2183,2206,2241,2263,2317,2335],"source_transport":"target_visual_only","active_haze":effects.effects_enabled,"source_phase_index":phase_index,"source_strength_word":strength_word,"actual_bg_file":program.source_asset.files.main,"formal_source_admission":false,"native_page_custody":false,"source_cross_duration_ms":0 if effects.H564_held else 2000,"source_cross_actual_wait_complete":true,"legacy_row_retired":false}
func run_exit_after_actual_se(h,loc:Dictionary,action:Dictionary,prior:Dictionary,provider:Variant)->Dictionary:
 if action.get("id")!=EXIT:return {}
 if not _same_visit(loc)or not _scope(loc,action,"exit")or host!=h or owner.source_owner!=action.otr_06a_haze_preview_context.source_owner or prior.get("ok")!=true or prior.get("status")not in ["submitted","muted"]:
  if not owner.is_empty():retire("target_haze_stop_receipt_unverified")
  return _fallback("target_haze_actual_stop_source_owner_or_SE_unverified")
 var settings:=_settings(provider)
 if settings.is_empty():retire("target_haze_stop_explicit_setting_changed");return _fallback(last_reason)
 var stage=host._stage;var generation:int=host._generation;var before:Dictionary=stage.snapshot();var old_texture:Texture2D=stage._background.texture
 if before.get("background",{}).get("asset",{}).get("files",{}).get("main")!=program.source_asset.files.main or (owner.effect_enabled and (stage._background.material!=material or draw_node!=stage._background)):retire("target_haze_actual_old_background_changed");return _fallback(last_reason)
 # Original 2825 white fade, source old haze moves to the now outgoing
 # physical display. Retain actual shader on the old target texture until
 # original 2843 wait returns; then original force-stop2860.
 var args:Dictionary={"canvas":[800,600],"rect":[0,0,800,600]}
 # Generic background.prepare only accepts file-backed textures. Use the
 # actual Stage solid decoder and its target pending buffer; this is not
 # native R spare authority.
 var white:Dictionary={"solid_color":16777215}
 if stage._background_texture(white,host._catalog)==null:return _restore_failure(before,"target_haze_white_prepare_failed",generation)
 stage._pending_background={"asset":white,"args":args}
 var q:Dictionary=await stage.apply("transition.cross",{"duration_ms":0 if settings.H564_held else 1000},{},host._catalog,false)
 if not q.ok:return _restore_failure(before,"target_haze_white_cross_registration_failed",generation)
 if owner.effect_enabled:
  if stage._background.material==material:stage._background.material=null
  if not settings.H564_held and stage._previous.texture==old_texture:
   draw_node=stage._previous;draw_node.material=material
  else:
   if is_instance_valid(clock_node):clock_node.receiver=Callable()
   draw_node=null
 await stage.wait_transition()
 var last_phase:=phase_index;var last_strength:=strength_word
 q=await stage.apply("stage.sprite_remove",{"all":true},{},host._catalog,false)
 var snap:Dictionary=stage.snapshot()
 if host._generation!=generation or not q.ok or int(snap.get("background",{}).get("asset",{}).get("solid_color",-1))!=16777215 or not snap.get("layers",{}).is_empty():return _restore_failure(before,"target_haze_actual_white_endpoint_unverified",generation)
 retire("source_force_stop_2860_target_projection")
 return {"ok":true,"applied":true,"status":"otr_06a_target_haze_exit_preview_complete","source_pcs_preview":[2825,2843,2860],"actual_white_endpoint":true,"actual_haze_stopped":not is_instance_valid(clock_node),"last_source_phase_index":last_phase,"last_source_strength":last_strength,"source_stop_logical_group":1,"formal_source_admission":false,"native_page_custody":false}

func _entry_audio_live(provider:Variant,context:Dictionary)->bool:
 var q:Variant=provider.call()if provider is Callable and provider.is_valid()else provider
 if not q is Dictionary:return false
 var a:Dictionary=q.get("otr_audio_settings",{});var live:Dictionary=q.get("otr_source_audio_live",{})
 return AudioSettings.new().configure(a)and live.get("epoch")==context.get("epoch")and live.get("visit_id")==context.get("visit_id")and live.get("source_owner")==context.get("source_owner")and live.get("source_pc")==2352 and live.get("pump_alive")==true
func _audio_source_context(action:Dictionary,loc:Dictionary)->Dictionary:
 var c:Dictionary=action.get("otr_06a_entry_audio_context",{})
 if c.get("schema")!="otr-source-audio-context/1"or c.get("source")!="OTR"or c.get("scene")!=SCENE or c.get("epoch")!=loc.get("epoch")or c.get("visit_id")!=loc.get("visit_id")or c.get("source_owner")!=action.get("otr_06a_haze_preview_context",{}).get("source_owner")or c.get("source_owner_admitted")!=true or c.get("source_pc")!=2352 or c.get("record_sha256")!=AUDIO_SITE_SHA:return {}
 return c
func _audio_preflight(h)->bool:
 var row:Dictionary=h._otr_audio_bridge.runtime.program.lookup(AUDIO_ID)
 if row.is_empty()or not _same(row,program.entry_audio_source_row):return false
 for a:Dictionary in row.media:
  var p:String=h._catalog.physical_path(a.path)
  if p.is_empty()or FastArt.source_sha(p)!=a.sha256 or h._catalog.audio(a.path)==null:return false
 return true
func defer_exact_legacy_bgm(h,loc:Dictionary,action:Dictionary,wanted:Dictionary,native:bool,provider:Variant)->Dictionary:
 if action.get("id")!=BGM:return {}
 if not deferred_bgm.is_empty()or not _scope(loc,action,"bgm"):return {}
 var fx:=_settings(provider);var c:=_audio_source_context(action,loc)
 if fx.is_empty()or fx.H564_held or c.is_empty()or not _entry_audio_live(provider,c):return {}
 host=h
 if not Preview.new(h._stage)._stage_ready()or not _media_ready()or not _audio_preflight(h):return {}
 # Real old alias admission; this receipt explicitly reports deferred, not
 # playback/native completion. Only the immediate next exact stage action
 # may consume it after actual source cross wait, else play real old track.
 deferred_bgm={"loc":loc.duplicate(true),"action":action.duplicate(true),"wanted":wanted.duplicate(true),"native":native,"generation":h._generation,"source_owner":c.source_owner,"context":c.duplicate(true)}
 return {"ok":true,"status":"otr_06a_target_legacy_bgm_deferred","legacy_id":BGM,"did_start":false,"source_native_completed":false,"legacy_fallback_pending":true}
func _play_deferred_legacy(reason:String)->Dictionary:
 if deferred_bgm.is_empty():return {}
 var p:=deferred_bgm;deferred_bgm={}
 if not is_instance_valid(host)or p.generation!=host._generation:return {"status":"otr_06a_legacy_audio_retired_with_generation","reason":reason}
 AudioAdmission.legacy_handoff(host._otr_audio_bridge,host,"bgm")
 var q:Dictionary=await host._play_audio(p.loc,p.action,p.wanted,p.native)
 return {"status":"otr_06a_legacy_audio_fallback_actual","reason":reason,"actual_legacy_receipt":q,"legacy_id":BGM,"source_native_completed":false}
func flush_if_foreign(loc:Dictionary,action:Dictionary)->Dictionary:
 if deferred_bgm.is_empty():return {}
 if loc.get("source")!="OTR"or loc.get("scene")!=SCENE or loc.get("epoch")!=deferred_bgm.loc.epoch or loc.get("visit_id")!=deferred_bgm.loc.visit_id:
  deferred_bgm={};return {"status":"otr_06a_legacy_audio_retired_with_source_visit"}
 if action.get("id")==ENTRY:return {}
 return await _play_deferred_legacy("source_entry_expected_immediate_stage_anchor_not_reached")
func finish_entry_audio(h,loc:Dictionary,action:Dictionary,visual:Dictionary,provider:Variant)->Dictionary:
 if deferred_bgm.is_empty():return {}
 if visual.get("status")!="otr_06a_target_haze_entry_preview_complete"or visual.get("source_cross_duration_ms")!=2000 or visual.get("source_cross_actual_wait_complete")!=true:
  return await _play_deferred_legacy("source_entry_actual_full_cross_wait_unverified")
 var c:=_audio_source_context(action,loc)
 if c.is_empty()or c.source_owner!=deferred_bgm.source_owner or deferred_bgm.loc.epoch!=loc.get("epoch")or deferred_bgm.loc.visit_id!=loc.get("visit_id")or deferred_bgm.generation!=h._generation or not _entry_audio_live(provider,c)or not _audio_preflight(h):
  return await _play_deferred_legacy("source_entry_actual_BGM_owner_or_setting_unverified")
 var row:Dictionary=program.entry_audio_source_row
 var a:Dictionary={"kind":"action","command":"otr.source_audio","id":AUDIO_ID,"wait":"none","args":{"program_id":AUDIO_ID},"verified_source_cue":true,"origin":{"system":"original_source","locator":SCENE,"source_sha256":row.source_sha256,"site":row.origin_site},"otr_source_audio_context":c}
 var where:Dictionary={"source":"OTR","scene":SCENE,"step":AUDIO_ID,"epoch":loc.epoch,"visit_id":loc.visit_id}
 var q:Dictionary=await AudioAdmission.run(h._otr_audio_bridge,h,where,a,provider)
 if q.get("status")not in ["otr_bgm_playing","otr_bgm_config_denied"]or q.get("program_id")!=AUDIO_ID or q.get("source_pc")!=2352 or q.get("track")!=53 or q.get("source_owner")!=c.source_owner:
  return await _play_deferred_legacy("source_entry_exact_BGM53_actual_dispatch_failed:"+str(q.get("status")))
 deferred_bgm={}
 return {"status":"otr_06a_source_BGM53_after_actual_cross","actual_source_audio_receipt":q,"source_pc":2352,"actual_original_cross_wait_ms":2000,"old_legacy_bgm_never_started":true,"native_visual_owner":false}
func clear_all()->void:
 deferred_bgm={};retire("target_haze_source_retired")
