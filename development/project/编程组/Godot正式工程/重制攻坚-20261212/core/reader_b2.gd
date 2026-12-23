extends SceneTree
## Regression against an actual new OT game. No synthetic history or scene.
var host
var ui
var checks:Dictionary={}
var states:Array=[]
var limit:=0
func _initialize()->void:
	if DisplayServer.get_name()!="headless" or not OS.get_user_data_dir().replace("\\","/").to_lower().contains("/b2/reader/light/"):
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
	var file:=FileAccess.open(OS.get_environment("APPDATA").path_join("reader.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify({"ok":ok,"checks":checks,"states":states},"  "))
	file.close()
	print("READER_B2 ",ok," checks=",checks.size())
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
	ui.values.text_size=32
	ui.values.line_spacing=15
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
	_note("official_fifth")
	var a=ui.actions
	var n=ui.feedback
	var original:String=ui.reader.pages.full()
	var key:String=ui._favorite_key()
	mark("fifth",host._state.get("step")=="line-17" and a._buttons[11].visible and ui.reader.boku)
	mark("header",a._display.text.contains("羽田鹰志") and a._display.get_theme_stylebox("normal") is StyleBoxTexture and a._display.get_node("Diamond").size==Vector2(6,6))
	mark("toolbar",a._tools.size==Vector2(145,44) and a._choice_jumps.size()==2 and a._menu.position==Vector2(1193,31))
	mark("extra_icon_width",a._buttons[11].size==Vector2(37,40))
	mark("transparency",absf(ui.values.dialogue_transparency-.04)<.001)
	ui.values.dialogue_notes=false
	ui._apply_preferences()
	mark("note_off",not a._buttons[11].visible and a._buttons[1].position.x==1093)
	ui.values.dialogue_notes=true
	ui.values.show_tips=false
	ui._apply_preferences()
	mark("independent_note",a._buttons[11].visible and a._buttons[1].position.x==1056)
	var old_ids:=_history(first)
	a._buttons[11].pressed.emit()
	var sheet=host.get_node_or_null("SystemSheet")
	mark("note_open",is_instance_valid(sheet) and sheet.cancel.text=="继续阅读" and sheet.card.get_node("Body").text.begins_with("「僕」"))
	if is_instance_valid(sheet):sheet.cancel.pressed.emit()
	await _settle()
	mark("note_preserves_line",not host.has_node("SystemSheet") and _history(first)==old_ids and ui.reader.pages.full()==original and ui._favorite_key()==key)
	var empty=a._buttons[1].icon
	a._buttons[1].pressed.emit()
	await _settle()
	mark("filled",a._buttons[1].icon!=empty and ui.favorites.has(key) and a._buttons[1].tooltip_text=="取消收藏")
	mark("crowded_clear",host._message.get_line_count()<3 or n.position.y+n.size.y<=628)
	mark("compact",n.visible and n.text=="已加入收藏" and n._quill.visible and n.position.y+n.size.y<=866.5 and n.size.x<270 and n.get_theme_constant("outline_size")==0)
	print("bookmark toast ", n.get_rect()," ui ",a._display.text," caption ",a._display.get_rect())
	a._buttons[1].pressed.emit()
	mark("unfilled",not ui.favorites.has(key) and a._buttons[1].icon==empty and n.text=="已取消收藏")
	ui._progress_favorites._busy=true
	a._buttons[1].pressed.emit()
	sheet=host.get_node_or_null("SystemSheet")
	mark("failure_preserves",is_instance_valid(sheet) and not ui.favorites.has(key) and not n.visible)
	ui._progress_favorites._busy=false
	if is_instance_valid(sheet):sheet.accept.pressed.emit()
	await _settle()
	mark("retry",ui.favorites.has(key) and n.visible and n._heading.visible and n._heading.text=="已加入收藏")
	ui._request_quick("load")
	await _settle()
	sheet=host.get_node_or_null("SystemSheet")
	mark("empty_quick",is_instance_valid(sheet) and sheet.accept.text=="查看存档" and n.text=="暂无快速存档。" and not n.visible)
	if is_instance_valid(sheet):sheet.accept.pressed.emit()
	await _settle()
	mark("empty_link",host._overlay==host._slots and host._slot_mode=="load")
	host._close_overlay()
	await _settle()
	ui._show_feedback("正在恢复快速档……",true)
	mark("loading",n._busy.visible and n.size==Vector2(1280,960) and ui.feedback_timer.is_stopped())
	ui._request_quick("save")
	await _settle()
	mark("loading_closed",not n._busy.visible)
	mark("saved_notice",n.visible and n._heading.visible and n._heading.text=="快速存档完成" and n.position==Vector2(38,101))
	print("quick ",n.get_rect()," caption ",n._caption.text)
	ui._request_quick("load")
	await _settle(5)
	mark("loaded_notice",n.visible and n._heading.text=="已读取快速存档" and n.text.contains("读取"))
	ui.storage_feedback("已自动存档。")
	mark("autosave",n._heading.text=="自动存档" and n.visible)
	ui._story_action("日志")
	mark("log_no_residue",host._overlay==host._navigation and not n.visible)
	host._close_overlay()
	await _settle()
	ui.open_sidebar()
	await _settle()
	mark("menu",ui.sidebar._target_open and ui.sidebar._sheet.get_node("Help").visible and ui.sidebar._sheet.get_node("Close").has_focus())
	ui.close_sidebar()
	ui.storage_feedback("已自动存档。")
	ui._story_action("设置")
	mark("settings_no_residue",host._overlay==host._settings and not n.visible)
	host._close_overlay()
	await _settle()
	a.set_context("回想",true,"",false,false,"line")
	mark("replay",a._return.visible and a._return.icon!=null and not a._choice_jumps[0].visible and a._tools.size==Vector2(179,44))
	a.set_selection(true,"自动")
	mark("auto",a._mode_icon.texture!=null and a._chip.text=="自动中" and a._chip.visible)
	var icon=a._mode_icon.texture
	a.set_selection(true,"快进")
	mark("skip",a._mode_icon.texture!=icon and a._chip.text=="快进中")
	host._request_title()
	mark("confirm",host._confirm.visible)
	host._confirm._finish(false)
	mark("canceled",host._playing and not host._confirm.visible)
	var cg=ui.pictures
	var before:Dictionary={"ot_flags":{"240":1}}
	var configured:bool=cg.catalog.configure(preload("res://formal/data_paths.gd").root())
	var art:Dictionary=cg.newly_available(240,before,"normal",host._age_rating,false)
	mark("cg_catalog",configured and art.get("label")=="AI_01" and before.ot_flags=={"240":1})
	mark("cg_locked",cg.newly_available(240,{},"normal",host._age_rating,false).is_empty())
	mark("cg_unlocked_earlier",cg.newly_available(240,{"ot_flags":{"240":1,"367":1}},"normal",host._age_rating,false).is_empty())
	mark("cg_cleared",cg.newly_available(240,before,"cleared",host._age_rating,false).is_empty())
	mark("cg_unverified_rating",cg.newly_available(240,before,"normal",preload("res://formal/age_rating.gd").new(),true).is_empty())
	if not art.is_empty():
		var image:Texture2D=cg.catalog.texture_for(art)
		n.present_photo(image,"")
		mark("cg_picture",n.visible and n._photo.visible and n._photo.get_node("Frame/NewCG").texture!=null)
		n.present("已取消收藏",[],true,"",true)
		mark("cg_replaced",not n._photo.visible and n._quill.visible and n.size.y==56)
	var chapter=host._h12_chapter
	var dest:String="OT:s01_02a.sob"
	chapter.cue("OT:s01_01a.sob",dest)
	preload("res://formal/ui/h12.gd").reduced=false
	var entered:bool=chapter.hold({"kind":"line","source":"OT","scene":"s01_02a.sob"},false)
	mark("passage",entered and chapter._passage.visible and chapter._passage._busy.get_node("Destination").text.contains(chapter.heading))
	if entered:
		await create_timer(1.43).timeout
		mark("chapter",chapter.visible and not chapter._passage.visible)
		chapter.pending={}
		chapter.release()
	preload("res://formal/ui/h12.gd").reduced=true
	var args:=OS.get_cmdline_user_args()
	if not args.is_empty():
		var slot := FileAccess.get_file_as_bytes(args[0])
		var split := 12 + slot.decode_u32(4)
		var metadata:Dictionary = bytes_to_var(slot.slice(12,split))
		var payload:Dictionary = bytes_to_var(slot.slice(split).decompress(metadata.decoded_bytes,FileAccess.COMPRESSION_ZSTD))
		var saved:Dictionary = payload.bookmark
		mark("rc01_source","ぼく" in saved.runtime.event.text and saved.runtime.event.manuscript_id=="ot/s01_01a#5")
		# The released capture used defaults and has no page marker. Exercise
		# the actual old pager's second-page marker on that immutable event.
		ui.values.text_size=32
		ui.values.line_spacing=22
		ui._apply_preferences()
		saved.h12_cursor=59
		var ok:bool = host._apply_loaded_slot(payload)
		await _settle()
		print("RC01 routed: ",ok," ranges ",ui.reader.pages.ranges," position ",ui.reader.pages.cursor())
		mark("rc01_routed",ok and ui.reader.pages.full()==original and ui.reader.pages.cursor()>59 and ui.reader.pages.cursor()<=64)
		var roundtrip:Dictionary=host._bookmark()
		var expected:int=ui.reader.pages.cursor()
		var accepted:bool=host._restore_bookmark(roundtrip,false)
		mark("no_second_migration",accepted and ui.reader.pages.cursor()==expected)
	await _finish()
