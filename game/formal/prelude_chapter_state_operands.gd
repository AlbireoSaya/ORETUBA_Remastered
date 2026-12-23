extends RefCounted

const Routes := preload("res://formal/prelude_chapter_routes.gd")
const Text := preload("res://formal/prelude_chapter_text_operands.gd")
const CALL_ARGUMENT_COUNTS := {
  30216:3, 121760:3, 95836:1, 93652:2,
  122952:1, 64616:2, 64380:1,
  131136:0, 110196:1, 123656:1, 125044:1, 109788:2,
  41460:3, 54624:3, 99024:5, 96720:8, 59268:6, 97920:6,
}
# Source digest -> actual module addresses whose only consumers are output operands.
const WRITE_ONLY_LOCAL := {
  "01c0c2844867b94fc1d83a7bd8e788e9135a15510ba89cfd4d4832d759947c23": [
    35269
  ],
  "039ce100afc2d6d0b0b1d5654893bf087adc01677bee9285d8077cc6b640dc80": [
    19731
  ],
  "060bb48c2b594d959e4eca54f9b7ad72f3a16271b5bada026510321a59b95df2": [
    11021
  ],
  "0708d38d75dd483856f8d59f6084f29e005b534d413b589fb98389199b994f78": [
    24915
  ],
  "13477eda17d13d2d77a86cceff2a8b51e84faa02a324305b0a2aaddb0fed6ffa": [
    18120
  ],
  "15bfc91716d2fd2fc8989606be48a27d7913f492268eb514958e83800a4478b1": [
    6340
  ],
  "1b3ed7ddac2988ed2a7d4db1d7e60e496b7e1a8cabaf8c9b6389960382754619": [
    3988
  ],
  "214df7b2d38a80d3df87d974dc49068c2eeedf1cc78cc7ee17ce20672b74b091": [
    40587
  ],
  "25b9e17bed1d5d3b10c010985398fda299dc6f903209868daf9a3f96cb6fa5d8": [
    23594
  ],
  "276a3118341d8d58f0afdfc68087511b632d44682e9c6f54aa88a872aa031b6d": [
    51933
  ],
  "2b13e8a996f73e8e162e631fa292125857d081a120683bc1fa34cee65cefe041": [
    12550
  ],
  "399b7a476cba01e4e88ae8bb9c5dad030b0463be574c05cbdcbed70d67d639c4": [
    52791
  ],
  "44ab6da59ced62e3331d66078562bf8e863f1068d170f445ae0d5c21e2032c49": [
    32041
  ],
  "4eb5dacfadfaee427b6aceaa49e6a8c93f86506da5d2d1bde34f10ee7988bcab": [
    92713
  ],
  "588a5f6ff0612deaaeb1de763de86dcc6e786190549c07400493d77fecf70d75": [
    6263
  ],
  "5b5ae91169436b66f155a185cab2b82d160596f952f96f196b1d74e711d88dea": [
    4462
  ],
  "5eb684cc1d178d24d690e03ecd1ecfae4455ac110bc68d8cc0ff4249c02a7231": [
    35761
  ],
  "622484572fe5d8cb9da9532b0b24cbbfc53567ac64ae5a713874eec32d8915b7": [
    63449
  ],
  "65702642fcab102df9d7fdceafb392fb761009774c6d2351a71bee3f44c6803e": [
    22224
  ],
  "69ca47cee531982d553d449988e3fa7e86a7e50de18b16cfcb6b4c84af5c2fed": [
    9595
  ],
  "6cf83391e759987a790c9705f2074c944fb7b88c199d1c4a09392a255b2ff5f7": [
    4679
  ],
  "6da73dba9266f73c016051f78d523c232b4d51fbd2d684ad0e308cd51662bec9": [
    19045
  ],
  "77132c0a4c0d44539d54f2c2e5b660722f7687ed31ef192f16c17943c1c78630": [
    84069
  ],
  "7d4f4eefccff13cc1132ec14f51339525c962fbc559470275a92efa55bc9307c": [
    98018
  ],
  "836ed91e7015507aa10d0fc3e346f451a3cae6bfae26f0b72bac550c38d7f331": [
    18422
  ],
  "837c263a9140159b2f91c0049c0ab52bb0cce2f646e037612ca43f76d6b571c9": [
    19838
  ],
  "875bc655b50a3875ee60378d3d65eda1ce7e22d574ca7debb984dab1956b7af6": [
    47701
  ],
  "8b5aaec2bad8e66ace63532ccb3f7c1eff7e35c53bd0070a758ac74d16705211": [
    51252
  ],
  "8ec36da7dc95796090582331e999b8e87e5e8b2184c767b9ebcb29e062146dda": [
    23211
  ],
  "8f5ea31be6d4f5b1a14316bc23a22c080f09d509e9768654ac5c99e5882675e6": [
    62215
  ],
  "8f95c53bdfc9ab7aecee24109a15a4cc0c0b63489c6f726d827abf29b01d3a8c": [
    58649
  ],
  "90f381f936df7bd0b7d566f50f1215ac938d807f796938a7f5311b13f2c41088": [
    8695
  ],
  "99213e830c2cf0f66d72f1b831c7de8c551904311292bad0af923d7040d128f2": [
    59215
  ],
  "99c6b67f7907c80e6f00708a00c086b2ced2c352091bafe448ebe1bf1491eda2": [
    71853
  ],
  "9e101dad537a8dd5fef415443b0dba1ab51f7a1a4ddfe166a4c364c629546487": [
    52241
  ],
  "a2249dc953a053b3fa5572aca73d0f4fa371eec7cd161700b57469fafb1d008e": [
    43716
  ],
  "a8e0bf5c678f7768459697dedfd81b8ca8f37679cc21e0abc912dc61556fa9f3": [
    22103
  ],
  "aef7aca375d15ebe0964ba73e400dac571a9688240a4388a933d95be264c65ed": [
    24023
  ],
  "b00f253079f10c099cf9b10d64fc54937f5b1b258944956856ca3040f94f9373": [
    57682
  ],
  "b6f36a50769cad5cf653e63b61d620fc73a07af0988ae29eea8db860fb5596b1": [
    95849
  ],
  "b76681c8e50dc42c92793d14f1d2852344e11e2ca418d63288b16803f01cb85f": [
    10508
  ],
  "bb4d0d75e7bbe3d3ac69145e2247f5c8f9553404ae5e0ceab14cb9ce578a7b21": [
    35513
  ],
  "bb64289e575e14eb631198bca50377b55cdcb7af576a96431910186e0e2a4441": [
    32732
  ],
  "c49a1a4d7dc54817835cd88c402eb828237fc842c3b60aa5d526e237cf7cc989": [
    22930
  ],
  "c91fc710e69696297520e481260504fad491e2104ffd8c29123c5be3a18a13d1": [
    118786
  ],
  "cb00bda108a21284f3f374ef5af49010a63d5bb0744d0f2019b582e5698fe40b": [
    39637
  ],
  "ceba39df14a8c24b841de73b2c5274b09772fc23f4a741438be181228422440a": [
    62733
  ],
  "d366d1d4ec3831883b22ee79bc4a2aad3586a7485b398e8ffdc7a95cefa59b3c": [
    83748
  ],
  "dc8f90ec1ddc8fb4d2ae54d3ede44e2944e8fbc6177bc1a815f38b41f38aad5b": [
    2215
  ],
  "e1d9b54f68d1c642c7b40cee9621c3bfccba7b8d872ae2baf4d93fbfa00307f6": [
    55187
  ],
  "e2597dbaa07fec255dc8d141d031687545f479bfc3567ab5811017d24891e21f": [
    80001
  ],
  "e448681ffc68c6e72f3e48d05b5a04782a6f1a51bdbdc64d60f310200e2de195": [
    48245
  ],
  "e9e27af031c862ad6b8c1c86e30a3a7dd382bb80906276983a8f6e2ce7562997": [
    43241
  ],
  "ebdf40493f5cb8c6c1b531510f4d8cdcbed24b8f4c836a8a90411a8a8c1070ee": [
    20055
  ],
  "f59a2224d25ec3757c34085c78f718dc39062842b50fcc60d6271b10783065e9": [
    22296
  ]
}


static func chapter_write(event: Dictionary, context: Dictionary, frame: Dictionary, routes) -> Dictionary:
	if not _owner(context, frame):
		return {}
	var flag: Variant = event.get("flag")
	var pc: int = int(context.pc)
	var value: Variant = event.get("raw_value_u32")
	var chapter_progress: bool = _u32(flag) and flag >= 9 and flag <= 62 and value == 1
	var source_84_write: bool = flag == 84 and (value == 0 or value == 1)
	var bgm_track_write: bool = flag == 93 and _u32(value) and value <= 255
	if (event.get("kind") != "source_global_write" or event.get("scene", context.scene) != context.scene
		or event.get("pc") != pc or not (chapter_progress or source_84_write or bgm_track_write)
		or event.get("semantic_admission") not in ["direct_source_write", "raw_write_reachable_only_on_actual_source_path"]
		or event.get("value_relocation") != null or event.get("resolved_string") != null
		or not _u32(value)):
		return {}
	var source: PackedByteArray = routes.source_bytes(context.scene, context.source_sha256)
	var maps: Dictionary = routes.source_relocations(context.scene, context.source_sha256)
	var site: Variant = event.get("source_site")
	if not _site(source, site, pc, 12, context.raw_sha256) or maps.is_empty():
		return {}
	var base := Routes.code_start(source) + pc
	if (source.decode_u32(base) != 31 or source.decode_u32(base + 4) != event.raw_value_u32
		or maps.has(pc + 4) or maps.get(pc + 8) != [0, int(flag)]):
		return {}
	return {"owner":"original_literal_G_write", "flag":int(flag), "value":source.decode_u32(base + 4),
		"pc":pc, "write_operand_pc":pc + 8}


static func plan(step: Dictionary, context: Dictionary, next: Dictionary, frame: Dictionary,
		routes, next_origin: Dictionary, previous: Dictionary = {}) -> Dictionary:
	if not _owner(context, frame) or step.get("id") != context.get("step") or next.is_empty():
		return {}
	if step.get("kind") == "dispatch":
		var targets: Array = step.get("candidates", [])
		if (targets.size() != 1 or not targets[0] is Dictionary or targets[0].get("source") != "Prelude"
			or targets[0].get("scene") != context.scene or targets[0].get("step") != next.get("id")):
			return {}
	var rows := _raw_rows(step)
	if rows.is_empty() or rows.size() > 10:
		return {}
	var start: int = int(context.pc)
	var end: int = start
	var source: PackedByteArray = routes.source_bytes(context.scene, context.source_sha256)
	var maps: Dictionary = routes.source_relocations(context.scene, context.source_sha256)
	if maps.is_empty():
		return {}
	for row: Variant in rows:
		if not row is Dictionary or not _row(source, row, end):
			return {}
		end = int(row.end_pc)
	if end != next_origin.get("pc") or next.get("origin", {}).get("scene") != context.scene:
		return {}
	var expected := Routes.code_sha(source, start, end if step.kind == "dispatch" else int(rows[0].end_pc))
	if expected.is_empty() or expected != context.raw_sha256:
		return {}
	var next_event: Dictionary = next.get("args", {}).get("source_event", {})
	var projection := {"owner": "original_literal_call_operands", "expected_next": next.id,
		"next_pc": end, "push_order": []}
	var at := 0
	if int(rows[0].opcode) == 12 or int(rows[0].opcode) == 3:
		var has_cleanup: bool = rows[0].opcode == 12
		var at_store: int = 1 if has_cleanup else 0
		if rows.size() <= at_store or not _returned_to_this_store(
				source, maps, rows[0] if has_cleanup else {}, rows[at_store], context, previous):
			return {}
		var output_pc: int = int(rows[at_store].pc)
		var target: int = int(maps[output_pc + 4][1])
		projection["cleanup"] = {"bytes": int(rows[0].words[1]) if has_cleanup else 0,
			"previous_call_pc": previous.pc, "previous_callee": previous.callee}
		projection["discarded_return_sink"] = {"coordinate": "SOB_CODE", "offset": target, "store_pc": output_pc}
		at = at_store + 1
	if at == rows.size() and (_next_global_literal(source, maps, next_event, next_origin, end)
			or _next_typed_parameter_block(source, next, next_origin, end)):
		projection["owner"] = "original_cleanup_and_unobserved_return"
		return projection
	if at > 0 and next.kind == "line" and rows.size() == at + 2:
		if rows[at].opcode != 40 or rows[at + 1].opcode != 8:
			return {}
		var display := Text._print_projection(rows.slice(at), source, next, context, next_origin)
		return {} if display.is_empty() else projection.merged(display, true)
	var call: Dictionary = next_event.get("callee", {})
	var callee: Variant = call.get("value")
	if (next_event.get("kind") != "source_call" or call.get("family") != "library" or not _u32(callee)
		or not _site(source, next_event.get("source_site"), end, 8, next_origin.get("raw_sha256", ""))
		or not _library_call(source, maps, end, int(callee))):
		return {}
	var count := source_call_arity(next_event)
	var arguments: Variant = next_event.get("push_order")
	var stack: Variant = next_event.get("stack_top_first")
	if (count < 0 or rows.size() - at != count or next_event.get("cleanup_bytes") != count * 4
		or not arguments is Array or arguments.size() != count or not stack is Array or stack.size() != count):
		return {}
	for index: int in count:
		var raw: Dictionary = rows[at + index]
		var arg: Variant = arguments[index]
		if (raw.opcode != 8 or not arg is Dictionary or arg.get("producer_pc") != raw.pc
			or not _u32(arg.get("raw_u32")) or arg.raw_u32 != raw.words[1]
			or arg.get("dynamic_source_patch") != null or arg != stack[count - 1 - index]):
			return {}
		var operand: Dictionary = _literal_parameter(source, maps, raw, arg)
		if operand.is_empty():
			return {}
		projection.push_order.append(operand)
	projection["callee"] = int(callee)
	return projection


static func source_call_arity(event: Dictionary) -> int:
	if event.get("kind") != "source_call" or event.get("callee", {}).get("family") != "library":
		return -1
	var callee: Variant = event.get("callee", {}).get("value")
	var bytes: Variant = event.get("cleanup_bytes")
	var pushed: Variant = event.get("push_order")
	var lowered: Variant = event.get("stack_top_first")
	if (not _u32(callee) or not _u32(bytes) or int(bytes) % 4 != 0 or int(bytes) > 40
			or not pushed is Array or not lowered is Array or pushed.size() != lowered.size()
			or pushed.size() * 4 != int(bytes)):
		return -1
	var expected: int = int(CALL_ARGUMENT_COUNTS.get(int(callee), pushed.size()))
	if expected != pushed.size():
		return -1
	return expected


static func _literal_parameter(source: PackedByteArray, maps: Dictionary,
		raw: Dictionary, arg: Dictionary) -> Dictionary:
	var pc: int = int(raw.pc)
	var word: int = int(raw.words[1])
	if not maps.has(pc + 4):
		if not raw.relocs.is_empty() or arg.get("relocation") != null or arg.get("value") != _signed_word(word):
			return {}
		return {"producer_pc": pc, "raw_u32": word, "value": _signed_word(word)}
	if raw.relocs.size() != 1 or not arg.get("value") is String or not arg.get("relocation") is Dictionary:
		return {}
	var reloc: Dictionary = raw.relocs[0]
	var target: int = int(reloc.get("value", -1))
	if (reloc.get("type") != "module" or reloc.get("operand_word_index") != 1 or reloc.get("raw_word") != word
		or reloc.get("operand_pc") != pc + 4 or maps.get(pc + 4) != [4, target]
		or arg.relocation.get("value") != target or arg.relocation.get("operand_pc") != pc + 4
		or arg.relocation.get("type") != "module" or arg.relocation.get("raw_word") != word
		or arg.relocation.get("cp932") != arg.value):
		return {}
	var encoded: PackedByteArray = str(reloc.get("string_hex", "")).hex_decode()
	var start: int = Routes.code_start(source) + target
	var end: int = start + encoded.size()
	if target < 0 or encoded.is_empty() or end >= source.size() or source[end] != 0 \
			or source.slice(start, end) != encoded or arg.relocation.get("string_hex") != reloc.get("string_hex"):
		return {}
	return {"producer_pc": pc, "raw_u32": word, "value": arg.value, "module_offset": target}


static func _owner(context: Dictionary, frame: Dictionary) -> bool:
	var reach: Variant = context.get("source_reach")
	if (context.get("source") != "Prelude" or not Routes.owns_chapter(frame,context)
		or not context.get("epoch") is String or context.epoch.is_empty()
		or not context.get("visit_id") is String or context.visit_id.is_empty()
		or not context.get("operation_id") is String or context.operation_id.is_empty()
		or not _u32(context.get("pc")) or not context.get("scene") is String
		or not context.get("source_sha256") is String or not context.get("raw_sha256") is String
		or not reach is Dictionary or reach.get("authority") != "actual_source_control"):
		return false
	for field: String in ["pc","raw_sha256","source_sha256","epoch","visit_id","operation_id"]:
		if reach.get(field) != context.get(field):
			return false
	return true


static func _raw_rows(step: Dictionary) -> Array:
	var args: Dictionary = step.get("args",{})
	if step.get("kind") == "dispatch" and step.get("resolver") == "prelude.source_operand_block":
		return args.get("raw_instructions",[])
	if step.get("kind") == "action" and step.get("command") == "prelude.source_raw_state_block":
		var event: Variant = args.get("source_event")
		if event is Dictionary and event.get("kind") == "source_raw_state_block":
			return event.get("raw_instruction_rows",[])
	return []


static func _u32(value: Variant) -> bool:
	return ((value is int or value is float) and is_finite(float(value))
		and value == floorf(float(value)) and value >= 0 and value <= 4294967295)


static func _signed_word(n: int) -> int:
	return n if n < 2147483648 else n - 4294967296


static func _site(source: PackedByteArray, raw: Variant, pc: int, width: int, digest: String) -> bool:
	return (raw is Dictionary and raw.get("coordinate") == "SOB_CODE" and not digest.is_empty()
		and raw.get("pc") == pc and raw.get("end_pc") == pc + width
		and raw.get("sha256") == digest and Routes.code_sha(source,pc,pc + width) == digest)


static func _row(source: PackedByteArray, row: Dictionary, pc: int) -> bool:
	var words: Variant = row.get("words")
	var digest: Variant = row.get("raw_sha256")
	var code: Variant = row.get("opcode")
	if not _u32(code) or int(code) not in [3, 8, 12, 40]:
		return false
	var width: int = 12 if code == 40 else 8
	if (row.get("pc") != pc or row.get("end_pc") != pc + width or not words is Array
		or words.size() * 4 != width or words[0] != code or not row.get("relocs") is Array
		or not digest is String or digest.is_empty() or Routes.code_sha(source, pc, pc + width) != digest):
		return false
	var physical := Routes.code_start(source) + pc
	for index in words.size():
		if not _u32(words[index]) or source.decode_u32(physical + index * 4) != words[index]:
			return false
	return true


static func _library_call(source: PackedByteArray, maps: Dictionary, pc: int, library: int) -> bool:
	if Routes.code_sha(source,pc,pc + 8).is_empty():
		return false
	var physical := Routes.code_start(source) + pc
	return (source.decode_u32(physical) == 4 and source.decode_u32(physical + 4) == library
		and maps.get(pc + 4) == [3,library])


static func _returned_to_this_store(source: PackedByteArray, maps: Dictionary, cleanup: Dictionary,
		store: Dictionary, context: Dictionary, previous: Dictionary) -> bool:
	var pc: int = int(context.pc)
	var callee: Variant = previous.get("callee")
	if (previous.get("status") != "completed" or previous.get("pc") != pc - 8 or not _u32(callee)
		or not _library_call(source, maps, pc - 8, int(callee))
		or store.opcode != 3 or store.relocs.size() != 1):
		return false
	var count: int = int(previous.get("source_arity", CALL_ARGUMENT_COUNTS.get(int(callee), -1)))
	if count < 0:
		return false
	if (cleanup.is_empty() and count != 0) or (not cleanup.is_empty()
		and (cleanup.words[1] != count * 4 or not cleanup.relocs.is_empty() or maps.has(pc + 4))):
		return false
	for field: String in ["scene", "epoch", "visit_id"]:
		if previous.get(field) != context.get(field):
			return false
	var ref: Variant = store.relocs[0]
	var operand: int = int(store.pc) + 4
	if (not ref is Dictionary or ref.get("type") != "module" or ref.get("operand_word_index") != 1
		or ref.get("operand_pc") != operand or ref.get("raw_word") != store.words[1]):
		return false
	var target: Variant = ref.get("value")
	return (_u32(target) and maps.get(operand) == [4, int(target)]
		and int(target) in WRITE_ONLY_LOCAL.get(context.source_sha256, []))


static func _next_typed_parameter_block(source: PackedByteArray, step: Dictionary,
		origin: Dictionary, pc: int) -> bool:
	if (step.get("resolver") != "prelude.source_operand_block"
			and step.get("command") != "prelude.source_raw_state_block"):
		return false
	var rows := _raw_rows(step)
	if rows.is_empty() or rows.size() > 10:
		return false
	var end := pc
	for row: Variant in rows:
		if (not row is Dictionary or (row.get("opcode") != 8 and row.get("opcode") != 40)
				or not _row(source, row, end)):
			return false
		end = int(row.end_pc)
	# The next block still checks its complete live destination and all actual
	# arguments when it is reached. Only the previous unobservable return ends here.
	var stop := end if step.get("kind") == "dispatch" else int(rows[0].end_pc)
	return Routes.code_sha(source, pc, stop) == origin.get("raw_sha256", "")


static func _next_global_literal(source: PackedByteArray, maps: Dictionary,
		event: Dictionary, origin: Dictionary, pc: int) -> bool:
	if (event.get("kind") != "source_global_write" or not _u32(event.get("flag"))
		or not _u32(event.get("raw_value_u32"))
		or not _site(source, event.get("source_site"), pc, 12, origin.get("raw_sha256", ""))):
		return false
	var flag: int = int(event.flag)
	var value: int = int(event.raw_value_u32)
	var code := Routes.code_start(source)
	var physical := code + pc
	if (source.decode_u32(physical) != 31 or source.decode_u32(physical + 4) != value
		or maps.get(pc + 8) != [0, flag]):
		return false
	if flag == 134:
		# Leave the reservation and its audio ownership to the next real source step.
		var relocation: Variant = event.get("value_relocation")
		var name: Variant = event.get("resolved_string", relocation.get("cp932") if relocation is Dictionary else null)
		if not (relocation is Dictionary and name is String and name.begins_with("SE\\")
			and name.ends_with(".OGG") and relocation.get("cp932") == name
			and _u32(relocation.get("value")) and maps.get(pc + 4) == [4, int(relocation.value)]
			and relocation.get("operand_pc") == pc + 4 and relocation.get("raw_word") == value):
			return false
		var start: int = code + int(relocation.value)
		var bytes: PackedByteArray = name.to_ascii_buffer()
		var end := start + bytes.size()
		return (end < source.size() and source[end] == 0 and source.slice(start, end) == bytes
			and relocation.get("string_hex", "").hex_decode() == bytes)
	if flag != 93 and not (flag == 84 and value in [0, 1]) and not (flag >= 9 and flag <= 62 and value == 1):
		return false
	return event.get("value_relocation") == null and not maps.has(pc + 4)
