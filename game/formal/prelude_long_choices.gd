extends RefCounted
const Manuscript := preload("res://formal/manuscript.gd")
## Source-owned Prelude H484 and +26768 selection contracts.

const Routes := preload("res://formal/prelude_chapter_routes.gd")
const CONTRACT := "prelude-long-choices-r01.json"
const CONTRACT_SHA := "5b807a36505e220415272f936b92c409592830983bf27a8bba7e3fe9f0c7cacb"
var _menus := {}
var _library_valid := false
var _menu := {}
var _ticket := {}
var _pending := {}
var _commit := {}
var _path_index := 0
var _call_index := 0
var _gate_seen := false


func configure(root: String, routes) -> bool:
	clear()
	_menus.clear()
	_library_valid = false
	var path := root.path_join(CONTRACT)
	if FileAccess.get_sha256(path) != CONTRACT_SHA:
		return false
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not data is Dictionary or data.get("schema") != "wingless-prelude-long-choice/1":
		return false
	var library: PackedByteArray = routes.source_bytes(data.helper_source, data.helper_source_sha)
	for span: Array in data.helper_spans:
		if Routes.code_sha(library, int(span[0]), int(span[1])) != span[2]:
			return false
	_library_valid = true
	_menus = data.menus
	return true


func clear() -> void:
	_menu = {}
	_ticket = {}
	_pending = {}
	_commit = {}
	_path_index = 0
	_call_index = 0
	_gate_seen = false


func original_history_defaults(flags: Dictionary) -> Dictionary:
	var writes := {}
	if not flags.has("91") and (not flags.has("92") or flags["92"] == 0):
		var slots: Array[int] = []
		slots.resize(16)
		slots.fill(0)
		writes["91"] = slots
	for field: String in ["85","86","92","98","123","125","179","184"]:
		if not flags.has(field):
			writes[field] = 0
	return writes


func before_menu(step: Dictionary, context: Dictionary, frame: Dictionary, routes,
		next: Dictionary, next_origin: Dictionary) -> Dictionary:
	var menu: Dictionary = _menus.get(context.get("scene"), {})
	if menu.is_empty() or not _reached(context) or not Routes.owns_chapter(frame, context) \
			or frame.get("chapter_row") != menu.chapter:
		return {}
	var point := int(menu.source_menu.pc)
	var pc := int(context.get("pc", -1))
	if (pc != point - 20 or context.get("source_sha256") != menu.source_sha
			or next.get("id") != menu.offer_id or next_origin.get("pc") != point
			or next_origin.get("raw_sha256") != menu.source_menu.sha
			or step.get("kind") not in ["dispatch", "action"]):
		return {}
	var original: PackedByteArray = routes.source_bytes(context.scene, context.source_sha256)
	var maps: Dictionary = routes.source_relocations(context.scene, context.source_sha256)
	var code := Routes.code_start(original)
	var origin_end := point if step.kind == "dispatch" else pc + 12
	if (Routes.code_sha(original, pc, origin_end) != context.raw_sha256
			or Routes.code_sha(original, point, int(menu.source_menu.end)) != menu.source_menu.sha
			or original.decode_u32(code + pc) != 40 or original.decode_u32(code + pc + 4) != 0
			or original.decode_u32(code + pc + 12) != 8 or maps.get(pc + 8) != [4, point + 8]
			or maps.get(pc + 16) != [4, int(menu.payload_origin)]):
		return {}
	var payload: PackedByteArray = original.slice(code + int(menu.payload_origin),
		code + int(menu.payload_origin) + int(menu.payload_bytes))
	if Routes.digest(payload) != menu.payload_sha:
		return {}
	return {"source_menu_pc": point, "source_menu_sha256": menu.source_menu.sha, "payload_sha256": menu.payload_sha}


func offer_transition(step: Dictionary, context: Dictionary, frame: Dictionary, routes) -> Dictionary:
	var menu := _bound_menu(context, frame, routes)
	if (menu.is_empty() or menu.chapter != 3 or step.get("kind") != "dispatch"
		or step.get("id") != menu.offer_id or context.get("step") != menu.offer_id):
		return {}
	var targets: Array = step.get("candidates",[])
	if targets.size() != 1 or not _ref_matches(targets[0], menu.scene, menu.select_id):
		return {}
	return {"target":targets[0],"original_pc":int(menu.source_menu.pc)}


func open_menu(step: Dictionary, context: Dictionary, frame: Dictionary, flags: Dictionary, routes) -> Dictionary:
	var menu := _bound_menu(context, frame, routes)
	var history := _history(flags)
	if (menu.is_empty() or history.is_empty() or step.get("kind") != "choice"
		or step.get("id") != menu.select_id or context.get("step") != menu.select_id or not _ticket.is_empty()):
		return {}
	var options: Array[Dictionary] = []
	var authored: Array = step.get("options",[])
	if authored.size() != menu.rows.size() or (not history.replay and history.count >= 16):
		return {}
	for index: int in authored.size():
		var row: Dictionary = menu.rows[index]
		var actual: Dictionary = authored[index]
		if (actual.get("id") != row.id or actual.get("text") != row.text
			or actual.get("target") != row.menu_successor
			or (menu.chapter == 3 and actual.get("source_declared_enabled") != true)):
			return {}
		options.append({"id":row.id,"text":row.text,"enabled":true,"source_row":int(row.row)})
	_menu = menu
	_ticket = {"source":"Prelude","scene":context.scene,"epoch":context.epoch,"visit_id":context.visit_id,
		"frame_id":frame.id,"operation_id":context.operation_id,"step":context.step,"options":options,
		"history":history.duplicate(true)}
	if history.replay:
		var row: int = int(history.slots[history.cursor])
		if row >= options.size():
			clear()
			return {}
		_pending = {"mode":"history","row":row}
		return {"mode":"history","route":_menu_fields(menu.rows[row]),"writes":{}}
	var writes := {"186":0}
	if _u32(flags.get("123")) and flags["123"] != 0:
		writes["123"] = 0
	var event := {"kind":"choice","source":"Prelude","scene":context.scene,
		"step":context.step,"epoch":context.epoch,"visit_id":context.visit_id,
		"prelude_operation":context.operation_id,"prelude_source_choice":int(menu.source_menu.pc),
		"options":options.duplicate(true),"cancel_available":false}
	if not Manuscript.localize_menu(event):
		_ticket.clear()
		return {}
	return {"mode":"live","writes":writes,"event":event}


func choose(operation_id: String, option_id: String, context: Dictionary, frame: Dictionary) -> Dictionary:
	if (not _same_ticket(context,frame) or context.get("step") != _ticket.step
		or operation_id != _ticket.operation_id or context.get("operation_id") != operation_id
		or _ticket.history.replay or not _pending.is_empty()):
		return {}
	for row: Dictionary in _menu.rows:
		if row.id == option_id:
			_pending = {"mode":"live","row":int(row.row)}
			return {"route":_menu_fields(row),"target":row.menu_successor.duplicate(true)}
	return {}


func reached_live(context: Dictionary, frame: Dictionary) -> bool:
	return (_same_ticket(context, frame) and context.get("step") == _ticket.step
		and context.get("operation_id") == _ticket.operation_id and not _ticket.history.replay
		and _pending.is_empty() and _commit.is_empty())


func reached_prepare_pc(context: Dictionary, frame: Dictionary) -> int:
	return int(_menu.rows[0].prepare_pc) if reached_live(context, frame) else -1


func committed_handoff_row(context: Dictionary, frame: Dictionary, phase: Dictionary) -> int:
	if (phase.get("kind") != "named_handoff" or not _same_ticket(context, frame)
			or _commit.get("word") != 0 or not _u32(_commit.get("row"))):
		return -1
	var row := int(_commit.row)
	if row >= _menu.rows.size() or _menu.rows[row].named_scene != phase.get("target_scene"):
		return -1
	return row


func interrupt(operation_id: String, context: Dictionary, frame: Dictionary,
		flags: Dictionary, original_menu_command: Dictionary) -> Dictionary:
	if (not _same_ticket(context,frame) or context.get("step") != _ticket.step
		or _ticket.history.replay or not _pending.is_empty() or operation_id != _ticket.operation_id
		or original_menu_command.get("authority") != "actual_prelude_menu_handler"
		or original_menu_command.get("helper_pc") != 6360 or not _same_visit(context,original_menu_command)
		or original_menu_command.get("operation_id") != operation_id
		or not _u32(original_menu_command.get("source_result"))):
		return {}
	var value: int = int(original_menu_command.source_result)
	if value > 2147483647 or (value < 5 and not (value == 1 and _u32(flags.get("181")) and flags["181"] != 0)):
		return {}
	_pending = {"mode":"interrupted"}
	return {"status":"original_interrupted","helper":_menu.helper.duplicate(true),
		"gate_step":_menu.gate_id,"return_pc":int(_menu.cancel_pc),"gate_pc":int(_menu.gate.pc)}


func helper_projection(step: Dictionary, context: Dictionary, frame: Dictionary, flags: Dictionary,
		post_menu_status := {}) -> Dictionary:
	if not _same_ticket(context,frame) or _pending.is_empty() or not _commit.is_empty():
		return {}
	if _pending.mode == "interrupted":
		if context.get("step") != _ticket.step:
			return {}
		_commit = {"word":1,"mode":"interrupted"}
		return {"source_result":1,"writes":{},"original_helper_pc":int(_menu.helper.pc),
			"next_pc":int(_menu.gate.pc),"gate_ref":_ref(_menu.scene,_menu.gate_id)}
	var choice: Dictionary = _menu.rows[_pending.row]
	if _menu.chapter == 3:
		var raw: Dictionary = _menu.helper
		if (_call_index != 1 or context.get("pc") != raw.pc or context.get("raw_sha256") != raw.sha
			or step.get("id") != context.get("step") or step.get("resolver") != "prelude.source_choice_helper"):
			return {}
	else:
		var args: Dictionary = step.get("args",{})
		if (context.get("step") != _ticket.step or step.get("id") != choice.helper_projection_id
			or step.get("command") != "prelude.source_choice_commit" or args.get("choice_pc") != _menu.source_menu.pc
			or args.get("scene") != _menu.scene or args.get("source_sha256") != _menu.source_sha
			or args.get("selected_row") != choice.row or args.get("G184") != choice.row):
			return {}
	var live_history := _history(flags)
	var sealed: Dictionary = _ticket.history
	if (live_history.is_empty() or live_history.count != sealed.count or live_history.cursor != sealed.cursor
		or live_history.replay != sealed.replay or live_history.slots != sealed.slots):
		return {}
	var writes := {"184":int(choice.row)}
	if _pending.mode == "history":
		writes["179"] = sealed.cursor + 1
	else:
		if live_history.saved_g186 != 0:
			return {}
		var restore_fast := false
		if (int(sealed.saved_g186) & 1) != 0:
			if (post_menu_status.get("authority") != "actual_prelude_menu_setting"
				or not _same_visit(context,post_menu_status) or not post_menu_status.get("H8_3_0") is bool):
				return {}
			restore_fast = post_menu_status.H8_3_0
		var slots: Array = sealed.slots.duplicate()
		slots[sealed.count] = int(choice.row)
		writes.merge({"91":slots,"92":sealed.count + 1,"98":0,"125":0,"186":int(restore_fast)})
	_commit = {"word":0,"row":int(choice.row),"mode":_pending.mode}
	if _menu.chapter == 3:
		_call_index += 1
	return {"writes":writes,"source_result":0,"original_helper_pc":int(_menu.helper.pc),
		"next_pc":int(_menu.helper.end),"projection_jump_id":choice.get("helper_jump_id",""),
		"gate_ref":_ref(_menu.scene,_menu.gate_id)}


func phase(step: Dictionary, context: Dictionary, frame: Dictionary, flags: Dictionary) -> Dictionary:
	if not _same_ticket(context,frame) or _pending.is_empty() or step.get("id") != context.get("step"):
		return {}
	if _call_index < _menu.phases.size():
		var stage: Dictionary = _menu.phases[_call_index]
		if (stage.id == step.id and stage.kind == "operand" and context.get("pc") == stage.pc
			and context.get("raw_sha256") == stage.sha):
			_call_index += 1
			return {"kind":"operand","next_pc":int(stage.next_pc)}
		if _pending.mode != "interrupted":
			return {}
	if _commit.is_empty():
		return {}
	if step.id == _menu.gate_id:
		if _gate_seen or context.get("raw_sha256") != _menu.gate.sha or context.get("pc") != _menu.gate.pc:
			return {}
		_gate_seen = true
		var word: int = _commit.word
		return {"kind":"helper_branch","source_result":word,"case_id":"zero" if word == 0 else "nonzero",
			"next_pc":int(_menu.return_after_helper if word == 0 else _menu.cancel_pc)}
	if not _gate_seen:
		return {}
	if _commit.word != 0:
		if step.id == _menu.cancel_id and context.get("pc") == _menu.cancel_pc and step.get("kind") == "return":
			return {"kind":"original_early_return","ret_pc":int(_menu.cancel_pc),"allow_main_completion":false}
		return {}
	if not _u32(flags.get("184")) or flags["184"] != _commit.row:
		return {}
	var choice: Dictionary = _menu.rows[_commit.row]
	if _path_index >= choice.path.size():
		return {}
	var node: Dictionary = choice.path[_path_index]
	if (node.step != step.id or node.pc != context.get("pc")
		or context.get("raw_sha256") not in [node.raw.sha,node.get("range_sha",node.raw.sha)]):
		return {}
	var result := {"kind":"operand","next_pc":int(node.get("next_pc",-1))}
	if node.has("case_id"):
		result.merge({"kind":"conditional","case_id":node.case_id,"source_result":int(node.condition_value)},true)
	elif node.has("write"):
		var key := str(int(node.write.flag))
		var old: Variant = flags.get(key)
		if not _u32(old):
			return {}
		result["writes"] = {key:(int(old)+int(node.write.delta)) & 0xffffffff}
	elif node.pc == choice.prepare_pc:
		result.merge({"kind":"named_prepare","target_scene":choice.named_scene,"accepts_handoff_pc":choice.stage_handoff_pc},true)
	elif node.pc == choice.caller_state_write_pc:
		result.merge({"kind":"caller_state_write","route_state":0},true)
	elif node.pc == choice.stage_handoff_pc:
		result.merge({"kind":"named_handoff","target_scene":choice.named_scene,
			"lexical_return_pc":choice.lexical_return_pc},true)
	_path_index += 1
	return result


func _menu_fields(row: Dictionary) -> Dictionary:
	var offered: Array = _ticket.options.map(func(option: Dictionary) -> String: return option.id)
	return {"option_id":row.id,"row_enabled":true,"live_offered_option_ids":offered}


func _bound_menu(context: Dictionary, frame: Dictionary, routes) -> Dictionary:
	var menu: Dictionary = _menus.get(context.get("scene"),{})
	if (not _library_valid or menu.is_empty() or context.get("source") != "Prelude"
		or not Routes.owns_chapter(frame,context) or frame.get("chapter_row") != menu.chapter
		or context.get("source_sha256") != menu.source_sha or not _reached(context)
		or context.get("pc") != menu.source_menu.pc or context.get("raw_sha256") != menu.source_menu.sha):
		return {}
	var raw: PackedByteArray = routes.source_bytes(menu.scene,menu.source_sha)
	if (Routes.code_sha(raw,int(menu.window_start),int(menu.window_end)) != menu.window_sha
		or Routes.code_sha(raw,int(menu.payload_origin),int(menu.payload_origin)+int(menu.payload_bytes)) != menu.payload_sha):
		return {}
	return menu


func _reached(context: Dictionary) -> bool:
	var proof: Dictionary = context.get("source_reach",{})
	if proof.get("authority") != "actual_source_control" or str(context.get("operation_id","")).is_empty():
		return false
	for field: String in ["epoch","visit_id","operation_id","pc","source_sha256","raw_sha256"]:
		if context.get(field) != proof.get(field):
			return false
	return true


func _same_ticket(context: Dictionary, frame: Dictionary) -> bool:
	return (not _ticket.is_empty() and Routes.owns_chapter(frame,context) and _reached(context)
		and frame.get("id") == _ticket.frame_id and _same_visit(context,_ticket)
		and context.get("scene") == _ticket.scene and context.get("source_sha256") == _menu.source_sha)


func _same_visit(a: Dictionary, b: Dictionary) -> bool:
	return a.get("epoch") == b.get("epoch") and a.get("visit_id") == b.get("visit_id")


func _u32(word: Variant) -> bool:
	return ((word is int or word is float) and is_finite(float(word)) and word == floorf(float(word))
		and word >= 0 and word <= 4294967295)


func _history(flags: Dictionary) -> Dictionary:
	for key: String in ["177","179","186","92"]:
		if not _u32(flags.get(key)):
			return {}
	var slots: Variant = flags.get("91")
	var count := int(flags["92"])
	var cursor := int(flags["179"])
	if not slots is Array or slots.size() != 16 or count > 16 or cursor > count:
		return {}
	for word: Variant in slots:
		if not _u32(word):
			return {}
	return {"slots":slots,"count":count,"cursor":cursor,"saved_g186":int(flags["186"]),
		"replay":(int(flags["177"]) & int(cursor != count)) != 0}


func _ref(scene: String, step: String) -> Dictionary:
	return {"source":"Prelude","scene":scene,"step":step}


func _ref_matches(value: Variant, scene: String, step: String) -> bool:
	return value is Dictionary and value == _ref(scene,step)

