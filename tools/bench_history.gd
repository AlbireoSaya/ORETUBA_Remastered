extends SceneTree
## Synthetic late-game history. Never opens a real profile or a media stream.
const History := preload("res://formal/navigation_history.gd")
const Parts := preload("res://formal/navigation_parts.gd")
const Fast := preload("res://fast/data.gd")
const COUNT := 180
const NODE := "OT:bench.sob"
# Canonical rows and decoded records from the pre-change 4.7.2 writer.
const DIGESTS := {1:"4ad08b7cda49a8eacaa7e2b5dec7237f44af1b9d34ae16bdf70b069a4c428270",
	12:"7382df2202b9aab0a423ab77425b3a61056b15d89c90c431f63680fb42d0fd73"}


func _initialize() -> void:
	if "--export-blocks" in OS.get_cmdline_user_args():
		for count in [511, 2048, 16399, 65568, 131201]:
			if not _export_blocks(count):
				printerr("Incorrect initial export at ", count, " parts")
				quit(1)
				return
		quit(0)
		return
	var repetitions := 8 if "--repeat-single-block" in OS.get_cmdline_user_args() else 1
	for trial in repetitions:
		if not _run(1):
			quit(1)
			return
	quit(0 if _run(12) and _check_reuse() else 1)


func _export_blocks(count: int) -> bool:
	var pool := Parts.new()
	for i in count:
		if pool.intern({"id": i, "v": true}) != i:
			return false
	var start := Time.get_ticks_usec()
	var saved: Variant = pool.export_blocks()
	var elapsed := Time.get_ticks_usec() - start
	if not saved is Dictionary or saved.count != count or pool.records.size() != count % Parts.RECORDS_PER_BLOCK \
			or pool.export_blocks() != saved:
		return false
	var reader := Parts.PackedBlockSet.new()
	if not reader.open(saved):
		return false
	for i in count:
		if reader.record(i) != [{"id": i, "v": true}, []]:
			return false
	print("EXPORT ", JSON.stringify({"entries": count, "blocks": saved.blocks.size(), "ms": elapsed / 1000.0}))
	return pool.intern({"id": count - 1, "v": true}) == count - 1 and pool.intern({"id": count, "v": true}) == count


func _check_reuse() -> bool:
	# Exercise both lookup paths. A live session owns a dictionary index
	# for the blocks it seals itself, a reloaded save gets a sorted index.
	var live := Parts.new()
	var values := []
	for i in 48:
		var length := 8192 if i == 40 else (1048576 if i == 41 else 8)
		var value := {"id":i, "payload":"a".repeat(length)}
		values.append(value)
		if live.intern(value) != i or not live._seal_head():
			return false
	var restored := _history()
	var archive := restored.export_history(true)
	archive.parts = live.export_blocks()
	if not restored.import_history(archive):
		return false
	for pool: Parts in [live, restored._parts]:
		for pass_id in 2:
			for index in values.size():
				var borrowed: Dictionary = values[index].duplicate()
				if pool.intern(borrowed) != index or pool.intern(borrowed) != index:
					return false
				borrowed.id = -1
				if pool.intern(values[index]) != index:
					return false
	# Force the same fingerprint for a different candidate. A cache hit
	# can never suppress the full equality check.
	var reader := restored._parts._prefix
	var tag := hash([values.back(), []])
	return reader.find_interned(tag, [values.back(), []]) == 47 \
		and reader.find_interned(tag, [values.front(), []]) == -1


func _history() -> History:
	var history := History.new()
	history.catalog_ready = true
	history._nodes[NODE] = true
	history._display_members[NODE] = true
	return history


func _common() -> Array:
	return [[{"source":"OT", "scene":"bench.sob"}], {"next":"resume"}, {"model":"test"},
		{"known":true}, {"scene":"bench.sob"}, {"owner":"test"}, {"slot":"A"}, {"slot":"B"},
		{"active":false}, {"channel":2}, {"kind":"dialogue"}, {"stamp":"test"}]


func _bookmark(i: int) -> Dictionary:
	var fields := _common()
	if i % 11 == 5:
		fields[0][0].scene = "branch.sob"
		fields[7].slot = "C"
	return {"runtime":{"reference":{"source":"OT","scene":"bench.sob","step":str(i)},
		"event":{"kind":"line","text":"test line " + str(i)}, "stack":fields[0],
		"resume":fields[1], "stage_entry_context":fields[2], "lighting_state_v1":fields[3],
		"stage_span_visit":fields[4], "whole_upgrade_visit_v1":fields[5]},
		"presentation":{"stage":{"left":fields[6], "right":fields[7], "transition":fields[8]},
		"sounds":{"position":i}, "ot_se_state":fields[9], "ot_source_textbox":fields[10],
		"ot_chapter_voice":fields[11]}}


func _run(blocks: int) -> bool:
	# Reused fields first seen together or in many different chapters. Pad
	# with unique synthetic events to cross the native 1,024-record boundary.
	var previous := _history()
	var pool := previous._parts
	var fields := _common()
	for index in fields.size():
		if pool.intern(fields[index]) < 0:
			return false
		if blocks == fields.size() or index == fields.size() - 1:
			while pool.size() % Parts.RECORDS_PER_BLOCK != 0:
				pool.intern({"kind":"line","text":"old " + str(pool.size())})
	var history := _history()
	if not history.import_history(previous.export_history(true)) or history._parts._prefix.blocks.size() != blocks:
		return false
	history.epoch = "bench"
	var samples := []
	var total := 0
	for i in COUNT:
		var bookmark := _bookmark(i)
		var item := {"reference":bookmark.runtime.reference, "text":bookmark.runtime.event.text}
		var start := Time.get_ticks_usec()
		if not history.note_line("bench", item, bookmark):
			return false
		var elapsed := Time.get_ticks_usec() - start
		samples.append(elapsed)
		total += elapsed
		bookmark.runtime.stack[0].scene = "changed outside"
		bookmark.presentation.stage.right.slot = "changed outside"

	var saved := history.export_history(true)
	var replay := _history()
	if not replay.import_history(saved) or replay.history_size() != COUNT:
		return false
	for index in [0, 5, 6, 127, 128, COUNT - 1]:
		var row: Dictionary = replay._row_archive.row(index)
		if replay._live_bookmark(row.bookmark) != _bookmark(index):
			printerr("Wrong bookmark at line ", index)
			return false
	var digest := Fast.sha(var_to_bytes([replay._row_archive.materialize(), Parts.read_blocks(saved.parts)]))
	if digest != DIGESTS[blocks]:
		printerr("History row order, part IDs or decoded values changed")
		return false
	var first: int = samples[0]
	var second: int = samples[1]
	var later: int = samples.slice(2).max()
	samples.sort()
	print("HISTORY ", JSON.stringify({"blocks":blocks, "lines":COUNT, "total_ms":total / 1000.0,
		"second_ms":second / 1000.0, "later_ms":later / 1000.0,
		"first_ms":first / 1000.0, "p50_ms":samples[COUNT / 2] / 1000.0,
		"p95_ms":samples[COUNT * 95 / 100] / 1000.0}))
	return true
