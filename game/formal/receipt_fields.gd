extends RefCounted


# Unlike Dictionary equality, GDScript's == operator can raise a script
# error for unrelated Variant types. A malformed receipt cannot consume
# the pending operation. Preserve ordinary JSON numeric comparisons.
static func matches(value: Variant, expected: Variant) -> bool:
	if typeof(value) == typeof(expected):
		return value == expected
	if (value is int or value is float) and (expected is int or expected is float):
		return value == expected
	if (value is String or value is StringName) and (expected is String or expected is StringName):
		return value == expected
	return false
