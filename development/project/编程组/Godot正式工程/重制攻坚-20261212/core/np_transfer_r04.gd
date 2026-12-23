extends SceneTree
## Real Player, real NP credits, original ticket/driver and storage. Read-chapter flags
## are an isolated test fixture. Never touch an existing player profile or any other slot.
const Store:=preload("res://formal/player_storage.gd")
var host
var ui
var checks:Dictionary={}
var trace:Array=[]
var results:Array=[]
var owned:Dictionary={}
var limit:=0
var expected_step:=""
var sequence:Array=[]

func _initialize()->void:
	if DisplayServer.get_name()!="headless" or not OS.get_user_data_dir().replace("\\","/").to_lower().contains("/core/light/"):
		quit(2)
		return
	limit=Time.get_ticks_msec()+135000
	call_deferred("_run")

func mark(tag:String,ok:bool)->bool:
	checks[tag]=ok
	if not ok:printerr("CHECK_FAILED ",tag," at ",host._state.get("step")," ",host._state.get("kind"))
	return ok

func _expired()->bool:
	return Time.get_ticks_msec()>limit

func _key(code:int)->void:
	for pressed in [true,false]:
		var key:=InputEventKey.new()
		key.keycode=code
		key.pressed=pressed
		root.push_input(key,true)

func _owned_path(base:String)->String:
	var local:=ProjectSettings.globalize_path(Store.save_root()).simplify_path().replace("\\","/").to_lower()
	var sandbox:=OS.get_environment("APPDATA").simplify_path().replace("\\","/").to_lower()
	if not local.begins_with(sandbox+"/") or not sandbox.contains("/core/light/"):return ""
	if base not in ["slot-01.a.save","slot-01.b.save","slot-02.a.save","slot-02.b.save"]:return ""
	return Store.save_root().path_join(base)

func _damage(base:String)->bool:
	var path:=_owned_path(base)
	if path.is_empty():return false
	if FileAccess.file_exists(path) and FileAccess.get_sha256(path)!=owned.get(base):return false
	var broken:=FileAccess.open(path,FileAccess.WRITE)
	if broken==null:return false
	broken.store_buffer(PackedByteArray([0x12,0x34,0x56]))
	broken.close()
	return true

func _finish()->void:
	Engine.time_scale=1.
	var ok:=not checks.values().has(false)
	var payload:={"ok":ok,"checks":checks,"trace":trace,"results":results,"driver":sequence}
	var file:=FileAccess.open(OS.get_environment("APPDATA").path_join("np_transfer.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify(payload,"  "))
	file.close()
	print("NP_TRANSFER_R04 ",ok," checks=",checks.size()," ",JSON.stringify(results))
	current_scene=null
	host.queue_free()
	host=null
	ui=null
	await create_timer(.38).timeout
	quit(0 if ok else 1)

func _run()->void:
	host=load("res://formal/player.tscn").instantiate()
	root.add_child(host)
	current_scene=host
	while not host._title_data_initialized and not _expired():await process_frame
	if not mark("startup",host._title_data_initialized and host._available and host._ensure_full_presentation()):
		await _finish()
		return
	ui=host._ui
	ui.values.ask_quick=false
	ui.values.auto_save="关闭"
	ui.values.reduce_motion=true
	ui.values.text_speed=1.
	ui._apply_preferences()
	ui._title_action(0)
	var skip_at:=Time.get_ticks_msec()+600
	while host._state.get("kind") not in ["line","blocked"] and not _expired():
		if host._h12_chapter.visible:host._h12_chapter.release()
		if host._state.get("kind")=="action" and Time.get_ticks_msec()>=skip_at:
			for pressed in [true,false]:
				var edge:=InputEventMouseButton.new()
				edge.button_index=MOUSE_BUTTON_RIGHT
				edge.pressed=pressed
				root.push_input(edge,true)
			skip_at=Time.get_ticks_msec()+3000
		await process_frame
	if not mark("main",host._state.get("kind")=="line" and host._state.get("source")=="OT"):
		await _finish()
		return
	await process_frame
	host._reveal_line()
	expected_step=host._state.step
	var good:={}
	var peer:={}
	for key in ["slot-01","slot-02"]:
		if not mark(key+"_fresh",not Store.has_revision(key) and not _owned_path(key+".a.save").is_empty()):
			await _finish()
			return
		if not mark(key+"_saved",host._write_slot(key,host._bookmark()).status=="saved"):
			await _finish()
			return
		good[key]=key+(".a.save" if FileAccess.file_exists(_owned_path(key+".a.save")) else ".b.save")
		peer[key]=key+(".b.save" if good[key].ends_with(".a.save") else ".a.save")
		owned[good[key]]=FileAccess.get_sha256(_owned_path(good[key]))
	host._show_title(true,false)
	mark("initial_bad_peer",_damage(peer["slot-01"]))
	for key in ["slot-01","slot-02"]:
		if not await _exercise(key,good[key],peer[key]):break
	await _finish()

func _exercise(key:String,good:String,peer:String)->bool:
	var fail:=key=="slot-01"
	var profile:Dictionary=host._session.profile()
	var chapters:Array=[]
	for item in DirAccess.get_files_at("res://formal/np_r10_data"):
		if item.begins_with("a0") and item.ends_with(".json"):chapters.append(item.get_basename())
	profile["np_r10_completed_chapters"]=chapters
	profile["np_asuka_flag1921"]=1
	profile["np_asuka_clear"]=true
	host._session.load_profile(profile)
	ui.feedback.hide()
	ui.feedback.text=""
	Engine.time_scale=12.
	host._begin_product("np-asuka")
	var until:=Time.get_ticks_msec()+47000
	var last:=""
	var skipped:=0
	while not host._np_credits_active() and Time.get_ticks_msec()<until and not _expired():
		var state:Dictionary=host._state
		var point:=str(state.get("step"))
		if last!=point:
			last=point
			trace.append([point,state.get("kind")])
		if host._h12_chapter.visible:host._h12_chapter.release()
		elif state.get("kind") in ["blocked","end","title"] or not host._playing:break
		elif state.get("kind")=="choice":
			var ids:Array=[]
			for opt:Dictionary in state.options:ids.append(opt.id)
			if ui.reader.pending_choice():host._advance()
			elif ids.has("np-work-1"):host._choose("np-work-1")
			elif ids.has("np-read-no") and state.get("step")=="start_oretuba/CODE/8580":
				host._choose("np-read-no")
			elif ids.has("np-read-yes"):
				skipped+=1
				host._choose("np-read-yes")
			else:host._choose(ids[0])
		elif state.get("kind")=="line":host._advance()
		elif state.get("kind")=="action":
			var waiter:Dictionary=host._presentation._np_r10._waiter
			if not waiter.is_empty() and waiter.mode!="credits_roll":_key(KEY_ENTER)
		await process_frame
	Engine.time_scale=1.
	results.append({"key":key,"chapters":chapters.size(),"skipped":skipped,"at":host._state.get("step"),"wait":host._presentation._np_r10._waiter.get("mode")})
	if not mark(key+"_roll",host._np_credits_active() and not host._session.np_r10_active_driver_ticket().is_empty() and host._presentation._np_r10._waiter.get("mode")=="credits_roll"):return false
	var fresh:Dictionary=host._read_slot(key)
	mark(key+"_prior",fresh.get("damaged_peer",false)==fail and fresh.has("payload"))
	var quick:Dictionary=host.request_quick_storage("load")
	mark(key+"_quick",quick.status=="denied" and host._np_driver_transfer.is_empty())
	_key(KEY_F8)
	await process_frame
	if not mark(key+"_f8",host._overlay==host._slots and host._slot_mode=="load"):return false
	host._select_slot(key,true)
	if not mark(key+"_confirm",host._confirm.visible):return false
	host._confirm._finish(false)
	await process_frame
	mark(key+"_cancel",not host._confirm.visible and host._np_driver_transfer.is_empty() and host._np_credits_active() and not ui.feedback.visible)
	host._select_slot(key,true)
	host._confirm._finish(true)
	if not mark(key+"_accepted",host._np_driver_transfer.get("data",{}).get("slot_key")==key and host._np_credits_active()):return false
	mark(key+"_silent",not ui.feedback.visible and ui.feedback.text.is_empty())
	mark(key+"_changed_after_accept",_damage(good if fail else peer))
	var premature:=false
	var wait_end:=Time.get_ticks_msec()+12000
	while not host._np_driver_transfer.is_empty() and Time.get_ticks_msec()<wait_end and not _expired():
		if sequence.is_empty() or sequence.back()!=[key,host._state.get("step")]:sequence.append([key,host._state.get("step")])
		if ui.feedback.visible:premature=true
		await process_frame
	mark(key+"_deferred",not premature)
	mark(key+"_completed",host._np_driver_transfer.is_empty() and host._overlay==null and not host._storage_busy and not host._confirm.visible)
	results.append({"key":key,"restored_step":host._state.get("step"),"playing":host._playing,"status":host._title_status.text,"feedback":ui.feedback.text})
	if fail:
		return mark(key+"_failure",not host._playing and host._title.visible and host._title_status.text=="未能恢复所选剧情位置。" and not ui.feedback.visible and ui.feedback.text.is_empty())
	var final:Dictionary=host._read_slot(key)
	mark(key+"_same_good",FileAccess.get_sha256(_owned_path(good))==owned[good])
	mark(key+"_final_generation",final.get("damaged_peer")==true and ui.feedback.visible and ui.feedback.text==ui.system_hub.recovery_text(final) and ui.feedback.text.contains("无法判断先后"))
	return mark(key+"_success",host._playing and host._state.get("source")=="OT" and host._state.get("step")==expected_step and not host._title.visible)
