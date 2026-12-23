extends RefCounted
# Real-time gallery input, rendered-state clock and the engine's actual mixed signal.
func event(code:int) -> void:
	for down:bool in [true,false]:
		var input:=InputEventKey.new()
		input.keycode=code
		input.physical_keycode=code
		input.pressed=down
		Input.parse_input_event(input)
	Input.flush_buffered_events()

func run(host:SceneTree) -> Dictionary:
	var main:Node=host.main
	main.action("gallery")
	await host._frames(3)
	main.gallery_choose("portrait:asu02")
	if not host.state().full: main.gallery_command("full")
	await host._frames(30)
	host.check(host.state().stage.id=="portrait:asu02","Ready before live input")
	var effect:=AudioEffectCapture.new()
	effect.buffer_length=2.0
	var bus:=AudioServer.get_bus_effect_count(0)
	AudioServer.add_bus_effect(0,effect)
	var output:=FileAccess.open(host.out+"/master.f32",FileAccess.WRITE)
	await host._frames(3)
	effect.clear_buffer()
	var t0:=Time.get_ticks_usec()
	main.gallery_command("replay")
	var trace:=[]
	var events:=[]
	while Time.get_ticks_usec()-t0<13000000:
		await host._frames()
		var at:=Time.get_ticks_usec()-t0
		var n:=effect.get_frames_available()
		if n>0:output.store_buffer(effect.get_buffer(n).to_byte_array())
		var s:Dictionary=host.state()
		trace.append({"us":at,"t":s.t,"shown":s.stage.id,"goal":s.id,"wait":s.stage.pose_wait,"auto":s.auto,
			"mix_frames":output.get_position()/8,"mouth":s.stage.mouth,"audio":s.audio})
		if s.t>8.6:break
		if (s.t>=1.8 and events.is_empty()) or (s.t>=3.8 and events.size()==1):
			var tab:=events.is_empty()
			var send:=Time.get_ticks_usec()-t0
			event(KEY_TAB if tab else KEY_A)
			var elapsed:=Time.get_ticks_usec()-t0-send
			var end:Dictionary=host.state()
			events.append({"us":send,"t":s.t,"input_us":elapsed,"before":s.id,"after":end.id,
				"wait":end.stage.pose_wait,"key":"Tab" if tab else "A","auto":end.auto})
	AudioServer.remove_bus_effect(0,bus)
	output.close()
	var dropped:=effect.get_discarded_frames()
	host.check(events.size()==2 and trace.back().t>=8.6 and dropped==0,"Live audio and both actions")
	main.gallery_command("back")
	main.gallery_command("back")
	await host._frames(5)
	host.check(host.state().is_empty(),"Exited gallery")
	return {"trace":trace,"events":events,"mix_rate":AudioServer.get_mix_rate(),"dropped":dropped}

