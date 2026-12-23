extends Node
const Store=preload("res://formal/player_storage.gd")
const Hub=preload("res://system/hub.gd")
const Domain=preload("res://formal/progress_domain.gd")
var values={"auto_save":"章节和选择前","show_tips":false,"quick_count":4,"mute_unfocused":false}
var _state={}
var _overlay=null
var _restoring=false
var _storage_busy=false
var _prelude_restore_pending=false
var _gallery_recall
var _navigation
var _history
var messages=[]
var writes=[]
var partial=false
var h
var report={}
func active():return false
func _prelude_active():return false
func _reference(state):return state
func _node_id(ref):return ref.scene
func chapter_title(scene):return scene
func can_save():return true
func _slot_access_allowed(_mode):return not _storage_busy and _overlay==null and _state.get("kind") in ["line","choice"]
func storage_feedback(msg):messages.append(msg)
func _bookmark():return {"checkpoint":_state.step}
func _write_slot(key,bm):
	var ok=Store.write(key,bm,{"saved_msec":1000+writes.size()},"personal")
	writes.append([key,bm.checkpoint,ok])
	return {"status":"saved" if ok and not partial else "failed","slot_written":ok,"message":"test"}
func simulate(scene,step,kind="line"):
	_state={"source":"OT","scene":scene,"visit_id":"7","step":step,"kind":kind}
	h._auto_state(_state)
	await get_tree().process_frame
	await get_tree().process_frame
func audio(_path):
	var stream=AudioStreamWAV.new()
	stream.format=AudioStreamWAV.FORMAT_16_BITS
	stream.mix_rate=22050
	var buf=PackedByteArray()
	buf.resize(22050*6)
	stream.data=buf
	stream.loop_end=66150
	return stream
func check_audio():
	var m=load("res://formal/presentation.gd").new()
	add_child(m)
	m.set_process(false)
	m._catalog=self
	var results={}
	var track=m._start_sound("bgm","intro",false,0.25,-6.0)
	m._bgm_successor="loop"
	track.set_meta("ot_track",8)
	track.set_meta("ot_site",928)
	m._set_sound_movie_pause(true)
	results["parked_at_start"]=m._parked_sounds.get("bgm",{}).get("position",-1)>=0.25
	m._set_sound_movie_pause(false)
	results["resume"]=track.playing and not track.stream_paused
	m._retire_sound("bgm",track)
	var loop=m._audio.get("bgm")
	results["handoff"]=loop!=null and loop.playing and loop.get_meta("ot_track")==8 and m._audio_paths.bgm=="loop" and m._bgm_successor.is_empty()
	m._retire_sound("bgm",track)
	results["late_finish_ignored"]=m._audio.get("bgm")==loop
	m._set_sound_movie_pause(true)
	var voice=m._start_sound("voice","voice",false,0.1,-3.0)
	results["voice_held"]=not voice.playing and voice.has_meta("play_on_resume")
	m._paused=true
	m._set_sound_movie_pause(false)
	results["pause_nesting"]=not voice.playing and m._audio_suspended
	m._paused=false
	m._set_sound_movie_pause(false)
	results["voice_resumed"]=voice.playing and not voice.has_meta("play_on_resume")
	m._stop_sound("voice")
	var prior=m._start_sound("bgm","old",false,0.2,-7.0,true)
	var current=m._start_sound("bgm","current",false,0.2,-6.0,true)
	await get_tree().process_frame
	await get_tree().process_frame
	results["late_deferred_ignored"]=m._audio.get("bgm")==current and current.playing and m._audio_paths.bgm=="current" and (not is_instance_valid(prior) or not prior.playing)
	m._set_sound_movie_pause(true)
	m._stop_sound("bgm")
	m._set_sound_movie_pause(false)
	results["stopped_while_parked"]=m._audio.is_empty() and m._parked_sounds.is_empty() and m._audio_paths.is_empty()
	m._catalog=null
	m.queue_free()
	report["audio"]=results
func _ready():
	call_deferred("run")
func run():
	var dir=OS.get_environment("QA_ROOT").replace("\\","/").simplify_path()
	if not "/翼重制后端-20261218/" in dir or DisplayServer.get_name()!="headless" or AudioServer.get_driver_name()!="Dummy" or OS.get_user_data_dir().replace("\\","/").simplify_path()!=dir.path_join("roaming/Wingless/Candidate-20261212-RC02"):
		get_tree().quit(3)
		return
	_gallery_recall=self
	_navigation=self
	_history=self
	h=Hub.new()
	h.ui=self
	h.host=self
	add_child(h)
	var lease=Domain.acquire_write_lease(Store.save_root())
	if lease.is_empty():
		get_tree().quit(4)
		return
	await simulate("scene1","line-1")
	report["chapter_after_failure"]=[h._auto_scene,writes.duplicate(true)]
	Domain.release_write_lease(lease)
	await simulate("scene1","line-2")
	await simulate("scene1","line-3")
	report["chapter_after_release"]=writes.duplicate(true)
	values.auto_save="选择前"
	lease=Domain.acquire_write_lease(Store.save_root())
	await simulate("scene1","choice-7","choice")
	report["choice_after_failure"]=h._auto_choice
	Domain.release_write_lease(lease)
	await simulate("scene1","choice-7","choice")
	await simulate("scene1","choice-7","choice")
	report["choice_after_release"]=writes.duplicate(true)
	values.auto_save="每章"
	partial=true
	await simulate("scene2","line-4")
	partial=false
	await simulate("scene2","line-5")
	report["all_writes"]=writes
	report["feedback"]=messages
	var origin=Store.read_slot("slot-20",{})
	var data=origin.get("payload",{})
	var hist=data.get("history",{})
	report["sample"]=[data.get("schema",""),hist.get("schema",""),typeof(hist.get("parts")),not data.is_empty()]
	if hist.get("schema")=="formal-navigation-history/4":
		var valid=Store.write("slot-21",data,{"saved_msec":4001},"personal")
		var good=Store.read_slot("slot-21",{})
		report["clone"]=[valid,good.get("generation",{}).get("sequence",0),not good.get("payload",{}).is_empty()]
		var corrupted=data.duplicate(true)
		corrupted.history.parts={"schema":"incomplete"}
		var invalid=Store.write("slot-21",corrupted,{"saved_msec":4002},"personal")
		var fallback=Store.read_slot("slot-21",{})
		report["bad_over_good"]=[invalid,fallback.get("generation",{}).get("sequence",0),fallback.get("backup_recovered",false),Store.ranking_headers("slot-21").size()]
		var fresh=Store.write("slot-22",corrupted,{},"personal")
		report["bad_empty"]=[fresh,Store.has_revision("slot-22"),not Store.read_slot("slot-22",{}).is_empty()]
	report["empty_payload"]=[Store.write("slot-23",{},{},"personal"),Store.has_revision("slot-23"),not Store.read_slot("slot-23",{}).is_empty()]
	report["inactive_rejected"]=not Store.write("slot-25",{"v":1},{},"cleared")
	report["protected"]=[Store.write("slot-24",{"v":1},{},"personal"),Store.annotate("slot-24","protected",true,1,"personal"),not Store.write("slot-24",{"v":2},{},"personal"),Store.read("slot-24").get("v",0)]
	var player_code=load("res://formal/player.gd")
	report["player_loaded"]=player_code != null and player_code.can_instantiate()
	var start=writes.size()
	lease=Domain.acquire_write_lease(Store.save_root())
	for n in 5:
		await simulate("scene3","retry-"+str(n))
	Domain.release_write_lease(lease)
	report["held_write_attempts"]=writes.size()-start
	await simulate("scene4","next-chapter")
	report["no_starvation"]=writes.back().duplicate()
	_state={"scene":"skipScene","step":"superseded","kind":"line","source":"OT","visit_id":"42"}
	h._auto_state(_state)
	await simulate("scene5","new-event")
	report["event_replaced"]=writes.back().duplicate()
	var old_size=writes.size()
	_state={"scene":"scene6","step":"late","kind":"line","source":"OT","visit_id":"42"}
	h._auto_state(_state)
	_storage_busy=true
	await get_tree().process_frame
	await get_tree().process_frame
	report["busy_overlap"]=[writes.size()-old_size,_storage_busy]
	_storage_busy=false
	await simulate("scene6","ready")
	report["after_busy"]=writes.back().duplicate()
	var keys=["quick","quick-02","quick-03","quick-04"]
	for i in keys.size():
		Store.write(keys[i],{"counter":i},{"saved_msec":2000+i},"personal")
	report["bank"]=[h.latest_quick(),h.next_quick()]
	Store.annotate("quick","protected",true,1,"personal")
	report["bank_locked"]=h.next_quick()
	var timings=[]
	for repeat in 8:
		var began=Time.get_ticks_usec()
		var found=h.latest_quick()
		timings.append(Time.get_ticks_usec()-began)
		if found!="quick-04":report["mismatch"]=true
	report["single_scan_us"]=timings
	report["same_mode_switch_denied"]=Store.prepare_mode_switch("personal").is_empty()
	await check_audio()
	check_pictures(dir.path_join("fixtures"))
	var start_key_count=0
	for row in player_code.get_script_method_list():
		if row.name=="_quick_load":start_key_count=row.args.size()
	report["quick_args"]=start_key_count
	var prefill=[]
	for i in range(1,7):
		var key="auto-%02d"%i
		if not Store.has_revision(key):
			Store.write(key,{"checkpoint":"prepared"},{"saved_msec":1200+i},"personal")
		var rev=Store.metadata(key,"personal",false).get("sequence",0)
		prefill.append(Store.annotate(key,"protected",true,rev,"personal"))
	report["protected_set"]=prefill
	var prior_size=writes.size()
	await simulate("scene7","all-locked")
	report["full_no_overwrite"]=(writes.size()==prior_size and h._pick([2],true)=="")
	var first=Store.metadata("auto-01","personal",false).get("sequence",0)
	report["unlock_ok"]=Store.annotate("auto-01","protected",false,first,"personal")
	await get_tree().create_timer(3.1).timeout
	await simulate("scene7","unlocked")
	report["post_unlock"]=writes.back().duplicate()
	var file=FileAccess.open(dir.path_join("report.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify(report,"  "))
	file.close()
	get_tree().quit()
