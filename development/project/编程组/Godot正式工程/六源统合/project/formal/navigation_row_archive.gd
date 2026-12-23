extends RefCounted

const SCHEMA := "formal-navigation-row-blocks/1"
const RECORDS_PER_BLOCK := 128
const TARGET_BLOCK_BYTES := 1024 * 1024
const MAX_DECODED_BYTES := 768 * 1024 * 1024

const VERIFIED_BLOCK_LIMIT := 2048
static var _verified_blocks: Dictionary = {}

var _blocks: Array[Dictionary] = []
var _ends := PackedInt32Array()
var _sealed := 0
var _tail: Array[Dictionary] = []
var _tail_wire := array_header()
var _cached_index := -1
var _cached_rows: Array = []


static func open(value: Variant):
	var archive := new()
	if value is Array:
		for row: Variant in value:
			if not row is Dictionary or not archive.append(row):
				return null
		return archive
	if not value is Dictionary or value.get("schema") != SCHEMA or not value.get("count") is int \
			or value.count < 0 or value.count > 0x7fffffff or not value.get("blocks") is Array:
		return null
	for block: Variant in value.blocks:
		if not block is Dictionary or not block.get("count") is int or block.count < 1 \
				or block.count > RECORDS_PER_BLOCK or not block.get("decoded_bytes") is int \
				or block.decoded_bytes < 8 or block.decoded_bytes > MAX_DECODED_BYTES \
				or not block.get("bytes") is PackedByteArray or block.bytes.is_empty() \
				or archive._sealed > value.count - block.count:
			return null
		archive._add_block(block)
	return archive if archive.size() == value.count else null


static func fully_decodable(value: Variant) -> bool:
	if not value is Dictionary:
		return false
	var archive: RefCounted = open(value)
	if archive == null:
		return false
	for index in archive._blocks.size():
		var block: Dictionary = archive._blocks[index]
		var hash := HashingContext.new()
		if hash.start(HashingContext.HASH_SHA256) != OK or hash.update(block.bytes) != OK:
			return false
		var digest := hash.finish()
		if digest.size() != 32:
			return false
		var key := "%d:%d:%s" % [block.count, block.decoded_bytes, digest.hex_encode()]
		if _verified_blocks.has(key):
			continue
		if not archive._load(index):
			return false
		if _verified_blocks.size() == VERIFIED_BLOCK_LIMIT:
			_verified_blocks.erase(_verified_blocks.keys()[0])
		_verified_blocks[key] = true
	return true


func size() -> int:
	return _sealed + _tail.size()


func row(index: int) -> Dictionary:
	if index < 0 or index >= size():
		return {}
	if index >= _sealed:
		return _tail[index - _sealed]
	var block := _ends.bsearch(index + 1)
	if not _load(block):
		return {}
	return _cached_rows[index - (_ends[block - 1] if block > 0 else 0)]


func append(value: Dictionary) -> bool:
	var encoded := var_to_bytes(value)
	if encoded.is_empty() or encoded.size() > MAX_DECODED_BYTES - 8:
		return false
	if not _tail.is_empty() and (_tail.size() >= RECORDS_PER_BLOCK
			or _tail_wire.size() + encoded.size() > TARGET_BLOCK_BYTES):
		var block := encode_block(_tail_wire, _tail.size())
		if block.is_empty():
			return false
		_add_block(block)
		_tail.clear()
		_tail_wire = array_header()
	_tail.append(value)
	_tail_wire.append_array(encoded)
	return true


func replace_row(index: int, value: Dictionary) -> bool:
	if index < 0 or index >= size():
		return false
	if index >= _sealed:
		var replacement := _tail.duplicate(false)
		replacement[index - _sealed] = value
		var encoded := _wire_for(replacement)
		if encoded.is_empty():
			return false
		_tail = replacement
		_tail_wire = encoded
		return true
	var block := _ends.bsearch(index + 1)
	if not _load(block):
		return false
	var replacement := _cached_rows.duplicate(false)
	replacement[index - (_ends[block - 1] if block > 0 else 0)] = value
	var encoded := _wire_for(replacement)
	var updated := encode_block(encoded, replacement.size())
	if updated.is_empty():
		return false
	_blocks[block] = updated
	_cached_rows = replacement
	return true


func for_storage() -> Variant:
	var result := _blocks.duplicate(false)
	if not _tail.is_empty():
		var block := encode_block(_tail_wire, _tail.size())
		if block.is_empty():
			return null
		result.append(block)
	return {"schema": SCHEMA, "count": size(), "blocks": result}


func materialize() -> Array[Dictionary]:
	var rows: Array[Dictionary] = []
	for index in size():
		rows.append(row(index).duplicate(true))
	return rows


func clear_cache() -> void:
	_cached_rows = []
	_cached_index = -1


func _load(index: int) -> bool:
	if _cached_index == index:
		return true
	clear_cache()
	var block := _blocks[index]
	var raw: PackedByteArray = block.bytes.decompress(block.decoded_bytes, FileAccess.COMPRESSION_ZSTD)
	if raw.size() != block.decoded_bytes:
		return false
	var rows: Variant = bytes_to_var(raw)
	if not rows is Array or rows.size() != block.count:
		return false
	for value: Variant in rows:
		if not value is Dictionary:
			return false
	_cached_index = index
	_cached_rows = rows
	return true


func _add_block(block: Dictionary) -> void:
	_blocks.append(block)
	_sealed += block.count
	_ends.append(_sealed)


static func array_header() -> PackedByteArray:
	var raw := PackedByteArray()
	raw.resize(8)
	raw.encode_u32(0, TYPE_ARRAY)
	return raw


static func _wire_for(values: Array) -> PackedByteArray:
	var raw := array_header()
	for value: Dictionary in values:
		var encoded := var_to_bytes(value)
		if encoded.is_empty() or encoded.size() > MAX_DECODED_BYTES - raw.size():
			return PackedByteArray()
		raw.append_array(encoded)
	return raw


static func encode_block(raw: PackedByteArray, count: int) -> Dictionary:
	if raw.size() < 8 or count < 1:
		return {}
	raw.encode_u32(4, count)
	var packed := raw.compress(FileAccess.COMPRESSION_ZSTD)
	return {"count": count, "decoded_bytes": raw.size(), "bytes": packed} if not packed.is_empty() else {}
