extends RefCounted
# Use a scripted output-latency estimate, never change the Windows device or mixer.
func run(host:SceneTree) -> Dictionary:
	if AudioServer.get_driver_name()!="Dummy":
		host.errors.append("Isolated audio required")
		return {}
	var main:Node=host.main
	main.action("gallery")
	await host._frames(3)
	main.gallery_choose("portrait:asu02")
	if not host.state().full:main.gallery_command("full")
	await host._frames(30)
	var effect:=AudioEffectCapture.new()
	effect.buffer_length=2.0
	var index:=AudioServer.get_bus_effect_count(0)
	AudioServer.add_bus_effect(0,effect)
	var file:=FileAccess.open(host.out+"/master.f32",FileAccess.WRITE)
	await host._frames(3)
	effect.clear_buffer()
	var voice:RefCounted=main.get("_actor").get("_voice")
	voice.set("_live",true)
	voice.set("_latency",0.020)
	main.gallery_command("replay")
	host.check(voice.get("_live") and is_equal_approx(voice.get("_latency"),0.020),"Synthetic timing")
	var t0:=Time.get_ticks_usec()
	var end:=-1
	var trace:=[]
	while Time.get_ticks_usec()-t0<21000000:
		await host._frames()
		var now:=Time.get_ticks_usec()-t0
		var last:=AudioServer.get_time_since_last_mix()
		var n:=effect.get_frames_available()
		if n>0:file.store_buffer(effect.get_buffer(n).to_byte_array())
		var s:Dictionary=host.state()
		trace.append({"us":now,"t":s.t,"audio":s.audio,"mouth":s.stage.mouth,"since_mix":last,"mix_frames":file.get_position()/8})
		if not s.audio.active and end<0:end=now
		if end>=0 and now-end>250000:break
	file.close()
	AudioServer.remove_bus_effect(0,index)
	host.check(end>0 and effect.get_discarded_frames()==0,"Full voice playback")
	main.gallery_command("back")
	main.gallery_command("back")
	await host._frames(5)
	host.check(host.state().is_empty(),"Exit after playback")
	return {"driver":AudioServer.get_driver_name(),"live":true,"latency":0.020,"end_us":end,"trace":trace,
		"mix_rate":AudioServer.get_mix_rate(),"dropped":effect.get_discarded_frames(),"sha256":FileAccess.get_sha256(host.out+"/master.f32")}

