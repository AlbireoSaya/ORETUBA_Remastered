extends RefCounted

const PHASES := ["before_glyph", "glyphs", "wait", "accepted", "skip"]

var phase := "before_glyph"
var waited := 0.0
var count := 0
var visible_count := 0
var accepted_by := ""
var _delay := 0.0
var _remaining := 0.0
var _burst := false


func begin(characters: int, restored: bool, skip: bool, burst: bool, delay_ms: int) -> void:
	count = characters
	phase = "skip" if skip else "before_glyph"
	if restored:
		phase = "wait"
	visible_count = count if restored or skip else 0
	waited = 0.0
	accepted_by = "skip" if skip else ""
	_delay = float(delay_ms) / 1000.0
	_remaining = 0.0
	_burst = burst


func press(reveal_only: bool) -> void:
	if phase == "glyphs":
		phase = "wait"
		visible_count = count
	elif phase == "wait" and not reveal_only:
		accept("confirm")


func accept(method: String) -> void:
	phase = "accepted"
	accepted_by = method


func reject() -> void:
	phase = "wait"
	accepted_by = ""


func tick(delta: float) -> String:
	if phase == "before_glyph":
		if count == 0 or _burst:
			phase = "wait"
			visible_count = count
		else:
			phase = "glyphs"
			visible_count = 1
		_remaining = _delay
		return ""
	_remaining = maxf(0.0, _remaining - delta)
	match phase:
		"glyphs":
			# The original poll samples one elapsed glyph, then starts a new delay.
			if _remaining <= 0.00000001:
				if visible_count == count:
					phase = "wait"
				else:
					visible_count += 1
				_remaining = _delay
		"wait":
			waited += delta
		"skip":
			return "skip"
		"accepted":
			if _remaining <= 0.00000001:
				return accepted_by
	return ""


func snapshot() -> Dictionary:
	return {"phase": phase, "glyph_remaining": _remaining, "waited": waited,
		"visible_count": visible_count, "accepted_by": accepted_by}


func restore(value: Dictionary) -> void:
	var next_phase: Variant = value.get("phase")
	var next_remaining: Variant = value.get("glyph_remaining")
	var next_waited: Variant = value.get("waited")
	var next_count: Variant = value.get("visible_count")
	var next_method: Variant = value.get("accepted_by")
	if next_phase not in PHASES or typeof(next_remaining) not in [TYPE_FLOAT, TYPE_INT] \
			or typeof(next_waited) not in [TYPE_FLOAT, TYPE_INT] or not next_count is int:
		return
	if not is_finite(float(next_remaining)) or not is_finite(float(next_waited)) or float(next_remaining) < 0.0 \
			or float(next_remaining) > 0.255 or float(next_waited) < 0.0 or next_count < 0 or next_count > count:
		return
	if not next_method is String or (next_phase == "accepted" and next_method not in ["confirm", "auto"]) \
			or (next_phase == "skip" and next_method != "skip"):
		return
	if (next_phase == "before_glyph" and next_count != 0) \
			or (next_phase in ["wait", "accepted", "skip"] and next_count != count):
		return
	phase = next_phase
	_remaining = float(next_remaining)
	waited = float(next_waited)
	visible_count = int(next_count)
	accepted_by = next_method
