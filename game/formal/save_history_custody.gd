extends RefCounted

## Current-writer layout only. The usual decoder owns all other wire layouts.
const PROFILE := "wingless-formal-profile/1"
const SLOT := "wingless-formal-slot/1"
const HISTORY := "formal-navigation-history/3"
const ROW_HISTORY := "formal-navigation-history/4"
const PREFIX_LIMIT := 4 * 1024 * 1024
const CHUNK_SIZE := 1024 * 1024

var _prefix: PackedByteArray
var _position := 0
var _valid := true


static func inspect(binary: PackedByteArray, is_profile: bool, expected: Dictionary = {}) -> Dictionary:
	var reader := new()
	reader._prefix = binary.slice(0, mini(PREFIX_LIMIT, binary.size()))
	var count := 3 if is_profile else 4
	var schema := PROFILE if is_profile else SLOT
	if reader._word() != TYPE_DICTIONARY or reader._word() != count \
			or reader._next() != "schema" or reader._next() != schema:
		return {}
	var bookmark: Dictionary
	if not is_profile:
		if reader._next() != "bookmark":
			return {}
		var value: Variant = reader._next()
		if not value is Dictionary:
			return {}
		bookmark = value
	var offset := reader._position
	if reader._next() != "history" or not reader._valid:
		return {}
	if reader._word() != TYPE_DICTIONARY or reader._word() < 1 \
			or reader._next() != "schema" or reader._next() not in [HISTORY, ROW_HISTORY] or not reader._valid:
		return {}
	var suffix_bytes := binary.size() - offset
	if not is_profile and expected.get("bytes") != suffix_bytes:
		return {}
	var context := HashingContext.new()
	if context.start(HashingContext.HASH_SHA256) != OK:
		return {}
	for begin: int in range(offset, binary.size(), CHUNK_SIZE):
		if context.update(binary.slice(begin, mini(begin + CHUNK_SIZE, binary.size()))) != OK:
			return {}
	var signature := {"bytes": suffix_bytes, "sha256": context.finish()}
	if is_profile:
		return signature
	return {"schema": schema, "bookmark": bookmark} if signature == expected else {}


func _word() -> int:
	if _position > _prefix.size() - 4:
		_valid = false
		return -1
	var word := _prefix.decode_u32(_position)
	_position += 4
	return word


func _next() -> Variant:
	if not _valid or _position > _prefix.size() - 4:
		_valid = false
		return null
	var length := _prefix.decode_var_size(_position, false)
	if length < 4 or length > _prefix.size() - _position:
		_valid = false
		return null
	var value: Variant = _prefix.decode_var(_position, false)
	_position += length
	return value
