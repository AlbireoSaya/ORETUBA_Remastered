extends RefCounted
# Private diagnostic, executed once without a capture effect and once with a discard-only sink.
func acquire(host:SceneTree,master:bool) -> Dictionary:
	var main:Node=host.main
	main.action("gallery")
	await host._frames(3)
	main.gallery_choose("portrait:asu02")
	if not host.state().full:main.gallery_command("full")
	await host._frames(30)
	var effect:AudioEffectCapture
	var index:=AudioServer.get_bus_effect_count(0)
	if master:
		effect=AudioEffectCapture.new()
		effect.buffer_length=2.0
		AudioServer.add_bus_effect(0,effect)
	await host._frames(3)
	if master:effect.clear_buffer()
	var t0:=Time.get_ticks_usec()
	main.gallery_command("replay")
	var trace:=[]
	var frames:=0
	while Time.get_ticks_usec()-t0<13000000:
		await host._frames()
		var now:=Time.get_ticks_usec()-t0
		var last:=AudioServer.get_time_since_last_mix()
		if master:
			var n:=effect.get_frames_available()
			if n>0:frames+=effect.get_buffer(n).size()
		var s:Dictionary=host.state()
		trace.append({"us":now,"t":s.t,"audio":s.audio,"mouth":s.stage.mouth,"since_mix":last,"mix_frames":frames})
		if s.t>8.60:break
	host.check(trace.back().t>=8.6,"Clock incomplete")
	var dropped:=0
	if master:
		AudioServer.remove_bus_effect(0,index)
		dropped=effect.get_discarded_frames()
	main.gallery_command("back")
	main.gallery_command("back")
	await host._frames(5)
	host.check(host.state().is_empty(),"Exit while sounding")
	return {"master":master,"trace":trace,"dropped":dropped,"mix_rate":AudioServer.get_mix_rate()}

func run(host:SceneTree) -> Dictionary:
	return {"driver":AudioServer.get_driver_name(),"plain":await acquire(host,false),"capture":await acquire(host,true)}

