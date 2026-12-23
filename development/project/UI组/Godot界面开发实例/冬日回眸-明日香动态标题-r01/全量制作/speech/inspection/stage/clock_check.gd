extends RefCounted
## External, isolated test. Capture live stereo output first. Sample fixed eye poses afterwards.
func run(host) -> Dictionary:
	var previous: bool = host.main.is_processing()
	var errors: Array = []
	host.main.set_process(true)
	await host.key(KEY_0)
	await host._frames(25)
	var capture := AudioEffectCapture.new()
	capture.buffer_length = 2.0
	var slot := AudioServer.get_bus_effect_count(0)
	AudioServer.add_bus_effect(0, capture)
	var dest: String = host.out + "/master.f32"
	var stream := FileAccess.open(dest, FileAccess.WRITE)
	await host._frames(3)
	capture.clear_buffer()
	var begin := Time.get_ticks_usec()
	await host.key(KEY_R)
	var trace: Array = []
	while Time.get_ticks_usec() - begin < 16500000:
		await host._frames()
		var n := capture.get_frames_available()
		if n > 0:
			stream.store_buffer(capture.get_buffer(n).to_byte_array())
		var a: Dictionary = host.main.probe_state().actor_state
		trace.append([Time.get_ticks_usec() - begin, a.t, a.voice_clock, a.voice_time, a.voice_playing,
			a.voice_active, a.mouth, a.pose_mix, a.pose_pending, stream.get_position() >> 3,
			AudioServer.get_time_since_last_mix(), a.blink])
		if a.t > 13.1:
			break
	var frames := stream.get_position() >> 3
	stream.close()
	var discarded := capture.get_discarded_frames()
	AudioServer.remove_bus_effect(0, slot)
	if trace.is_empty() or trace[-1][1] < 13.0 or frames == 0 or discarded != 0:
		errors.append("duration or audio capture")
	host.main.set_process(false)
	var eyes: Dictionary = {}
	for i in range(323, 354):
		var sample := {"actor": true, "voice": true, "t": (float(i) / 60.0 if i <= 350 else 5.61)}
		if i >= 352:
			sample.blink = float(i - 352)
		host.main.probe_pose(sample)
		await host._frames(2)
		var b: Dictionary = host.main.probe_state().actor_state
		var img: Image = host.root.get_texture().get_image()
		var area := img.get_region(Rect2i(480,155,480,230))
		var path: String = host.out + "/eye-%03d.png" % i
		if area.save_png(path) != OK:
			errors.append("crop %d" % i)
		eyes[str(i)] = [sample.t, b.blink, b.mouth, b.pose_mix, FileAccess.get_sha256(path)]
	host.main.set_process(true)
	await host.key(KEY_ESCAPE)
	if host.main.probe_state().actor:
		errors.append("return")
	host.main.set_process(previous)
	return {"ok": errors.is_empty(), "failures": errors, "trace": trace, "sample_rate": AudioServer.get_mix_rate(),
		"mix_frames": frames, "discarded": discarded, "audio": FileAccess.get_sha256(dest),
		"eye_frames": eyes, "driver": AudioServer.get_driver_name()}
