extends SceneTree
## Regression against an actual new OT game. No synthetic history or scene.
var host
var ui
var checks:Dictionary={}
var states:Array=[]
var limit:=0
func _initialize()->void:
	if DisplayServer.get_name()!="headless" or not OS.get_user_data_dir().replace("\\","/").to_lower().contains("/core/light/"):
		quit(2)
		return
	limit=Time.get_ticks_msec()+85000
	call_deferred("_run")
func mark(tag:String,ok:bool)->bool:
	checks[tag]=ok
	if not ok:printerr("CHECK_FAILED ",tag," at ",host._state.get("step")," ",host._state.get("kind"))
	return ok
func _enter()->void:
	for pressed in [true,false]:
		var key:=InputEventKey.new()
		key.keycode=KEY_ENTER
		key.physical_keycode=KEY_ENTER
		key.pressed=pressed
		root.push_input(key,true)
func _settle(n:=3)->void:
	for i in n:await process_frame
func _history(epoch:String)->Array:
	var h=host._navigation._history
	var ids:Array=[]
	for i in h.history_size():
		var parts:Variant=JSON.parse_string(h.log_row_id(i))
		if parts is Array and parts.size()>=4 and parts[0]==epoch:ids.append(parts[3])
	return ids
func _note(tag:String)->void:
	var epoch:String=host._state.get("epoch","")
	states.append({"tag":tag,"step":host._state.get("step"),"epoch":epoch,"ids":_history(epoch),"page":ui.reader.pages.page,"ranges":str(ui.reader.pages.ranges),"pending":host._line_pending,"visible":host._message.visible_characters})
func _finish()->void:
	var ok:=not checks.values().has(false)
	var file:=FileAccess.open(OS.get_environment("APPDATA").path_join("reflow.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify({"ok":ok,"checks":checks,"states":states},"  "))
	file.close()
	print("REFLOW_R04 ",ok," checks=",checks.size())
	current_scene=null
	host.queue_free()
	host=null
	ui=null
	await create_timer(.38).timeout
	quit(0 if ok else 1)
func _change(px:int,lead:int)->void:
	ui._story_action("设置")
	ui.preferences._change("text_speed",1.)
	ui.preferences._change("text_size",px)
	ui.preferences._change("line_spacing",lead)
	ui.preferences.cancel()
func _run()->void:
	host=load("res://formal/player.tscn").instantiate()
	root.add_child(host)
	current_scene=host
	while not host._title_data_initialized and Time.get_ticks_msec()<limit:await process_frame
	if not mark("startup",host._title_data_initialized and host._available):
		await _finish()
		return
	ui=host._ui
	ui.values.ask_quick=false
	ui.values.auto_save="关闭"
	ui.values.reduce_motion=true
	ui.values.text_size=40
	ui.values.line_spacing=22
	ui.values.text_speed=1.
	ui._apply_preferences()
	ui._title_action(0)
	var skip_at:=Time.get_ticks_msec()+600
	while host._state.get("kind") not in ["line","blocked"] and Time.get_ticks_msec()<limit:
		if host._h12_chapter.visible:host._h12_chapter.release()
		if host._state.get("kind")=="action" and Time.get_ticks_msec()>=skip_at:
			for pressed in [true,false]:
				var edge:=InputEventMouseButton.new()
				edge.button_index=MOUSE_BUTTON_RIGHT
				edge.pressed=pressed
				root.push_input(edge,true)
			skip_at=Time.get_ticks_msec()+3000
		await process_frame
	await _settle(5)
	if not mark("main",host._state.get("kind")=="line" and host._state.get("source")=="OT" and host._state.get("step")=="line-13"):
		await _finish()
		return
	var first:String=host._state.epoch
	_enter()
	await _settle(4)
	mark("line15",host._state.get("step")=="line-15")
	_enter()
	await _settle(4)
	_note("first_page")
	if not mark("line17",host._state.get("step")=="line-17" and ui.reader.pages.more() and host._message.visible_characters==-1 and host._line_pending and _history(first)==["line-13","line-15"]):
		await _finish()
		return
	var saved:Dictionary=host.request_quick_storage("save")
	mark("save_midpage",saved.status=="saved")
	var initial:=int(host._state.visit_id)
	_change(39,21)
	await _settle()
	_note("still_two")
	mark("not_early",host._overlay==null and ui.reader.pages.more() and host._line_pending and _history(first).count("line-17")==0)
	_change(40,22)
	await _settle()
	_change(24,4)
	_note("merged")
	mark("merge",not ui.reader.pages.more() and ui.reader.pages.page==0 and int(host._state.visit_id)==initial)
	_enter()
	await _settle(5)
	while host._state.get("step")=="line-19" and host._message.visible_characters>=0 and Time.get_ticks_msec()<limit:await process_frame
	_note("next")
	mark("same_frame",host._state.get("step")=="line-19" and _history(first)==["line-13","line-15","line-17","line-19"])
	_change(40,22)
	await _settle()
	var read:Dictionary=host.request_quick_storage("load")
	await _settle()
	_note("reloaded")
	var second:String=host._state.epoch
	if not mark("load_midpage",read.status=="loaded" and first!=second and host._state.step=="line-17" and ui.reader.pages.more() and host._line_pending and _history(second).is_empty()):
		await _finish()
		return
	_change(24,4)
	await _settle()
	_note("merged_wait")
	mark("before_advance",not host._line_pending and _history(second)==["line-17"])
	for sizes in [[40,22],[24,4],[40,22],[24,4]]:
		_change(sizes[0],sizes[1])
		await _settle()
	_note("repeated")
	mark("only_once",host._state.epoch==second and host._state.step=="line-17" and _history(second)==["line-17"])
	_enter()
	await _settle(4)
	while host._state.get("step")=="line-19" and host._message.visible_characters>=0 and Time.get_ticks_msec()<limit:await process_frame
	_note("next_again")
	mark("next_once",host._state.step=="line-19" and _history(second)==["line-17","line-19"])
	await _finish()
