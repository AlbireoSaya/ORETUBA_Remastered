extends RefCounted
const FastSound := preload("res://fast/sound.gd")
## One-source planning and return boundary. A Presenter must execute each required
## position in order and supply its actual completion. The product is not wired
## to this planner until its missing R device operations have been implemented.

const SCHEMA := "wingless-aya-r24-source-evidence/1"
const EVIDENCE_SHA := "605d03e6d1332eca62afa9d76bd89897f3599ecf10397e5fe2102af21787d58e"
const R24_SHA := "0dff9eb31da34e91097509dd9e31a5622d723a3e4ce93413f8144ce88d158452"
const R23_SHA := "bb37447466162b1eca41482c2c6e676d17b517acbb30ce8c8b1da3454d23d77c"
const R24 := "s03_24.tob"
const R23 := "s03_23a.tob"
const OT_BODY := "s03_24.sob"
const AUDIO_METHODS := {116: "otr_bgm_request", 117: "otr_bgm_fade_wait", 119: "otr_se_request",
	121: "otr_se_fade_stop", 122: "otr_se_clear_active", 125: "otr_se_wait"}

var source: Dictionary = {}
var _records: Dictionary = {}
var _audio: Dictionary = {}


func configure(path: String, donor_root: String) -> bool:
	source = {}
	_records.clear()
	_audio.clear()
	if (FastSound.hash_file(path) != EVIDENCE_SHA
			or FastSound.hash_file(donor_root.path_join(R24)) != R24_SHA
			or FastSound.hash_file(donor_root.path_join(R23)) != R23_SHA):
		return false
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not parsed is Dictionary or parsed.get("schema") != SCHEMA or parsed.get("r24_tob_sha256") != R24_SHA:
		return false
	for row: Dictionary in parsed.ordered_records:
		_records[int(row.pc)] = row
	source = parsed
	for pc: int in [1044, 1069, 1515, 2438, 3771, 3833, 4103, 4146, 6191, 6221,
			6341, 6396, 6599, 6698, 6730, 6760, 6825]:
		var row: Dictionary = _records[pc]
		var operands: Array = row.args
		var assets: Array = []
		if row.op == 116 and int(operands[0]) != 0:
			for suffix: String in ["a", "b"]:
				assets.append(parsed.audio["bgm%d%s.ogg" % [int(operands[0]), suffix]])
		elif row.op == 119:
			assets.append(parsed.audio[str(operands[0]).get_slice("\\", 1).to_lower()])
		_audio[pc] = row.merged({"media": assets, "source": "OTR", "scene": R24})
	return true


# Consumed after R23A's own ordinary close and exact native conditional are proven.
func admit_from_23a(coda: Dictionary, flags: Dictionary, owner: Dictionary, close: Dictionary) -> Dictionary:
	if source.is_empty() or not _owner(owner) or coda.get("epoch") != owner.epoch \
			or coda.get("parent_frame_id") != owner.frame_id or coda.get("cache") != 0 \
			or coda.get("body_visit") != owner.visit_id or coda.get("body_done") != true \
			or coda.get("stage_started") != true or coda.get("silences") != {"2177": true, "4798": true}:
		return {}
	if not _same_owner(owner, close) or close.get("service") != "otr-23a-close" \
			or close.get("normal") != true or close.get("source_stage_site") != 4996 \
			or close.get("source_audio_site") != 5013:
		return {}
	for key: String in ["1", "2", "609", "734"]:
		if not flags.get(key) is int:
			return {}
	if (flags["1"] & flags["2"] & int(flags["609"] == 0)) == 0 or flags["734"] != 0:
		return {}
	return {"target": {"source": "OTR", "scene": R24, "coordinate": "TOB_FILE", "site": 146},
		"source_origin": {"scene": R23, "write": 5179, "dispatch": 5231}, "writes": {"608": 1},
		"frame": {"epoch": owner.epoch, "source_owner": owner.source_owner, "frame_id": owner.frame_id,
			"from_visit": owner.visit_id, "entry_site": 146, "role": "ordinary"}}


func entry_branch(frame: Dictionary, flags: Dictionary, cursor: Dictionary) -> Dictionary:
	if source.is_empty() or not _owner(cursor) or frame.get("entry_site") != 146 \
			or frame.get("epoch") != cursor.epoch or frame.get("frame_id") != cursor.frame_id \
			or frame.get("source_owner") != cursor.source_owner or frame.get("body_visit") != cursor.visit_id \
			or cursor.get("source") != "OTR" or cursor.get("scene") != R24 or cursor.get("site") != 203 \
			or cursor.get("record_sha256") != _records[203].sha256 or not flags.get("734") is int:
		return {}
	if flags["734"] != 0 and frame.get("role") == "gallery":
		return {"branch": "original_replay_shortcut", "named_or_relative_site": 1044, "jump_site": 229}
	if flags["734"] == 0 and frame.get("role") == "ordinary":
		return {"branch": "original_ordinary_entry", "next_site": 248}
	return {}


func audio_at(pc: int, cursor: Dictionary) -> Dictionary:
	var request: Dictionary = _audio.get(pc, {})
	if request.is_empty() or not _owner(cursor) or cursor.get("source") != "OTR" \
			or cursor.get("scene") != R24 or cursor.get("site") != pc \
			or cursor.get("record_sha256") != request.sha256:
		return {}
	return request.duplicate(true)


## The source-bound adapter reuses the existing OTR tracks, lanes, gains and waits.
func run_audio(runtime, host, frame: Dictionary, cursor: Dictionary, context: Callable) -> Dictionary:
	var pc: int = int(cursor.get("site", -1))
	var pin := audio_at(pc, cursor)
	if (pin.is_empty() or not _same_owner(cursor, {"epoch": frame.get("epoch"), "source_owner": frame.get("source_owner"),
			"frame_id": frame.get("frame_id"), "visit_id": frame.get("body_visit")})
			or frame.get("entry_site") != 146 or frame.get("role") not in ["ordinary", "gallery"]
			or not AUDIO_METHODS.has(int(pin.op)) or not context.is_valid()):
		return {"ok": false, "status": "r24_source_audio_unbound"}
	var row := audio_row(pc)
	if row.is_empty():
		return {"ok": false, "status": "r24_original_audio_missing"}
	var id: String = row.id
	var previous: Dictionary = runtime.program.lookup(id)
	if not previous.is_empty() and previous != row:
		return {"ok": false, "status": "r24_source_audio_conflicting_registry"}
	runtime.program.rows[id] = row
	var location := {"source": "OTR", "scene": R24, "step": id, "epoch": cursor.epoch, "visit_id": cursor.visit_id}
	return await runtime.run(host, location, id, context)



## Rebind the same completed source command without submitting it again.
func audio_row(pc: int) -> Dictionary:
	var pin: Dictionary = _audio.get(pc, {})
	if pin.is_empty() or not AUDIO_METHODS.has(int(pin.op)):
		return {}
	var id := "otr-source:%s:%d" % [R24, pc]
	var media: Array = []
	for item: Dictionary in pin.media:
		if not item.has_all(["uri", "sha256"]):
			return {}
		media.append({"path": item.uri, "sha256": item.sha256})
	return {"source": "OTR", "scene": R24, "id": id,
		"origin_site": {"start": pc, "sha256": pin.sha256}, "source_operand_values": pin.args,
		"method": AUDIO_METHODS[int(pin.op)], "media": media}

func image_at(pc: int, cursor: Dictionary) -> Dictionary:
	var pin: Dictionary = source.get("image_sites", {}).get(str(pc), {})
	if pin.is_empty() or not _owner(cursor) or cursor.get("source") != "OTR" \
			or cursor.get("scene") != R24 or cursor.get("site") != pc \
			or cursor.get("record_sha256") != pin.record_sha256:
		return {}
	return pin.duplicate(true)


## Original op115 and the current host both have synchronous visibility methods.
## The caller binds the actual slot-0 message/shortcut projection. It must keep
## the different active dialogue/wait pointer intact.
func run_textbox_hide(frame: Dictionary, cursor: Dictionary, hide_message_and_shortcuts: Callable) -> Dictionary:
	if source.is_empty() or not _owner(cursor) or not _same_owner(cursor, {"epoch": frame.get("epoch"),
			"source_owner": frame.get("source_owner"), "frame_id": frame.get("frame_id"), "visit_id": frame.get("body_visit")}) \
			or frame.get("entry_site") != 146 or frame.get("role") not in ["ordinary", "gallery"] \
			or cursor.get("source") != "OTR" or cursor.get("scene") != R24 or cursor.get("site") != 6612 \
			or cursor.get("record_sha256") != _records[6612].sha256 or not hide_message_and_shortcuts.is_valid():
		return {}
	var applied: Variant = hide_message_and_shortcuts.call(false)
	if applied != true:
		return {}
	return {"source": "OTR", "scene": R24, "source_pc": 6612, "record_sha256": _records[6612].sha256,
		"visible": false, "epoch": cursor.epoch, "visit_id": cursor.visit_id, "frame_id": cursor.frame_id}


## This is only a return plan. The integrating host must retire the original
## suspended frame and dispatch the appropriate original H793 parent and reset.
func retire(frame: Dictionary, flags: Dictionary, owner: Dictionary, body: Dictionary, tail: Dictionary) -> Dictionary:
	if source.is_empty() or not _owner(owner) or frame.get("entry_site") != 146 \
			or frame.get("epoch") != owner.epoch or frame.get("source_owner") != owner.source_owner \
			or frame.get("frame_id") != owner.frame_id or frame.get("body_visit") != owner.visit_id \
			or not flags.get("734") is int:
		return {}
	var gallery: bool = flags["734"] != 0
	if frame.get("role") != ("gallery" if gallery else "ordinary"):
		return {}
	if not gallery and (not flags.get("608") is int or flags["608"] != 1):
		return {}
	var line_ids: Array = []
	var waits: Array = []
	for page: Dictionary in source.public_line_alignment:
		line_ids.append(page.public_step)
		waits.append(int(page.r_wait_pc))
	if not _same_owner(owner, body) or body.get("public_scene") != OT_BODY \
			or body.get("step_order") != line_ids or body.get("source_wait_order") != waits \
			or body.get("last_wait_sha256") != _records[6570].sha256:
		return {}
	var ret_pc := 6997 if gallery else 7063
	if not _same_owner(owner, tail) or tail.get("source") != "OTR" or tail.get("scene") != R24 \
			or tail.get("original_gate") != 6971 or tail.get("stage_audio_released") != true \
			or tail.get("return_site") != ret_pc or tail.get("return_sha256") != _records[ret_pc].sha256:
		return {}
	return {"source": "OTR", "scene": R24, "return_site": ret_pc, "frame_id": owner.frame_id,
		"role": frame.role, "mode": "restore_native_frame", "writes": {} if gallery else {"609": 1}}


func _owner(value: Dictionary) -> bool:
	for key: String in ["epoch", "source_owner", "frame_id", "visit_id"]:
		if not value.get(key) is String or value[key].is_empty():
			return false
	return true


func _same_owner(expected: Dictionary, witness: Dictionary) -> bool:
	return witness.get("epoch") == expected.epoch and witness.get("source_owner") == expected.source_owner \
		and witness.get("frame_id") == expected.frame_id and witness.get("visit_id") == expected.visit_id
