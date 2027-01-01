extends SceneTree
## Load the guide, album and notification inventories. No UI or image decoding.
const Paths := preload("res://formal/data_paths.gd")
const Catalog := preload("res://formal/gallery_catalog.gd")
const Notice := preload("res://formal/ui/h12_new_picture.gd")
const Integrity := preload("res://fast/integrity.gd")


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var path := Paths.root()
	var notice := Notice.new()
	var owners := [Catalog.new(), Catalog.new(), notice.catalog]
	var timings: Array[int] = []
	var memory := OS.get_static_memory_usage()
	for owner: Catalog in owners:
		var started := Time.get_ticks_usec()
		if not owner.configure(path):
			printerr("Cannot configure gallery")
			quit(1)
			return
		timings.append(Time.get_ticks_usec() - started)
	var retained := OS.get_static_memory_usage() - memory
	var flags := {}
	for row: Dictionary in notice.catalog.rows():
		if row.kind == "cg":
			for gate: Array in row.gates:
				if gate[0] == "ot_flags":
					flags[int(gate[1])] = true
	if flags.size() != 355:
		printerr("Unexpected flag coverage")
		quit(1)
		return
	var queries: Array[int] = []
	var result: Array[String] = []
	var hits := 0
	for flag: int in flags:
		var profile := {"ot_flags": {str(flag): 1}}
		var started := Time.get_ticks_usec()
		if not notice.catalog.configure(path):
			printerr("Gallery became unavailable")
			quit(1)
			return
		var found := notice.newly_available(flag, profile, "personal", null, false)
		queries.append(Time.get_ticks_usec() - started)
		if not found.is_empty():
			hits += 1
		result.append(found.get("id", ""))
	queries.sort()
	print("Gallery first_us ", timings[0], " three_us ", timings.reduce(_sum, 0), " retained ", retained,
			" query_us ", queries.reduce(_sum, 0), " median_us ", queries[177], " p95_us ", queries[337])
	print("Gallery result ", hits, " ", Integrity.digest(var_to_bytes(result)))
	quit()


func _sum(total: int, item: int) -> int:
	return total + item
