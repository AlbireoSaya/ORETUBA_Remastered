extends RefCounted
const FastSound := preload("res://fast/sound.gd")
## Reuses the frozen source-audio program and actual Player audio settings.
const AudioSettingsProjection = preload("res://formal/otr_audio_reference_projection.gd")
const AudioAdmission = preload("res://formal/otr_audio_admission.gd")

static func _bad(reason: String) -> Dictionary:
	return {"ok":false,"status":reason}

static func _context(source: Dictionary, host, provider: Variant) -> Dictionary:
	var selected: Variant = provider.call() if provider is Callable and provider.is_valid() else provider
	if not selected is Dictionary:
		return {}
	var fx: Dictionary = selected.get("effects_reference", {})
	var audio: Dictionary = selected.get("otr_mixed_product_audio", {})
	var value := AudioSettingsProjection.from_product(audio,fx,{"otr_source_audio_context":source},not host._stage._paused)
	if value.is_empty():
		return {}
	return source.merged(value.get("otr_source_audio_live",{}),true).merged({"settings":value.otr_audio_settings},true)

static func _legacy_playing(host, group: String) -> bool:
	for channel: String in host._audio:
		var belongs := channel == "bgm" if group=="bgm" else channel.begins_with("se:")
		if not belongs:
			continue
		var p: Variant = host._audio[channel]
		if is_instance_valid(p) and (p.playing or host._audio_suspended):
			return true
	return false

static func note_stock_sound(host, location: Dictionary, action: Dictionary, receipt: Dictionary) -> void:
	var contract: Dictionary = action.get("otr_legacy_audio_lane", {})
	if contract.is_empty() or receipt.get("status") not in ["submitted","retained"] or action.get("command")!="audio.se_play":
		return
	var channel: String = host._channel("se",action.get("args",{}))
	var player: Variant = host._audio.get(channel)
	var path: String = host._audio_paths.get(channel,"")
	if not is_instance_valid(player) or location.get("step")!=contract.legacy_id or location.get("scene")!=contract.source_scene:
		return
	var expected: String = contract.actual_product_sha256 if path==contract.actual_product_uri else ""
	for native: Dictionary in contract.original_exact_media:
		if path==native.path:
			expected = native.sha256
	var physical: String = host._catalog.physical_path(path)
	if expected.is_empty() or physical.is_empty() or FastSound.hash_file(physical)!=expected:
		return
	player.set_meta("otr_original_legacy_sound",contract)

static func _confirmed_legacy_lane(host, ctx: Dictionary, native_slot: int) -> Dictionary:
	var result := {}
	for channel: String in host._audio:
		if not channel.begins_with("se:"):
			continue
		var player: Variant = host._audio.get(channel)
		if not is_instance_valid(player) or not (player.playing or host._audio_suspended):
			continue
		var original: Variant = player.get_meta("otr_original_legacy_sound",{})
		if not original is Dictionary or original.get("source_owner")!=ctx.source_owner or original.get("epoch")!=ctx.epoch:
			return {"unproved_channel":channel,"actual_uri":host._audio_paths.get(channel,"")}
		if int(original.get("lane",-1))==native_slot:
			result[channel]=original
	return result

static func run(row: Dictionary, ctx: Dictionary, host, provider: Variant) -> Dictionary:
	var runtime = host._otr_audio_bridge.runtime
	var id: String = row.verified_audio_program_id
	var native: Dictionary = runtime.program.lookup(id)
	var site: Dictionary = row.origin_site
	if native.is_empty() or native.scene!=ctx.scene or native.origin_site.start!=site.start or native.origin_site.sha256!=site.sha256 or native.media!=row.exact_audio_media:
		return _bad("otr_mixed_audio_original_site_mismatch")
	var source := {"schema":"otr-source-audio-context/1","source":"OTR","scene":ctx.scene,"epoch":ctx.epoch,
		"visit_id":ctx.visit_id,"source_owner":ctx.source_owner,"source_pc":site.start,"record_sha256":site.sha256,
		"source_owner_admitted":true}
	if _context(source,host,provider).is_empty() or not runtime.bind_owner(ctx.epoch,ctx.source_owner):
		return _bad("otr_mixed_audio_configuration_or_owner_held")
	var stock_verified: bool = ctx.get("aya_native_route_delta")==true
	var consumed_lead: bool = ctx.get("chapter_donor_tail")==true and row.get("audio_extension_lead")==true and site.native=="op122"
	if (stock_verified or consumed_lead) and runtime.consumed.has("%s:%s"%[ctx.visit_id,native.id]):
		# Exact per-source-id fence shared with the stock and supplemental
		# audio bridges. The source context and program were checked above.
		return {"ok":true,"status":"otr_mixed_audio_already_consumed","audio_committed":true}
	var values: Array = row.source_operand_values
	var bgm_legacy: bool = site.native=="op116" and _legacy_playing(host,"bgm")
	var outgoing: Dictionary = {}
	if bgm_legacy and ctx.get("chapter_donor_tail") == true:
		outgoing = _transfer_donor_outgoing(row,ctx,host,runtime)
		if not outgoing.get("ok",false):
			return outgoing
		bgm_legacy = false
	if bgm_legacy and row.has("retire_exact_20a_legacy_bgm"):
		outgoing=_transfer_20a_outgoing(row,ctx,host,runtime)
		if not outgoing.get("ok",false):
			return outgoing
		bgm_legacy=false
	if bgm_legacy and values[1]!=null and int(values[1])>0:
		if ctx.get("aya_native_route_delta",false) and runtime.has_method("adopt_product_bgm"):
			var present: Dictionary = runtime.adopt_product_bgm(host)
			if not present.get("ok",false):
				return _bad("otr_mixed_timed_bgm_prior_not_native")
			bgm_legacy = false
		else:
			return _bad("otr_mixed_timed_bgm_prior_not_native")
	var prior_se := {}
	if site.native in ["op119","op122"]:
		var native_slot: int = runtime._slot(values[1] if site.native=="op119" else values[0])
		prior_se = AudioAdmission.stock_lanes(host,ctx,native_slot) if stock_verified else _confirmed_legacy_lane(host,ctx,native_slot)
		if prior_se.has("unproved_channel"):
			return _bad("otr_mixed_se_prior_legacy_slot_unproved").merged(prior_se,true)
		if site.native=="op122" and not runtime.lanes.has(native_slot) and prior_se.is_empty() and ctx.get("chapter_donor_tail")!=true and not stock_verified:
			return _bad("otr_mixed_se_clear_prior_slot_unproved")
	var loc := {"source":"OTR","scene":ctx.scene,"epoch":ctx.epoch,"visit_id":ctx.visit_id,"step":id}
	if stock_verified and site.native=="op125" and row.has("aya_se_wait_preceding"):
		var original_waits := {"s03c_13a.tob@26559":26527,"s03c_18a.tob@10172":10140,"s03c_18a.tob@25090":24918}
		var prior: int=original_waits.get("%s@%d"%[ctx.scene,int(site.start)],-1)
		if prior<0 or values!=[null,0.0,1.0] or row.aya_se_wait_preceding!="otr-source:%s:%d"%[ctx.scene,prior]:
			return _bad("otr_mixed_original_se_wait_predecessor_unverified")
		source["se_wait_preceding_request"]=row.aya_se_wait_preceding
	var sample := func() -> Dictionary:
		var input := _context(source,host,provider)
		if (not input.is_empty() and ctx.get("aya_native_route_delta")==true
			and ctx.scene=="s03c_16b.tob" and site.start==10020 and site.native=="op125"
			and values==[null,0.0,1.0]):
			# This exact retail interval keeps pumping until the immediately
			# preceding same-slot SE227 stops. Explicit skip comes from Player.
			input.merge({"ctx_64F2_slot8":0,"ctx_755C":0,"ctx_4F4":false})
		return input
	var result: Dictionary = await runtime.run(host,loc,id,sample)
	if result.get("ok") and not outgoing.is_empty():
		result["retired_exact_product_bgm"]=outgoing
	if result.get("ok") and bgm_legacy:
		host._stop_sound("bgm")
		host._bgm_successor=""
		result["retired_actual_product_bgm"]=true
	if result.get("status") in ["otr_se_playing","otr_se_manager_denied","otr_se_cleared_buffer_retained"]:
		for channel: String in prior_se:
			host._stop_sound(channel)
		if not prior_se.is_empty():
			result["retired_same_original_legacy_lane"]=prior_se
	return result


static func _transfer_20a_outgoing(row: Dictionary, ctx: Dictionary, host, runtime) -> Dictionary:
	var pin: Dictionary = row.retire_exact_20a_legacy_bgm
	var path: String = host._audio_paths.get("bgm","")
	var hash := "b73cfcb7f62c3770a2d1778a1dd160a4c531137b14bb5021b3473cb2ee602e9c"
	if (ctx.scene!="s03c_20a.tob" or not ctx.get("aya_20a") in ["legacy_line2","fresh_named_19a"]
		or row.origin_site.start!=11986 or row.source_operand_values!=[0.0,1000.0,1.0]
		or pin.get("sha256")!=hash or path!=pin.get("uri") or path.get_file().get_basename()!=hash
		or pin.get("source_stage_id")!="g08:otr_s03c_20a:bgm[0]" or host._audio_suspended
		or host._sound_fades.has("bgm") or host._audio.has(runtime.BG) or host._audio.has(runtime.OUT)):
		return _bad("otr_20a_prior_product_bgm_unverified")
	var physical: String = host._catalog.physical_path(path)
	var p: AudioStreamPlayer = host._audio.get("bgm")
	if physical.is_empty() or FastSound.hash_file(physical)!=hash or p==null or not p.get_meta("loop",false):
		return _bad("otr_20a_prior_product_bgm_bytes_unverified")
	# Move the live player and its clock. The next ordinary native stop
	# operation consumes it as the outgoing fade only, never as track 48.
	var offset := p.get_playback_position()
	host._audio.erase("bgm")
	host._audio_paths.erase("bgm")
	host._bgm_successor=""
	p.set_meta("otr_audio_owner",ctx.source_owner)
	p.set_meta("otr_audio_epoch",ctx.epoch)
	host._audio[runtime.BG]=p
	host._audio_paths[runtime.BG]=path
	return {"ok":true,"sha256":hash,"offset_seconds":offset,"device_role":"outgoing_legacy_fade_only"}


static func chapter_tail_preflight(queue: Array[Dictionary], lead: int, ctx: Dictionary, host, provider: Variant) -> Dictionary:
	var runtime = host._otr_audio_bridge.runtime
	var extension: bool = lead >= 0 and queue.size() > lead+4 and queue[lead+4].get("audio_tail_extension")==true
	if lead < 0 or lead > (3 if extension else 2) or queue.size() != 10+lead or (not runtime.epoch.is_empty() \
			and (runtime.epoch != ctx.epoch or runtime.source_owner != ctx.source_owner)):
		return _bad("otr_chapter_tail_current_audio_owner_unverified")
	for row: Dictionary in queue:
		if not row.has("verified_audio_program_id"):
			continue
		var site: Dictionary = row.origin_site
		var native: Dictionary = runtime.program.lookup(row.verified_audio_program_id)
		var source := {"schema":"otr-source-audio-context/1","source":"OTR","scene":ctx.scene,"epoch":ctx.epoch,
			"visit_id":ctx.visit_id,"source_owner":ctx.source_owner,"source_pc":site.start,"record_sha256":site.sha256,
			"source_owner_admitted":true}
		if native.is_empty() or native.scene != ctx.scene or native.origin_site.sha256 != site.sha256 \
				or native.source_operand_values != row.source_operand_values or native.media != row.exact_audio_media \
				or _context(source,host,provider).is_empty() or (runtime.consumed.has("%s:%s"%[ctx.visit_id,native.id]) and not (extension and row.get("audio_extension_lead")==true and site.native=="op122")):
			return _bad("otr_chapter_tail_precise_audio_use_unverified")
	if _confirmed_legacy_lane(host,ctx,8).has("unproved_channel") \
			or runtime._foreign(host,runtime._se(8)) or (lead==2 and runtime._foreign(host,runtime._se(11))) or runtime._foreign(host,runtime.BG) \
			or runtime._foreign(host,runtime.OUT):
		return _bad("otr_chapter_tail_prior_device_owner_unverified")
	for media: Dictionary in queue[lead+3].exact_audio_media:
		if not runtime._decode(host,media):
			return _bad("otr_chapter_tail_se809_missing")
	if not _legacy_playing(host,"bgm"):
		return {"ok":true}
	var row: Dictionary = queue[lead+4]
	var expected: Dictionary = row.tail_outgoing_sources
	var old: Dictionary = expected.legacy
	var pt: AudioStreamPlayer = host._audio.get("bgm")
	if pt == null or not pt.playing or host._audio_suspended or host._sound_fades.has("bgm") \
			or not host._bgm_successor.is_empty() or host._audio.has(runtime.BG) or host._audio.has(runtime.OUT):
		return _bad("otr_chapter_tail_live_legacy_music_not_exclusive")
	var uri: String = host._audio_paths.get("bgm","")
	var physical: String = host._catalog.physical_path(uri)
	if physical.is_empty():
		return _bad("otr_chapter_tail_live_legacy_music_missing")
	var hash := FastSound.hash_file(physical)
	var loc := {"source":"OTR","scene":ctx.scene,"step":old.id}
	var canonical: Dictionary = host._catalog.find(loc,old.media,"audio",false)
	var legacy: String = host._main_file(canonical)
	var legacy_file: String = host._catalog.physical_path(legacy)
	var same_known_stock := not legacy_file.is_empty() and FastSound.hash_file(legacy_file) == hash
	if hash.is_empty() or (not same_known_stock and not expected.original_audio_hashes.has(hash)):
		return _bad("otr_chapter_tail_live_legacy_music_not_from_current_source")
	return {"ok":true,"outgoing":{"uri":uri,"sha256":hash,"player":pt.get_instance_id(),
		"basis":"known_legacy_projection_only" if same_known_stock else "exact_original_media_in_product_player"}}


static func _transfer_donor_outgoing(row: Dictionary, ctx: Dictionary, host, runtime) -> Dictionary:
	var pin: Dictionary = row.get("chapter_tail_outgoing",{})
	var path: String = host._audio_paths.get("bgm","")
	var pt: AudioStreamPlayer = host._audio.get("bgm")
	var physical: String = host._catalog.physical_path(path)
	if (row.source_operand_values != [0.0,1200.0,1.0] or pin.get("uri") != path
			or pt == null or not pt.playing or pt.get_instance_id() != pin.get("player")
			or physical.is_empty() or FastSound.hash_file(physical) != pin.get("sha256")
			or host._audio_suspended or host._sound_fades.has("bgm") or not host._bgm_successor.is_empty()
			or host._audio.has(runtime.BG) or host._audio.has(runtime.OUT)):
		return _bad("otr_chapter_tail_prior_player_changed")
	# Only the current physical player is borrowed for the requested shutdown.
	# Neither its filename nor the stock product musical number becomes R state.
	var offset := pt.get_playback_position()
	host._audio.erase("bgm")
	host._audio_paths.erase("bgm")
	pt.set_meta("otr_audio_owner",ctx.source_owner)
	pt.set_meta("otr_audio_epoch",ctx.epoch)
	host._audio[runtime.BG] = pt
	host._audio_paths[runtime.BG] = path
	return {"ok":true,"sha256":pin.sha256,"offset_seconds":offset,"device_role":"outgoing_current_player_only","basis":pin.basis}
