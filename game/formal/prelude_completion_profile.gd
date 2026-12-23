extends RefCounted

const BANK := "prelude_source"
const TERMINAL := {
	"2": 1, "3": 1, "4": 1, "5": 2, "6": 2, "7": 2, "8": 1,
	"63": 1, "64": 1, "65": 1, "66": 1,
}


static func valid_word(key: String, value: Variant) -> bool:
	return (TERMINAL.has(key) and (value is int or value is float)
		and is_finite(float(value)) and floorf(float(value)) == float(value)
		and value >= 0 and value <= TERMINAL[key])


static func is_terminal(key: String, value: Variant) -> bool:
	return valid_word(key, value) and int(value) == TERMINAL[key]


static func completed_words(bank: Variant) -> Dictionary:
	var complete := {}
	if not bank is Dictionary:
		return complete
	for key: String in TERMINAL:
		if is_terminal(key, bank.get(key)):
			complete[key] = TERMINAL[key]
	return complete


static func merge_bank(active: Dictionary, older: Dictionary) -> Dictionary:
	var result := older.duplicate(true)
	result.merge(active.duplicate(true), true)
	for key: String in TERMINAL:
		var live: Variant = active.get(key)
		var saved: Variant = older.get(key)
		if is_terminal(key, live) or is_terminal(key, saved):
			result[key] = TERMINAL[key]
		elif valid_word(key, live):
			result[key] = int(live)
		elif valid_word(key, saved):
			result[key] = int(saved)
		else:
			result.erase(key)
	return result


static func restore_context(saved: Dictionary, cumulative: Dictionary) -> Dictionary:
	var restored := saved.duplicate(true)
	var earned := completed_words(cumulative)
	for key: String in TERMINAL:
		if earned.has(key):
			restored[key] = earned[key]
		elif restored.has(key) and (not valid_word(key, restored[key]) or is_terminal(key, restored[key])):
			# Per-chapter data may retain G5/G6/G7=1 while in progress.
			# Only the ordinary profile can carry earlier completed terms.
			restored[key] = 0
	return restored
