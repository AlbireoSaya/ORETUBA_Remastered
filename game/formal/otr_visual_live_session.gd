extends RefCounted
const FastLedger=preload("res://fast/ledger.gd")
const FastArchive := preload("res://fast/archive.gd")
const AyaGalleryWords=preload("res://formal/otr_aya_gallery_words.gd")
## The sidecar adds a verified queue at a real accepted source dialogue edge.
## It never changes the stock execution tree, bookmark offsets, or choice state.
const LEAF := "presentation-otr-live-visual-r02"
const AYA_NATIVE_LEAF := "presentation-otr-aya-native-visual-r01"
const Late06C = preload("res://formal/otr_06c_late_save.gd")
var _06c_bg20c_attestation: Dictionary = {}
var root := ""
var pins: Dictionary
var loaded: Dictionary
var legacy_lanes: Dictionary
var completed_fronts: Dictionary
var frontier: Dictionary
var attempt := ""
var suppressed: Dictionary
var native_entry_attempts: Dictionary
var completed_cg_fronts := {}
var _20a_art_owner := {}
var _20a_commits: Array[String] = []
var _20a_write := {}

func configure(data_root: String, tree: String) -> bool:
	root = data_root
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("--otr-live-visual-root="):
			var directory := argument.trim_prefix("--otr-live-visual-root=")
			if not directory.is_absolute_path():
				return false
			root = directory.simplify_path()
	for directory: String in [LEAF,"presentation-otr-live-visual-r03","presentation-otr-live-visual-r04","presentation-otr-live-visual-r05","presentation-otr-live-visual-r06","presentation-otr-live-visual-r07","presentation-otr-live-visual-r08",AYA_NATIVE_LEAF]:
		var path := root.path_join(directory + ".json")
		if not FastArchive.file_exists(path):
			continue
		var index: Variant = FastLedger.document(path)
		if not index is Dictionary or index.get("schema") != "wingless-otr-live-visual/1" or index.get("scene_tree_sha256") != tree or not index.get("scenes") is Dictionary:
			return false
		for scene: String in index.scenes:
			var items: Array = pins.get_or_add(scene,[])
			items.append({"directory":directory,"pin":index.scenes[scene]})
	return true


func clear() -> void:
	native_entry_attempts = {}
	frontier = {}
	attempt = ""
	suppressed = {}
	_20a_art_owner = {}
	_20a_commits = []
	_20a_write = {}
	_06c_bg20c_attestation = {}

func bookmark_visit(bookmark: Dictionary, next_epoch: String, saved_visit: Dictionary = {}) -> Dictionary:
	var ref: Dictionary = bookmark["reference"]
	var event: Dictionary = bookmark["event"]
	if (bookmark["product_id"] != "main" or ref.get("source") != "OTR" or event.get("kind") != "line"
			or bookmark["entry_pending"] or (ref.get("scene")!="s03c_20a.tob" and not bookmark["native_cursor"].is_empty())
			or event.get("reference") != ref or event.get("epoch") != bookmark["epoch"]
			or event.get("visit_id") != bookmark["visit_id"] or _scene(ref["scene"]).is_empty()):
		return {}
	var r: Variant = bookmark["state"].get("otr")
	if not r is Dictionary:
		return {}
	var owner: Variant = r.get("owner")
	var accepted: Variant = r.get("r_01d")
	if not owner is String or owner.is_empty() or not _accepted_parent(accepted, owner, bookmark["epoch"]):
		return {}
	var marker: Variant = bookmark.get("otr_visual_visit_v1", saved_visit)
	if not marker is Dictionary:
		return {}
	if ref.get("scene") == "s03c_20a.tob":
		if bookmark.has("otr_20a_checkpoint_v1"):
			return _20a_saved_visit(bookmark, r, next_epoch)
		if not _legacy_20a_visit(bookmark, r, accepted):
			return {}
		if not marker.is_empty() and (marker.get("schema")!="otr-live-visual-bookmark/1" \
				or marker.get("scene")!=ref.scene or marker.get("epoch")!=bookmark.epoch \
				or marker.get("visit_id")!=bookmark.visit_id or marker.get("source_owner")!=owner \
				or (marker.get("aya_20a")=="legacy_line71" and ref.step!="line-71")):
			return {}
		# The same linear route from the first wait owns the ordinary
		# dialogue up to the white-page barrier. A bare historical line 71
		# remains distinct from an actual visit saved at that boundary.
		var provenance := "legacy_line2"
		if ref.get("step")=="line-71" and marker.get("aya_20a") not in ["legacy_line2","fresh_named_19a"]:
			provenance = "legacy_line71"
		return _20a_visit(next_epoch,bookmark.visit_id,owner,provenance)
	if bookmark.has(Late06C.RUNTIME_KEY):
		return _read_06c_bg20c_visit(bookmark, r, accepted, marker, next_epoch)
	var historical := false
	if not marker.is_empty():
		if (marker.get("schema") != "otr-live-visual-bookmark/1" or marker.get("scene") != ref["scene"]
				or marker.get("epoch") != bookmark["epoch"] or marker.get("visit_id") != bookmark["visit_id"]
				or marker.get("source_owner") != owner):
			return {}
		if marker.get("historical_06c", false) == true:
			historical = _legacy_06c_visit(bookmark, r, accepted)
	elif _legacy_06c_visit(bookmark, r, accepted):
		historical = true
	elif not _aya_route_restored_visit(bookmark,r,accepted):
		return {}
	var visit := {"schema": "otr-live-visual-bookmark/1", "scene": ref["scene"], "epoch": next_epoch,
		"visit_id": bookmark["visit_id"], "source_owner": owner}
	if historical:
		visit["historical_06c"] = true
	return visit


func _aya_route_restored_visit(bookmark: Dictionary, r: Dictionary, accepted: Dictionary) -> bool:
	var ref: Dictionary = bookmark.reference
	var step: String = ref.get("step","")
	if (not pins.get(ref.scene,[]).any(func(p:Dictionary)->bool:return p.directory==AYA_NATIVE_LEAF)
		or not step.begins_with("line-") or not step.substr(5).is_valid_int()
		or step!="line-"+str(step.substr(5).to_int()) or step.substr(5).to_int()<2):
		return false
	if not bookmark.state.get("ot",{}).get("replay_context",{}).is_empty():
		return false
	var route: Variant = bookmark.get("normal_source_history_v1")
	return (route is Dictionary and route.get("schema")=="ot-normal-source-history/1"
		and route.get("epoch")==bookmark.epoch and route.get("visit_id")==bookmark.visit_id
		and _older_aya_opening_visit(bookmark,r,accepted,step))


func restored_cg_front(ref: Dictionary, visit: Dictionary) -> Dictionary:
	if restored_stage_span_scope(ref,visit).is_empty():
		return {}
	_scene(ref.scene)
	var pin: Dictionary = completed_cg_fronts.get(ref.scene,{}).get(ref.get("step"),{})
	if pin.is_empty():
		return {}
	return {"pin":pin.duplicate(true),"scope":visit.merged({"source":"OTR"},true)}


func restored_stage_span_scope(ref: Dictionary, visit: Dictionary) -> Dictionary:
	if (ref.get("source")!="OTR" or ref.get("scene")!=visit.get("scene")
		or ref.get("epoch")!=visit.get("epoch") or ref.get("visit_id")!=visit.get("visit_id")
		or visit.get("schema")!="otr-live-visual-bookmark/1"
		or ref.get("scene")=="s03c_20a.tob" or visit.get("historical_06c",false)):
		return {}
	if not pins.get(ref.scene,[]).any(func(pin: Dictionary) -> bool: return pin.directory==AYA_NATIVE_LEAF):
		return {}
	return visit.duplicate(true)


func route_opening_for_restore(ref: Dictionary, visit: Dictionary) -> Dictionary:
	if (ref.get("source")!="OTR" or ref.get("step")!="line-2" or ref.get("scene")!=visit.get("scene")
		or visit.get("schema")!="otr-live-visual-bookmark/1"):
		return {}
	for p: Dictionary in _scene(ref.scene):
		if p.get("aya_native_entry",false) and p.get("before_line")=="line-2":
			return {"program":p,"context":visit.merged({"source":"OTR","actual_source_owner":true,
				"actual_source_cursor":true,"aya_native_route_delta":true},true)}
	return {}


func _read_06c_bg20c_visit(bookmark: Dictionary, r: Dictionary, accepted: Dictionary, marker: Dictionary, epoch: String) -> Dictionary:
	var pin: Variant = bookmark.get(Late06C.RUNTIME_KEY)
	var expected := {"schema":"otr-live-visual-bookmark/1","scene":Late06C.SCENE,
		"epoch":bookmark.epoch,"visit_id":bookmark.visit_id,"source_owner":r.owner}
	if not Late06C.runtime_matches(bookmark,pin,expected) \
			or not _older_aya_opening_visit(bookmark,r,accepted,bookmark.reference.step) \
			or not bookmark.state.get("ot",{}).get("replay_context",{}).is_empty():
		return {}
	# The header is paired with an independently checked presentation page.
	if not marker.is_empty() and marker!=expected and marker!=expected.merged({"historical_06c":true},true):
		return {}
	expected["epoch"] = epoch
	return expected


func capture_06c_bg20c(ref: Dictionary, active_visit: Dictionary) -> Dictionary:
	return Late06C.checkpoint(ref,active_visit,_06c_bg20c_attestation)


func note_06c_bg20c_restore(bookmark: Dictionary, active_visit: Dictionary) -> void:
	if not active_visit.is_empty() and bookmark.has(Late06C.RUNTIME_KEY):
		_06c_bg20c_attestation = active_visit.duplicate(true)


static func _accepted_parent(accepted: Variant, owner: String, epoch: String) -> bool:
	return accepted is Dictionary and accepted.get("accepted") == true and accepted.get("r_owner") == owner \
		and accepted.get("epoch") == epoch and accepted.get("scene") == "s03c_01d.tob" and _original_number(accepted.get("pc"), 15209)


static func _original_number(value: Variant, expected: int) -> bool:
	return (value is int or value is float) and value == expected


static func _legacy_06c_visit(bookmark: Dictionary, r: Dictionary, accepted: Dictionary) -> bool:
	return bookmark["reference"].get("scene") == "s03c_06c.tob" and _older_aya_opening_visit(bookmark, r, accepted)



static func _legacy_20a_visit(bookmark: Dictionary, r: Dictionary, accepted: Dictionary) -> bool:
	var ref: Dictionary = bookmark["reference"]
	var step: String = ref.get("step","")
	# The old writer omitted the visual visit on lines 3..70, so its
	# successor ran the generic sprite commands over the native actor bank.
	# Session validates the real line and continuation. Never infer a
	# post-G196 visit here; those require the separate art/audio checkpoint.
	var number := step.trim_prefix("line-").to_int()
	return (ref.get("scene")=="s03c_20a.tob" and number >= 2 and number <= 71 and step == "line-"+str(number)
		and _20a_cursor(bookmark["native_cursor"])
		and bookmark["state"].get("ot",{}).get("replay_context",{}).is_empty()
		and _older_aya_opening_visit(bookmark,r,accepted,step)
		and _20a_retained_parent(r,bookmark["epoch"],bookmark["visit_id"]))


static func _20a_retained_parent(r: Dictionary, epoch: String, visit: String) -> bool:
	var returned: Variant = r.get("sr05_return")
	var flags: Dictionary = r.get("flags",{})
	var paired: Dictionary = r.get("r_05i",{})
	if (not returned is Dictionary or returned.get("epoch")!=epoch
		or not _original_number(returned.get("pc"),24928)
		or not _original_number(flags.get("712"),1) or not _original_number(flags.get("734"),0)
		or not visit.is_valid_int()):
		return false
	var previous := str(returned.get("visit_id",""))
	var menu := str(paired.get("visit",""))
	return previous.is_valid_int() and menu.is_valid_int() and previous.to_int()+1==visit.to_int() and menu.to_int()<previous.to_int()


static func _20a_visit(epoch: String, visit: String, owner: String, provenance: String) -> Dictionary:
	return {"schema":"otr-live-visual-bookmark/1","scene":"s03c_20a.tob","epoch":epoch,
		"visit_id":visit,"source_owner":owner,"aya_20a":provenance}


func fresh_20a_visit(prior: Dictionary, target: Dictionary, native: Dictionary, edge: Dictionary,
		r: Dictionary, epoch: String, prior_visit: String, visit: String) -> Dictionary:
	if (_scene("s03c_20a.tob").is_empty() or prior.get("source")!="OTR" or prior.get("scene")!="s03c_19a.tob"
		or prior.get("step")!="host-otr.ai_19a_after_sr05" or target.get("source")!="OTR"
		or target.get("scene")!="s03c_20a.tob" or edge.get("step")!=prior.step or edge.get("kind")!="dispatch"
		or not _20a_cursor(native) or not _20a_retained_parent(r,epoch,visit)
		or r.sr05_return.get("visit_id")!=prior_visit):
		return {}
	var owner: Variant = r.get("owner")
	if not owner is String or not _accepted_parent(r.get("r_01d"),owner,epoch):
		return {}
	return _20a_visit(epoch,visit,owner,"fresh_named_19a")


static func _older_aya_opening_visit(bookmark: Dictionary, r: Dictionary, accepted: Dictionary, step := "line-2") -> bool:
	# The old format omitted the live visual visit. Only these exact
	# source checkpoints can supply a missing presentation visit.
	var resume: Dictionary = bookmark["resume"]
	var ref: Dictionary = bookmark["reference"]
	if (ref.get("step") != step
			or not bookmark.has("normal_source_history_v1") or not bookmark["stack"].is_empty()
			or resume.get("origin") != "step" or resume.get("owner") != ""
			or resume.get("step", {}).get("kind") != "line" or resume.get("step", {}).get("id") != ref["step"]):
		return false
	var handoff: Variant = r.get("handoff")
	var paired: Variant = r.get("r_05i")
	var flags: Variant = r.get("flags")
	if not handoff is Dictionary or not paired is Dictionary or not flags is Dictionary:
		return false
	var visit := String(bookmark["visit_id"])
	if not visit.is_valid_int() or visit.to_int() != bookmark["visit_counter"]:
		return false
	var source_visit := str(handoff.get("visit_id", ""))
	var menu_visit := str(accepted.get("visit", ""))
	var paired_visit := str(paired.get("visit", ""))
	if not source_visit.is_valid_int() or not menu_visit.is_valid_int() or not paired_visit.is_valid_int():
		return false
	return (handoff.get("scene") == "s03c_01d.sob" and handoff.get("source") == "OT"
		and handoff.get("epoch") == bookmark["epoch"] and handoff.get("released") == true
		and _original_number(handoff.get("prior_wait_pc"), 12440) and _original_number(handoff.get("pc"), 12480)
		and r["owner"] == "otr-owner/" + source_visit and source_visit.to_int() + 1 == menu_visit.to_int()
		and _original_number(accepted.get("row"), 0) and _original_number(accepted.get("dispatch"), 15438)
		and paired.get("scene") == "s04_05i.tob" and _original_number(paired.get("pc"), 26979)
		and paired.get("r_owner") == r["owner"] and paired.get("epoch") == bookmark["epoch"]
		and paired.get("accepted") == true and _original_number(paired.get("result_slot"), 752) and _original_number(paired.get("row"), 0)
		and menu_visit.to_int() < paired_visit.to_int() and paired_visit.to_int() < visit.to_int()
		and flags.get("734") is int and flags["734"] == 0 and _original_number(flags.get("752"), 0))


func note_line(event: Dictionary, live: Dictionary) -> void:
	if event.get("source") != "OTR" or live.is_empty() or live.get("scene") != event.get("scene") or live.get("epoch") != event.get("epoch") or live.get("visit_id") != event.get("visit_id"):
		clear()
		return
	frontier = live.duplicate(true)
	frontier["step"] = event.step
	suppressed = {}
	attempt = ""

func _scene(scene: String) -> Array:
	if loaded.has(scene):
		return loaded[scene]
	var programs: Array = []
	var anchors := {}
	var new_tones := {}
	var old_stage := {}
	var rare_titles := {}
	var older_motion := {}
	var aya_native_page_barrier := false
	for input: Dictionary in pins.get(scene,[]):
		var p: Dictionary = input.pin
		if p.get("file") != scene + ".json" or not scene.is_valid_filename():
			return []
		var absolute := root.path_join(input.directory).path_join(p.file)
		if not FastArchive.file_exists(absolute) or FastArchive.get_sha256(absolute) != p.get("sha256"):
			return []
		var doc: Variant = FastLedger.document(absolute)
		if not doc is Dictionary or doc.get("schema") != "wingless-otr-live-visual-scene/1" or doc.get("scene") != scene or doc.get("source") != "OTR" or not doc.get("programs") is Array:
			return []
		if input.directory=="presentation-otr-live-visual-r05" and scene=="s03c_06c.tob":
			completed_fronts[scene]=doc.get("restored_line_2_front",{})
		var lanes: Dictionary = legacy_lanes.get_or_add(scene,{})
		lanes.merge(doc.get("legacy_audio_lanes",{}),true)
		if input.directory=="presentation-otr-live-visual-r06" or input.directory==AYA_NATIVE_LEAF:
			new_tones.merge(doc.get("retail_tone_overrides",{}))
		if input.directory==AYA_NATIVE_LEAF:
			old_stage.merge(doc.get("older_stage_checkpoints",{}))
			rare_titles.merge(doc.get("rare_title_overrides",{}))
			older_motion.merge(doc.get("retail_motion_overrides",{}))
			completed_cg_fronts[scene]=doc.get("stable_clean_cg",{}).merged(doc.get("stable_legacy_portrait",{}))
			aya_native_page_barrier=doc.get("admit_native_page_barrier")==true
		for program: Dictionary in doc.programs:
			var key: String = program.after_line + "|" + program.host_anchor
			if anchors.has(key):
				return []
			anchors[key] = true
			programs.append(program)
	for program: Dictionary in programs:
		if aya_native_page_barrier:
			program["aya_native_page_barrier"]=true
		var checkpoint: Dictionary = old_stage.get(program.id,{})
		if (not program.get("aya_native",false) and not checkpoint.is_empty()
			and checkpoint.get("after_line")==program.after_line and checkpoint.get("host_anchor")==program.host_anchor):
			program["aya_prior_stage_repair"]=checkpoint
		for row: Dictionary in program.source_records:
			var pc := str(int(row.origin_site.start))
			var tone: Dictionary = new_tones.get(pc,{})
			if not tone.is_empty() and tone.get("sha256")==row.origin_site.sha256:
				row["retail_unmatched_actor_tone"]=tone
			var title: Dictionary = rare_titles.get(pc,{})
			if row.origin_site.native=="op102" and not title.is_empty() and title.get("sha256")==row.origin_site.sha256:
				row["aya_native_clear_title"]=title.recipe
				row["aya_axis86"]=true
			var motion: Dictionary = older_motion.get(pc,{})
			if row.origin_site.native in ["op81","op82"] and motion.get("sha256")==row.origin_site.sha256:
				var previous: Dictionary = row.get("portrait_recipe",{})
				row["portrait_recipe"]=previous.merged(motion.recipe,true)
				row["aya_motion_family_r02"]=true
	loaded[scene] = programs
	return programs


func _same_reference(ref: Dictionary, live: Dictionary) -> bool:
	if frontier.is_empty() or live.is_empty() or ref.get("scene") != frontier.scene or ref.get("source") != "OTR":
		return false
	for field: String in ["scene", "epoch", "visit_id", "source_owner"]:
		if frontier.get(field) != live.get(field):
			return false
	return true

func take(ref: Dictionary, live: Dictionary) -> Dictionary:
	# On a named fresh entry the first queue has no preceding displayed
	# dialogue. Only the exact live Session visit and its host entry anchor
	# may seed this edge. Restored mid-chapter references cannot start it.
	if not _same_reference(ref,live) and ref.get("source") == "OTR" and ref.get("scene") == live.get("scene") and (not live.has("schema") or live.get("aya_20a")=="fresh_named_19a"):
		var visit_key := "%s/%s/%s" % [live.get("epoch",""),live.get("visit_id",""),live.get("scene","")]
		for initial: Dictionary in _scene(ref.scene):
			if (initial.get("aya_native_entry",false) and initial.host_anchor==ref.get("step")
				and not native_entry_attempts.has(visit_key)):
				native_entry_attempts[visit_key]=true
				frontier=live.duplicate(true)
				frontier["step"]="@native-entry"
				suppressed={}
				attempt=""
				break
	if not _same_reference(ref, live) or not attempt.is_empty():
		return {}
	for program: Dictionary in _scene(ref.scene):
		if program.get("requires_historical_front",false) and not live.get("historical_06c",false):
			continue
		if live.get("historical_06c",false) and program.get("scope_grade")!="06c_legacy_completed_front" and program.id not in [
			"otr-visual-live:s03c_06c.tob:8852-9244","otr-visual-live:s03c_06c.tob:9509-9704",
			"otr-visual-live:s03c_06c.tob:9704-9817","otr-visual-mixed:s03c_06c.tob:8026-8435"]:
			continue
		if program.after_line != frontier.step or program.host_anchor != ref.get("step"):
			continue
		if ref.scene=="s03c_20a.tob" and not live.get("aya_20a") in ["legacy_line2","legacy_line71","fresh_named_19a"]:
			return {}
		var phase: String = program.get("20a_phase","")
		if phase=="art" and frontier.get("20a_G196_written")!=true:
			return {}
		if phase in ["near_end_se","tail"] and not _same_20a_visit(_20a_art_owner,live):
			return {}
		attempt = program.id
		var context := live.duplicate(true)
		context.merge({"source":"OTR", "actual_source_owner":true, "actual_source_cursor":true}, true)
		return {"id":program.id,"command":"otr.live_visual_delta","kind":"action","wait":"complete",
			"args":{}, "otr_live_visual_context":context, "program":program}
	return {}

func accept(action: Dictionary, receipt: Dictionary) -> bool:
	var ctx: Dictionary = action.get("otr_live_visual_context", {})
	if attempt != action.get("id") or attempt != receipt.get("program_id") or ctx.is_empty():
		return false
	for field: String in ["scene", "epoch", "visit_id", "source_owner"]:
		if receipt.get(field) != ctx.get(field):
			return false
	for exact_old: String in receipt.get("completed_audio_legacy_steps",[]):
		if not action.program.get("legacy_audio_by_source_pc",{}).has(exact_old):
			return false
		suppressed[exact_old] = true
	if receipt.get("status") == "otr_live_visual_committed":
		if ctx.scene=="s03c_20a.tob" and action.program.get("20a_phase") in ["white","art","near_end_se"]:
			_20a_commits.append(action.program.id)
		if Late06C.receipt_stage(action.program,receipt):
			_06c_bg20c_attestation = ctx.duplicate(true)
		if action.program.id=="otr-visual-20a-white:11974-12143" and ctx.scene=="s03c_20a.tob":
			frontier["20a_white_complete"]=true
		elif action.program.id=="otr-visual-20a-art:12195-12478" and ctx.scene=="s03c_20a.tob" and frontier.get("20a_G196_written")==true:
			_20a_art_owner=ctx.duplicate(true)
		elif action.program.get("20a_phase")=="near_end_se" and ctx.scene=="s03c_20a.tob":
			frontier["20a_font_word"]=action.program.get("original_font_word",{}).duplicate(true)
		for row: Dictionary in receipt.get("source_receipts",[]):
			if row.get("native")=="op28" and row.get("status")=="otr_source_line_font_pending":
				var body: Dictionary=row.get("receipt",{})
				frontier["20a_font_word"]={"size":body.get("size"),"source_pc":row.source_pc,
					"record_sha256":body.get("record_sha256")}
		for id: String in action.program.legacy_replacements_after_receipt:
			suppressed[id] = true
	return receipt.get("status") in ["otr_live_visual_committed", "otr_live_visual_held"]

func confirmed_aya_gallery_words(action: Dictionary, receipt: Dictionary) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	if (attempt!=action.get("id") or attempt!=receipt.get("program_id")
		or receipt.get("status")!="otr_live_visual_committed"):
		return out
	var ctx: Dictionary = action.get("otr_live_visual_context",{})
	if ctx.get("source")!="OTR" or not action.get("program",{}).get("aya_native",false):
		return out
	for field: String in ["scene","epoch","visit_id","source_owner"]:
		if not ctx.has(field) or ctx[field]!=receipt.get(field):
			return []
	for row: Dictionary in receipt.get("source_receipts",[]):
		if row.get("status")!="otr_aya_gallery_write_pending" or row.get("native")!="op4":
			continue
		var pc := int(row.get("source_pc",-1))
		var body: Dictionary = row.get("receipt",{})
		var expected := AyaGalleryWords.expected(ctx.scene,pc)
		if expected.size()!=2 or body.get("value")!=1 or body.get("index")!=expected[0] or body.get("record_sha256")!=expected[1]:
			return []
		out.append({"source_pc":pc,"source_index":expected[0],"value":1,
			"source_owner":ctx.source_owner,"epoch":ctx.epoch,"visit_id":ctx.visit_id})
	return out


func legacy_superseded(ref: Dictionary, live: Dictionary) -> bool:
	return not suppressed.is_empty() and _same_reference(ref,live) and suppressed.erase(ref.get("step"))

func legacy_audio_contract(ref: Dictionary, actual: Dictionary) -> Dictionary:
	if not _same_reference(ref,actual):
		return {}
	_scene(ref.scene)
	var prior: Dictionary = legacy_lanes.get(ref.scene,{}).get(ref.step,{})
	if prior.is_empty() or prior.after_line!=frontier.step:
		return {}
	return prior.merged({"source_owner":actual.source_owner,"epoch":actual.epoch,"visit_id":actual.visit_id},true)

func completed_06c_front() -> Dictionary:
	_scene("s03c_06c.tob")
	return completed_fronts.get("s03c_06c.tob",{}).duplicate(true)



static func _20a_cursor(cursor: Dictionary) -> bool:
	return (cursor.size()==4 and cursor.get("source")=="OTR"
		and cursor.get("scene")=="s03c_20a.tob" and cursor.get("coordinate")=="TOB_FILE"
		and _original_number(cursor.get("site"),450))


func _same_20a_visit(a: Dictionary, b: Dictionary) -> bool:
	return (a.get("scene")=="s03c_20a.tob" and a.get("scene")==b.get("scene")
		and a.get("epoch")==b.get("epoch") and a.get("visit_id")==b.get("visit_id")
		and a.get("source_owner")==b.get("source_owner"))


func body_20a_restore(ref: Dictionary, visit: Dictionary, saved_epoch: String) -> Dictionary:
	if (ref.get("source")!="OTR" or ref.get("scene")!="s03c_20a.tob" or ref.scene!=visit.get("scene")
		or ref.get("epoch")!=visit.get("epoch") or ref.get("visit_id")!=visit.get("visit_id")
		or visit.get("schema")!="otr-live-visual-bookmark/1" or saved_epoch.is_empty()
		or visit.get("aya_20a") not in ["legacy_line2","legacy_line71","fresh_named_19a"]):
		return {}
	var target := int(str(ref.step).trim_prefix("line-"))
	if (target < 4 or target > 71 or ref.step!="line-"+str(target)
		or (visit.aya_20a=="legacy_line71" and target!=71)):
		return {}
	# r07 is linear before the white-page barrier. Start with the latest
	# fully known pair of actor/background inputs, then apply only the
	# visual rows that preceded this dialogue. No opcodes come from a save.
	var base := {}
	var rows := []
	for program: Dictionary in _scene(ref.scene):
		if not str(program.id).begins_with("otr-visual-20a:s03c_20a.tob:"):
			continue
		var line := int(str(program.after_line).trim_prefix("line-"))
		if line >= target:
			break
		var pin: Dictionary = program.get("aya_prior_stage_repair",{})
		if (pin.has("actors") and pin.has("background") and pin.get("after_line")==program.after_line
			and pin.get("host_anchor")==program.host_anchor and pin.get("after_pc")==program.after_pc):
			base = pin
			rows.clear()
		rows.append_array(program.source_records)
	if base.is_empty() or rows.is_empty():
		return {}
	return {"context":visit.merged({"source":"OTR","actual_source_owner":true,"actual_source_cursor":true},true),
		"base":base, "rows":rows, "step":ref.step, "saved_epoch":saved_epoch}


func before_20a_G196(ref: Dictionary, live: Dictionary) -> bool:
	return (ref.get("step")=="otr-state-write:s03c_20a.tob:12143" and _same_reference(ref,live)
		and frontier.get("step")=="line-71" and frontier.get("20a_white_complete")==true
		and attempt=="otr-visual-20a-white:11974-12143")


func note_20a_G196(ref: Dictionary, live: Dictionary, receipt: Dictionary) -> void:
	if (not before_20a_G196(ref,live) or receipt.get("source_pc")!=12143
		or receipt.get("source_index")!=196 or receipt.get("after")!=1
		or receipt.get("epoch")!=live.epoch or receipt.get("visit_id")!=live.visit_id
		or receipt.get("source_owner")!=live.source_owner):
		return
	_20a_write=receipt.duplicate(true)
	frontier["20a_G196_written"]=true
	attempt=""


const MIDPOINT := "otr-20a-owned-line/1"
const MIDPOINT_PHASES := ["otr-visual-20a-white:11974-12143","otr-visual-20a-art:12195-12478",
	"otr-visual-20a-se:15158","otr-visual-20a-se:15858"]

static func _20a_expected_commits(step: String) -> Array:
	if not step.begins_with("line-") or not step.substr(5).is_valid_int():
		return []
	var n := step.substr(5).to_int()
	if step != "line-"+str(n) or n < 72 or n > 101:
		return []
	return MIDPOINT_PHASES.slice(0, 4 if n==101 else 3 if n>=95 else 2)

func make_20a_checkpoint(bookmark: Dictionary, visit: Dictionary) -> Dictionary:
	var ref: Dictionary = bookmark.reference
	if ref.get("scene")!="s03c_20a.tob" or not _same_20a_visit(_20a_art_owner, visit):
		return {}
	var expected := _20a_expected_commits(ref.step)
	if expected.is_empty() or expected != _20a_commits or _20a_write.is_empty():
		return {}
	return {"schema":MIDPOINT,"scene":ref.scene,"epoch":visit.epoch,"visit_id":visit.visit_id,
		"source_owner":visit.source_owner,"aya_20a":visit.aya_20a,"step":ref.step,
		"commits":_20a_commits.duplicate(),"write":_20a_write.duplicate(true)}

func _20a_saved_visit(bookmark: Dictionary, r: Dictionary, epoch: String) -> Dictionary:
	var ref: Dictionary = bookmark.reference
	var p: Variant = bookmark.get("otr_20a_checkpoint_v1")
	var marker: Variant = bookmark.get("otr_visual_visit_v1",{})
	if not p is Dictionary or p.size()!=9 or p.get("schema")!=MIDPOINT or p.get("scene")!=ref.scene or p.get("step")!=ref.step:
		return {}
	var expected := _20a_expected_commits(ref.step)
	if expected.is_empty() or p.get("commits")!=expected or not p.get("aya_20a") in ["legacy_line2","legacy_line71","fresh_named_19a"]:
		return {}
	# Reuse every fact required by the first-line approval. Only the
	# checkpoint's line binding differs and is independently checked above.
	if not _20a_cursor(bookmark.native_cursor) or not _20a_retained_parent(r,bookmark.epoch,bookmark.visit_id):
		return {}
	if not bookmark.state.get("ot",{}).get("replay_context",{}).is_empty():
		return {}
	var seed := bookmark.duplicate()
	seed.reference = ref.merged({"step":"line-2"},true)
	var resume: Dictionary = bookmark.resume
	if resume.get("origin")!="step" or resume.get("owner")!="" or resume.get("step",{}).get("id")!=ref.step:
		return {}
	seed.resume = resume.merged({"step":{"kind":"line","id":"line-2"}},true)
	if not _older_aya_opening_visit(seed,r,r.r_01d) or not _original_number(r.get("flags",{}).get("196"),1):
		return {}
	var w: Variant = p.get("write")
	if not w is Dictionary or not _original_number(w.get("source_pc"),12143) or not _original_number(w.get("source_index"),196) or w.get("after")!=1:
		return {}
	for field: String in ["epoch","visit_id","source_owner"]:
		var wanted: Variant = r.owner if field=="source_owner" else bookmark[field]
		if p.get(field)!=wanted or w.get(field)!=wanted:
			return {}
	var old := _20a_visit(bookmark.epoch,bookmark.visit_id,r.owner,p.aya_20a)
	if not marker.is_empty() and marker!=old:
		return {}
	return _20a_visit(epoch,bookmark.visit_id,r.owner,p.aya_20a)

func resume_20a_checkpoint(checkpoint: Dictionary, visit: Dictionary) -> void:
	_20a_art_owner = visit.duplicate(true)
	_20a_commits.assign(checkpoint.commits)
	_20a_write = checkpoint.write.duplicate(true)


static func valid_20a_font(ref: Dictionary, pin: Variant) -> bool:
	if not pin is Dictionary or pin.size()!=3 or ref.get("source")!="OTR":
		return false
	var sites := {"s03c_20a.tob":{"line-95":15190,"line-101":15890},
		"s03c_11a.tob":{"line-35":6947},"s03c_13a.tob":{"line-97":18082},
		"s03c_16c.tob":{"line-178":31749},"s03c_18a.tob":{"line-75":13542,"line-110":19263},
		"s03c_19a.tob":{"line-62":11502,"line-91":16406}}
	var expected: int = sites.get(ref.get("scene"),{}).get(ref.get("step"),-1)
	return (expected>=0 and _original_number(pin.get("source_pc"),expected)
		and _original_number(pin.get("size"),30)
		and pin.get("record_sha256")=="105c9fa22027d407d6db935a72374dbaa391fdca648e2400aeb6499b5a62acdd")


func font_20a_at(ref: Dictionary, live: Dictionary) -> Dictionary:
	var pin: Dictionary = frontier.get("20a_font_word",{})
	return pin.duplicate(true) if _same_reference(ref,live) and valid_20a_font(ref,pin) else {}
