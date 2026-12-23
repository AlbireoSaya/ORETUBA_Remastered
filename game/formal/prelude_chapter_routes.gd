extends RefCounted

const CONTRACT_SHA := "d2be0fc8e596c503dedb550582b4ca579d5be5649ef672bccb4244b6ccb6e0b7"
const SOURCE := "Prelude"
const CHAPTER_CALL := 2476
const CHAPTER_RETURN := 2492
const CHAPTER_RESUME := 2500
const COMPLETION_FLAGS := [2, 3, 4, 6, 7, 5]

var _contract: Dictionary = {}
var _binary_root := ""
var _binaries: Dictionary = {}


func bind(root: String) -> bool:
	_contract.clear()
	_binaries.clear()
	_binary_root = ""
	var path := root.path_join("chapter-tail-routes-r01.json")
	if FileAccess.get_sha256(path) != CONTRACT_SHA:
		return false
	var value: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
	if not value is Dictionary or value.get("activation") != false or value.get("chapter_table", []).size() != 6:
		return false
	_contract = value
	_binary_root = root
	return true


func entry(row: int, registered: Dictionary, main: PackedByteArray) -> Dictionary:
	if row < 0 or row >= _contract.get("chapter_table", []).size():
		return {}
	var named: Dictionary = _contract.chapter_table[row]
	var call: Dictionary = _contract.common_owner_pins.chapter_H0
	if named.target_scene != registered.get("scene") or named.entry.source_sha256 != registered.get("source_sha256") \
			or digest(main) != call.source_sha256 or code_sha(main, CHAPTER_CALL, CHAPTER_RETURN) != call.span_sha256:
		return {}
	var relocation: Dictionary = named.relocation
	var table_record: int = int(relocation.mapping_file_offset)
	var name_position := code_start(main) + int(relocation.value)
	var literal := str(named.source_name)
	if main.decode_u32(table_record) != int(relocation.operand_pc) \
			or main.decode_u32(table_record + 4) != int(relocation.value) \
			or main.slice(name_position, name_position + literal.length()).get_string_from_ascii() != literal \
			or main[name_position + literal.length()] != 0:
		return {}
	var target := source_bytes(named.target_scene, named.entry.source_sha256)
	if code_sha(target, 0, 8) != named.entry.span_sha256:
		return {}
	return named


func checkpoint_scene(row: int, scene: String) -> String:
	var starts: Array = _contract.get("chapter_table", [])
	if not row in range(starts.size()):
		return ""
	var first: Dictionary = starts[row].entry
	var seen := {first.scene: first.source_sha256}
	var queue := [first.scene]
	var edges: Array = _contract.get("named_forward_handoffs", [])
	var index := 0
	while index < queue.size():
		var at: String = queue[index]
		index += 1
		for edge: Dictionary in edges:
			var next: Dictionary = edge.target
			if edge.dispatch.scene != at or edge.dispatch.source_sha256 != seen[at] or seen.has(next.scene):
				continue
			seen[next.scene] = next.source_sha256
			queue.append(next.scene)
	return seen.get(scene, "")


func original_named_tail(scene: String, prepare_pc: int) -> Dictionary:
	for row: Dictionary in _contract.get("named_forward_handoffs", []):
		if row.prepare.scene == scene and row.prepare.pc == prepare_pc:
			return row
	return {}


func original_terminal_tail(scene: String, marker_pc: int) -> Dictionary:
	for row: Dictionary in _contract.get("normal_tail_routes", []):
		if row.owner.get("class") == "chapter" and row.marker.scene == scene and row.marker.pc == marker_pc:
			return row
	return {}


func named_handoff(step: Dictionary, context: Dictionary, frame: Dictionary) -> Dictionary:
	var args: Dictionary = step.get("args", {})
	var tail: Dictionary = args.get("normal_exit", {})
	var event: Dictionary = args.get("source_event", {})
	var callee: Dictionary = event.get("callee", {})
	var name: String = tail.get("target_scene", "")
	if not owns_chapter(frame, context) or step.get("resolver") != "prelude.source_named_handoff" \
			or tail.get("kind") != "named_source_handoff" or callee.get("family") != "H" or callee.get("value") != 1 \
			or tail.get("H1_pc") != context.pc or not tail.get("requires_all_original_waits_zero", false) \
			or tail.get("target_entry_pc") != 0:
		return {}
	var matching: Dictionary = {}
	for row: Dictionary in _contract.get("named_forward_handoffs", []):
		if row.dispatch.scene == context.scene and row.dispatch.pc == context.pc \
				and row.dispatch.span_sha256 == context.raw_sha256 and row.target.scene == name \
				and row.target.source_sha256 == tail.target_source_sha256 and row.prepare.pc == tail.H50_pc:
			matching = row
			break
	if matching.is_empty():
		return {}
	var old := source_bytes(context.scene, context.source_sha256)
	var span: Dictionary = tail.source_tail_span
	if code_sha(old, int(span.start), int(span.end)) != span.sha256:
		return {}
	var next := source_bytes(name, tail.target_source_sha256)
	if code_sha(next, 0, 8) != matching.target.span_sha256 or step.get("candidates", []).size() != 1:
		return {}
	var target: Dictionary = step.candidates[0]
	if target.get("source") != SOURCE or target.get("scene") != name:
		return {}
	return {"target": target, "tail": tail, "name": name.trim_suffix(".sob").to_upper()}


func named_prepare(event: Dictionary, context: Dictionary) -> Dictionary:
	var arguments: Array = event.get("stack_top_first", [])
	if event.get("semantic_admission") != "control_named_target_prepare" or event.get("cleanup_bytes") != 8 \
			or arguments.size() != 2 or not arguments[0].get("value") is String:
		return {}
	var g89: Dictionary = arguments[1].get("dynamic_source_patch", {})
	if g89.get("source_type") != "G" or g89.get("source_value") != 89:
		return {}
	var name: String = arguments[0].value
	var source := source_bytes(context.scene, context.source_sha256)
	var relocation: Dictionary = arguments[0].get("relocation", {})
	var table_at: int = int(relocation.get("mapping_file_offset", -1))
	if source.is_empty() or table_at < 0 or table_at + 8 > source.size() \
			or source.decode_u32(table_at) != int(relocation.get("operand_pc", -1)) \
			or source.decode_u32(table_at + 4) != int(relocation.get("value", -1)):
		return {}
	var string_at := code_start(source) + int(relocation.value)
	if string_at + name.length() >= source.size() or source[string_at + name.length()] != 0 \
			or source.slice(string_at, string_at + name.length()).get_string_from_ascii() != name:
		return {}
	for row: Dictionary in _contract.get("named_forward_handoffs", []):
		if row.prepare.scene != context.scene or row.prepare.pc != context.pc \
				or row.prepare.span_sha256 != context.raw_sha256 or row.target.scene != name.to_lower() + ".sob":
			continue
		var next := source_bytes(row.target.scene, row.target.source_sha256)
		if code_sha(next, 0, 8) == row.target.span_sha256:
			return {"name": name, "target": row.target.scene, "target_sha256": row.target.source_sha256,
				"dispatch_pc": int(row.dispatch.pc), "at_pc": int(context.pc)}
	return {}


func parent_route_write(event: Dictionary, context: Dictionary, prepare: Dictionary) -> bool:
	var span: Dictionary = event.get("source_raw_span", {})
	if event.get("pointer_origin_global") != 183 or event.get("raw_value_u32") != 0 \
			or event.get("semantic_admission") != "requires_actual_source_parent_frame_pointer_no_synthetic_global" \
			or span.is_empty() or context.pc <= prepare.at_pc or context.pc >= prepare.dispatch_pc:
		return false
	var source := source_bytes(context.scene, context.source_sha256)
	return code_sha(source, int(span.start), int(span.end)) == span.sha256


func normal_return(step: Dictionary, context: Dictionary, frame: Dictionary, marker: Dictionary) -> Dictionary:
	var args: Dictionary = step.get("args", {})
	var tail: Dictionary = args.get("normal_exit", {})
	var where: Dictionary = args.get("source_return_site", {})
	if not owns_chapter(frame, context) or args.get("return_kind") != "normal_source_parent_return" \
			or tail.get("kind") != "parent_return" or tail.get("parent") != "main.sob" \
			or tail.get("parent_resume_pc") != CHAPTER_RESUME or tail.get("return_pc") != context.pc \
			or where.get("sha256") != context.raw_sha256 or args.get("source_sha256") != context.source_sha256:
		return {}
	var write: Dictionary = tail.get("flag_write", {})
	if (marker.get("kind") != "source_global_write" or marker.get("scene") != context.scene
			or marker.get("pc") != write.get("pc") or marker.get("epoch") != context.epoch
			or marker.get("visit_id") != context.visit_id
			or marker.get("details") != {"flag": int(write.flag), "value": int(write.value)}):
		return {}
	for row: Dictionary in _contract.get("normal_tail_routes", []):
		if row.return.scene != context.scene or row.return.pc != context.pc \
				or row.flag != write.flag or row.value != write.value or row.marker.pc != write.pc \
				or row.return.source_sha256 != context.source_sha256 or row.return.span_sha256 != context.raw_sha256:
			continue
		var old := source_bytes(context.scene, context.source_sha256)
		var span: Dictionary = tail.source_tail_span
		if code_sha(old, int(span.start), int(span.end)) == span.sha256:
			return row
	return {}


func terminal_progress(marker: Dictionary, returned: Dictionary) -> Dictionary:
	if (marker.get("source") != SOURCE or returned.get("source") != SOURCE
			or marker.get("scene") != returned.get("scene")
			or marker.get("epoch") != returned.get("epoch") or marker.get("visit_id") != returned.get("visit_id")
			or str(marker.get("frame_id", "")).is_empty() or marker.get("frame_id") != returned.get("frame_id")
			or str(returned.get("caller_frame_id", "")).is_empty() or returned.caller_frame_id == returned.frame_id):
		return {}
	for row: Dictionary in _contract.get("normal_tail_routes", []):
		if (marker.get("scene") != row.marker.scene or marker.get("pc") != row.marker.pc
				or marker.get("flag") != row.flag or marker.get("value") != row.value
				or returned.get("return_pc") != row["return"].pc):
			continue
		if row.owner["class"] == "chapter":
			if returned.get("main_resume_pc") != row.owner.after_cleanup_pc:
				return {}
		elif (returned.get("main_resume_pc") != row.owner.wrapped_return_destination_after_main_cleanup
				or returned.get("wrapper_return_pc") != 532):
			return {}
		var source := source_bytes(row.marker.scene, row.marker.source_sha256)
		var write_pc: int = int(row.marker.pc)
		var return_pc: int = int(row["return"].pc)
		if (code_sha(source, write_pc, write_pc + 12) != row.marker.span_sha256
				or code_sha(source, return_pc, return_pc + 4) != row["return"].span_sha256):
			return {}
		return {"flag": int(row.flag), "value": int(row.value)}
	return {}


func terminal_write_allowed(event: Dictionary, context: Dictionary, frame: Dictionary) -> bool:
	if not owns_chapter(frame, context):
		return false
	var chapter: int = int(frame.get("chapter_row", -1))
	if chapter < 0 or chapter >= COMPLETION_FLAGS.size() or event.get("flag") != COMPLETION_FLAGS[chapter]:
		return false
	for row: Dictionary in _contract.get("normal_tail_routes", []):
		if (row.owner.get("class") == "chapter" and row.marker.scene == context.scene and row.marker.pc == context.pc
				and row.marker.source_sha256 == context.source_sha256 and row.marker.span_sha256 == context.raw_sha256
				and row.flag == event.flag and row.value == event.raw_value_u32):
			return true
	return false


static func owns_chapter(frame: Dictionary, context: Dictionary) -> bool:
	return (frame.get("kind") == "H0" and frame.get("call_pc") == CHAPTER_CALL
		and frame.get("resume_pc") == CHAPTER_RETURN and frame.get("argument_bytes") == 4
		and frame.get("source") == SOURCE and frame.get("scene") == context.get("scene")
		and frame.get("epoch") == context.get("epoch") and frame.get("visit_id") == context.get("visit_id"))


func source_bytes(scene: String, expected: String) -> PackedByteArray:
	var bytes: PackedByteArray = _verified_source(scene, expected).get("bytes", PackedByteArray())
	# PackedByteArray is mutable across GDScript references. Keep the verified snapshot private.
	return bytes.duplicate()


## Relocations are shared by exact source snapshot. Callers only read this table.
func source_relocations(scene: String, expected: String) -> Dictionary:
	return _indexed_source(scene, expected).get("relocations", {})


func source_module_reference_is_unique(scene: String, expected: String, target: int, site: int) -> bool:
	var record := _indexed_source(scene, expected)
	var unique: Dictionary = record.get("unique_module_references", {})
	return site >= 0 and unique.get(target, -1) == site


func _verified_source(scene: String, expected: String) -> Dictionary:
	if _binary_root.is_empty():
		return {}
	var cached: Dictionary = _binaries.get(scene, {})
	if not cached.is_empty():
		return cached if cached.sha256 == expected else {}
	if scene.get_file() != scene or not scene.ends_with(".sob") or expected.length() != 64:
		return {}
	var data := FileAccess.get_file_as_bytes(_binary_root.path_join("source").path_join(scene))
	if data.size() < 16 or digest(data) != expected:
		return {}
	var record := {"sha256": expected, "bytes": data}
	_binaries[scene] = record
	return record


func _indexed_source(scene: String, expected: String) -> Dictionary:
	var record := _verified_source(scene, expected)
	if not record.is_empty() and not record.has("relocations"):
		var decoded := _decode_relocations(record.bytes)
		var table: Dictionary = decoded.get("relocations", {})
		table.make_read_only()
		record["relocations"] = table
		record["unique_module_references"] = decoded.get("unique_module_references", {})
	return record


static func _decode_relocations(source: PackedByteArray) -> Dictionary:
	if source.size() < 16:
		return {}
	var base := code_start(source)
	if base < 40 or base > source.size():
		return {}
	var cursor := 8
	var table := {}
	var unique := {}
	for index: int in 6:
		if cursor + 4 > base - 8:
			return {}
		var count := source.decode_u32(cursor)
		cursor += 4
		if count > (base - 8 - cursor) / 8:
			return {}
		for offset: int in count:
			var site := source.decode_u32(cursor)
			if table.has(site):
				return {}
			var value := source.decode_u32(cursor + 4)
			var pair := [index, value]
			pair.make_read_only()
			table[site] = pair
			if index == 4:
				unique[value] = -1 if unique.has(value) else site
			cursor += 8
	return {"relocations": table, "unique_module_references": unique} if cursor == base - 8 else {}


static func code_start(data: PackedByteArray) -> int:
	return int(data.decode_u32(4)) + 16


static func code_sha(data: PackedByteArray, start: int, end: int) -> String:
	if data.size() < 16 or start < 0 or end <= start or code_start(data) + end > data.size():
		return ""
	return digest(data.slice(code_start(data) + start, code_start(data) + end))


static func digest(raw: PackedByteArray) -> String:
	var context := HashingContext.new()
	context.start(HashingContext.HASH_SHA256)
	context.update(raw)
	return context.finish().hex_encode()
