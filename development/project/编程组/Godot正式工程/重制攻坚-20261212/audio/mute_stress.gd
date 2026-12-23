extends SceneTree
const FX := preload("res://formal/ui/interface_audio.gd")
var tap := AudioEffectCapture.new()

func _initialize() -> void:
	if DisplayServer.get_name() != "headless" or "/audio/light/" not in OS.get_user_data_dir().replace("\\","/").to_lower():
		quit(2)
		return
	run.call_deferred()

func run() -> void:
	AudioServer.add_bus()
	AudioServer.set_bus_name(AudioServer.bus_count-1,FX.BUS)
	tap.buffer_length = 1
	AudioServer.add_bus_effect(0,tap)
	var stage := Control.new()
	root.add_child(stage)
	FX.install(stage,stage)
	var fx = FX._live
	var report := {"rounds":0,"peak_after_restore":0.0,"frames":0,"tail_count":0}
	for i in 48:
		FX.cue("finish")
		FX.cue("paper")
		FX.cue("stamp")
		FX.cue("choice")
		FX.cue("all")
		if i % 3 == 0:
			await process_frame
		if i % 3 == 1:
			await create_timer(0.037).timeout
		var bus := 0 if i%2==0 else AudioServer.get_bus_index(FX.BUS)
		AudioServer.set_bus_mute(bus,true)
		FX.sync_mix()
		AudioServer.set_bus_mute(bus,false)
		await create_timer(0.09).timeout
		tap.clear_buffer()
		await create_timer(0.095).timeout
		var peak := 0.
		var frames := tap.get_frames_available()
		for pair in tap.get_buffer(frames):
			peak=maxf(peak,maxf(absf(pair.x),absf(pair.y)))
		report.rounds += 1
		report.frames += frames
		report.peak_after_restore = maxf(report.peak_after_restore,peak)
		if frames == 0 or peak > 0 or fx._bank.values().any(func(p): return p.playing):
			print("tail ",i," peak ",peak," frames ",frames)
			report.tail_count += 1
	stage.queue_free()
	AudioServer.remove_bus_effect(0,0)
	await process_frame
	var file := FileAccess.open(OS.get_environment("APPDATA").path_join("stress.json"),FileAccess.WRITE)
	file.store_line(JSON.stringify(report,"  "))
	file.close()
	print("AUDIO_STRESS ",report)
	quit(0 if report.tail_count==0 else 1)
