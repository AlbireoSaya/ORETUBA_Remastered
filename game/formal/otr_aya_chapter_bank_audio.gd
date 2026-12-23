extends RefCounted
const FastSound := preload("res://fast/sound.gd")

const AudioProjection = preload("res://formal/otr_audio_reference_projection.gd")
const DATA := "presentation-otr-aya-chapter-bank-audio-r01.json"
const DATA_SHA := "82ddc7f61d86e11493b9285c82b4d9fb988ffe6bec3560010170aff9994d00c3"


static func _row(runtime, pin: Dictionary, scene: String, method: String) -> Dictionary:
	var row: Dictionary = runtime.program.lookup(pin.get("id",""))
	if row.get("scene") != scene or row.get("method") != method \
			or row.get("origin_site",{}).get("sha256") != pin.get("record_sha256"):
		return {}
	return row


static func _seed_file(host, sound: Dictionary, uri: String, sha: String) -> bool:
	if sound.get("path") != uri:
		return false
	var path: String = host._catalog.physical_path(uri)
	return path != "" and FastSound.hash_file(path) == sha


static func _retired_se(runtime, host, pinned: Dictionary, scene: String, sounds: Dictionary) -> bool:
	if pinned.is_empty() or not _seed_file(host,sounds.get("se:0",{}),pinned.seed,pinned.seed_sha256):
		return false
	var req := _row(runtime,pinned.prior_request,scene,"otr_se_request")
	var clear := _row(runtime,pinned.prior_clear,scene,"otr_se_clear_active")
	return not req.is_empty() and not clear.is_empty() and req.source_operand_values[1] == pinned.selector \
		and clear.source_operand_values == [pinned.selector] and req.origin_site.start < clear.origin_site.start


static func prepare(runtime, host, snapshot: Dictionary, resume: Dictionary) -> Dictionary:
	var preferences: Dictionary = resume.get("chapter_bank_audio",{})
	if preferences.is_empty() or not snapshot.get("otr_source_audio_cache",{}).is_empty():
		return {}
	var visit: Dictionary = resume.get("visit",{})
	var previous: Dictionary = resume.get("previous",{})
	var scene: String = visit.get("scene","")
	if visit.get("schema") != "otr-live-visual-bookmark/1" or scene != previous.get("scene") or previous.get("step") != "line-2" \
			or visit.get("source_owner") != previous.get("source_owner") or visit.get("source_owner","").is_empty():
		return {}
	var payload: String = host._catalog.root.path_join(DATA)
	if not FastSound.exists(payload) or FastSound.hash_file(payload) != DATA_SHA:
		return {}
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(payload))
	var entry: Dictionary = data.scenes.get(scene,{})
	var sounds: Dictionary = snapshot.get("sounds",{})
	if entry.is_empty() or not _seed_file(host,sounds.get("bgm",{}),entry.bgm_seed,entry.bgm_seed_sha256):
		return {}
	if not snapshot.get("bgm_successor","").is_empty() or sounds.has(runtime.BG) or sounds.has(runtime.OUT):
		return {}
	var stop := _row(runtime,entry.prior_bgm_stop,entry.prior_scene,"otr_bgm_request")
	var wait := _row(runtime,entry.prior_bgm_wait,entry.prior_scene,"otr_bgm_fade_wait")
	if stop.is_empty() or wait.is_empty() or stop.source_operand_values != [0.0,1200.0,1.0] \
			or wait.source_operand_values != [1.0] or stop.origin_site.start >= wait.origin_site.start:
		return {}
	var row: Dictionary = {} if entry.entry_bgm.is_empty() else _row(runtime,entry.entry_bgm[0],scene,"otr_bgm_request")
	var plan := {"visit":visit,"retire_old_se":_retired_se(runtime,host,entry.get("retired_se",{}),entry.prior_scene,sounds),
		"row":row,"offset":float(entry.elapsed_ms)/1000.0}
	if entry.entry_bgm.is_empty():
		return plan
	if row.is_empty() or row.following_body_display.get("line_id") != "line-2" or row.source_operand_values[1] != null:
		return {}
	var site: Dictionary = row.origin_site
	var context := visit.merged({"schema":"otr-source-audio-context/1","source":"OTR","source_owner_admitted":true,
		"source_pc":site.start,"record_sha256":site.sha256},true)
	var projected := AudioProjection.from_product(preferences.audio,preferences.effects,{"otr_source_audio_context":context},true)
	if projected.is_empty():
		return {}
	plan["context"] = context.merged({"settings":projected.otr_audio_settings},true)
	if projected.otr_audio_settings.bgm_enabled == 1 and not host._muted:
		var start_stream: AudioStream = runtime._stream(host,row.media[0])
		if start_stream == null or plan.offset >= start_stream.get_length():
			return {}
	return plan


static func install(runtime, host, plan: Dictionary) -> bool:
	if plan.is_empty():
		return true
	var visit: Dictionary = plan.visit
	if not runtime.bind_owner(visit.epoch,visit.source_owner) or host._audio.has("bgm") \
			or host._audio.has(runtime.BG) or host._audio.has(runtime.OUT):
		return false
	if plan.row.is_empty():
		runtime.track = 0
		return true
	var row: Dictionary = plan.row
	var location := visit.merged({"source":"OTR","step":row.id},true)
	if not runtime._valid_loc(location,row) or not runtime._same_context(plan.context,location,row):
		return false
	var once := "%s:%s" % [visit.visit_id,row.id]
	if runtime.consumed.has(once):
		return false
	var receipt: Dictionary = runtime._request_bgm(host,row,location,plan.context,plan.offset)
	if not receipt.get("ok",false):
		return false
	runtime.consumed[once] = true
	return true
