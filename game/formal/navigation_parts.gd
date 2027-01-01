extends RefCounted

# A sealed prefix keeps the validated wire records compressed. The open tail
# owns newly interned records, and both use the same absolute part IDs.
var records: Array = []
var _buckets: Dictionary = {}
var _prefix := PackedBlockSet.new()

const BLOCK_SCHEMA := "formal-navigation-parts-blocks/1"
const RECORDS_PER_BLOCK := 1024
const MAX_DECODED_BLOCK := 32 * 1024 * 1024
const REQUIRED_DICTIONARY := 1
const REQUIRED_ARRAY := 2
const REQUIRED_LINE := 4
const PARALLEL_MIN_BLOCKS := 64
const PARALLEL_MAX_WORKERS := 4
const PARALLEL_BATCH_BLOCKS := 32
const PARALLEL_BLOCK_LIMIT := 4 * 1024 * 1024
const VERIFIED_STRUCTURE_LIMIT := 4096
static var _verified_blocks: Dictionary = {}
static var _verified_blocks_mutex := Mutex.new()


class PackedBlockSet:
	const CACHE_BLOCKS := 8
	const CACHE_DECODED_BYTES := 8 * 1024 * 1024
	const RECENT_MATCHES := 32
	const MAX_MATCH_BYTES := 4096
	const MAX_PROBE_BLOCK_BYTES := 1024 * 1024
	var blocks: Array = []
	var _ends: Array[int] = []
	var _cache: Dictionary = {}
	var _cache_bytes := 0
	# Borrow the most recently accessed block from _cache. Consecutive
	# fields and lookups within that block need no search or dictionary.
	var _last_base := 0
	var _last_rows: Array = []
	var _capacity_misses := 0
	var _matches: Dictionary = {}
	var count := 0
	var verified_structure := false
	# Each sealed record keeps its 32-bit Variant hash and its original part ID.
	# Sorting also orders hash collisions by original ID, as in the live buckets.
	var intern_index := PackedInt64Array()

	func find_interned(fingerprint: int, value: Array) -> int:
		var first := fingerprint << 32
		for slot in range(intern_index.bsearch(first), intern_index.size()):
			var entry := intern_index[slot]
			if (entry & ~0xffffffff) != first:
				break
			var id := entry & 0xffffffff
			if matches_record(id, value):
				return id
		return -1

	# One new bookmark can reuse fields first seen in more than eight
	# different chapters. If the prefix cannot fit, keep small matches from
	# the first pass too, before the ninth block evicts the first one.
	# IDs in this sealed prefix are permanent. Always compare the complete
	# value, including on a hash collision, and never store a caller's value.
	func matches_record(index: int, value: Array) -> bool:
		if index >= _last_base and index < _last_base + _last_rows.size():
			return _last_rows[index - _last_base] == value
		if _matches.has(index):
			return _matches[index] == value
		var before := _capacity_misses
		var stored: Variant = record(index)
		if stored != value:
			return false
		if before == _capacity_misses or blocks[_ends.bsearch(index + 1)].decoded_bytes > MAX_PROBE_BLOCK_BYTES:
			return true
		# Bound the temporary allocation too. An individual record can be
		# almost as large as the archive's entire maximum decoded block.
		var bytes := var_to_bytes(stored)
		if not bytes.is_empty() and bytes.size() <= MAX_MATCH_BYTES:
			if _matches.size() >= RECENT_MATCHES:
				_matches.erase(_matches.keys()[0])
			_matches[index] = stored.duplicate(true)
		return true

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
			var owned: Dictionary = block.duplicate(false)
			owned.bytes = block.bytes.duplicate()
			append_block(owned)
		return count == input.count


	func verifies_input(input: Dictionary) -> bool:
		return (verified_structure and input.get("schema") == BLOCK_SCHEMA and input.get("count") == count
			and input.get("blocks") == blocks)

	func matches_block_prefix(admitted: Array) -> bool:
		if blocks.size() > admitted.size():
			return false
		for index in blocks.size():
			var block: Dictionary = blocks[index]
			var prior: Dictionary = admitted[index]
			if block.count != prior.count or block.decoded_bytes != prior.decoded_bytes or block.bytes != prior.bytes:
				return false
		return true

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
		if index >= _last_base and index < _last_base + _last_rows.size():
			return _last_rows[index - _last_base]
		var block_index := _ends.bsearch(index + 1)
		if not _cache.has(block_index):
			# Release the borrowed array before eviction, even if decode fails.
			_last_rows = []
			var decoded_bytes: int = blocks[block_index].decoded_bytes
			if blocks.size() > CACHE_BLOCKS or _cache_bytes + decoded_bytes > CACHE_DECODED_BYTES:
				_capacity_misses += 1
			while not _cache.is_empty() and (_cache.size() >= CACHE_BLOCKS or _cache_bytes + decoded_bytes > CACHE_DECODED_BYTES):
				var oldest: int = _cache.keys()[0]
				_cache_bytes -= blocks[oldest].decoded_bytes
				_cache.erase(oldest)
			var loaded: Variant = decode(block_index)
			if not loaded is Array:
				return null
			_cache[block_index] = loaded
			_cache_bytes += decoded_bytes
		_last_rows = _cache[block_index]
		_last_base = _ends[block_index - 1] if block_index > 0 else 0
		return _last_rows[index - _last_base]


func size() -> int:
	return _prefix.count + records.size()


# The history is append-only. IDs stay absolute when the open tail is
# sealed. No previous pool or caller-owned container is retained. Equality
# also checks the ordered wire bytes, including numeric types and key order.
var _recent_fields := {}
var _memo_hits := 0
var _last_state_hash: Variant

# A few large flag dictionaries can recur in thousands of otherwise
# different states. Remember only IDs of leaves we interned ourselves.
const LARGE_BANK := 128
const BANK_HINT_LIMIT := 16
var _flat_ids := {}


func intern_field(field: String, value: Variant) -> int:
	if field == "runtime.state":
		# Avoid serializing and retaining a deep copy of each state in a
		# run of changing pages. A hash can only rule out a memo hit.
		var fingerprint := hash(value)
		if fingerprint != _last_state_hash:
			_last_state_hash = fingerprint
			return intern(value)
		return _recent_id(&"state", value)
	return intern(value, &"stage" if field == "presentation.stage" else &"")


func _recent_id(slot:StringName,value:Variant)->int:
	if not value is Dictionary or value.is_typed() or value.is_empty():return intern(value)
	var wire:=var_to_bytes(value)
	if wire.is_empty() or wire.size()>131072:return intern(value)
	var last:Array=_recent_fields.get(slot,[])
	if not last.is_empty() and last[0]<size() and last[1]==wire and last[2]==value:
		_memo_hits+=1
		return last[0]
	var id:=intern(value)
	_recent_fields[slot]=[id,wire,value.duplicate(true)]
	return id


func intern(value: Variant, branch: StringName = &"") -> int:
	if not value is Dictionary or value.is_typed():
		return _insert([value])
	var large: bool = value.size() >= LARGE_BANK
	var fingerprint := 0
	if large:
		# Use exactly the record format and full equality check of _insert.
		# A different bank (even one with the same hash) takes the normal path.
		var direct := [value, []]
		fingerprint = hash(direct)
		var index: int = _flat_ids.get(fingerprint, -1)
		if index >= 0 and _matches_record(index, direct):
			return index
	# Only a parent needs a working copy for its child IDs. _insert
	# detaches a new record, and never retains the input on a match.
	var stored: Dictionary = value
	var children := []
	for key: Variant in value:
		var child: Variant = value[key]
		if (child is Dictionary or child is Array) and not child.is_empty():
			if children.is_empty():
				stored = value.duplicate(false)
			if branch==&"stage" and key is String and key=="ot_approx_stage":
				stored[key]=intern(child,&"approx")
			elif branch==&"approx" and key is String and key=="dynamic_selector":
				stored[key]=_recent_id(&"selector",child)
			else:
				stored[key]=intern(child)
			children.append(key)
	var id := _insert([stored, children])
	if large and children.is_empty():
		if _flat_ids.size() >= BANK_HINT_LIMIT:
			_flat_ids.erase(_flat_ids.keys()[0])
		_flat_ids[fingerprint] = id
	return id


func _record(index: int) -> Array:
	return _prefix.record(index) if index < _prefix.count else records[index - _prefix.count]


func _matches_record(index: int, value: Array) -> bool:
	return _prefix.matches_record(index, value) if index < _prefix.count else records[index - _prefix.count] == value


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
	if not _prefix.intern_index.is_empty():
		var sealed_match := _prefix.find_interned(fingerprint, record)
		if sealed_match >= 0:
			return sealed_match
	var matches: Variant = _buckets.get(fingerprint)
	if matches is int:
		if _matches_record(matches, record):
			return matches
	elif matches is Array:
		for index: int in matches:
			if _matches_record(index, record):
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


# This uses only the packed pool's own structure. Row and catalog obligations
# are part of History's separate prepared plan.
static func fully_decodable(input: Dictionary) -> bool:
	var reader := PackedBlockSet.new()
	if not reader.open(input):
		return false
	for index: int in reader.blocks.size():
		var key := _block_key(reader, index)
		if _has_verified_block(key):
			continue
		var records: Variant = reader.decode(index)
		if not records is Array:
			return false
		var start := reader._ends[index - 1] if index > 0 else 0
		for offset: int in records.size():
			if not _valid_record(records[offset], start + offset):
				return false
		_remember_verified_block(key)
	return true


static func _block_key(reader: PackedBlockSet, index: int) -> String:
	var block: Dictionary = reader.blocks[index]
	var start := reader._ends[index - 1] if index > 0 else 0
	var digest := HashingContext.new()
	if digest.start(HashingContext.HASH_SHA256) != OK or digest.update(block.bytes) != OK:
		return ""
	# Child links use the global IDs, so identical bytes at a different offset
	# must satisfy that offset's backwards-link bounds independently.
	return "%d:%d:%d:%s" % [start, block.count, block.decoded_bytes, digest.finish().hex_encode()]


static func _has_verified_block(key: String) -> bool:
	_verified_blocks_mutex.lock()
	var verified := _verified_blocks.has(key)
	_verified_blocks_mutex.unlock()
	return verified


static func _remember_verified_block(key: String) -> void:
	if key.is_empty():
		return
	_verified_blocks_mutex.lock()
	if not _verified_blocks.has(key):
		if _verified_blocks.size() == VERIFIED_STRUCTURE_LIMIT:
			# Every entry is true. Find the oldest without allocating all keys
			# under the shared lock on each eviction.
			_verified_blocks.erase(_verified_blocks.find_key(true))
		_verified_blocks[key] = true
	_verified_blocks_mutex.unlock()


static func validate_history_blocks(reader: PackedBlockSet, required_types: PackedByteArray,
		line_texts: Dictionary, build_index: bool, remember_structure := false) -> Dictionary:
	if required_types.size() != reader.count:
		return {}
	var buckets := {}
	# Keep the ordinary dictionary as a fallback if the packed allocation fails.
	var packed_index := build_index and reader.count <= 0x7fffffff and reader.intern_index.resize(reader.count) == OK
	var workers := _validation_workers(reader) if packed_index else 0
	if workers > 0:
		if not _validate_parallel(reader, required_types, line_texts, workers):
			return {}
	else:
		var start := 0
		for block_index in reader.blocks.size():
			var tags: Variant = _validate_history_block(reader, block_index, required_types, line_texts, build_index, packed_index)
			if tags == null:
				return {}
			if packed_index:
				for offset in tags.size():
					reader.intern_index[start + offset] = tags[offset]
			else:
				for offset in tags.size():
					_add_index(buckets, tags[offset], start + offset)
			start = reader._ends[block_index]
	if packed_index:
		reader.intern_index.sort()
	reader.verified_structure = true
	if remember_structure:
		for index: int in reader.blocks.size():
			_remember_verified_block(_block_key(reader, index))
	return {"buckets": buckets}


static func _validation_workers(reader: PackedBlockSet) -> int:
	if (OS.has_feature("nothreads") or WorkerThreadPool.get_caller_task_id() >= 0
			or WorkerThreadPool.get_caller_group_id() >= 0 or reader.blocks.size() < PARALLEL_MIN_BLOCKS):
		return 0
	var workers := mini(PARALLEL_MAX_WORKERS, OS.get_processor_count())
	var configured := int(ProjectSettings.get_setting("threading/worker_pool/max_threads", -1))
	if configured >= 0:
		workers = mini(workers, configured)
	if workers < 2:
		return 0
	for block: Dictionary in reader.blocks:
		if block.decoded_bytes > PARALLEL_BLOCK_LIMIT:
			return 0
	return workers


static func _validate_parallel(reader: PackedBlockSet, required_types: PackedByteArray,
		line_texts: Dictionary, workers: int) -> bool:
	var next := 0
	for first in range(0, reader.blocks.size(), PARALLEL_BATCH_BLOCKS):
		var batch_count := mini(PARALLEL_BATCH_BLOCKS, reader.blocks.size() - first)
		# Each task uses one decoded block and a separate output slot. Only the
		# joining thread writes to the sealed index.
		var results: Array = []
		results.resize(batch_count)
		var task := _validate_history_block_task.bind(reader, first, required_types, line_texts, results)
		var group := WorkerThreadPool.add_group_task(task, batch_count, workers)
		WorkerThreadPool.wait_for_group_task_completion(group)
		for tags: Variant in results:
			if tags == null:
				return false
			for tag: int in tags:
				reader.intern_index[next] = tag
				next += 1
	return next == reader.count


static func _validate_history_block_task(offset: int, reader: PackedBlockSet, first: int,
		required_types: PackedByteArray, line_texts: Dictionary, results: Array) -> void:
	results[offset] = _validate_history_block(reader, first + offset, required_types, line_texts, true, true)


static func _validate_history_block(reader: PackedBlockSet, block_index: int,
		required_types: PackedByteArray, line_texts: Dictionary, build_index: bool, packed_index: bool) -> Variant:
	var block: Variant = reader.decode(block_index)
	if not block is Array:
		return null
	var start: int = reader._ends[block_index - 1] if block_index > 0 else 0
	var tags := PackedInt64Array()
	if build_index:
		tags.resize(block.size())
	for offset: int in block.size():
		var index := start + offset
		var record: Variant = block[offset]
		if not _valid_record(record, index):
			return null
		var required := required_types[index]
		var value: Variant = record[0]
		if ((required & REQUIRED_ARRAY) != 0 and not value is Array) \
				or ((required & REQUIRED_DICTIONARY) != 0 and not value is Dictionary):
			return null
		if (required & REQUIRED_LINE) != 0 and (not value is Dictionary \
				or value.get("kind") != "line" or value.get("text") != line_texts[index]):
			return null
		if build_index:
			var fingerprint := hash(record)
			tags[offset] = (fingerprint << 32) | index if packed_index else fingerprint
	return tags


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


# Read one field without expanding unrelated branches of the same
# bookmark. The lookup is private to read-only derived views.
func live_field(index: int, field: String) -> Variant:
	if index < 0 or index >= size():
		return null
	var record: Variant = _record(index)
	if not record is Array or record.is_empty() or not record[0] is Dictionary:
		return null
	var value: Variant = record[0].get(field)
	if record.size() == 2 and record[1].has(field):
		return live_part(value, {}) if value is int and value >= 0 and value < index else null
	return value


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
				if not _seal_head(true):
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
		if not _seal_head(true):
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


func _seal_head(batch := false) -> bool:
	# Keep the same per-block split and release each encoded group
	# immediately. A long export copies the reference array only once.
	batch = batch and records.size() >= 2 * RECORDS_PER_BLOCK
	if batch:
		records = records.duplicate(false)
	var first := 0
	var count := mini(records.size(), RECORDS_PER_BLOCK)
	while count > 0:
		var block := _write_block(count, first)
		if block.is_empty():
			count = count >> 1
			continue
		_prefix.append_block(block)
		first += count
		if not batch or records.size() - first < RECORDS_PER_BLOCK:
			break
		for index in range(first - count, first):
			records[index] = null
		count = RECORDS_PER_BLOCK
	if first > 0:
		# Even on failure the earlier blocks have joined the sealed prefix.
		records = records.slice(first)
	return count > 0


func _write_block(count: int, first := 0) -> Dictionary:
	var raw := var_to_bytes(records if count == records.size() else records.slice(first, first + count))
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

