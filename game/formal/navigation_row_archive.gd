extends RefCounted

const SCHEMA := "formal-navigation-row-blocks/1"
const RECORDS_PER_BLOCK := 128
const TARGET_BLOCK_BYTES := 1024 * 1024
const MAX_DECODED_BYTES := 768 * 1024 * 1024

const VERIFIED_BLOCK_LIMIT := 2048
const LEGACY_HINT_BLOCK_LIMIT := 512
const LEGACY_HINT_PACKED_LIMIT := 16 * 1024 * 1024
const LEGACY_HINT_BLOCK_PACKED_LIMIT := TARGET_BLOCK_BYTES + 64 * 1024
static var _verified_blocks: Dictionary = {}
static var _verified_blocks_mutex := Mutex.new()

var _blocks: Array[Dictionary] = []
var _ends := PackedInt32Array()
var _sealed := 0
var _tail: Array[Dictionary] = []
var _tail_wire := array_header()
var _cached_index := -1
var _cached_rows: Array = []
var _remember_verified_rows := false


static func open(value: Variant, remember_verified_rows := false):
	var archive := new()
	archive._remember_verified_rows = remember_verified_rows
	if value is Array:
		for row: Variant in value:
			if not row is Dictionary or not archive.append(row):
				return null
		# Earlier blocks already own their encoded bytes. Detach just the
		# open tail so editing the old save cannot change validated rows.
		archive._tail = archive._tail.duplicate(true)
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
		var owned: Dictionary = block.duplicate(false)
		owned.bytes = block.bytes.duplicate()
		archive._add_block(owned)
	return archive if archive.size() == value.count else null


static func fully_decodable(value: Variant) -> bool:
	if not value is Dictionary:
		return false
	var archive: RefCounted = open(value)
	if archive == null:
		return false
	for index in archive._blocks.size():
		var block: Dictionary = archive._blocks[index]
		var key := _block_key(block.count, block.decoded_bytes, block.bytes)
		if key.is_empty():
			return false
		if _is_verified_block(key):
			continue
		if not archive._load(index):
			return false
		_remember_block(key)
	return true


static func _block_key(count: int, decoded_bytes: int, packed: PackedByteArray) -> String:
	var hash := HashingContext.new()
	if hash.start(HashingContext.HASH_SHA256) != OK or hash.update(packed) != OK:
		return ""
	var digest := hash.finish()
	return "%d:%d:%s" % [count, decoded_bytes, digest.hex_encode()] if digest.size() == 32 else ""


static func _is_verified_block(key: String) -> bool:
	_verified_blocks_mutex.lock()
	var verified := _verified_blocks.has(key)
	_verified_blocks_mutex.unlock()
	return verified


static func _remember_block(key: String) -> void:
	_verified_blocks_mutex.lock()
	if not _verified_blocks.has(key):
		if _verified_blocks.size() == VERIFIED_BLOCK_LIMIT:
			# Every entry is true. Find the oldest without allocating all keys
			# under the shared lock on each eviction.
			_verified_blocks.erase(_verified_blocks.find_key(true))
		_verified_blocks[key] = true
	_verified_blocks_mutex.unlock()


func size() -> int:
	return _sealed + _tail.size()


func sealed_block_ends() -> PackedInt32Array:
	return _ends.duplicate()


func sealed_blocks() -> Array[Dictionary]:
	return _blocks.duplicate(true)


func legacy_block_hints() -> Array:
	var hints: Array[Dictionary] = []
	var packed_bytes := 0
	for index in mini(_blocks.size(), LEGACY_HINT_BLOCK_LIMIT):
		var block := _blocks[index]
		var packed: PackedByteArray = block.bytes
		if (block.decoded_bytes > TARGET_BLOCK_BYTES or packed.size() > LEGACY_HINT_BLOCK_PACKED_LIMIT
				or packed.size() > LEGACY_HINT_PACKED_LIMIT - packed_bytes):
			break
		var hint := {"count": block.count, "decoded_bytes": block.decoded_bytes, "bytes": packed.duplicate()}
		hint.make_read_only()
		hints.append(hint)
		packed_bytes += packed.size()
	hints.make_read_only()
	return hints


func legacy_block_layout() -> PackedInt32Array:
	# Storage binds this layout to the source whose legacy parser produced it.
	return layout_for_blocks(_blocks) if _tail.is_empty() else PackedInt32Array()


static func layout_for_blocks(blocks: Array) -> PackedInt32Array:
	var layout := PackedInt32Array()
	if blocks.size() > LEGACY_HINT_BLOCK_LIMIT:
		return layout
	for block: Dictionary in blocks:
		if not valid_legacy_block_size(block.count, block.decoded_bytes):
			return PackedInt32Array()
		layout.append(block.count)
		layout.append(block.decoded_bytes)
	return layout


static func valid_legacy_block_size(count: int, decoded_bytes: int) -> bool:
	return count >= 1 and count <= RECORDS_PER_BLOCK and decoded_bytes >= 8 + 8 * count and decoded_bytes <= TARGET_BLOCK_BYTES


static func match_legacy_block(value: Variant, raw: PackedByteArray, count: int) -> Dictionary:
	if (not value is Dictionary or raw.size() > TARGET_BLOCK_BYTES or not value.get("count") is int
			or value.count != count or not value.get("decoded_bytes") is int or value.decoded_bytes != raw.size()
			or not value.get("bytes") is PackedByteArray):
		return {}
	var packed: PackedByteArray = value.bytes
	if packed.is_empty() or packed.size() > LEGACY_HINT_BLOCK_PACKED_LIMIT:
		return {}
	var decoded := packed.decompress(raw.size(), FileAccess.COMPRESSION_ZSTD)
	if decoded != raw:
		return {}
	return {"count": count, "decoded_bytes": raw.size(), "bytes": packed.duplicate()}


func matches_sealed_prefix(admitted: Array) -> bool:
	if not _tail.is_empty() or _blocks.is_empty() or _blocks.size() > admitted.size():
		return false
	for index in _blocks.size():
		var block := _blocks[index]
		var prior: Dictionary = admitted[index]
		if block.count != prior.count or block.decoded_bytes != prior.decoded_bytes or block.bytes != prior.bytes:
			return false
	return true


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
	var result := sealed_blocks()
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


func finish_verification() -> void:
	_remember_verified_rows = false
	clear_cache()


func clear_cache() -> void:
	_cached_rows = []
	_cached_index = -1


func _load(index: int) -> bool:
	if _cached_index == index:
		return true
	clear_cache()
	var block := _blocks[index]
	var packed: PackedByteArray = block.bytes
	var decoded_bytes: int = block.decoded_bytes
	var count: int = block.count
	var raw := packed.decompress(decoded_bytes, FileAccess.COMPRESSION_ZSTD)
	if raw.size() != decoded_bytes:
		return false
	var rows: Variant = bytes_to_var(raw)
	if not rows is Array or rows.size() != count:
		return false
	for value: Variant in rows:
		if not value is Dictionary:
			return false
	if _remember_verified_rows:
		var key := _block_key(count, decoded_bytes, packed)
		if not key.is_empty():
			_remember_block(key)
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
