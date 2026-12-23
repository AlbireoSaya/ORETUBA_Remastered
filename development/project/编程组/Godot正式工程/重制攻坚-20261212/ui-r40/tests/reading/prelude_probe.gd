extends Node
## Private runner only. The second process must reuse the first process’s disposable directory copy.
var folder:=OS.get_environment("BACKEND_OUTPUT").replace("\\","/")
var game
var data:={"ok":false,"checks":{},"frames":{}}
var _errors:Array[String]=[]
var deadline:int

func _enter_tree()->void:
	if not folder.contains("/r40native/release/") or OS.get_user_data_dir().replace("\\","/")!=folder.path_join("roaming/Wingless/Candidate-20261212-RC02") or AudioServer.get_driver_name()!="Dummy":
		get_tree().quit(10)
		return
	process_mode=Node.PROCESS_MODE_ALWAYS
	get_tree().node_added.connect(func(n:Node)->void:
		if n.scene_file_path=="res://formal/player.tscn":game=n)
	deadline=Time.get_ticks_msec()+105000
	drive.call_deferred()

func _process(_dt:float)->void:
	if Time.get_ticks_msec()>deadline:
		check(false,"timeout")
		finish()

func report()->void:
	var file:=FileAccess.open(folder.path_join("result.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify(data,"\t"))
	file.close()

func check(ok:bool,label:String)->void:
	data.checks[label]=ok
	if not ok:_errors.append(label)
	report()

func finish()->void:
	data.ok=_errors.is_empty()
	data.errors=_errors
	report()
	get_tree().quit(0)

func wait_s(t:float)->void:
	await get_tree().create_timer(t).timeout

func click(xy:Vector2,mouse:MouseButton=MOUSE_BUTTON_LEFT)->void:
	var w:=get_window()
	var place:=w.get_stretch_transform()*w.global_canvas_transform*xy
	var motion:=InputEventMouseMotion.new()
	motion.position=place
	motion.global_position=place
	w.push_input(motion)
	await get_tree().process_frame
	for down:bool in [true,false]:
		var e:=InputEventMouseButton.new()
		e.button_index=mouse
		e.pressed=down
		e.position=place
		e.global_position=place
		w.push_input(e)
		await get_tree().process_frame

func press(button:Control)->void:
	await click(button.get_global_rect().get_center())
	await wait_s(.3)

func snap(label:String)->void:
	await RenderingServer.frame_post_draw
	var w:=get_window()
	var f:=w.gui_get_focus_owner()
	var path:=str(f.get_path()) if is_instance_valid(f) else ""
	var a:={"file":w.get_texture().get_image().save_jpg(folder.path_join(label+".jpg"),.95),"focus":path,"state":game._state.get("kind",""),"pages":game._ui.reader.pages.page_count(),"rect":str(game._message.get_global_rect()),"body":game._message.get_content_height(),"history":game._navigation.history_size()}
	data.frames[label]=a
	report()

func key(code:Key,shift:bool=false)->void:
	for down:bool in [true,false]:
		var ev:=InputEventKey.new()
		ev.keycode=code
		ev.physical_keycode=code
		ev.shift_pressed=shift
		ev.pressed=down
		get_window().push_input(ev)
		await get_tree().process_frame

func wait_until(test:Callable,ms:=4200)->bool:
	var until:=Time.get_ticks_msec()+ms
	while not test.call() and Time.get_ticks_msec()<until:
		await get_tree().process_frame
	return test.call()

func find_button(root:Node,caption:String) -> Button:
	for child:Button in root.find_children("*","Button",true,false):
		if child.is_visible_in_tree() and (child.text==caption or child.accessibility_name==caption):
			return child
	return null

func choose_action(i:int)->void:
	await press(game._ui.actions._menu)
	if game._ui.sidebar._target_open:await press(game._ui.sidebar._rows[i])
	if game.has_node("SystemSheet"):
		await press(game.get_node("SystemSheet").accept)
	await wait_s(.18)

func _live_line()->bool:
	return game._playing and game._prelude_active() and game._state.get("kind")=="line" and not game._prelude_confirm_inflight

func _step()->String:
	return str(game._reference(game._state).get("step",""))

func _count()->int:
	return game._navigation._history.prelude_log_size()

func _observe(label:String)->void:
	data[label]=[_step(),game._state.get("kind",""),_count(),game._ui.reader.pages.cursor(),game._ui.reader.pages.page_count(),game._ui.reader.seen]
	report()

func drive()->void:
	while not is_instance_valid(game) or not game.is_node_ready() or not game._title_data_initialized:
		await get_tree().process_frame
	await wait_s(.3)
	var plan:=OS.get_environment("BACKEND_CASE")
	check(plan in ["prelude","prelude-reopen","prelude-anchor","prelude-cross"] and game._available and game.all_ages_enabled(),"fresh_isolated_player")
	if plan=="prelude-reopen":
		await cold()
	elif plan=="prelude":
		await before()
	else:
		await reload_anchor(plan=="prelude-cross")
	finish()

func configure_reader()->void:
	var ui=game._ui
	ui.preferences.apply_settings({"text_size":40,"line_spacing":22,"text_speed":1.0,"auto_delay":.8,
		"auto_voice":true,"auto_length":false,"skip_read_only":true,"read_tint":true,"show_read":true,
		"skip_speed":.45,"ask_quick":true})
	ui.values=ui.preferences.settings_snapshot()
	ui._apply_preferences()
	data.prefs=[ui.values.text_size,ui.values.line_spacing,ui.values.skip_read_only,ui.values.auto_delay,ui.values.auto_voice]

func before()->void:
	var ui=game._ui
	configure_reader()
	var nav=game._navigation
	await press(ui.artwork.get_node("Products"))
	var product:Button=game._title._buttons.get("prelude-intake")
	check(product!=null and product.is_visible_in_tree() and not product.disabled,"prelude_available")
	if product==null:return
	await press(product)
	var ready:=await wait_until(func()->bool:return get_tree().root.find_child("PreludeProductChapter3",true,false)!=null,21000)
	check(ready,"real_chapter_picker")
	if not ready:
		await snap("picker_error")
		return
	await snap("chapter_picker")
	var chapter:Button=get_tree().root.find_child("PreludeProductChapter3",true,false)
	check(chapter.is_visible_in_tree() and not chapter.disabled,"row_available")
	await check_window("chapter_picker",chapter.get_parent(),true)
	var inside:=true
	for i in 6:
		for suffix in ["Chapter","Resume"]:
			var candidate:Button=get_tree().root.find_child("PreludeProduct%s%d"%[suffix,i],true,false)
			inside=inside and candidate!=null and Rect2(0,0,1280,960).encloses(candidate.get_global_rect())
	var prologue:Button=get_tree().root.find_child("PreludeProductPrologue",true,false)
	check(inside and prologue!=null and Rect2(0,0,1280,960).encloses(prologue.get_global_rect()),"six_chapter_rows_and_resume_visible")
	data.clicked_position=str(chapter.get_global_rect().get_center())
	await press(chapter)
	var first:=await wait_until(_live_line,23000)
	check(first,"prelude_first_line")
	if not first:
		await snap("first_error")
		return
	await wait_s(.36)
	_observe("first_status")
	var actions=ui.actions
	var reader=ui.reader
	var pages=reader.pages
	check(not reader.seen and not reader.can_skip(),"unread_skip_block")
	var channel:AudioStreamPlayer=game._prelude_opening._audio.player("5")
	check(is_instance_valid(channel) and channel.stream!=null and reader.prelude_has_voice() and not actions._buttons[0].disabled,"slot5_bound")
	await snap("first_line")
	await check_window("first_line",game._prelude_opening._stage,false)
	if is_instance_valid(channel) and channel.stream!=null:
		await wait_s(.38)
		var prev:float=channel.get_playback_position()
		await press(actions._buttons[0])
		data.live_voice=[channel.stream.get_length(),prev,channel.get_playback_position()]
		check(channel.playing and channel.get_playback_position()<prev,"slot5_replay")
		var original:=_step()
		await press(actions._buttons[2])
		await wait_s(.72)
		check(ui.mode=="自动" and _step()==original and reader.wait_for_voice(),"voice_wait_past_delay")
		await snap("waiting_for_voice")
		if ui.mode=="自动":await press(actions._buttons[2])
	var favorite:String=ui._favorite_key()
	if not ui.favorites.has(favorite):await press(actions._buttons[1])
	check(ui.favorites.has(favorite),"favorite_preparation")
	var c:=_count()
	for i in 23:
		if _live_line() and pages.more():break
		var last:=_step()
		await click(Vector2(640,422))
		await wait_until(func()->bool:return _live_line() and (_step()!=last or pages.more()),1300)
		await wait_s(.08)
		if not _live_line():break
	_observe("long_status")
	check(_count()>c,"real_row_recorded")
	var found:=false
	for i in _count():
		var row:Dictionary=nav._age_log_row(i,true)
		if row.get("favorite_key","")!=favorite:continue
		found=not nav._log_voice_descriptor(row.id).is_empty()
		data.archive_hash=str(row.id).sha256_text()
		break
	check(found,"live_voice_archive")
	var multi:bool=_live_line() and pages.more()
	check(multi,"prelude_real_multipage")
	if multi:
		var initial:=_step()
		var full_hash:String=pages.full().sha256_text()
		var count:=_count()
		await snap("multi_first")
		await click(Vector2(640,422))
		await wait_s(.22)
		var anchor:int=pages.cursor()
		data.anchor=anchor
		check(_step()==initial and anchor>0 and _count()==count,"page2_not_submitted")
		await snap("multi_second")
		await choose_action(6)
		var quick:String=ui.system_hub.latest_quick()
		data.quick=quick
		check(not quick.is_empty(),"prelude_quick_saved")
		await snap("quick_saved")
		while pages.more():
			await click(Vector2(640,422))
			await wait_s(.15)
		await click(Vector2(640,422))
		var advanced:=await wait_until(func()->bool:return _live_line() and _step()!=initial,4500)
		check(advanced and _count()==count+1,"submit_once_at_end")
		await snap("following_line")
		if advanced and not quick.is_empty():
			await choose_action(7)
			await wait_s(.3)
			_observe("restored")
			check(_step()==initial and pages.cursor()==anchor and pages.full().sha256_text()==full_hash,"restore_second_page")
			check(reader.seen and reader.can_skip() and actions._read.visible,"prelude_seen_and_skippable")
			await snap("quick_restored")
			await check_window("quick_restored",game._prelude_opening._stage,false)
			await click(actions._buttons[3].get_global_rect().get_center())
			var stopped:=await wait_until(func()->bool:return _live_line() and _step()!=initial and ui.mode=="",3800)
			check(stopped and not reader.seen and not reader.can_skip(),"stop_at_next_unread")
	check(game._flush_profile(),"flush_real_profile")

func cold()->void:
	var ui=game._ui
	var nav=game._navigation
	check(not is_instance_valid(game._prelude_opening),"no_live_prelude")
	check(_count()>0 and not ui.favorites.is_empty(),"persisted_prelude_log")
	await press(ui.artwork.get_node("Menu/Button5"))
	var gallery=ui.gallery
	var tab:=find_button(gallery,"语音收藏")
	check(tab!=null,"gallery_voice_tab")
	if tab==null:return
	await press(tab)
	var built:=await wait_until(func()->bool:return find_button(gallery,"查看收藏台词")!=null,8000)
	check(built and gallery._voice_entries.size()>0,"cold_gallery_has_voice")
	await snap("cold_gallery")
	if not built:return
	await press(find_button(gallery,"查看收藏台词"))
	var log_ui=nav._speech_log
	await wait_until(func()->bool:return not log_ui._scanning,8000)
	check(log_ui.visible and log_ui.total>0,"cold_favorite_history")
	if log_ui.total<=0:return
	var record:Dictionary=log_ui._read(0)
	data.archive_hash=str(record.id).sha256_text()
	var id:String=record.id
	var voice=log_ui._rows.get_child(0).get_node_or_null("Voice")
	check(voice!=null and not nav._age_log_blocked(id),"admitted_voice_target")
	if voice:
		await press(voice)
		check(log_ui._voice.playing and log_ui._voice.stream!=null and not is_instance_valid(game._prelude_opening),"cold_voice_started")
		await snap("cold_voice")
		await press(voice)
		check(not log_ui._voice.playing,"click_again_stops")
		await press(voice)
		check(log_ui._voice.playing,"cold_replay")
		await press(log_ui.get_node("H12Heading/Back"))
		await wait_s(.35)
		check(not log_ui._voice.playing and gallery._tab=="voice" and gallery.visible,"exit_stops_voice")
		var again:=find_button(gallery,"查看收藏台词")
		if again:
			await press(again)
			await wait_until(func()->bool:return not log_ui._scanning,6000)
			var domain:String=nav._history.progress_mode
			await press(log_ui.get_node("ReadingProgress"))
			if game.has_node("SystemSheet"):await press(game.get_node("SystemSheet").accept)
			var changed:=await wait_until(func()->bool:return not game._progress_modes.busy and nav._history.progress_mode!=domain,12500)
			check(changed and _count()==0 and ui.favorites.is_empty() and nav._log_voice_descriptor(id).is_empty(),"new_domain_cannot_replay_other_history")
			await snap("isolated_title")

func reload_anchor(cross:bool)->void:
	var ui=game._ui
	var hub=ui.system_hub
	var key_name:String=hub.latest_quick()
	check(not is_instance_valid(game._prelude_opening) and not key_name.is_empty(),"fresh_with_quick")
	if key_name.is_empty():return
	var payload:Dictionary=game._read_slot(key_name).get("payload",{})
	var index:int=payload.get("h12_cursor",-1)
	var digest:String=payload.get("h12_body_sha256","")
	check(index>0 and digest.length()==64,"persisted_character_anchor")
	ui.preferences.apply_settings({"text_size":38 if cross else 34,"line_spacing":18 if cross else 12,"text_speed":1.0,"ask_quick":true,"skip_read_only":true})
	ui.values=ui.preferences.settings_snapshot()
	ui._apply_preferences()
	if cross:
		await press(ui.artwork.get_node("Menu/Button1"))
		var cutoff:=Time.get_ticks_msec()+25000
		while game._state.get("kind")!="line" and Time.get_ticks_msec()<cutoff:
			if game._presentation.movie_active():
				await wait_s(.55)
				if game._presentation.movie_active():await click(Vector2(640,421),MOUSE_BUTTON_RIGHT)
			elif game._h12_chapter.visible:await click(Vector2(640,421))
			await wait_s(.25)
		check(game._state.get("kind")=="line" and not game._prelude_active(),"main_line_first")
		await wait_s(.45)
		await choose_action(7)
	else:
		var btn=ui.artwork.get_node("Menu/Button2")
		check(not btn.disabled and hub.latest_slot()==key_name,"continue_targets_prelude")
		await press(btn)
	var ok:=await wait_until(_live_line,24000)
	check(ok,"real_prelude_reopened")
	if not ok:
		await snap("reopen_error")
		return
	await wait_s(.25)
	var pages=ui.reader.pages
	var span:Vector2i=pages.ranges[pages.page]
	data.layout=[ui.values.text_size,ui.values.line_spacing,index,span.x,span.y,pages.page_count()]
	_observe("reflow")
	check(pages.full().sha256_text()==digest and game._state.get("h12_cursor",-2)==index,"identity_and_position_admitted")
	check(ui.values.text_size!=40 and span.x<=index and index<span.y and pages.full().substr(span.x,span.y-span.x)==game._message.text,"resized_visible_page_covers_anchor")
	check(ui.reader.seen and ui.reader.can_skip(),"persisted_read_state")
	await snap("reflow")
	var id:=_step()
	var n:=_count()
	for i in pages.page_count():
		if not pages.more():break
		await key(KEY_ENTER)
		await wait_s(.25)
	check(_step()==id and _count()==n,"no_early_commit")
	var action:=InputEventKey.new()
	action.keycode=KEY_ENTER
	action.physical_keycode=KEY_ENTER
	action.pressed=true
	get_window().push_input(action)
	await wait_s(.15)
	action=action.duplicate()
	action.echo=true
	get_window().push_input(action)
	await wait_s(.15)
	action=action.duplicate()
	action.echo=false
	action.pressed=false
	get_window().push_input(action)
	var advanced:=await wait_until(func()->bool:return _live_line() and _step()!=id,4000)
	await wait_s(.36)
	check(advanced and _count()==n+1,"press_repeat_and_release_advance_once")
	await snap("after_held_confirmation")

func check_window(label:String,board:Control,selector:bool)->void:
	var w:=get_window()
	var start_mode:=w.mode
	var stage_ok:=true
	for phase in ["wide","window","return"]:
		if phase!="wide":
			await key(KEY_F11)
			await wait_s(.7)
			await snap(label+"_"+phase)
		var actual:=board.get_global_rect()
		data[label+"_"+phase+"_extent"]=[w.mode,str(w.size),str(actual),str(w.global_canvas_transform.origin),selector]
		stage_ok=stage_ok and actual.position.length()<.1 and actual.size.distance_to(Vector2(1280,960))<.1
		if phase=="window":check(w.mode!=start_mode,label+"_switch_window")
	check(w.mode==start_mode and stage_ok,label+"_center_and_restore")
