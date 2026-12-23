extends RefCounted
## Original op4 writes for the two decoded G0 expression shapes in the incoming draft.

const COMMANDS := ["ota.chapter_state", "ota.original_pending", "ota.native_graph.unimplemented",
	"ota.chapter_source_action_pending"]


static func cursor(ref: Dictionary, step: Dictionary) -> Dictionary:
	if ref.get("source") != "OTA" or step.get("kind") != "action" or not step.get("command") in COMMANDS:
		return {}
	var origin: Dictionary = step.get("origin", {})
	var site: Variant = origin.get("site")
	if not site is Dictionary or site.get("opcode") != 4 or site.get("coordinate") != "TOB_FILE":
		return {}
	var pc: Variant = site.get("offset")
	var digest: Variant = site.get("record_sha256")
	if origin.get("system") != "OTA" or not _sha(origin.get("source_sha256")) or not _sha(digest) \
			or not _u32(pc) or ref.get("step") != step.get("id") \
			or step.get("id") != "ota:%s:%d" % [ref.get("scene", ""), int(pc)]:
		return {}
	return {"site": int(pc), "record_sha256": digest}


static func apply(ref: Dictionary, step: Dictionary, local: Dictionary, epoch: String, visit: String) -> Dictionary:
	var evidence := cursor(ref, step)
	if evidence.is_empty():
		return {}
	var active: Dictionary = ref.get("native_cursor", {})
	if epoch.is_empty() or visit.is_empty() or local.get("epoch") != epoch or active.get("source") != "OTA" \
			or active.get("scene") != ref.get("scene") or active.get("coordinate") != "TOB_FILE" \
			or active.get("site") != evidence["site"] or active.get("record_sha256") != evidence["record_sha256"]:
		return _blocked("ota_state_original_cursor_mismatch")
	var args: Dictionary = step.get("args", {})
	var parameter := _parameter(args)
	var write: Dictionary = args.get("performance", {}).get("state_write", {})
	var destination: Dictionary = write.get("destination", {})
	if parameter.is_empty() or destination.get("bank") != "G0" or not _u32(destination.get("index")):
		return _blocked("ota_state_source_expression_unbound")
	var index := int(destination["index"])
	var flags: Dictionary = local.get("flags", {})
	var prior: Variant = flags.get(str(index), 0)
	if not _u32(prior):
		return _blocked("ota_state_old_value_outside_u32")
	var value: Variant = _value(parameter, write, int(evidence["site"]), index, int(prior))
	if value == null:
		return _blocked("ota_state_shape_not_supported")
	var updated := local.duplicate(true)
	var updated_flags: Dictionary = updated.get("flags", {})
	updated_flags[str(index)] = value
	updated["flags"] = updated_flags
	return {"kind": "continue", "local": updated, "site": evidence["site"], "bank": "G0",
		"index": index, "old_value": int(prior), "value": value}


static func _parameter(args: Dictionary) -> Dictionary:
	var guard: Dictionary = args.get("guard", {})
	var parameters: Array = args.get("parameters", [])
	if args.get("rule") != "tob.4" or guard.get("kind") != "always" or guard.get("value") != 1 \
			or parameters.size() != 1 or not parameters[0] is Dictionary:
		return {}
	var parameter: Dictionary = parameters[0]
	if parameter.get("kind") != "expression" or parameter.get("tag") != 1 \
			or parameter.get("selector") != 3 or parameter.get("flags") != 1:
		return {}
	return parameter


static func _value(parameter: Dictionary, write: Dictionary, pc: int, index: int, prior: int) -> Variant:
	var raw: Variant = parameter.get("encoded_value")
	var expression: Dictionary = parameter.get("expression", {})
	var operations: Array = write.get("original_vm_opcodes", [])
	var bindings: Array = expression.get("bindings", [])
	var value: Dictionary = write.get("value", {})
	if not raw is String or expression.get("start") != pc + 14:
		return null
	if _numbers(operations, [31, 1]) and raw.length() == 80 and raw.begins_with("01031400"):
		var bytes: PackedByteArray = raw.hex_decode()
		if bytes.size() == 40 and expression.get("end") == pc + 52 \
				and _bindings(bindings, [[0, 8, index]]) and value.get("u32") == 1 \
				and bytes.decode_u32(4) == 31 and bytes.decode_u32(8) == 1 and bytes.decode_u32(32) == index:
			return 1
	if _numbers(operations, [32, 13, 31, 1]) and raw.length() == 184 and raw.begins_with("01033000"):
		var bytes: PackedByteArray = raw.hex_decode()
		var left: Dictionary = value.get("left", {})
		if bytes.size() == 92 and expression.get("end") == pc + 104 \
				and _bindings(bindings, [[0, 4, index], [0, 36, index], [4, 8, 16], [4, 24, 32]]) \
				and value.get("operation") == "add_u32" and left.get("bank") == "G0" \
				and left.get("index") == index and value.get("right") == 1 \
				and bytes.decode_u32(4) == 32 and bytes.decode_u32(60) == index and bytes.decode_u32(68) == index:
			return (prior + 1) & 0xffffffff
	return null


static func _bindings(actual: Array, expected: Array) -> bool:
	if actual.size() != expected.size():
		return false
	for i in expected.size():
		if not actual[i] is Array or not _numbers(actual[i], expected[i]):
			return false
	return true


static func _numbers(actual: Array, expected: Array) -> bool:
	if actual.size() != expected.size():
		return false
	for i in expected.size():
		if actual[i] != expected[i]:
			return false
	return true


static func _sha(value: Variant) -> bool:
	return value is String and value.length() == 64 and value.is_valid_hex_number(false) and value == value.to_lower()


static func _u32(value: Variant) -> bool:
	return (value is int or (value is float and floorf(value) == value)) and value >= 0 and value <= 0xffffffff


static func _blocked(error: String) -> Dictionary:
	return {"kind": "blocked", "error": error}
