extends RefCounted
## A gallery can contain thousands of non-dialogue favorites. Probe the
## existing line indexes in small batches before scanning the whole log.
## Only the age-checked log provider can turn a candidate into a result.
const Lines := preload("res://formal/navigation_line_index.gd")
const BATCH := 128
const MAX_KEYS := 32768
const MAX_ROWS := 16384

# Null means the caller must scan the complete archive in its usual order.
var rows: Variant
var _lookup: Callable
var _keys: Array
var _next := 0
var _found := {}


static func needs_batches(marks: Dictionary) -> bool:
	return marks.size() > Lines.FAVORITE_LOOKUP_LIMIT and marks.size() <= MAX_KEYS


func _init(marks: Dictionary, lookup: Callable) -> void:
	_lookup = lookup
	_keys = marks.keys()


func advance(deadline_usec: int) -> bool:
	while _next < _keys.size():
		if Time.get_ticks_usec() >= deadline_usec:
			return false
		var batch := {}
		var end := mini(_next + BATCH, _keys.size())
		for i in range(_next, end):
			batch[_keys[i]] = true
		_next = end
		var positions: Variant = _lookup.call(batch)
		if positions == null or _found.size() + positions.size() > MAX_ROWS:
			# A heavily replayed line can overflow even a single batch.
			# Discard all partial results, including those from prior frames.
			_keys.clear()
			_found.clear()
			return true
		for index: int in positions:
			_found[index] = true
	if not _keys.is_empty():
		rows = PackedInt32Array(_found.keys())
		rows.sort()
		_keys.clear()
		_found.clear()
	return true
