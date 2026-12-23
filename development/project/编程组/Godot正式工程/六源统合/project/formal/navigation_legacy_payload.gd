extends RefCounted

# /2 stores a flat table of whole Variants. Keep the exact serialized value
# of each part, at the original ID, in the /3 pool's sealed block format.
const Pool := preload("res://formal/navigation_parts.gd")
const Rows := preload("res://formal/navigation_row_archive.gd")
const LEGACY_SCHEMA := "formal-navigation-history/2"
const SEALED_SCHEMA := "formal-navigation-history/3"
const ROW_SCHEMA := "formal-navigation-history/4"
const TARGET_BLOCK_BYTES := 512 * 1024
const TYPE_MASK := 0xff
const COUNT_MASK := 0x7fffffff
const TYPED_BUILTIN := 1 << 16

var _binary: PackedByteArray
var _cursor := 0
var _failed := false


static func read(binary: PackedByteArray) -> Dictionary:
	var cursor := new()
	cursor._binary = binary
	return cursor._read_payload()


func _read_payload() -> Dictionary:
	var count := _members(TYPE_DICTIONARY, 8)
	var payload := {}
	var matched := false
	var strict_migration := false
	for _item in count:
		var key: Variant = _value()
		if _failed or not key is String or payload.has(key):
			return {"payload": {}} if strict_migration else {}
		if key == "history":
			# Histories written by the game put their schema first. The
			# original decoder continues to own the other history editions.
			var start := _cursor
			var fields := _members(TYPE_DICTIONARY, 8)
			if fields < 1 or _value() != "schema":
				return {}
			var schema: Variant = _value()
			if schema not in [LEGACY_SCHEMA, SEALED_SCHEMA]:
				return {}
			_cursor = start
			matched = true
			strict_migration = schema == LEGACY_SCHEMA
			payload[key] = _history(schema)
		else:
			payload[key] = _value()
		if _failed:
			return {"payload": {}} if strict_migration else {}
	if not matched:
		return {}
	if _cursor != _binary.size():
		return {"payload": {}} if strict_migration else {}
	return {"payload": payload}


func _history(schema: String) -> Dictionary:
	var count := _members(TYPE_DICTIONARY, 8)
	var saved := {}
	for _item in count:
		var key: Variant = _value()
		if _failed or not key is String or saved.has(key):
			_failed = true
			return {}
		match key:
			"schema":
				if _value() != schema:
					_failed = true
					return {}
				saved[key] = ROW_SCHEMA
			"parts": saved[key] = _parts() if schema == LEGACY_SCHEMA else _value()
			"rows": saved[key] = _rows()
			_: saved[key] = _value()
		if _failed:
			return {}
	if not saved.has("parts"):
		_failed = true
	return saved


func _rows() -> Dictionary:
	var kind := _word()
	if kind != TYPE_ARRAY and (kind != (TYPE_ARRAY | TYPED_BUILTIN) or _word() != TYPE_DICTIONARY):
		_failed = true
		return {}
	var count := _count(4)
	var blocks: Array[Dictionary] = []
	var raw := Rows.array_header()
	var entries := 0
	for _item in count:
		if _cursor > _binary.size() - 4 or (_binary.decode_u32(_cursor) & TYPE_MASK) != TYPE_DICTIONARY:
			_failed = true
			return {}
		var length := _value_length()
		if _failed or length > Rows.MAX_DECODED_BYTES - 8:
			_failed = true
			return {}
		if entries > 0 and (raw.size() + length > Rows.TARGET_BLOCK_BYTES or entries == Rows.RECORDS_PER_BLOCK):
			var block := Rows.encode_block(raw, entries)
			if block.is_empty():
				_failed = true
				return {}
			blocks.append(block)
			raw = Rows.array_header()
			entries = 0
		raw.append_array(_binary.slice(_cursor, _cursor + length))
		_cursor += length
		entries += 1
	if entries > 0:
		var block := Rows.encode_block(raw, entries)
		if block.is_empty():
			_failed = true
			return {}
		blocks.append(block)
	return {"schema": Rows.SCHEMA, "count": count, "blocks": blocks}


func _parts() -> Dictionary:
	var count := _members(TYPE_ARRAY, 4)
	var blocks: Array[Dictionary] = []
	var raw := _array_header(0)
	var entries := 0
	var array_record := _array_header(1)
	var dictionary_record := _array_header(2)
	var empty_children := _array_header(0)
	for _item in count:
		if _cursor > _binary.size() - 4:
			_failed = true
			return {}
		var header := _binary.decode_u32(_cursor)
		var kind := header & TYPE_MASK
		if kind not in [TYPE_DICTIONARY, TYPE_ARRAY]:
			_failed = true
			return {}
		var length := _value_length()
		var dictionary := header == TYPE_DICTIONARY
		var record_bytes := length + (16 if dictionary else 8)
		if _failed or 8 + record_bytes > Pool.MAX_DECODED_BLOCK:
			_failed = true
			return {}
		if entries > 0 and (raw.size() + record_bytes > TARGET_BLOCK_BYTES or entries == Pool.RECORDS_PER_BLOCK):
			if not _append_block(blocks, raw, entries):
				return {}
			raw = _array_header(0)
			entries = 0
		raw.append_array(dictionary_record if dictionary else array_record)
		raw.append_array(_binary.slice(_cursor, _cursor + length))
		if dictionary:
			raw.append_array(empty_children)
		_cursor += length
		entries += 1
	if entries > 0 and not _append_block(blocks, raw, entries):
		return {}
	return {"schema": Pool.BLOCK_SCHEMA, "count": count, "blocks": blocks}


func _append_block(blocks: Array[Dictionary], raw: PackedByteArray, entries: int) -> bool:
	raw.encode_u32(4, entries)
	var packed := raw.compress(FileAccess.COMPRESSION_ZSTD)
	if packed.is_empty():
		_failed = true
		return false
	blocks.append({"count": entries, "decoded_bytes": raw.size(), "bytes": packed})
	return true


static func _array_header(count: int) -> PackedByteArray:
	var header := PackedByteArray()
	header.resize(8)
	header.encode_u32(0, TYPE_ARRAY)
	header.encode_u32(4, count)
	return header


func _members(kind: int, minimum_width: int) -> int:
	if _word() != kind:
		_failed = true
		return 0
	return _count(minimum_width)


func _count(minimum_width: int) -> int:
	var count := _word() & COUNT_MASK
	if _failed or count * minimum_width > _binary.size() - _cursor:
		_failed = true
		return 0
	return count


func _word() -> int:
	if _cursor > _binary.size() - 4:
		_failed = true
		return 0
	var word := _binary.decode_u32(_cursor)
	_cursor += 4
	return word


func _value() -> Variant:
	var length := _value_length()
	if _failed:
		return null
	var value: Variant = _binary.decode_var(_cursor, false)
	_cursor += length
	return value


func _value_length() -> int:
	if _failed or _cursor > _binary.size() - 4:
		_failed = true
		return 0
	var length := _binary.decode_var_size(_cursor, false)
	if length < 4 or length > _binary.size() - _cursor:
		_failed = true
		return 0
	return length
