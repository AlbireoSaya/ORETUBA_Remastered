extends SceneTree
## Pure progress merges. Exercise the old nibble order, odd lengths, flags
## and ownership across save/load without opening a player profile.
const Slot := preload("res://formal/slot_progress.gd")
const Read := preload("res://formal/ota_read_completion.gd")
const HEX := "0123456789abcdef"


func _initialize() -> void:
	var ok := _masks() and _validation() and _progress()
	if ok and "--stress-slot-progress" in OS.get_cmdline_user_args():
		ok = _stress()
	print("Slot progress ", "PASS" if ok else "FAIL")
	quit(0 if ok else 1)


func _masks() -> bool:
	for left in 16:
		for right in 16:
			# Check both sides of the byte boundary and both lengths.
			var a := {"odd": HEX[left] + "0" + HEX[right], "even": "0" + HEX[right]}
			var b := {"odd": HEX[right] + "1", "even": "0" + HEX[left] + "8"}
			var merged := Slot._union_reads(a, b)
			var digit := HEX[left | right]
			var expected := {"odd": digit + "1" + HEX[right], "even": "0" + digit + "8"}
			var count: int = 2 * Read.SET_BITS[left | right] + Read.SET_BITS[right] + 2
			if merged != {"slots": expected, "count": count} or merged != Slot._union_reads(b, a):
				return false
	var single := Slot._union_reads({"one": "f", "empty": ""}, {"zero": "0000"})
	return single == {"slots": {"one": "f", "empty": "", "zero": "0000"}, "count": 4}


func _validation() -> bool:
	for bad in ["+a", "-1", "1F", "fG", "0x1", "0 ", "１", "a\n", true, 0, null, []]:
		if not Slot._union_reads({"s": bad}, {}).is_empty() or not Slot._union_reads({}, {"s": bad}).is_empty():
			return false
		var cleaned := Slot.merge({}, {"side_ota_read_slots": {"s": bad, "fine": "01"}})
		if cleaned.side_ota_read_slots != {"fine": "01"} or cleaned.side_ota_read_count != 1:
			return false
	return Slot._union_reads(false, {}).is_empty() and Slot._union_reads({}, []).is_empty()


func _progress() -> bool:
	var live := {"np_r10_completed_chapters": ["b", "a"], "side_ota_read_slots": {"x": "12"},
			"side_ota_read_count": 12, "ot_flags": {"9": 0, "10": 5}, "side_ota": {"5": 0, "6": 7},
			"prelude_source": {"5": 1}, "np_r10_page_read": {"a": true, "b": false},
			"flow_good_end_returns_v1": {"asuka": true}, "opening_settings": [{"live": true}]}
	var saved := {"np_r10_completed_chapters": ["a", "c", "c", "", 7], "side_ota_read_slots": {"x": "f", "y": "40"},
			"side_ota_read_count": 9, "ot_flags": {"9": 1, "10": 3}, "side_ota": {"5": 1, "6": 1},
			"prelude_source": {"5": 2}, "np_r10_page_read": {"b": true, "c": true},
			"flow_good_end_returns_v1": {"kyo": true}, "opening_settings": [{"live": false}],
			"opaque": [{"extra": [1]}]}
	var frozen := var_to_bytes([live, saved])
	var out := Slot.merge(live, saved)
	if out.np_r10_completed_chapters != ["b", "a", "c"] or out.side_ota_read_slots != {"x": "f2", "y": "40"} \
			or out.side_ota_read_count != 12 or out.ot_flags != {"9": 1, "10": 5} \
			or out.side_ota != {"5": 1, "6": 7} or out.prelude_source != {"5": 2} \
			or out.np_r10_page_read != {"a": true, "b": true, "c": true} \
			or out.flow_good_end_returns_v1 != {"asuka": true, "kyo": true} or not out.opening_settings[0].live:
		return false
	out.opaque[0].extra.append(2)
	out.opening_settings[0].clear()
	out.np_r10_completed_chapters.clear()
	out.np_r10_page_read.clear()
	out.side_ota.clear()
	out.ot_flags.clear()
	out.side_ota_read_slots.clear()
	return frozen == var_to_bytes([live, saved])


func _stress() -> bool:
	var a := {"s": "a".repeat(65535)}
	var b := {"s": "1".repeat(32767)}
	var start := Time.get_ticks_usec()
	var joined := Slot._union_reads(a, b)
	print("Large mask merge ms ", (Time.get_ticks_usec() - start) / 1000.0)
	if joined.slots.s != "b".repeat(32767) + "a".repeat(32768) or joined.count != 65535 * 2 + 32767:
		return false
	var chapters := []
	for i in 16384:
		chapters.append(str(i))
	var profile := {"np_r10_completed_chapters": chapters}
	start = Time.get_ticks_usec()
	var result := Slot.merge(profile, profile)
	print("Long chapter merge ms ", (Time.get_ticks_usec() - start) / 1000.0)
	return result == profile and not is_same(chapters, result.np_r10_completed_chapters)
