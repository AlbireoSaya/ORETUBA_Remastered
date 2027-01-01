extends SceneTree
## Exercise sealed history reads with deterministic synthetic rows, no user files.
const Parts := preload("res://formal/navigation_parts.gd")
const Rows := preload("res://formal/navigation_row_archive.gd")


func _initialize() -> void:
	if not _check_state_intern() or not _check_hits() or not _check_limits() or not _check_corruption() or not _check_eviction():
		printerr("History cache invariant failed")
		quit(1)
		return
	print("PASS history cache, live and imported IDs, byte and count limits, corrupt refill, FIFO eviction")
	if "--stress-history-cache" in OS.get_cmdline_user_args():
		if not _check_oversized_block() or not _check_bad_tail() or not _check_long_archive():
			printerr("History cache stress test failed")
			quit(1)
			return
		print("PASS history stress, 32 MiB block, 131072 IDs and 12288 repeated lookups per index")
	quit(0)


func _check_state_intern() -> bool:
	var pool := Parts.new()
	var bank := {}
	for i in 512:
		bank[str(i)] = true
	var trace := []
	for turn in 24:
		var current := bank.duplicate()
		current[str(turn)] = false
		if turn % 6 == 1:
			# Same count, changed insertion order.
			var saved: bool = current["0"]
			current.erase("0")
			current["0"] = saved
		elif turn % 6 == 2:
			current["child"] = [{"step": turn}]
		elif turn % 6 == 3:
			current["empty"] = {}
		if turn == 4:
			# A forced hint to the wrong record must not produce a hit.
			pool._flat_ids[hash([current, []])] = trace[0]
		var leaf := pool.intern(current)
		trace.append(leaf)
		var state := {"profile": {"bank": current, "other": bank.duplicate()}, "page": turn}
		var prior := var_to_bytes(state)
		var id := pool.intern_field("runtime.state", state)
		trace.append(id)
		# Include misses, repeated complete states and post-seal hits.
		for j in 3:
			if pool.intern_field("runtime.state", state) != id:
				return false
		if turn % 4 == 3 and not pool._seal_head():
			return false
		if pool.intern(current) != leaf or var_to_bytes(state) != prior:
			return false
		if current.has("empty"):
			current.empty.mutated = true
		if current.has("child"):
			current.child[0].step = -1
		current.clear()
		state.profile.other.clear()
		if var_to_bytes(pool.live_part(id, {})) != prior:
			return false
	var records: Variant = Parts.read_blocks(pool.export_blocks())
	if not records is Array:
		return false
	var context := HashingContext.new()
	context.start(HashingContext.HASH_SHA256)
	context.update(var_to_bytes([trace, records]))
	# Original 4.7.2 writer, covering absolute IDs and all decoded records.
	return pool._flat_ids.size() <= Parts.BANK_HINT_LIMIT and pool._memo_hits > 0 and records.size() == 77 \
		and context.finish().hex_encode() == "6c83d14ba82795d9717c57508e34f78867853aa5d85d3cdb3d640dc3fa710669"


func _check_eviction() -> bool:
	return _fifo(Rows._verified_blocks, Rows._remember_block, Rows.VERIFIED_BLOCK_LIMIT) \
		and _fifo(Parts._verified_blocks, Parts._remember_verified_block, Parts.VERIFIED_STRUCTURE_LIMIT)


func _fifo(pool: Dictionary, add: Callable, limit: int) -> bool:
	for i in limit:
		add.call(str(i))
	if pool.size() != limit or not pool.has("0"):
		return false
	# Repeating a hit must not advance the FIFO or evict another key.
	add.call("0")
	for i in 128:
		add.call(str(limit + i))
		if pool.size() != limit or pool.has(str(i)) or not pool.has(str(i + 1)) or not pool.has(str(limit + i)):
			return false
	return true


func _block(rows: Array) -> Dictionary:
	var raw := var_to_bytes(rows)
	return {"count":rows.size(), "decoded_bytes":raw.size(), "bytes":raw.compress(FileAccess.COMPRESSION_ZSTD)}


func _consistent(reader: Parts.PackedBlockSet) -> bool:
	var size := 0
	var retained := reader._last_rows.is_empty()
	for index: int in reader._cache:
		size += reader.blocks[index].decoded_bytes
		if is_same(reader._cache[index], reader._last_rows):
			retained = true
	return retained and reader._cache_bytes == size and size <= reader.CACHE_DECODED_BYTES \
		and reader._cache.size() <= reader.CACHE_BLOCKS and reader._matches.size() <= reader.RECENT_MATCHES


func _check_hits() -> bool:
	var live := Parts.new()
	# Unequal lengths exercise both sides of each block boundary. Exceed
	# the threshold for validating a restored prefix with several workers.
	var keys: Array[int] = []
	for b in 72:
		keys.append(live.size())
		for k in 1 + b % 4:
			var id := live.size()
			if live.intern({"id":id}) != id:
				return false
		if not live._seal_head():
			return false
	var archive: Dictionary = live.export_blocks()
	var reader := Parts.PackedBlockSet.new()
	if not reader.open(archive):
		return false
	var required := PackedByteArray()
	required.resize(reader.count)
	var scan := Parts.validate_history_blocks(reader, required, {}, true)
	if scan.is_empty():
		return false
	var restored := Parts.new()
	restored.adopt(reader, scan.buckets)
	for pool: Parts in [live, restored]:
		var prefix := pool._prefix
		for pass_index in 2:
			for i in 12:
				var id := keys[i]
				var supplied := {"id":id}
				if pool.intern(supplied) != id or not _consistent(prefix):
					return false
				supplied.id = -1
			# First pass over 12 blocks, then zero additional refills.
			if prefix._capacity_misses != 12 or prefix._matches.size() != 12:
				return false
		if prefix.matches_record(keys[0], [{"id":1}, []]) or prefix.matches_record(keys[11], [{"id":1}, []]):
			return false
		for i in range(12, keys.size()):
			var id := keys[i]
			if pool.intern({"id":id}) != id or not _consistent(prefix):
				return false
		if prefix._matches.size() != prefix.RECENT_MATCHES or prefix._matches.has(0):
			return false
		var new_id := pool.size()
		if pool.intern({"id":new_id}) != new_id or not pool._seal_head():
			return false
		for id in range(new_id, -1, -1):
			if prefix.record(id) != [{"id":id}, []] or pool.intern({"id":id}) != id or not _consistent(prefix):
				return false
		if prefix.record(-1) != null or prefix.record(pool.size()) != null:
			return false
		if prefix.matches_record(-1, []) or prefix.matches_record(pool.size(), []):
			return false
	return live.export_blocks() == restored.export_blocks()


func _check_limits() -> bool:
	var reader := Parts.PackedBlockSet.new()
	var big := [{"payload":"a".repeat(reader.MAX_MATCH_BYTES)}, []]
	var huge := [{"payload":"b".repeat(reader.MAX_PROBE_BLOCK_BYTES)}, []]
	var small := [{"id":1}, []]
	reader.append_block(_block([big]))
	reader.append_block(_block([small, huge]))
	for i in reader.CACHE_BLOCKS:
		reader.append_block(_block([[{"tag":i}, []]]))
	if not reader.matches_record(0, big) or not reader.matches_record(1, small) or not reader._matches.is_empty():
		return false
	if not _consistent(reader):
		return false
	# Fewer than eight blocks can still force byte-budget eviction.
	var heavy := Parts.PackedBlockSet.new()
	var batch := _block([huge, huge, huge])
	for i in 3:
		heavy.append_block(batch)
	for id in [0, 3, 6, 0]:
		if not heavy.matches_record(id, huge) or not _consistent(heavy) or not heavy._matches.is_empty():
			return false
	return heavy._cache.size() == 2 and heavy._capacity_misses == 2


func _check_corruption() -> bool:
	var reader := Parts.PackedBlockSet.new()
	for i in reader.CACHE_BLOCKS:
		reader.append_block(_block([[{"id":i}, []]]))
		if not reader.matches_record(i, [{"id":i}, []]):
			return false
	if not reader._matches.is_empty() or reader._capacity_misses != 0:
		return false
	# This is a valid compressed stream with an incorrect record count.
	# Force eviction of the block that the fast path was borrowing.
	if reader.record(0) != [{"id":0}, []]:
		return false
	var wrong := _block([[{"id":123}, []]])
	wrong.count = 2
	reader.append_block(wrong)
	if reader.record(reader.CACHE_BLOCKS) != null or not reader._last_rows.is_empty() or not _consistent(reader):
		return false
	if reader._cache.has(0) or reader.record(0) != [{"id":0}, []] or not _consistent(reader):
		return false
	var required := PackedByteArray()
	required.resize(reader.count)
	return Parts.validate_history_blocks(reader, required, {}, true).is_empty()


func _check_oversized_block() -> bool:
	# A single block may exceed the normal cache budget, up to the wire
	# format's hard limit. It must displace every other block and leave
	# no borrowed rows on the next refill.
	var payload := PackedByteArray()
	var overhead := var_to_bytes([[[payload]]]).size()
	if payload.resize(Parts.MAX_DECODED_BLOCK - overhead) != OK:
		return false
	payload[0] = 17
	payload[-1] = 41
	var large := _block([[[payload]]])
	if large.decoded_bytes != Parts.MAX_DECODED_BLOCK:
		return false
	var reader := Parts.PackedBlockSet.new()
	var small := [{"id":1}, []]
	reader.append_block(_block([small]))
	reader.append_block(large)
	if reader.record(0) != small or reader.record(1) != [[payload]]:
		return false
	if reader._cache.size() != 1 or reader._cache_bytes != Parts.MAX_DECODED_BLOCK:
		return false
	if not reader.matches_record(1, [[payload]]) or not reader._matches.is_empty():
		return false
	if reader.record(0) != small or reader._cache.has(1) or not _consistent(reader):
		return false
	var invalid := large.duplicate(false)
	invalid.decoded_bytes += 1
	return not Parts.PackedBlockSet.new().open({"schema":Parts.BLOCK_SCHEMA, "blocks":[invalid], "count":1})


func _check_bad_tail() -> bool:
	# A single unencodable part at the start of the second block must
	# leave an exact flat export, with no duplicated or skipped prefix.
	var pool := Parts.new()
	var oversized := PackedByteArray()
	if oversized.resize(Parts.MAX_DECODED_BLOCK) != OK:
		return false
	oversized[0] = 17
	oversized[-1] = 37
	for i in Parts.RECORDS_PER_BLOCK * 2 + 7:
		if pool.intern([oversized] if i == Parts.RECORDS_PER_BLOCK else {"id": i}) != i:
			return false
	var before := pool.records
	var all: Variant = pool.export_blocks()
	if not all is Array or all.size() != pool.size() or pool._prefix.count != Parts.RECORDS_PER_BLOCK \
			or all != before:
		return false
	for i in all.size():
		if all[i] != ([[oversized]] if i == Parts.RECORDS_PER_BLOCK else [{"id": i}, []]):
			return false
	return true


func _check_long_archive() -> bool:
	var live := Parts.new()
	for block in 128:
		for offset in Parts.RECORDS_PER_BLOCK:
			var id := block * Parts.RECORDS_PER_BLOCK + offset
			if live.intern({"id":id}) != id:
				return false
	# Leave every block in the open tail until the first export.
	var saved: Dictionary = live.export_blocks()
	if saved.blocks.size() != 128 or not live.records.is_empty():
		return false
	var reader := Parts.PackedBlockSet.new()
	if not reader.open(saved):
		return false
	var required := PackedByteArray()
	required.resize(reader.count)
	var validation := Parts.validate_history_blocks(reader, required, {}, true)
	if validation.is_empty() or reader.intern_index.size() != reader.count:
		return false
	var restored := Parts.new()
	restored.adopt(reader, validation.buckets)
	for pool: Parts in [live, restored]:
		# Building the live index can already read a sealed block to
		# disambiguate a hash collision. Count refills after warmup only.
		var warmed := 0
		for cycle in 1024:
			for i in 12:
				var id := i * 11 * Parts.RECORDS_PER_BLOCK + i
				if pool.intern({"id":id}) != id:
					return false
			if cycle == 0:
				warmed = pool._prefix._capacity_misses
		if warmed == 0 or pool._prefix._capacity_misses != warmed or not _consistent(pool._prefix):
			return false
		for id in range(pool.size() - 1, -1, -1):
			if pool.intern({"id":id}) != id:
				return false
		if not _consistent(pool._prefix) or pool.export_blocks() != saved:
			return false
	return true
