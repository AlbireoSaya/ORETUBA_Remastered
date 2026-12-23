extends RefCounted
var start:int
var marks:={}
var trace:=[]
var bus:AudioEffectCapture
var stream:FileAccess
var host:SceneTree

func now() -> Dictionary:
	var s:Dictionary=host.state()
	var n:=bus.get_frames_available()
	if n>0:stream.store_buffer(bus.get_buffer(n).to_byte_array())
	var q:={"us":Time.get_ticks_usec()-start,"t":s.t,"id":s.id,"shown":s.stage.id,"wait":s.stage.pose_wait,
		"paused":s.paused,"auto":s.auto,"audio":s.audio,"mouth":s.stage.mouth,
		"mix_frames":stream.get_position()/8,"since_mix":AudioServer.get_time_since_last_mix()}
	trace.append(q)
	return q

func mark(label:String) -> Dictionary:
	var q:=now()
	marks[label]=trace.size()-1
	return q

func key(value:int,label:String) -> Dictionary:
	for down:bool in [true,false]:
		var input:=InputEventKey.new()
		input.keycode=value
		input.physical_keycode=value
		input.pressed=down
		Input.parse_input_event(input)
	Input.flush_buffered_events()
	return mark(label)

func play(seconds:float) -> void:
	var begin:=Time.get_ticks_usec()
	while Time.get_ticks_usec()-begin<seconds*1000000:
		await host._frames()
		now()

func run(tree:SceneTree) -> Dictionary:
	host=tree
	var main:Node=host.main
	if AudioServer.get_driver_name()!="Dummy":
		host.errors.append("Private Dummy required")
		return {}
	main.action("gallery")
	await host._frames(3)
	main.gallery_choose("portrait:asu02")
	if not host.state().full:main.gallery_command("full")
	await host._frames(25)
	bus=AudioEffectCapture.new()
	bus.buffer_length=2.0
	var index:=AudioServer.get_bus_effect_count(0)
	AudioServer.add_bus_effect(0,bus)
	stream=FileAccess.open(host.out+"/master.f32",FileAccess.WRITE)
	await host._frames(3)
	bus.clear_buffer()
	var gallery:Control=main.get("_actor")
	var voice:RefCounted=gallery.get("_voice")
	voice.set("_live",true)
	voice.set("_latency",0.020)
	start=Time.get_ticks_usec()
	main.gallery_command("replay")
	mark("start")
	await play(1.0)
	var stop:=key(KEY_F4,"pause")
	await play(0.3)
	var held:=mark("held")
	host.check(stop.paused and not stop.audio.playing and held.audio.elapsed==stop.audio.elapsed,"Paused clock")
	var step:=key(KEY_PERIOD,"step")
	host.check(not step.audio.playing and absf(step.audio.elapsed-stop.audio.elapsed-1.0/60)<0.00001,"Silent step")
	var resume:=key(KEY_F4,"resume")
	host.check(resume.audio.playing and resume.audio.elapsed>=step.audio.elapsed-0.00001,"Resume same point")
	await play(0.45)
	var before:=mark("before_pose")
	var tab:=key(KEY_TAB,"input")
	await play(0.32)
	var cut:=mark("cut")
	host.check(tab.wait>0 and tab.id!=tab.shown and cut.shown==tab.id and cut.audio.elapsed>before.audio.elapsed,"Same speaker")
	var muted:=key(KEY_V,"mute")
	await play(0.25)
	host.check(not muted.audio.playing and not muted.audio.enabled and muted.mouth==0.0,"Mute")
	key(KEY_V,"unmute")
	await play(0.31)
	var restart:=key(KEY_R,"replay")
	host.check(restart.audio.playing and restart.audio.elapsed<0.001 and restart.t<0.001,"Replay")
	await play(0.22)
	var last:=""
	var next:=""
	var matches:Array=gallery.book.matches
	for i in range(matches.size()-1):
		if host.rows[matches[i]].actor_id=="asu" and host.rows[matches[i+1]].actor_id=="ban":
			last=matches[i]
			next=matches[i+1]
			break
	host.check(not last.is_empty() and main.gallery_choose(last),"Last in same-person run")
	await play(0.35)
	host.check(mark("same").shown==last,"Reach last")
	key(KEY_R,"full_line")
	var initial:=key(KEY_A,"auto")
	host.check(initial.auto and initial.audio.playing and initial.audio.voice_id=="ASU1159","Begin autoplay")
	var cut_time:=Time.get_ticks_usec()
	var switched:=false
	var terminal:={}
	while Time.get_ticks_usec()-cut_time<21000000:
		await host._frames()
		var q:=now()
		if q.id!=last:
			terminal=q
			marks["new_character"]=trace.size()-1
			switched=true
			break
		host.check(q.audio.character_id=="asu" and q.shown==last,"Same person until end")
	host.check(switched and terminal.shown==next and terminal.audio.character_id=="ban","Cross-person autoplay")
	if switched:
		host.check(trace[-2].audio.elapsed>=12.3,"Complete line")
		await play(0.4)
		mark("playing_next")
	AudioServer.remove_bus_effect(0,index)
	stream.close()
	main.gallery_command("back")
	main.gallery_command("back")
	await host._frames(4)
	host.check(not voice.get("_started") and host.state().is_empty(),"Release")
	return {"driver":AudioServer.get_driver_name(),"live":true,"latency":0.020,"trace":trace,
		"mix_rate":AudioServer.get_mix_rate(),"dropped":bus.get_discarded_frames(),"marks":marks,
		"sha256":FileAccess.get_sha256(host.out+"/master.f32")}

