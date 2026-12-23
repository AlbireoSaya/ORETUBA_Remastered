extends RefCounted
const Catalog := preload("res://formal/session_cue_catalog.gd")
const CuePacks=preload("res://formal/session_cue_packs.gd")
const WholePlan=preload("res://formal/ot_whole_owner_plan.gd")
const UIEntry=preload("res://formal/ot_ui_entry_pin.gd")

const SCHEMA := "wingless-cue-overlay/1"
const OTAChapter = preload("res://formal/side_ota_chapter_program.gd")
const OTR_AUDIO_FILE := "presentation-otr-source-audio-cues-v1.json"
const OTR_AUDIO_SHA := "eaa57703b34232f3a0a2a286a6b10b2b4467378c585110bf4cbf88321e224474"
const OTR_STATE_FILE := "presentation-otr-source-state-cues-v1.json"
const OTR_STATE_SHA := "2d67346d5636c8654707dbf44ba543011c65ca087b466392748b89b3fd04770b"
const OTR_SPAN_FILE := "presentation-otr-stage-span-cues-v1.json"
const OTR_SPAN_SHA := "8c0ffbdec8634abb3224d98d166d092ad1409f5c9cb0470a3e0ae352e0b3ad47"
const SOURCE_DIALOGUE_FILE := "presentation-ot-source-dialogue-v1.json"
const SOURCE_DIALOGUE_SHA := "7ae00ba880296a9d686e5b0f00feb761c191e1e88e9e7b54669a73f5840fee6b"
const FILES := ["presentation-visual-chapter01-v2.json", "presentation-audio-chapter01.json", "presentation-ot-stage-v1.json", "presentation-ot-source-state-v1.json", "presentation-ot-stage-entry-cues-v1.json", "presentation-ot-stage-span-cues-v1.json", "presentation-ot-stage-cg-span-cues-v1.json", "presentation-ot-cg-state-only-v1.json", "presentation-ot-approx-cues-v1.json", "presentation-ot-reference-audio-v1.json", "presentation-ot-reference-audio-entry-v1.json", "presentation-ot-reference-audio-owner-v1.json", "presentation-ot-reference-audio-tail-v1.json", SOURCE_DIALOGUE_FILE, "presentation-ot-reference-audio-residual-v1.json", "presentation-ot-reference-audio-stream-v1.json", "presentation-ot-ui-cues-v1.json", "presentation-ot-lighting-cues-v1.json", "presentation-ota-11_1a.json", OTR_SPAN_FILE, OTR_STATE_FILE, OTR_AUDIO_FILE]
const LEGACY_SKIP := "omit_legacy_cue"
const VERIFIED_CUE := "verified_source_cue"
const OPTIONAL_STAGE := "optional_stage_route"
const CONDITIONAL_SKIP := "omit_legacy_if_stage_route"
const SPAN_SKIP := "omit_legacy_if_stage_span"
const REF_AUDIO_SKIP := "omit_legacy_if_reference_audio"

var last_error := ""
var _patches: Dictionary = {}
var _catalog: Catalog
var ota := OTAChapter.new()
var whole_plan=WholePlan.new()
var inherited_plan=WholePlan.new()
var opening_plan=WholePlan.new()


func configure(directory: String, manifest: Dictionary, use_catalog := true) -> bool:
	last_error = ""
	_patches = {}
	_catalog = null
	if not ota.configure(directory, manifest):
		return _fail(ota.error)
	inherited_plan.inherited = true
	opening_plan.opening = true
	if use_catalog and FileAccess.file_exists(directory.path_join(Catalog.FILE)):
		var candidate := Catalog.new()
		if candidate.open(directory, manifest, ota.active, [whole_plan, inherited_plan, opening_plan]):
			_catalog = candidate
			_patches = candidate.scenes
			return true
	var hashes := {}
	for row: Dictionary in manifest["scenes"]:
		hashes[_scene_key(row)] = row["sha256"]

	for leaf: String in FILES:
		if ota.active and leaf == "presentation-ota-11_1a.json":
			continue
		var path := directory.path_join(leaf)
		if not FileAccess.file_exists(path):
			continue
		# Unfamiliar pack revisions still use the original JSON path and checks.
		var packed_format: Dictionary = CuePacks.INDEX.get(leaf,{})
		var stream := CuePacks.open_fixed(path, packed_format)
		var bytes := PackedByteArray() if stream != null else FileAccess.get_file_as_bytes(path)
		if leaf==SOURCE_DIALOGUE_FILE and FileAccess.get_sha256(path)!=SOURCE_DIALOGUE_SHA:return _fail("原补正文合同指纹不符")
		if leaf==OTR_SPAN_FILE and FileAccess.get_sha256(path)!=OTR_SPAN_SHA:return _fail("OTR原位区间合同指纹不符")
		if leaf==OTR_STATE_FILE and FileAccess.get_sha256(path)!=OTR_STATE_SHA:return _fail("OTR原位状态合同指纹不符")
		if leaf==OTR_AUDIO_FILE and FileAccess.get_sha256(path)!=OTR_AUDIO_SHA:return _fail("OTR原位音效合同指纹不符")
		var data: Variant = {"schema":packed_format.schema,"scene_tree_sha256":packed_format.scene_tree_sha256,"scenes":[]} if stream != null else JSON.parse_string(bytes.get_string_from_utf8().trim_prefix("\ufeff"))
		if not data is Dictionary or data.get("schema") != SCHEMA \
				or data.get("scene_tree_sha256") != manifest.get("scene_tree_sha256") \
				or not data.get("scenes") is Array:
			return _fail("%s 的演出合同版本或场景树不匹配。" % leaf)
		var digest: String
		if stream != null:
			digest = packed_format.sha256
		else:
			var hash := HashingContext.new()
			hash.start(HashingContext.HASH_SHA256)
			hash.update(bytes)
			digest = hash.finish().hex_encode()
		var keys := {}
		var count: int = packed_format.spans.size() / 2 if stream != null else data.scenes.size()
		for index: int in count:
			var patch: Variant = CuePacks.read_patch(stream, packed_format.spans, index) if stream != null else data.scenes[index]
			if not patch is Dictionary or not patch.get("source") is String or not patch.get("scene") is String:
				return _fail("%s 含无效的源、场标识。" % leaf)
			var key := _scene_key(patch)
			if keys.has(key) or not hashes.has(key) or patch.get("scene_sha256") != hashes[key] \
					or not patch.get("before") is Array or not patch.get("suppress") is Array:
				return _fail("%s 的场级摘要、动作范围或基线不符：%s" % [leaf, key])
			keys[key] = true
			var input := {"sha256":digest,"leaf":leaf}
			if stream == null:
				input["data"] = patch
			else:
				input["block"] = CuePacks.pack(patch)
				if input.block.bytes.is_empty():return _fail("%s 的场级摘要、动作范围或基线不符：%s" % [leaf,key])
			_patches.get_or_add(key, []).append(input)
	# Alternate data is optional: any mismatch disables upgrades, never the verified default.
	whole_plan.configure(directory,manifest,_patches,_scene_inputs)
	inherited_plan.configure(directory,manifest,_patches,_scene_inputs)
	opening_plan.configure(directory,manifest,_patches,_scene_inputs)
	return true


# Called once per scene application or whole-owner validation. Projected
# steps retain whatever they need after the local decoded rows go out of scope.
func _scene_inputs(key:String) -> Array:
	if _catalog != null:
		return _catalog.scene_inputs(key)
	var inputs: Array = []
	for stored: Dictionary in _patches.get(key,[]):
		if not stored.has("block"):
			inputs.append(stored)
		else:
			inputs.append({"leaf":stored.leaf,"sha256":stored.sha256,"data":CuePacks.unpack(stored.block)})
	return inputs


func plan_for_marker(marker:Variant):
	if marker is Dictionary and not opening_plan.plan_sha.is_empty() and marker.get("plan_sha256")==opening_plan.plan_sha:return opening_plan
	return inherited_plan if marker is Dictionary and not inherited_plan.plan_sha.is_empty() and marker.get("plan_sha256")==inherited_plan.plan_sha else whole_plan

func apply(scene: Dictionary, whole:Variant=false, supplement := {}) -> Dictionary:
	last_error = ""
	if ota.owns(scene):
		var projected := ota.apply(scene)
		last_error = ota.error if projected.is_empty() else ""
		return projected
	var selected_plan=opening_plan if whole is String and whole=="opening" else (inherited_plan if whole is String and whole=="inherited" else whole_plan)
	var key := _scene_key(scene)
	if not _patches.has(key) and supplement.is_empty():
		return {} if whole else scene
	var default_inputs := _scene_inputs(key) if _patches.has(key) else []
	var active_inputs := default_inputs
	if not whole and scene.source == "OT" and scene.scene == "s01_14j1.sob":
		# The three standalone CG spans require no existing OT host.
		# The default route reaches them with a live owner from +13088.
		# Replace just that pinned span overlay with its four complete
		# source pairs, including the missing first shot at +21940.
		var spans := -1
		for i: int in default_inputs.size():
			if default_inputs[i].leaf == "presentation-ot-stage-cg-span-cues-v1.json" \
					and default_inputs[i].sha256 == "afaa6d95b23a50ed4261fee5f421a1aa5cd1100146debbf5c89e0964c8fd104e":
				spans = i
		var interval := _bridge_interval(scene,spans >= 0)
		if not interval.is_empty():
			active_inputs = default_inputs + [interval]
			if spans >= 0:
				# Source progress belongs between each new shot and wait.
				# Keep the original writes at their existing anchors. Only
				# replace the superseded visual pair and its suppression.
				var writes: Dictionary = default_inputs[spans].duplicate(true)
				writes.data.span_suppress = []
				for group: Dictionary in writes.data.before:
					group.actions = group.actions.filter(func(a: Dictionary) -> bool:
						return a.command not in ["ot.stage_cg_shot","ot.stage_cg_wait"])
				active_inputs[spans] = writes
	if whole:
		if not selected_plan.patches.has(key):return {}
		active_inputs=selected_plan.scene_patches(key)
	if not supplement.is_empty():
		if scene.source != "OT" or supplement.get("scene") != scene.scene:
			return _invalid_scene(key, "补显原位与执行场景不一致")
		# This list contains only extra H462 lines. Never let it retire old
		# media or change a historical whole-scene stage revision.
		var additions := {"data": supplement, "sha256": "", "leaf": SOURCE_DIALOGUE_FILE, "supplement": true}
		default_inputs = default_inputs + [additions]
		active_inputs = active_inputs + [additions]

	var ids := {}
	var indices := {}
	for index in scene["steps"].size():
		var step: Dictionary = scene["steps"][index]
		ids[step["id"]] = step
		indices[step["id"]] = index

	if whole:
		var pin:Dictionary=selected_plan.scene_pin(scene.scene)
		if pin.get("entry_step")!=scene.get("entry"):return _invalid_scene(key,"whole upgrade entry mismatch")
		for old:Dictionary in pin.retire_legacy_ids:
			if not ids.has(old.id) or not _old_presentation(ids[old.id]) or not str(ids[old.id].get("command","")).begins_with("stage."):return _invalid_scene(key,"whole upgrade nonvisual retirement")
	var suppressed := {}
	var span_suppressed := {}
	var reference_audio_owners := {}
	var source_dialogue_pins:Dictionary={}
	for input:Dictionary in default_inputs:
		if input.get("leaf")!=SOURCE_DIALOGUE_FILE:continue
		for slot:Dictionary in input.data.before:
			var previous := ""
			for cue:Dictionary in slot.actions:
				if input.get("supplement") == true:
					var pin: Dictionary = cue.get("source_dialogue", {})
					if pin.get("text_grade") != "reviewed_supplement" or pin.get("following_anchor") != slot.anchor \
							or pin.get("previous_line") != (pin.get("base_previous_line") if previous.is_empty() else previous) \
							or pin.get("display_kind") not in ["pause", "sign", "crowd"] or pin.get("source_text_cp932") != str(cue.get("text")) + "$":
						return _invalid_scene(key,"新增补显原位或前后关系不符")
					previous = cue.id
				elif cue.get("source_dialogue",{}).get("text_grade") == "reviewed_supplement":
					return _invalid_scene(key,"旧演出不得代替补显证据")
				if cue.get("kind")!="line":continue
				if source_dialogue_pins.has(cue.get("id")) or not _valid_source_dialogue(cue,scene):return _invalid_scene(key,"原补正文身份不符")
				source_dialogue_pins[cue.id]=cue.source_dialogue
	for pin:Dictionary in source_dialogue_pins.values():
		if not ids.has(pin.following_anchor) or not (pin.previous_line=="" or ids.has(pin.previous_line) or source_dialogue_pins.has(pin.previous_line)) or not (pin.base_previous_line=="" or ids.has(pin.base_previous_line)):return _invalid_scene(key,"原补正文前后锚不符")
		if pin.base_previous_line!="" and (ids[pin.base_previous_line].get("kind")!="line" or indices[pin.base_previous_line]>=indices[pin.following_anchor]):return _invalid_scene(key,"原补正文间隙不符")
	var first_line:Dictionary={}
	for step:Dictionary in scene.steps:
		if step.get("kind")=="line":
			first_line=step;break
	var by_anchor := {}
	var sites := {}
	var new_ids := {}
	var ui_verified_ids := {}
	for step: Dictionary in scene["steps"]:
		if step.get("kind") == "action" and _valid_action(step, scene["source"]):
			sites[_source_order(step)] = true
	var signature := ""
	var reanchors: Array = []
	for input: Dictionary in active_inputs:
		var patch: Dictionary = input["data"]
		signature += input["sha256"]
		if patch.has("approx_reanchor"):
			if input.get("leaf") != "presentation-ot-approx-cues-v1.json" or not patch.approx_reanchor is Array:
				return _invalid_scene(key,"近似演出原位重锚表无效")
			reanchors.append_array(patch.approx_reanchor)
		for id: Variant in patch["suppress"]:
			if not id is String or not ids.has(id) or suppressed.has(id) or span_suppressed.has(id) or not _old_presentation(ids[id]):
				return _invalid_scene(key, "不能停用未声明的制作轨动作 " + str(id))
			suppressed[id] = "optional" if patch.get(OPTIONAL_STAGE, false) == true else "always"
		var span_ids: Variant = patch.get("span_suppress", [])
		var approx_ids: Variant = patch.get("approx_suppress", [])
		if not approx_ids is Array or not span_ids is Array:
			return _invalid_scene(key,"近似演出旧轨定义无效")
		span_ids = span_ids + approx_ids
		if not span_ids is Array:
			return _invalid_scene(key, "区间旧制作轨定义无效")
		for row: Variant in span_ids:
			if not row is Dictionary or not row.get("id") is String or not row.get("span_id") is String or row.span_id.is_empty() \
					or not ids.has(row.id) or suppressed.has(row.id) or span_suppressed.has(row.id) or not _old_presentation(ids[row.id]):
				return _invalid_scene(key, "不能区间停用未声明制作轨动作 " + str(row))
			span_suppressed[row.id] = row.span_id
		var audio_owners: Variant=patch.get("reference_audio_owners",[])
		if not audio_owners is Array:
			return _invalid_scene(key,"参考音效所有者记录无效")
		for row: Variant in audio_owners:
			if not row is Dictionary or not row.get("id") is String or not ids.has(row.id) or reference_audio_owners.has(row.id) or not _old_presentation(ids[row.id]) or ids[row.id].get("command")!="audio.se_play" or not ids.has(row.get("anchor")) or (not ids.has(row.get("previous_line")) and not (_valid_entry_audio(row,scene,first_line) and row.get("previous_line")=="" and row.get("anchor")==first_line.id and indices[row.id]<indices[first_line.id]) and not (input.get("leaf")==SOURCE_DIALOGUE_FILE and _valid_dialogue_bridge(row,source_dialogue_pins) and row.get("phase")=="owner" and row.get("previous_line")=="")):
				return _invalid_scene(key,"参考音效旧所有者不匹配")
			if row.get("scope")=="source_dialogue_bridge" and (input.get("leaf")!=SOURCE_DIALOGUE_FILE or not _valid_dialogue_bridge(row,source_dialogue_pins) or row.get("phase")!="owner" or row.get("anchor")!=row.bridge.following_anchor or row.get("previous_line")!=row.bridge.base_previous_line or indices[row.id]>=indices[row.anchor] or (row.previous_line!="" and indices[row.id]<=indices[row.previous_line])):return _invalid_scene(key,"原补正文旧音所属间隙不符")
			reference_audio_owners[row.id]=row.duplicate(true)
		for slot: Variant in patch["before"]:
			if not slot is Dictionary or not slot.get("anchor") is String or not ids.has(slot["anchor"]) \
					or not slot.get("actions") is Array or slot["actions"].is_empty():
				return _invalid_scene(key, "补充演出缺少既有步骤锚")
			var actions: Array = by_anchor.get_or_add(slot["anchor"], [])
			for action: Variant in slot["actions"]:
				if not action is Dictionary or not (_valid_action(action, scene["source"]) or (input.get("leaf")==SOURCE_DIALOGUE_FILE and source_dialogue_pins.has(action.get("id")) and _valid_source_dialogue(action,scene))):
					return _invalid_scene(key, "只允许已核原位动作进入演出调度")
				if action.get("approx_reference_audio")==true and action.get("reference_audio_preflight",{}).get("scope")=="source_dialogue_bridge":
					var pre:Dictionary=action.reference_audio_preflight
					if input.get("leaf")!=SOURCE_DIALOGUE_FILE or not _valid_dialogue_bridge(pre,source_dialogue_pins) or pre.get("phase") not in ["before","after"]:return _invalid_scene(key,"原补正文音效能力不符")
					if pre.phase=="before" and (action.get("approx_source_predecessor")!=pre.bridge.previous_line or action.get("approx_source_anchor")!=pre.bridge.line_id or _source_order(action).x>=int(pre.bridge.source_h462_pc)):return _invalid_scene(key,"原补正文前音效不符")
					if pre.phase=="after" and (action.get("approx_source_predecessor")!=pre.bridge.line_id or action.get("approx_source_anchor")!=pre.bridge.following_anchor or _source_order(action).x<int(pre.bridge.source_h462_pc)+72):return _invalid_scene(key,"原补正文后音效不符")
				elif action.get("approx_reference_audio")==true and str(action.get("approx_source_predecessor","")).is_empty():
					if not _valid_entry_audio(action.get("reference_audio_preflight",{}),scene,first_line) or action.get("approx_source_anchor")!=first_line.id or indices[slot.anchor]>indices[first_line.id] or _source_order(action).x>=_step_source_offset(first_line):
						return _invalid_scene(key,"首句源音效入口证据无效")
				if action.has("source_ui_entry") and (input.get("leaf")!="presentation-ot-ui-cues-v1.json" or action.get("command")!="ot.stage_approx" or action.get("origin",{}).get("system")!="original_source" or not UIEntry.baseline_matches(action,scene,slot.anchor,first_line)):
					return _invalid_scene(key,"首句原位正文框入口证据无效")
				if action.get("command") == "ot.stage_approx":
					var pred: String = action.approx_source_predecessor
					if not pred.is_empty() and (not ids.has(pred) or ids[pred].get("kind") != "line"):
						return _invalid_scene(key,"近似演出原正文前态不匹配")
				if action.get("command")=="otr.stage_span":
					if input.get("leaf")!=OTR_SPAN_FILE or scene.get("source")!="OTR" or not _otr_span_anchor(action,patch,slot,scene,ids,indices):return _invalid_scene(key,"OTR 原位区间锚/旧轨不匹配")
				elif input.get("leaf")==OTR_SPAN_FILE:return _invalid_scene(key,"OTR 区间表含未核动作")
				if action.get("command")=="otr.source_state_write":
					if input.get("leaf")!=OTR_STATE_FILE or scene.get("source")!="OTR" or not _otr_state_anchor(action,patch,slot,scene,ids,indices):return _invalid_scene(key,"OTR 原位状态锚不符")
				elif input.get("leaf")==OTR_STATE_FILE:return _invalid_scene(key,"OTR 原位状态表含未核动作")
				if action.get("command")=="otr.source_audio":
					if input.get("leaf")!=OTR_AUDIO_FILE or scene.get("source")!="OTR"or not _otr_audio_anchor(action,patch,slot,scene,ids,indices):return _invalid_scene(key,"OTR 原位音效锚不符")
				elif input.get("leaf")==OTR_AUDIO_FILE:return _invalid_scene(key,"OTR 原位音效表含未核动作")
				var site := _source_order(action)
				if ids.has(action["id"]) or new_ids.has(action["id"]) or sites.has(site):
					return _invalid_scene(key, "步骤 ID 或原坐标顺序重复 " + action["id"])
				new_ids[action["id"]] = true
				if input.get("leaf") == "presentation-ot-ui-cues-v1.json" and action.get("command") == "ot.stage_approx":
					ui_verified_ids[action["id"]]=true
				sites[site] = true
				var verified: Dictionary = action.duplicate(false)
				verified[VERIFIED_CUE] = true
				if patch.get(OPTIONAL_STAGE, false) == true:
					verified[OPTIONAL_STAGE] = true
				actions.append(verified)

	# Source-proven same-interval reanchor: only move already verified cues,
	# never a baseline step or an original control/destination.
	var relocated := {}
	for move: Variant in reanchors:
		if not move is Dictionary or not move.get("id") is String or relocated.has(move.id) or not move.get("from_anchor") is String or not move.get("to_anchor") is String or not indices.has(move.from_anchor) or not indices.has(move.to_anchor):
			return _invalid_scene(key,"近似演出重锚前态无法核对")
		var from_index: int = indices[move.from_anchor]
		var to_index: int = indices[move.to_anchor]
		if to_index >= from_index or not _old_presentation(ids[move.to_anchor]) or not by_anchor.has(move.from_anchor):
			return _invalid_scene(key,"重锚方向、旧轨或来源无效")
		for index in range(to_index, from_index):
			if not _old_presentation(scene.steps[index]):
				return _invalid_scene(key,"重锚跨越原正文或控制")
		var origin_rows: Array = by_anchor[move.from_anchor]
		var found := -1
		for index in origin_rows.size():
			if origin_rows[index].get("id") == move.id:
				found = index
				break
		if found < 0 or origin_rows[found].get(VERIFIED_CUE) != true or (origin_rows[found].get("command") == "ot.stage_approx" and not ui_verified_ids.has(move.id)):
			return _invalid_scene(key,"重锚动作不存在或未核原位")
		by_anchor.get_or_add(move.to_anchor, []).append(origin_rows[found])
		origin_rows.remove_at(found)
		if origin_rows.is_empty():
			by_anchor.erase(move.from_anchor)
		relocated[move.id] = true

	# A verified stage cue may already have moved onto a legacy background
	# before the next line. Place new H462 in that same interval in SOB order.
	# Existing cues, control steps and their ordering are left untouched.
	for group: Dictionary in supplement.get("before", []):
		var anchor: String = group.anchor
		var to_index: int = indices[anchor]
		for extra: Dictionary in group.actions:
			var origin: String = extra.source_dialogue.base_previous_line
			var from_index: int = 0 if origin.is_empty() else int(indices[origin]) + 1
			for idx in range(from_index, to_index):
				var base: Dictionary = scene.steps[idx]
				if not _old_presentation(base):
					continue
				var before: Array = by_anchor.get(base.id, [])
				var later := before.any(func(cue: Dictionary) -> bool: return _precedes(_source_order(extra), _source_order(cue)))
				if not later:
					continue
				for n in range(idx, to_index):
					if not _old_presentation(scene.steps[n]):
						return _invalid_scene(key,"补显不能跨越控制或其他原文")
				var original: Array = by_anchor[anchor]
				var found := original.find_custom(func(cue: Dictionary) -> bool: return cue.id == extra.id)
				if found < 0:
					return _invalid_scene(key,"补显原锚缺少对应原位")
				before.append(original.pop_at(found))
				if original.is_empty():
					by_anchor.erase(anchor)
				break

	var steps: Array = []
	var leading := {}
	var last_site := Vector2i(-1, -1)
	var previous_line := -1
	var approx_seen := {}
	var upcoming := _upcoming_source_offsets(scene["steps"])
	for index in scene["steps"].size():
		var step: Dictionary = scene["steps"][index]
		var id: String = step["id"]
		if by_anchor.has(id):
			var cues: Array = by_anchor[id]
			cues.sort_custom(_compare_cues)
			leading[id] = cues[0]["id"]
			for cue: Dictionary in cues:
				var site := _source_order(cue)
				if _precedes(site, last_site):
					return _invalid_scene(key, "跨锚点动作原坐标倒序 " + cue["id"])
				if previous_line >= 0 and site.x < previous_line:
					return _invalid_scene(key, "原位动作晚于对应原正文入队 " + cue["id"])
				if upcoming[index] >= 0 and site.x > upcoming[index]:
					return _invalid_scene(key, "原位动作早于对应原正文入队 " + cue["id"])
				if cue.get("command") == "ot.stage_approx":
					for prior_id: String in cue.approx_chain:
						if not approx_seen.has(prior_id):
							return _invalid_scene(key,"近似演出前序回执未定义或倒序 " + prior_id)
					approx_seen[cue.id] = true
				last_site = site
				if cue.get("kind")=="line":previous_line=_step_source_offset(cue)
				steps.append(cue)
		if step.get("kind") == "line" and _step_source_offset(step) >= 0:
			previous_line = _step_source_offset(step)
		if span_suppressed.has(id):
			if str(span_suppressed[id]).begins_with("ot-approx:") and not approx_seen.has(span_suppressed[id]):
				return _invalid_scene(key,"近似旧轨停用缺少已排序原位末回执")
			var span_step := step.duplicate(false)
			span_step[SPAN_SKIP] = span_suppressed[id]
			steps.append(span_step)
		elif suppressed.has(id):
			var skipped := step.duplicate(false)
			skipped[CONDITIONAL_SKIP if suppressed[id] == "optional" else LEGACY_SKIP] = true
			steps.append(skipped)
		elif reference_audio_owners.has(id):
			var audio_step:=step.duplicate(false)
			audio_step[REF_AUDIO_SKIP]=reference_audio_owners[id]
			steps.append(audio_step)
		else:
			if step.get("kind") == "action" and _valid_action(step, scene["source"]):
				var native_site := _source_order(step)
				if _precedes(native_site, last_site):
					return _invalid_scene(key, "补充动作倒置了既有原位演出 " + id)
				last_site = native_site
			steps.append(step)

	var result := scene.duplicate(false)
	result["steps"] = steps
	result["cue_leading"] = leading
	result["cue_revision"] = signature.sha256_text()
	return result


func _valid_source_dialogue(a:Dictionary,scene:Dictionary)->bool:
	var pin:Variant=a.get("source_dialogue")
	if a.get("kind")!="line" or a.get("command")!="ot.source_dialogue" or a.get("speaker")!="" or not a.get("text") is String or a.text.is_empty() or not pin is Dictionary or not _nonnegative_integer(pin.get("source_h462_pc")):return false
	var hp:=int(pin.source_h462_pc)
	if a.get("id")!="ot.source.line:%s:%d"%[scene.scene,hp] or pin.get("line_id")!=a.id or pin.get("source_scene")!=scene.scene or pin.get("entry_step")!=scene.entry or pin.get("source_helper_pc")!=hp+32 or pin.get("normal_return_pc")!=hp+72 or pin.get("text_grade") not in ["original_source_glyphs_no_translation_needed","reviewed_supplement"]:return false
	if a.get("origin",{}).get("site",{}).get("coordinate")!="SOB_CODE" or a.origin.site.get("offset")!=hp-4 or a.get("origin",{}).get("system")!="original_source" or not a.origin.get("source_sha256") is String or a.origin.source_sha256.length()!=64:return false
	if not pin.get("source_text_cp932") is String or not pin.source_text_cp932.ends_with("$") or not pin.get("source_text_sha256") is String or pin.source_text_sha256.length()!=64 or not pin.get("source_record_header_hex") is String or pin.source_record_header_hex.length()!=6 or not _nonnegative_integer(pin.get("source_font_delta")) or int(pin.source_font_delta)>20:return false
	return not a.has("voice") and not a.has("voice_request")

func _valid_dialogue_bridge(v:Variant,pins:Dictionary)->bool:
	if not v is Dictionary or v.get("scope")!="source_dialogue_bridge" or not v.get("bridge") is Dictionary or not v.get("group_id") is String or v.group_id.is_empty() or not v.get("assets") is Array:return false
	var b:Dictionary=v.bridge
	var pin:Dictionary=pins.get(b.get("line_id"),{})
	if pin.is_empty():return false
	for key:String in ["line_id","source_scene","previous_line","base_previous_line","following_anchor","entry_step","source_h462_pc","source_text_sha256"]:
		if not b.has(key) or b[key]!=pin.get(key):return false
	return true

func _valid_entry_audio(v:Variant,scene:Dictionary,first_line:Dictionary)->bool:
	if not v is Dictionary or first_line.is_empty() or v.get("scope")!="normal_source_entry" or v.get("entry_step")!=scene.get("entry") or v.get("first_line")!=first_line.get("id") or not v.get("group_id") is String or v.group_id.is_empty() or not v.get("assets") is Array:return false
	if v.has("replay_prefix_pc") and (scene.get("scene")!="s01_02f2.sob" or v.get("replay_prefix_pc")!=1108 or first_line.get("id")!="line-21"):return false
	return true

func _valid_action(action: Dictionary, source: String) -> bool:
	if action.get("kind") != "action" or not action.get("id") is String or action["id"].is_empty() \
			or not action.get("command") is String or action["command"].is_empty() \
			or not action.get("args") is Dictionary or action.get("wait") not in ["none", "complete"]:
		return false
	if action.get("status", "selected") != "selected" or action.get("priority") == "production_fallback":
		return false
	var gate: Variant = action["args"].get("source_gate")
	if gate != null and (not gate is Dictionary or not _nonnegative_integer(gate.get("flag")) \
			or gate.has("equals") == gate.has("not_equals") or not _nonnegative_integer(gate.get("equals", gate.get("not_equals")))):
		return false
	if action.get("command") == "ot.stage_approx":
		if not action.get("approx_chain") is Array or not action.get("approx_source_predecessor") is String or (action.has("approx_guard_skip") and not action.approx_guard_skip is bool):
			return false
		var prior_ids := {}
		for id: Variant in action.approx_chain:
			if not id is String or id == action.id or prior_ids.has(id) or not id.begins_with("ot-approx:"):
				return false
			prior_ids[id] = true
	var gates: Variant = action["args"].get("source_gates")
	if gates != null:
		if gate != null or not gates is Array or gates.is_empty():
			return false
		var unique := {}
		for item: Variant in gates:
			if not item is Dictionary or not _nonnegative_integer(item.get("flag")):
				return false
			var flag := int(item["flag"])
			if unique.has(flag) or item.has("equals") == item.has("not_equals"):
				return false
			if not _nonnegative_integer(item.get("equals", item.get("not_equals"))):
				return false
			unique[flag] = true
	var origin: Variant = action.get("origin")
	if not origin is Dictionary or not origin.get("site") is Dictionary:
		return false
	var site: Dictionary = origin["site"]
	if source == "OTR":
		if action.get("command")=="otr.stage_span":
			return origin.get("system")=="original_source" and site.get("coordinate")=="TOB_FILE" and _nonnegative_integer(site.get("offset")) and _nonnegative_integer(site.get("end")) and site.end>site.offset and action.id=="otr-span:%s:%d-%d"%[origin.get("locator",""),int(site.offset),int(site.end)] and action.wait=="complete" and action.args.get("program_id")==action.id and action.args.get("source_predecessor") is String and action.args.get("source_following_line") is String
		if action.get("command")=="otr.source_state_write":
			return origin.get("system")=="original_source" and site.get("coordinate")=="TOB_FILE" and _nonnegative_integer(site.get("offset"))and _nonnegative_integer(site.get("end"))and site.end>site.offset and action.id=="otr-state-write:%s:%d"%[origin.get("locator",""),int(site.offset)] and action.wait=="none" and action.args.get("program_id")==action.id and _nonnegative_integer(action.args.get("index"))and action.args.get("value")==1
		if action.get("command")=="otr.source_audio":
			return origin.get("system")=="original_source" and site.get("coordinate")=="TOB_FILE"and _nonnegative_integer(site.get("start"))and _nonnegative_integer(site.get("end"))and site.end>site.start and action.id=="otr-source:%s:%d"%[origin.get("locator",""),int(site.start)]and action.wait=="none"and action.args.size()==1 and action.args.get("program_id")==action.id
	var coordinate := "TOB_FILE" if source == "OTA" else "SOB_CODE"
	if source == "OTA" and origin.get("system") != source:
		return false
	return site.get("coordinate") == coordinate and _nonnegative_integer(site.get("offset")) \
		and _nonnegative_integer(site.get("order", 0))


func _otr_audio_anchor(action:Dictionary,patch:Dictionary,slot:Dictionary,scene:Dictionary,ids:Dictionary,indices:Dictionary)->bool:
	var q:Dictionary=action.get("otr_audio_scope",{});var prev:Variant=q.get("previous_line");var next:Variant=q.get("following_line");var chain:Variant=q.get("chain")
	if q.get("mixed_audio_only")==true:return _otr_mixed_audio_anchor(action,patch,slot,scene,ids,indices)
	if q.get("mixed_visual_suffix")==true:return _otr_closed_mix_audio_anchor(action,patch,slot,scene,ids,indices)
	if q.get("scene_sha256")!=patch.get("scene_sha256")or q.get("source_sha256")!=action.origin.get("source_sha256")or action.origin.get("locator")!=scene.get("scene")or q.get("overlay_anchor")!=slot.anchor or patch.get("suppress")!=[] or not chain is Array or not q.get("terminal")is bool or not ids.has(prev)or not ids.has(next)or not ids.has(slot.anchor)or ids[prev].get("kind")!="line"or ids[next].get("kind")!="line"or indices[slot.anchor]!=indices[prev]+1 or indices[slot.anchor]>indices[next]:return false
	var old:Variant=q.get("legacy_ids");var assets:Variant=q.get("legacy_product_assets")
	if not old is Array or not assets is Array or old.size()!=indices[next]-indices[prev]-1 or old.size()!=assets.size():return false
	for i:int in old.size():
		var a:Dictionary=scene.steps[indices[prev]+1+i]
		if a.id!=old[i]or a.get("command")!="audio.se_play"or not _old_presentation(a)or a.get("media",{}).get("product_asset")!=assets[i]:return false
		if q.terminal:
			var n:=0
			for v:Dictionary in patch.get("span_suppress",[]):
				if v.get("id")==a.id and v.get("span_id")==action.id:n+=1
			if n!=1:return false
	var pos:=0
	for x:Dictionary in slot.actions:
		if x.id==action.id:break
		if x.get("command")!="otr.source_audio"or pos>=chain.size()or x.id!=chain[pos]or x.get("otr_audio_scope",{}).get("scope_id")!=q.get("scope_id")or _source_order(x).x>=_source_order(action).x:return false
		pos+=1
	return pos==chain.size() and bool(q.terminal)==(pos==slot.actions.size()-1)


func _otr_state_anchor(action:Dictionary,patch:Dictionary,slot:Dictionary,scene:Dictionary,ids:Dictionary,indices:Dictionary)->bool:
	var a:Dictionary=action.args;var prev:Variant=a.get("source_predecessor");var following:Variant=a.get("source_following_anchor")
	if action.origin.get("locator")!=scene.get("scene")or a.get("source_scene_sha256")!=patch.get("scene_sha256")or a.get("source_raw_sha256")!=action.origin.get("source_sha256")or a.get("source_overlay_anchor")!=slot.anchor or patch.get("suppress")!=[] or not ids.has(prev)or not ids.has(following)or not ids.has(slot.anchor)or ids[prev].get("kind")!="line"or indices[prev]>=indices[slot.anchor]or indices[slot.anchor]>indices[following]:return false
	if a.get("mode")=="body":
		if indices[slot.anchor]!=indices[prev]+1 or ids[following].get("kind")!="line":return false
		for i in range(indices[prev]+1,indices[following]):
			if not _old_presentation(scene.steps[i]):return false
		return true
	if a.get("mode")=="tail":
		if following!=slot.anchor or ids[following].get("kind")!="jump"or ids[following].get("origin",{}).get("site")!=action.origin.site.end:return false
		for i in range(indices[prev]+1,indices[following]):
			if not _old_presentation(scene.steps[i]):return false
		return true
	return false


func _otr_span_anchor(action:Dictionary,patch:Dictionary,slot:Dictionary,scene:Dictionary,ids:Dictionary,indices:Dictionary)->bool:
	var a:Dictionary=action.args
	if a.get("source_scene_sha256")!=patch.get("scene_sha256")or a.get("source_raw_sha256")!=action.get("origin",{}).get("source_sha256")or action.origin.get("locator")!=scene.get("scene")or a.get("source_overlay_anchor")!=slot.anchor or patch.get("suppress")!=[]:return false
	var prev:Variant=a.get("source_predecessor");var next:Variant=a.get("source_following_line")
	if a.get("source_mixed_audio_prefix")==true:return _otr_closed_mix_stage_anchor(action,patch,slot,scene,ids,indices)
	if not ids.has(prev)or not ids.has(next)or not ids.has(slot.anchor)or indices[slot.anchor]!=indices[prev]+1 or indices[slot.anchor]>indices[next]or ids[prev].get("kind")!="line"or ids[next].get("kind")!="line":return false
	if a.get("source_ui_prefix")==true:
		var retained:Variant=a.get("source_retained_legacy_ids")
		if a.get("legacy_step_ids")!=[] or a.get("legacy_product_assets")!=[] or not retained is Array or retained.size()!=indices[next]-indices[prev]-1:return false
		for i:int in retained.size():
			var old:Dictionary=scene.steps[indices[prev]+1+i]
			if old.id!=retained[i] or not _old_presentation(old):return false
		for q:Dictionary in patch.get("span_suppress",[]):
			if q.get("span_id")==action.id:return false
		return true
	var legacy:Variant=a.get("legacy_step_ids");var assets:Variant=a.get("legacy_product_assets")
	if not legacy is Array or not assets is Array or legacy.size()!=assets.size()or legacy.size()!=indices[next]-indices[prev]-1:return false
	for i:int in legacy.size():
		var old:Dictionary=scene.steps[indices[prev]+1+i]
		if old.id!=legacy[i]or not _old_presentation(old)or old.get("command")not in ["stage.background","stage.sprite_remove"]or old.get("media",{}).get("product_asset","")!=assets[i]:return false
		var found:=0
		for q:Dictionary in patch.get("span_suppress",[]):
			if q.get("id")==old.id and q.get("span_id")==action.id:found+=1
		if found!=1:return false
	return true

func _upcoming_source_offsets(steps: Array) -> PackedInt32Array:
	var result := PackedInt32Array()
	result.resize(steps.size())
	var next := -1
	for index in range(steps.size() - 1, -1, -1):
		var step: Dictionary = steps[index]
		if step.get("kind") in ["line", "jump", "dispatch", "return", "end", "blocked"]:
			var offset := _step_source_offset(step)
			if offset >= 0:
				next = offset
		result[index] = next
	return result


func _step_source_offset(step: Dictionary) -> int:
	var site: Variant = step.get("origin", {}).get("site")
	if site is Dictionary:
		var offset: Variant = site.get("source_address", site.get("offset"))
		return int(offset) if _nonnegative_integer(offset) else -1
	if step.get("origin", {}).get("coordinate") == "SOB_CODE" and _nonnegative_integer(site):
		return int(site)
	return -1


func _old_presentation(step: Dictionary) -> bool:
	return step.get("kind") in ["action", "parallel"] and step.get("priority") == "production_fallback" \
		and step.get("origin", {}).get("system") == "legacy_production"


func _source_order(action: Dictionary) -> Vector2i:
	var site: Dictionary = action["origin"]["site"]
	return Vector2i(int(site.get("offset",site.get("start",-1))), int(site.get("order", 0)))


func _compare_cues(a: Dictionary, b: Dictionary) -> bool:
	return _precedes(_source_order(a), _source_order(b))


func _precedes(a: Vector2i, b: Vector2i) -> bool:
	return a.x < b.x or (a.x == b.x and a.y < b.y)


func _scene_key(value: Dictionary) -> String:
	return "%s:%s" % [value["source"], value["scene"]]


func _nonnegative_integer(value: Variant) -> bool:
	return (value is int or (value is float and value == floorf(value))) and value >= 0 and value <= 2147483647


func _invalid_scene(key: String, reason: String) -> Dictionary:
	_fail(key + " " + reason)
	return {}


func _fail(message: String) -> bool:
	last_error = message
	return false

func _otr_mixed_audio_anchor(action:Dictionary,patch:Dictionary,slot:Dictionary,scene:Dictionary,ids:Dictionary,indices:Dictionary)->bool:
	# Exact whole lexical gap pin, but retire only exact audio aliases.
	# Every other raw visual row/old alias remains unchanged.
	var q:Dictionary=action.otr_audio_scope
	var prev:Variant=q.get("previous_line");var following:Variant=q.get("following_line");var chain:Variant=q.get("chain")
	if q.get("scene_sha256")!=patch.get("scene_sha256")or q.get("source_sha256")!=action.origin.get("source_sha256")or action.origin.get("locator")!=scene.get("scene")or q.get("overlay_anchor")!=slot.anchor or patch.get("suppress")!=[]or not chain is Array or not q.get("terminal")is bool or not ids.has(prev)or not ids.has(following)or not ids.has(slot.anchor)or ids[prev].get("kind")!="line"or ids[following].get("kind")!="line"or indices[slot.anchor]<=indices[prev]or indices[slot.anchor]>indices[following]:return false
	var gap:Variant=q.get("ordered_legacy_gap");var old:Variant=q.get("legacy_ids");var assets:Variant=q.get("legacy_product_assets")
	if not gap is Array or not old is Array or not assets is Array or gap.size()!=indices[following]-indices[prev]-1 or old.size()!=assets.size():return false
	var first:=int(q.get("audio_first_order",-1));var last_order:=int(q.get("audio_last_order",-1));var current:=int(q.get("source_order",-1))
	if first<0 or last_order<first or current<first or current>last_order:return false
	var previous_order:=-1;var expected_anchor:Variant=following;var audio_ids:Array=[];var audio_assets:Array=[]
	for i:int in gap.size():
		var pin:Dictionary=gap[i];var baseline:Dictionary=scene.steps[indices[prev]+1+i];var raw_order:=int(pin.get("order",-1))
		if raw_order<=previous_order or pin.get("id")!=baseline.id or pin.get("command")!=baseline.get("command")or pin.get("asset")!=baseline.get("media",{}).get("product_asset","")or not _old_presentation(baseline):return false
		previous_order=raw_order
		if raw_order>=first and expected_anchor==following:expected_anchor=baseline.id
		if pin.get("domain")=="audio":
			if raw_order<first or raw_order>last_order or baseline.get("command")!="audio.se_play":return false
			audio_ids.append(baseline.id);audio_assets.append(pin.asset)
		elif pin.get("domain")!="visual"or raw_order>=first and raw_order<=last_order:return false
	if expected_anchor!=slot.anchor or audio_ids!=old or audio_assets!=assets:return false
	if q.terminal:
		for id:String in old:
			var n:=0
			for v:Dictionary in patch.get("span_suppress",[]):
				if v.get("id")==id and v.get("span_id")==action.id:n+=1
			if n!=1:return false
		for v:Dictionary in patch.get("span_suppress",[]):
			if v.get("span_id")==action.id and v.get("id")not in old:return false
	var pos:=0
	for x:Dictionary in slot.actions:
		if x.id==action.id:break
		if x.get("command")!="otr.source_audio"or pos>=chain.size()or x.id!=chain[pos]or x.get("otr_audio_scope",{}).get("scope_id")!=q.get("scope_id")or _source_order(x).x>=_source_order(action).x or int(x.get("otr_audio_scope",{}).get("source_order",-1))!=first+pos:return false
		pos+=1
	return pos==chain.size() and current==first+pos and bool(q.terminal)==(current==last_order)and bool(q.terminal)==(pos==slot.actions.size()-1)

func _otr_closed_mix_stage_anchor(action:Dictionary,patch:Dictionary,slot:Dictionary,scene:Dictionary,ids:Dictionary,indices:Dictionary)->bool:
	var a:Dictionary=action.args;var prev:Variant=a.get("source_predecessor");var next:Variant=a.get("source_following_line")
	var prior:Variant=a.get("source_preserved_audio_old_ids");var visual:Variant=a.get("legacy_step_ids");var assets:Variant=a.get("legacy_product_assets");var source_audio:Variant=a.get("source_audio_prefix_ids")
	if not prior is Array or not visual is Array or not assets is Array or assets.size()!=visual.size()or not source_audio is Array or source_audio.is_empty()or not ids.has(prev)or not ids.has(next)or not ids.has(slot.anchor)or ids[prev].get("kind")!="line"or ids[next].get("kind")!="line"or indices[slot.anchor]!=indices[prev]+1+prior.size()or indices[next]-indices[prev]-1!=prior.size()+visual.size():return false
	for i:int in prior.size():
		var old:Dictionary=scene.steps[indices[prev]+1+i]
		if old.id!=prior[i]or old.get("command")!="audio.se_play"or not _old_presentation(old):return false
	for i:int in visual.size():
		var old:Dictionary=scene.steps[indices[prev]+1+prior.size()+i]
		if old.id!=visual[i]or old.get("command")not in ["stage.background","stage.sprite_remove"]or not _old_presentation(old)or old.get("media",{}).get("product_asset","")!=assets[i]:return false
		var n:=0
		for row:Dictionary in patch.get("span_suppress",[]):
			if row.get("id")==old.id and row.get("span_id")==action.id:n+=1
		if n!=1:return false
	for row:Dictionary in patch.get("span_suppress",[]):
		if row.get("span_id")==action.id and row.get("id")not in visual:return false
	return true

func _otr_closed_mix_audio_anchor(action:Dictionary,patch:Dictionary,slot:Dictionary,scene:Dictionary,ids:Dictionary,indices:Dictionary)->bool:
	var q:Dictionary=action.otr_audio_scope;var prev:Variant=q.get("previous_line");var next:Variant=q.get("following_line");var chain:Variant=q.get("chain")
	if q.get("scene_sha256")!=patch.get("scene_sha256")or q.get("source_sha256")!=action.origin.get("source_sha256")or action.origin.get("locator")!=scene.get("scene")or q.get("overlay_anchor")!=slot.anchor or patch.get("suppress")!=[]or not chain is Array or not q.get("terminal")is bool or not ids.has(prev)or not ids.has(next)or not ids.has(slot.anchor)or ids[prev].get("kind")!="line"or ids[next].get("kind")!="line"or indices[slot.anchor]!=indices[prev]+1:return false
	var old:Variant=q.get("legacy_ids");var assets:Variant=q.get("legacy_product_assets");var visual:Variant=q.get("source_preserved_legacy_visual_ids");var source_audio:Variant=q.get("source_audio_prefix_ids")
	if not old is Array or not assets is Array or not visual is Array or not source_audio is Array or source_audio.is_empty()or old.size()!=assets.size()or old.size()+visual.size()!=indices[next]-indices[prev]-1 or not q.get("paired_stage_span_id")is String or not q.paired_stage_span_id.begins_with("otr-span:"+str(scene.scene)+":"):return false
	for i:int in old.size():
		var row:Dictionary=scene.steps[indices[prev]+1+i]
		if row.id!=old[i]or row.get("command")!="audio.se_play"or not _old_presentation(row)or row.get("media",{}).get("product_asset")!=assets[i]:return false
		if q.terminal:
			var n:=0
			for v:Dictionary in patch.get("span_suppress",[]):
				if v.get("id")==row.id and v.get("span_id")==action.id:n+=1
			if n!=1:return false
	for i:int in visual.size():
		var row:Dictionary=scene.steps[indices[prev]+1+old.size()+i]
		if row.id!=visual[i]or row.get("command")not in ["stage.background","stage.sprite_remove"]or not _old_presentation(row):return false
	if q.terminal:
		for v:Dictionary in patch.get("span_suppress",[]):
			if v.get("span_id")==action.id and v.get("id")not in old:return false
	var pos:=0
	for x:Dictionary in slot.actions:
		if x.id==action.id:break
		if x.get("command")!="otr.source_audio"or pos>=chain.size()or x.id!=chain[pos]or x.get("otr_audio_scope",{}).get("scope_id")!=q.get("scope_id")or _source_order(x).x>=_source_order(action).x:return false
		pos+=1
	return pos==chain.size() and pos<source_audio.size()and source_audio[pos]==action.id and bool(q.terminal)==(pos==slot.actions.size()-1)and bool(q.terminal)==(pos==source_audio.size()-1)

# The chapter card can start directly on BG05A without a live 14i tail.
# Keep that actual page. No alternate visit, H251 owner or spare is asserted.
# From +1268 the source copies the visible page or prepares a fresh background,
# then loads / clears the only actor in slot 0. Rejoin the default plan at +10688.
func _bridge_interval(scene: Dictionary, include_shots: bool) -> Dictionary:
	if inherited_plan.plan_sha != "da1f4a012b8cdc8b29b517531faac0c3ebe78d10778df43c868f40a023815c01" \
			or inherited_plan.program_sha != "60876a2c9d9a08f790eff8272cd671180372e25ac7bc164204ed8317d33c49d6":
		return {}
	var pin: Dictionary = inherited_plan.scene_pin(scene.scene)
	if pin.get("entry_step") != scene.entry or pin.get("scene_sha256") != "8bfeb1d9bbcfcf1c591d62727510cc8863931ed6ca9b0011a27c3613c09b6c6b":
		return {}
	var alt: Dictionary = pin.alternate_overlay
	var anchors := {}
	var indices := range(2,29)
	if include_shots:
		indices.append_array(range(36,40))
	for index in indices:
		anchors["g08:ot_s01_14j1:stage[%d]" % index] = true
	var before: Array = []
	var skip: Array = []
	var shift: Array = []
	var count := 0
	for slot: Dictionary in alt.before:
		if not anchors.has(slot.anchor):
			continue
		var bound: Dictionary = slot.duplicate(true)
		for cue: Dictionary in bound.actions:
			if cue.command != "ot.stage_approx" or cue.get("whole_upgrade_source",false):
				return {}
			cue["ot_bridge_interval"] = inherited_plan.program_sha
			count += 1
		before.append(bound)
	for row: Dictionary in alt.approx_suppress:
		if anchors.has(row.id):
			skip.append(row)
	for row: Dictionary in alt.approx_reanchor:
		if anchors.has(row.to_anchor):
			shift.append(row)
	if before.size() != indices.size() or skip.size() != indices.size() \
			or count != (45 if include_shots else 37) or shift.size() != (5 if include_shots else 3):
		return {}
	return {"leaf":"presentation-ot-approx-cues-v1.json",
		"sha256":(inherited_plan.plan_sha + ("/ot-14j1-1268-10340+21940-27124/v2" if include_shots else "/ot-14j1-1268-10340/v1")).sha256_text(),
		"data":{"source":scene.source,"scene":scene.scene,"scene_sha256":pin.scene_sha256,
			"suppress":[],"before":before,"approx_suppress":skip,"approx_reanchor":shift}}
