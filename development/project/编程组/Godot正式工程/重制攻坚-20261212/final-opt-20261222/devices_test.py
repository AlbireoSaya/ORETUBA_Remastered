"""Exercise real optional devices on a cleared, all-ages, isolated Windows title."""
from routes import *

TRIAL=r'''
	data.profile=game._navigation._history.progress_mode
	data.all_ages=game.all_ages_enabled()
	if not check(data.all_ages and data.profile=="cleared" and not game._playing,"profile"):
		finish()
		return
	var host=game._presentation
	data.time=Time.get_ticks_usec()
	data.full=game._presentation_is_full
	if not check(host._ota_notice==null and not host.ota_notice_active() and host._r24_present._stage==null and game._ui._album==null,"no room owners"):
		finish()
		return
	if not check(host._catalog!=null,"catalog"):
		finish()
		return
	data.picture=host._catalog.picture_library_status()
	var row=load("res://formal/ui/log_voice.gd")
	var voice=load("res://formal/np_r10_audio.gd")
	check(row.NPAudio.VOICE_LANE==voice.VOICE_LANE and row.NPAudio.SNAPSHOT_SCHEMA==voice.SNAPSHOT_SCHEMA and row.NPAudio.REQUEST_KEYS==voice.REQUEST_KEYS,"validator fields")
	var prelude:Object=row._prelude_audio(null)
	check(is_instance_valid(prelude) and prelude==row._prelude_audio(null) and prelude.get_script().resource_path=="res://formal/prelude_audio_runtime.gd","bound history")
	if not data.errors.is_empty():
		finish()
		return
	var prior_pause:bool=host._paused
	check(host._otr_front==null and host._np_stage==null and host._np_bound and host._np_media._rows.size()==2349 and not host.has_node("NPR10AudioClock"),"no devices")
	await trial_coda(host)
	host.set_paused(prior_pause)
	await trial_notices(host)
	check(host._np_stage==null and host._otr_front==null and not host.np_r10_owns_input() and not host.np_r10_voice_active(),"no cross talk")
	host.set_paused(true)
	var room:Control=host._np_r10
	check(room==host._np_stage and not room.visible and room._paused and room._audio._paused and room._media==host._np_media and room._media._catalog==host._catalog and room.get_index()+1==host._movie.get_index(),"attachment")
	host.set_paused(false)
	check(not room._paused and not room._audio._paused and room.snapshot().is_empty() and room._audio._clock==host.get_node("NPR10AudioClock") and room==host._np_r10,"single clock")
	host.set_paused(prior_pause)
	var marked={"otr_20a_live_v1":{}}
	check(not host.stage_entry_validate_snapshot({},marked) and not host.stage_entry_validate_snapshot({"otr_20a_checkpoint_v1":{}},{}) and host._otr_front!=null,"wrong pair")
	check(host._otr_live_visual==host._otr_front and host._otr_front.dispatcher==null and not host._otr_front.running,"no binding")
	check(game._ui._album==null and not game._playing and game.all_ages_enabled(),"isolated")
	finish()


func trial_coda(host)->void:
	var root:String=load("res://formal/data_paths.gd").root()
	var device=host._r24_present
	var bad:Dictionary=device.preflight_reading(host,{},{"otr_r24_bookmark_v1":{}},{},root)
	check(bad.get("reason")=="r24_bookmark_source_pair_invalid" and device.preflight_reading(host,{},{},{},root)=={"ok":true} and device._stage==null,"r24 guard")
	var info:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(root.path_join("otr-r24/source-evidence.json")))
	var token:=""
	for entry:Dictionary in info.ordered_records:
		if entry.pc==146:token=entry.sha256
	if not check(token.length()==64,"title proof"):return
	var stamp={"source":"OTR","scene":"s03_24.tob","source_pc":146,"record_sha256":token,
			"source_owner":"R24QA","actual_source_cursor":true,"actual_source_owner":true,"epoch":"test-epoch","visit_id":"test-visit","frame_id":"test-frame"}
	var action={"command":"otr.r24_source","args":{"operation_id":"instruction","cursor":stamp,"frame":{"role":"ordinary"},"epoch":stamp.epoch,"visit_id":stamp.visit_id}}
	var where={"source":"OTR","scene":stamp.scene,"epoch":stamp.epoch,"visit_id":stamp.visit_id,"step":"qa"}
	var foreign:Dictionary=where.merged({"epoch":"different"},true)
	var fail:Dictionary=await host._execute(foreign,action,{})
	if not check(fail.get("status")=="r24_cursor_changed" and device._stage==null,"r24 foreign"):return
	var first_stage
	# The real predecessor is a completed black fade in R23A, not an
	# uninitialized title canvas. Also make sure an unsettled stage fails.
	host.set_paused(true)
	var rejected:Dictionary=await host._execute(where,action,{})
	if not check(rejected.get("status")=="r24_previous_scene_did_not_release_the_stage" and device._owner.is_empty(),"blocked stage"):return
	host.set_paused(false)
	for i in 2:
		host._stage._fade.color=Color.BLACK
		if not check(not host._stage._paused and host._stage._sprite_nodes.is_empty(),"black transition "+str(i)):return
		var now:=Time.get_ticks_usec()
		var got:Dictionary=await host._execute(where,action,{})
		data["coda"+str(i)]=[got.get("status"),Time.get_ticks_usec()-now]
		check(host._stage._fade.color.a==0 and not host._stage._chapter_visual()._capture().get("background",{}).is_empty(),"front "+str(i))
		if not check(got.get("status")=="r24_native_scene_label_entered" and got.get("r24_source_sha256")==token and got.get("ok") and device._stage._pins.size()==7 and device._stage.get_script().resource_path=="res://formal/r24_stage.gd" and device._stage!=first_stage,"stage "+str(i)):return
		first_stage=device._stage
		device.retire(host)
		check(device._stage!=first_stage and device._owner.is_empty() and device._audio.epoch.is_empty(),"retire "+str(i))
		await get_tree().process_frame


var _received:Dictionary={}
func dispatch_notice(host,ref:Dictionary,action:Dictionary)->void:
	_received=await host._execute(ref,action,{})


func trial_notices(host)->void:
	var catalog=load("res://formal/ota_notice_data.gd")
	data.notices=[]
	data.expected=catalog.ROWS.size()
	var original:bool=host._paused
	host.set_paused(true)
	var first:Control
	var i:=0
	for scene:String in catalog.ROWS:
		var source:Dictionary=catalog.ROWS[scene]
		var id:="ota:%s:%d" % [scene,source.site]
		var ref={"source":"OTA","scene":scene,"step":id,"epoch":"ota","visit_id":"attempt"}
		var action={"id":id,"command":"ota.service.notice","origin":{"system":"OTA","source_sha256":source.tob,
			"site":{"coordinate":"TOB_FILE","offset":source.site,"record_sha256":source.record}},"args":{"stage":"modal","se_enabled":false}}
		_received={}
		var now:=Time.get_ticks_usec()
		dispatch_notice(host,ref,action)
		var view:Control=host._ota_notice
		if i==0:first=view
		if not check(view!=null and view==first and view._live and view.visible and host.ota_notice_active() and view.get_index()+1==host._ota_staff.get_index() and view._canvas.get_child_count()>0,"show "+scene):
			data.invalid=_received
			if view!=null:view.cancel()
			break
		var input:=InputEventKey.new()
		input.keycode=KEY_ESCAPE
		input.pressed=true
		if i==0:
			host.request_ota_notice_input(input)
			await wait_s(.22)
			check(view._paused and not view._ready_for_input and host.ota_notice_active(),"pause")
			host.set_paused(false)
		if not check(await wait_until(func()->bool:return view._ready_for_input,1450),"settle "+scene):
			view.cancel()
			break
		await RenderingServer.frame_post_draw
		if i%3==0:view.cancel()
		elif i%3==1:host.request_ota_notice_input(input)
		else:
			for down:bool in [true,false]:
				var event:=InputEventMouseButton.new()
				event.button_index=MOUSE_BUTTON_LEFT
				event.position=view._button.get_global_rect().get_center()
				event.pressed=down
				host.request_ota_notice_input(event)
		var receipt:Dictionary=_received.duplicate()
		var intended:int=[-1,0,1][i%3]
		if not check(not host.ota_notice_active() and not view.visible and view._button==null and view._canvas.get_child_count()==0 and receipt.get("released")==true and receipt.get("native_result")==intended and receipt.get("ok")==(intended!=-1),"return "+scene):
			data.invalid=receipt
			view.cancel()
			break
		data.notices.append([scene,Time.get_ticks_usec()-now,intended])
		action.origin.site.record_sha256="wrong"
		var blocked:Dictionary=await host._execute(ref,action,{})
		if not check(blocked.get("status")=="ota_notice_wrong_source" and not view.visible,"source "+scene):break
		i+=1
	host.set_paused(original)
	check(data.notices.size()==data.expected and data.expected>=15 and not host.ota_notice_active(),"notice set")
'''

def observe(label):
    t=script_for('journey')
    at=t.index('func drive()->void:')
    t=t[:t.index('\tawait wait_s(.45)',at)]+TRIAL+'\n\n'+t[t.index('func home('):t.index('func opening(')]
    raw=versioned(diagnose(t),False).encode()
    r=run_case(label,'devices',raw,97,extra={'WFO_MOUNT':'1'})
    print(label,r['expected'],r['coda0'],r['coda1'],len(r['notices']),r['picture'])
if __name__=='__main__':observe(*sys.argv[1:])
