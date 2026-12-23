extends "res://formal/r24_coda_program.gd"
const FastArchive := preload("res://fast/archive.gd")
## R24 runs in its own source scene. Only the ordered, independently aligned
## manuscript lines are read from the public OT scene.

const ENTRY_SHA := "dee73e59a23bc344045133e15db3cc5ddd7fd479849a8e42cd0cc61e416dea20"
const LINES_SHA := "2a3dd80ac3de15507f3b550837e813d1d33f4619a334e84d05d36bbbe89feb85"
const MARKER := "otr_r24_coda_v2"
const ORIGINAL_AUDIO := [116, 117, 119, 121, 122, 125]
const STAGE_OPERATIONS := [35, 59, 64, 73, 80, 81, 85, 86, 90, 91, 93, 98, 99, 102, 106]
const TITLE_SITE := 146
const TAIL_GATE := 6971

var _bindings: Dictionary = {}
var _common_scene: Dictionary = {}
var _first_entry: Dictionary = {}
var _ordinal: Dictionary = {}
var projection_error := ""


func prepare(data: String, store: Object) -> bool:
	_bindings.clear()
	_ordinal.clear()
	_first_entry.clear()
	_common_scene = {}
	var base := data.path_join("otr-r24")
	if not configure(base.path_join("source-evidence.json"), data.path_join("otr-donors")):
		return false
	var entry_file := base.path_join("original-entry-r01.json")
	var lines_file := base.path_join("r24-lines.json")
	if FastArchive.get_sha256(entry_file) != ENTRY_SHA or FastArchive.get_sha256(lines_file) != LINES_SHA:
		return false
	var proof: Variant = JSON.parse_string(FastArchive.get_file_as_string(entry_file))
	var voices: Variant = JSON.parse_string(FastArchive.get_file_as_string(lines_file))
	if (not proof is Dictionary or proof.get("source", {}).get("sha256") != R24_SHA or not voices is Dictionary
			or voices.get("schema") != "wingless-r24-lines/1" or voices.get("r24_tob_sha256") != R24_SHA
			or voices.get("public_scene_sha256") != source.public_ot_scene_sha256 or voices.get("rows", []).size() != 24):
		return false
	var published: Dictionary = store.load_scene("OT", OT_BODY)
	if published.is_empty():
		return false
	for row: Dictionary in proof.records:
		_first_entry[int(row.start)] = row
	_first_entry[248] = proof.expressions[0]
	for index: int in range(24):
		var pin: Dictionary = voices.rows[index]
		var expected: Dictionary = source.public_line_alignment[index]
		for key: String in expected:
			if pin.get(key) != expected[key]:
				return false
		var raw: Dictionary = store.step_at(published, pin.public_step)
		if (raw.get("kind") != "line" or raw.get("origin", {}).get("site", {}).get("source_address") != pin.public_pc
				or raw.get("voice_request") != pin.original_name or pin.get("status") != "exact_voice"
				or _records[int(pin.r_display_pc)].get("sha256") != pin.source_display_sha256):
			return false
		_bindings[int(pin.r_display_pc)] = {"reference": raw, "pin": pin, "read_site": _counter_site(index + 1)}
	_common_scene = published
	return true


func _counter_site(sequence: int) -> int:
	for row: Dictionary in source.ordered_records:
		if row.op == 12 and row.args.size() == 1 and int(row.args[0]) == sequence:
			return int(row.pc)
	return -1


func start_body(frame: Dictionary, cursor: Dictionary, flags: Dictionary) -> Dictionary:
	var gate := entry_branch(frame, flags, cursor)
	if gate.is_empty() or _first_entry.is_empty():
		return {}
	if frame.role == "gallery":
		return {"next": 1044, "executed": [146, 203, 229], "writes": {}}
	# Only the genuine 23A fresh-extra gate can enter as ordinary. Under this
	# condition G609=0, so @347's App:F1F & G609 always clears G717.
	if flags.get("609") != 0 or flags.get("608") != 1:
		return {}
	var prelude := [146, 203, 248, 347, 527, 891]
	if flags.has("716") and flags.get("716") != 0:
		prelude.append(992)
	return {"next": 1044, "executed": prelude if flags.has("716") else [],
		"writes": {"720": 6, "721": 0, "722": 0, "717": 0, "716": 0}}


func project_scene(original_shell: Dictionary) -> Dictionary:
	projection_error = ""
	if _common_scene.is_empty() or original_shell.get("source") != "OTR" or original_shell.get("scene") != R24 \
			or original_shell.get("entry") != "host-otr.ai_24_source_frame_return" or original_shell.get("steps", []).size() != 1:
		projection_error = "r24 original shell identity"
		return {}
	var rows: Array[Dictionary] = []
	for record: Dictionary in source.ordered_records:
		var pc: int = int(record.pc)
		var op: int = int(record.op)
		if (pc != TITLE_SITE and pc < 1044) or pc > TAIL_GATE:
			continue
		if op in [12, 16, 215]:
			continue
		var item := {"id": "r24:%d" % pc, "kind": "action", "command": "otr.r24_source",
			"wait": "complete", "args": {}, "origin": {"system": "tob", "site": {"coordinate": "TOB_FILE", "offset": pc,
				"record_sha256": record.sha256}}, MARKER: true, "r24_pc": pc}
		if op == 25:
			var line: Dictionary = _bindings.get(pc, {})
			if line.is_empty() or line.read_site < 0:
				projection_error = "r24 missing counter at %d" % pc
				return {}
			item["kind"] = "line"
			item.erase("command")
			item.erase("wait")
			item["line_ref"] = line.reference.line_ref
			item["text_source"] = line.reference.get("text_source", _common_scene.text_source)
			item["voice_request"] = line.pin.original_name
			item["r24_read"] = {"counter_site": line.read_site, "wait": int(line.pin.r_wait_pc),
				"public_step": line.pin.public_step, "wait_sha256": line.pin.r_wait_sha256}
		elif pc == TAIL_GATE:
			item["kind"] = "dispatch"
			item["resolver"] = "otr.ai_24_source_frame_return"
			item["candidates"] = []
		elif op != 18 and op != 115 and op not in ORIGINAL_AUDIO and op not in STAGE_OPERATIONS:
			projection_error = "r24 unexpected opcode %d at %d" % [op,pc]
			return {}
		_ordinal[pc] = rows.size()
		rows.append(item)
	return original_shell.merged({"entry": "r24:146", "steps": rows, MARKER: true}, true)


func at(pc: int) -> Dictionary:
	return _records.get(pc, {})


func line_voice(pc: int) -> Dictionary:
	return _bindings.get(pc, {}).get("pin", {}).duplicate(true)


func ordinal(pc: int) -> int:
	return int(_ordinal.get(pc, -1))


func title_for_parent(flags: Dictionary) -> Dictionary:
	for field: String in ["5", "7", "4"]:
		if not flags.get(field) is int:
			return {}
	return {"source": "OTR", "scene": "title2.sob" if (flags["5"] & flags["7"] & flags["4"]) != 0 else "title.sob",
		"gate_site": 1096, "main_return": 640, "resume_after_reset": 128}
