extends SceneTree
## Isolated process only. Exercise the real WAV worker with silent temporary data.
## Requires the native raster extension, four logical CPUs and sufficient headroom.

const Cue := preload("res://fast/cue.gd")
const Data := preload("res://fast/data.gd")
const ROUNDS := 64


class Files:
	func physical_path(file: String) -> String:
		return file


func _store(path: String, bytes: PackedByteArray) -> bool:
	var f := FileAccess.open(path + ".zst", FileAccess.WRITE)
	if not f or not f.store_buffer(bytes):
		return false
	f.flush()
	return f.get_error() == OK


func _silent(root_dir: String, channels: int, frames: int) -> Dictionary:
	var raw := PackedByteArray()
	raw.resize(44 + channels * frames * 2)
	raw.fill(0)
	raw.encode_u32(0, 0x46464952)
	raw.encode_u32(4, raw.size() - 8)
	raw.encode_u32(8, 0x45564157)
	raw.encode_u32(12, 0x20746d66)
	raw.encode_u32(16, 16)
	raw.encode_u16(20, 1)
	raw.encode_u16(22, channels)
	raw.encode_u32(24, 48000)
	raw.encode_u32(28, 96000 * channels)
	raw.encode_u16(32, channels * 2)
	raw.encode_u16(34, 16)
	raw.encode_u32(36, 0x61746164)
	raw.encode_u32(40, raw.size() - 44)
	# The differential encoding of every zero sample is also zero.
	var key := Data.sha(raw)
	var path := root_dir.path_join("media/%s/%s.wav" % [key.left(2), key])
	var packet := raw.compress(FileAccess.COMPRESSION_ZSTD)
	if DirAccess.make_dir_recursive_absolute(path.get_base_dir()) != OK or not _store(path, packet):
		return {}
	Data._waves[key] = [raw.size(), packet.size(), Data.sha(packet), channels, 48000, 16, frames,
			raw.slice(0, 44).hex_encode()]
	return {"sha256": key, "file": path, "channels": channels, "frames": frames,
			"sample_rate": 48000, "bytes": raw.size(), "packet": packet}


func _test(root_dir: String) -> bool:
	var files := Files.new()
	var a := _silent(root_dir, 1, 48000)
	var b := _silent(root_dir, 2, 48000 * 2)
	if a.is_empty() or b.is_empty():
		return false
	var tracks := {"1": a, "2": b}
	var plan := {"tracks": tracks, "scenes": {"test": {"rows": [
			{"action": {"id": "first", "args": {"operation": "play", "cue": 1}}},
			{"action": {"id": "next", "args": {"operation": "play", "cue": 2}}},
	]}}}
	var cue := Cue.new()
	var row_a := Data.wave_info(a.file)
	var row_b := Data.wave_info(b.file)
	for i in ROUNDS:
		cue.schedule(files, plan, "test", {})
		cue.schedule(files, plan, "test", {})
		if cue._job < 0 or cue.standby_bytes != a.bytes:
			printerr("WAV worker unavailable. Check CPU count, native library and free memory.")
			return false
		var mono := cue.take(a.file, row_a)
		if not mono or mono.stereo or mono.mix_rate != 48000 or mono.data.size() != a.bytes - 44:
			return false
		cue.schedule(files, plan, "test", {})
		cue.schedule(files, plan, "test", {"first": true})
		var limit := Time.get_ticks_msec() + 10000
		while cue._pending != cue._desired and Time.get_ticks_msec() < limit:
			OS.delay_usec(100)
			cue.poll()
		var stereo := cue.take(b.file, row_b)
		if not stereo or not stereo.stereo or stereo.data.size() != b.bytes - 44 or cue.standby_bytes != 0:
			return false
		cue.schedule(files, plan, "test", {})
		cue.discard()
		cue.close()
		cue.close()
		if cue._job != -1 or cue._pending != null or cue.standby_bytes:
			return false
		var releasing := Cue.new()
		releasing.schedule(files, plan, "test", {})
		if releasing._job < 0:
			return false
		releasing = null
	cue.schedule(files, plan, "test", {})
	cue._join()
	if cue._pending == null or cue._pending.stream == null:
		return false
	var bad: PackedByteArray = a.packet.duplicate()
	bad[bad.size() - 1] ^= 1
	if not _store(a.file, bad) or cue.take(a.file, row_a) != null:
		return false
	cue.close()
	print("WAV worker rounds=", ROUNDS, " started=", cue.started, " served=", cue.served,
			" retired=", cue.retired, " stale rejected=", cue.rejected, " standby=", cue.standby_bytes)
	return cue.served == 2 * ROUNDS and cue.started == 4 * ROUNDS + 1 and cue.retired == 2 * ROUNDS \
			and cue.rejected == 1 and cue.standby_bytes == 0 and cue.peak_bytes == b.bytes


func _initialize() -> void:
	var scratch := DirAccess.create_temp("wingless-silent")
	var previous := Data._waves
	Data._waves = {}
	var ok := scratch != null and _test(scratch.get_current_dir())
	Data._waves = previous
	scratch = null
	print("Cue native streams ", "PASS" if ok else "FAIL")
	quit(0 if ok else 1)
