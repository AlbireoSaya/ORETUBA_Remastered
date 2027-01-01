extends RefCounted
const ParsedRules=preload("res://fast/treatments.gd")
const FastArchive := preload("res://fast/archive.gd")
const FastIntegrity := preload("res://fast/integrity.gd")
## Offline-built exact direct STORE pins, not a generic global write channel.
## A verified source cue alone is not authority to mutate persistent profile.
const FILE := "presentation-ot-cg-writes-v1.json"
# Validated with the scene bytes named in each row. A different table still
# verifies its anchors against the decoded scripts.
const VERIFIED_TABLE_SHA256 := "1edec07bc022fd036296c73bbd2592579bd57d2221729ec29d74b0f735384487"
const COMMAND := "ot.cg_flag_write"
const ENTRY_CLASSES := {"ot-cg-write:s01_08d1.sob:728":"nonzero","ot-cg-write:s01_08d2.sob:728":"nonzero","ot-cg-write:s01_08d3.sob:728":"nonzero","ot-cg-write:s01_08d4.sob:768":"nonzero","ot-cg-write:s01_08e1.sob:728":"nonzero","ot-cg-write:s01_08e2.sob:728":"nonzero","ot-cg-write:s01_14k.sob:812":"any","ot-cg-write:s01_19a.sob:888":"any","ot-cg-write:s02_03a.sob:1152":"any","ot-cg-write:s02_03g.sob:940":"any","ot-cg-write:s02_05b.sob:728":"nonzero","ot-cg-write:s02_05c.sob:768":"nonzero","ot-cg-write:s02_09d1.sob:780":"nonzero","ot-cg-write:s02_09d2.sob:780":"nonzero","ot-cg-write:s02_17a.sob:888":"any","ot-cg-write:s03_03b.sob:724":"any","ot-cg-write:s03_15b.sob:780":"any","ot-cg-write:s03_15g.sob:812":"any","ot-cg-write:s03_23a.sob:888":"any","ot-cg-write:s04_03f1.sob:688":"nonzero","ot-cg-write:s04_03f2.sob:688":"nonzero","ot-cg-write:s04_03f3.sob:688":"nonzero","ot-cg-write:s04_03g.sob:808":"nonzero","ot-cg-write:s04_05e.sob:812":"any","ot-cg-write:s04_05h.sob:780":"any","ot-cg-write:s04_25b.sob:812":"any","ot-cg-write:s04_29a.sob:740":"any"}
const SCHEMA := "wingless-ot-cg-write-capability/1"
var last_error := ""
var _pins:Dictionary={}
var _flags:Dictionary={}

func _fail(reason:String)->bool:
	last_error=reason
	_pins={}
	_flags={}
	return false

func _whole(x:Variant)->bool:
	return x is int or (x is float and is_finite(x) and floor(x)==x)

func _sha(v:Variant)->bool:
	return v is String and v.length()==64 and v.is_valid_hex_number(false)

# Local to one Session preparation. Both write tables may name the same
# scene. Cache its actual file digest only after the requested check passes.
class SceneChecks extends RefCounted:
	var _matched: Dictionary = {}

	# Called only with an exact audited table. Keep path admission and error
	# reporting in the original ordered row loop. Workers read separate files.
	func prefetch(root: String, writes: Array, scenes: Dictionary) -> void:
		if OS.has_feature("nothreads") or WorkerThreadPool.get_caller_task_id()!=-1 or WorkerThreadPool.get_caller_group_id()!=-1:
			return
		var limit := int(ProjectSettings.get_setting("threading/worker_pool/max_threads", -1))
		var workers:=mini(2 if OS.has_environment("WINGLESS_CAPTURE_MANAGED") else 4, OS.get_processor_count())
		if limit >= 0:
			workers = mini(workers, limit)
		if workers < 2:
			return
		var pending := {}
		for row: Dictionary in writes:
			var entry: Dictionary = scenes.get(row.scene, {})
			var relative: Variant = entry.get("file")
			if (entry.get("sha256") != row.scene_sha256 or not relative is String
					or not relative.begins_with("scenes/") or relative.contains("..") or relative.contains("\\")):
				return
			var path := root.path_join("执行稿/r07").path_join(relative)
			if not _matched.has(path):
				pending[path] = row.scene_sha256
		var paths := pending.keys()
		if paths.size() < 2:
			return
		var digests: Array[String] = []
		digests.resize(paths.size())
		var check := func(index: int) -> void:
			var path: String = paths[index]
			digests[index] = FastArchive.get_sha256(path) if FastArchive.file_exists(path) else ""
		var task := WorkerThreadPool.add_group_task(check, paths.size(), workers, true, "OT scene checks")
		if task < 0:
			return
		WorkerThreadPool.wait_for_group_task_completion(task)
		for index in paths.size():
			if digests[index] == pending[paths[index]]:
				_matched[paths[index]] = digests[index]


	func matches(path: String, expected: String) -> bool:
		if _matched.get(path) == expected:
			return true
		if not FastArchive.file_exists(path) or FastArchive.get_sha256(path) != expected:
			return false
		_matched[path] = expected
		return true


static func _has_audited_anchors(bytes: PackedByteArray) -> bool:
	if bytes.is_empty():
		return false
	return FastIntegrity.digest(bytes)==VERIFIED_TABLE_SHA256


func configure(root:String,manifest:Dictionary={},use_audited_anchors:=false,scene_checks:SceneChecks=null)->bool:
	last_error=""
	_pins={}
	_flags={}
	var path:=root.path_join(FILE)
	if not FastArchive.file_exists(path):return true # no new mutation authority
	if manifest.is_empty():
		var m:Variant=JSON.parse_string(FastArchive.get_file_as_string(root.path_join("执行稿/r07/manifest.json")))
		if not m is Dictionary:return _fail("cg_write_manifest_unreadable")
		manifest=m
	var fixed_anchors := false
	var text: String
	if use_audited_anchors:
		var bytes := FastArchive.get_file_as_bytes(path)
		fixed_anchors = _has_audited_anchors(bytes)
		if fixed_anchors:
			var table:Variant=ParsedRules.decode(bytes)
			if table is Dictionary:
				return _configure_table(root,manifest,table,true,scene_checks,true)
			text = bytes.get_string_from_utf8()
	if not fixed_anchors:
		text = FastArchive.get_file_as_string(path)
	return _configure_table(root, manifest, JSON.parse_string(text), fixed_anchors, scene_checks)


# The caller derives fixed_anchors by hashing the same bytes it parsed here.
# Every referenced scene still has to match its current execution-file digest.
func _configure_table(root: String, manifest: Dictionary, table: Variant, fixed_anchors: bool, scene_checks: SceneChecks, own_rows:=false) -> bool:
	if not table is Dictionary or table.get("schema")!=SCHEMA or not _sha(table.get("scene_tree_sha256")) or table.get("scene_tree_sha256")!=manifest.get("scene_tree_sha256") or not table.get("writes") is Array:return _fail("cg_write_tree_mismatch")
	var declarations:Variant=table.get("declarations")
	if not declarations is Array or declarations.size()!=355:return _fail("cg_write_declaration_domain_unverified")
	var declaration_rows:Dictionary={}
	for item:Variant in declarations:
		if not item is Dictionary or not _whole(item.get("flag")):return _fail("cg_write_declaration_invalid")
		var flag:=int(item.flag)
		if declaration_rows.has(flag) or not _valid_declaration(flag,item.get("declaration")) or not item.get("gallery_asset_keys") is Array or item.gallery_asset_keys.is_empty():return _fail("cg_write_declaration_invalid")
		declaration_rows[flag]=item
		_flags[str(flag)]=true
	var scene_rows:Dictionary={}
	for row:Dictionary in manifest.get("scenes",[]):
		if row.get("source")=="OT":
			if scene_rows.has(row.get("scene")):return _fail("cg_write_duplicate_manifest_scene")
			scene_rows[row.scene]=row
	var checks:=preload("res://fast/rule_checks.gd").new()
	if own_rows:checks.begin(table.writes,_valid_pin)
	if fixed_anchors and scene_checks != null:
		scene_checks.prefetch(root, table.writes, scene_rows)
	var passed:=checks.collect()
	var cursor:=-1
	var seen:Dictionary={}
	var scene_verified:Dictionary={}
	var scene_docs:Dictionary={}
	for row:Variant in table.writes:
		cursor+=1
		if not row is Dictionary or row.get("source")!="OT" or not scene_rows.has(row.get("scene")):return _fail("cg_write_unknown_scene")
		var scene:String=row.scene
		var mr:Dictionary=scene_rows[scene]
		if not _sha(row.get("scene_sha256")) or row.scene_sha256!=mr.get("sha256") or not _sha(row.get("source_sha256")):return _fail("cg_write_scene_digest_mismatch")
		if not scene_verified.has(scene):
			var relative:Variant=mr.get("file")
			if not relative is String or not relative.begins_with("scenes/") or relative.contains("..") or relative.contains("\\"):return _fail("cg_write_scene_path")
			var sf:=root.path_join("执行稿/r07").path_join(relative)
			if fixed_anchors and scene_checks != null:
				if not scene_checks.matches(sf, row.scene_sha256):return _fail("cg_write_scene_bytes_mismatch")
			elif not FastArchive.file_exists(sf) or FastArchive.get_sha256(sf)!=row.scene_sha256:return _fail("cg_write_scene_bytes_mismatch")
			scene_verified[scene]=true
			if not fixed_anchors:
				var doc:Variant=JSON.parse_string(FastArchive.get_file_as_string(sf))
				if not doc is Dictionary:return _fail("cg_write_scene_unreadable")
				scene_docs[scene]=doc
		if not (_valid_pin(row) if passed.is_empty() else passed[cursor]):return _fail("cg_write_invalid_pin")
		if not fixed_anchors and row.get("mode","ordered_triple") in ["source_only","source_entry","source_tail"] and not _valid_source_anchor(row,scene_docs[scene]):return _fail("cg_write_source_anchor_mismatch")
		var flag:=int(row.args.flag)
		if not declaration_rows.has(flag) or row.declaration!=declaration_rows[flag].declaration or not declaration_rows[flag].gallery_asset_keys.has(row.asset_key):return _fail("cg_write_pin_declaration_domain_mismatch")
		var key:=scene+":"+str(int(row.origin_site.offset))
		if seen.has(key) or _pins.has(row.id):return _fail("cg_write_duplicate_site")
		seen[key]=true
		_pins[row.id]=row if own_rows else row.duplicate(true)
		_flags[str(int(row.args.flag))]=true
	return true

func _valid_declaration(flag:int,d:Variant)->bool:
	if flag<0 or flag>756:return false
	
	if not d is Dictionary or d.get("file")!="user_var.sob" or not _sha(d.get("sha256")) or d.get("type")!=0 or d.get("flags")!=2 or d.get("size")!=4 or d.get("initial")!=0:return false
	if not _whole(d.get("offset")) or int(d.offset)!=6436+10*flag or not _whole(d.get("storage_offset")):return false
	var h:Variant=d.get("raw_hex")
	if not h is String or h.length()!=20 or not h.is_valid_hex_number(false):return false
	var blob:PackedByteArray=h.hex_decode()
	if blob[0]!=0 or blob[1]!=2 or blob.decode_u32(2)!=int(d.storage_offset) or blob.decode_u32(6)!=4:return false
	return true

func _valid_pin(p:Dictionary)->bool:
	var site:Variant=p.get("origin_site")
	var args:Variant=p.get("args")
	if not site is Dictionary or site.size()!=2 or site.get("coordinate")!="SOB_CODE" or not _whole(site.get("offset")):return false
	if not args is Dictionary or args.size()!=2 or not _whole(args.get("flag")) or args.get("value")!=1:return false
	var flag:=int(args.flag)
	if flag<0 or flag>756:return false # controller's persistent domain; exact flags below additionally checked
	if p.get("id")!="ot-cg-write:%s:%d"%[p.scene,int(site.offset)]:return false
	var mode:String=p.get("mode","ordered_triple")
	if mode=="ordered_triple":
		if not _whole(p.get("shot_pc")) or not _whole(p.get("wait_pc")) or not (int(p.shot_pc)<int(site.offset) and int(site.offset)<int(p.wait_pc)):return false
	elif mode=="source_only":
		if p.has("shot_pc") or p.has("wait_pc"):return false
		for field in ["predecessor","anchor"]:
			var a:Variant=p.get(field)
			if not a is Dictionary or not a.get("id") is String or not _whole(a.get("pc")):return false
		if not _whole(p.get("source_call_pc")) or not(int(p.predecessor.pc)<int(p.source_call_pc) and int(p.source_call_pc)<int(site.offset) and int(site.offset)<int(p.anchor.pc)):return false
	elif mode=="source_entry":
		if ENTRY_CLASSES.get(p.id)!=p.get("entry_G864") or p.has("shot_pc") or p.has("wait_pc") or p.has("predecessor") or not p.get("entry_step") is String or p.entry_step.is_empty():return false
		var a:Variant=p.get("anchor")
		if not a is Dictionary or not a.get("id") is String or not _whole(a.get("pc")) or not _whole(p.get("source_call_pc")) or not (int(p.source_call_pc)<int(site.offset) and int(site.offset)<int(a.pc)):return false
	elif mode=="source_tail":
		if p.id!="ot-cg-write:s02_15c.sob:62864" or p.get("gallery_unlock_only")!=true or p.get("asset_key")!="OT:PIC.LPK/hiy25.elg" or int(args.flag)!=157 or p.has("shot_pc") or p.has("wait_pc") or p.has("source_call_pc") or not p.get("predecessor") is Dictionary or p.predecessor.get("id")!="line-1506" or p.predecessor.get("pc")!=62788 or not p.get("anchor") is Dictionary or p.anchor.get("id")!="ot-3195:s02_15c.sob:credits" or p.anchor.get("pc")!=63288:return false
	else:return false
	if p.id=="ot-cg-write:s02_15c.sob:62864" and mode!="source_tail":return false
	if p.id!="ot-cg-write:s02_15c.sob:62864" and p.has("gallery_unlock_only"):return false
	if ENTRY_CLASSES.has(p.id) and mode!="source_entry":return false
	# Exact added post-source-dialogue pin must never silently downgrade to
	# ordinary source-only eligibility when its completion field is absent.
	if p.get("id")=="ot-cg-write:s03_14d.sob:58228":
		var req:Variant=p.get("required_source_dialogue")
		if mode!="source_only" or not req is Dictionary or req.get("line_id")!="ot.source.line:s03_14d.sob:57916" or req.get("source_scene")!=p.scene or req.get("base_previous_line")!=p.predecessor.id or req.get("following_anchor")!=p.anchor.id or req.get("source_h462_pc")!=57916 or not _sha(req.get("source_text_sha256")):return false
	elif p.has("required_source_dialogue"):return false
	var raw:Variant=p.get("raw_words")
	if not raw is Array or raw.size()!=3 or raw[0]!=31 or raw[1]!=1 or not _whole(raw[2]):return false
	if not _valid_declaration(flag,p.get("declaration")):return false
	if not p.get("gallery_matches") is Array or p.gallery_matches.is_empty() or not p.get("asset_key") is String:return false
	for m:Variant in p.gallery_matches:
		if not m is Dictionary or not m.get("read_words") is Array or m.read_words.size()!=3 or m.read_words[0]!=32 or m.read_words[1]!=raw[2]:return false
		if not m.get("branch_words") is Array or m.branch_words.size()!=3 or m.branch_words[0]!=30 or m.branch_words[1]!=0:return false
		if not _whole(m.get("read_pc")) or m.get("branch_pc")!=int(m.read_pc)+12 or not _whole(m.get("target_pc")) or int(m.target_pc)<=int(m.branch_pc):return false
		if not m.get("gallery_asset_use") is Dictionary or m.gallery_asset_use.get("key")!=p.asset_key or m.gallery_asset_use.get("role")!="gallery_viewer_layer":return false
		if not m.get("producer_pairs") is Array or m.producer_pairs.is_empty():return false
		for pair:Variant in m.producer_pairs:
			if not pair is Array or pair.size()!=2 or not _whole(pair[0]) or not _whole(pair[1]) or not(int(m.branch_pc)+12<=int(pair[0]) and int(pair[0])<=int(pair[1]) and int(pair[1])<int(m.target_pc)):return false
	return true

func _valid_source_anchor(p:Dictionary,doc:Dictionary)->bool:
	var steps:Variant=doc.get("steps")
	if not steps is Array:return false
	if p.get("mode")=="source_tail":
		if steps.size()<2:return false
		var pred:Dictionary=steps[-2];var ctrl:Dictionary=steps[-1]
		return pred.get("kind")=="line" and pred.get("id")==p.predecessor.id and pred.get("origin",{}).get("site",{}).get("source_address")==p.predecessor.pc and ctrl.get("kind")=="dispatch" and ctrl.get("id")==p.anchor.id and ctrl.get("resolver")=="ot.credits_then_jump" and ctrl.get("origin",{}).get("site")==p.anchor.pc and ctrl.get("args",{}).get("child",{}).get("h0")==p.anchor.pc
	if p.get("mode")=="source_entry":
		if doc.get("entry")!=p.entry_step or steps.is_empty() or steps[0].get("id")!=p.entry_step:return false
		for step:Dictionary in steps:
			if step.get("kind")=="line":return step.get("id")==p.anchor.id and step.get("origin",{}).get("site",{}).get("source_address")==p.anchor.pc
			if step.get("kind") not in ["action","parallel"]:return false
		return false
	var prev:=-1
	var nxt:=-1
	for i in steps.size():
		var step:Dictionary=steps[i]
		for field in ["predecessor","anchor"]:
			var pin:Dictionary=p[field]
			if step.get("id")!=pin.id:continue
			if step.get("kind")!="line" or step.get("origin",{}).get("site",{}).get("source_address")!=pin.pc:return false
			if field=="predecessor":prev=i
			else:nxt=i
	if prev<0 or nxt<=prev:return false
	for i in range(prev+1,nxt):
		if steps[i].get("kind") not in ["action","parallel"]:return false
	return true

## A source-only pin requires actual completion of its exact previous line
## in the current trusted visit. Session must capture this on advance, not
## reconstruct it from a bookmark, a destination scene, or a synthetic cue.
func source_path_ready(pin:Dictionary,location:Dictionary,completed_line:Dictionary,completed_source_dialogue:Dictionary={},source_entry:Dictionary={})->bool:
	if pin.get("mode")=="source_entry":
		if source_entry.get("source")!="OT" or source_entry.get("scene")!=pin.scene or source_entry.get("entry_step")!=pin.entry_step or source_entry.get("epoch")!=location.get("epoch") or source_entry.get("visit_id")!=location.get("visit_id") or location.get("source")!="OT" or location.get("scene")!=pin.scene or not source_entry.get("G864") is int or source_entry.get("G892")!=0 or source_entry.get("G905")!=0 or source_entry.get("parent_offset")!=1984:return false
		return pin.entry_G864=="any" or source_entry.G864!=0
	if pin.get("mode","ordered_triple") not in ["source_only","source_tail"]:return true
	if pin.has("required_source_dialogue"):
		var req:Dictionary=pin.required_source_dialogue
		if completed_source_dialogue.get("source")!="OT" or completed_source_dialogue.get("scene")!=pin.scene or completed_source_dialogue.get("line_id")!=req.line_id or completed_source_dialogue.get("phase")!="completed" or completed_source_dialogue.get("epoch")!=location.get("epoch") or completed_source_dialogue.get("visit_id")!=location.get("visit_id"):return false
	return not completed_line.is_empty() and location.get("source")=="OT" and completed_line.get("source")=="OT" and location.get("scene")==pin.scene and completed_line.get("scene")==pin.scene and completed_line.get("step")==pin.predecessor.id and location.get("epoch") is String and not location.epoch.is_empty() and completed_line.get("epoch")==location.epoch and location.get("visit_id") is String and not location.visit_id.is_empty() and completed_line.get("visit_id")==location.visit_id

func resolve(location:Dictionary,action:Dictionary,state:Dictionary={})->Dictionary:
	if not last_error.is_empty():return {"ok":false,"reason":last_error}
	if location.get("source")!="OT" or not location.get("scene") is String or location.get("step")!=action.get("id") or action.get("kind")!="action" or action.get("command")!=COMMAND or action.get("verified_source_cue")!=true or action.get("wait")!="none" or action.get("optional_stage_route",false)==true:return {"ok":false,"reason":"cg_write_source_reference_not_verified"}
	var p:Dictionary=_pins.get(action.id,{})
	var origin:Variant=action.get("origin")
	if p.is_empty() or p.scene!=location.scene or not origin is Dictionary or origin.get("system") not in ["OT","original_source"] or origin.get("site")!=p.origin_site or origin.get("source_sha256")!=p.source_sha256 or action.get("args")!=p.args:return {"ok":false,"reason":"cg_write_pin_mismatch"}
	var flag:=int(p.args.flag)
	var before:Variant=null
	if not state.is_empty():
		if not state.get("ot") is Dictionary or not state.ot.get("flags") is Dictionary:return {"ok":false,"reason":"cg_write_state_unavailable"}
		before=state.ot.flags.get(str(flag),0)
		if not _whole(before):return {"ok":false,"reason":"cg_write_old_flag_invalid"}
		before=int(before)
	return {"ok":true,"pin":p.duplicate(true),"flag":flag,"before":before,"after":1}

## Given a verified exact source STORE reached now, preserve existing
## ControlsOT persistence union. Do not clear profile on old story restore.
## Caller owns source ordering; call BEFORE wait, independently of G905 helper
## gates. No arbitrary caller may replace the explicit cursor predicate.
func apply_write(location:Dictionary,action:Dictionary,state:Dictionary,profile:Dictionary,controls:Object,completed_line:Dictionary={},completed_source_dialogue:Dictionary={},source_entry:Dictionary={})->Dictionary:
	var admitted:=resolve(location,action,state)
	if not admitted.ok:return admitted
	if not source_path_ready(admitted.pin,location,completed_line,completed_source_dialogue,source_entry):return {"ok":false,"reason":"cg_source_only_path_unproved"}
	if not state.get("ot") is Dictionary or not state.ot.get("flags") is Dictionary or not profile.get("ot_flags",{}) is Dictionary or not is_instance_valid(controls) or not controls.has_method("persistent_state"):return {"ok":false,"reason":"cg_write_state_unavailable"}
	var next:=state.duplicate(true)
	var key:=str(int(admitted.pin.args.flag))
	var old:Variant=next.ot.flags.get(key,0)
	if not _whole(old):return {"ok":false,"reason":"cg_write_old_flag_invalid"}
	next.ot.flags[key]=1
	next.profile=profile.duplicate(true)
	var delta:Variant=controls.call("persistent_state",next)
	if not delta is Dictionary or not delta.get("ot_flags") is Dictionary or delta.ot_flags.get(key)!=1:return {"ok":false,"reason":"cg_write_persistence_contract_failed"}
	var committed:=merge_profile(profile,delta)
	next.profile=committed.duplicate(true)
	return {"ok":true,"state":next,"profile":committed,"flag":int(key),"value":1,"changed":old!=1}

func merge_profile(current:Dictionary,incoming:Dictionary)->Dictionary:
	# Preserve existing Session shallow-merge behavior except this proven
	# write domain: once a pinned profile flag is 1, stale story snapshots
	# or host plan profile cannot set it to zero. Explicit user profile load
	# remains a distinct operation and must not union across profiles.
	# Detach the result once. A large read bank present in both profiles
	# would otherwise be deep-copied just to be overwritten immediately.
	var merged := current.merged(incoming, true).duplicate(true)
	if _flags.is_empty() or not (current.has("ot_flags") or incoming.has("ot_flags")):return merged
	var old:Variant=current.get("ot_flags",{})
	var new:Variant=merged.get("ot_flags",{})
	if not old is Dictionary:return merged
	if not new is Dictionary:new=old.duplicate(true)
	for key in _flags:
		if old.get(key)==1:new[key]=1
	merged["ot_flags"]=new
	return merged
