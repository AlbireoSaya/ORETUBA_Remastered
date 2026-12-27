extends RefCounted
const FastSound := preload("res://fast/sound.gd")
const AyaGalleryWords=preload("res://formal/otr_aya_gallery_words.gd")

const Dispatcher = preload("res://motion/actors/otr_dispatcher.gd")
const MixedAudio = preload("res://formal/otr_visual_mixed_audio.gd")
const Actor = preload("res://formal/otr_portrait_model.gd")
const WindowModel = preload("res://formal/otr_window_model.gd")
const AudioAdmission = preload("res://formal/otr_audio_admission.gd")
var dispatcher
var owner: Dictionary
var live_ms := 0.0
var running := false
var serial := 0
var verified_window_prefix: Dictionary = {}

func same_owner(location: Dictionary) -> bool:
	if owner.is_empty() or location.get("source") != "OTR":
		return false
	for name: String in ["epoch","visit_id","scene"]:
		if location.get(name) != owner[name]:
			return false
	return true

func retire() -> void:
	serial += 1
	if dispatcher != null:
		dispatcher.retire()
	dispatcher = null
	owner = {}
	running = false
	live_ms = 0.0

func _bound_window_prefix(location: Dictionary, action: Dictionary) -> bool:
	var context: Dictionary = action.get("otr_source_span_context",{})
	return (same_owner(location) and action.get("command")=="otr.stage_span"
		and action.get("verified_source_cue")==true and action.get("args",{}).get("source_ui_prefix")==true
		and context.get("schema") in ["otr-fresh-owner-span/1","otr-restored-owner-span/1"]
		and context.get("source")=="OTR"
		and context.get("scene")==owner.scene and context.get("epoch")==owner.epoch
		and context.get("visit_id")==owner.visit_id and context.get("source_owner")==owner.source_owner
		and location.get("step")==action.get("id"))


func foreign(location: Dictionary, action: Dictionary) -> void:
	var command: String = action.get("command", "")
	if command == "otr.live_visual_delta" or _bound_window_prefix(location,action):
		return
	if not same_owner(location) or command in ["otr.stage_span","control.service","movie.play","video.play"]:
		retire()


func foreign_result(location: Dictionary, action: Dictionary, receipt: Dictionary) -> void:
	var args: Dictionary=action.get("args",{})
	var context: Dictionary=action.get("otr_source_span_context",{})
	if (action.get("command")=="otr.stage_span" and action.get("verified_source_cue")==true
		and args.get("source_ui_prefix")==true and context.get("source")=="OTR"
		and context.get("schema") in ["otr-fresh-owner-span/1","otr-restored-owner-span/1"]
		and context.get("scene")==location.get("scene") and context.get("epoch")==location.get("epoch")
		and context.get("visit_id")==location.get("visit_id") and receipt.get("span_id")==action.get("id")
		and receipt.get("status")=="otr_stage_span_complete"):
		var calls: Array=receipt.get("source_receipts",[])
		if calls.size()==1 and calls[0].get("native") in ["op114","op115"]:
			verified_window_prefix={"id":action.id,"scope":context.duplicate(true),"row":calls[0].duplicate(true)}
	if dispatcher == null or not same_owner(location):
		return
	if _bound_window_prefix(location,action):
		var source: Array = receipt.get("source_receipts",[])
		if (receipt.get("span_id")!=action.id
			or (receipt.get("status")!="otr_stage_span_fallback" and
				(receipt.get("status")!="otr_stage_span_complete" or receipt.get("epoch")!=owner.epoch
				or receipt.get("visit_id")!=owner.visit_id or source.size()!=1 or source[0].native not in ["op114","op115"]))):
			retire()
		return
	var command: String = action.get("command", "")
	if command.begins_with("stage.") or command.begins_with("background.") or command.begins_with("transition."):
		if receipt.get("status") not in ["visual_unavailable","retained","ot_stage_carry_retained"]:
			retire()

func tick(delta: float, host) -> void:
	if dispatcher == null or running or host._stage._paused:
		return
	live_ms += delta * 1000.0
	if dispatcher.camera.owns_jobs() and not dispatcher.tick_aya_camera(int(live_ms),owner).get("ok",false):
		retire()
		return
	if not dispatcher.render.active.is_empty():
		var transition: Dictionary = dispatcher.tick(int(live_ms), owner)
		if not transition.get("ok", false):
			retire()
		elif dispatcher.camera.owns_jobs():
			dispatcher.repaint_aya_camera(int(live_ms))
		return
	if dispatcher.portrait.active_count(0) + dispatcher.portrait.active_count(1) > 0:
		var receipt: Dictionary = dispatcher.tick_actors(int(live_ms), owner)
		if not receipt.get("ok", false):
			retire()
	if dispatcher!=null:
		dispatcher.render.snow.update(int(live_ms),dispatcher.model.visible_front,false)
		if dispatcher.camera.owns_jobs():
			dispatcher.repaint_aya_camera(int(live_ms))

const ART_20A := {"source":"OTR","scene":"s03c_20a.tob","site":"s03c_20a.tob@12195",
	"use_id":704036,"asset_key":"OTR:pic.lpk:ai_39.elg","role":"background_image"}
const CANVAS_20A := {"canvas":[800,600],"rect":[0,0,800,600]}
const MIDPOINT_20A := "otr-20a-presented-line/1"

# The ordinary page snapshot contains the visible frame but not its pending
# cross or actor clock. Save timing only. All pictures, commands and geometry
# are obtained again from the admitted source program on restore.
func capture_20a_clock(runtime: Dictionary, value: Dictionary) -> void:
	if dispatcher==null or running or owner.get("scene")!="s03c_20a.tob":
		return
	var visit: Dictionary = runtime.otr_visual_visit_v1
	for key: String in ["scene","epoch","visit_id","source_owner"]:
		if visit.get(key)!=owner.get(key):
			return
	var n := int(str(runtime.reference.step).trim_prefix("line-"))
	if n < 4 or n > 71:
		return
	var timing := {"step":runtime.reference.step,"epoch":runtime.epoch,"visit_id":runtime.visit_id,
		"source_owner":visit.source_owner,"elapsed":0,"kind":"settled"}
	var active: Dictionary = dispatcher.render.active
	if not active.is_empty():
		timing.kind = "cross"
		timing.elapsed = int(active.last_ms)-int(active.start_ms)
		timing["pc"] = active.scope.source_pc
	else:
		var bank: Dictionary = dispatcher.portrait.pages[dispatcher.model.visible_front]
		for key: String in bank:
			var task: Dictionary = bank[key].task
			if not task.is_empty():
				timing.kind = "actor"
				timing.elapsed = int(task.elapsed)
				timing["slot"] = key
	value["otr_20a_clock_v1"] = timing


func resume_20a_body(host, value: Dictionary, plan: Dictionary) -> void:
	var ctx: Dictionary = plan.context
	# Older saves have no clock. Rebuild the completed source pages only.
	var timing: Variant = value.get("otr_20a_clock_v1",{})
	if not timing is Dictionary:
		return
	if not timing.is_empty() and (timing.get("epoch")!=plan.saved_epoch or timing.get("step")!=plan.step
			or timing.get("visit_id")!=ctx.visit_id or timing.get("source_owner")!=ctx.source_owner
			or timing.get("kind") not in ["settled","actor","cross"]
			or not timing.get("elapsed") is int or timing.elapsed<0
			or (timing.kind=="settled" and timing.elapsed!=0)):
		return
	var next = Dispatcher.new(host._stage,Actor.new(),host._catalog)
	if not next.render.preview._stage_ready():
		return
	var before: Dictionary = host._stage.snapshot()
	if not _rebuild_20a_body(next,host,plan,timing):
		next.retire()
		host._stage.clear()
		host._stage.restore(before,host._catalog,ctx)
		return
	retire()
	owner = ctx
	dispatcher = next
	live_ms = float(timing.get("elapsed",0))


func _rebuild_20a_body(next, host, plan: Dictionary, timing: Dictionary) -> bool:
	var ctx: Dictionary = plan.context
	var base: Dictionary = plan.base
	var rows: Array = plan.rows
	if (not next.model.bind_completed_front_owner(ctx).get("ok",false)
		or not _install_checkpoint_page(next,base,int(base.after_pc),ctx,host,0)
		or not _install_checkpoint_page(next,base.get("spare",{}),int(base.after_pc),ctx,host,1)
		or not next._commit_visible(ctx).get("ok",false)):
		return false
	var mode: String = timing.get("kind","settled")
	for i in rows.size():
		var row := _source_row(rows[i],host)
		if row.is_empty() or row.origin_site.native not in ["op35","op73","op79","op80","op81","op85","op90","op91","op93","op94","op103","op105"]:
			return false
		var last := i==rows.size()-1
		var settings := {"pump_ok":true,"effects_enabled":true,"source_skip_latched":not (last and mode=="cross"),
			"actor_animation_enabled":last and mode=="actor"}
		var at := ctx.merged({"source_pc":row.origin_site.start,"record_sha256":row.origin_site.sha256,
			"source_now_ms":0,"source_settings":settings,"aya_native_page_barrier":true},true)
		if not next.run(row,at).get("ok",false):
			return false
	if mode=="cross":
		var active: Dictionary = next.render.active
		return (not active.is_empty() and active.scope.source_pc==timing.get("pc")
			and timing.elapsed<active.recipe.duration_ms and next.tick(timing.elapsed,ctx).get("ok",false))
	if mode=="actor":
		var bank: Dictionary = next.portrait.pages[next.model.visible_front]
		var task: Dictionary = bank.get(timing.get("slot"),{}).get("task",{})
		return (not task.is_empty() and timing.elapsed<task.duration and next.tick_actors(timing.elapsed,ctx).get("ok",false))
	return next.render.active.is_empty() and next.render._visible_matches(next.model.visible_frame())


func _20a_art_frame(frame: Dictionary) -> bool:
	var background: Dictionary = frame.get("background",{})
	var art: Dictionary = background.get("asset",{})
	var geo: Dictionary = art.get("geometry",{})
	var request: Variant = art.get("image_selection_request")
	if not request is Dictionary or request.size()!=ART_20A.size():
		return false
	for field: String in ART_20A:
		if request.get(field)!=ART_20A[field]:
			return false
	var native_size: Variant = geo.get("native_size")
	var native_origin: Variant = geo.get("native_origin")
	return (frame.get("layers",{}).is_empty() and background.get("args")==CANVAS_20A
		and art.get("asset_key")==ART_20A.asset_key
		and native_size is Array and native_size.size()==2 and native_size[0]==800 and native_size[1]==600
		and native_origin is Array and native_origin.size()==2 and native_origin[0]==0 and native_origin[1]==0)

func _20a_white_frame(frame: Dictionary) -> bool:
	return (frame.get("layers",{}).is_empty()
		and frame.get("background")=={"asset":{"solid_color":16777215},"args":CANVAS_20A})

func capture_20a(host, checkpoint: Dictionary, value: Dictionary) -> Dictionary:
	if dispatcher==null or running or owner.get("scene")!="s03c_20a.tob":
		return {}
	for field: String in ["scene","epoch","visit_id","source_owner"]:
		if owner.get(field)!=checkpoint.get(field):
			return {}
	var model = dispatcher.model
	if (not model.active_transition.is_empty() or not dispatcher.render.active.is_empty()
		or model.logical_front!=model.visible_front or not dispatcher.render._visible_matches(model.visible_frame())
		or not _20a_art_frame(model.visible_frame()) or not _20a_white_frame(model.logical_frame(1))):
		return {}
	var audio = host._otr_audio_bridge.runtime
	var remaining: int = audio.save_20a_bgm_fade()
	if not audio.can_resume_20a(host, value, checkpoint, remaining):
		return {}
	return {"schema":MIDPOINT_20A,"checkpoint":checkpoint.duplicate(true),
		"background":model.visible_frame().background,"white_spare":model.logical_frame(1).background,
		"front":model.logical_front,"sequence":model.sequence,"bgm_fade_remaining":remaining}

func saved_20a_pair_matches(runtime: Dictionary, value: Dictionary) -> bool:
	if not runtime.has("otr_20a_checkpoint_v1"):
		return not value.has("otr_20a_live_v1")
	var p: Variant = value.get("otr_20a_live_v1")
	var stage: Variant = value.get("stage")
	if not p is Dictionary or p.size()!=7 or p.get("schema")!=MIDPOINT_20A or not stage is Dictionary:
		return false
	return (p.get("checkpoint")==runtime.otr_20a_checkpoint_v1 and p.get("front") is int and p.front in [0,1]
		and p.get("sequence") is int and p.sequence>0 and p.sequence<100
		and p.get("bgm_fade_remaining") is int and p.bgm_fade_remaining in range(1001)
		and p.get("background")==stage.get("background") and _20a_art_frame(stage)
		and p.get("white_spare")=={"asset":{"solid_color":16777215},"args":CANVAS_20A})

func resume_20a(host, value: Dictionary, visit: Dictionary) -> bool:
	var p: Dictionary = value.otr_20a_live_v1
	var before: Dictionary = p.checkpoint
	if not saved_20a_pair_matches({"otr_20a_checkpoint_v1":before},value):
		return false
	if visit.get("epoch","").is_empty() or visit.epoch==before.epoch:
		return false
	for field: String in ["scene","visit_id","source_owner","aya_20a"]:
		if visit.get(field)!=before.get(field):
			return false
	var context: Dictionary = visit.merged({"source":"OTR","actual_source_owner":true,"actual_source_cursor":true},true)
	var next = Dispatcher.new(host._stage,Actor.new(),host._catalog)
	if not next.model.bind_completed_front_owner(context).get("ok",false):
		return false
	# Both original pages were fully committed before the saved dialogue.
	# Recreate custody for those pages without dispatching an old opcode.
	var front: int = p.front
	var spare: int = 1-front
	for page: int in [front,spare]:
		next.model.pages[page]={"background":p.background if page==front else p.white_spare,
			"background_verified":true,"actor_bank_verified":true,"actual_old_product_frame":{}}
	next.model.logical_front=front
	next.model.logical_spare=spare
	next.model.visible_front=front
	next.model.sequence=p.sequence
	if not next.render._visible_matches(next.model.visible_frame()):
		return false
	var request: Dictionary = p.background.asset.image_selection_request
	var selected: Dictionary = host._catalog.picture_selection(request, {"original_site_admitted":true})
	if selected.is_empty() or host._catalog.picture_selection_texture(selected)==null:
		return false
	var audio = host._otr_audio_bridge.runtime
	if not audio.resume_20a(host, value, before, visit, p.bgm_fade_remaining):
		return false
	owner=context
	dispatcher=next
	return true


func _settings(provider: Variant, host) -> Dictionary:
	var config: Variant = provider.call() if provider is Callable and provider.is_valid() else provider
	if not config is Dictionary:
		return {}
	var fx: Dictionary = config.get("effects_reference", {})
	if fx.get("reference_mode") != "reference_normal" or not fx.get("H564_held") is bool or fx.get("effects_enabled") != true:
		return {}
	return {"effects_enabled":true, "source_skip_latched":fx.H564_held,
		"actor_animation_enabled":true, "pump_ok":not host._stage._paused}

func _receipt(program: Dictionary, ctx: Dictionary, committed: bool, receipts: Array, reason := "") -> Dictionary:
	return {"ok":true, "status":"otr_live_visual_committed" if committed else "otr_live_visual_held",
		"program_id":program.id, "scene":ctx.scene, "epoch":ctx.epoch, "visit_id":ctx.visit_id,
		"source_owner":ctx.source_owner, "source_receipts":receipts, "reason":reason}

func _source_row(row: Dictionary, host, allow_exact_physical := false) -> Dictionary:
	var source := row.duplicate(true)
	var request: Variant = source.get("resolver_request")
	if request == null:
		return source
	if not request is Dictionary:
		return {}
	var key: String = request.asset_key
	var recorded: Dictionary = source.get("bindings", {}).get(key, {})
	if request.get("role") == "character_image" and not recorded.has("image_selection_request"):
		var drawable: Dictionary = host._catalog.admit_pc_portrait(recorded, request)
		if drawable.has("scoped_pc_portrait") and host._catalog.texture(drawable) != null:
			# The dispatcher still validates the original actor row, original effect, and page.
			return source
	var selected: Dictionary = host._catalog.picture_selection(request, {"original_site_admitted":true})
	if selected.is_empty() or host._catalog.picture_selection_texture(selected) == null:
		# Prefer admitted current-library original calls. The validated r05
		# CAS descriptor remains a fallback for a missing selection; the
		# dispatcher verifies exact content hashes and native geometry.
		if allow_exact_physical and not recorded.get("files",{}).is_empty() and not source.has("exact_background_viewport"):
			return source
		return {}
	var descriptor: Dictionary = source.bindings[key]
	descriptor["image_selection_request"] = request
	source.bindings[key] = descriptor
	if source.get("portrait_recipe",{}).has("asset"):
		source.portrait_recipe.asset = descriptor
	return source

func _advance_clock(host) -> void:
	if not host._stage._paused:
		live_ms += maxf(0.0, host.get_process_delta_time() * 1000.0)


func _06c_previous_cross_at_window(row: Dictionary, ctx: Dictionary) -> bool:
	if (dispatcher == null or ctx.get("scene") != "s03c_06c.tob"
			or ctx.get("actual_source_owner") != true or ctx.get("actual_source_cursor") != true
			or not dispatcher.render._scope(ctx)):
		return false
	var site: Dictionary = row.origin_site
	var effect: Dictionary = dispatcher.render.active
	var prior: Dictionary = effect.get("scope", {})
	return (site.get("start") == 8086 and site.get("native") == "op114"
		and site.get("sha256") == "54dd62494342003ed3955edc6e0aa5f874cea9b6a3fdc1b956e52f77d2e35529"
		and row.source_operand_values == [0.0, null, 1.0]
		and effect.get("recipe", {}).get("source_native") == "op105"
		and prior.get("source_pc") == 7618
		and prior.get("record_sha256") == "36e04d91b95710b26b47cb6e54f618325c5ea9d31cd01e383e1c91485ab16d81")

func _run_window(row: Dictionary, ctx: Dictionary, host, provider: Variant, run_id: int) -> Dictionary:
	var window = WindowModel.new()
	ctx["verified_actual_source_owner"] = true
	ctx["verified_actual_source_cursor"] = true
	if not window.attach(host._source_ui) or not window.bind_owner(ctx):
		return {"ok":false,"status":"otr_live_window_widget_owner_missing"}
	var result: Dictionary = window.begin(row, ctx)
	while result.get("status") == "otr_window_fade_pending" and serial == run_id:
		await host.get_tree().process_frame
		if serial != run_id:
			break
		if host._stage._paused:
			continue
		var settings := _settings(provider, host)
		if settings.is_empty():
			break
		_advance_clock(host)
		if _06c_previous_cross_at_window(row, ctx):
			# The live caller suspends its outer tick during source waits.
			# Keep this earlier independent page effect on the shared clock
			# while the original window fades.
			var stage_tick: Dictionary = dispatcher.tick(int(live_ms), owner)
			if not stage_tick.get("ok", false):
				window.retire()
				return stage_tick
		ctx.source_settings = settings
		result = window.tick(maxf(0.0,host.get_process_delta_time() * 1000.0),ctx)
	window.retire()
	return result

func _bgm(row: Dictionary, host) -> Dictionary:
	var audio: Dictionary = row.get("exact_audio",{})
	var native: Array = row.source_operand_values
	var local: String = host._catalog.physical_path(audio.get("uri",""))
	if audio.get("number") != 88 or native != [88.0,null,1.0] or local.is_empty() or FastSound.hash_file(local) != audio.get("sha256") or host._catalog.audio(audio.uri) == null:
		return {"ok":false,"status":"otr_live_bgm_exact_source_missing"}
	if not host._muted:
		AudioAdmission.legacy_handoff(host._otr_audio_bridge,host,"bgm")
		host._bgm_successor = ""
		if host._start_sound("bgm",audio.uri,true,0.0,0.0) == null:
			return {"ok":false,"status":"otr_live_bgm_device_submit_failed"}
	return {"ok":true,"status":"otr_live_bgm88_committed","use_id":audio.use_id,"audible_driver":not host._muted,
		"asset_key":audio.asset_key,"physical_sha256":audio.sha256}

func _take_native_chapter_front(program: Dictionary, context: Dictionary, host) -> void:
	if (not program.get("aya_native_entry",false) or context.get("source")!="OTR"
		or context.get("actual_source_owner")!=true or context.get("actual_source_cursor")!=true):
		return
	var stage=host._stage
	var stale: Dictionary=stage._ot_visual_scope
	var old_visit: String=str(stale.get("visit_id",""))
	var current_visit: String=str(context.get("visit_id",""))
	if (stale.get("source")!="OT" or not old_visit.is_valid_int() or not current_visit.is_valid_int()
		or int(old_visit)>=int(current_visit)):
		return
	var old=stage._ot_approx_host
	if old!=null and old.active():
		if (old.scope!=stale or old._busy or old.transition.is_active() or old.model.publication_pending
			or not old.transition.wait_context.is_empty() or not old.effects.camera.is_empty()
			or not old.portrait_zoom_tasks.is_empty()):
			return
		old.release_for_legacy()
		return
	# The prior pixels have already been displayed. Drop only their
	# completed OT renderer identity before attaching the admitted R page.
	stage._ot_visual_scope={}


func _take_completed_window_prefix(row: Dictionary, ctx: Dictionary) -> Dictionary:
	var prefix: String = row.get("aya_approved_ui_prefix","")
	if prefix.is_empty() or verified_window_prefix.get("id")!=prefix:
		return {}
	var seen: Dictionary=verified_window_prefix.scope
	for key in ["source","scene","epoch","visit_id","source_owner"]:
		if seen.get(key)!=ctx.get(key):
			return {}
	var receipt: Dictionary=verified_window_prefix.row
	if receipt.get("source_pc")!=ctx.source_pc or receipt.get("native")!=row.origin_site.native:
		return {}
	verified_window_prefix={}
	return {"ok":true,"status":"otr_window_original_prefix_already_presented","original_status":receipt.status}


func _run_source_hold(row: Dictionary, ctx: Dictionary, host, provider: Variant, run_id: int) -> Dictionary:
	var original: Array=row.source_operand_values
	var pc:=int(row.origin_site.start)
	if ctx.scene!="s03c_17b.tob" or pc not in [2402,2577,2744] or original!=[100.0]:
		return {"ok":false,"status":"otr_text_original_hold_unverified"}
	var until:=int(live_ms)+100
	while int(live_ms)<until and not ctx.source_settings.source_skip_latched:
		await host.get_tree().process_frame
		if serial!=run_id:
			return {"ok":false,"status":"otr_text_original_hold_superseded"}
		if host._stage._paused:
			continue
		_advance_clock(host)
		var settings:=_settings(provider,host)
		if settings.is_empty():
			return {"ok":false,"status":"otr_text_original_hold_settings_missing"}
		ctx.source_settings=settings
	return {"ok":true,"status":"otr_text_original_hold_complete","duration_ms":100}


func _run_flash(row: Dictionary, ctx: Dictionary, host, provider: Variant, run_id: int) -> Dictionary:
	var operands: Array=row.source_operand_values
	var renderer=dispatcher.render
	if (not dispatcher._source_ok(row,ctx) or not dispatcher.model._owner(ctx)
		or ctx.get("aya_native_route_delta")!=true or operands.size()!=2
		or not renderer._integer(operands[0]) or int(operands[0])<6
		or not renderer._integer(operands[1]) or int(operands[1])<0 or int(operands[1])>0xffffff):
		return {"ok":false,"status":"otr_flash_source_parameters_unverified"}
	if not renderer.active.is_empty():
		var previous: Dictionary=renderer._finish(ctx,host._catalog,"original_flash_background_prepare")
		if not previous.get("ok",false):
			return previous
	var ink := {"solid_color":int(operands[1])}
	var prepared: Dictionary=dispatcher.model.prepare_background(ctx,1,ink,dispatcher._background_args(ink))
	if not prepared.get("ok",false):
		return prepared
	var cleared: Dictionary=dispatcher.model.clear_actors(ctx,1)
	if not cleared.get("ok",false):
		return cleared
	if ctx.source_settings.source_skip_latched:
		return {"ok":true,"status":"otr_flash_source_entry_skip"}
	var completions: Array[Dictionary]=[]
	for leg in [1,2]:
		var exact:=row.merged({"aya_flash_leg":leg})
		ctx.source_now_ms=int(live_ms)
		var result: Dictionary=renderer.submit(exact,ctx,int(live_ms),ctx.source_settings,host._catalog)
		if not result.get("ok",false):
			return result
		while not renderer.active.is_empty() and serial==run_id:
			await host.get_tree().process_frame
			if serial!=run_id:
				return {"ok":false,"status":"otr_flash_source_owner_superseded"}
			if host._stage._paused:
				continue
			_advance_clock(host)
			var settings:=_settings(provider,host)
			if settings.is_empty():
				return {"ok":false,"status":"otr_flash_source_settings_unavailable"}
			ctx.source_settings=settings
			result=renderer.wait_original(ctx,int(renderer.active.owner),int(live_ms),settings,host._catalog)
			if not result.get("ok",false):
				return result
		completions.append(result)
	return {"ok":true,"status":"otr_flash_source_two_phase_complete","phases":completions,
		"stage_color":int(operands[1]),"durations":[int(operands[0])/6*4,int(operands[0])/6*2]}


func run(location: Dictionary, action: Dictionary, host, provider: Variant) -> Dictionary:
	var program: Dictionary = action.program
	var context: Dictionary = action.otr_live_visual_context
	for key: String in ["source","scene","epoch","visit_id"]:
		if context.get(key) != location.get(key):
			return _receipt(program,context,false,[],"otr_live_scope_mismatch")
	var chapter_tail: bool = program.get("chapter_tail",false)
	var tail_start := int(program.get("lead_count",0))
	var settings := _settings(provider, host)
	if settings.is_empty():
		return _receipt(program,context,false,[],"otr_live_settings_unverified")
	var queue: Array[Dictionary] = []
	for row: Dictionary in program.source_records:
		var prepared := _source_row(row, host, program.get("aya_native",false))
		if not prepared.is_empty() and program.get("aya_native",false) and row.has("aya_returns_to_hospital"):
			var prior := _source_row(row.aya_returns_to_hospital,host,true)
			if prior.is_empty():
				prepared = {}
			else:
				prepared["aya_returns_to_hospital"]=prior
		if prepared.is_empty():
			return _receipt(program,context,false,[],"otr_live_exact_picture_not_admitted:"+str(row.origin_site.start))
		queue.append(prepared)
	if chapter_tail:
		if queue.size()!=10+tail_start:
			return _receipt(program,context,false,[],"otr_tail_row_count_unverified")
		var title_choice: Dictionary = host._catalog.picture_selection(queue[tail_start+1].resolver_request,{"original_site_admitted":true})
		var title_parts: Array = title_choice.get("rendition",{}).get("parts",[])
		if title_parts.size()!=1 or title_parts[0].get("sha256")!=program.title_cas_sha256:
			return _receipt(program,context,false,[],"otr_tail_shared_title_hash_unverified")
		var preflight: Dictionary = MixedAudio.chapter_tail_preflight(queue,tail_start,context,host,provider)
		if not preflight.get("ok",false):
			return _receipt(program,context,false,[],preflight.get("status","otr_tail_audio_unproved"))
		queue[tail_start+4]["chapter_tail_outgoing"] = preflight.get("outgoing",{})
	if not same_owner(location) or owner.get("source_owner") != context.source_owner:
		retire()
		owner = context.duplicate(true)
		dispatcher = Dispatcher.new(host._stage,Actor.new(),host._catalog)
		_take_native_chapter_front(program,context,host)
		var bound: Dictionary
		if program.has("completed_20a_front") and context.scene == "s03c_20a.tob" and dispatcher.render.preview._stage_ready():
			bound = dispatcher.model.bind_completed_front_owner(owner)
		else:
			if program.get("aya_native_entry",false) and dispatcher.render.preview._stage_ready() \
					and host._stage.snapshot().get("background",{}).is_empty() \
					and host._stage.snapshot().get("layers",{}).is_empty():
				# Empty product stage is actually black; it carries no
				# fabricated prepared bank or inherited actors.
				var black := {"background":{"asset":{"solid_color":0},"args":{"canvas":[800,600],"rect":[0,0,800,600]}},
					"layers":{},"layouts":{}}
				if host._stage._chapter_visual()._install(black,host._catalog):
					bound = dispatcher.bind_live_visible(owner)
			else:
				bound = dispatcher.bind_live_visible(owner)
		if not bound.get("ok", false):
			retire()
			return _receipt(program,context,false,[],str(bound.get("status")))
	var original: Dictionary = host._stage.snapshot()
	if program.has("completed_20a_front"):
		var restored := _completed_20a_front(context, program, host)
		if restored.is_empty():
			retire()
			if host._stage.snapshot() != original:
				host._stage.clear()
				host._stage.restore(original,host._catalog)
			return _receipt(program,context,false,[],"otr_20a_completed_front_unverified")
		queue.assign([restored])
	var anchor: Dictionary = program.get("aya_source_front_anchor",{})
	if (program.get("aya_native",false) and not anchor.is_empty() and (
			not dispatcher.model._verified(dispatcher.model.logical_front) or
			(context.scene=="s03c_08a.tob" and dispatcher.model.logical_frame(0).get("background",{}).get("asset",{}).get("asset_key")!="OTR:pic.lpk:bg76.elg"))):
		if not _aya_bind_prior_front(program,anchor,context,host):
			return _receipt(program,context,false,[],"otr_aya_observed_prior_front_not_rebuilt")
	var compiled_front: Dictionary = program.get("aya_checkpoint_front",program.get("aya_prior_stage_repair",{}))
	var needs_front: bool = not dispatcher.model._verified(dispatcher.model.logical_front)
	if needs_front and program.has("aya_observed_saved_front") and _saved_168_front_matches(program.aya_observed_saved_front,context,host):
		compiled_front=program.aya_observed_saved_front
	if needs_front and not compiled_front.get("settled_camera_background",{}).is_empty():
		compiled_front=_admit_saved_camera_endpoint(program,compiled_front,context,host)
	if not compiled_front.is_empty() and dispatcher.render.active.is_empty():
		_bind_compiled_front(program,compiled_front,context,host,needs_front)
	if (program.get("aya_native",false) and program.get("requires_native_front",false)
		and not dispatcher.model._verified(dispatcher.model.logical_front)):
		return _receipt(program,context,false,[],"otr_aya_native_front_not_in_custody")
	var ui_before := {"visible":host._source_ui.dialogue.visible,"alpha":host._source_ui.dialogue.modulate.a,
		"name":host._source_ui.nameplate.visible}
	var run_id := serial
	var audio_steps: Array[String] = []
	running = true
	var receipts: Array[Dictionary] = []
	var reason := ""
	for row: Dictionary in queue:
		if serial != run_id:
			return _receipt(program,context,false,receipts,"otr_live_owner_superseded")
		var site: Dictionary = row.origin_site
		var ctx := context.duplicate(true)
		ctx.merge({"source_pc":site.start,"record_sha256":site.sha256,"source_settings":settings,
			"source_now_ms":int(live_ms)},true)
		if chapter_tail:
			ctx["chapter_donor_tail"] = true
			if tail_start>0 and site.start==queue[tail_start].origin_site.start:
				# Roll back to the actual front preserved after the inherited wait,
				# never to the in-flight page that preceded that original wait.
				original=host._stage.snapshot()
		if program.get("tone_rule") == "06c_bg20c_zero":
			ctx["source_tone_state_verified"] = true
			ctx["source_actor_effect_word"] = 0
		if program.get("aya_native_page_barrier",false):
			ctx["aya_native_page_barrier"]=true
		if program.get("aya_native",false):
			ctx["aya_native_route_delta"]=true
			if row.get("aya_observed_neutral_actor",false):
				ctx["source_tone_state_verified"]=true
				ctx["source_actor_effect_word"]=0
		var result: Dictionary
		match site.native:
			"completed_20a_front":
				result = row.receipt
			"op4":
				var word := AyaGalleryWords.expected(ctx.scene,int(site.start))
				if (ctx.get("aya_native_route_delta")==true and word.size()==2 and site.sha256==word[1]
					and row.get("aya_gallery_constant_write",{}).get("index")==word[0]
					and row.get("aya_gallery_constant_write",{}).get("value")==1):
					result={"ok":true,"status":"otr_aya_gallery_write_pending","index":word[0],"value":1,"record_sha256":site.sha256}
				else:
					result={"ok":false,"status":"otr_aya_gallery_word_unverified"}
			"op112":
				result = await _run_flash(row,ctx,host,provider,run_id)
			"op20":
				result = await _run_source_hold(row,ctx,host,provider,run_id)
			"op28":
				var pin := {"size":30,"source_pc":site.start,"record_sha256":site.sha256}
				var line := {"scene":ctx.scene,"source":ctx.source,"step":program.before_line}
				if (not preload("res://formal/otr_visual_live_session.gd").valid_20a_font(line,pin)
					or not dispatcher.render._same(row.source_operand_values,[30,null,null,null])):
					result={"ok":false,"status":"otr_text_style_original_call_unverified"}
				else:
					result={"ok":true,"status":"otr_source_line_font_pending","size":30,"record_sha256":site.sha256}
			"op114","op115":
				result = _take_completed_window_prefix(row,ctx)
				if result.is_empty():
					result = await _run_window(row,ctx,host,provider,run_id)
			"op116","op117","op119","op121","op122","op125":
				if row.has("verified_audio_program_id"):
					result = await MixedAudio.run(row,ctx,host,provider)
					var independent_old_se: bool = (program.get("aya_native_page_barrier",false) and
						site.native=="op119" and not queue.any(func(entry: Dictionary) -> bool:
							return entry.origin_site.native in ["op121","op125"]))
					if ((program.get("aya_native",false) and row.get("aya_audio_hold_safe",false) or independent_old_se)
							and result.get("status") in ["otr_mixed_timed_bgm_prior_not_native",
								"otr_mixed_se_prior_legacy_slot_unproved","otr_mixed_se_clear_prior_slot_unproved"]):
						# Preserve the still-unproved legacy lane and its old
						# action. Never count the sound as committed.
						result={"ok":true,"status":"otr_aya_audio_held_while_stage_independent","audio_hold":result,"audio_committed":false}
					if result.get("status")=="otr_mixed_timed_bgm_prior_not_native" and row.get("09b_nonblocking_bgm_image_independence")==true and ctx.scene=="s03c_09b.tob" and int(site.start)==3647 and row.source_operand_values==[50.0,1000.0,1.0]:
						# The original audio command returns immediately and the following
						# source stage command does not consume its result. Keep audio
						# held independently and let the exact stage window progress.
						result = {"ok":true,"status":"otr_bgm_held_while_stage_independent","audio_hold":result,"audio_committed":false}
					if context.get("historical_06c",false) and program.id=="otr-visual-mixed:s03c_06c.tob:8026-8435" and int(site.start) in [8038,8056] and result.get("status") in ["otr_mixed_timed_bgm_prior_not_native","otr_mixed_se_clear_prior_slot_unproved","otr_mixed_se_prior_legacy_slot_unproved"]:
						# Both exact source instructions return before the independent
						# native visual commands. Preserve the unproved audio prior.
						result={"ok":true,"status":"otr_06c_audio_held_while_stage_independent","audio_hold":result,"audio_committed":false}
					if result.get("ok",false) and result.get("audio_committed",true):
						var exact_old: Dictionary = program.get("legacy_audio_by_source_pc",{})
						for id: String in exact_old:
							if exact_old[id] == site.start:
								audio_steps.append(id)
				else:
					result = _bgm(row,host)
			_:
				if dispatcher.render.active.is_empty() and dispatcher.portrait.active_count(0)+dispatcher.portrait.active_count(1)>0:
					dispatcher.tick_actors(int(live_ms),owner)
				result = dispatcher.run(row,ctx)
				while result.get("status") in ["otr_renderer_running","source_task_busy"] and serial == run_id:
					await host.get_tree().process_frame
					if serial != run_id:
						break
					if host._stage._paused:
						continue
					_advance_clock(host)
					settings = _settings(provider,host)
					if settings.is_empty():
						break
					ctx.source_settings = settings
					ctx.source_now_ms = int(live_ms)
					if site.native == "op85":
						dispatcher.tick_actors(int(live_ms),owner)
					result = dispatcher.run(row,ctx)
		if serial != run_id:
			return _receipt(program,context,false,receipts,"otr_live_owner_superseded")
		if result.has("previous_completion_stage"):
			original=result.previous_completion_stage
			result.erase("previous_completion_stage")
		receipts.append({"source_pc":site.start,"native":site.native,"request":row.get("resolver_request"),
			"status":result.get("status"),"receipt":result})
		if not result.get("ok",false) or result.get("status") in ["otr_renderer_running","source_task_busy","otr_window_fade_pending"]:
			reason = "%s:%s" % [site.start,result.get("status")]
			break
	running = false
	if reason.is_empty() and program.get("20a_phase","")=="white":
		var current: Dictionary = host._stage.snapshot().get("background",{}).get("asset",{})
		if current.get("solid_color")!=16777215 or not current.get("files",{}).is_empty():
			reason="otr_20a_original_white_page_not_committed"
	var tail_front: Dictionary = {}
	if chapter_tail and reason.is_empty():
		var drawn: Dictionary = host._stage.snapshot()
		var title_request: Dictionary = queue[tail_start+1].resolver_request
		var title: Dictionary = host._catalog.picture_selection(title_request,{"original_site_admitted":true})
		var part: Variant = title.get("rendition",{}).get("parts",[])
		var spare_clear: bool = dispatcher.model.pages[dispatcher.model.logical_spare].actor_bank_verified \
			and dispatcher.portrait.layers(dispatcher.model.logical_spare).is_empty()
		if drawn.get("background",{}).get("asset",{}).get("solid_color") != 0 \
				or not drawn.get("layers",{}).is_empty() or not spare_clear \
				or not part is Array or part.size()!=1 or part[0].get("sha256")!=program.title_cas_sha256:
			reason = "otr_chapter_tail_front_not_committed"
		else:
			tail_front = {"solid_color":0,"front_clear":true,"spare_clear":true,
				"picture_sha256":part[0].sha256,"physical_page":dispatcher.model.visible_front,
				"black_submit_pc":queue[tail_start+5].origin_site.start,"black_wait_pc":queue[tail_start+6].origin_site.start}
	if not reason.is_empty():
		retire()
		host._stage.clear()
		host._stage.restore(original,host._catalog)
		host._source_ui.dialogue.visible = ui_before.visible
		host._source_ui.dialogue.modulate.a = ui_before.alpha
		host._source_ui.nameplate.visible = ui_before.name
	return _receipt(program,context,reason.is_empty(),receipts,reason).merged({"completed_audio_legacy_steps":audio_steps,"tail_front":tail_front},true)

func _saved_168_front_matches(pin: Dictionary, context: Dictionary, host) -> bool:
	if (context.get("schema")!="otr-live-visual-bookmark/1" or context.get("scene")!="s03c_09b.tob"
		or int(pin.get("after_pc",-1))!=8442 or pin.get("actors",[]).size()!=1):
		return false
	var frame: Dictionary=host._stage.snapshot()
	var current: Dictionary=frame.get("background",{})
	var actor: Dictionary=frame.get("layers",{}).get("0:0",{})
	var image: Dictionary=actor.get("asset",{})
	var backdrop: Dictionary=current.get("asset",{})
	return (backdrop.get("asset_key")=="OTR:pic.lpk:bg86d.elg"
		and int(backdrop.get("image_selection_request",{}).get("use_id",-1))==700688
		and frame.get("layers",{}).size()==1 and image.get("asset_key")=="OTR:chr.lpk:sak02d.elg"
		and int(image.get("image_selection_request",{}).get("use_id",-1))==700709
		and dispatcher.render._stage_rect_matches(actor.get("rect"),[167,176,425,574])
		and actor.get("opacity")==1)


func _admit_saved_camera_endpoint(program: Dictionary, pin: Dictionary, context: Dictionary, host) -> Dictionary:
	var wait: Dictionary=program.get("source_records",[]).front().get("origin_site",{})
	if (context.get("schema")!="otr-live-visual-bookmark/1" or context.get("scene")!="s03c_16a.tob"
		or program.get("after_line")!="line-85" or pin.get("actors")!=[]
		or wait.get("native")!="op57" or int(wait.get("start",-1))!=15312
		or wait.get("sha256")!="419c2c692c0ba31a4e9b01be4b404a1b8e2b651ea4f394c25f804e96572d2d27"):
		return pin
	var goal: Dictionary=pin.settled_camera_background
	var checked:=_checkpoint_background(goal,int(pin.after_pc),context,host)
	var stage: Dictionary=host._stage.snapshot()
	var saved: Dictionary=stage.get("background",{})
	var art: Dictionary=saved.get("asset",{})
	if (checked.is_empty() or checked.asset.get("asset_key")!="OTR:pic.lpk:bg03.elg"
		or not dispatcher.render._same(art.get("image_selection_request"),checked.asset.get("image_selection_request"))
		or not dispatcher.render._same(saved.get("args",{}).get("rect"),checked.args.rect)
		or not stage.get("layers",{}).is_empty()):
		return pin
	return pin.merged({"background":goal},true)


func _checkpoint_background(pin: Dictionary, after_pc: int, context: Dictionary, host) -> Dictionary:
	var rect: Array = pin.get("rect",[])
	var args := {"canvas":[800,600],"rect":rect}
	var asset := {}
	if pin.has("solid_color") and rect==[0.0,0.0,800.0,600.0]:
		asset={"solid_color":int(pin.solid_color)}
	elif pin.has("image"):
		var row := _source_row(pin.image,host,true)
		if row.is_empty() or row.scene!=context.scene or int(row.origin_site.start)>=after_pc:
			return {}
		asset=row.get("bindings",{}).get(row.resolver_request.asset_key,{}).duplicate(true)
		if asset.is_empty() or rect.size()!=4 or not host._catalog.texture(asset):
			return {}
		var sizes: Array = asset.get("geometry",{}).get("native_size",[])
		if sizes.size()!=2:
			return {}
		if pin.get("zoom",false):
			if (rect[0]>0 or rect[1]>0 or rect[2]>8192 or rect[3]>8192
				or rect[0]+rect[2]<799.999 or rect[1]+rect[3]<599.999):
				return {}
		elif rect[2]!=sizes[0] or rect[3]!=sizes[1]:
			return {}
		if pin.get("crop",false):
			args["source_native_background_clip"]=true
		elif rect!=[0.0,0.0,800.0,600.0]:
			return {}
		if pin.get("gray",false):
			asset["ot_portrait_effect_word"]=1
	else:
		return {}
	return {"asset":asset,"args":args}


func _install_checkpoint_page(candidate, pin: Dictionary, after_pc: int, at: Dictionary, host, group: int) -> bool:
	if pin.has("background"):
		var bg := _checkpoint_background(pin.background,after_pc,at,host)
		if bg.is_empty() or not candidate.model.prepare_background(at,group,bg.asset,bg.args).get("ok",false):
			return false
	if not pin.has("actors"):
		return true
	var page: int = candidate.model.physical(group)
	if not candidate.model.clear_actors(at,group).get("ok",false):
		return false
	var included := {}
	for spec: Dictionary in pin.actors:
		var origin := _source_row(spec.get("origin",{}),host,true)
		var slot := int(spec.get("slot",-1))
		var layout: Array = spec.get("layout",[])
		var alpha := int(spec.get("alpha",-1))
		if (origin.is_empty() or origin.scene!=at.scene or int(origin.origin_site.start)>=after_pc
			or included.has(slot) or slot not in range(6) or layout.size()!=2 or alpha not in range(256)):
			return false
		included[slot]=true
		var actor: Dictionary = origin.portrait_recipe.get("asset",{})
		if actor.is_empty() or host._catalog.texture(actor)==null:
			return false
		if not candidate.portrait.load_actor(page,slot,0,actor,origin.portrait_recipe.path,0).get("ok",false):
			return false
		if not candidate.portrait.retail_stage_anchor(page,slot,0,Vector2i(int(layout[0]),int(layout[1]))).get("ok",false):
			return false
		if spec.get("gray",false) and not candidate.portrait.apply_source_grayscale(page,0,slot).get("ok",false):
			return false
		if not candidate.portrait.apply_aya_pose(page,0,slot,alpha,float(spec.get("zoom",1.0)),
			float(spec.get("rotation",0.0))).get("ok",false):
			return false
	return true


func _bind_compiled_front(program: Dictionary, pin: Dictionary, context: Dictionary, host, needs_front: bool) -> bool:
	var scoped: bool = (program.get("aya_native",false) and program.get("scope_grade")=="original_linear_r_route_delta"
		and pin.get("after_pc")==program.get("after_pc")) or (
			program.get("aya_prior_stage_repair",{})==pin and pin.get("after_line")==program.after_line
			and pin.get("host_anchor")==program.host_anchor)
	var after_pc := int(pin.get("after_pc",-1))
	if (not scoped or int(pin.get("begin_pc",0))<=0 or int(pin.begin_pc)>=after_pc
		or not dispatcher.render.preview._stage_ready() or dispatcher.camera.owns_jobs()):
		return false
	var spare: Dictionary = pin.get("spare",{}).duplicate(true)
	var page: Dictionary = dispatcher.model.pages[dispatcher.model.logical_spare]
	if page.background_verified:
		spare.erase("background")
	if page.actor_bank_verified:
		spare.erase("actors")
	var at := context.merged({"aya_native_route_delta":true,"source_now_ms":int(live_ms)},true)
	if not needs_front or not pin.has("background") or not pin.has("actors"):
		if spare.is_empty():
			return false
		var before: Dictionary = dispatcher.model.checkpoint()
		if _install_checkpoint_page(dispatcher,spare,after_pc,at,host,1):
			return true
		dispatcher.model.rollback_checkpoint(before)
		return false
	var candidate = Dispatcher.new(host._stage,Actor.new(),host._catalog)
	if (not candidate.model.bind_completed_front_owner(at).get("ok",false)
		or not _install_checkpoint_page(candidate,pin,after_pc,at,host,0)
		or not _install_checkpoint_page(candidate,pin.get("spare",{}),after_pc,at,host,1)):
		return false
	var before: Dictionary = host._stage.snapshot()
	var ending: Dictionary = candidate.model.visible_frame()
	if not host._stage._chapter_visual()._install(ending,host._catalog) or not candidate.render._visible_matches(ending):
		candidate.retire()
		host._stage.clear()
		host._stage.restore(before,host._catalog)
		return false
	dispatcher.retire()
	dispatcher=candidate
	return true


func _aya_bind_prior_front(program: Dictionary, anchor: Dictionary, context: Dictionary, host) -> bool:
	# Native old-page recovery is confined to these two observed source
	# dialogue waits. Keep the active presentation untouched while preparing
	# the verified picture and physical actor slots.
	var scene: String = context.scene
	var id: String = program.id
	var rail := scene=="s03c_08a.tob" and id=="otr-aya-native:s03c_08a.tob:10640-11003"
	var mall := scene=="s03c_11c.tob" and id=="otr-aya-native:s03c_11c.tob:21245-21366"
	var hospital := scene=="s03c_16b.tob" and id=="otr-aya-native:s03c_16b.tob:13902-14101"
	if not (rail or mall or hospital):
		return false
	var bg: Dictionary = _source_row(anchor.get("background",{}),host,true)
	if bg.is_empty() or bg.origin_site.start!=(9172 if rail else 16275 if mall else 10073):
		return false
	var background: Dictionary = bg.bindings.get(bg.resolver_request.asset_key,{})
	if background.get("asset_key")!=("OTR:pic.lpk:bg76.elg" if rail else "OTR:pic.lpk:bg54.elg" if mall else "OTR:pic.lpk:bg92.elg"):
		return false
	var prior_actors: Array = anchor.get("actors",[])
	if prior_actors.size()!=(0 if rail else 2 if mall else 1):
		return false
	var at := context.merged({"aya_native_route_delta":true,"source_now_ms":int(live_ms)},true)
	var candidate = Dispatcher.new(host._stage,Actor.new(),host._catalog)
	if not candidate.model.bind_completed_front_owner(at).get("ok",false):
		return false
	if (not candidate.model.prepare_background(at,0,background,{"canvas":[800,600],"rect":[0,0,800,600]}).get("ok",false)
		or not candidate.model.clear_actors(at,0).get("ok",false)):
		return false
	for spec: Dictionary in prior_actors:
		var source := _source_row(spec.origin,host,true)
		if source.is_empty():
			return false
		var wanted: Dictionary = {"20987":[0,2,"OTR:chr.lpk:ai_01g.elg"],"21128":[1,1,"OTR:chr.lpk:kan01e.elg"],
			"13473":[0,0,"OTR:chr.lpk:kaz04a.elg"]}
		var proof: Array = wanted.get(str(int(source.origin_site.start)),[])
		var asset: Dictionary = source.portrait_recipe.asset
		if (proof.size()!=3 or spec.slot!=proof[0] or spec.placement!=proof[1] or asset.get("asset_key")!=proof[2]
			or host._catalog.texture(asset)==null):
			return false
		if not candidate.portrait.load_actor(0,int(spec.slot),0,asset,source.portrait_recipe.path,int(spec.placement),0,mall).get("ok",false):
			return false
	var old: Dictionary = host._stage.snapshot()
	var target: Dictionary = candidate.model.visible_frame()
	if not host._stage._chapter_visual()._install(target,host._catalog) or not candidate.render._visible_matches(target):
		candidate.retire()
		host._stage.clear()
		host._stage.restore(old,host._catalog)
		return false
	dispatcher.retire()
	dispatcher=candidate
	return true


func _legacy_raster(asset: Dictionary) -> String:
	return str(asset.get("files",{}).get("main","")).get_file().get_basename()


func _recover_aya_legacy_single_portrait(pin: Dictionary, scope: Dictionary, reference: Dictionary, host) -> bool:
	if scope.scene!="s03c_19a.tob" or reference.get("step")!="line-128" or pin.get("after_pc")!=22081:
		return false
	var stage = host._stage
	var prior: Dictionary = stage.snapshot()
	var old_bg: Dictionary = prior.get("background",{})
	var args: Dictionary = old_bg.get("args",{})
	var layers: Dictionary = prior.get("layers",{})
	var legacy: Dictionary = pin.legacy
	var old_actor: Dictionary = layers.get(legacy.actor_layer,{})
	var old_asset: Dictionary = old_actor.get("asset",{})
	var spec: Dictionary = pin.actors[0]
	var candidate = Dispatcher.new(stage,Actor.new(),host._catalog)
	var proof: Dictionary = spec.origin.resolver_request
	if (not candidate.render.preview._stage_ready() or layers.size()!=1
		or args.get("fit")!="contain" or not candidate.render._same(args.get("canvas"),[1920,1080])
		or _legacy_raster(old_bg.get("asset",{}))!=legacy.background_file
		or old_asset.get("asset_key")!=proof.asset_key or _legacy_raster(old_asset)!=legacy.actor_file
		or not candidate.render._same(old_asset.get("image_selection_request"),proof)
		or old_asset.has("otr_actor_transform") or old_actor.get("opacity")!=1.0 or old_actor.get("z")!=10
		or not candidate.render._same(old_actor.get("canvas"),[1920,1080])
		or not candidate.render._stage_rect_matches(old_actor.get("rect"),legacy.actor_rect)):
		return false
	var at := scope.merged({"actual_source_owner":true,"actual_source_cursor":true,
		"aya_native_route_delta":true,"source_now_ms":0},true)
	if (not candidate.model.bind_completed_front_owner(at).get("ok",false)
		or not _install_checkpoint_page(candidate,pin,int(pin.after_pc),at,host,0)):
		candidate.retire()
		return false
	var target: Dictionary = candidate.model.visible_frame()
	var native: Dictionary = target.get("layers",{}).get("0:0",{})
	if (not candidate.render._same(native.get("rect"),pin.retail_actor_rect)
		or not stage._chapter_visual()._install(target,host._catalog) or not candidate.render._visible_matches(target)):
		candidate.retire()
		stage.clear()
		stage.restore(prior,host._catalog)
		return false
	retire()
	dispatcher=candidate
	owner=at
	return true


func _recover_aya_snow_bookmark(pin: Dictionary, scope: Dictionary, reference: Dictionary, host) -> bool:
	var lines := {"line-19":5554,"line-20":5640,"line-21":5768}
	if scope.scene!="s03c_15a.tob" or pin.get("after_pc",-1)!=lines.get(reference.get("step"),-2):
		return false
	var snow_site: Dictionary = pin.get("original_snow",{})
	if (snow_site.get("start")!=5378 or snow_site.get("native")!="op62"
		or snow_site.get("sha256")!="dadde2427c0e5f5eecf31a6ed6abd8f70b96431af843c17d7991862db3bf3864"):
		return false
	var stage = host._stage
	var fresh = Dispatcher.new(stage,Actor.new(),host._catalog)
	var prior: Dictionary = stage.snapshot()
	var shown: Dictionary = prior.get("background",{})
	var shown_use: Dictionary = shown.get("asset",{}).get("image_selection_request",{})
	var native: Dictionary = pin.background.image.resolver_request
	var geometry: Dictionary = shown.get("args",{})
	var layers: Dictionary = prior.get("layers",{})
	if (not fresh.render.preview._stage_ready() or not fresh.render._same(geometry.get("canvas"),[800,600])
		or not fresh.render._stage_rect_matches(geometry.get("rect"),[0,0,800,600])):
		return false
	var proper: bool = fresh.render._same(shown_use,native) and layers.is_empty()
	var old: Dictionary = layers.get("0:3",{})
	var previous: bool = (fresh.render._same(shown_use,pin.legacy_gray_background_use)
		and layers.size()==1 and old.get("asset",{}).get("asset_key")=="OTR:chr.lpk:cin203.elg"
		and int(old.get("asset",{}).get("ot_portrait_effect_word",0))==1
		and fresh.render._same(old.get("canvas"),[800,600])
		and fresh.render._stage_rect_matches(old.get("rect"),[-304,183,304,234]))
	if not proper and not previous:
		return false
	var at := scope.merged({"actual_source_owner":true,"actual_source_cursor":true,
		"aya_native_route_delta":true,"source_now_ms":0},true)
	if (not fresh.model.bind_completed_front_owner(at).get("ok",false)
		or not _install_checkpoint_page(fresh,pin,int(pin.after_pc),at,host,0)):
		fresh.retire()
		return false
	var target: Dictionary = fresh.model.visible_frame()
	if (not stage._chapter_visual()._install(target,host._catalog) or not fresh.render._visible_matches(target)
		or (host._ota_effects_enabled and not fresh.render.snow.start(fresh.model.visible_front,0,true))):
		fresh.retire()
		stage.clear()
		stage.restore(prior,host._catalog)
		return false
	retire()
	dispatcher=fresh
	owner=at
	fresh.render.snow.update(0,fresh.model.visible_front,false)
	return true


func recover_aya_saved_cg(candidate: Dictionary, reference: Dictionary, host) -> bool:
	var pin: Dictionary = candidate.get("pin",{})
	var scope: Dictionary = candidate.get("scope",{})
	if (scope.get("source")!="OTR" or scope.get("scene")!=reference.get("scene")
		or scope.get("epoch")!=reference.get("epoch") or scope.get("visit_id")!=reference.get("visit_id")):
		return false
	if pin.get("state_kind")=="completed_original_snowy_stage_bookmark":
		return _recover_aya_snow_bookmark(pin,scope,reference,host)
	if pin.get("state_kind")=="completed_original_single_portrait_legacy_saved_projection":
		return _recover_aya_legacy_single_portrait(pin,scope,reference,host)
	if pin.get("state_kind")!="completed_fullscreen_original_cg_with_empty_foreground":
		return false
	var pcs: Array=pin.get("original_pcs",[])
	if pcs.size()!=4 or int(pcs[3])>=int(pin.get("after_pc",-1)):
		return false
	var stage=host._stage
	var current: Dictionary=stage.snapshot()
	var actual: Dictionary=current.get("background",{})
	var wanted := _checkpoint_background(pin.background,int(pin.after_pc),scope,host)
	if wanted.is_empty():
		return false
	var cover = Dispatcher.new(stage,Actor.new(),host._catalog)
	var expected: Dictionary=wanted.asset
	var shown: Dictionary=actual.get("asset",{})
	if (shown.get("asset_key")!=expected.get("asset_key")
		or not cover.render._same(shown.get("image_selection_request"),expected.get("image_selection_request"))
		or shown.get("ot_portrait_effect_word",0)!=expected.get("ot_portrait_effect_word",0)):
		return false
	var args: Dictionary=actual.get("args",{})
	var layers: Dictionary=current.get("layers",{})
	if cover.render._same(args.get("rect"),[0,0,800,600]):
		return layers.is_empty()
	# Old product saves displayed the same bound CG through generic layouts.
	# Leave any unmatched source picture or unrelated layer structure alone.
	if (scope.scene!="s03c_19a.tob" or not cover.render._same(args.get("canvas"),[1920,1080])
		or args.get("fit")!="contain" or not cover.render.preview._stage_ready()):
		return false
	if not layers.is_empty():
		var legacy_actor: Dictionary=layers.get("3.0",{})
		if (layers.size()!=1 or legacy_actor.get("asset",{}).get("asset_key")!="OTR:chr.lpk:ai_01g.elg"
			or not cover.render._same(legacy_actor.get("canvas"),[1920,1080])
			or not cover.render._stage_rect_matches(legacy_actor.get("rect"),[630,41,659,1039])):
			return false
	var cleaned := {"background":wanted,"layers":{},"layouts":{}}
	if not stage._chapter_visual()._install(cleaned,host._catalog) or not cover.render._visible_matches(cleaned):
		stage.clear()
		stage.restore(current,host._catalog)
		return false
	return true


func recover_aya_native_front(candidate: Dictionary, host) -> bool:
	var context: Dictionary = candidate.get("context",{})
	var program: Dictionary = candidate.get("program",{})
	if (context.get("source")!="OTR" or context.get("actual_source_owner")!=true
			or context.get("actual_source_cursor")!=true or not program.get("aya_native_entry",false)
			or program.get("before_line")!="line-2"):
		return false
	var chapter = host._stage._chapter_visual()
	var before: Dictionary = host._stage.snapshot()
	_take_native_chapter_front(program,context,host)
	var stage_owner = Dispatcher.new(host._stage,Actor.new(),host._catalog)
	if not stage_owner.render.preview._stage_ready():
		return false
	# The bookmark points at displayed line 2 after the original entry
	# animation. Rebuild its stable physical pages. Existing sound, dialogue
	# and source input remain at the bookmark's actual boundary.
	var old: Dictionary = chapter._capture()
	if old.get("background",{}).is_empty() and old.get("layers",{}).is_empty():
		var black := {"background":{"asset":{"solid_color":0},"args":{"canvas":[800,600],"rect":[0,0,800,600]}},
			"layers":{},"layouts":{}}
		if not chapter._install(black,host._catalog):
			return false
	if not stage_owner.bind_live_visible(context).get("ok",false):
		return false
	var settings := {"effects_enabled":true,"source_skip_latched":true,"actor_animation_enabled":false,
		"pump_ok":true}
	var completed := true
	for row: Dictionary in program.get("source_records",[]):
		var native: String = row.origin_site.native
		if native in ["op114","op115","op116","op117","op119","op121","op122"]:
			continue
		var source := _source_row(row,host,true)
		if source.is_empty():
			completed=false
			break
		var ctx := context.merged({"source_pc":row.origin_site.start,"record_sha256":row.origin_site.sha256,
			"source_now_ms":0,"source_settings":settings},true)
		if row.get("aya_observed_neutral_actor",false):
			ctx["source_tone_state_verified"]=true
			ctx["source_actor_effect_word"]=0
		if not stage_owner.run(source,ctx).get("ok",false):
			completed=false
			break
	completed = completed and stage_owner.model._verified(stage_owner.model.visible_front) \
		and stage_owner.render._visible_matches(stage_owner.model.visible_frame())
	if not completed:
		stage_owner.retire()
		host._stage.clear()
		host._stage.restore(before,host._catalog)
		return false
	retire()
	dispatcher=stage_owner
	owner=context
	return true


func recover_06c_completed_front(context: Dictionary, proof: Dictionary, legacy_stage: Dictionary, host) -> bool:
	if not context.get("historical_06c",false) or context.get("scene")!="s03c_06c.tob" or proof.get("schema")!="otr-06c-completed-line2-front/1" or proof.get("display")!="line-2" or proof.get("wait_pc")!=2224 or proof.get("empty_front_actors")!=true:
		return false
	var raw: Dictionary = proof.get("native_background",{})
	var request: Dictionary = raw.get("resolver_request",{})
	if request!={"source":"OTR","scene":"s03c_06c.tob","site":"s03c_06c.tob@2062","use_id":700018.0,"asset_key":"OTR:pic.lpk:bg51b.elg","role":"background_image"}:
		return false
	var restored: Dictionary = host._stage.snapshot()
	var current: Dictionary=restored.get("background",{}).get("asset",{})
	var current_id: String=current.get("asset_key","")
	var old_bg: String = legacy_stage.get("background",{}).get("asset",{}).get("files",{}).get("main","").get_file()
	var old_slots: Dictionary = legacy_stage.get("layers",{})
	var old_first: Dictionary = old_slots.get("0.0",{}).get("asset",{}).get("files",{})
	var old_second: Dictionary = old_slots.get("1.0",{}).get("asset",{}).get("files",{})
	# Only the verified output of the old projection, or an already exact
	# current empty actor page, may be reconstructed by this scoped helper.
	var known_legacy := (
		old_bg=="3fc6cc985756d6492733bcfe91a15b1a35cbae133b8f985c63a4abdbcc9aad63.png" and old_slots.size()==2
		and str(old_first.get("base","")).ends_with("e9914872cf0803ee955f0c4e13946e3bd4a827b02d00d6458d9232e16a9fc2e2.png")
		and str(old_first.get("patch","")).ends_with("4b7ff844ade93961df2c628dfe5f21030aaa8dfc8075b1698d56547d2b3e82d5.png")
		and str(old_second.get("main","")).ends_with("bd21385c652dbd0fbba4ecd86ee9190d4c349114a0ad4aa6e5f2e0450d7475ae.png")
	)
	if not known_legacy and (current_id!="OTR:pic.lpk:bg51b.elg" or not restored.get("layers",{}).is_empty()):
		return false
	var row := _source_row(raw,host)
	if row.is_empty():
		return false
	var next = Dispatcher.new(host._stage,Actor.new(),host._catalog)
	var attached: Dictionary = next.bind_live_visible(context)
	if not attached.get("ok",false):
		return false
	var background: Dictionary = next._descriptor(row,"background_image")
	var geometry: Dictionary = next._background_args(background)
	if background.is_empty() or geometry.is_empty():
		next.retire()
		return false
	var prepared: Dictionary = next.model.prepare_background(context,0,background,geometry)
	var actors: Dictionary = next.model.clear_actors(context,0)
	if not prepared.get("ok",false) or not actors.get("ok",false) or not next._commit_visible(context).get("ok",false):
		next.retire()
		return false
	# No original transition, task or sound is re-issued here. The native
	# spare page remains unknown until the source actually writes it.
	retire()
	owner=context.duplicate(true)
	dispatcher=next
	host._stage._chapter_visual()._pending={}
	return true


func _completed_20a_front(ctx: Dictionary, program: Dictionary, host) -> Dictionary:
	var proof: Dictionary = program.completed_20a_front
	if ctx.scene != "s03c_20a.tob" or program.after_line != "line-2" or program.before_line != "line-3" \
			or program.after_pc != 2170 or proof.get("schema") != "otr-20a-completed-line2-front/1" \
			or proof.get("after_wait_pc") != 2170 or proof.get("rect") != [0.0,0.0,1200.0,600.0]:
		return {}
	var bg := _source_row(proof.background,host)
	var actor := _source_row(proof.actor,host)
	if bg.is_empty() or actor.is_empty():
		return {}
	if bg.get("resolver_request") != {"source":"OTR","scene":ctx.scene,"site":"s03c_20a.tob@1884", \
			"use_id":704079.0,"asset_key":"OTR:pic.lpk:bg03b.elg","role":"background_image"} \
			or actor.get("resolver_request") != {"source":"OTR","scene":ctx.scene,"site":"s03c_20a.tob@1964", \
			"use_id":704080.0,"asset_key":"OTR:chr.lpk:ai_01.elg","role":"character_image"}:
		return {}
	var bg_asset: Dictionary = dispatcher._descriptor(bg,"background_image")
	var recipe: Dictionary = actor.portrait_recipe
	var actor_asset: Dictionary = dispatcher._descriptor(actor,"character_image")
	if bg_asset.is_empty() or actor_asset.is_empty() or recipe.slot != 0 or recipe.placement != 0 \
			or not dispatcher._retail_unmatched_tone(actor.retail_unmatched_actor_tone,actor,recipe.path):
		return {}
	if not dispatcher.model.prepare_background(ctx,0,bg_asset,{"canvas":[800,600], \
			"rect":proof.rect,"source_native_background_clip":true}).get("ok",false) \
			or not dispatcher.model.clear_actors(ctx,0).get("ok",false):
		return {}
	var page: int = dispatcher.model.actor_physical_page(ctx,0)
	var actor_load: Dictionary = dispatcher.portrait.load_actor(page,0,0,actor_asset,recipe.path,0,0)
	if not actor_load.get("ok",false) or not dispatcher._commit_visible(ctx).get("ok",false):
		return {}
	return {"origin_site":{"start":2170,"native":"completed_20a_front","sha256":""}, \
		"receipt":{"ok":true,"status":"otr_20a_existing_wait_front_reconstructed", \
		"background_request":bg.resolver_request,"actor_request":actor.resolver_request}}
