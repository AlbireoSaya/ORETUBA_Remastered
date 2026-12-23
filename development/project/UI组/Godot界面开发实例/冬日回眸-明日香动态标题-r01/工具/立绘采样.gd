extends SceneTree

const LANDMARKS := {
	"eye_l":Vector2(387,245), "eye_r":Vector2(509,234), "mouth":Vector2(461,311),
	"strap":Vector2(676,439), "knot":Vector2(402,593), "waist":Vector2(409,850),
	"base":Vector2(456,1082), "hair_l":Vector2(54,974), "hair_r":Vector2(878,960),
	"finger":Vector2(489,375), "wrist":Vector2(505,498), "elbow":Vector2(663,778),
}
var main: Node
var out := OS.get_environment("ASUKA_OUTPUT").replace("\\","/")
var mode := OS.get_environment("ASUKA_CASE")
var cases := OS.get_environment("W14_CASES").split(",",false)
var count := int(OS.get_environment("ASUKA_FRAMES"))
var records := {}
var errors: Array[String] = []
var details := {}

func _initialize() -> void:
	call_deferred("_run")

func _run() -> void:
	var profile := OS.get_user_data_dir().replace("\\","/")
	if out.is_empty() or not profile.to_lower().begins_with(out.to_lower()+"/roaming/"):
		quit(2)
		return
	details = {"mode":mode,"profile":profile,"renderer":RenderingServer.get_video_adapter_name()}
	root.size=Vector2i(1440,1080)
	await _frames(3)
	if root.get_texture().get_size()!=Vector2(1440,1080):
		quit(5)
		return
	var start := Time.get_ticks_usec()
	var packed := load("res://main.tscn") as PackedScene
	main = packed.instantiate()
	root.add_child(main)
	current_scene = main
	details.ready_us = Time.get_ticks_usec()-start
	await _frames(1)
	details.draw_us = Time.get_ticks_usec()-start
	await _frames(4)
	match mode:
		"sample":
			if cases.has("lip") or cases.has("sweep"): await _voice()
			if cases.has("quick") or cases.has("sweep"): await _sweep(cases.has("quick"))
			if cases.has("pose"): await _poses()
			if cases.has("face"): await _faces()
			if cases.has("hints"): await _shot("hints",1.5,{"hints":true})
		"controls": await _controls()
		"perf": await _perf()
		"movie": await _movie()
		_: errors.append("Unknown case")
	if records.is_empty(): errors.append("No records")
	var fp := FileAccess.open(out+"/probe.json",FileAccess.WRITE)
	fp.store_string(JSON.stringify({"details":details,"records":records,"errors":errors},"\t"))
	fp.close()
	quit(0 if errors.is_empty() else 1)

func _frames(n: int) -> void:
	for i in n: await RenderingServer.frame_post_draw

func _actor() -> Dictionary:
	return main.probe_state().actor_state

func _event(code: int, down: bool) -> void:
	var ev := InputEventKey.new()
	ev.physical_keycode=code
	ev.keycode=code
	ev.pressed=down
	Input.parse_input_event(ev)

func _key(code: int, n:=3) -> void:
	_event(code,true)
	await _frames(1)
	_event(code,false)
	await _frames(n)

func _landmarks() -> Dictionary:
	var rig := main.get_node_or_null("ActorStudio/Asuka")
	var points := {}
	if not rig or not rig.has_method("stage_at"):
		errors.append("Missing actor mesh")
		return {}
	var pose := int(_actor().get("pose",0))
	for k in LANDMARKS:
		var p:Vector2=LANDMARKS[k]
		var screen:Vector2=rig.call("stage_at",pose,p)
		var offset:Vector2=rig.call("offset_at",pose,p)
		points[k]={"src":[p.x,p.y],"stage":[screen.x,screen.y],"offset":[offset.x,offset.y]}
	return points

func _capture(label:String, save:=true) -> Dictionary:
	var s:Dictionary=main.probe_state()
	if save:
		var img := root.get_texture().get_image()
		if img.save_png(out+"/"+label+".png")!=OK: errors.append("Cannot save "+label)
		s.png=FileAccess.get_sha256(out+"/"+label+".png")
	if s.actor:
		s.points=_landmarks()
		s.foreground=_arm_landmarks()
		if not s.actor_state.get("ready",false): errors.append("Not ready: "+label)
	records[label]=s
	return s

func _arm_landmarks() -> Dictionary:
	# Keep the original sheet landmarks above for comparison to the previous
	# release. These additional markers read the actual moving foreground mesh.
	var rig:=main.get_node("ActorStudio/Asuka")
	var front:=rig.get_node("HandAndCuff") as Node2D
	var uv:PackedVector2Array=rig.get("_arm_uv")
	var dst:PackedVector2Array=rig.get("_arm_points")
	var turn:=float(_actor().pose_mix)
	var moving:=turn>0.0 and turn<1.0
	_check(front.visible==moving and uv.size()==dst.size() and not uv.is_empty(),"Hand mesh state")
	var marks:={"moving":moving}
	if turn<=0.0: return marks
	var target:={"finger":Vector2(490,365),"palm":Vector2(493,445),
		"wrist":Vector2(512,519),"cuff":Vector2(534,563),"elbow":Vector2(660,776)}
	for key in target:
		var point:Vector2=target[key]
		var best:=INF
		var vertex:=0
		for n in uv.size():
			var d:=(uv[n]*Vector2(946,1082)).distance_squared_to(point)
			if d<best:
				best=d
				vertex=n
		var src:=uv[vertex]*Vector2(946,1082)
		var p:Vector2=front.to_global(dst[vertex]) if moving else rig.call("stage_at",1,src)
		marks[key]={"src":[src.x,src.y],"stage":[p.x,p.y],"vertex":vertex}
	return marks

func _shot(label:String, t:float, extra:Dictionary={}) -> void:
	var values := {"actor":true,"t":t,"voice":false}
	values.merge(extra,true)
	main.probe_pose(values)
	await _frames(4)
	if not _capture(label).actor: errors.append("Not visible: "+label)

func _voice() -> void:
	for tick in [0,55,68,126,145,233,300,312,318,328,395,467,500,599,600,612,618,630,703]:
		await _shot("voice-%04d"%tick,float(tick)/60.0,{"voice":true})
		var state:=_actor()
		_check(state.get("voice_available",false) and state.get("voice",false),"Missing voice")
		_check(not state.get("voice_playing",true),"Snapshot playback")
		if tick not in [300,312,318,328,600,612,618,630]:
			await _shot("quiet-%04d"%tick,float(tick)/60.0)
			_check(_actor().get("mouth",-1.0)==0.0,"Muted mouth")
	for index in 3:
		for amount in [0.0,0.5,1.0]:
			await _shot("mouth-%d-%d"%[index,roundi(amount*100)],5.2,
				{"voice":true,"mouth":amount,"expression":index})
			_check(is_equal_approx(_actor().get("mouth",-1.0),amount),"Test aperture")

func _poses() -> void:
	for stamp in [0,900,950,1200,3700,4950,5000,5080,5100,5125,5140,5170,5250,5400,7000,8250,10125]:
		await _shot("at-%05d"%stamp,float(stamp)*0.001)
	for index in 2:
		await _shot("wire-"+str(index),1.5,{"pose":index,"wire":true})

func _sweep(quick:bool) -> void:
	main.probe_pose({"actor":true, "t":0.0})
	await _frames(2)
	var rig:=main.get_node_or_null("ActorStudio/Asuka")
	if not rig or not rig.has_method("set_motion_blur"):
		errors.append("Missing motion blur control")
		return
	# Start with the sharp diagnostic, then repeat at identical clock values.
	for enabled in [false,true]:
		rig.call("set_motion_blur", enabled)
		var prefix:String = "frame" if enabled else "sharp"
		for start in [300,600]:
			for n in 31:
				if quick and n not in [6,9,12,15,18,21,24] and not (start==300 and n>=1 and n<=29): continue
				if quick and enabled and n not in [12,18]: continue
				var frame:int=start+n
				var label:="%s-%04d"%[prefix,frame]
				await _shot(label,float(frame)/60.0)
				records[label].motion_blur=enabled
	if quick: return
	for stamp in [0,950,3700,4950,5000,7000,8250]:
		await _shot("at-%05d"%stamp,float(stamp)*0.001)
	for start in [2150,3850,7650]:
		for elapsed in [0,115,230]:
			var stamp:int=start+elapsed
			await _shot("at-%05d"%stamp,float(stamp)*0.001)
	for stamp in [5200,10300]:
		var sec:=float(stamp)*0.001
		await _shot("breath-off-%05d"%stamp,sec,{"breath":0.0,"neck_breath":0.0,"hand_breath":0.0,"lean":0.0})
		await _shot("wind-off-%05d"%stamp,sec,{"wind":0.0,"hair":0.0,"scarf":0.0})

func _faces() -> void:
	for index in 2:
		for expression in 3:
			if (index==0)!=(expression==0): continue
			for blink in [0,25,50,75,100]:
				await _shot("p%d-e%d-b%03d"%[index,expression,blink],2.07,
					{"pose":index,"expression":expression,"blink":float(blink)*0.01,"gaze":Vector2.ZERO,"smile":0.0})
			await _shot("p%d-e%d-gaze"%[index,expression],2.07,
				{"pose":index,"expression":expression,"blink":0.0,"gaze":Vector2(0.85,-0.35),"smile":0.0})
		await _shot("mix-%d-%d"%[index,index+1],2.07,{"pose":index,"prev_expression":index,
			"expression":index+1,"expression_mix":0.5,"blink":0.0,"gaze":Vector2.ZERO,"smile":0.0})
	await _shot("mix-0-2",2.07,{"pose":0,"prev_expression":0,"expression":2,"expression_mix":0.5,
		"blink":0.0,"gaze":Vector2.ZERO,"smile":0.0})

func _check(ok:bool, key:String) -> void:
	if not ok: errors.append(key)

func _title(key:int, idx:int, label:String) -> void:
	await _key(key,4)
	for n in 420:
		var s:Dictionary=main.probe_state()
		if not s.actor and s.scene_index==idx and not s.transition: break
		await _frames(1)
	await _frames(4)
	var active:=_capture(label)
	_check(not active.actor and active.scene_index==idx and not active.transition,label)
	_check(not main.has_node("ActorStudio"),label+" actor retained")
	_check(active.menu_enabled or active.paused,label+" menu not restored")

func _trajectory(code:int, label:String) -> void:
	var before:=_actor()
	var is_pose:=code==KEY_TAB
	var frames:=30 if is_pose else 14
	var rows: Array=[]
	_event(code,true)
	for n in range(1,frames+3):
		await _frames(1)
		if n==1: _event(code,false)
		var state:=_actor()
		var t:=float(state.t)-float(before.t)
		var v:=float(state.pose_mix) if is_pose else float(state.expression_mix)
		var expected:=smoothstep(0.0,0.5 if is_pose else 0.23,t)
		if is_pose and before.pose==1: expected=1.0-expected
		rows.append([n,t,v,expected])
		_check(absf(v-expected)<0.00015,label+" frame "+str(n))
		if n==(15 if is_pose else 7): _capture(label+"_half")
	details[label]=rows

func _controls() -> void:
	_capture("initial")
	await _title(KEY_2,1,"winter")
	await _key(KEY_F4)
	_capture("winter_frozen")
	await _key(KEY_0)
	var entry:=_capture("entry")
	if not entry.actor or not entry.actor_state.get("ready",false):
		errors.append("Activation")
		return
	_check(not entry.menu_enabled and not entry.actor_state.hints and not entry.actor_state.paused and entry.actor_state.auto,"Initial flags")
	await _key(KEY_H)
	_check(_capture("hints").actor_state.hints,"Show hints")
	await _key(KEY_H)
	_check(not _actor().hints,"Hide hints")
	await _key(KEY_B,8)
	_check(_capture("blink").actor_state.blink>0.98,"B blink")
	await _trajectory(KEY_RIGHT,"expression_right")
	var next:=_capture("thoughtful").actor_state as Dictionary
	_check(next.expression==1 and not next.auto and next.expression_mix==1.0,"Next expression")
	await _key(KEY_RIGHT,16)
	_check(_capture("surprised").actor_state.expression==2,"Next expression 2")
	await _trajectory(KEY_LEFT,"expression_left")
	_check(_actor().expression==1,"Previous expression")
	await _trajectory(KEY_TAB,"arm_forward")
	_check(_capture("chin").actor_state.pose_mix==1.0,"Pose B")
	await _trajectory(KEY_TAB,"arm_reverse")
	_check(_capture("lowered").actor_state.pose_mix==0.0,"Pose A")
	# Reverse part-way through a live turn and through a face change.
	await _key(KEY_TAB,11)
	var arm_a:=float(_actor().pose_mix)
	_capture("reversal_before")
	await _key(KEY_TAB,0)
	var arm_b:=float(_actor().pose_mix)
	_capture("reversal_after")
	await _frames(24)
	_check(arm_a>arm_b and arm_b>arm_a-0.04 and _actor().pose_mix==0.0,"Part-way pose reversal")
	await _key(KEY_RIGHT,5)
	var face_a:=float(_actor().expression_mix)
	await _key(KEY_LEFT,0)
	var face_b:=float(_actor().expression_mix)
	await _frames(16)
	_check(face_a>face_b and face_b>face_a-0.06 and _actor().expression==1,"Part-way face reversal")
	await _key(KEY_RIGHT,5)
	await _key(KEY_RIGHT,16)
	_check(_actor().expression==0 and _actor().expression_mix==1.0,"Third target")
	details.reversals={"arm":[arm_a,arm_b],"face":[face_a,face_b],"third_target":_actor().expression}
	# Pause during the moving hand and step one 60 Hz interval with a live blink.
	await _key(KEY_TAB,2)
	await _key(KEY_B,8)
	var live:=_capture("arm_blink").actor_state as Dictionary
	_check(live.blink>0.98 and live.pose_mix>0.0 and live.pose_mix<1.0,"Blink during pose")
	await _key(KEY_F4)
	var lock:=_capture("turn_pause")
	await _frames(8)
	var held:=_capture("turn_held")
	_check(held.actor_state.paused and lock.png==held.png and lock.actor_state==held.actor_state,"Hold turn")
	await _key(KEY_PERIOD)
	var step:=_capture("turn_step")
	_check(step.actor_state.paused and step.actor_state.pose_mix>held.actor_state.pose_mix and step.png!=held.png
		and is_equal_approx(step.actor_state.t-held.actor_state.t,1.0/60.0),"Step turn")
	await _key(KEY_F4)
	await _frames(22)
	_check(_actor().pose_mix==1.0,"Resume turn")
	await _key(KEY_TAB,11)
	var rev_a:=float(_capture("lower_before").actor_state.pose_mix)
	await _key(KEY_TAB,0)
	var rev_b:=float(_capture("lower_after").actor_state.pose_mix)
	await _frames(24)
	_check(rev_b>rev_a and rev_b<rev_a+0.04 and _actor().pose_mix==1.0,"Reverse lowering")
	details.reversals.lower=[rev_a,rev_b]
	for n in 5:
		await _key(KEY_TAB,3)
		_capture("repeated_tab_"+str(n))
	await _frames(32)
	_check(_actor().pose_mix==0.0,"Latest repeated Tab")
	for n in 3: await _key(KEY_RIGHT,2)
	await _frames(18)
	_check(_actor().expression==0 and _actor().expression_mix==1.0,"Latest repeated expression")
	await _key(KEY_F3)
	_check(_capture("wire").actor_state.wire,"Wire on")
	await _key(KEY_F3)
	_check(not _actor().wire,"Wire off")
	await _key(KEY_F4)
	var a:=_capture("paused")
	await _frames(14)
	var b:=_capture("held")
	_check(a.actor_state.paused and a.png==b.png and a.actor_state.t==b.actor_state.t,"Pause")
	await _key(KEY_PERIOD)
	var c:=_capture("step")
	_check(c.actor_state.paused and is_equal_approx(float(c.actor_state.t)-float(a.actor_state.t),1.0/60.0) and a.png!=c.png,"Step")
	await _key(KEY_TAB)
	_check(_capture("paused_pose").actor_state.pose_mix==1.0,"Immediate pose while paused")
	await _key(KEY_R)
	var reset:=_capture("restart").actor_state as Dictionary
	_check(reset.auto and not reset.paused and reset.t<0.1 and reset.expression==0 and reset.pose==0,"Restart")
	_check(reset.voice and reset.voice_active and reset.voice_playing,"Replay speech")
	await _frames(54)
	var active:=_capture("talking").actor_state as Dictionary
	_check(active.voice_playing and active.mouth>0.01,"Living speech")
	await _key(KEY_F4)
	var paused:=_capture("talking_pause").actor_state as Dictionary
	await _frames(10)
	var hold:=_capture("talking_hold").actor_state as Dictionary
	_check(paused.paused and not paused.voice_playing and paused.voice_clock==hold.voice_clock
		and records.talking_pause.png==records.talking_hold.png,"Speech pause")
	await _key(KEY_PERIOD)
	var single:=_capture("talking_step").actor_state as Dictionary
	_check(single.paused and not single.voice_playing and is_equal_approx(single.voice_clock-hold.voice_clock,1.0/60.0),"Silent step")
	await _key(KEY_F4)
	_check(_actor().voice_playing and _actor().voice_clock>single.voice_clock,"Resume speech")
	await _key(KEY_V)
	var off:=_capture("voice_off").actor_state as Dictionary
	_check(not off.voice and not off.voice_playing and off.mouth==0.0,"V off")
	await _key(KEY_R)
	_check(not _actor().voice and _actor().t<0.1 and _actor().mouth==0.0,"Muted restart")
	await _key(KEY_F4)
	await _key(KEY_V)
	_check(_actor().voice and not _actor().voice_playing and _actor().paused,"V on while paused")
	await _key(KEY_F4)
	await _frames(53)
	var resumed:=_capture("voice_resumed").actor_state as Dictionary
	_check(resumed.voice and resumed.voice_playing,"Resume after V")
	await _key(KEY_TAB,2)
	await _key(KEY_RIGHT,7)
	var layered:=_capture("voice_gesture_face").actor_state as Dictionary
	_check(layered.voice_playing and layered.pose_mix>0.0 and layered.pose_mix<1.0
		and layered.expression_mix>0.0 and layered.expression_mix<1.0,"Voice with gesture and expression")
	await _key(KEY_V)
	_check(not _actor().voice and not _actor().voice_playing,"V off during gesture")
	await _key(KEY_V)
	_check(_actor().voice and _actor().voice_playing and _actor().voice_clock<0.1,"V on during gesture")
	await _title(KEY_ESCAPE,1,"winter_return")
	_check(records.winter_frozen.png==records.winter_return.png,"Winter pixels restored")
	await _key(KEY_F4)
	await _key(KEY_KP_0)
	_check(_capture("numpad").actor and _actor().voice and _actor().voice_playing,"Numpad entry")
	await _title(KEY_0,1,"zero_return")
	await _key(KEY_0)
	await _title(KEY_9,14,"group")
	await _key(KEY_0)
	await _title(KEY_1,0,"summer")
	await _key(KEY_0)
	await _title(KEY_2,1,"second_return")

func _perf() -> void:
	var assets:=["background/bg41.png","face/asu02.png","face/asu02j.png","face/asu02c_face.png","face/asu02n_face.png","face/asu02a_fringe.png"]
	details.cached={}
	var before: Array[bool]=[]
	for path in assets: before.append(ResourceLoader.has_cached("res://art/actor/"+path))
	details.cached.before=before
	var voice_resource:="res://actor/voice/asuka.wav"
	details.voice_cached_before=ResourceLoader.has_cached(voice_resource)
	var tap:=AudioEffectCapture.new()
	tap.buffer_length=2.0
	var effect_index:=AudioServer.get_bus_effect_count(0)
	AudioServer.add_bus_effect(0,tap)
	var raw:=FileAccess.open(out+"/master.f32",FileAccess.WRITE)
	tap.clear_buffer()
	details.mix_rate=AudioServer.get_mix_rate()
	var start:=Time.get_ticks_usec()
	await _key(KEY_0,0)
	details.entry_us=Time.get_ticks_usec()-start
	await _frames(25)
	_check(_capture("start",false).actor,"Performance entry")
	var studio:=weakref(main.get_node("ActorStudio")) as WeakRef
	var rig:=weakref(main.get_node("ActorStudio/Asuka")) as WeakRef
	var front:=weakref(main.get_node("ActorStudio/Asuka/HandAndCuff")) as WeakRef
	details.voice_cached_active=ResourceLoader.has_cached(voice_resource)
	var active:Array[bool]=[]
	for path in assets: active.append(ResourceLoader.has_cached("res://art/actor/"+path))
	details.cached.active=active
	var batch:Array[int]=[]
	var prev:=Time.get_ticks_usec()
	var prev_t:=float(_actor().t)
	var voice_log:Array=[]
	while float(_actor().t)-prev_t<12.5 and batch.size()<3000:
		await _frames(1)
		var now:=Time.get_ticks_usec()
		batch.append(now-prev)
		prev=now
		_drain(tap,raw)
		if batch.size()%3==1:
			var st:=_actor()
			voice_log.append([st.t,st.voice_clock,st.voice_time,st.mouth,st.voice_playing,raw.get_position()/8])
	details.frame_usec=batch
	details.start_t=prev_t
	details.voice_log=voice_log
	_check(not _actor().voice_playing and not _actor().voice_active and _actor().mouth==0.0,"One speech only")
	_capture("end",false)
	var turns:Array=[]
	for idx in 6:
		var samples:Array[int]=[]
		prev=Time.get_ticks_usec()
		_event(KEY_TAB,true)
		while samples.size()<180:
			await _frames(1)
			_drain(tap,raw)
			var now:=Time.get_ticks_usec()
			samples.append(now-prev)
			prev=now
			if samples.size()==1: _event(KEY_TAB,false)
			if _actor().pose_mix==float(1-idx%2): break
		_check(_actor().pose_mix==float(1-idx%2),"Live turn "+str(idx))
		turns.append(samples)
	details.manual_usec=turns
	details.replay_frame=raw.get_position()/8
	await _key(KEY_R,1)
	await _frames(54)
	_drain(tap,raw)
	_check(_actor().voice_playing,"Replay before exit")
	details.exit_frame=raw.get_position()/8
	await _key(KEY_ESCAPE,8)
	await _frames(23)
	_drain(tap,raw)
	raw.close()
	details.dropped=tap.get_discarded_frames()
	AudioServer.remove_bus_effect(0,effect_index)
	details.voice_cached_after=ResourceLoader.has_cached(voice_resource)
	details.foreground_freed=front.get_ref()==null
	_check(details.dropped==0 and details.foreground_freed and not details.voice_cached_after,"Speech and hand lifetime")
	_check(not _capture("exit",false).actor,"Performance exit")
	details.cached.assets=assets
	var after:Array[bool]=[]
	for path in assets: after.append(ResourceLoader.has_cached("res://art/actor/"+path))
	details.cached.after=after
	details.studio_freed=studio.get_ref()==null
	details.rig_freed=rig.get_ref()==null
	_check(not before.has(true) and not active.has(false) and not after.has(true),"Texture lifetime")
	_check(details.studio_freed and details.rig_freed,"Actor lifetime")

func _drain(tap:AudioEffectCapture,raw:FileAccess) -> void:
	var available:=tap.get_frames_available()
	if available>0:
		raw.store_buffer(tap.get_buffer(available).to_byte_array())

func _movie() -> void:
	if not _actor().get("ready",false):
		errors.append("Direct actor demo did not start")
		return
	var dir:=out+"/frames/"
	_event(KEY_R,true)
	await _frames(1)
	_event(KEY_R,false)
	var footprint:=0
	var ack:=0
	var seq: Array = []
	var speech:Array=[]
	for frame in count:
		var s:=_actor()
		if not s.get("ready",false) or not s.auto or s.wire or s.hints or s.paused:
			errors.append("Presentation flags at %d"%frame)
			return
		if frame==0: details.start=s.t
		if absf(float(s.t)-float(details.start)-float(frame)/60.0)>0.0001:
			errors.append("Playback clock at %d"%frame)
			return
		if frame%30==0 or frame in [57,135,236,308,462,608,count-1]:
			_capture("frame-%04d"%frame,false)
		seq.append([s.t,s.pose_mix,s.expression,s.expression_mix,s.blink,s.breath])
		speech.append([s.t,s.mouth,s.voice_clock,s.voice_playing,s.voice_active])
		var wait_start:=Time.get_ticks_msec()
		while frame-ack>=3:
			if Time.get_ticks_msec()-wait_start>12000:
				errors.append("Encoder timeout %d"%frame)
				return
			OS.delay_msec(2)
			if FileAccess.file_exists(dir+"ack"):
				var marker:=FileAccess.open(dir+"ack",FileAccess.READ)
				if marker:
					ack=maxi(ack,marker.get_as_text().to_int())
					marker.close()
		var img := root.get_texture().get_image()
		img.convert(Image.FORMAT_RGB8)
		var fp := FileAccess.open(dir+str(frame%3)+".bin",FileAccess.WRITE)
		fp.store_buffer(img.get_data())
		fp.store_32(frame+1)
		fp.close()
		footprint=maxi(footprint,frame+1-ack)
		if frame+1<count: await _frames(1)
	details.fields=["t","pose_mix","expression","expression_mix","blink","breath"]
	details.rows=seq
	details.speech=speech
	details.max_buffers=footprint

