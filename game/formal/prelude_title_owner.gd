extends RefCounted
## Connects actual chapter buttons to Prelude's source row and MAIN gate.
## The host provides the already-dispatched title frame and visible controls.

signal chapter_selected(selection: Dictionary)

const MainGate := preload("res://prelude_main_gate.gd")
const TITLE := {"scene": "title.sob", "main_call": 1272, "open_pc": 18872, "read_pc": 18928,
	"store_pc": 19120, "range_pc": 19028, "chapter_count": 3}
const TITLE2 := {"scene": "title2.sob", "main_call": 1216, "open_pc": 22436, "read_pc": 22492,
	"store_pc": 22684, "range_pc": 22592, "chapter_count": 6}

var _verified_owner: Callable
var _frame: Dictionary = {}
var _source_flags: Dictionary = {}
var _title: Dictionary = {}
var _controls: Dictionary = {}
var _settled := false


func bind(verified_owner: Callable, frame: Dictionary, flags: Dictionary, controls_by_source_row: Dictionary) -> bool:
	if (not _title.is_empty() or not verified_owner.is_valid() or not _source_word(flags.get("64"))
			or not _source_word(flags.get("65")) or not _source_word(flags.get("181"))):
		return false
	var title: Dictionary = TITLE if int(flags["64"]) == 0 else TITLE2
	if (frame.get("source") != "Prelude" or frame.get("scene") != title.scene or frame.get("call_pc") != title.main_call
			or frame.get("kind") != "H0" or frame.get("epoch", "").is_empty() or frame.get("visit_id", "").is_empty()
			or frame.get("id", "").is_empty() or frame.get("caller_frame_id", "").is_empty()
			or verified_owner.call(frame) != true):
		return false
	var seen := {}
	for row: Variant in controls_by_source_row:
		var button: Variant = controls_by_source_row[row]
		if (not row is int or row < 0 or row >= title.chapter_count or not button is Button
				or not button.is_inside_tree() or seen.has(button)):
			return false
		seen[button] = true
	if controls_by_source_row.is_empty():
		return false
	_title = title
	_source_flags = flags.duplicate(true)
	_frame = frame.duplicate(true)
	_verified_owner = verified_owner
	_controls = controls_by_source_row.duplicate()
	for row: int in _controls:
		var button: Button = _controls[row]
		if row == 5 and int(_source_flags["65"]) == 0:
			# This source state needs the unreleased H686 owner at +18524.
			button.disabled = true
		button.pressed.connect(_accept_actual_row.bind(row))
	return true


func _offered_rows() -> Array[int]:
	var visible_rows: Array[int] = []
	for row: int in _controls:
		var button: Button = _controls[row]
		if is_instance_valid(button) and button.is_visible_in_tree() and not button.disabled:
			visible_rows.append(row)
	return visible_rows


func _accept_actual_row(row: int) -> void:
	if _settled or _verified_owner.call(_frame) != true:
		return
	var offered := _offered_rows()
	if row not in offered:
		return
	var flags := _source_flags.duplicate(true)
	flags["181"] = row
	var selection := {"source": "Prelude", "scene": _title.scene, "offer_owner": "native_title_menu",
		"epoch": _frame.epoch, "visit_id": _frame.visit_id, "selected_row": row, "offered_rows": offered,
		"row_enabled": true, "selected_G181_store_pc": _title.store_pc, "H678_pc": _title.open_pc,
		"H679_pc": _title.read_pc, "source_range_pc": _title.range_pc, "title_frame_id": _frame.id}
	var result: Dictionary = MainGate.new().plan_title(flags, selection)
	if not result.get("ok"):
		return
	_settled = true
	chapter_selected.emit({"source_flags": flags, "selection": selection, "next_main_action": result})


func _source_word(value: Variant) -> bool:
	return (value is int or value is float) and is_finite(float(value)) and float(value) == floorf(float(value))
