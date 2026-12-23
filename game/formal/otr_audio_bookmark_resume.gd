extends RefCounted
const FastArchive := preload("res://fast/archive.gd")
## Resume the verified Godot players from the slot's playback positions.
## This path does not reconstruct the retail engine's memory or re-request
## already played one-shots. R24, 06A/B and the 20A midpoint have own adapters.
const CHANNELS := ["otr:bgm", "otr:bgm:out", "otr:se:8", "otr:se:9", "otr:se:11"]
const LegacyProgram = preload("res://formal/otr_audio_source_program.gd")
const ALIAS_FILE := "presentation-otr-legacy-se-resume-r01.json"
const ALIAS_SHA := "705dfa95a644218ef02d0922ecc6e1d87e9fb2d39be950a3e00e150144085dbb"
static var _alias_root := ""
static var _aliases: Dictionary = {}


static func _read_aliases(root: String) -> Dictionary:
	if root==_alias_root:
		return _aliases
	_alias_root=root
	_aliases={}
	var path:=root.path_join(ALIAS_FILE)
	if not FastArchive.file_exists(path) or FastArchive.get_sha256(path)!=ALIAS_SHA:
		return _aliases
	var data: Variant=JSON.parse_string(FastArchive.get_file_as_string(path))
	if data is Dictionary and data.get("schema")=="wingless-otr-legacy-se-resume/1" \
			and data.get("scene_tree_sha256")==LegacyProgram.TREE and data.get("matches") is Dictionary:
		_aliases=data.matches
	return _aliases


static func _alias_match(aliases: Dictionary, original: Dictionary, path: String) -> Dictionary:
	var alias: Dictionary = aliases.get(original.id,{})
	if alias.is_empty() or alias.get("previous_sha256")!=path.get_file().get_basename() \
			or alias.get("original_path")!=original.media[0].path or alias.get("original_sha256")!=original.media[0].sha256:
		return {}
	return alias


static func _owns_saved(cache: Dictionary, visit: Dictionary, previous: Dictionary) -> bool:
	return cache.get("schema") == "otr-source-audio-reference-state/1" \
		and not str(visit.get("source_owner", "")).is_empty() and not str(visit.get("epoch", "")).is_empty() \
		and cache.get("epoch") == previous.get("epoch") and cache.get("source_owner") == previous.get("source_owner") \
		and str(previous.get("scene", "")).begins_with("s03c_") and previous.get("scene") == visit.get("scene")


static func _owned(host, channel: String, path: String, owner: Dictionary) -> AudioStreamPlayer:
	if host._audio_paths.get(channel, "") != path or path.is_empty():
		return null
	var player: AudioStreamPlayer = host._audio.get(channel)
	if not is_instance_valid(player) or player.stream == null:
		return null
	var file: String = host._catalog.physical_path(path)
	if file.is_empty() or FastArchive.get_sha256(file) != path.get_file().get_basename():
		return null
	player.set_meta("otr_audio_owner", owner.source_owner)
	player.set_meta("otr_audio_epoch", owner.epoch)
	return player


static func _restore_fade(runtime, host, channel: String, fade: Dictionary) -> void:
	if fade.is_empty() or not fade.get("stop") is bool:
		return
	for key: String in ["duration_ms", "target_db", "restore_db"]:
		if not (fade.get(key) is int or fade.get(key) is float) or not is_finite(float(fade[key])):
			return
	var elapsed: Variant = fade.get("elapsed_ms",0)
	if not (elapsed is int or elapsed is float) or not is_finite(float(elapsed)):
		return
	var duration := int(fade.duration_ms)
	if duration < 0 or duration > 30000 or elapsed < 0 or fade.target_db < -100 or fade.target_db > 0 \
			or fade.restore_db < -100 or fade.restore_db > 0:
		return
	runtime._fade(host,channel,maxi(0,duration-int(elapsed)),fade.target_db,fade.stop,fade.restore_db)


static func _restore_bgm(runtime, host, cache: Dictionary, visit: Dictionary) -> void:
	var bgm: Dictionary = cache.get("bgm", {})
	var row: Dictionary = runtime.program.lookup(str(bgm.get("source_row_id", "")))
	if row.get("method") != "otr_bgm_request" or bgm.get("track") != cache.get("track") \
			or row.source_operand_values[0] != cache.track:
		return
	runtime.track = int(cache.track)
	runtime.serial += 1
	runtime.bgm = {"phase":bgm.get("phase","stopped"), "track":runtime.track,
		"source_row_id":row.id,"owner":visit.source_owner,"serial":runtime.serial}
	if row.media.is_empty() or not runtime.bgm.phase in ["intro","loop"]:
		return
	var intro: Dictionary = row.media.front()
	var loop: Dictionary = row.media.back()
	var phase: String = runtime.bgm.phase
	var player := _owned(host,runtime.BG,intro.path if phase=="intro" else loop.path,visit)
	if player == null:
		return
	var volume: Variant = bgm.get("volume_db", player.volume_db)
	if not (volume is float or volume is int) or not is_finite(float(volume)):
		volume = player.volume_db
	runtime.bgm.merge({"intro_media":intro,"loop_media":loop,"volume_db":float(volume)},true)
	if phase == "intro":
		player.finished.connect(runtime._bgm_finished.bind(host,player,runtime.serial),CONNECT_ONE_SHOT)


static func _restore_se(runtime, host, cache: Dictionary, visit: Dictionary) -> void:
	var saved: Dictionary = cache.get("lanes", {})
	for slot: int in [8,9,11]:
		# Godot's binary slot format retains integer dictionary keys; JSON
		# evidence exports of the same field use strings.
		var lane: Dictionary = saved.get(slot, saved.get(str(slot),{}))
		var row: Dictionary = runtime.program.lookup(str(lane.get("script_row_id","")))
		if row.get("method") != "otr_se_request" or runtime._slot(row.source_operand_values[1]) != slot \
				or row.media[0] != lane.get("script_media") or row.source_operand_values[3] != lane.get("script_mode_word"):
			continue
		var channel: String = runtime._se(slot)
		var player := _owned(host,channel,row.media[0].path,visit)
		var rebound: Dictionary = lane.merged({"owner":visit.source_owner,"active":player!=null},true)
		runtime.lanes[slot] = rebound
		if player != null:
			runtime.retained_buffers[slot] = player.stream
			player.finished.connect(func():
				if runtime.source_owner==visit.source_owner and runtime.epoch==visit.epoch \
						and runtime.lanes.get(slot,{}).get("script_row_id")==row.id:
					runtime.lanes[slot].active=false
					runtime._cancel_fade(channel),CONNECT_ONE_SHOT)


static func _resume_legacy_se(runtime, host, snapshot: Dictionary, visit: Dictionary, previous: Dictionary) -> void:
	var channel := "se:0"
	var path: String = host._audio_paths.get(channel,"")
	var old: AudioStreamPlayer = host._audio.get(channel)
	var text_step: String = previous.get("step","")
	if path.is_empty() or not is_instance_valid(old) or not old.stream is AudioStreamOggVorbis \
			or not text_step.begins_with("line-") or not text_step.trim_prefix("line-").is_valid_int():
		return
	var displayed := text_step.trim_prefix("line-").to_int()
	var aliases := _read_aliases(host._catalog.root)
	var latest: Dictionary = {}
	for row: Dictionary in runtime.program.rows.values():
		if row.scene != visit.scene or not row.following_body_display is Dictionary:
			continue
		var next: String = row.following_body_display.line_id
		if not next.begins_with("line-") or not next.trim_prefix("line-").is_valid_int() \
				or next.trim_prefix("line-").to_int() > displayed:
			continue
		var slot := -1
		match row.method:
			"otr_se_request":slot = runtime._slot(row.source_operand_values[1])
			"otr_se_clear_active":slot = runtime._slot(row.source_operand_values[0])
			"otr_se_fade_stop":slot = 11
		if slot >= 0 and row.origin_site.start > latest.get(slot,{}).get("origin_site",{}).get("start",-1):
			latest[slot] = row
	var matches: Array = latest.keys().filter(func(slot):
		var request: Dictionary = latest[slot]
		return request.method=="otr_se_request" and (request.media[0].path==path or not _alias_match(aliases,request,path).is_empty()))
	if matches.size()!=1:
		return
	var slot: int = matches[0]
	var native_channel: String = runtime._se(slot)
	var row: Dictionary = latest[slot]
	if host._audio.has(native_channel):
		return
	var mode: Variant = row.source_operand_values[3]
	var player: AudioStreamPlayer
	if row.media[0].path==path:
		if _owned(host,channel,path,visit)==null:
			return
		old.stream.loop = mode==1
		old.set_meta("loop",mode==1)
		runtime._move_player(host,channel,native_channel,old)
		player=old
	else:
		var alias := _alias_match(aliases,row,path)
		var physical: String = host._catalog.physical_path(path)
		var verified_stream: AudioStream = runtime._stream(host,row.media[0])
		if alias.is_empty() or physical.is_empty() or FastArchive.get_sha256(physical)!=alias.previous_sha256 or verified_stream==null:
			return
		var saved: Dictionary = snapshot.get("sounds",{}).get(channel,{})
		if saved.get("path")!=path or not (saved.get("position") is float or saved.get("position") is int) \
				or not is_finite(float(saved.position)):
			return
		var offset := clampf(float(saved.position)+float(alias.offset_delta_ms)/1000.0,0.0,maxf(0.0,verified_stream.get_length()-0.001))
		player=runtime._start(host,native_channel,row.media[0],mode==1,old.volume_db,offset)
		if player==null:
			return
		host._stop_sound(channel)
	var word := int(clampf(db_to_linear(player.volume_db) * 256.0,0.0,256.0))
	runtime.lanes[slot] = {"media":row.media[0],"script_media":row.media[0],
		"script_mode_word":mode,"source_mode_word":mode,"source_selector":row.source_operand_values[1],
		"active":true,"script_named":true,"script_source_pc":row.origin_site.start,"script_row_id":row.id,
		"initial_word":word,"source_pc":row.origin_site.start,"owner":visit.source_owner}
	runtime.retained_buffers[slot] = player.stream
	if mode!=1:
		player.finished.connect(func():
			if runtime._owner_player(host,native_channel)==player:
				runtime.lanes[slot].active=false
				runtime._stop(host,native_channel),CONNECT_ONE_SHOT)


static func restore(runtime, host, snapshot: Dictionary, visit: Dictionary, previous: Dictionary) -> Dictionary:
	var cache: Dictionary = snapshot.get("otr_source_audio_cache", {})
	if visit.get("scene") != previous.get("scene") or not str(previous.get("scene","")).begins_with("s03c_"):
		return {}
	if not cache.is_empty() and not _owns_saved(cache,visit,previous):
		return {}
	if not runtime.bind_owner(visit.get("epoch",""),visit.get("source_owner","")):
		return {}
	_restore_bgm(runtime,host,cache,visit)
	_restore_se(runtime,host,cache,visit)
	_resume_legacy_se(runtime,host,snapshot,visit,previous)
	var fades: Dictionary = cache.get("live_fades", {})
	var outgoing: AudioStreamPlayer
	if host._audio.has(runtime.OUT) and fades.has(runtime.OUT):
		var path: String = snapshot.get("sounds",{}).get(runtime.OUT,{}).get("path","")
		outgoing = _owned(host,runtime.OUT,path,visit)
		if outgoing != null:
			var successor: String = cache.get("outgoing_successor","")
			if not successor.is_empty() and not host._catalog.physical_path(successor).is_empty() \
					and not outgoing.get_meta("loop",false):
				outgoing.set_meta("otr_outgoing_successor",successor)
				outgoing.finished.connect(runtime._outgoing_intro_finished.bind(host,outgoing,successor),CONNECT_ONE_SHOT)
	for channel: String in CHANNELS:
		var player: AudioStreamPlayer = runtime._owner_player(host,channel)
		if player == null:
			if channel == runtime.BG and host._audio.has(channel) and not host._audio.has("bgm"):
				# Preserve the old audible asset without inventing a source
				# track. The next valid R BGM request will adopt this bus.
				runtime._move_player(host,channel,"bgm",host._audio[channel])
			elif host._audio.has(channel):
				host._stop_sound(channel)
			continue
		_restore_fade(runtime,host,channel,fades.get(channel,{}))
	return {"status":"otr_audio_bookmark_rebound","source_owner":visit.source_owner,"track":runtime.track,
		"active":CHANNELS.filter(func(channel):return runtime._owner_player(host,channel)!=null)}
