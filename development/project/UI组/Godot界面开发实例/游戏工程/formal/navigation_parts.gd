extends RefCounted

# A sealed prefix keeps the validated wire records compressed. The open tail
# owns newly interned records, and both use the same absolute part IDs.
var records: Array = []
var _buckets: Dictionary = {}
var _prefix := PackedBlockSet.new()

const BLOCK_SCHEMA := "formal-navigation-parts-blocks/1"
const RECORDS_PER_BLOCK := 1024
const MAX_DECODED_BLOCK := 32 * 1024 * 1024


class PackedBlockSet:
	const CACHE_BLOCKS := 8
	const CACHE_DECODED_BYTES := 8 * 1024 * 1024
	var blocks: Array = []
	var _ends: Array[int] = []
	var _cache: Dictionary = {}
	var _cache_bytes := 0
	var count := 0

	func open(input: Dictionary) -> bool:
		if input.get("schema") != BLOCK_SCHEMA or not input.get("count") is int \
				or input.count < 0 or not input.get("blocks") is Array:
			return false
		for block: Variant in input.blocks:
			if not block is Dictionary or not block.get("count") is int \
					or block.count < 1 or block.count > RECORDS_PER_BLOCK \
					or not block.get("decoded_bytes") is int or block.decoded_bytes < 1 \
					or block.decoded_bytes > MAX_DECODED_BLOCK or not block.get("bytes") is PackedByteArray:
				return false
			append_block(block)
		return count == input.count


	func append_block(block: Dictionary) -> void:
		blocks.append(block)
		count += block.count
		_ends.append(count)

	func decode(block_index: int) -> Variant:
		var block: Dictionary = blocks[block_index]
		var raw: PackedByteArray = block.bytes.decompress(block.decoded_bytes, FileAccess.COMPRESSION_ZSTD)
		if raw.size() != block.decoded_bytes:
			return null
		var rows: Variant = bytes_to_var(raw)
		return rows if rows is Array and rows.size() == block.count else null

	func record(index: int) -> Variant:
		if index < 0 or index >= count:
			return null
		var block_index := _ends.bsearch(index + 1)
		if not _cache.has(block_index):
			var decoded_bytes: int = blocks[block_index].decoded_bytes
			while not _cache.is_empty() and (_cache.size() >= CACHE_BLOCKS or _cache_bytes + decoded_bytes > CACHE_DECODED_BYTES):
				var oldest: int = _cache.keys()[0]
				_cache_bytes -= blocks[oldest].decoded_bytes
				_cache.erase(oldest)
			var loaded: Variant = decode(block_index)
			if not loaded is Array:
				return null
			_cache[block_index] = loaded
			_cache_bytes += decoded_bytes
		var rows: Array = _cache[block_index]
		return rows[index - (_ends[block_index - 1] if block_index > 0 else 0)]


func size() -> int:
	return _prefix.count + records.size()


func intern(value: Variant) -> int:
	if not value is Dictionary or value.is_typed():
		return _insert([value])
	var stored: Dictionary = value.duplicate(false)
	var children := []
	for key: Variant in value:
		var child: Variant = value[key]
		if (child is Dictionary or child is Array) and not child.is_empty():
			stored[key] = intern(child)
			children.append(key)
	return _insert([stored, children])


func _record(index: int) -> Array:
	return _prefix.record(index) if index < _prefix.count else records[index - _prefix.count]


static func _add_index(buckets: Dictionary, fingerprint: int, index: int) -> void:
	var prior: Variant = buckets.get(fingerprint)
	if prior == null:
		buckets[fingerprint] = index
	elif prior is int:
		buckets[fingerprint] = [prior, index]
	else:
		prior.append(index)


func _insert(record: Array) -> int:
	var fingerprint := hash(record)
	var matches: Variant = _buckets.get(fingerprint)
	if matches is int:
		if _record(matches) == record:
			return matches
	elif matches is Array:
		for index: int in matches:
			if _record(index) == record:
				return index
	var index := size()
	records.append(record.duplicate(true))
	_add_index(_buckets, fingerprint, index)
	return index


static func _valid_record(record: Variant, index: int) -> bool:
	if not record is Array or record.size() < 1 or record.size() > 2:
		return false
	if record.size() == 1:
		return record[0] is Array or (record[0] is Dictionary and record[0].is_typed())
	var value: Variant = record[0]
	var keys: Variant = record[1]
	if not value is Dictionary or value.is_typed() or not keys is Array:
		return false
	var seen := {}
	for key: Variant in keys:
		var child: Variant = value.get(key)
		if not child is int or child < 0 or child >= index or seen.has(key):
			return false
		seen[key] = true
	return true


static func validate(input: Array) -> bool:
	for index: int in input.size():
		if not _valid_record(input[index], index):
			return false
	return true


static func validate_blocks(input: Dictionary, events: Dictionary, build_index: bool) -> Dictionary:
	var reader := PackedBlockSet.new()
	if not reader.open(input):
		return {}
	var values := []
	values.resize(reader.count)
	var buckets := {}
	var next := 0
	const DICT := {}
	const LIST := []
	for block_index: int in reader.blocks.size():
		var block: Variant = reader.decode(block_index)
		if not block is Array:
			return {}
		for row: Variant in block:
			if not _valid_record(row, next):
				return {}
			var value: Variant = row[0]
			if events.has(next) and value is Dictionary:
				values[next] = {"kind": value.get("kind"), "text": value.get("text")}
			else:
				values[next] = DICT if value is Dictionary else LIST
			if build_index:
				_add_index(buckets, hash(row), next)
			next += 1
	return {"reader": reader, "values": values, "buckets": buckets}


static func expand(input: Array) -> Array:
	var values := []
	for record: Array in input:
		if record.size() == 1:
			values.append(record[0])
			continue
		var value: Dictionary = record[0].duplicate(false)
		for key: Variant in record[1]:
			value[key] = values[value[key]]
		values.append(value)
	return values


static func part(input: Variant, index: int, cache: Dictionary) -> Variant:
	if input is PackedBlockSet:
		return _expand_part(input.record, index, cache)
	if not input is Array:
		return null
	var lookup := func(id: int) -> Variant: return input[id] if id >= 0 and id < input.size() else null
	return _expand_part(lookup, index, cache)


func live_part(index: int, cache: Dictionary) -> Variant:
	return _expand_part(_record, index, cache) if index >= 0 and index < size() else null


static func _expand_part(lookup: Callable, index: int, cache: Dictionary) -> Variant:
	if cache.has(index):
		return cache[index]
	var record: Variant = lookup.call(index)
	if not record is Array:
		return null
	var value: Variant = record[0]
	if record.size() == 2:
		value = value.duplicate(false)
		for key: Variant in record[1]:
			value[key] = _expand_part(lookup, value[key], cache)
	cache[index] = value
	return value


func adopt(reader: PackedBlockSet, buckets: Dictionary) -> void:
	assert(size() == 0)
	_prefix = reader
	_buckets = buckets


func merge(input: Variant) -> PackedInt32Array:
	var ids := PackedInt32Array()
	var index := 0
	if input is PackedBlockSet:
		ids.resize(input.count)
		for block_index: int in input.blocks.size():
			var block: Array = input.decode(block_index)
			for record: Array in block:
				_merge_record(record, ids, index)
				index += 1
			# Re-encode only the new portion of this source block. Previously
			# merged parts stay compressed even when the destination is live.
			while not records.is_empty():
				if not _seal_head():
					break
	else:
		ids.resize(input.size())
		for record: Array in input:
			_merge_record(record, ids, index)
			index += 1
	return ids


func _merge_record(record: Array, ids: PackedInt32Array, index: int) -> void:
	if record.size() == 1:
		ids[index] = _insert(record)
		return
	var value: Dictionary = record[0].duplicate(false)
	var keys: Array = record[1]
	for key: Variant in keys:
		value[key] = ids[value[key]]
	ids[index] = _insert([value, keys])


func export_blocks() -> Variant:
	while records.size() >= RECORDS_PER_BLOCK:
		if not _seal_head():
			return _all_records()
	var tail := {}
	while not records.is_empty():
		tail = _write_block(records.size())
		if not tail.is_empty():
			break
		if not _seal_head():
			return _all_records()
	var blocks := _prefix.blocks.duplicate(true)
	if not tail.is_empty():
		blocks.append(tail)
	return {"schema": BLOCK_SCHEMA, "count": size(), "blocks": blocks}


func _all_records() -> Array:
	var all := []
	for block_index: int in _prefix.blocks.size():
		all.append_array(_prefix.decode(block_index))
	all.append_array(records.duplicate(true))
	return all


func _seal_head() -> bool:
	var count := mini(records.size(), RECORDS_PER_BLOCK)
	while count > 0:
		var block := _write_block(count)
		if not block.is_empty():
			_prefix.append_block(block)
			records = records.slice(count)
			return true
		count = count >> 1
	return false


func _write_block(count: int) -> Dictionary:
	var raw := var_to_bytes(records.slice(0, count))
	if raw.is_empty() or raw.size() > MAX_DECODED_BLOCK:
		return {}
	var encoded := raw.compress(FileAccess.COMPRESSION_ZSTD)
	if encoded.is_empty():
		return {}
	return {"count": count, "decoded_bytes": raw.size(), "bytes": encoded}


static func read_blocks(input: Variant) -> Variant:
	if input is Array:
		return input
	if not input is Dictionary:
		return null
	var reader := PackedBlockSet.new()
	if not reader.open(input):
		return null
	var restored := []
	for block_index: int in reader.blocks.size():
		var rows: Variant = reader.decode(block_index)
		if not rows is Array:
			return null
		restored.append_array(rows)
	return restored


static func shallow_values(input: Array) -> Array:
	var outer := []
	for record: Array in input:
		outer.append(record[0])
	return outer

