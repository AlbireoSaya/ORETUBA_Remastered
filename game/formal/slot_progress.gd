extends RefCounted

const FlowProductProgress = preload("res://formal/flow_product_progress.gd")
const PreludeCompletion := preload("res://formal/prelude_completion_profile.gd")
const ReadCompletion := preload("res://formal/ota_read_completion.gd")
const OTAEntries := preload("res://formal/flow_ota_additional_entry.gd")

const TRUE_BANKS := ["ot_chapter01_read_lines", "np_r10_page_read", "h12_confirmed_endings", "h12_seen_films", "h12_heard_music"]
const WORD_BANKS := ["ot_flags", "otr_flags", "otv_read_bank", "otv_cg_flags"]
const SOURCE_WORD_BANKS := ["side_ota", "prelude_source"]
const BINARY_WORD_BANKS := ["otv_read_bank", "otv_cg_flags"]
const CLEARS := ["np_asuka_clear", "otv_misaki_movie_viewed", "otv_misaki_clear"]
const SETTINGS := ["credits_presentation", "opening_settings", "ot_mode"]
const NP_CHAPTERS := "np_r10_completed_chapters"
const NP_ENDING_SEEN := "np_asuka_flag1921"
const READ_SLOTS := "side_ota_read_slots"
const READ_COUNT := "side_ota_read_count"


static func merge(current: Dictionary, slot: Dictionary) -> Dictionary:
	var saved := _validated_slot_progress(slot)
	# Settings and opaque fields belong to the live profile when both have them.
	# Build new banks or copy the path being changed, then detach the result
	# once. Never modify a nested value still shared with either profile.
	var merged := saved.merged(current, true)
	var return_bank := FlowProductProgress.merged_bank(current, saved)
	if return_bank.is_empty():
		merged.erase(FlowProductProgress.BANK)
	else:
		merged[FlowProductProgress.BANK] = return_bank
	for bank: String in TRUE_BANKS + WORD_BANKS:
		var stored: Variant = saved.get(bank)
		var active: Variant = current.get(bank)
		if stored is Dictionary and active is Dictionary:
			var result: Dictionary = stored.merged(active, true)
			for key: Variant in stored:
				if stored[key] == (true if bank in TRUE_BANKS else 1):
					result[key] = stored[key]
			merged[bank] = result
	for key: String in CLEARS:
		if saved.get(key) == true or current.get(key) == true:
			merged[key] = true
	if saved.get(NP_ENDING_SEEN) == 1 or current.get(NP_ENDING_SEEN) == 1:
		merged[NP_ENDING_SEEN] = 1
	var chapters: Variant = current.get(NP_CHAPTERS)
	var saved_chapters: Variant = saved.get(NP_CHAPTERS)
	if chapters is Array and saved_chapters is Array:
		merged[NP_CHAPTERS] = _merge_chapters(chapters, saved_chapters)
	for bank: String in SOURCE_WORD_BANKS:
		var stored: Variant = saved.get(bank)
		var active: Variant = current.get(bank)
		if stored is Dictionary and active is Dictionary:
			if bank == PreludeCompletion.BANK:
				merged[bank] = PreludeCompletion.merge_bank(active, stored)
				continue
			var flags: Dictionary = stored.merged(active, true)
			if bank == "side_ota":
				# Ordinary completion words have already been written by the source.
				# A zero from a different saved visit cannot undo that completion.
				for key: String in OTAEntries.PERSISTENT_COMPLETION_WORDS:
					if OTAEntries.word(active, key) == 0 and OTAEntries.word(stored, key) != 0:
						flags[key] = stored[key]
			merged[bank] = flags
	if current.has(READ_SLOTS) or saved.has(READ_SLOTS):
		_merge_reads(merged, current, saved)
	return merged.duplicate(true)


static func _merge_chapters(live: Array, stored: Array) -> Array:
	# Preserve the live order and append each valid older chapter once.
	var chapters := live.duplicate()
	var known := {}
	for chapter: Variant in live:
		if chapter is String or chapter is StringName:
			known[chapter] = true
	for chapter: Variant in stored:
		if chapter is String and not chapter.is_empty() and not known.has(chapter):
			known[chapter] = true
			chapters.append(chapter)
	return chapters


static func _merge_reads(merged: Dictionary, current: Dictionary, saved: Dictionary) -> void:
	var reads := _union_reads(current.get(READ_SLOTS, {}), saved.get(READ_SLOTS, {}))
	if not reads.is_empty():
		merged[READ_SLOTS] = reads.slots
		var old_count: Variant = current.get(READ_COUNT, 0)
		var saved_count: Variant = saved.get(READ_COUNT, 0)
		if old_count is int and saved_count is int:
			merged[READ_COUNT] = maxi(reads.count, maxi(old_count, saved_count))


static func _validated_slot_progress(slot: Dictionary) -> Dictionary:
	var result := {}
	for key: Variant in slot:
		if not key is String or key.is_empty() or key in SETTINGS:
			continue
		var value: Variant = slot[key]
		if key in TRUE_BANKS or key in WORD_BANKS or key in SOURCE_WORD_BANKS or key == READ_SLOTS:
			if value is Dictionary:
				result[key] = _validated_bank(key, value)
		elif key in CLEARS:
			if value is bool:
				result[key] = value
		elif key == NP_ENDING_SEEN:
			if _integer_in_range(value, 0, 1):
				result[key] = int(value)
		elif key == NP_CHAPTERS:
			if value is Array:
				result[key] = _merge_chapters([], value)
		elif key == READ_COUNT:
			if _integer_in_range(value, 0, 0xffffffff):
				result[key] = int(value)
		else:
			result[key] = value
	return result


static func _validated_bank(bank: String, slots: Dictionary) -> Dictionary:
	var result := {}
	for key: Variant in slots:
		if not key is String or key.is_empty():
			continue
		var value: Variant = slots[key]
		if bank in TRUE_BANKS:
			if value is bool:
				result[key] = value
		elif bank == READ_SLOTS:
			if value is String and _hex_string(value):
				result[key] = value
		elif bank == PreludeCompletion.BANK and PreludeCompletion.TERMINAL.has(key):
			if PreludeCompletion.valid_word(key, value):
				result[key] = int(value)
		else:
			var minimum := 0 if bank in BINARY_WORD_BANKS or bank == PreludeCompletion.BANK else -0x80000000
			var maximum := 1 if bank in BINARY_WORD_BANKS else 0xffffffff
			if _integer_in_range(value, minimum, maximum):
				result[key] = int(value)
	return result


static func _integer_in_range(value: Variant, minimum: int, maximum: int) -> bool:
	return (value is int or (value is float and is_finite(value) and floorf(value) == value)) \
		and value >= minimum and value <= maximum


static func _hex_string(bits: String) -> bool:
	# Godot accepts signs and upper-case digits. Save masks accept only
	# lower-case, unsigned hex, including a partial last byte.
	return bits.is_empty() or (bits.is_valid_hex_number() and bits[0] not in ["-", "+"] and bits == bits.to_lower())


static func _mask(bits: String) -> PackedByteArray:
	# Each digit represents the next four pages. Pad on the right so
	# masks of unequal length keep the same page indices.
	return (bits + "0").hex_decode() if bits.length() & 1 else bits.hex_decode()


static func _union_reads(current: Variant, saved: Variant) -> Dictionary:
	if not current is Dictionary or not saved is Dictionary:
		return {}
	var slots: Dictionary = current.merged(saved)
	var count := 0
	for scene: Variant in slots:
		var left: Variant = current.get(scene, "")
		var right: Variant = saved.get(scene, "")
		if not left is String or not right is String or not _hex_string(left) or not _hex_string(right):
			return {}
		var length: int = maxi(left.length(), right.length())
		var left_longer: bool = left.length() == length
		var line := _mask(left if left_longer else right)
		var other := _mask(right if left_longer else left)
		for i in line.size():
			var bits := line[i]
			if i < other.size():
				bits |= other[i]
				line[i] = bits
			count += ReadCompletion.SET_BITS[bits & 15] + ReadCompletion.SET_BITS[bits >> 4]
		slots[scene] = line.hex_encode().left(length)
	return {"slots": slots, "count": count}
