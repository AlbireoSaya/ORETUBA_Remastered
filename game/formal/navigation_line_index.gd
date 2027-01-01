extends RefCounted
## Derived only from admitted rows. A prepared archive hands over its
## index with the rows. No index data is serialized into player progress.

# Large collections use the incremental scan to keep synchronous work on
# the UI thread bounded, even if a single favorite was visited many times.
const FAVORITE_LOOKUP_LIMIT := 512

var _last_node := ""
var _last_by_node := {}
var _steps := {}
var _np_by_epoch := {}


func add(row: Dictionary, index: int) -> void:
	var node: String = row.node_id
	_last_node = node
	_last_by_node[node] = index
	if not _steps.has(node):
		_steps[node] = {}
	var steps: Dictionary = _steps[node]
	# Most lines have one visit. Allocate a packed list only on a replay.
	var previous: Variant = steps.get(row.step)
	if previous == null:
		steps[row.step] = index
	elif previous is int:
		steps[row.step] = PackedInt32Array([previous, index])
	else:
		previous.append(index)
	if node.begins_with("NP:"):
		# The credits driver counts NP pages within the current epoch.
		var key := identity(row.id)
		if key.is_empty() or not key[0] is String or key[2] != node or key[3] != row.step:
			return
		var pages: Dictionary = _np_by_epoch.get_or_add(key[0], {})
		pages[row.id] = pages.size()


func np_page_index(epoch: String, id: String) -> int:
	return _np_by_epoch.get(epoch, {}).get(id, -1)


func has_step(node: String, step: String) -> bool:
	return _steps.get(node, {}).has(step)


func last_index(node: String) -> int:
	return _last_by_node.get(node, -1)


func latest(candidates: Dictionary) -> String:
	if candidates.has(_last_node):
		return _last_node
	var newest := -1
	var result := ""
	for node: String in candidates:
		var index: int = _last_by_node.get(node, -1)
		if index > newest:
			newest = index
			result = node
	return result


func positions(node: String, step: String) -> PackedInt32Array:
	var found: Variant = _steps.get(node, {}).get(step)
	if found == null:
		return PackedInt32Array()
	return PackedInt32Array([found]) if found is int else found.duplicate()


# A favorite identifies a script line. Offer all visits in archive order
# so the gallery can fall back to an older voiced visit. The caller still
# verifies product, manuscript, age gate and voice before showing a row.
func favorite_positions(marks: Dictionary) -> Variant:
	if marks.size() > FAVORITE_LOOKUP_LIMIT:
		return null
	var matches := {}
	for mark: Variant in marks:
		if not mark is String or not mark.begins_with("["):
			continue
		var fields := identity(mark)
		if fields.is_empty() or not fields[1] is String or not fields[2] is String or not fields[3] is String:
			continue
		var visits := positions(fields[1] + ":" + fields[2], fields[3])
		if visits.size() + matches.size() > FAVORITE_LOOKUP_LIMIT:
			return null
		for index in visits:
			matches[index] = true
	var result := PackedInt32Array(matches.keys())
	result.sort()
	return result


static func identity(id: String) -> Array:
	# Old row IDs can be opaque. Decline them quietly when an action
	# specifically requires an exact four-field identity.
	var parser := JSON.new()
	if parser.parse(id) != OK or not parser.data is Array or parser.data.size() != 4:
		return []
	return parser.data
