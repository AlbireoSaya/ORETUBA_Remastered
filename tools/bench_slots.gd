extends SceneTree
## Synthetic 12-slot quick and 6-slot automatic banks, including a second
## generation. Time selection separately from writes and serialization.
## Use a new WinglessBench-* data directory for each invocation.
const Store := preload("res://formal/player_storage.gd")
const Domain := Store.Domain
const Hub := preload("res://system/hub.gd")
const SIZE := 768 * 1024
var _hub := Hub.new()


static func isolated() -> bool:
	var user := OS.get_user_data_dir().replace("\\", "/").simplify_path()
	var name := OS.get_environment("WINGLESS_BENCH_PROFILE")
	var base := OS.get_environment("XDG_DATA_HOME").simplify_path()
	var temporary := name.begins_with("WinglessBench-") and user.get_file() == name
	if OS.get_name() == "Linux" and base.is_absolute_path() and base.get_file().begins_with("WinglessBench-"):
		temporary = user.get_base_dir() == base.path_join("Wingless")
	return temporary and Domain.directory_status(Domain.PERSONAL_ROOT) == "absent" \
		and Domain.directory_status(Domain.CLEARED_ROOT) == "absent" \
		and Domain.directory_status(Domain.SELECTOR_ROOT) == "absent"


func _initialize() -> void:
	if not isolated():
		printerr("Refusing to write outside a fresh WinglessBench- test profile")
		_hub.free()
		quit(2)
		return
	_hub.ui = {"values": {"quick_count": 12}}
	var data := Crypto.new().generate_random_bytes(SIZE)
	var ok := data.size() == SIZE and _measure(data, 1) and _measure(data, 2)
	_hub.free()
	if not ok:
		printerr("Unexpected storage result")
	quit(0 if ok else 1)


func _measure(data: PackedByteArray, generation: int) -> bool:
	for i in 12:
		for bank in [1, 2]:
			if bank == 2 and i >= 6:
				continue
			var key := _hub._bank_key(bank, i)
			if not Store.write(key, {"i": i, "payload": data}, {"saved_msec": 1000 * generation + i}):
				return false
			if i == 4 and generation == 1:
				var start := Time.get_ticks_usec()
				var free := _hub._pick([bank], true)
				var elapsed := Time.get_ticks_usec() - start
				if free != _hub._bank_key(bank, 5):
					return false
				print("SPARSE", bank, " ", JSON.stringify({"ms": elapsed / 1000.0, "key": free}))
	for i in 5:
		var start := Time.get_ticks_usec()
		var oldest_auto := _hub._pick([2], true)
		var auto_end := Time.get_ticks_usec()
		var oldest_quick := _hub.next_quick()
		var quick_end := Time.get_ticks_usec()
		var latest := _hub.latest_slot()
		var latest_end := Time.get_ticks_usec()
		var record := Store.metadata(latest, "", false)
		var end := Time.get_ticks_usec()
		if oldest_auto != "auto-01" or oldest_quick != "quick" or latest != "quick-12" or record.get("sequence") != generation:
			return false
		print("ROTATION", generation, " ", JSON.stringify({"scan": i + 1,
			"auto_ms": (auto_end - start) / 1000.0, "quick_ms": (quick_end - auto_end) / 1000.0,
			"latest_ms": (latest_end - quick_end) / 1000.0, "single_ms": (end - latest_end) / 1000.0,
			"memory": OS.get_static_memory_usage()}))
	return true
