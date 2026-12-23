extends RefCounted
const FastArt := preload("res://fast/art.gd")
## OTR source-native visual dispatcher candidate. Exact source-program rows
## must be pinned/admitted by Session; this module does not create authority.
const Pages=preload("res://formal/otr_stage_pages.gd")
const Render=preload("res://formal/otr_stage_renderer.gd")
const CameraJobs=preload("res://formal/otr_aya_camera_jobs.gd")
var stage
var portrait
var model
var render
var catalog
var camera
var last_actor_tick:=-1
var auto_tone_known:=false
var auto_tone_enabled:=false
func _init(host,actor_model,media_catalog)->void:
 stage=host;portrait=actor_model;catalog=media_catalog;model=Pages.new(portrait);render=Render.new(stage,model);camera=CameraJobs.new(stage)
func _bad(reason:String)->Dictionary:return {"ok":false,"status":reason}
func _source_ok(row:Dictionary,ctx:Dictionary)->bool:
 return ctx.get("source")=="OTR"and row.get("scene")==ctx.get("scene")and ctx.get("actual_source_owner")==true and ctx.get("actual_source_cursor")==true and ctx.get("source_pc")==row.get("origin_site",{}).get("start")and ctx.get("record_sha256")==row.get("origin_site",{}).get("sha256")and row.get("source_condition",row.get("condition",{})).get("kind")=="always"
func bind_live_visible(ctx:Dictionary)->Dictionary:
 if not render.preview._stage_ready():return _bad("otr_dispatch_initial_actual_stage_unsettled")
 return model.bind_actual_visible(ctx,stage._chapter_visual()._capture())
func _descriptor(row:Dictionary,role:String)->Dictionary:
 var key:=""
 for r:Dictionary in row.get("source_resources",row.get("resources",[])):
  if role.is_empty()or r.get("role")==role:
   if not key.is_empty():return {}
   key=r.get("asset_key","")
 var d:Dictionary=row.get("bindings",{}).get(key,{})
 if d.is_empty():return d
 var original:Variant=row.get("resolver_request")
 if (original is Dictionary and original.get("source")=="OTR" and original.get("scene")=="s03c_08c.tob"
   and original.get("site")=="s03c_08c.tob@8201" and original.get("use_id")==700484
   and original.get("asset_key")=="OTR:pic.lpk:bg44a.elg" and original.get("role")=="background_image"
   and row.get("scene")=="s03c_08c.tob" and row.get("origin_site",{}).get("start")==8201
   and key=="OTR:pic.lpk:bg44a.elg" and role=="background_image"):
  var selected:Dictionary=catalog.picture_selection(original,{"original_site_admitted":true})
  if selected.get("rendition",{}).get("binding_provider")=="r14_cross_platform_original_view":
   d=d.merged({"image_selection_request":row["resolver_request"]},true)
 if d.has("image_selection_request"):
  var request: Dictionary = d.image_selection_request
  if request!=row.get("resolver_request") or request.get("scene")!=row.scene or request.get("source")!="OTR" or request.get("asset_key")!=key or request.get("role")!=role or request.get("site")!=("%s@%d"%[row.scene,int(row.origin_site.start)]):return {}
  var selected: Dictionary=catalog.picture_selection(request,{"original_site_admitted":true})
  return d if not selected.is_empty() and catalog.picture_selection_texture(selected)!=null else {}
 var actor_request:Variant=row.get("resolver_request")
 if role=="character_image" and actor_request is Dictionary:
  var ready:Dictionary=catalog.admit_pc_portrait(d,actor_request)
  if ready.has("scoped_pc_portrait") and catalog.texture(ready)!=null:return d
 for q:Variant in d.get("files",{}).values():
  if not q is String:return {}
  var p:String=catalog.physical_path(q)
  if p.is_empty()or not FastArt.exists(p)or FastArt.source_sha(p)!=q.get_file().get_basename():return {}
 if catalog.texture(d)==null:return {}
 return d
func _background_args(d:Dictionary)->Dictionary:
 if d.has("solid_color"):return {"canvas":[800,600],"rect":[0,0,800,600]}
 var size:Variant=d.get("geometry",{}).get("native_size");var origin:Variant=d.get("geometry",{}).get("native_origin")
 # Do not invent native oversized default pan origin. Explicit original pan
 # proof may later normalize oversized media; static full canvas is exact.
 if not size is Array or size.size()!=2 or not origin is Array or origin.size()!=2 or int(size[0])!=800 or int(size[1])!=600 or int(origin[0])!=0 or int(origin[1])!=0:return {}
 return {"canvas":[800,600],"rect":[0,0,800,600]}
func _commit_visible(ctx:Dictionary)->Dictionary:
 var frame:Dictionary=model.visible_frame()
 if frame.is_empty()or not render._renderable(frame):return _bad("otr_dispatch_visible_native_page_unverified")
 var chapter=stage._chapter_visual();var before:Dictionary=stage.snapshot()
 if not chapter._frame_ready(frame,catalog)or not chapter._install(frame,catalog)or not render._visible_matches(frame):
  stage.clear();stage.restore(before,catalog);return _bad("otr_dispatch_visible_commit_failed")
 return {"ok":true,"status":"otr_dispatch_actual_visible_commit","actual_visible_commit":true}

func _close_06c_preceding_cross(row:Dictionary,ctx:Dictionary)->Dictionary:
 var claim:Variant=row.get("previous_06c_original_cross")
 var active:Dictionary=render.active
 if (not claim is Dictionary or row.scene!="s03c_06c.tob" or not _source_ok(row,ctx)
   or not model._owner(ctx) or not render._scope(ctx)):
  return _bad("otr_06c_previous_cross_owner_unverified")
 var author:Dictionary=active.get("scope",{})
 var site:Dictionary=row.origin_site
 if (site.get("native") not in ["op103","op105"] or site.get("start")!=claim.get("current_pc")
   or site.get("sha256")!=claim.get("current_sha256")
   or int(site.get("start",0))<=int(claim.get("previous_pc",-1))
   or active.get("recipe",{}).get("source_native")!="op103"
   or author.get("source_pc")!=claim.get("previous_pc")
   or author.get("record_sha256")!=claim.get("previous_sha256")):
  return _bad("otr_06c_previous_cross_record_unverified")
 # The next original cross reads the already-swapped logical current page
 # and its wrapper finishes the old visual effect before launching a new one.
 return render._finish(ctx,catalog,"original_06c_prior_cross_complete")
func _source_finished_screen_before_op(row:Dictionary,ctx:Dictionary)->Dictionary:
 var op:String=row.origin_site.native
 if op in ["op35","op36","op76","op79","op80","op81","op82","op90",
  "op93","op94","op95","op96","op98","op99","op102","op103","op105"]:
  return render._finish(ctx,catalog,"original_aya_screen_barrier")
 if op!="op73":return {}
 var pin:Dictionary=row.get("portrait_recipe",{})
 if pin.is_empty() or not render._same(pin.get("source_words"),row.source_operand_values):
  return _bad("otr_aya_screen_barrier_actor_source_unverified")
 var p:int=model.physical(int(pin.get("bank",-1)))
 if p<0 or not model.pages[p].actor_bank_verified:
  return _bad("otr_dispatch_portrait_physical_page_unverified")
 var actor:Dictionary=portrait.slot_state(p,int(pin.get("kind",-1)),int(pin.get("slot",-1)))
 if actor.is_empty():return _bad("otr_aya_screen_barrier_actor_slot_unverified")
 var path:String=pin.get("path","")
 if path.is_empty() and int(actor.visual_id)==0:
  return {"ok":true,"status":"source_empty_slot_noop","source_preserved_whole_screen":true}
 # Actual same-raster shortcut does not touch the shared transition. The
 # full pathname and old effect/actor binding are checked before declaring it.
 if (not path.is_empty() and path==actor.path and int(pin.get("placement",0)) in [-1,4294967295]
  and int(actor.effect_word)==0 and _retail_unmatched_tone(row.get("retail_unmatched_actor_tone",{}),row,path)):
  return {"ok":true,"status":"source_same_image_retained","source_preserved_whole_screen":true}
 return render._finish(ctx,catalog,"original_aya_screen_barrier_actor_mutation")
func run(row:Dictionary,ctx:Dictionary)->Dictionary:
 if not _source_ok(row,ctx)or not model._owner(ctx):return _bad("otr_dispatch_actual_source_record_unverified")
 var finished_previous:Dictionary={}
 var previous_stage:Dictionary={}
 if not render.active.is_empty() and ctx.get("aya_native_page_barrier")==true:
  if not render._scope(ctx):return _bad("otr_aya_prior_screen_scope_unverified")
  finished_previous=_source_finished_screen_before_op(row,ctx)
  if not finished_previous.is_empty():
   if not finished_previous.get("ok",false) or finished_previous.get("source_preserved_whole_screen",false):
    return finished_previous
   previous_stage=stage.snapshot()
 if not render.active.is_empty() and row.has("previous_06c_original_cross"):
  finished_previous=_close_06c_preceding_cross(row,ctx)
  if not finished_previous.get("ok",false):return finished_previous
 if not render.active.is_empty() and row.has("aya_prior_transition") and ctx.get("aya_native_route_delta")==true:
  var previous:Dictionary=row.aya_prior_transition
  var live:Dictionary=render.active.get("scope",{})
  if ((row.origin_site.native!="op103" and row.scene!="s03c_11c.tob") or not render._scope(ctx) or previous.incoming_pc!=ctx.source_pc
   or previous.incoming_sha256!=ctx.record_sha256 or previous.pc!=live.get("source_pc")
   or previous.sha256!=live.get("record_sha256") or previous.native!=render.active.recipe.get("source_native")):
   return _bad("otr_aya_actual_previous_transition_unverified")
  # New write at the admitted TOB cursor reads the already-swapped logical
  # front. Finish that still-active real provider before touching its pages.
  finished_previous=render._finish(ctx,catalog,"original_aya_next_page_started")
  if not finished_previous.get("ok",false):return finished_previous
 # A failed fresh operation must not leave a newly prepared spare/actor
 # state or invented logical owner. An older live source effect is never
 # erased merely because a later unsupported source record was encountered.
 var prior:Dictionary=model.checkpoint() if model.active_transition.is_empty()and render.active.is_empty()else {}
 var stage_before:Dictionary=stage.snapshot() if not prior.is_empty()else {}
 var prior_tone:=[auto_tone_known,auto_tone_enabled]
 var now:int=int(ctx.get("source_now_ms",-1))
 if now>=0 and camera.owns_jobs():
  var current:Dictionary=camera.advance(now,self,ctx)
  if not current.ok:return current
 var q:=_run(row,ctx)
 if now>=0 and camera.owns_jobs():camera.repaint(now,self)
 if not finished_previous.is_empty():
  q["prior_source_finish"]=finished_previous
  if not previous_stage.is_empty():q["previous_completion_stage"]=previous_stage
 if not q.get("ok",false)and not prior.is_empty():
  if not model.rollback_checkpoint(prior):return _bad("otr_dispatch_in_memory_rollback_failed")
  render.active={};render._hide();auto_tone_known=prior_tone[0];auto_tone_enabled=prior_tone[1]
  if stage.snapshot()!=stage_before:
   stage.clear();stage.restore(stage_before,catalog)
  q["model_rollback_complete"]=true
 return q
func _run(row:Dictionary,ctx:Dictionary)->Dictionary:
 if not _source_ok(row,ctx)or not model._owner(ctx):return _bad("otr_dispatch_actual_source_record_unverified")
 var n:String=row.origin_site.native;var v:Array=row.source_operand_values;var settings:Dictionary=ctx.get("source_settings",{});var now:int=int(ctx.get("source_now_ms",-1))
 var q:Dictionary
 match n:
  "op35":
   if v.size()!=2 or int(v[1])!=1:return _bad("otr_dispatch_native_prepare_group_held")
   var d:=_descriptor(row,"background_image");var a:=_background_args(d)
   if not d.is_empty() and a.is_empty():
    var viewport:Dictionary=row.get("exact_background_viewport",{})
    if viewport.get("load_record_sha256")==row.origin_site.sha256 and viewport.get("load_pc")==ctx.source_pc and viewport.get("asset_key")==d.get("asset_key") and render._same(viewport.get("native_size"),d.get("geometry",{}).get("native_size")):
     a={"canvas":[800,600],"rect":[0,0,int(viewport.native_size[0]),int(viewport.native_size[1])],"source_native_background_clip":true}
   if d.is_empty()or a.is_empty():return _bad("otr_dispatch_original_background_geometry_unproved")
   return model.prepare_background(ctx,1,d,a)
  "op38":
   if (ctx.get("aya_native_route_delta")!=true or row.get("aya_retail_grayscale")!=true
      or v!=[1.0,null,null,null,1.0]):return _bad("otr_dispatch_gray_background_scope_unverified")
   var f:Dictionary=model.logical_frame(1).get("background",{})
   if f.is_empty() or not f.asset.has("geometry"):return _bad("otr_dispatch_gray_background_custody_unverified")
   return model.prepare_background(ctx,1,f.asset.merged({"ot_portrait_effect_word":1},true),f.args)
  "op74":
   if (ctx.get("aya_native_route_delta")!=true or row.get("aya_retail_grayscale")!=true
      or v.size()!=6 or v.slice(1,4)!=[1.0,null,null] or int(v[4]) not in [0,1] or v[5]!=null):
    return _bad("otr_dispatch_gray_actor_scope_unverified")
   var page:int=model.actor_physical_page(ctx,int(v[4]))
   if page<0:return _bad("otr_dispatch_gray_actor_custody_unverified")
   var changed:Dictionary=portrait.apply_source_grayscale(page,0,int(v[0]))
   if not changed.get("ok",false) or page!=model.visible_front:return changed
   var drawn:=_commit_visible(ctx)
   return changed if drawn.get("ok",false) else drawn
  "op44","op48","op50","op57","op106","op108","op111":
   if ctx.get("aya_native_route_delta")!=true or not row.has("aya_camera_card"):return _bad("otr_camera_original_scope_unverified")
   return camera.run(row,ctx,self)
  "op62","op64":
   if ctx.get("aya_native_route_delta")!=true or row.scene!="s03c_15a.tob" or now<0:
    return _bad("otr_source_snow_scope_unverified")
   var page:int=model.physical(1)
   if n=="op62":
    if (int(ctx.source_pc)!=5378 or ctx.record_sha256!="dadde2427c0e5f5eecf31a6ed6abd8f70b96431af843c17d7991862db3bf3864"
     or not render._same(v,[2,30,0,null,0,1,1])):return _bad("otr_source_snow_record_unverified")
    if not settings.get("effects_enabled",true):return {"ok":true,"status":"otr_source_snow_disabled"}
    if not render.snow.start(page,now):return _bad("otr_source_snow_assets_unverified")
    render.snow.update(now,model.visible_front,not render.active.is_empty())
    return {"ok":true,"status":"otr_source_snow_started","physical_page":page,"count":30,"period_ms":80}
   if (int(ctx.source_pc)!=5890 or ctx.record_sha256!="4fc413149efd7ec9543961f7d3630d979f20f09af27260165b3ccb7015d1798f"
    or not render._same(v,[1,1,null])):return _bad("otr_source_snow_stop_record_unverified")
   var retired:bool=render.snow.stop(page)
   return {"ok":true,"status":"otr_source_snow_stopped" if retired else "otr_source_snow_slot_empty","physical_page":page}
  "op58":
   if (ctx.get("aya_native_route_delta")!=true or row.scene!="s03c_08c.tob" or int(ctx.source_pc)!=10573
    or not render._same(v,[1])):return _bad("otr_camera_cancel_short_slot_unverified")
   var physical:int=model.physical(1)
   var retired:bool=camera.backgrounds.erase(physical)
   return {"ok":true,"status":"otr_camera_short_slot_cancelled" if retired else "otr_camera_short_slot_empty",
    "physical_page":physical}
  "op49":
   var pin:Dictionary=row.get("exact_background_viewport",{})
   if pin.get("pan_record_sha256")!=row.origin_site.sha256 or not render._same(pin.get("pan_source_words"),v) or v.size()!=2 or int(v[1])!=1:return _bad("otr_dispatch_native_pan_site_unverified")
   var prepared:Dictionary=model.logical_frame(1).get("background",{})
   var image:Dictionary=prepared.get("asset",{})
   var args:Dictionary=prepared.get("args",{})
   var request:Dictionary=image.get("image_selection_request",{})
   if image.get("asset_key")!=pin.get("asset_key") or not render._same(image.get("geometry",{}).get("native_size"),pin.get("native_size")) or request.get("site")!=("%s@%d"%[row.scene,int(pin.load_pc)]) or args.get("source_native_background_clip")!=true:return _bad("otr_dispatch_native_pan_prior_image_unverified")
   if not render._same(args.get("rect"),[0,0,pin.native_size[0],pin.native_size[1]]):return _bad("otr_dispatch_native_pan_prior_position_unverified")
   return model.prepare_background(ctx,1,image,args.merged({"rect":pin.rect},true))
  "op36":
   if v.size()!=2 or not int(v[1])in [0,1]:return _bad("otr_dispatch_source_solid_args_held")
   var g:=int(v[1]);var d={"solid_color":int(v[0])}
   if (g==0 and ctx.get("aya_native_route_delta")==true and row.get("aya_coalesced_front_clear")==true
       and v==[0.0,0.0]):
    return model.prepare_background(ctx,0,d,_background_args(d))
   if g==0 and model.actor_physical_page(ctx,0)<0:return _bad("otr_dispatch_visible_actor_bank_unproved")
   q=model.prepare_background(ctx,g,d,_background_args(d));return _commit_visible(ctx)if q.ok and g==0 else q
  "op80":
   if v.size()!=2 or not int(v[0])in [0,1]or int(v[1])!=4294967295:return _bad("otr_dispatch_actor_clear_selector_held")
   var g:=int(v[0]);var page:int=model.physical(g)
   if g==0 and not model.pages[page].background_verified:return _bad("otr_dispatch_visible_background_unproved")
   q=model.clear_actors(ctx,g);return _commit_visible(ctx)if q.ok and g==0 else q
  "op105":
   if row.get("retail_clear_cross_ms")!=300 or v!=[null,4294967295.0,32.0,4294967295.0] or now<0:return _bad("otr_dispatch_clear_cross_unverified")
   q=model.copy_front(ctx)
   if not q.ok:return q
   q=model.clear_actors(ctx,1)
   if not q.ok:return q
   return render.submit(row,ctx,now,settings,catalog)
  "op90":return model.copy_front(ctx)
  "op93","op94","op95","op96":
   if now<0:return _bad("otr_dispatch_source_clock_unverified")
   return render.submit(row,ctx,now,settings,catalog)
  "op98","op99":
   if now<0 or render.recipe(row).is_empty()or not settings.get("source_skip_latched")is bool or not settings.get("effects_enabled")is bool:return _bad("otr_dispatch_fade_preflight")
   # These source native helpers prepare solid spare and clear actors before
   # submitting one ordinary cross effect; no independent fake source PC.
   if not render.preview._stage_ready()or not render.active.is_empty()or not model.active_transition.is_empty():return _bad("otr_dispatch_fade_prior_unsettled")
   var d={"solid_color":0 if n=="op98"else 16777215};q=model.prepare_background(ctx,1,d,_background_args(d))
   if not q.ok:return q
   q=model.clear_actors(ctx,1)
   if not q.ok:return q
   return render.submit(row,ctx,now,settings,catalog)
  "op91":
   if now<0 or v.size()!=1 or int(v[0])!=1:return _bad("otr_dispatch_wait_args_or_clock")
   var state:Dictionary=render.wait_original(ctx,int(render.active.get("owner",0)),now,settings,catalog)
   if not state.get("ok",false)or state.get("status")=="otr_renderer_running"or camera.screen_quake.is_empty():return state
   return camera.wait_screen(now,settings.get("source_skip_latched",false))
  "op102":
   var donor_title: bool = (ctx.get("chapter_donor_tail") == true and row.get("verified_otr_tail_clear_spare") == true
    and v == ["PIC\\EC28.ELG",86.0,300.0,0.0,null,null,null,null]
    and row.get("resolver_request",{}).get("asset_key") == "OTR:pic.lpk:ec28.elg")
   var aya_title:bool=(ctx.get("aya_native_route_delta")==true and row.get("aya_native_clear_ec28")==true
    and v==["PIC\\EC28.ELG",86.0,300.0,0.0,null,null,null,null]
    and row.get("resolver_request",{}).get("asset_key")=="OTR:pic.lpk:ec28.elg")
   var rare_title:=_verified_rare_title(row,v)
   if now<0 or render.recipe(row).is_empty()or not settings.get("source_skip_latched")is bool or not settings.get("effects_enabled")is bool or (not donor_title and not aya_title and not rare_title and model.actor_physical_page(ctx,1)<0):return _bad("otr_dispatch_mix_prestate_unverified")
   var d:=_descriptor(row,"background_image");var a:=_background_args(d)
   if d.is_empty()or a.is_empty():return _bad("otr_dispatch_mix_image_unverified")
   q=model.prepare_background(ctx,1,d,a)
   if not q.ok:return q
   # The exact title wrapper runs original 439070(1,-1) after successful load.
   # Unknown spare custody cannot be borrowed before this source operation.
   if donor_title or aya_title or rare_title:
    q=model.clear_actors(ctx,1)
    if not q.ok:return q
   return render.submit(row,ctx,now,settings,catalog)
  "op103":
   var previous: Dictionary = row.get("op103_previous_effect",{})
   if render.active.is_empty() or previous.is_empty():
    return _portrait(row,ctx)
   var active: Dictionary = render.active
   if row.scene!="s03c_20a.tob" or previous.record_sha256!=row.origin_site.sha256      or active.recipe.get("source_native")!="op103" or active.scope.get("source_pc")!=previous.previous_pc      or active.scope.get("record_sha256")!=previous.previous_sha256 or not render._scope(ctx):
    return _bad("otr_dispatch_prior_op103_owner_unverified")
   # The original op103 starts its new cross through H435520, which
   # finishes this still-active former owner through H435430 first.
   var finished: Dictionary = render._finish(ctx,catalog,"original_op103_prior_effect_complete")
   if not finished.ok:return finished
   q = _portrait(row,ctx)
   q["prior_source_finish"] = finished
   return q
  "op72","op73","op76","op79","op81","op82","op85","op86":
   return _portrait(row,ctx)
 return _bad("otr_dispatch_operation_adapter_pending:"+n)
func _verified_rare_title(row:Dictionary,words:Array)->bool:
 var proof:Dictionary=row.get("aya_native_clear_title",{})
 if proof.is_empty() or words.size()!=8:return false
 var wanted:= {
  "s03c_12c.tob@26370":[702012,"EC29","8d4dbc5de5e91c9ebb071d08c0505d15950e24053b15b0f0628610fcaf3c6c0e"],
  "s03c_17c.tob@12847":[703469,"EC29","8d4dbc5de5e91c9ebb071d08c0505d15950e24053b15b0f0628610fcaf3c6c0e"],
  "s03c_20a.tob@16004":[704075,"EC31","4c4d11cf82be606a2c8b8950407ec38aacb24fe5b774d8fed06f5e9162de80df"]}
 var pin:Array=wanted.get(("%s@%d"%[row.scene,int(row.origin_site.start)]),[])
 var request:Dictionary=row.get("resolver_request",{})
 if pin.size()!=3:return false
 return (row.origin_site.sha256==pin[2] and words==["PIC\\%s.ELG"%pin[1],86.0,300.0,0.0,null,null,null,null]
  and request.get("use_id")==pin[0] and request.get("asset_key")=="OTR:pic.lpk:%s.elg"%str(pin[1]).to_lower()
  and proof.get("prep")=="load_spare_background_then_apply_options_and_clear_all_spare_actors")

func _aya_rebuild_hospital_spare(row:Dictionary,ctx:Dictionary)->Dictionary:
 # s03c_16b @15046 returns to the previous BG92 page. The known
 # gray front is the only admissible old page and its actors stay visible
 # during the first half of the mosaic. Bake no new visible commit here.
 var prior:Dictionary=row.aya_returns_to_hospital
 var current:Dictionary=model.logical_frame(0)
 var color:Dictionary=_descriptor(prior,"background_image")
 var layers:Dictionary=current.get("layers",{})
 var gray:Dictionary=current.get("background",{}).get("asset",{})
 if (ctx.get("aya_native_route_delta")!=true or row.scene!="s03c_16b.tob" or ctx.source_pc!=15046
  or row.origin_site.sha256!="2c76b366fee74f995b328cfb333aefadf88b7a9cb9f3e213725a676794cf5ebc"
  or row.source_operand_values!=[0.0,"CHR\\KAZ04G.ELG",0.0,1.0,null]
  or prior.get("origin_site",{}).get("start")!=10073 or color.get("asset_key")!="OTR:pic.lpk:bg92.elg"
  or gray.get("image_selection_request",{}).get("site")!="s03c_16b.tob@14481"
  or gray.get("ot_portrait_effect_word")!=1 or layers.size()!=2):
  return _bad("otr_dispatch_reverse_mosaic_prior_unverified")
 if (layers.get("0:0",{}).get("asset",{}).get("asset_key")!="OTR:chr.lpk:kaz02a.elg"
  or layers.get("0:1",{}).get("asset",{}).get("asset_key")!="OTR:chr.lpk:dab01a.elg"):
  return _bad("otr_dispatch_reverse_mosaic_actors_unverified")
 var args:=_background_args(color)
 if args.is_empty():return _bad("otr_dispatch_reverse_mosaic_bg92_geometry_unverified")
 var q:Dictionary=model.prepare_background(ctx,1,color,args)
 return model.clear_actors(ctx,1) if q.ok else q
func _06c_native_placement(row:Dictionary,pc:int,sha:String,bank:int,slot:int,kind:int)->bool:
 return row.scene=="s03c_06c.tob" and row.origin_site.start==pc and row.origin_site.sha256==sha and bank==1 and slot==0 and kind==0
func _portrait(row:Dictionary,ctx:Dictionary)->Dictionary:
 var pin:Dictionary=row.get("portrait_recipe",{})
 if pin.is_empty()or pin.get("op")!=row.origin_site.native or not render._same(pin.get("source_words"),row.source_operand_values):return _bad("otr_dispatch_portrait_recipe_unverified")
 var op:String=pin.op
 if op=="op72":
  if not pin.get("enabled")is bool:return _bad("otr_dispatch_auto_tone_source_unverified")
  auto_tone_known=true;auto_tone_enabled=pin.enabled;return {"ok":true,"status":"otr_dispatch_future_auto_tone_source_write"}
 var group:int=int(pin.get("bank",-1));var p:int=model.actor_physical_page(ctx,group)
 if p<0 and op=="op73" and row.has("aya_returns_to_hospital"):
  var rebuilt:=_aya_rebuild_hospital_spare(row,ctx)
  if not rebuilt.ok:return rebuilt
  p=model.actor_physical_page(ctx,group)
 # Source 103 copies current to spare, so an unknown spare is replaced by
 # the verified current actor bank rather than fabricated before copy.
 if op=="op103":p=model.actor_physical_page(ctx,0)
 if p<0 and (ctx.get("aya_native_page_barrier")==true and op in ["op85","op86"]
  and not render.active.is_empty() and render._scope(ctx)):
  var active_page:int=model.physical(group)
  if active_page>=0 and model.pages[active_page].actor_bank_verified:p=active_page
 if p<0:return _bad("otr_dispatch_portrait_physical_page_unverified")
 var slot:=int(pin.get("slot",-1));var kind:=int(pin.get("kind",-1));var q:Dictionary
 if op in ["op73","op103"]:
  var path:String=pin.get("path","");var asset:Dictionary=pin.get("asset") if pin.get("asset")is Dictionary else {};var effect_word:=0
  if not path.is_empty():
   if asset.is_empty()or not render._same(_descriptor(row,"character_image"),asset):return _bad("otr_dispatch_portrait_media_identity_unverified")
   var tone: Dictionary = row.get("retail_unmatched_actor_tone",{})
   if _retail_unmatched_tone(tone,row,path):effect_word=0
   elif auto_tone_known and not auto_tone_enabled:effect_word=0
   elif ctx.get("source_tone_state_verified")==true and int(ctx.get("source_actor_effect_word",-1))==0:effect_word=0
   else:return _bad("otr_dispatch_actual_actor_tone_state_held")
   var actor_request:Variant=row.get("resolver_request")
   if effect_word==0 and actor_request is Dictionary:
    asset=catalog.admit_pc_portrait(asset,actor_request)
  if op=="op73":
   var source_left_preset:bool=_06c_native_placement(row,9062,"243198e2fbb07bc7de0e30addd6c67caa8fa214c5aae466fe22dd7bf15352128",group,slot,kind)and path=="CHR\\KOB03D.ELG"and int(pin.placement)==1 and asset.get("asset_key")=="OTR:chr.lpk:kob03d.elg"
   var preset:Dictionary=row.get("exact_position_mode",{})
   var mode:int=int(pin.placement)
   var exact_mode:bool=not preset.is_empty() and mode in [1,2] and preset.get("record_sha256")==row.origin_site.sha256 and int(preset.get("mode",-1))==mode and group==1 and kind==0 and render._same(preset.get("layout"),[200 if mode==1 else 600,600]) and row.source_operand_values.size()==5 and int(row.source_operand_values[0])==slot and row.source_operand_values[1]==path and int(row.source_operand_values[2])==mode and int(row.source_operand_values[3])==group and row.source_operand_values[4]==null
   q=portrait.load_actor(p,slot,kind,asset,path,mode,effect_word,source_left_preset or exact_mode)
  else:
   if int(ctx.get("source_now_ms",-1))<0 or render.recipe(row).is_empty()or not render.preview._stage_ready():return _bad("otr_dispatch_actor_cross_preflight")
   var preset:Variant=row.get("aya_exact_op103_mode")
   var mode:int=int(pin.placement)
   var wanted_layout:=[200 if mode==1 else 600,600]
   var source_preset:bool=(ctx.get("aya_native_route_delta")==true and preset is Dictionary and mode in [1,2]
    and preset.get("record_sha256")==row.origin_site.sha256 and preset.get("site")==row.resolver_request.site
    and render._same(preset.get("layout"),wanted_layout)
    and render._same(row.source_operand_values,[slot,path,mode,row.source_operand_values[3],null]))
   q=portrait.copy_replace(model.logical_front,model.logical_spare,slot,kind,asset,path,int(pin.placement),effect_word,source_preset)
   if not q.ok:return q
   q=model.copy_background_after_actor_replace(ctx)
   if not q.ok:return q
   q=_commit_visible(ctx)
   if not q.ok:return q
   return render.submit(row,ctx,int(ctx.source_now_ms),ctx.get("source_settings",{}),catalog)
 elif op=="op76":q=portrait.offstage_place(p,slot,kind,int(pin.direction),int(pin.relative))
 elif op=="op79":q=portrait.raise_actor(p,slot,kind)
 elif op=="op82":
  var source_right_preset:=_06c_native_placement(row,9111,"c88d4913456a1940f59457e66b363f8fe0aa4606444c30fc971a23b4cb0e106e",group,slot,kind)and str(pin.path)=="r>6"
  var v:Array=row.source_operand_values
  var absolute:Variant=row.get("aya_retail_absolute_anchor")
  if (ctx.get("aya_native_route_delta")==true and row.scene=="s03c_16b.tob" and group==1 and kind==0
      and v.size()==4 and v[0]==slot and v[1]==pin.path and v[2]==1 and v[3]==null
      and ((ctx.source_pc==14685 and pin.path=="l<2" and absolute==[150.0,600.0])
        or (ctx.source_pc==14717 and pin.path=="r>2" and absolute==[650.0,600.0]))):
   q=portrait.retail_stage_anchor(p,slot,kind,Vector2i(int(absolute[0]),int(absolute[1])))
  elif row.get("aya_motion_family_r02",false) and ctx.get("aya_native_page_barrier")==true:
   q=portrait.apply_aya_instant(p,kind,slot,pin)
  elif row.get("aya_motion_family_r01",false) and ctx.get("aya_native_route_delta")==true:
   q=portrait.apply_stage_motion(p,kind,slot,pin.get("retail_stage_anchor"),int(pin.instant_dx),int(pin.instant_dy),pin.instant_opacity)
  else:
   q=portrait.instant_place(p,slot,kind,str(pin.path),source_right_preset)
 elif op=="op86":q=portrait.finish_motion(p,slot,kind)
 elif op=="op81":
  if pin.has("required_actor_use_id"):
   var held:Dictionary=portrait.slot_state(p,kind,slot)
   var request:Dictionary=held.get("asset",{}).get("image_selection_request",{})
   if request.get("use_id")!=pin.required_actor_use_id or request.get("source")!="OTR" or request.get("scene")!=ctx.scene:return _bad("otr_dispatch_required_visible_actor_unverified")
  var settings:Dictionary=ctx.get("source_settings",{})
  if not settings.get("actor_animation_enabled")is bool or int(ctx.get("source_now_ms",-1))<0:return _bad("otr_dispatch_actor_animation_setting_unverified")
  var now:=int(ctx.source_now_ms)
  if portrait.active_count(0)+portrait.active_count(1)>0 and last_actor_tick!=now:return _bad("otr_dispatch_actor_clock_not_sampled_before_new_task")
  if row.get("aya_motion_family_r02",false) and ctx.get("aya_native_page_barrier")==true:
   q=portrait.start_aya_motion(p,slot,kind,pin,settings.actor_animation_enabled)
  else:
   q=portrait.start_motion(p,slot,kind,str(pin.path),int(pin.period_ms),bool(pin.loop),settings.actor_animation_enabled,pin.get("retail_motion_segments",[]))
  if q.ok:last_actor_tick=now
 elif op=="op85":
  var settings:Dictionary=ctx.get("source_settings",{})
  if not settings.get("pump_ok")is bool or not settings.get("source_skip_latched")is bool:return _bad("otr_dispatch_actor_wait_settings_unproved")
  if not settings.pump_ok:return _bad("otr_dispatch_actor_wait_pump_stopped")
  q=portrait.wait_status(p,slot,kind,bool(pin.fast_allowed),settings.source_skip_latched)
  if q.get("busy",false):return q
 else:return _bad("otr_dispatch_portrait_adapter_pending")
 if not q.get("ok",false):return q
 if p==model.visible_front and render.active.is_empty():
  var committed:=_commit_visible(ctx)
  if not committed.ok:return committed
  q["actual_visible_commit"]=true
 return q
func _retail_unmatched_tone(tone: Dictionary,row: Dictionary,path: String)->bool:
 var member: String = path.replace("\\","/").get_file().get_basename()
 return (tone.get("voiceinf_sha256")=="022e31611e630af4b3343c9d5297b6b0449bb34c1997ea71437d490e47902587"
  and tone.get("style")==0 and tone.get("sha256")==row.origin_site.sha256
  and tone.get("member")==member and tone.get("prefix")==member.substr(0,4).to_ascii_buffer().hex_encode())
func tick_actors(now_ms:int,ctx:Dictionary)->Dictionary:
 if not model._owner(ctx)or not render.active.is_empty()or not model.active_transition.is_empty()or now_ms<0:return _bad("otr_dispatch_actor_clock_scope_unverified")
 if last_actor_tick<0:last_actor_tick=now_ms
 if now_ms<last_actor_tick:return _bad("otr_dispatch_actor_clock_reversed")
 if portrait.active_count(0)+portrait.active_count(1)==0:last_actor_tick=now_ms;return {"ok":true,"status":"otr_dispatch_actor_clock_idle"}
 portrait.tick(now_ms-last_actor_tick);last_actor_tick=now_ms
 return _commit_visible(ctx)
func tick(now_ms:int,ctx:Dictionary)->Dictionary:
 if not model._owner(ctx):return _bad("otr_dispatch_tick_owner_unverified")
 return render.sample(now_ms,ctx,catalog)
func tick_aya_camera(now_ms:int,ctx:Dictionary)->Dictionary:
 if not model._owner(ctx):return _bad("otr_camera_source_owner_unverified")
 if not camera.owns_jobs():return {"ok":true,"status":"otr_camera_idle"}
 return camera.advance(now_ms,self,ctx)
func repaint_aya_camera(now_ms:int)->void:
 camera.repaint(now_ms,self)
func retire()->void:
 camera.retire(render)
 render.retire();last_actor_tick=-1;auto_tone_known=false;auto_tone_enabled=false

