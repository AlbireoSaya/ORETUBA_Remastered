extends RefCounted

const ReceiptFields := preload("res://formal/receipt_fields.gd")
const FILE := "ot-chapter01-contract-r02.json"
const DIGEST := "ad5cc4ea3c9dd85a889899ab9e90d665189d8497bc4fe5b24e3c2a63f06b3455"
const SCENE := "s01_01a.sob"
const SOURCE_SHA := "a23e271354cbb7cadf568099ba2b479e88edcf327884ffe6bafb4aa3382ef21f"
const TAIL_STEP := "OT:s01_01a.sob@SOB_CODE:6144:jump:OT:s01_02a.sob"
const READ_PROFILE := "ot_chapter01_read_lines"
const SETTING_DEFAULTS := {"h9_0_0": 0, "h9_0_6": 1, "h9_0_13": 1, "h9_1_7": 1000,
	"h9_3_4": 1, "h9_4_0": 1, "h9_4_1": 0, "voice_group12_enabled": 1, "voice_group12_volume": 256}

var active := false
var last_error := ""
var settings := SETTING_DEFAULTS.duplicate()
var _contract: Dictionary
var _lines: Dictionary
var _line_steps: Dictionary
var _next_line_pc: Dictionary
var _cue_actions: Dictionary


func configure(root: String, source_tree: String, scene: Dictionary) -> bool:
	var path := root.path_join(FILE)
	if not FileAccess.file_exists(path):
		return true
	if FileAccess.get_sha256(path) != DIGEST:
		return _invalid("首章 r02 原位合同的校验值不符。")
	var document: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not document is Dictionary or document.get("schema") != "ot-chapter01-compile/1" \
			or document.get("source_tree") != source_tree or document.get("source") != "OT" or document.get("scene") != SCENE:
		return _invalid("首章 r02 原位合同无法绑定当前场树。")
	_contract = document
	for flags: Dictionary in scene.get("steps", []):
		if flags.get("kind") == "line":
			_line_steps[flags["id"]] = flags
		elif flags.get("kind") == "action" and flags.get("origin", {}).get("site") is Dictionary:
			var source_pc := int(flags["origin"]["site"].get("offset", -1))
			if source_pc in [868, 5796, 5900]:
				_cue_actions[source_pc] = flags
		elif flags.get("id") == TAIL_STEP and flags.get("target") != _contract["ordinary_existing_target"]:
			return _invalid("首章 r02 的 H1 后继与冻结场不符。")
	if _cue_actions.size() != 3 or _line_steps.size() != 52 or _contract["lines"].size() != 52:
		return _invalid("首章 r02 缺少固定正文或配乐入口。")
	var last := 0
	for address: String in _contract["lines"]:
		var pc := int(address)
		var line: Dictionary = _contract["lines"][address]
		var source: Dictionary = _line_steps.get(line["id"], {})
		if pc <= last or source.is_empty() or source["line_ref"] != line["line_ref"] \
				or source["origin"]["site"]["source_address"] != line["text_operand_pc"] \
				or source.get("voice") != line["build16_voice_alias"]:
			return _invalid("首章正文锚未通过原操作数与文字窗口核对。")
		_lines[pc] = line
		_line_steps[line["id"]] = pc
		if last != 0:
			_next_line_pc[last] = pc
		last = pc
	_next_line_pc[last] = 5700
	active = true
	return true


func owns(reference: Dictionary) -> bool:
	return active and reference.get("source") == "OT" and reference.get("scene") == SCENE


func update_settings(values: Dictionary) -> void:
	for key: String in SETTING_DEFAULTS:
		var value: Variant = values.get(key)
		if key == "voice_group12_enabled" and value is bool:
			value = int(value)
		if value is int and value >= 0 and value <= 0xffffffff:
			settings[key] = value


func next(state: Dictionary, epoch: String, visit: String) -> Dictionary:
	var ot: Dictionary = state["ot"]
	var flags: Dictionary = ot["flags"]
	var frame: Dictionary = ot.get("chapter01", {})
	if frame.get("epoch") != epoch or frame.get("visit_id") != visit:
		frame = _frame(epoch, visit, 8)
		frame["parent_frame_id"] = ot.get("parent", {}).get("stack_frame_id", "")
		ot["chapter01"] = frame
	for turn in 24:
		var pc: int = frame["pc"]
		var seek_mode := int(flags["905"]) != 0
		if _lines.has(pc):
			_trace(frame, pc)
			_latch_read_state(state, frame, pc)
			return {"kind": "line", "step": _lines[pc]["id"], "chapter_pc": pc}
		match pc:
			8:
				_trace_many(frame, [8, 32, 56, 68, 80, 92, 104, 156, 196, 224, 236, 296])
				flags["862"] = 1
				flags["863"] = 0
				flags["867"] = 0
				flags["861"] = {"space": "module_buffer", "scene": SCENE, "value": 11590}
				var gate := (int(not seek_mode) & int(settings["h9_0_13"]) & int(flags["369"])) \
					| (int(flags["905"]) & int(int(flags["786"]) != 0))
				if gate == 0:
					_trace(frame, 492)
					flags["786"] = 0
					frame["pc"] = 504
				else:
					_trace_many(frame, [308, 336, 368, 392])
					flags["912:1"] = int(flags["370"])
					frame["child"] = {"source": "OT", "scene": "ScSkip", "epoch": epoch, "visit_id": visit,
						"request_pc": 368, "yield_pc": 392, "resume_pc": 396, "parent_frame_id": frame["parent_frame_id"]}
					frame["pc"] = 392
			392:
				if seek_mode:
					var remaining := int(flags.get("906", 0))
					if int(flags["905"]) != 1 or remaining < 2:
						return _blocked("ScSkip 寻档已到没有原回执的目标句或极限状态。")
					flags["906"] = remaining - 1
					flags["912"] = 1
					_child_return(frame, 9908, "seek_replay")
					continue
				frame["child"]["initial_g806"] = int(flags["806"])
				flags["806"] = (int(flags["806"]) + 1) & 0xffffffff
				return _action(368, "ot.chapter01_scskip", {"pc": 368, "child": frame["child"].duplicate(true),
					"input_owner": "ScSkip", "h699_pc": 18880}, "complete")
			396:
				if not _has_parent(ot, frame) or frame.get("returned_child", {}).get("parent_frame_id") != frame["parent_frame_id"]:
					return _blocked("ScSkip 没有回到同一原父帧。")
				_trace_many(frame, [396, 408])
				if int(flags["910"]) != 0:
					_trace(frame, 420)
					frame["pc"] = 420
					frame["result"] = "returned_to_outer_parent"
					return _blocked("首章已在原 +420 RET 退出，外层寻档恢复目标尚未绑定。")
				_trace_many(frame, [424, 436, 452, 464])
				if int(flags["912"]) != 0:
					_trace(frame, 476)
					frame["pc"] = 6008
				else:
					_trace(frame, 484)
					frame["pc"] = 504
			504:
				_trace(frame, 504)
				if int(flags["864"]) == 0:
					frame["pc"] = 628
				elif seek_mode:
					_trace_many(frame, [516, 536, 576, 600])
					flags["864"] = 0
					frame["pc"] = 628
				else:
					frame["pc"] = 536
			536:
				return _visual(pc, "shot", {"duration_ms": 800, "clear": true, "color": 0})
			576:
				return _visual(pc, "wait", {}, "complete")
			628:
				if seek_mode:
					_trace_many(frame, [628, 724, 772, 796])
					frame["pc"] = 912
				else:
					return _visual(pc, "prepare", {"asset_key": "OT:PIC.LPK/ef05a.elg", "group": 1})
			724:
				return _visual(pc, "fog_attach", {"enabled": int(settings["h9_0_6"]) == 1})
			772:
				var modifier := KEY_SHIFT if int(settings["h9_4_0"]) == 0 else KEY_CTRL
				var immediate := int(flags.get("914", 0)) != 0 or int(flags.get("915", 0)) != 0 \
					or Input.is_physical_key_pressed(modifier)
				return _visual(pc, "present", {"duration_ms": 0 if immediate else 2000, "immediate": immediate})
			868:
				_trace_many(frame, [796, 820, 832])
				flags["783"] = 53
				return _audio(pc, flags)
			5700:
				if seek_mode:
					_trace_many(frame, [5700, 5724, 5828, 5868, 5900, 5940, 5972])
					frame["audio_wait_return"] = {"call_pc": 5900, "raw_return_pc": 5908,
						"post_cleanup_pc": 5916, "helper_return_pc": 129772}
					frame["pc"] = 5996
				else:
					return _action(pc, "ot.chapter01_dialogue_fade", {"pc": pc, "duration_ms": 350,
						"immediate": int(settings["h9_0_0"]) == 1}, "complete")
			5796:
				_trace_many(frame, [5724, 5760])
				flags["783"] = 0
				return _audio(pc, flags)
			5828:
				return _visual(pc, "shot", {"duration_ms": 1200, "clear": true, "color": 0xffffff})
			5868:
				return _visual(pc, "wait", {}, "complete")
			5900:
				return _audio(pc, flags)
			5940:
				var old := _signed(int(flags.get("781", 0)))
				var live: bool = frame["slots"].has("1")
				flags["781"] = 0
				return _visual(pc, "fog_release", {"operation": ("lower" if old >= 3 else "clear") if live else "none"})
			5972:
				return _visual(pc, "fog_release", {"operation": "clear" if frame["slots"].has("1") else "none"})
			5996:
				_trace(frame, 5996)
				flags["369"] = 1
				frame["pc"] = 6008
			6008:
				var target: Dictionary = _contract["ordinary_existing_target"]
				_trace_many(frame, [6008, 6020, 6048])
				flags["805"] = target["scene"].get_basename().to_upper()
				_trace_many(frame, [6072, 6084, 6100, 6124, 6144])
				flags["912"] = 0
				frame["replacement"] = {"name": flags["805"], "request_pc": 6144, "commit_pc": 6168,
					"epoch": epoch, "visit_id": visit, "parent_frame_id": frame.get("parent_frame_id"),
					"target": target.duplicate(true)}
				frame["pc"] = 6168
			6168:
				var request: Dictionary = frame.get("replacement", {})
				if request.get("epoch") != epoch or request.get("visit_id") != visit \
						or request.get("name") != flags["805"] or request.get("target") != _contract["ordinary_existing_target"] \
						or request.get("parent_frame_id") != frame.get("parent_frame_id") \
						or (not frame.get("legacy_restore", false) and not _has_parent(ot, frame)):
					return _blocked("首章 RET 缺同一访次的原 H1 具名请求。")
				_trace(frame, 6168)
				frame["pc"] = 6172
				frame["result"] = "replacement_returned"
				return {"kind": "jump", "target": request["target"].duplicate(true)}
			_:
				return _blocked("首章原位调度遇到无回执的游标 +%d。" % pc)
	return _blocked("首章原位调度超出单次父控制边界。")


func complete(state: Dictionary, action: Dictionary, receipt: Dictionary) -> String:
	var frame: Dictionary = state["ot"]["chapter01"]
	var flags: Dictionary = state["ot"]["flags"]
	var pc: int = action["args"]["chapter_pc"]
	if pc == 368:
		var child: Dictionary = frame.get("child", {})
		var selected: Variant = receipt.get("ui_action")
		if frame["pc"] != 392 or child.is_empty() or action["args"]["child"] != child \
				or not _has_parent(state["ot"], frame) or not ReceiptFields.matches(receipt.get("status"), "complete") \
				or not ReceiptFields.matches(receipt.get("input_origin"), "control") or not selected is int or selected not in [0, 1]:
			return "没有当前 ScSkip 子帧的已核对 H699 动作。"
		if selected == 0:
			var next_seen := int(flags["370"]) != 0
			flags["786"] = int(next_seen)
			flags["912"] = 1
			flags["864"] = 1
			flags["909"] = 1
			if not next_seen:
				flags["806"] = child["initial_g806"]
		else:
			flags["806"] = child["initial_g806"]
			flags["786"] = 0
			flags["912"] = 0
		_child_return(frame, 21388, "controlled_prompt")
		return ""
	if pc != frame["pc"]:
		return "首章的演出回执晚于原位游标。"
	if receipt.get("status", "") in ["visual_unavailable", "audio_unavailable", "muted"]:
		return "首章原位请求缺少实际演出回执 +%d。" % pc
	var finishes := {576: ["complete"], 5700: ["complete"], 5868: ["complete"],
		5900: ["transition_complete", "immediate_stop"]}
	if finishes.has(pc) and receipt.get("status") not in finishes[pc]:
		return "首章原等待尚未结清 +%d。" % pc
	_trace(frame, pc)
	match pc:
		536:
			frame["pc"] = 576
		576:
			_trace(frame, 600)
			flags["864"] = 0
			frame["pc"] = 628
		628:
			frame["pc"] = 724
		724:
			frame["slots"].erase("1")
			if action["args"]["enabled"]:
				frame["slots"].erase("0")
				frame["slots"]["1"] = {"epoch": frame["epoch"], "visit_id": frame["visit_id"], "factory_pc": 724}
				flags["781"] = 4
			frame["pc"] = 772
		772:
			_swap_slots(frame["slots"])
			frame["pc"] = 868
		868:
			frame["pc"] = 912
		5700:
			frame["pc"] = 5796
		5796:
			frame["pc"] = 5828
		5828:
			_swap_slots(frame["slots"])
			frame["pc"] = 5868
		5868:
			frame["pc"] = 5900
		5900:
			frame["audio_wait_return"] = {"call_pc": 5900, "raw_return_pc": 5908, "post_cleanup_pc": 5916}
			frame["pc"] = 5940
		5940, 5972:
			if action["args"]["operation"] == "clear":
				frame["slots"].erase("1")
			frame["pc"] = 5972 if pc == 5940 else 5996
		_:
			return "首章未找到此原位的呈现接续。"
	return ""


func line_fields(step: String, state: Dictionary) -> Dictionary:
	var pc: int = _line_steps.get(step, 0)
	if pc == 0:
		return {}
	var row: Dictionary = _lines[pc]
	var flags: Dictionary = state["ot"]["flags"]
	var frame: Dictionary = state["ot"]["chapter01"]
	var was_read: bool = frame["line_runtime"]["cached_read"]
	var use_id: Variant = row["voice_use_id"]
	var voice: Dictionary = _contract["assets"].get(str(int(use_id)), {}) if use_id != null else {}
	var seek_mode := int(flags["905"]) != 0
	return {"ot_chapter_line": {"submit_pc": pc, "operand_pc": int(row["text_operand_pc"]),
		"wait_pc": int(row["wait_pc"]), "was_read": was_read,
		"skip_allowed": (int(settings["h9_4_1"]) == 0 or was_read) and not seek_mode,
		"skip_requires_read": int(settings["h9_4_1"]) != 0, "skip_modifier": "ctrl" if int(settings["h9_4_0"]) != 0 else "shift",
		"auto_allowed": not seek_mode, "auto_wait_ms": int(settings["h9_1_7"]),
		"auto_active": int(flags.get("844", 0)) == 1,
		"voice_use_id": use_id, "legacy_restore": frame.get("legacy_restore", false)},
		"chapter_audio": {"pc": pc, "voice_use_id": use_id,
		"voice_asset_key": voice.get("asset_key", ""), "voice_enabled": int(settings["h9_3_4"]) == 1,
		"voice_group_enabled": int(settings["voice_group12_enabled"]) == 1,
		"voice_volume": clampi(int(settings["voice_group12_volume"]), 0, 256), "skip_voice": seek_mode},
		"voice_allowed": not seek_mode}


func advance_line(state: Dictionary, event: Dictionary, receipt: Dictionary) -> bool:
	var frame := _active_frame(state)
	if not _valid_line_receipt(frame, event, receipt):
		return false
	var metadata: Dictionary = event.ot_chapter_line
	match receipt.get("kind"):
		"confirm":
			_record_reveal(state, event, frame)
		"skip":
			if not is_same(metadata.get("skip_allowed"), true):
				return false
		"auto":
			if not is_same(metadata.get("auto_allowed"), true) or not ReceiptFields.matches(state["ot"]["flags"].get("844"), 1) \
					or not is_same(receipt.get("timing_ready"), true) or not is_same(receipt.get("voice_idle"), true):
				return false
			_record_reveal(state, event, frame)
		_:
			return false
	_trace(frame, metadata["wait_pc"])
	frame["pc"] = _next_line_pc[int(frame["pc"])]
	frame.erase("line_runtime")
	return true


func note_reveal(state: Dictionary, event: Dictionary, receipt: Dictionary) -> bool:
	var frame := _active_frame(state)
	if not ReceiptFields.matches(receipt.get("kind"), "revealed") or not _valid_line_receipt(frame, event, receipt):
		return false
	_record_reveal(state, event, frame)
	return true


func _active_frame(state: Dictionary) -> Dictionary:
	var ot: Variant = state.get("ot")
	if not ot is Dictionary or not ot.get("chapter01") is Dictionary or not ot.get("flags") is Dictionary \
			or not state.get("profile") is Dictionary:
		return {}
	return ot.chapter01


func _valid_line_receipt(frame: Dictionary, event: Dictionary, receipt: Dictionary) -> bool:
	var metadata: Variant = event.get("ot_chapter_line")
	if not is_same(receipt.get("native_ready"), true) or not is_same(receipt.get("glyph_ready"), true):
		return false
	for key: String in ["epoch", "visit_id", "step"]:
		var expected: Variant = event.get(key)
		if not (expected is String or expected is StringName) or expected.is_empty() \
				or not ReceiptFields.matches(receipt.get(key), expected):
			return false
	return _bound_line(frame, metadata, event.step, event.epoch, event.visit_id) \
		and ReceiptFields.matches(receipt.get("chapter_wait_pc"), metadata.wait_pc)


func _record_reveal(state: Dictionary, event: Dictionary, frame: Dictionary) -> void:
	frame["line_runtime"]["terminal_revealed"] = true
	if not state.profile.get(READ_PROFILE) is Dictionary:
		state.profile[READ_PROFILE] = {}
	var read: Dictionary = state.profile[READ_PROFILE]
	read[event["step"]] = true


func _latch_read_state(state: Dictionary, frame: Dictionary, pc: int) -> void:
	var step: String = _lines[pc]["id"]
	var bank: Variant = state.get("profile", {}).get(READ_PROFILE)
	var read: bool = bank is Dictionary and is_same(bank.get(step), true)
	frame["line_runtime"] = {"cached_read": read, "terminal_revealed": false}


func restore_line(state: Dictionary, reference: Dictionary, event: Dictionary, epoch: String, visit: String) -> void:
	var frame: Dictionary = state["ot"].get("chapter01", {})
	if frame.is_empty():
		frame = _frame(epoch, visit, _line_steps[reference["step"]])
		frame["legacy_restore"] = true
		_latch_read_state(state, frame, frame["pc"])
		state["ot"]["chapter01"] = frame
	event.merge(line_fields(reference["step"], state), true)


func valid_line_snapshot(state: Dictionary, reference: Dictionary, event: Dictionary, epoch: String, visit: String) -> bool:
	if not state.get("ot") is Dictionary:
		return false
	var step: Variant = reference.get("step")
	var frame: Variant = state.ot.get("chapter01")
	if frame == null:
		return _line_steps.get(step) is int and not event.has("ot_chapter_line")
	return _bound_line(frame, event.get("ot_chapter_line"), step, epoch, visit)


func _bound_line(frame: Variant, stored: Variant, step: Variant, epoch: String, visit: String) -> bool:
	var pc: Variant = _line_steps.get(step)
	if not pc is int or not _lines.has(pc) or not _next_line_pc.has(pc):
		return false
	if not frame is Dictionary or not ReceiptFields.matches(frame.get("contract"), DIGEST) \
			or not ReceiptFields.matches(frame.get("pc"), pc) or not ReceiptFields.matches(frame.get("epoch"), epoch) \
			or not ReceiptFields.matches(frame.get("visit_id"), visit) \
			or not frame.get("slots") is Dictionary or not frame.get("trace") is Array or frame.has("child") \
			or not frame.get("line_runtime") is Dictionary or not frame.line_runtime.get("cached_read") is bool \
			or not frame.line_runtime.get("terminal_revealed") is bool:
		return false
	return stored is Dictionary and ReceiptFields.matches(stored.get("submit_pc"), pc) \
		and ReceiptFields.matches(stored.get("wait_pc"), _lines[pc]["wait_pc"]) \
		and ReceiptFields.matches(stored.get("operand_pc"), _lines[pc]["text_operand_pc"])


func _frame(epoch: String, visit: String, pc: int) -> Dictionary:
	return {"contract": DIGEST, "epoch": epoch, "visit_id": visit, "pc": pc, "trace": [], "slots": {}}


func _has_parent(ot: Dictionary, frame: Dictionary) -> bool:
	var parent: Dictionary = ot.get("parent", {})
	return not parent.get("stack_frame_id", "").is_empty() and parent.get("stack_frame_id") == frame.get("parent_frame_id") \
		and parent.get("epoch") == frame.get("epoch")


func commit_replacement(state: Dictionary) -> void:
	state["ot"]["chapter01"]["result"] = "replacement_committed"


func _signed(word: int) -> int:
	return word - 0x100000000 if word >= 0x80000000 else word


func _child_return(frame: Dictionary, child_pc: int, reason: String) -> void:
	var child: Dictionary = frame["child"]
	child["child_return_pc"] = child_pc
	child["return_kind"] = reason
	frame["returned_child"] = child
	frame.erase("child")
	frame["pc"] = child["resume_pc"]


func _swap_slots(slots: Dictionary) -> void:
	var zero: Variant = slots.get("0")
	var one: Variant = slots.get("1")
	slots.clear()
	if zero != null:
		slots["1"] = zero
	if one != null:
		slots["0"] = one


func _visual(pc: int, name: String, args: Dictionary, wait := "none") -> Dictionary:
	args["op"] = name
	return _action(pc, "ot.chapter01_visual", args, wait)


func _audio(pc: int, flags: Dictionary) -> Dictionary:
	var action: Dictionary = _cue_actions[pc].duplicate(true)
	var args: Dictionary = action["args"]
	var immediate := pc == 5900 and int(settings["h9_0_0"]) == 1
	args["chapter_pc"] = pc
	args["chapter_audio"] = {"g905": int(flags["905"]), "remembered_track": int(flags["783"]), "immediate_wait": immediate}
	if pc == 5900:
		args["immediate_stop"] = immediate
	return {"kind": "action", "action": action}


func _action(pc: int, command: String, args: Dictionary, wait: String) -> Dictionary:
	args["chapter_pc"] = pc
	var id := "chapter01.visual:%s:%d" % [SCENE, pc] if command == "ot.chapter01_visual" else "OT:%s@SOB_CODE:%d" % [SCENE, pc]
	return {"kind": "action", "action": {"id": id, "command": command, "args": args, "wait": wait,
		"origin": {"system": "OT", "locator": SCENE, "source_sha256": SOURCE_SHA,
			"site": {"coordinate": "SOB_CODE", "offset": pc}}}}


func _trace(frame: Dictionary, pc: int) -> void:
	frame["trace"].append(pc)


func _trace_many(frame: Dictionary, sites: Array) -> void:
	frame["trace"].append_array(sites)


func _blocked(reason: String) -> Dictionary:
	return {"kind": "blocked", "reason": reason}


func _invalid(reason: String) -> bool:
	last_error = reason
	return false
