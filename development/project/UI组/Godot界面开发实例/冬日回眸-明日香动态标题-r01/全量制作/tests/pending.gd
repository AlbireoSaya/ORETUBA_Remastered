extends RefCounted

var host:SceneTree
var trace:=[]

func mark(label:String)->Dictionary:
	var s:Dictionary=host.state()
	trace.append({"name":label,"id":s.id,"shown":s.stage.id,"wait":s.stage.pose_wait,
		"pending":s.stage.pose_pending,"paused":s.paused,"time":s.t,"voice":s.audio})
	return s

func key(code:int,label:String)->Dictionary:
	for down:bool in [true,false]:
		var ev:=InputEventKey.new()
		ev.pressed=down
		ev.keycode=code
		ev.physical_keycode=code
		Input.parse_input_event(ev)
	Input.flush_buffered_events()
	return mark(label)

func run(tree:SceneTree)->Array:
	host=tree
	host.main.action("gallery")
	host.check(host.main.gallery_choose("portrait:asu02"),"Start on Asuka")
	await host._frames(6)
	var start:=key(KEY_F4,"stop")
	host.check(start.paused and start.stage.id=="portrait:asu02","Start paused")
	var request:=key(KEY_TAB,"request")
	host.check(request.stage.pose_pending and request.id!=start.id,"Pending tab")
	for i in 4:key(KEY_PERIOD,"step")
	var before:=mark("pending")
	var replay:=key(KEY_R,"restart")
	host.check(replay.t==0.0 and replay.audio.playing and replay.stage.pose_wait==before.stage.pose_wait and replay.stage.id==start.id,"Replay does not skip pending cut")
	key(KEY_F4,"refreeze")
	await host._frames(7)
	host.check(mark("held").stage.pose_wait==before.stage.pose_wait,"Hold through replay")
	for i in 5:
		var s:=key(KEY_PERIOD,"finish")
		host.check(s.stage.id==(start.id if i<4 else request.id) and not s.audio.playing,"Finish original deadline")
	await host._frames(2)
	var from_id:String=host.state().stage.id
	var last:Dictionary
	for i in 3:
		last=key(KEY_TAB,"rapid")
		host.check(last.stage.pose_pending and last.stage.id==from_id,"Fast pause selection")
	var muted:=key(KEY_V,"mute")
	host.check(not muted.audio.playing and not muted.audio.enabled and muted.stage.mouth==0.0,"Voice stop during wait")
	var rearmed:=key(KEY_V,"re-arm")
	host.check(not rearmed.audio.playing and rearmed.audio.enabled and rearmed.stage.pose_pending,"Silent while paused")
	for i in 9:
		var s:=key(KEY_PERIOD,"last")
		host.check(s.stage.id==(from_id if i<8 else last.id) and s.stage.pose_pending==(i<8),"Fast selection deadline")
	key(KEY_TAB,"pending on exit")
	host.main.gallery_command("back")
	await host._frames(5)
	host.check(host.state().is_empty(),"Return to title")
	host.main.action("gallery")
	await host._frames(3)
	var renewed:=mark("re-entry")
	host.check(not renewed.stage.pose_pending and renewed.stage.id==renewed.id,"Return with whole pose")
	host.main.gallery_command("back")
	await host._frames(4)
	return trace
