extends RefCounted
## Plans only the two bounded, audited control windows in each route record.
## The caller applies writes at their recorded phase and owns scene transitions.

const ROUTE_BUFFER := [0, 805]


func capture(control: Dictionary, flags: Dictionary, actual_pc: int, epoch: String) -> Dictionary:
	if control.get("resolver") != "ot.original_guard_slice" or epoch.is_empty():
		return {}
	var args: Dictionary = control["args"]
	if actual_pc != args["guard_start"]:
		return {}
	var observed := _trace(args, flags, actual_pc, int(args["guard_stop"]))
	if observed.is_empty():
		return {}
	return {"control_id": control["id"], "epoch": epoch, "writes": observed["writes"],
		"selector": observed["globals"].get("913")}


func plan(control: Dictionary, flags: Dictionary, captured: Dictionary, actual_pc: int,
		epoch: String, body_completed: bool) -> Dictionary:
	if not body_completed or control.get("resolver") != "ot.original_guard_slice":
		return {}
	if epoch.is_empty() or captured.get("epoch") != epoch or captured.get("control_id") != control.get("id"):
		return {}
	var args: Dictionary = control["args"]
	if actual_pc != args["dispatch_start"]:
		return {}
	var state := flags.duplicate()
	if captured.get("selector") != null:
		state["913"] = captured["selector"]
	return _trace(args, state, actual_pc, -1)


func _trace(args: Dictionary, before: Dictionary, start: int, stop: int) -> Dictionary:
	var instructions: Dictionary = {}
	for record: Dictionary in args["program"]:
		instructions[int(record["pc"])] = record
	var pc := start
	var globals := before.duplicate()
	var cursor_data: Dictionary = {}
	var stack: Array = []
	var writes: Array[Dictionary] = []
	var target := ""
	var accepted_at := -1
	for step in range(instructions.size() + 1):
		if pc == stop:
			return {"writes": writes, "globals": globals}
		if not instructions.has(pc):
			return {}
		var instruction: Dictionary = instructions[pc]
		var operands: Array = []
		for raw: Dictionary in instruction["args"]:
			operands.append(cursor_data.get(int(raw["at"]), raw["ref"] if raw["ref"] != null else int(raw["word"])))
		var next := int(instruction["next"])
		var opcode := int(instruction["op"])
		match opcode:
			1:
				if stop != -1 or not stack.is_empty() or target.is_empty() or accepted_at < 0:
					return {}
				return {"target": target, "writes": writes, "h1": accepted_at, "ret": pc}
			5:
				if not _is_ref(operands[0], 1) or operands[1] != ["stack", 0]:
					return {}
				if int(operands[0][1]) == 57 and stack.size() == 2 and stack[0] == ROUTE_BUFFER and _is_ref(stack[1], 4):
					target = args["target_by_pointer"].get(str(int(stack[1][1])), "")
					if target.is_empty():
						return {}
				elif int(operands[0][1]) == 1 and stack == [ROUTE_BUFFER] and not target.is_empty():
					accepted_at = pc
				else:
					return {}
			6:
				if not _is_ref(operands[0], 4):
					return {}
				next = int(operands[0][1])
			8:
				stack.append(operands[0])
			12:
				var count := int(operands[0])
				if count <= 0 or count % 4 != 0 or (count >> 2) > stack.size():
					return {}
				stack.resize(stack.size() - (count >> 2))
			13, 19, 20, 44, 45:
				var left: Variant = operands[0]
				var right: Variant = operands[1]
				if not right is int:
					return {}
				var value: Variant
				if opcode == 13 and (_is_ref(left, 0) or _is_ref(left, 4)):
					value = [left[0], left[1], _displacement(left) + right]
				elif left is int:
					value = _binary(opcode, left, right)
				else:
					return {}
				if not _write(operands[2], value, pc, cursor_data, globals, writes):
					return {}
			23:
				if not operands[0] is int or not _write(operands[1], int(operands[0] == 0), pc, cursor_data, globals, writes):
					return {}
			30:
				if not operands[0] is int or not _is_ref(operands[1], 4):
					return {}
				if operands[0] == 0:
					next = int(operands[1][1])
			31:
				if not _write(operands[1], operands[0], pc, cursor_data, globals, writes):
					return {}
			32:
				var address: Variant = operands[0]
				if not _is_ref(address, 0):
					return {}
				var index := int(address[1])
				if index == 805:
					if not _write(operands[1], ROUTE_BUFFER, pc, cursor_data, globals, writes):
						return {}
				else:
					var value: Variant = globals.get(str(index))
					var word: Variant = int(value) & 0xffffffff if _whole(value) else ["unknown_global", index]
					if not _write(operands[1], word, pc, cursor_data, globals, writes):
						return {}
			40:
				if operands[0] != 0 or not _write(operands[1], ["stack", stack.size()], pc, cursor_data, globals, writes):
					return {}
			_:
				return {}
		pc = next
	return {}


func _write(destination: Variant, value: Variant, pc: int, patch: Dictionary,
		globals: Dictionary, writes: Array[Dictionary]) -> bool:
	if _is_ref(destination, 4):
		patch[int(destination[1]) + _displacement(destination)] = value
		return true
	if _is_ref(destination, 0) and value is int:
		var index := int(destination[1])
		var offset := _displacement(destination)
		var stored := int(value) & 0xffffffff
		globals[str(index) if offset == 0 else "%d:%d" % [index, offset]] = stored
		writes.append({"index": index, "offset": offset, "value": stored, "source_pc": pc})
		return true
	return false


func _is_ref(value: Variant, table: int) -> bool:
	return value is Array and value.size() >= 2 and value.size() <= 3 and value[0] == table


func _displacement(address: Array) -> int:
	return 0 if address.size() == 2 else int(address[2])


func _whole(value: Variant) -> bool:
	return value is int or (value is float and is_finite(value) and value == int(value))


func _binary(opcode: int, lhs: int, rhs: int) -> int:
	match opcode:
		13:
			return (lhs + rhs) & 0xffffffff
		19:
			return lhs & rhs
		20:
			return lhs | rhs
		44:
			return int(_signed(lhs) >= _signed(rhs))
		45:
			return int((lhs & 0xffffffff) == (rhs & 0xffffffff))
	return 0


func _signed(value: int) -> int:
	var word := value & 0xffffffff
	return word if word < 0x80000000 else word - 0x100000000
