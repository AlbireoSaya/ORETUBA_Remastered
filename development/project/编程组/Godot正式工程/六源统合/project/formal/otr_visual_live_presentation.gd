extends RefCounted

const Dispatcher = preload("res://formal/otr_visual_dispatcher.gd")
const MixedAudio = preload("res://formal/otr_visual_mixed_audio.gd")
const Actor = preload("res://formal/otr_portrait_model.gd")
const WindowModel = preload("res://formal/otr_window_model.gd")
const AudioAdmission = preload("res://formal/otr_audio_admission.gd")
var dispatcher
var owner: Dictionary
var live_ms := 0.0
var running := false
var serial := 0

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

func foreign(location: Dictionary, action: Dictionary) -> void:
	var command: String = action.get("command", "")
	if command == "otr.live_visual_delta":
		return
	if not same_owner(location) or command in ["otr.stage_span","control.service","movie.play","video.play"]:
		retire()

func foreign_result(location: Dictionary, action: Dictionary, receipt: Dictionary) -> void:
	if dispatcher == null or not same_owner(location):
		return
	var command: String = action.get("command", "")
	if command.begins_with("stage.") or command.begins_with("background.") or command.begins_with("transition."):
		if receipt.get("status") not in ["visual_unavailable","retained","ot_stage_carry_retained"]:
			retire()

func tick(delta: float, host) -> void:
	if dispatcher == null or running or host._stage._paused:
		return
	live_ms += delta * 1000.0
	if not dispatcher.render.active.is_empty():
		var transition: Dictionary = dispatcher.tick(int(live_ms), owner)
		if not transition.get("ok", false):
			retire()
		return
	if dispatcher.portrait.active_count(0) + dispatcher.portrait.active_count(1) > 0:
		var receipt: Dictionary = dispatcher.tick_actors(int(live_ms), owner)
		if not receipt.get("ok", false):
			retire()

const ART_20A := {"source":"OTR","scene":"s03c_20a.tob","site":"s03c_20a.tob@12195",
	"use_id":704036,"asset_key":"OTR:pic.lpk:ai_39.elg","role":"background_image"}
const CANVAS_20A := {"canvas":[800,600],"rect":[0,0,800,600]}
const MIDPOINT_20A := "otr-20a-presented-line/1"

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

func _source_row(row: Dictionary, host) -> Dictionary:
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
	if audio.get("number") != 88 or native != [88.0,null,1.0] or local.is_empty() or FileAccess.get_sha256(local) != audio.get("sha256") or host._catalog.audio(audio.uri) == null:
		return {"ok":false,"status":"otr_live_bgm_exact_source_missing"}
	if not host._muted:
		AudioAdmission.legacy_handoff(host._otr_audio_bridge,host,"bgm")
		host._bgm_successor = ""
		if host._start_sound("bgm",audio.uri,true,0.0,0.0) == null:
			return {"ok":false,"status":"otr_live_bgm_device_submit_failed"}
	return {"ok":true,"status":"otr_live_bgm88_committed","use_id":audio.use_id,"audible_driver":not host._muted,
		"asset_key":audio.asset_key,"physical_sha256":audio.sha256}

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
		var prepared := _source_row(row, host)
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
		var bound: Dictionary
		if program.has("completed_20a_front") and context.scene == "s03c_20a.tob" and dispatcher.render.preview._stage_ready():
			bound = dispatcher.model.bind_completed_front_owner(owner)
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
		var result: Dictionary
		match site.native:
			"completed_20a_front":
				result = row.receipt
			"op114","op115":
				result = await _run_window(row,ctx,host,provider,run_id)
			"op116","op117","op119","op122":
				if row.has("verified_audio_program_id"):
					result = await MixedAudio.run(row,ctx,host,provider)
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
