extends RefCounted
## One content-addressed basename may be stored in the r05, r04 or build16 layout.

const R05 := "res://media/r05/objects/"
const R04 := "res://media/r04/objects/"
const BUILD16_FALLBACK := "res://media/build16-fallback/"
const BUILD16_SAVED := "res://media/build16-save-compat/"
const LEGACY := "res://media/"
const PREFIXES := [R05, R04, BUILD16_FALLBACK, BUILD16_SAVED, LEGACY]
const HEX := "0123456789abcdef"
const FORMAT := "abcdefghijklmnopqrstuvwxyz0123456789"


static func suffix(path: String) -> String:
	for prefix: String in PREFIXES:
		if not path.begins_with(prefix):
			continue
		var relative := path.trim_prefix(prefix)
		var parts := relative.split("/")
		if parts.size() != 2:
			return ""
		var filename: String = parts[1]
		var digest := filename.get_basename()
		var extension := filename.get_extension()
		if digest.length() != 64 or parts[0] != digest.left(2) or extension.is_empty():
			return ""
		for digit: String in digest:
			if not HEX.contains(digit):
				return ""
		for character: String in extension:
			if not FORMAT.contains(character):
				return ""
		return relative
	return ""


static func is_canonical(path: String) -> bool:
	return (path.begins_with(R05) or path.begins_with(R04)) and not suffix(path).is_empty()


static func legacy_local_alternates(path: String) -> PackedStringArray:
	if path.begins_with(R05) or path.begins_with(BUILD16_FALLBACK) or path.begins_with(BUILD16_SAVED):
		return PackedStringArray()
	var object := suffix(path)
	if object.is_empty():
		return PackedStringArray()
	return PackedStringArray([R05 + object, BUILD16_FALLBACK + object])


static func old_save_key(path: String) -> String:
	if path.begins_with(R05) or path.begins_with(BUILD16_FALLBACK) or path.begins_with(BUILD16_SAVED):
		return ""
	var object := suffix(path)
	return LEGACY + object if not object.is_empty() else ""
