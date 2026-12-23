extends "立绘采样.gd"
# Only the common lifecycle, keyboard helpers and deterministic movie writer are inherited.
# CUT has no intermediate arm, pose interpolator, or motion-blur diagnostic.
func _landmarks() -> Dictionary:
	return {}

func _arm_landmarks() -> Dictionary:
	var rig := main.get_node("ActorStudio/Asuka")
	_check(not rig.has_node("HandAndCuff") and not rig.has_method("set_motion_blur"),"Legacy turn path")
	return {}

func _digest_view() -> String:
	var img := root.get_texture().get_image()
	img.convert(Image.FORMAT_RGB8)
	var ctx := HashingContext.new()
	ctx.start(HashingContext.HASH_SHA256)
	ctx.update(img.get_data())
	return ctx.finish().hex_encode()

func _sweep(_quick:bool) -> void:
	var t:=0.0
	var evidence: Array=[]
	for frame in 631:
		if frame>=300 and frame<=330 or frame>=600:
			var k:=frame%300
			var source:=int(frame>=600)
			var expected:=source if k<9 else 1-source
			var label:="frame-%04d"%frame
			var snap:={"actor":true,"t":t,"voice":true}
			main.probe_pose(snap)
			await _frames(3)
			var auto:=_actor()
			var actual:=_digest_view()
			_check(auto.pose_mix==float(expected) and auto.pose_pending==(k<9),label+" automatic")
			_check(absf(auto.pose_wait-maxf(0.0,(9-k)/60.0))<0.00001,label+" wait")
			if k in [0,7,8,9,10,12,18,30]:
				_capture(label)
			snap.pose=expected
			main.probe_pose(snap)
			await _frames(3)
			var forced:=_actor()
			var reference:=_digest_view()
			_check(forced.pose_mix==float(expected) and not forced.pose_pending,label+" forced")
			_check(reference==actual,label+" differs from pure pose")
			var other:=""
			if k in [8,9]:
				snap.pose=1-expected
				main.probe_pose(snap)
				await _frames(3)
				other=_digest_view()
				_check(other!=actual,label+" opposite pose identical")
			evidence.append({"frame":frame,"expected":expected,"automatic":actual,"reference":reference,
				"opposite":other,"pose":auto.pose,"pose_mix":auto.pose_mix,"pending":auto.pose_pending,
				"wait":auto.pose_wait,"mouth":auto.mouth,"blink":auto.blink,"breath":auto.breath})
		t+=1.0/60.0
	details.pairs=evidence
	for x in [0.1,0.9]:
		main.probe_pose({"actor":true,"t":5.10,"pose_mix":x})
		await _frames(3)
		_check(_actor().pose_mix==float(x>0.5) and not _actor().pose_pending,"Forced fractional input")

func _log_step(label:String) -> Dictionary:
	var a:=_actor()
	_check(a.pose_mix==0.0 or a.pose_mix==1.0,label+" fractional pose")
	_check(a.pose_pending==(float(a.pose)!=a.pose_mix),label+" pending")
	_check(a.pose_wait>=0.0 and a.pose_wait<=0.150001,label+" countdown")
	details.keys.append({"key":label,"t":a.t,"pose":a.pose,"shown":a.pose_mix,"pending":a.pose_pending,
		"remaining":a.pose_wait,"paused":a.paused,"mouth":a.mouth,"voice":a.voice,"playing":a.voice_playing,
		"blink":a.blink,"breath":a.breath,"expression":a.expression,"blend":a.expression_mix})
	return a

func _manual(label:String, init:int, together:=false) -> void:
	var start:=float(_actor().t)
	_event(KEY_TAB,true)
	if together:
		_event(KEY_RIGHT,true)
		_event(KEY_B,true)
	for i in range(1,16):
		await _frames(1)
		if i==1:
			_event(KEY_TAB,false)
			if together:
				_event(KEY_RIGHT,false)
				_event(KEY_B,false)
		var a:=_log_step(label+str(i))
		_check(absf(a.t-start-float(i)/60.0)<0.0001,label+" clock "+str(i))
		_check(a.pose_mix==float(init if i<9 else 1-init) and a.pose_pending==(i<9),label+" delay "+str(i))
		if together:
			_check(absf(a.expression_mix-smoothstep(0.0,0.23,float(i)/60.0))<0.00015,label+" face "+str(i))
			_check(a.voice_playing,label+" audio")
			if i==7: _check(a.blink>0.2 and a.mouth>0.01,label+" blink/mouth")
		if i in [8,9]: _capture(label+str(i))

func _controls() -> void:
	details.keys=[]
	await _key(KEY_0,3)
	var entry:=_capture("entry")
	_check(entry.actor and entry.actor_state.voice_playing,"Entry")
	await _key(KEY_R,0)
	await _frames(48)
	await _manual("raise",0,true)
	await _manual("lower",1)
	for count_taps in [2,3]:
		for i in range(18):
			if i<3*count_taps and i%3<2: _event(KEY_TAB,i%3==0)
			await _frames(1)
			var a:=_log_step("taps%d_%d"%[count_taps,i+1])
			_check(a.pose_mix==float(count_taps==3 and i>=14),"Latest intent "+str(i+1))
	_check(_actor().pose_mix==1.0,"Third press")
	await _key(KEY_TAB,2)
	var lock:=_log_step("before_pause")
	await _key(KEY_F4,2)
	var frozen:=_capture("frozen")
	details.lock_hash=_digest_view()
	await _frames(10)
	var later:=_capture("held",false)
	_check(frozen.actor_state==later.actor_state and lock.t==later.actor_state.t and _digest_view()==details.lock_hash,"Pause")
	_check(frozen.actor_state.paused and frozen.actor_state.pose_pending and not frozen.actor_state.voice_playing,"Hold pending")
	for i in range(4,10):
		await _key(KEY_PERIOD,1)
		var a:=_log_step("step"+str(i))
		_check(a.paused and not a.voice_playing and a.pose_mix==float(i<9),"Step "+str(i))
		if i in [8,9]: _capture("step"+str(i))
	await _key(KEY_TAB)
	_check(_actor().paused and _actor().pose_pending and absf(_actor().pose_wait-0.15)<0.00001,"Paused Tab")
	await _key(KEY_F4,3)
	_check(_log_step("resumed").voice_playing and _actor().pose_pending,"Resume pending")
	await _key(KEY_V,0)
	_check(_log_step("muted").pose_pending and not _actor().voice and _actor().mouth==0.0,"Mute pending")
	await _key(KEY_V,0)
	_check(_log_step("unmuted").pose_pending and _actor().voice_playing,"Unmute pending")
	await _frames(3)
	_check(_log_step("after_v").pose_mix==1.0 and not _actor().pose_pending,"V altered pending")
	await _key(KEY_TAB,2)
	_check(_log_step("before_r").pose_pending,"Pending restart")
	await _key(KEY_R,1)
	var reset:=_log_step("after_r")
	_check(reset.auto and reset.pose_mix==0.0 and not reset.pose_pending and reset.t<0.05 and reset.voice_playing,"R")
	await _key(KEY_TAB,1)
	_check(_log_step("before_exit").pose_pending,"Pending exit")
	await _key(KEY_ESCAPE,6)
	_check(not main.has_node("ActorStudio") and not main.probe_state().actor,"Exit")
	await _key(KEY_KP_0,12)
	var again:=_log_step("reenter")
	_check(again.auto and not again.pose_pending and again.pose_mix==0.0 and again.voice_playing,"Reentry")
	await _key(KEY_0,6)
	_check(not main.has_node("ActorStudio") and not main.probe_state().actor,"Second exit")
	_capture("title")

func _perf() -> void:
	await _key(KEY_0,6)
	_capture("entry",false)
	var actor:=weakref(main.get_node("ActorStudio")) as WeakRef
	var rig:=weakref(main.get_node("ActorStudio/Asuka")) as WeakRef
	details.turns=[]
	var dt:Array=[]
	var last:=Time.get_ticks_usec()
	for turn in 4:
		var t:=float(_actor().t)
		_event(KEY_TAB,true)
		var row:Array=[]
		for i in 30:
			await _frames(1)
			var now:=Time.get_ticks_usec()
			dt.append(now-last)
			last=now
			if i==0: _event(KEY_TAB,false)
			var a:=_actor()
			var elapsed:=float(a.t)-t
			var target:=1-turn%2
			_check(a.pose_mix==float(target if elapsed+0.000001>=0.15 else 1-target),"Realtime pose "+str(i))
			row.append([elapsed,a.pose_mix,a.pose_wait,a.mouth,a.voice_playing])
		details.turns.append(row)
	details.frame_usec=dt
	await _key(KEY_ESCAPE,8)
	details.studio_freed=actor.get_ref()==null
	details.rig_freed=rig.get_ref()==null
	details.voice_freed=not ResourceLoader.has_cached("res://actor/voice/asuka.wav")
	_check(details.studio_freed and details.rig_freed and details.voice_freed,"Exit resources")

